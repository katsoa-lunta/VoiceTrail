"""Run real Whisper transcription on synthetic audio and render docs/demo.png.

Examples (from the repository root):
    py -3.12 tools/make_demo_image.py --audio path/to/synthetic_tts.wav
    py -3.12 tools/make_demo_image.py  # Windows: synthesize speech with SAPI

Only pass program-generated/TTS audio. Never use a real person's recording.
The default tiny model is used on CPU/int8; its first weight download may use
HF_ENDPOINT from the environment. Intermediate files stay under docs/.demo/.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import textwrap
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_TEXT = (
    "This is a synthetic voice message. The audio stays on this computer during transcription."
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--audio",
        type=Path,
        help="Synthetic TTS WAV. If omitted on Windows, create one with SAPI.",
    )
    parser.add_argument("--output", type=Path, default=Path("docs/demo.png"))
    parser.add_argument("--work-dir", type=Path, default=Path("docs/.demo"))
    return parser.parse_args()


def rooted(path: Path) -> Path:
    return path if path.is_absolute() else ROOT / path


def synthesize_sapi_wav(destination: Path) -> None:
    if os.name != "nt":
        raise SystemExit("--audio is required on non-Windows platforms (use a synthetic TTS WAV)")
    env = os.environ.copy()
    env["VOICETRAIL_DEMO_WAV"] = str(destination)
    env["VOICETRAIL_DEMO_TEXT"] = DEFAULT_TEXT
    command = (
        "Add-Type -AssemblyName System.Speech; "
        "$synth = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
        "$synth.SetOutputToWaveFile($env:VOICETRAIL_DEMO_WAV); "
        "$synth.Speak($env:VOICETRAIL_DEMO_TEXT); "
        "$synth.Dispose()"
    )
    subprocess.run(
        ["powershell.exe", "-NoProfile", "-Command", command],
        check=True,
        cwd=ROOT,
        env=env,
    )


def transcribe(audio: Path, transcript: Path) -> None:
    command = [
        sys.executable,
        "-m",
        "voicetrail",
        "transcribe",
        str(audio),
        "-o",
        str(transcript),
        "--backend",
        "whisper",
        "--whisper-model",
        "tiny",
        "--language",
        "en",
        "--diarizer",
        "single",
        "--stats",
    ]
    env = os.environ.copy()
    # Invoking this demo generator is the explicit opt-in required by the model guard.
    env["VOICETRAIL_TESTS_ALLOW_MODELS"] = "1"
    result = subprocess.run(
        command,
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if result.returncode:
        raise RuntimeError(
            "Real transcription failed. Install .[asr,demo] and use Python 3.12 if needed.\n"
            f"stdout:\n{result.stdout}\nstderr:\n{result.stderr}"
        )
    if result.stderr:
        print(result.stderr, file=sys.stderr, end="")


def read_records(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]


def summarize(records: list[dict]) -> dict:
    speakers: dict[str, dict] = {}
    total_duration = 0.0
    for record in records:
        speaker = record["speaker"]
        entry = speakers.setdefault(speaker, {"turns": 0, "duration": 0.0, "chars": 0})
        entry["turns"] += 1
        entry["duration"] += float(record["end"]) - float(record["start"])
        entry["chars"] += len(record["text"])
        total_duration = max(total_duration, float(record["end"]))
    return {"speakers": speakers, "total_duration": total_duration}


def load_font(size: int, *, bold: bool = False):
    from PIL import ImageFont

    candidates = []
    if os.name == "nt":
        candidates.append(Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts")
    candidates.extend(
        [
            Path("/usr/share/fonts/truetype/dejavu"),
            Path("/usr/share/fonts/truetype/liberation2"),
            Path("/System/Library/Fonts"),
        ]
    )
    names = (
        ["consolab.ttf", "DejaVuSansMono-Bold.ttf", "LiberationMono-Bold.ttf"]
        if bold
        else ["consola.ttf", "DejaVuSansMono.ttf", "LiberationMono-Regular.ttf", "Menlo.ttc"]
    )
    for directory in candidates:
        for name in names:
            try:
                return ImageFont.truetype(str(directory / name), size=size)
            except OSError:
                continue
    return ImageFont.load_default(size=size)


def draw_demo(audio_name: str, records: list[dict], output: Path) -> None:
    from PIL import Image, ImageDraw

    if not records:
        raise ValueError("Whisper returned no transcript; cannot make a meaningful demo")

    width = 1600
    margin = 58
    mono = load_font(23)
    mono_small = load_font(20)
    mono_bold = load_font(23, bold=True)
    title = load_font(25, bold=True)

    command_lines = [
        f"$ voicetrail transcribe {audio_name} -o transcript.jsonl \\",
        "    --backend whisper --whisper-model tiny --language en \\",
        "    --diarizer single --stats",
    ]
    json_lines: list[tuple[int, str]] = []
    for index, record in enumerate(records, start=1):
        raw = json.dumps(record, ensure_ascii=False)
        wrapped = textwrap.wrap(
            raw,
            width=110,
            subsequent_indent="    ",
            break_long_words=True,
            break_on_hyphens=False,
        )
        json_lines.extend((index, line) for line in wrapped)

    summary = summarize(records)
    speaker_count = len(summary["speakers"])
    height = max(930, 660 + 38 * len(json_lines) + 42 * speaker_count)
    image = Image.new("RGB", (width, height), "#080c12")
    draw = ImageDraw.Draw(image)

    draw.rounded_rectangle(
        (20, 20, width - 20, height - 20), radius=24, fill="#0d1117", outline="#30363d", width=2
    )
    draw.line((20, 88, width - 20, 88), fill="#30363d", width=2)
    for x, color in [(58, "#ff5f57"), (94, "#febc2e"), (130, "#28c840")]:
        draw.ellipse((x - 11, 54 - 11, x + 11, 54 + 11), fill=color)
    title_text = "VoiceTrail  /  synthetic TTS  /  faster-whisper tiny"
    title_box = draw.textbbox((0, 0), title_text, font=title)
    draw.text(
        ((width - (title_box[2] - title_box[0])) / 2, 40), title_text, font=title, fill="#c9d1d9"
    )

    y = 122
    draw.text((margin, y), "REAL LOCAL RUN", font=mono_bold, fill="#7ee787")
    y += 44
    for line in command_lines:
        draw.text((margin, y), line, font=mono, fill="#e6edf3")
        y += 36
    y += 16
    draw.text(
        (margin, y),
        f"OK  {len(records)} segment(s) | {speaker_count} speaker(s) | CPU int8 | local JSONL",
        font=mono_small,
        fill="#8b949e",
    )
    y += 48
    draw.line((margin, y, width - margin, y), fill="#21262d", width=2)
    y += 30

    draw.text((margin, y), "SPEAKER-LABELLED JSONL", font=mono_bold, fill="#79c0ff")
    draw.text((width - 380, y + 3), "(wrapped for display)", font=mono_small, fill="#6e7681")
    y += 44
    previous_record = None
    for record_number, line in json_lines:
        if record_number != previous_record:
            draw.text((margin, y), f"{record_number:>2}", font=mono_small, fill="#484f58")
            previous_record = record_number
        draw.text((margin + 48, y), line, font=mono_small, fill="#a5d6ff")
        y += 32
    y += 20
    draw.line((margin, y, width - margin, y), fill="#21262d", width=2)
    y += 30

    draw.text((margin, y), "LOCAL STATISTICS", font=mono_bold, fill="#d2a8ff")
    y += 44
    overview = (
        f"Audio {summary['total_duration']:.3f}s   |   {len(records)} turn(s)   |   "
        f"{speaker_count} speaker(s)"
    )
    draw.text(
        (margin, y),
        overview,
        font=mono,
        fill="#e6edf3",
    )
    y += 42
    for speaker, stats in sorted(summary["speakers"].items()):
        line = (
            f"{speaker:<14} {stats['turns']:>2} turn(s)   "
            f"{stats['duration']:>7.3f}s   {stats['chars']:>4} chars"
        )
        draw.text((margin, y), line, font=mono, fill="#c9d1d9")
        y += 36

    footer_y = height - 76
    draw.line((margin, footer_y - 20, width - margin, footer_y - 20), fill="#21262d", width=2)
    draw.text(
        (margin, footer_y),
        "SYNTHETIC AUDIO ONLY  |  NO VOICEPRINTS  |  AUDIO NEVER UPLOADED",
        font=mono_small,
        fill="#7ee787",
    )

    output.parent.mkdir(parents=True, exist_ok=True)
    image.save(output, format="PNG", optimize=True)


def main() -> None:
    args = parse_args()
    work_dir = rooted(args.work_dir)
    work_dir.mkdir(parents=True, exist_ok=True)
    output = rooted(args.output)
    audio = rooted(args.audio) if args.audio else work_dir / "synthetic_tts.wav"
    if args.audio:
        if not audio.is_file():
            raise SystemExit(f"Audio not found: {audio}")
        print("Using the supplied audio as synthetic/TTS input; never use real voice recordings.")
    else:
        synthesize_sapi_wav(audio)

    transcript = work_dir / "transcript.jsonl"
    transcribe(audio, transcript)
    records = read_records(transcript)
    draw_demo(audio.name, records, output)
    print(f"Transcript: {transcript}")
    print(f"Demo image: {output}")


if __name__ == "__main__":
    main()
