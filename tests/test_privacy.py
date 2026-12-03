"""隐私护栏用例：禁网生效、真实模型拦截、临时文件回收、日志脱敏、缓存保留。

规范要求：隐私相关改动必须带护栏用例，并说明"把修复还原后哪条用例会变红"。
例如：把 decoded_wav_path 的删除逻辑还原为静默重试，test_delete_failure_warns 变红；
把 log_segment 还原为打印文本，test_pipeline_logs_no_transcript_text 变红。
"""

from __future__ import annotations

import logging
import os
import socket
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

import _bootstrap
from voicetrail.backends import get_diarizer, get_transcriber
from voicetrail.cache import cleanup_cache
from voicetrail.decode import decoded_wav_path
from voicetrail.fixture import read_metadata
from voicetrail.logging_utils import fingerprint
from voicetrail.modelguard import ModelAccessBlocked
from voicetrail.pipeline import run_pipeline

_ALLOW_MODELS = os.environ.get(_bootstrap.ALLOW_ENV) == "1"
_SKIP_REASON = "已显式放行真实网络/模型（VOICETRAIL_TESTS_ALLOW_MODELS=1）"


class TestNetworkGuard(unittest.TestCase):
    @unittest.skipIf(_ALLOW_MODELS, _SKIP_REASON)
    def test_outbound_network_blocked(self) -> None:
        # 用保留 IP 字面量，避免 DNS 解析引入不确定性。
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            with self.assertRaises(_bootstrap.NetworkDisabledError):
                sock.connect(("203.0.113.1", 80))
        finally:
            sock.close()

    @unittest.skipIf(_ALLOW_MODELS, _SKIP_REASON)
    def test_real_model_backends_blocked(self) -> None:
        with self.assertRaises(ModelAccessBlocked):
            get_transcriber("whisper")
        with self.assertRaises(ModelAccessBlocked):
            get_diarizer("pyannote")


class TestTempFileLifecycle(unittest.TestCase):
    def setUp(self) -> None:
        self.silk = Path(_bootstrap.FIXTURE_DIR) / "sample.silk"

    def test_temp_wav_removed_after_decode(self) -> None:
        with decoded_wav_path(self.silk) as wav_path:
            self.assertTrue(wav_path.exists())
            recorded = wav_path
        self.assertFalse(recorded.exists(), "临时解码产物没有写完即删")

    def test_delete_failure_warns(self) -> None:
        recorded: Path | None = None
        with (
            self.assertLogs("voicetrail.decode", level="WARNING") as captured,
            mock.patch("voicetrail.decode.os.remove", side_effect=OSError("模拟删除故障")),
        ):
            with decoded_wav_path(self.silk) as wav_path:
                recorded = wav_path
                self.assertTrue(recorded.exists())
        self.assertTrue(any("删除失败" in line for line in captured.output))
        # 模拟故障留下的真实残留，测试自己清理掉，保持环境干净。
        if recorded is not None and recorded.exists():
            os.remove(recorded)


class TestLogRedaction(unittest.TestCase):
    def test_pipeline_logs_no_transcript_text(self) -> None:
        wav = Path(_bootstrap.FIXTURE_DIR) / "dialog_standard_normal_16000.wav"
        metadata = read_metadata(wav)
        logger = logging.getLogger("voicetrail.test_redaction")
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "transcript.jsonl"
            with self.assertLogs(logger, level="DEBUG") as captured:
                run_pipeline(wav, out, logger=logger)
        logs = "\n".join(captured.output)
        for seg in metadata["segments"]:
            self.assertNotIn(seg["text"], logs, "日志里出现了转写文本")
        self.assertIn(fingerprint(metadata["segments"][0]["text"]), logs)


class TestCacheRetention(unittest.TestCase):
    def test_cleanup_removes_expired_files_keeps_recent(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            old = root / "old_model.bin"
            new = root / "new_model.bin"
            old.write_bytes(b"x")
            new.write_bytes(b"x")
            now = time.time()
            os.utime(old, (now - 40 * 86400, now - 40 * 86400))
            os.utime(new, (now - 1 * 86400, now - 1 * 86400))
            removed = cleanup_cache(cache_dir=root, retention_days=30, now=now)
            self.assertIn(old, removed)
            self.assertFalse(old.exists())
            self.assertTrue(new.exists())


if __name__ == "__main__":
    unittest.main()
