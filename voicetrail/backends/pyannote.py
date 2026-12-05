"""pyannote 说话人分离后端（可选增强路径，默认不启用）。

真实模型权重不进仓库，模型加载受 modelguard 护栏约束。pyannote 的受限模型需要
Hugging Face 授权 token，从 HF_TOKEN 环境变量读取；token 不写入配置或日志。
声纹 embedding 与聚类结果是敏感生物特征，本后端只产出分段
(start, end, speaker)，绝不把 embedding 写盘或入库。
"""

from __future__ import annotations

import os
from pathlib import Path

from ..cache import model_cache_dir
from ..diarize import DiarSegment
from ..modelguard import ensure_models_allowed


class PyannoteDiarizer:
    """pyannote 分离后端：输出分段时间轴与说话人标签。"""

    name = "pyannote"

    def __init__(self, model_name: str = "pyannote/speaker-diarization-3.1") -> None:
        ensure_models_allowed("pyannote 模型加载")
        try:
            from pyannote.audio import Pipeline as _DiarPipeline
        except ImportError as exc:
            raise RuntimeError(
                "未安装 pyannote-audio，请先执行：pip install voicetrail[diarization]"
            ) from exc

        token = os.environ.get("HF_TOKEN")
        if not token:
            raise RuntimeError(
                "pyannote 需要 Hugging Face 授权：接受模型条款后，将访问令牌配置到 HF_TOKEN"
            )
        self._pipeline = _DiarPipeline.from_pretrained(
            model_name,
            use_auth_token=token,
            cache_dir=str(model_cache_dir()),
        )

    def diarize(self, wav_path: Path) -> list[DiarSegment]:
        annotation = self._pipeline(str(wav_path))
        segments: list[DiarSegment] = []
        for turn, _, speaker in annotation.itertracks(yield_label=True):
            segments.append(
                DiarSegment(start=float(turn.start), end=float(turn.end), speaker=str(speaker))
            )
        return segments
