"""模型缓存目录与缓存保留期清理。

真实模型权重不进仓库，首次运行下载到 ``~/.cache/voicetrail/models/``。
保留期策略限制权重在本机的驻留时间，是隐私护栏的一部分。
"""

from __future__ import annotations

import os
import time
from pathlib import Path

DEFAULT_RETENTION_DAYS = 30
CACHE_ENV = "VOICETRAIL_CACHE_DIR"


def model_cache_dir() -> Path:
    """模型缓存根目录，可用环境变量覆盖（测试隔离用）。"""
    override = os.environ.get(CACHE_ENV)
    if override:
        return Path(override)
    return Path.home() / ".cache" / "voicetrail" / "models"


def cleanup_cache(
    cache_dir: Path | None = None,
    retention_days: int = DEFAULT_RETENTION_DAYS,
    now: float | None = None,
) -> list[Path]:
    """删除超过保留期的缓存文件，返回被删除的路径列表。

    只清理普通文件，目录结构保留；保留期内的文件原样不动。
    """
    root = cache_dir or model_cache_dir()
    if not root.is_dir():
        return []
    cutoff = (now if now is not None else time.time()) - retention_days * 86400
    removed: list[Path] = []
    for path in sorted(root.rglob("*")):
        if path.is_file() and path.stat().st_mtime < cutoff:
            path.unlink()
            removed.append(path)
    return removed
