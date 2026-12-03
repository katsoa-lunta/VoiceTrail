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


def run_pipeline(
    input_path: str | Path,
    output_path: str | Path,
    transcriber: Transcriber | None = None,
    diarizer: Diarizer | None = None,
    temp_dir: str | Path | None = None,
    logger: logging.Logger | None = None,
) -> PipelineSummary:
    """跑完整管线并返回摘要。

    默认使用本地确定性后端；传 whisper / pyannote 后端会走真实模型，
    受模型护栏约束（默认拦截）。
    """
    input_path = Path(input_path)
    output_path = Path(output_path)
    logger = logger or get_logger()
    transcriber = transcriber or get_transcriber("local")
    diarizer = diarizer or get_diarizer("local")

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
