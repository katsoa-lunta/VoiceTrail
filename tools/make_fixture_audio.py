"""生成合成测试音频 fixtures（红线要求的唯一音频来源）。

仓库只允许合成音频。真实 TTS 不可得时，用纯标准库程序合成简易波形：
按说话人分配不同基频的调制正弦音，切换处留白；逐字稿、说话人分段与
切换时刻作为元数据块（vts1）写进 WAV。同一种子逐字节可复现。
用法：python tools/make_fixture_audio.py
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

# 脚本直接运行时 sys.path 不含项目根，需要补一步才能 import 包。
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from voicetrail.decode import AMR_MAGIC, SILK_MAGIC  # noqa: E402
from voicetrail.fixture import build_wav_bytes, synthesize_pcm  # noqa: E402

FIXTURE_DIR = Path(__file__).resolve().parent.parent / "tests" / "fixtures" / "audio"

_DIALOGUE_TEMPLATE = [
    ("SPEAKER_00", "喂，今天晚上要不要一起吃饭？"),
    ("SPEAKER_01", "好啊，我刚下班，七点能到。"),
    ("SPEAKER_00", "那就老地方，我先把位子订了。"),
    ("SPEAKER_01", "行，我路上可能要堵一会儿。"),
    ("SPEAKER_00", "不着急，我点了你爱吃的那个菜。"),
    ("SPEAKER_01", "哈哈，那我可得快点过去了。"),
]

# 三说话人变体：验证分离结果能区分多于两位说话人。
_WIDE_DIALOGUE = [
    ("SPEAKER_00", "现在开始今天的例会。"),
    ("SPEAKER_01", "我先同步一下进度。"),
    ("SPEAKER_02", "我补充一个风险点。"),
    ("SPEAKER_01", "收到，那我这边调整排期。"),
    ("SPEAKER_00", "好，散会。"),
]

# 每个字约 0.35 秒的基础语速；语速变体按系数缩放所有时长与间隙。
BASE_SECONDS_PER_CHAR = 0.35
SPEED_SCALE = {"normal": 1.0, "fast": 0.72}


def build_metadata(
    accent: str,
    speed: str,
    sample_rate: int,
    seed: int,
    dialogue: list[tuple[str, str]],
) -> dict:
    """按变体参数生成元数据：逐字稿、说话人分段与切换时刻。"""
    scale = SPEED_SCALE[speed]
    gap = 0.3 * scale
    cursor = 0.6  # 开头留 0.6 秒静音，模拟真实语音消息的头前空白
    segments = []
    diarization = []
    for speaker, text in dialogue:
        duration = max(0.9, len(text) * BASE_SECONDS_PER_CHAR * scale)
        start = round(cursor, 3)
        end = round(cursor + duration, 3)
        segments.append({"start": start, "end": end, "text": text})
        diarization.append({"start": start, "end": end, "speaker": speaker})
        cursor = end + gap
    switch_points = [
        curr["start"]
        for prev, curr in zip(diarization, diarization[1:])
        if prev["speaker"] != curr["speaker"]
    ]
    return {
        "version": 1,
        "variant": {"accent": accent, "speed": speed, "sample_rate": sample_rate},
        "language": "zh",
        "seed": seed,
        "segments": segments,
        "diarization": diarization,
        "switch_points": switch_points,
    }


def write_fixture(path: Path, metadata: dict) -> None:
    """合成波形并连同元数据写入 WAV fixture。"""
    pcm = synthesize_pcm(metadata)
    wav = build_wav_bytes(metadata["variant"]["sample_rate"], pcm, metadata)
    path.write_bytes(wav)


def main() -> None:
    parser = argparse.ArgumentParser(description="生成合成测试音频 fixtures")
    parser.add_argument("--out", type=Path, default=FIXTURE_DIR, help="输出目录")
    args = parser.parse_args()
    out = args.out
    out.mkdir(parents=True, exist_ok=True)

    written: list[Path] = []
    seed = 20240501
    variants: list[tuple[str, str, int, list[tuple[str, str]]]] = []
    for accent in ("standard", "southern"):
        for speed in ("normal", "fast"):
            for sample_rate in (16000, 8000):
                variants.append((accent, speed, sample_rate, _DIALOGUE_TEMPLATE))
    variants.append(("standard", "normal", 44100, _WIDE_DIALOGUE))

    for accent, speed, sample_rate, dialogue in variants:
        metadata = build_metadata(accent, speed, sample_rate, seed, dialogue)
        name = f"dialog_{accent}_{speed}_{sample_rate}.wav"
        write_fixture(out / name, metadata)
        written.append(out / name)
        seed += 1

    # silk/amr 伪编码 fixture：魔数 + WAV 载荷，用于解码管线的临时文件测试。
    base = build_metadata("standard", "normal", 16000, seed, _DIALOGUE_TEMPLATE)
    pcm = synthesize_pcm(base)
    wav = build_wav_bytes(16000, pcm, base)
    for name, magic in (("sample.silk", SILK_MAGIC), ("sample.amr", AMR_MAGIC)):
        (out / name).write_bytes(magic + wav)
        written.append(out / name)

    for path in written:
        print(f"已生成 {path}")


if __name__ == "__main__":
    main()
