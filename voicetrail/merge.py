"""转写分段与说话人分段的合并，以及 JSONL 流式落盘。

合并按“时间重叠最大的说话人”贴标签。转写分段必须逐段消费逐段写出，
禁止攒整条音频的结果——长音频的转写结果在内存里只存在当前一段。
"""

from __future__ import annotations

import json
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import TextIO

from .diarize import DiarSegment
from .transcribe import TranscriptSegment

UNKNOWN_SPEAKER = "UNKNOWN"


@dataclass(frozen=True)
class MergedSegment:
    """带说话人标签的逐字稿分段（JSONL 一行）。"""

    start: float
    end: float
    speaker: str
    text: str

    def to_json(self) -> str:
        # 浮点统一保留三位小数，保证同一输入输出逐字节一致（确定性回归用例依赖）。
        return json.dumps(
            {
                "start": round(self.start, 3),
                "end": round(self.end, 3),
                "speaker": self.speaker,
                "text": self.text,
            },
            ensure_ascii=False,
        )


def _overlap(a_start: float, a_end: float, b_start: float, b_end: float) -> float:
    return max(0.0, min(a_end, b_end) - max(a_start, b_start))


def merge_segments(
    transcript: Iterable[TranscriptSegment], diarization: list[DiarSegment]
) -> Iterator[MergedSegment]:
    """逐段合并：转写流随拉随合并，合并本身不引入额外缓冲。"""
    for seg in transcript:
        best_speaker = UNKNOWN_SPEAKER
        best_overlap = 0.0
        for turn in diarization:
            overlap = _overlap(seg.start, seg.end, turn.start, turn.end)
            if overlap > best_overlap:
                best_overlap = overlap
                best_speaker = turn.speaker
        yield MergedSegment(start=seg.start, end=seg.end, speaker=best_speaker, text=seg.text)


def write_jsonl_stream(out: TextIO, segments: Iterable[MergedSegment]) -> int:
    """流式落盘：拿到一段写一段，返回写出的段数。"""
    count = 0
    for seg in segments:
        out.write(seg.to_json() + "\n")
        out.flush()
        count += 1
    return count


def write_jsonl_file(path: str | Path, segments: Iterable[MergedSegment]) -> int:
    """打开输出文件并流式写入全部分段；自动创建父目录。"""
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as out:
        return write_jsonl_stream(out, segments)
