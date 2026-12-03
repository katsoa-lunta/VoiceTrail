"""端到端回归：解码探测、管线合并、统计聚合与确定性输出。"""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

import _bootstrap
from voicetrail.decode import DecodeError, decoded_wav_path, detect_format
from voicetrail.fixture import read_metadata
from voicetrail.pipeline import run_pipeline
from voicetrail.stats import analyze_jsonl


class TestDecode(unittest.TestCase):
    def setUp(self) -> None:
        self.fixtures = Path(_bootstrap.FIXTURE_DIR)

    def test_detect_format_by_magic(self) -> None:
        self.assertEqual(detect_format(self.fixtures / "dialog_standard_normal_16000.wav"), "wav")
        self.assertEqual(detect_format(self.fixtures / "sample.silk"), "silk")
        self.assertEqual(detect_format(self.fixtures / "sample.amr"), "amr")

    def test_unknown_format_raises(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            bogus = Path(tmp) / "bogus.bin"
            bogus.write_bytes(b"\x00\x01\x02\x03\x04\x05\x06\x07\x08\x09\x0a\x0b")
            with self.assertRaises(DecodeError):
                detect_format(bogus)

    def test_wav_passthrough_without_temp_file(self) -> None:
        src = self.fixtures / "dialog_standard_normal_16000.wav"
        with decoded_wav_path(src) as wav_path:
            self.assertEqual(wav_path, src)

    def test_silk_decodes_to_temp_wav(self) -> None:
        with decoded_wav_path(self.fixtures / "sample.silk") as wav_path:
            self.assertEqual(detect_format(wav_path), "wav")
            self.assertNotEqual(wav_path, self.fixtures / "sample.silk")


class TestPipelineRegression(unittest.TestCase):
    def test_end_to_end_matches_metadata(self) -> None:
        src = Path(_bootstrap.FIXTURE_DIR) / "dialog_standard_normal_16000.wav"
        metadata = read_metadata(src)
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "transcript.jsonl"
            summary = run_pipeline(src, out)
            records = [json.loads(line) for line in out.read_text(encoding="utf-8").splitlines()]
            self.assertEqual(len(records), len(metadata["segments"]))
            for rec, seg, turn in zip(records, metadata["segments"], metadata["diarization"]):
                self.assertEqual(rec["text"], seg["text"])
                self.assertEqual(rec["speaker"], turn["speaker"])
                self.assertEqual(rec["start"], round(seg["start"], 3))
            self.assertEqual(summary.segment_count, len(metadata["segments"]))
            stats = analyze_jsonl(out)
            self.assertEqual(stats["records"], len(metadata["segments"]))
            self.assertEqual(stats["turns_total"], len(metadata["segments"]))

    def test_deterministic_output_bytes(self) -> None:
        src = Path(_bootstrap.FIXTURE_DIR) / "dialog_standard_normal_16000.wav"
        with tempfile.TemporaryDirectory() as tmp:
            out1 = Path(tmp) / "a.jsonl"
            out2 = Path(tmp) / "b.jsonl"
            run_pipeline(src, out1)
            run_pipeline(src, out2)
            self.assertEqual(out1.read_bytes(), out2.read_bytes())

    def test_silk_input_end_to_end(self) -> None:
        src = Path(_bootstrap.FIXTURE_DIR) / "sample.silk"
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "transcript.jsonl"
            summary = run_pipeline(src, out)
            self.assertGreater(summary.segment_count, 0)


if __name__ == "__main__":
    unittest.main()
