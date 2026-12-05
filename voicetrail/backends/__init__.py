"""后端注册表：按名称装配转写 / 分离后端。

默认后端是本地确定性实现（local）；真实模型后端（whisper / pyannote）
仅在显式安装可选依赖并通过模型护栏时才可用。single 是无声纹分析的
单说话人降级后端，供真实转写在 pyannote 不可用时走完整管线。
"""

from __future__ import annotations

from ..diarize import Diarizer
from ..transcribe import Transcriber
from .whisper import DEFAULT_MODEL_SIZE


def get_transcriber(
    name: str = "local",
    *,
    model_size: str = DEFAULT_MODEL_SIZE,
    language: str | None = None,
) -> Transcriber:
    """按名称装配转写后端；模型参数只对 whisper 生效。"""
    if name == "local":
        from .local import LocalTranscriber

        return LocalTranscriber()
    if name == "whisper":
        from .whisper import WhisperTranscriber

        return WhisperTranscriber(model_size=model_size, language=language)
    raise ValueError(f"未知转写后端：{name}（可选：local / whisper）")


def get_diarizer(name: str = "local") -> Diarizer:
    """按名称装配说话人分离后端。"""
    if name == "local":
        from .local import LocalDiarizer

        return LocalDiarizer()
    if name == "pyannote":
        from .pyannote import PyannoteDiarizer

        return PyannoteDiarizer()
    if name == "single":
        from .single import SingleSpeakerDiarizer

        return SingleSpeakerDiarizer()
    raise ValueError(f"未知分离后端：{name}（可选：local / pyannote / single）")
