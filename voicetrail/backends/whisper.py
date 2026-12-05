"""faster-whisper 真实转写后端。

模型权重只写入本机模型缓存目录（见 :mod:`voicetrail.cache`），不会进入仓库。
默认使用适合中文场景的 small 模型，并在 CPU 上以 int8 量化推理；调用方可改用
base/tiny 等模型。faster-whisper 的分段结果保持惰性迭代，供管线逐段落盘。
"""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

from ..cache import model_cache_dir
from ..modelguard import ensure_models_allowed
from ..transcribe import TranscriptSegment

DEFAULT_MODEL_SIZE = "small"


class WhisperTranscriber:
    """faster-whisper 转写后端：本机 CPU int8 推理，分段流式产出。"""

    name = "whisper"

    def __init__(
        self,
        model_size: str = DEFAULT_MODEL_SIZE,
        *,
        language: str | None = None,
    ) -> None:
        ensure_models_allowed("faster-whisper 模型加载")
        try:
            from faster_whisper import WhisperModel
        except ImportError as exc:
            raise RuntimeError(
                "未安装 faster-whisper，请先执行：pip install voicetrail[asr]"
            ) from exc

        # 固定 CPU/int8，避免有无 CUDA 导致结果与性能不可复现；中文单机场景以 small 起步。
        cache_dir = model_cache_dir()
        cache_dir.mkdir(parents=True, exist_ok=True)
        self.model_size = model_size
        self.language = language
        self._model = WhisperModel(
            model_size,
            device="cpu",
            compute_type="int8",
            download_root=str(cache_dir),
        )

    def transcribe(self, wav_path: Path) -> Iterator[TranscriptSegment]:
        """逐段转写 WAV；首次加载时仅下载模型，不上传音频或转写文本。"""
        # segments 是 faster-whisper 的惰性迭代器，不能在这里转成 list。
        segments, _info = self._model.transcribe(
            str(wav_path),
            language=self.language,
            beam_size=5,
            vad_filter=True,
        )
        for seg in segments:
            text = seg.text.strip()
            if text:
                yield TranscriptSegment(
                    start=float(seg.start),
                    end=float(seg.end),
                    text=text,
                )
