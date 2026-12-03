"""说话人分离接口与数据结构。"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Protocol


@dataclass(frozen=True)
class DiarSegment:
    """一段带时间轴的说话人归属。"""

    start: float
    end: float
    speaker: str


class Diarizer(Protocol):
    """说话人分离后端协议。"""

    name: str

    def diarize(self, wav_path: Path) -> list[DiarSegment]:
        """返回整段音频的说话人分段（分段数量有限，可以整体持有）。"""
        ...


def switch_points(segments: list[DiarSegment]) -> list[float]:
    """相邻分段说话人不同的边界时刻，即说话人切换点。"""
    points: list[float] = []
    for prev, curr in zip(segments, segments[1:]):
        if prev.speaker != curr.speaker:
            points.append(curr.start)
    return points
