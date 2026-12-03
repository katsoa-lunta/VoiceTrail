"""转写后端接口与数据结构。

分段转写必须以惰性迭代器流式产出结果：1 小时音频 ≈ 数万 token，
把整条结果攒在内存再写就是 OOM 预约。
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol


@dataclass(frozen=True)
class TranscriptSegment:
    """一段带时间轴的转写文本。"""

    start: float
    end: float
    text: str


class Transcriber(Protocol):
    """转写后端协议：分段转写并流式产出。"""

    name: str

    def transcribe(self, wav_path: Path) -> Iterable[TranscriptSegment]:
        """返回惰性迭代器，逐段产出转写结果，供管线流式落盘。"""
        ...
