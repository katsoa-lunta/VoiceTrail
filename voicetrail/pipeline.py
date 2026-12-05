"""管线编排：音频 → 解码 → 分段转写 → 说话人分离 → 合并产出 JSONL。

整条管线对转写结果零整段缓存：转写是惰性迭代器，合并是生成器，
落盘随产随写；唯一整体持有的是说话人分段（数量极小）。
"""

from __future__ import annotations

import logging
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

from .backends import get_diarizer, get_transcriber
from .backends.single import SingleSpeakerDiarizer
from .decode import decoded_wav_path
from .diarize import Diarizer
from .logging_utils import get_logger, log_segment
from .merge import MergedSegment, merge_segments, write_jsonl_file
from .transcribe import Transcriber, TranscriptSegment


@dataclass(frozen=True)
class PipelineSummary:
    """一次管线运行的摘要（不含任何转写文本，可安全打印）。"""

    input_path: Path
    output_path: Path
    segment_count: int
    speakers: tuple[str, ...]
    duration: float


def _automatic_diarizer(transcriber: Transcriber, logger: logging.Logger) -> Diarizer:
    """为转写后端选择分离器；真实转写在 pyannote 不可用时明确降级。"""
    if transcriber.name != "whisper":
        return get_diarizer("local")
    try:
        return get_diarizer("pyannote")
    except Exception as exc:
        # 自动路径允许缺依赖、未授权或模型不可用；显式选择 pyannote 时仍原样报错。
        logger.warning(
            "pyannote 不可用（%s），已降级为单说话人模式；不执行声纹分离。",
            type(exc).__name__,
        )
        return SingleSpeakerDiarizer()


def run_pipeline(
    input_path: str | Path,
    output_path: str | Path,
    transcriber: Transcriber | None = None,
    diarizer: Diarizer | None = None,
    temp_dir: str | Path | None = None,
    logger: logging.Logger | None = None,
) -> PipelineSummary:
    """跑完整管线并返回摘要。

    默认使用本地确定性后端。whisper 后端未显式传 diarizer 时，依次尝试
    pyannote、单说话人降级；真实模型加载受模型护栏约束（默认拦截）。
    """
    input_path = Path(input_path)
    output_path = Path(output_path)
    logger = logger or get_logger()
    transcriber = transcriber or get_transcriber("local")
    diarizer = diarizer or _automatic_diarizer(transcriber, logger)

    speakers: set[str] = set()
    duration = 0.0

    with decoded_wav_path(input_path, temp_dir=temp_dir) as wav_path:
        diarization = diarizer.diarize(wav_path)
        segments = transcriber.transcribe(wav_path)
        merged = merge_segments(segments, diarization)

        def observed() -> Iterator[MergedSegment]:
            # 逐段做脱敏日志与摘要累计，不持有任何分段副本。
            nonlocal duration
            for seg in merged:
                log_segment(logger, TranscriptSegment(seg.start, seg.end, seg.text))
                speakers.add(seg.speaker)
                duration = max(duration, seg.end)
                yield seg

        count = write_jsonl_file(output_path, observed())

    return PipelineSummary(
        input_path=input_path,
        output_path=output_path,
        segment_count=count,
        speakers=tuple(sorted(speakers)),
        duration=round(duration, 3),
    )
