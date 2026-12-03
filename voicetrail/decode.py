"""音频解码入口：格式探测与 silk/amr → wav 的临时文件管线。

silk/amr 的解码产物是临时中间文件，写完即删；删除失败必须留告警日志，
不允许静默重试（残留文件可能含音频数据，属于安全事件）。
"""

from __future__ import annotations

import logging
import os
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

logger = logging.getLogger("voicetrail.decode")

# 伪编码容器魔数：魔数之后即为完整 WAV 载荷。
# 真实部署时 silk/amr 由外部解码器处理，这里用确定性伪编码让管线离线可测。
SILK_MAGIC = b"VT_SILK3\n"
AMR_MAGIC = b"VT_AMRNB\n"


class DecodeError(Exception):
    """无法识别或解码音频时抛出。"""


def detect_format(path: str | Path) -> str:
    """按魔数识别音频容器，返回 "wav" / "silk" / "amr"。"""
    with open(path, "rb") as fh:
        header = fh.read(12)
    if header[:4] == b"RIFF" and header[8:12] == b"WAVE":
        return "wav"
    if header.startswith(SILK_MAGIC):
        return "silk"
    if header.startswith(AMR_MAGIC):
        return "amr"
    raise DecodeError(f"无法识别的音频格式：{path}（仅支持 silk/amr/wav）")


def decode_payload(payload: bytes, fmt: str) -> bytes:
    """剥离伪编码魔数头，得到 WAV 载荷；缺魔数视为损坏。"""
    magic = SILK_MAGIC if fmt == "silk" else AMR_MAGIC
    if not payload.startswith(magic):
        raise DecodeError(f"{fmt} 文件缺少魔数头，可能已损坏")
    return payload[len(magic) :]


@contextmanager
def decoded_wav_path(path: str | Path, temp_dir: str | Path | None = None) -> Iterator[Path]:
    """产出可供后端消费的 WAV 路径。

    wav 直接透传原路径（不产生临时文件）；silk/amr 解码为临时 WAV，
    消费完毕立刻删除，删除失败留告警日志而不是静默重试。
    """
    fmt = detect_format(path)
    if fmt == "wav":
        yield Path(path)
        return
    payload = Path(path).read_bytes()
    wav_bytes = decode_payload(payload, fmt)
    fd, tmp = tempfile.mkstemp(prefix="voicetrail_", suffix=".wav", dir=temp_dir)
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(wav_bytes)
        yield Path(tmp)
    finally:
        try:
            os.remove(tmp)
        except OSError as exc:
            logger.warning("临时文件 %s 删除失败：%s（请手动清理）", tmp, exc)
