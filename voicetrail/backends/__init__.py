"""后端注册表：按名称装配转写 / 分离后端。

默认后端是本地确定性实现（local）；真实模型后端（whisper / pyannote）
仅在显式安装可选依赖并通过模型护栏时才可用。
"""

from __future__ import annotations

from ..diarize import Diarizer
from ..transcribe import Transcriber


def get_transcriber(name: str = "local") -> Transcriber:
    """按名称装配转写后端。"""
    if name == "local":
        from .local import LocalTranscriber

        return LocalTranscriber()
    if name == "whisper":
        from .whisper import WhisperTranscriber

        return WhisperTranscriber()
    raise ValueError(f"未知转写后端：{name}（可选：local / whisper）")


def get_diarizer(name: str = "local") -> Diarizer:
    """按名称装配说话人分离后端。"""
    if name == "local":
        from .local import LocalDiarizer

        return LocalDiarizer()
    if name == "pyannote":
        from .pyannote import PyannoteDiarizer

        return PyannoteDiarizer()
    raise ValueError(f"未知分离后端：{name}（可选：local / pyannote）")
