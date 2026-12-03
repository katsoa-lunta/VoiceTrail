# 参与开发（VoiceTrail · 语音消息转写分析管线）

VoiceTrail 是**单机自用**的本地工具：把聊天导出里的语音消息在本机转写成文字（faster-whisper），
做说话人分离（pyannote），再交给后续统计与分析。全程离线，音频不出本机。
欢迎 issue 与 PR——但请先读下面几条，能省掉来回。

## 红线：真实音频与声纹都不得入库

音频是生物特征，比文本更敏感。仓库里只允许出现**合成测试音频**
（`tests/fixtures/audio/` 下由 TTS 生成的样本，生成脚本见 `tools/make_fixture_audio.py`）。
以下内容不要出现在提交、截图、日志粘贴或 issue/PR 正文里：

- 真实语音文件（silk/amr/mp3/wav）及其转写文本；
- **声纹 embedding 与聚类结果**——声纹可以跨语料追踪同一个人，按音频同等级对待；
- 真实说话人的性别/年龄/情绪判断结果；
- 由真实音频算出来的数字：音频总时长、转写耗时、WER 实测值、说话人数量；
- `.env`、任何 Key。

`.gitignore` 覆盖了这些**路径**，但它拦不住你手写进文档、注释、提交信息里的**数字**。自查。

## 环境

```bash
python -m venv .venv && . .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
```

- 最低支持 Python 3.10，CI 跑 3.10 / 3.12 / 3.13。
- 转写用 faster-whisper（CTranslate2 量化推理，纯 CPU 可跑），说话人分离用 pyannote。
  **模型权重不进仓库**：首次运行下载到 `~/.cache/voicetrail/models/`，CI 走缓存层。
- GPU 不是必需的；有 CUDA 时自动用，没有就回退 CPU 量化推理。

## 提交前请全跑一遍

```bash
python -m unittest discover -s tests -v     # 与 CI 完全一致的跑法
python -m ruff check .
python -m ruff format --check .
```

- 测试护栏（`tests/_bootstrap.py`）：**默认无条件禁止一切真实网络调用与真实模型下载**，
  即使本机缓存里有权重；确实要跑真实模型时显式设 `VOICETRAIL_TESTS_ALLOW_MODELS=1`
  （慢，且 CI 不跑这条路径，本地跑完在 PR 里贴结果）。
- 新增或修改行为都要带回归用例；**隐私相关改动**（临时音频文件回收、日志脱敏、
  缓存保留期）请带护栏用例，并说明"把修复还原后哪条用例会变红"。

## 转写质量基线（本项目的特有门禁）

`tests/fixtures/audio/` 的合成音频带逐字稿，`test_wer_baseline.py` 对每种口音/语速/采样率
断言 WER 上限。改动模型选型、量化精度、VAD 参数、分段策略任一环节，WER 不得劣化；
有意的变更导致指标变化时，PR 里贴前后对比表。

说话人分离的正确性用 `test_diarization.py` 钉住：合成音频的说话人切换时刻是已知的，
切换点误差中位数不得超过 1.5 秒。

## 长音频与内存

- 分段转写必须**流式落盘**，禁止把整条长音频的转写结果攒在内存里再写
  （1 小时音频 ≈ 数万 token，攒着就是 OOM 预约）。
- 临时解码产物（silk→wav 的中间文件）写完即删，删除失败要留告警日志而不是静默重试。

## 代码风格

- 注释写**为什么**，不写"做了什么"——VAD 阈值、量化精度这类坑留在注释里。
- 面向用户的文案一律中文，且隐私表述必须与实现一致。
- 提交信息用 `type(scope): 中文摘要`（`feat` / `fix` / `docs` / `test` / `perf` / `refactor`），
  scope 建议 `asr` / `diarization` / `decode` / `pipeline` / `web`。

## 性能底线

- 基准：CPU 上转写速度不低于实时速度的 2 倍（1 分钟音频 30 秒内转完）；
  基准脚本在 `tools/benchmark.py`。
- 正确性 PR 不允许让基准劣化超过 5%；性能 PR 必须贴基准对比。

## 发布流程

打 tag `vX.Y.Z`（必须与 `pyproject.toml` 的 version 一致）→ CI 跑全量单测、
构建 wheel 与 sdist、生成 SHA256SUMS 并**直接发布** Release。不手工上传附件。

## 安全

漏洞请走**私密通道**，不要开公开 issue——见 [`SECURITY.md`](SECURITY.md)。
临时文件残留真实音频、日志打印转写文本这类发现，都属于安全事件。
