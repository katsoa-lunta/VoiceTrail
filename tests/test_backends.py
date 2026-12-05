"""后端选择、真实后端配置与单说话人降级的离线回归。"""

from __future__ import annotations

import json
import logging
import os
import sys
import tempfile
import types
import unittest
import wave
from collections.abc import Iterator
from pathlib import Path
from unittest import mock

import _bootstrap
from voicetrail.backends import get_diarizer
from voicetrail.backends.single import SINGLE_SPEAKER, SingleSpeakerDiarizer
from voicetrail.backends.whisper import WhisperTranscriber
from voicetrail.cli import build_parser, main
from voicetrail.pipeline import PipelineSummary, run_pipeline
from voicetrail.transcribe import TranscriptSegment

ALLOW_ENV = _bootstrap.ALLOW_ENV


def _write_wav(path: Path, *, seconds: float = 1.0, sample_rate: int = 16000) -> None:
    with wave.open(str(path), "wb") as audio:
        audio.setnchannels(1)
        audio.setsampwidth(2)
        audio.setframerate(sample_rate)
        audio.writeframes(b"\x00\x00" * int(seconds * sample_rate))


class _FakeWhisperModel:
    init_kwargs: dict = {}
    transcribe_kwargs: dict = {}

    def __init__(self, model_size: str, **kwargs) -> None:
        type(self).init_kwargs = {"model_size": model_size, **kwargs}

    def transcribe(self, wav_path: str, **kwargs):
        type(self).transcribe_kwargs = {"wav_path": wav_path, **kwargs}
        segment = types.SimpleNamespace(start=0.0, end=1.0, text="  离线伪转写  ")
        return iter([segment]), object()


class _FakeWhisperTranscriber:
    name = "whisper"

    def transcribe(self, wav_path: Path) -> Iterator[TranscriptSegment]:
        del wav_path
        yield TranscriptSegment(start=0.0, end=1.0, text="完整管线")


class TestBackendSelection(unittest.TestCase):
    def test_cli_defaults_to_fully_offline_local_backend(self) -> None:
        args = build_parser().parse_args(["transcribe", "in.wav", "-o", "out.jsonl"])
        self.assertEqual(args.backend, "local")
        self.assertEqual(args.diarizer, "auto")
        self.assertEqual(args.whisper_model, "small")

    def test_cli_backend_alias_remains_compatible(self) -> None:
        args = build_parser().parse_args(
            ["transcribe", "in.wav", "-o", "out.jsonl", "--transcriber", "whisper"]
        )
        self.assertEqual(args.backend, "whisper")

    @mock.patch("builtins.print")
    @mock.patch("voicetrail.cli.run_pipeline")
    @mock.patch("voicetrail.cli.get_transcriber")
    def test_cli_passes_whisper_configuration(
        self,
        get_transcriber: mock.Mock,
        run: mock.Mock,
        _print: mock.Mock,
    ) -> None:
        run.return_value = PipelineSummary(
            input_path=Path("in.wav"),
            output_path=Path("out.jsonl"),
            segment_count=0,
            speakers=(),
            duration=0.0,
        )
        result = main(
            [
                "transcribe",
                "in.wav",
                "-o",
                "out.jsonl",
                "--backend",
                "whisper",
                "--whisper-model",
                "base",
                "--language",
                "zh",
            ]
        )
        self.assertEqual(result, 0)
        get_transcriber.assert_called_once_with("whisper", model_size="base", language="zh")
        self.assertIsNone(run.call_args.kwargs["diarizer"])

    def test_single_diarizer_is_registered(self) -> None:
        self.assertIsInstance(get_diarizer("single"), SingleSpeakerDiarizer)


class TestWhisperConfiguration(unittest.TestCase):
    def test_cpu_int8_cache_and_streaming_contract(self) -> None:
        fake_module = types.ModuleType("faster_whisper")
        fake_module.WhisperModel = _FakeWhisperModel
        with tempfile.TemporaryDirectory() as tmp:
            with (
                mock.patch.dict(os.environ, {ALLOW_ENV: "1"}),
                mock.patch.dict(sys.modules, {"faster_whisper": fake_module}),
                mock.patch("voicetrail.backends.whisper.model_cache_dir", return_value=Path(tmp)),
            ):
                transcriber = WhisperTranscriber(language="zh")
                segments = transcriber.transcribe(Path("input.wav"))
                self.assertFalse(hasattr(segments, "__len__"))
                self.assertEqual(list(segments), [TranscriptSegment(0.0, 1.0, "离线伪转写")])

        self.assertEqual(_FakeWhisperModel.init_kwargs["model_size"], "small")
        self.assertEqual(_FakeWhisperModel.init_kwargs["device"], "cpu")
        self.assertEqual(_FakeWhisperModel.init_kwargs["compute_type"], "int8")
        self.assertEqual(_FakeWhisperModel.init_kwargs["download_root"], tmp)
        self.assertEqual(_FakeWhisperModel.transcribe_kwargs["language"], "zh")
        self.assertTrue(_FakeWhisperModel.transcribe_kwargs["vad_filter"])


class TestSingleSpeakerFallback(unittest.TestCase):
    def test_single_diarizer_covers_wav_duration(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            wav = Path(tmp) / "one.wav"
            _write_wav(wav, seconds=1.5)
            turns = SingleSpeakerDiarizer().diarize(wav)
        self.assertEqual(len(turns), 1)
        self.assertEqual(turns[0].speaker, SINGLE_SPEAKER)
        self.assertAlmostEqual(turns[0].end, 1.5)

    def test_whisper_pipeline_falls_back_when_pyannote_unavailable(self) -> None:
        logger = logging.getLogger("voicetrail.test_backend_fallback")
        with tempfile.TemporaryDirectory() as tmp:
            wav = Path(tmp) / "input.wav"
            output = Path(tmp) / "transcript.jsonl"
            _write_wav(wav)
            with (
                mock.patch(
                    "voicetrail.pipeline.get_diarizer",
                    side_effect=RuntimeError("模拟 pyannote 不可用"),
                ) as factory,
                self.assertLogs(logger, level="WARNING") as captured,
            ):
                summary = run_pipeline(
                    wav,
                    output,
                    transcriber=_FakeWhisperTranscriber(),
                    logger=logger,
                )
            records = [json.loads(line) for line in output.read_text(encoding="utf-8").splitlines()]

        factory.assert_called_once_with("pyannote")
        self.assertTrue(any("单说话人模式" in line for line in captured.output))
        self.assertEqual(summary.segment_count, 1)
        self.assertEqual(summary.speakers, (SINGLE_SPEAKER,))
        self.assertEqual(records[0]["speaker"], SINGLE_SPEAKER)
        self.assertEqual(records[0]["text"], "完整管线")


if __name__ == "__main__":
    unittest.main()
