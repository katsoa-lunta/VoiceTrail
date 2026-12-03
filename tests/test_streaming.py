"""流式落盘用例：分段必须随产随写，禁止把整条音频结果攒在内存再写。

核心思路：伪后端在被索取第 2 段时，检查第 1 段是否已经写进 sink。
如果实现退化为"先攒齐再写"，这个检查立刻失败，用例变红。
"""

from __future__ import annotations

import io
import json
import unittest
from collections.abc import Iterator
from pathlib import Path

import _bootstrap
from voicetrail.backends.local import LocalTranscriber
from voicetrail.diarize import DiarSegment
from voicetrail.merge import MergedSegment, merge_segments, write_jsonl_stream
from voicetrail.transcribe import TranscriptSegment


class _RecordingWriter(io.StringIO):
    """记录每次 write 调用，用于证明落盘与产段是交错进行的。"""

    def __init__(self) -> None:
        super().__init__()
        self.writes: list[str] = []

    def write(self, s: str) -> int:
        self.writes.append(s)
        return super().write(s)


class _ProbeBackend:
    """伪转写后端：被索取第 2 段时断言第 1 段已经落盘。"""

    def __init__(self, recorder: _RecordingWriter) -> None:
        self.recorder = recorder
        self.checked = False

    def transcribe(self, wav_path: Path) -> Iterator[TranscriptSegment]:
        for index in range(5):
            if index == 1:
                # 第二段被索取时第一段必须已经写出，否则就是在攒内存。
                assert self.recorder.writes, "第一段尚未落盘，流式约束被破坏"
                self.checked = True
            yield TranscriptSegment(start=float(index), end=float(index + 1), text=f"第{index}段")


class TestStreamingSink(unittest.TestCase):
    def test_segments_written_as_produced(self) -> None:
        recorder = _RecordingWriter()
        backend = _ProbeBackend(recorder)
        merged = merge_segments(
            backend.transcribe(Path("unused.wav")),
            [DiarSegment(0.0, 5.0, "SPEAKER_00")],
        )
        count = write_jsonl_stream(recorder, merged)
        self.assertEqual(count, 5)
        self.assertTrue(backend.checked, "探针未触发交错检查")
        lines = recorder.getvalue().strip().splitlines()
        self.assertEqual(len(lines), 5)

    def test_jsonl_lines_parseable(self) -> None:
        recorder = _RecordingWriter()
        segments = [
            MergedSegment(0.0, 1.0, "SPEAKER_00", "你好"),
            MergedSegment(1.0, 2.0, "SPEAKER_01", "再见"),
        ]
        count = write_jsonl_stream(recorder, segments)
        self.assertEqual(count, 2)
        records = [json.loads(line) for line in recorder.getvalue().splitlines()]
        self.assertEqual(records[0]["speaker"], "SPEAKER_00")
        self.assertEqual(records[1]["text"], "再见")

    def test_local_transcriber_is_lazy(self) -> None:
        gen = LocalTranscriber().transcribe(
            Path(_bootstrap.FIXTURE_DIR) / "dialog_standard_normal_16000.wav"
        )
        self.assertFalse(hasattr(gen, "__len__"), "转写结果应是迭代器而非列表")
        first = next(iter(gen))
        self.assertIsNotNone(first.text)


if __name__ == "__main__":
    unittest.main()
