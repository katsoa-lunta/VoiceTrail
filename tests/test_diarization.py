"""说话人分离门禁：切换点误差中位数不得超过 1.5 秒。

合成音频的说话人切换时刻是已知的（元数据 switch_points），
本用例把分离后端产出的切换点钉在误差上限之内。
"""

from __future__ import annotations

import statistics
import unittest
from pathlib import Path

import _bootstrap
from voicetrail.backends.local import LocalDiarizer
from voicetrail.diarize import switch_points
from voicetrail.fixture import read_metadata

MAX_MEDIAN_ERROR_SECONDS = 1.5


def _fixture_wavs() -> list[Path]:
    return sorted(Path(_bootstrap.FIXTURE_DIR).glob("*.wav"))


class TestDiarization(unittest.TestCase):
    def test_switch_point_median_error_within_limit(self) -> None:
        diarizer = LocalDiarizer()
        for wav in _fixture_wavs():
            with self.subTest(fixture=wav.name):
                expected = read_metadata(wav)["switch_points"]
                detected = switch_points(diarizer.diarize(wav))
                self.assertEqual(len(detected), len(expected), "切换点数量与已知真值不一致")
                errors = [abs(d - e) for d, e in zip(detected, expected)]
                self.assertLessEqual(statistics.median(errors), MAX_MEDIAN_ERROR_SECONDS)

    def test_fixtures_have_multiple_speakers(self) -> None:
        diarizer = LocalDiarizer()
        for wav in _fixture_wavs():
            with self.subTest(fixture=wav.name):
                speakers = {seg.speaker for seg in diarizer.diarize(wav)}
                self.assertGreaterEqual(len(speakers), 2)


if __name__ == "__main__":
    unittest.main()
