"""合成音频基准：转写速度相对实时倍速（CPU 底线 2 倍实时）。

默认用本地确定性后端跑离线基准；传 --backend whisper 可在本地对真实模型
做基准（受模型护栏约束，需显式放行）。
用法：python tools/benchmark.py [--duration 60] [--backend local]
"""

from __future__ import annotations

import argparse
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from voicetrail.backends import get_diarizer, get_transcriber  # noqa: E402
from voicetrail.fixture import build_wav_bytes, synthesize_pcm  # noqa: E402
from voicetrail.merge import merge_segments  # noqa: E402


def bench_metadata(duration_seconds: float, sample_rate: int) -> dict:
    """构造基准用的合成元数据：两名说话人轮流发言，凑满目标时长。"""
    segments = []
    diarization = []
    cursor = 0.0
    index = 0
    while cursor < duration_seconds:
        speaker = f"SPEAKER_{index % 2:02d}"
        end = cursor + 4.0
        start_r = round(cursor, 3)
        end_r = round(end, 3)
        segments.append({"start": start_r, "end": end_r, "text": "基准测试语句，用于计时。"})
        diarization.append({"start": start_r, "end": end_r, "speaker": speaker})
        cursor = end + 0.3
        index += 1
    return {
        "version": 1,
        "variant": {"accent": "standard", "speed": "normal", "sample_rate": sample_rate},
        "language": "zh",
        "seed": 7,
        "segments": segments,
        "diarization": diarization,
        "switch_points": [d["start"] for d in diarization[1:]],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="合成音频转写基准")
    parser.add_argument("--duration", type=float, default=60.0, help="合成音频时长（秒）")
    parser.add_argument("--backend", default="local", choices=["local", "whisper"])
    args = parser.parse_args()

    metadata = bench_metadata(args.duration, 16000)
    pcm = synthesize_pcm(metadata)
    wav = build_wav_bytes(16000, pcm, metadata)
    audio_seconds = max(seg["end"] for seg in metadata["segments"])

    with tempfile.TemporaryDirectory(prefix="voicetrail_bench_") as tmp:
        wav_path = Path(tmp) / "bench.wav"
        wav_path.write_bytes(wav)
        transcriber = get_transcriber(args.backend)
        diarizer = get_diarizer("local")
        t0 = time.perf_counter()
        segments = list(
            merge_segments(transcriber.transcribe(wav_path), diarizer.diarize(wav_path))
        )
        elapsed = time.perf_counter() - t0

    factor = audio_seconds / elapsed if elapsed > 0 else float("inf")
    print(f"后端：{transcriber.name}，分段数：{len(segments)}")
    print(f"音频时长 {audio_seconds:.1f} 秒，转写耗时 {elapsed:.3f} 秒，实时倍速 {factor:.1f}x")
    print("结论：" + ("达标（≥ 2 倍实时）" if factor >= 2 else "未达标（< 2 倍实时）"))


if __name__ == "__main__":
    main()
