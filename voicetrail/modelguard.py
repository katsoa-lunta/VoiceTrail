"""真实模型访问护栏：默认禁止加载真实模型与下载权重。

与 tests/_bootstrap.py 的 socket 级补丁配套，构成完整护栏：
即使本机缓存里有权重，默认路径也走不通；确需真实模型时显式设
VOICETRAIL_TESTS_ALLOW_MODELS=1（慢，且 CI 不跑这条路径）。
"""

from __future__ import annotations

import os

ALLOW_ENV = "VOICETRAIL_TESTS_ALLOW_MODELS"


class ModelAccessBlocked(RuntimeError):
    """测试护栏生效期间访问真实模型会抛出此异常。"""


def models_allowed() -> bool:
    """是否显式放行真实模型（默认不放行）。"""
    return os.environ.get(ALLOW_ENV) == "1"


def ensure_models_allowed(feature: str) -> None:
    """未放行时拦截真实模型相关操作，并给出中文指引。"""
    if not models_allowed():
        raise ModelAccessBlocked(
            f"护栏已拦截：{feature}被禁止。默认禁止一切真实模型下载与加载；"
            f"如确需使用，请显式设置环境变量 {ALLOW_ENV}=1（仅本地，CI 不走此路径）。"
        )
