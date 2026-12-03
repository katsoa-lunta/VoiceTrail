"""合成测试音频的容器格式：合法 PCM WAV + 内嵌 JSON 元数据块。

本模块是隐私红线的技术基础：仓库里只允许出现由 ``tools/make_fixture_audio.py``
程序合成的测试音频。fixture 是带自定义 RIFF 块（``vts1``）的 WAV 文件，元数据里
带逐字稿、说话人分段与切换时刻，本地确定性后端从这里解析转写与分离结果。
真实音频没有元数据块，会在 ``read_metadata`` 处被明确拒绝。
"""

from __future__ import annotations

import json
import math
import random
import struct
from dataclasses import dataclass
from pathlib import Path

METADATA_CHUNK_ID = b"vts1"
METADATA_VERSION = 1

# 口音只改变合成波形里说话人基频的偏移系数，模拟不同音色；
# 切换时刻与逐字稿不受口音影响，保证测试可判定。
ACCENT_SHIFT = {"standard": 1.0, "southern": 1.08}

# 说话人基频按出场顺序分配，间隔足够大，保证任何采样率下都可区分。
BASE_FREQ_HZ = 220.0
FREQ_STEP_HZ = 110.0


class FixtureFormatError(ValueError):
    """fixture 容器不合法（不是 WAV、缺 fmt 块或缺元数据块）时抛出。"""


@dataclass(frozen=True)
class WavData:
    """解析后的 WAV 容器：采样率、PCM 载荷与可选元数据。"""

    sample_rate: int
    pcm: bytes
    metadata: dict | None


def _chunk(chunk_id: bytes, payload: bytes) -> bytes:
    # RIFF 要求块按 2 字节对齐，奇数长度补一个零字节。
    pad = b"\x00" if len(payload) % 2 else b""
    return chunk_id + struct.pack("<I", len(payload)) + payload + pad


def build_wav_bytes(sample_rate: int, pcm: bytes, metadata: dict | None) -> bytes:
    """把 PCM 载荷与元数据打包成完整 RIFF/WAV 字节串（16-bit 单声道）。"""
    fmt = struct.pack("<HHIIHH", 1, 1, sample_rate, sample_rate * 2, 2, 16)
    chunks = [_chunk(b"fmt ", fmt), _chunk(b"data", pcm)]
    if metadata is not None:
        # sort_keys 保证同一内容生成逐字节一致的 fixture，回归用例可直接比对字节。
        payload = json.dumps(metadata, ensure_ascii=False, sort_keys=True).encode("utf-8")
        chunks.append(_chunk(METADATA_CHUNK_ID, payload))
    body = b"WAVE" + b"".join(chunks)
    return b"RIFF" + struct.pack("<I", len(body)) + body


def read_wav(path: str | Path) -> WavData:
    """解析 RIFF/WAV 容器，返回采样率、PCM 载荷与元数据（若有）。"""
    data = Path(path).read_bytes()
    if len(data) < 12 or data[:4] != b"RIFF" or data[8:12] != b"WAVE":
        raise FixtureFormatError(f"不是合法的 WAV 文件：{path}")
    sample_rate: int | None = None
    pcm = b""
    metadata: dict | None = None
    offset = 12
    while offset + 8 <= len(data):
        chunk_id = data[offset : offset + 4]
        (size,) = struct.unpack("<I", data[offset + 4 : offset + 8])
        payload = data[offset + 8 : offset + 8 + size]
        if chunk_id == b"fmt " and len(payload) >= 16:
            fields = struct.unpack("<HHIIHH", payload[:16])
            sample_rate = fields[2]
        elif chunk_id == b"data":
            pcm = payload
        elif chunk_id == METADATA_CHUNK_ID:
            metadata = json.loads(payload.decode("utf-8"))
        offset += 8 + size + (size % 2)
    if sample_rate is None:
        raise FixtureFormatError(f"WAV 缺少 fmt 块：{path}")
    return WavData(sample_rate=sample_rate, pcm=pcm, metadata=metadata)


def read_metadata(path: str | Path) -> dict:
    """读取合成 fixture 的元数据；缺失即视为非合成音频，拒绝处理。"""
    wav = read_wav(path)
    if wav.metadata is None:
        raise FixtureFormatError(
            f"音频缺少合成元数据块（{METADATA_CHUNK_ID.decode()}）：{path}，不予处理"
        )
    return wav.metadata


def duration_seconds(wav: WavData) -> float:
    """16-bit 单声道 PCM 的时长（秒）。"""
    return len(wav.pcm) / 2 / wav.sample_rate


def synthesize_pcm(metadata: dict) -> bytes:
    """按元数据程序合成简易波形：每个说话人一段调制正弦音，间隔处留白。

    波形内容不参与正确性判定（转写与分离结果来自元数据），但必须是
    合法可解码的音频，让整条解码管线真实走一遍。合成由 metadata["seed"]
    驱动，同一输入逐字节可复现。
    """
    variant = metadata["variant"]
    sample_rate = int(variant["sample_rate"])
    accent_shift = ACCENT_SHIFT.get(variant.get("accent", "standard"), 1.0)
    diarization = metadata["diarization"]
    rng = random.Random(metadata["seed"])

    speaker_order: list[str] = []
    for turn in diarization:
        if turn["speaker"] not in speaker_order:
            speaker_order.append(turn["speaker"])

    total_end = max(float(turn["end"]) for turn in diarization) + 0.5
    total = int(total_end * sample_rate)
    samples = [0.0] * total

    for turn in diarization:
        index = speaker_order.index(turn["speaker"])
        base_freq = (BASE_FREQ_HZ + index * FREQ_STEP_HZ) * accent_shift
        start_i = int(float(turn["start"]) * sample_rate)
        end_i = min(int(float(turn["end"]) * sample_rate), total)
        phase = 0.0
        for i in range(start_i, end_i):
            t = (i - start_i) / sample_rate
            # 8 Hz 振幅门控模拟“音节”节奏，避免听起来像连续纯音。
            gate = 0.5 + 0.5 * math.sin(2 * math.pi * 8 * t)
            jitter = rng.uniform(-2.0, 2.0)
            phase += 2 * math.pi * (base_freq + jitter) / sample_rate
            # 10 ms 淡入淡出，防止爆音。
            fade_len = max(1, int(0.01 * sample_rate))
            env = min(1.0, min(i - start_i, end_i - i) / fade_len)
            samples[i] += 0.6 * env * gate * math.sin(phase)

    out = bytearray()
    for value in samples:
        clipped = max(-1.0, min(1.0, value))
        out += struct.pack("<h", int(clipped * 32767))
    return bytes(out)
