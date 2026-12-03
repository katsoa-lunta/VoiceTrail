"""测试护栏：默认无条件禁止一切真实网络调用与真实模型下载。

- socket 级补丁：屏蔽一切非回环地址的对外连接（回环 127.0.0.1 留给
  本地 Web 界面的回环用例，不算真实网络）；
- 真实模型加载由 voicetrail.modelguard 用同一环境变量把关，
  即使本机缓存里有权重也走不通。

确实要跑真实模型时显式设 VOICETRAIL_TESTS_ALLOW_MODELS=1
（慢，且 CI 不跑这条路径，本地跑完在 PR 里贴结果）。
"""

from __future__ import annotations

import os
import socket

ALLOW_ENV = "VOICETRAIL_TESTS_ALLOW_MODELS"
_LOOPBACK_HOSTS = {"127.0.0.1", "localhost", "::1"}

FIXTURE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures", "audio")


class NetworkDisabledError(RuntimeError):
    """测试护栏：非回环网络连接被拦截时抛出。"""


def _is_loopback(address: object) -> bool:
    if isinstance(address, tuple) and address:
        return address[0] in _LOOPBACK_HOSTS
    return False


if os.environ.get(ALLOW_ENV) != "1":
    _original_connect = socket.socket.connect

    def _guarded_connect(self, address):
        if _is_loopback(address):
            return _original_connect(self, address)
        raise NetworkDisabledError(
            f"测试护栏已拦截网络连接：{address!r}。如确需真实网络/模型，显式设置 {ALLOW_ENV}=1。"
        )

    socket.socket.connect = _guarded_connect
