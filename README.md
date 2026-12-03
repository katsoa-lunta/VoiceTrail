# VoiceTrail · 语音消息转写分析管线

VoiceTrail 是**单机自用**的本地工具：把聊天导出里的语音消息在本机转写成文字，
做说话人分离，再交给后续统计与分析。**全程离线，音频不出本机。**

## 架构与后端

```
音频(silk/amr/wav) → 解码 → 分段转写 → 说话人分离 → 合并 → 带说话人标签的 JSONL
```

- **默认后端是本地确定性实现**（纯标准库）：从合成音频容器的元数据块解析转写
  文本与说话人切换点。全部测试在离线、无第三方依赖、无真实模型环境下通过。
- **可选增强路径**：`faster-whisper`（转写）与 `pyannote`（说话人分离）后端已预留
  接口（`voicetrail/backends/whisper.py`、`pyannote.py`），默认不安装、不启用。
  启用方式：`pip install voicetrail[asr] voicetrail[diarization]`，并显式设置
  `VOICETRAIL_TESTS_ALLOW_MODELS=1` 解除护栏后自行验证。模型权重不进仓库，
  首次运行下载到 `~/.cache/voicetrail/models/`（受缓存保留期清理，默认 30 天）。

## 隐私承诺（与实现一致）

- 仓库里只允许出现**合成测试音频**（`tests/fixtures/audio/`，由
  `tools/make_fixture_audio.py` 程序合成）；真实音频与声纹产物一律不得入库。
- 音频只在解码阶段产生 silk/amr→wav 的临时中间文件，**写完即删**；删除失败留
  告警日志，不做静默重试。
- **日志绝不打印转写文本**，只记录时间轴与内容哈希指纹（SHA-256 前 8 位）。
- 转写结果**流式落盘**：逐段写 JSONL，不把整条长音频的结果攒在内存里。
- Web 界面仅监听 `127.0.0.1`，仅本机可访问。

## 环境

```bash
python -m venv .venv && . .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
```

最低支持 Python 3.10（CI 跑 3.10 / 3.12 / 3.13）。核心功能零第三方依赖。

## 用法

```bash
# 转写：输出带说话人标签的 JSONL，并打印统计摘要
python -m voicetrail transcribe path/to/audio.silk -o out/transcript.jsonl --stats

# 分析：对已有 JSONL 逐字稿做统计
python -m voicetrail analyze out/transcript.jsonl
python -m voicetrail analyze out/transcript.jsonl --json

# 本地 Web 界面（仅 127.0.0.1）
python -m voicetrail web --port 8000

# 合成音频基准（转写速度相对实时倍速）
python tools/benchmark.py --duration 60

# 重新生成合成测试音频 fixtures
python tools/make_fixture_audio.py
```

## 提交前请全跑一遍

```bash
python -m unittest discover -s tests -v     # 与 CI 完全一致的跑法
python -m ruff check .
python -m ruff format --check .
```

测试护栏（`tests/_bootstrap.py`）默认禁止一切真实网络调用与真实模型下载。

## 文档

- 参与开发规范见 [`CONTRIBUTING.md`](CONTRIBUTING.md)
- 安全报告通道见 [`SECURITY.md`](SECURITY.md)
- 变更记录见 [`CHANGELOG.md`](CHANGELOG.md)
