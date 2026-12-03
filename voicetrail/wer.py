"""WER 计算：混合中英文分词 + 编辑距离。

转写质量基线用例（tests/test_wer_baseline.py）依赖本模块判定 WER 上限。
"""

from __future__ import annotations

import re

# 英文连续字母数字算作一个 token，CJK 逐字一个 token，标点与空白丢弃。
# 中文逐字对齐 CER 口径，避免中文场景下整句只有一个“词”导致 WER 失真。
_TOKEN_RE = re.compile(r"[a-zA-Z0-9]+|[\u4e00-\u9fff]")


def tokenize(text: str) -> list[str]:
    """把文本切成 WER 计算用的 token 序列（英文按词、中文按字）。"""
    return [match.group(0).lower() for match in _TOKEN_RE.finditer(text)]


def edit_distance(a: list[str], b: list[str]) -> int:
    """标准动态规划编辑距离，按行滚动内存。"""
    if len(a) < len(b):
        a, b = b, a
    previous = list(range(len(b) + 1))
    for i, x in enumerate(a, start=1):
        current = [i]
        for j, y in enumerate(b, start=1):
            cost = 0 if x == y else 1
            current.append(min(current[-1] + 1, previous[j] + 1, previous[j - 1] + cost))
        previous = current
    return previous[-1]


def wer(reference: str, hypothesis: str) -> float:
    """词/字错误率：编辑距离 / 参考序列长度；参考为空时约定 0 或 1。"""
    ref = tokenize(reference)
    if not ref:
        return 0.0 if not tokenize(hypothesis) else 1.0
    return edit_distance(ref, tokenize(hypothesis)) / len(ref)
