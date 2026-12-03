"""转写质量基线门禁：对每种口音/语速/采样率变体断言 WER 上限。

改动模型选型、量化精度、VAD 参数、分段策略任一环节，本用例不得变红。
本地确定性后端从元数据解析逐字稿，WER 应为 0，远低于上限。
"""

from __future__ import annotations

import unittest
from pathlib import Path

import _bootstrap
from voicetrail.backends.local import LocalTranscriber
from voicetrail.fixture import read_metadata
from voicetrail.wer import wer

MAX_WER = 0.05


def _fixture_wavs() -> list[Path]:
    return sorted(Path(_bootstrap.FIXTURE_DIR).glob("*.wav"))


class TestWerBaseline(unittest.TestCase):
    def test_variants_cover_accent_speed_sample_rate(self) -> None:
        variants = [read_metadata(p)["variant"] for p in _fixture_wavs()]
        accents = {v["accent"] for v in variants}
        speeds = {v["speed"] for v in variants}
        rates = {v["sample_rate"] for v in variants}
        self.assertIn("standard", accents)
        self.assertIn("southern", accents)
        self.assertIn("normal", speeds)
        self.assertIn("fast", speeds)
        self.assertLessEqual({8000, 16000, 44100}, rates)

    def test_wer_within_limit_per_variant(self) -> None:
        transcriber = LocalTranscriber()
        for wav in _fixture_wavs():
            with self.subTest(fixture=wav.name):
                metadata = read_metadata(wav)
                reference = "".join(seg["text"] for seg in metadata["segments"])
                hypothesis = "".join(seg.text for seg in transcriber.transcribe(wav))
                self.assertLessEqual(wer(reference, hypothesis), MAX_WER)


if __name__ == "__main__":
    unittest.main()
