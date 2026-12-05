"""单说话人降级后端：不做声纹分析，只给整段音频贴统一标签。"""

from __future__ import annotations

import wave
from pathlib import Path

from ..diarize import DiarSegment

SINGLE_SPEAKER = "SPEAKER_00"


class SingleSpeakerDiarizer:
    """将整条 WAV 视为一个说话人，供真实转写后端无 pyannote 时使用。"""

    name = "single"

    def diarize(self, wav_path: Path) -> list[DiarSegment]:
        # 只读取 WAV 头与帧数，不解码到内存，也不提取任何声纹特征。
        with wave.open(str(wav_path), "rb") as audio:
            sample_rate = audio.getframerate()
            frames = audio.getnframes()
        if sample_rate <= 0:
            raise ValueError(f"WAV 采样率无效：{wav_path}")
        duration = frames / sample_rate
        return [DiarSegment(start=0.0, end=duration, speaker=SINGLE_SPEAKER)]
