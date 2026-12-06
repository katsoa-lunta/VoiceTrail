# VoiceTrail · 语音消息转写分析管线

[English](README.md) · [简体中文](README.zh-CN.md)

VoiceTrail 是**单机自用**的本地工具：把聊天导出里的语音消息在本机转写成文字，
做说话人分离，再交给后续统计与分析。默认后端完全离线；真实模型只在首次下载
权重时联网，**音频与转写文本始终不出本机**。

## 架构与后端

```
音频(silk/amr/wav) → 解码 → 分段转写 → 说话人分离 → 合并 → 带说话人标签的 JSONL
```

- **默认后端 `local`**：纯标准库，从合成音频容器的元数据块解析转写文本与说话人
  切换点。无第三方依赖、无模型、无网络，适合离线测试与开发。
- **真实转写后端 `whisper`**：接入 faster-whisper，默认 `small`、CPU、int8 量化，
  按分段惰性输出并流式写入 JSONL。真实模型加载仍受隐私护栏约束，需显式放行。
- **说话人分离**：whisper 的 `--diarizer auto` 优先尝试 pyannote；依赖、授权或模型
  不可用时记录警告并降级为单说话人，所有分段统一标记 `SPEAKER_00`，不会伪造多人
  分离结果。也可用 `--diarizer single` 直接选择该模式。
- **模型权重不进仓库**：首次运行下载到 `~/.cache/voicetrail/models/`；可用
  `VOICETRAIL_CACHE_DIR` 改写缓存位置。

## 隐私承诺（与实现一致）

- 仓库里只允许出现**合成测试音频**（`tests/fixtures/audio/`，由
  `tools/make_fixture_audio.py` 程序合成）；真实音频与声纹产物一律不得入库。
- 真实 whisper/pyannote 的首次模型下载会访问 Hugging Face（或配置的镜像）；推理阶段
  在本机完成，不上传音频、转写文本或声纹。模型缓存与临时验证音频均不应提交。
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
真实 faster-whisper 后端建议安装在 Python 3.12 环境：

```bash
pip install -e ".[asr]"                 # 或只安装 faster-whisper
```

## 用法

### 默认离线后端

```bash
python -m voicetrail transcribe path/to/fixture.wav -o out/transcript.jsonl --stats
# 等价于显式指定 --backend local
```

local 只识别带合成元数据的测试容器，不能用于普通真实录音。

### faster-whisper 真实后端

真实模型默认被模型护栏拦截。确认要在本机下载/加载模型后，显式设置
`VOICETRAIL_TESTS_ALLOW_MODELS=1`；Hugging Face 直连不可用时可选配镜像
`HF_ENDPOINT=https://hf-mirror.com`。

PowerShell 示例：

```powershell
$env:VOICETRAIL_TESTS_ALLOW_MODELS = "1"
$env:HF_ENDPOINT = "https://hf-mirror.com"       # 可选
python -m voicetrail transcribe path/to/audio.wav -o out/transcript.jsonl `
  --backend whisper --whisper-model small --language zh --stats
```

- `--whisper-model` 默认 `small`，也可改为 `base`、`tiny` 或本机模型目录。
- `--language` 默认自动识别，中文可显式传 `zh`，英文传 `en`。
- 首次运行只下载模型权重；后续优先使用本机缓存。转写过程不发送音频。
- 未配置 pyannote 时无需额外操作，auto 会降级为单说话人并完成整条管线。

### pyannote 真实说话人分离（可选，未做真实验证）

1. 安装依赖：`pip install -e ".[asr,diarization]"`。
2. 登录 Hugging Face，分别打开并接受
   [`pyannote/segmentation-3.0`](https://huggingface.co/pyannote/segmentation-3.0) 与
   [`pyannote/speaker-diarization-3.1`](https://huggingface.co/pyannote/speaker-diarization-3.1)
   的使用条款。
3. 创建具有 read 权限的访问令牌，并配置到环境变量（不要写入仓库）：
   PowerShell：`$env:HF_TOKEN = "你的令牌"`；bash：`export HF_TOKEN=你的令牌`。
4. 同真实转写一样设置 `VOICETRAIL_TESTS_ALLOW_MODELS=1`，然后运行：

   ```bash
   python -m voicetrail transcribe audio.wav -o transcript.jsonl \
     --backend whisper --diarizer pyannote
   ```

显式指定 `--diarizer pyannote` 时，缺依赖、缺令牌或授权失败会直接报错，不会静默降级；
只有默认 `auto` 才自动降级为单说话人。

### 分析、Web 与基准

```bash
python -m voicetrail analyze out/transcript.jsonl
python -m voicetrail analyze out/transcript.jsonl --json
python -m voicetrail web --port 8000
python tools/benchmark.py --duration 60
python tools/make_fixture_audio.py
```

## 测试

```bash
python -m unittest discover -s tests -v     # 默认离线，真实集成用例 skip
python -m ruff check .
python -m ruff format --check .
```

测试护栏（`tests/_bootstrap.py`）默认禁止一切真实网络调用与真实模型下载。
真实 whisper 集成测试必须显式开启，模型名可用 `VOICETRAIL_TEST_WHISPER_MODEL`
覆盖（默认 tiny）：

```bash
HF_ENDPOINT=https://hf-mirror.com VOICETRAIL_TESTS_ALLOW_MODELS=1 \
VOICETRAIL_TEST_WHISPER_MODEL=tiny python -m unittest discover -s tests -v
```

Windows PowerShell 可用 `$env:变量名 = "值"` 逐项设置。真实测试只验证模型加载与
完整管线接口，不把合成波形的输出当作识别质量结论；真实语音 WER 需另用 TTS 或
经授权的样本验证，验证音频与结果不得入库。

## 文档

- 参与开发规范见 [`CONTRIBUTING.md`](CONTRIBUTING.md)
- 安全报告通道见 [`SECURITY.md`](SECURITY.md)
- 变更记录见 [`CHANGELOG.md`](CHANGELOG.md)
- 许可证见 [`LICENSE`](LICENSE)
