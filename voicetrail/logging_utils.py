"""日志脱敏工具：日志里只允许出现内容指纹，绝不允许出现转写文本。

日志打印转写文本属于安全事件（见 SECURITY.md）。对账需要可追溯性，
因此用 SHA-256 前 8 位做指纹：足以核对同一内容，又不可逆还原原文。
"""

from __future__ import annotations

import hashlib
import logging

from .transcribe import TranscriptSegment


def get_logger(name: str = "voicetrail") -> logging.Logger:
    """获取项目日志器（未配置 handler 时静默，方便库被嵌入使用）。"""
    return logging.getLogger(name)


def fingerprint(text: str) -> str:
    """取文本 SHA-256 前 8 位作为日志指纹。"""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:8]


def log_segment(logger: logging.Logger, segment: TranscriptSegment) -> None:
    """分段落盘日志：只记录时间轴与指纹，绝不写转写文本。"""
    logger.debug(
        "分段已落盘 [%.3f, %.3f] 指纹=%s 字符数=%d",
        segment.start,
        segment.end,
        fingerprint(segment.text),
        len(segment.text),
    )
