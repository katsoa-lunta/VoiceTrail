"""faster-whisper 转写后端（可选增强路径，默认不启用）。

真实模型权重不进仓库：首次运行下载到模型缓存目录（见 cache.py）。
GPU 不是必需的，有 CUDA 自动用，没有回退 CPU 量化推理。
默认环境（含 CI）不安装 faster-whisper，本模块也不会被触发；
即使装了，模型加载仍受 modelguard 护栏约束。
"""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

from ..cache import model_cache_dir
from ..modelguard import ensure_models_allowed
from ..transcribe import TranscriptSegment


class WhisperTranscriber:
    """faster-whisper 转写后端：CTranslate2 量化推理，分段流式产出。"""

    name = "whisper"

    def __init__(self, model_size: str = "small") -> None:
        ensure_models_allowed("faster-whisper 模型加载")
        try:
            from faster_whisper import WhisperModel
        except ImportError as exc:
            raise RuntimeError(
                "未安装 faster-whisper，请先执行：pip install voicetrail[asr]"
            ) from exc
        self._model = WhisperModel(model_size, download_root=str(model_cache_dir()))

    def transcribe(self, wav_path: Path) -> Iterator[TranscriptSegment]:
        # faster-whisper 的 segments 本身就是惰性迭代器，保持流式语义。
        segments, _info = self._model.transcribe(str(wav_path))
        for seg in segments:
            yield TranscriptSegment(
                start=float(seg.start), end=float(seg.end), text=seg.text.strip()
            )
