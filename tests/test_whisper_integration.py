"""真实 faster-whisper 集成测试：仅显式放行模型时运行。

默认离线测试会发现本用例但明确 skip，不加载模型、不访问网络。真实运行示例：
HF_ENDPOINT=https://hf-mirror.com VOICETRAIL_TESTS_ALLOW_MODELS=1 \
VOICETRAIL_TEST_WHISPER_MODEL=tiny python -m unittest tests.test_whisper_integration -v
"""

from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path

import _bootstrap
from voicetrail.backends.single import SINGLE_SPEAKER, SingleSpeakerDiarizer
from voicetrail.backends.whisper import WhisperTranscriber
from voicetrail.pipeline import run_pipeline

_ALLOW_MODELS = os.environ.get(_bootstrap.ALLOW_ENV) == "1"


@unittest.skipUnless(
    _ALLOW_MODELS,
    "真实模型测试默认跳过；显式设置 VOICETRAIL_TESTS_ALLOW_MODELS=1 才运行",
)
class TestWhisperIntegration(unittest.TestCase):
    def test_real_model_runs_complete_pipeline_without_fixture_metadata(self) -> None:
        # fixture 的波形是程序合成音；本用例只验证真实模型与管线接口，不断言识别文本。
        source = Path(_bootstrap.FIXTURE_DIR) / "dialog_standard_normal_16000.wav"
        model_size = os.environ.get("VOICETRAIL_TEST_WHISPER_MODEL", "tiny")
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "transcript.jsonl"
            transcriber = WhisperTranscriber(model_size=model_size, language="en")
            summary = run_pipeline(
                source,
                output,
                transcriber=transcriber,
                diarizer=SingleSpeakerDiarizer(),
            )
            records = [json.loads(line) for line in output.read_text(encoding="utf-8").splitlines()]

        self.assertEqual(summary.input_path, source)
        self.assertEqual(summary.segment_count, len(records))
        for record in records:
            self.assertEqual(record["speaker"], SINGLE_SPEAKER)
            self.assertIsInstance(record["text"], str)
            self.assertGreaterEqual(record["end"], record["start"])


if __name__ == "__main__":
    unittest.main()
