# 变更日志

## [0.2.0] - 2026-12-05

### 新增
- 接通 faster-whisper 真实转写后端：默认 small 模型、CPU int8 量化、模型缓存到
  `~/.cache/voicetrail/models/`，分段结果保持惰性迭代并流式落盘。
- `transcribe --backend local|whisper` 后端选择，以及 `--whisper-model`、`--language`
  参数；默认 local 保持零依赖、完全离线，原 `--transcriber` 保留为兼容别名。
- whisper 自动分离策略：优先 pyannote，不可用时警告并降级为单说话人
  `SPEAKER_00`；新增 `--diarizer single` 显式选择，真实转写无需 fixture 元数据即可
  走完整解码、转写、分离、合并 JSONL 管线。
- pyannote 从 `HF_TOKEN` 读取 Hugging Face 授权，README 补充模型条款、令牌配置与
  显式失败/自动降级的区别；本版本未对 pyannote 做真实验证。
- 后端选择、whisper 配置、护栏与单说话人降级的离线回归；真实 whisper 集成测试仅在
  `VOICETRAIL_TESTS_ALLOW_MODELS=1` 时运行，默认 skip。

### 修复
- `[asr]` 增加 `av>=11,<19` 兼容约束，避免 faster-whisper 1.2.1 搭配 PyAV 19 时
  因 `av.open()` 的 `metadata_errors` 参数已移除而无法解码音频。

### 文档
- 版本升级为 0.2.0；README 明确真实模型首次下载需要联网，但音频与转写文本不上传，
  并补充模型缓存、镜像、真实后端与真实集成测试用法。

## [0.1.0] - 2026-11-29

### 新增
- 音频解码入口：silk/amr/wav 格式探测与解码管线抽象；silk/amr 解码产物临时
  文件写完即删，删除失败留告警日志。
- 转写后端接口与本地确定性实现：分段流式转写，逐段惰性产出。
- 说话人分离接口与本地确定性实现：输出分段 (start, end, speaker)。
- 管线编排：音频 → 解码 → 分段转写 → 说话人分离 → 合并产出带说话人标签的
  JSONL，全程流式落盘。
- 统计与分析输出：说话人时长、轮次、字数聚合，中文摘要。
- 日志脱敏：只记录时间轴与 SHA-256 指纹，不打印转写文本。
- 命令行入口 transcribe / analyze / web；极简本地 Web 界面仅绑 127.0.0.1。
- 合成音频 fixtures 生成脚本 tools/make_fixture_audio.py（口音/语速/采样率
  变体矩阵 + silk/amr 伪编码样本）。
- 基准脚本 tools/benchmark.py（转写速度相对实时倍速）。
- 测试护栏 tests/_bootstrap.py：默认禁止一切真实网络调用与真实模型下载，
  显式设 VOICETRAIL_TESTS_ALLOW_MODELS=1 才放行。
- 转写质量基线（WER 上限）、说话人切换点误差门禁（中位数 ≤ 1.5 秒）、
  隐私护栏用例、流式落盘用例与端到端回归用例。
- 可选增强路径预留：faster-whisper / pyannote 真实模型后端接口（默认不启用）。
