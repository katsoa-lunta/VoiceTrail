"""本地确定性后端：从合成 fixture 的元数据块解析转写与分离结果。

这是默认后端，纯标准库实现，全程离线、无第三方依赖、无真实模型。
它让全部测试在无网无模型环境下可复现通过；真实模型后端见
whisper.py / pyannote.py，默认不启用。
"""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

from ..diarize import DiarSegment
from ..fixture import read_metadata
from ..transcribe import TranscriptSegment


class LocalTranscriber:
    """本地确定性转写后端：逐段惰性产出元数据里的逐字稿。"""

    name = "local"

    def transcribe(self, wav_path: Path) -> Iterator[TranscriptSegment]:
        # 惰性迭代器：直到被消费才读取文件，配合管线流式落盘。
        metadata = read_metadata(wav_path)
        for seg in metadata["segments"]:
            yield TranscriptSegment(
                start=float(seg["start"]),
                end=float(seg["end"]),
                text=str(seg["text"]),
            )


class LocalDiarizer:
    """本地确定性分离后端：解析元数据里的说话人分段。"""

    name = "local"

    def diarize(self, wav_path: Path) -> list[DiarSegment]:
        metadata = read_metadata(wav_path)
        return [
            DiarSegment(
                start=float(seg["start"]),
                end=float(seg["end"]),
                speaker=str(seg["speaker"]),
            )
            for seg in metadata["diarization"]
        ]
