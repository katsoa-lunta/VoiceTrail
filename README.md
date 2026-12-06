# VoiceTrail

**Local-first voice-message transcription & speaker analytics — offline Whisper, audio never leaves your machine.**

[English](README.md) · [简体中文](README.zh-CN.md)

[![Python >= 3.10](https://img.shields.io/badge/Python-%3E%3D3.10-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![Local-first](https://img.shields.io/badge/local--first-offline-6f42c1)](https://github.com/katsoa-lunta/VoiceTrail)

### Part of the Local Privacy Toolbox

| Project | What it does |
| --- | --- |
| [ChatScope](https://github.com/katsoa-lunta/ChatScope) | Semantic search for chat exports |
| **[VoiceTrail](https://github.com/katsoa-lunta/VoiceTrail)** | **Offline voice-message transcription & speaker analytics — this repo** |
| [MineDB](https://github.com/katsoa-lunta/MineDB) | Personal data warehouse with Text2SQL |
| [GroupGraph](https://github.com/katsoa-lunta/GroupGraph) | Group-chat social graph analysis |
| [PhotoNest](https://github.com/katsoa-lunta/PhotoNest) | Local smart photo album |
| [MiniMe](https://github.com/katsoa-lunta/MiniMe) | Fine-tune a digital twin of your texting style |

![VoiceTrail transcribing synthetic TTS with faster-whisper and printing speaker-labelled JSONL plus local statistics](docs/demo.png)

> The demo is a real `faster-whisper/tiny` run on **synthetic TTS audio**, not a mock transcript. No real voice recordings or voiceprints are included in this repository.

## Why VoiceTrail?

VoiceTrail turns voice messages from chat exports into timestamped, speaker-labelled JSONL that is ready for local search and analysis. It is designed for a single user on a single machine: no service to deploy, no audio upload API, and no transcript database in the cloud.

- **Real offline ASR:** faster-whisper on local CPU with int8 inference; model weights are cached locally after the first download.
- **Speaker-aware output:** choose automatic pyannote diarization, an explicit single-speaker mode, or metadata-based diarization for deterministic test fixtures.
- **Streaming JSONL:** segments are written as they arrive instead of buffering an entire long recording in memory.
- **Local analytics:** speaker turns, speaking time, character counts, and a web UI bound to `127.0.0.1` only.
- **Privacy guardrails:** logs contain timestamps and short content hashes, never transcript text; temporary decode artifacts are removed after use.
- **Zero-dependency core:** the deterministic `local` backend uses only the Python standard library, making offline development and CI straightforward.

## Quick start

Requires **Python 3.10+**. Python 3.12 is recommended for the real faster-whisper backend.

```bash
git clone https://github.com/katsoa-lunta/VoiceTrail.git
cd VoiceTrail
python -m venv .venv
source .venv/bin/activate          # Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
```

Try the deterministic offline backend with a synthetic fixture:

```bash
python -m voicetrail transcribe tests/fixtures/audio/dialog_standard_normal_16000.wav \
  -o out/transcript.jsonl --backend local --stats
python -m voicetrail analyze out/transcript.jsonl
```

The `local` backend reads transcript and speaker metadata embedded in program-generated test fixtures. It is intentionally **not** an ASR engine for ordinary recordings; use `whisper` for real transcription.

## Real transcription with faster-whisper

Install the optional ASR dependencies. The `[asr]` extra includes `faster-whisper>=1.1,<2` and constrains `av>=11,<19` for compatibility with faster-whisper 1.2.1.

```bash
python -m pip install -e ".[asr]"
```

Real model loading is blocked by default. After deciding to download/load a local model, explicitly allow it. On first use, Whisper downloads model weights to `~/.cache/voicetrail/models/`; set `VOICETRAIL_CACHE_DIR` to choose another local cache.

**bash:**

```bash
export VOICETRAIL_TESTS_ALLOW_MODELS=1
export HF_ENDPOINT=https://hf-mirror.com   # optional mirror if Hugging Face is unreachable
python -m voicetrail transcribe path/to/audio.wav -o out/transcript.jsonl \
  --backend whisper --whisper-model small --language zh --diarizer auto --stats
```

**Windows PowerShell:**

```powershell
$env:VOICETRAIL_TESTS_ALLOW_MODELS = "1"
$env:HF_ENDPOINT = "https://hf-mirror.com"  # optional
python -m voicetrail transcribe path\to\audio.wav -o out\transcript.jsonl `
  --backend whisper --whisper-model small --language zh --diarizer auto --stats
```

- `--whisper-model` defaults to `small`; `tiny`, `base`, or a local model directory are also accepted.
- `--language` is auto-detected when omitted. Use a language code such as `en` or `zh` to pin it.
- Only the initial weight download requires network access. Inference processes the audio on your machine.

### Speaker modes

| `--diarizer` | Behavior |
| --- | --- |
| `auto` | With the Whisper backend, try pyannote first. If dependencies, authorization, or the model are unavailable, log a warning and fall back to `SPEAKER_00`; never invent a multi-speaker result. |
| `single` | Skip voiceprint analysis and label every segment `SPEAKER_00`. Useful for solo voice messages and a dependency-free Whisper setup. |
| `pyannote` | Require real pyannote diarization. Missing dependencies, token, or model access are hard errors rather than silent fallbacks. |

For optional multi-speaker diarization:

1. Install `python -m pip install -e ".[asr,diarization]"`.
2. Accept the terms for [`pyannote/segmentation-3.0`](https://huggingface.co/pyannote/segmentation-3.0) and [`pyannote/speaker-diarization-3.1`](https://huggingface.co/pyannote/speaker-diarization-3.1) on Hugging Face.
3. Set a read-only Hugging Face token in the `HF_TOKEN` environment variable; never commit it.
4. Run with `--diarizer pyannote` and the same explicit model opt-in used for Whisper.

## Output and analysis

Each line is an independent JSON object:

```jsonl
{"start": 0.0, "end": 3.0, "speaker": "SPEAKER_00", "text": "This is a synthetic voice message."}
{"start": 3.0, "end": 7.0, "speaker": "SPEAKER_00", "text": "The audio stays on this computer during transcription."}
```

Those are the unedited tiny-model results from the synthetic SAPI demo; ASR output is shown honestly rather than corrected for presentation.

```bash
python -m voicetrail analyze out/transcript.jsonl
python -m voicetrail analyze out/transcript.jsonl --json
python -m voicetrail web --port 8000   # http://127.0.0.1:8000 only
```

## Reproduce the demo image

The generator runs the actual CLI with `faster-whisper/tiny`, reads the resulting JSONL, computes the summary, and draws `docs/demo.png` with Pillow. Use **synthetic audio only**; do not use personal recordings.

```bash
python -m pip install -e ".[asr,demo]"
python tools/make_demo_image.py --audio /path/to/synthetic_tts.wav
```

On Windows, omit `--audio` to generate a new synthetic sample with SAPI:

```powershell
py -3.12 -m pip install -e ".[asr,demo]"
py -3.12 tools\make_demo_image.py
```

Intermediate WAV/JSONL artifacts stay in the ignored `docs/.demo/` directory. Set `HF_ENDPOINT=https://hf-mirror.com` before running if a Hugging Face mirror is needed. The script uses single-speaker mode deliberately and labels that choice in the image.

## Privacy design

- **Audio stays local:** Whisper/pyannote inference does not upload audio, transcript text, or voiceprints. Initial model downloads contact Hugging Face or your configured mirror only to fetch weights.
- **No real voices in git:** committed audio under `tests/fixtures/audio/` is program-generated. Real recordings, speaker embeddings, and derived voiceprint artifacts must not be committed or pasted into issues.
- **Short-lived decode files:** Silk/AMR inputs use temporary WAV files during decoding; cleanup failures produce warnings rather than silent retries.
- **Safe logs:** timestamps and SHA-256 content fingerprints only, never transcript content.
- **Streaming output:** long recordings are emitted segment by segment.
- **Loopback-only UI:** the bundled web interface listens on `127.0.0.1` by default.

See [SECURITY.md](SECURITY.md) for the reporting process and [CONTRIBUTING.md](CONTRIBUTING.md) for privacy rules that apply to contributions.

## Tests

The standard suite is fully offline; real network calls and model downloads are blocked by the test bootstrap.

```bash
python -m unittest discover -s tests -v
python -m ruff check .
python -m ruff format --check .
```

The real Whisper integration test is opt-in and defaults to `tiny`:

```bash
HF_ENDPOINT=https://hf-mirror.com VOICETRAIL_TESTS_ALLOW_MODELS=1 \
VOICETRAIL_TEST_WHISPER_MODEL=tiny python -m unittest discover -s tests -v
```

## Benchmarks

Generate synthetic input and measure local throughput on your own hardware:

```bash
python tools/benchmark.py --duration 60
# Real ASR, with the same explicit model opt-in described above:
python tools/benchmark.py --duration 60 --backend whisper
```

The project’s CPU performance target is **at least 2× real time** for a 60-second synthetic sample. Results depend on hardware, model size, and backend; the default `local` benchmark measures deterministic pipeline behavior, not recognition quality. Model weights, validation audio, and benchmark outputs must remain outside git.

## Documentation

- [Contributing and privacy rules](CONTRIBUTING.md)
- [Security reporting](SECURITY.md)
- [Changelog](CHANGELOG.md)
- [简体中文说明](README.zh-CN.md)

## License

VoiceTrail is available under the [MIT License](LICENSE). Copyright © 2026 katsoa-lunta.
