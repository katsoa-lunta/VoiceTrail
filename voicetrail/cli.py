"""命令行入口：转写与分析。"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from . import __version__
from .backends import get_diarizer, get_transcriber
from .backends.whisper import DEFAULT_MODEL_SIZE
from .pipeline import run_pipeline
from .stats import analyze_jsonl, render_summary_zh
from .web import serve


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="voicetrail",
        description="VoiceTrail：语音消息转写分析管线（单机自用，音频不出本机）",
    )
    parser.add_argument("--version", action="version", version=f"voicetrail {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    t = sub.add_parser("transcribe", help="转写音频并输出带说话人标签的 JSONL")
    t.add_argument("input", type=Path, help="音频文件路径（silk / amr / wav）")
    t.add_argument("-o", "--output", type=Path, required=True, help="输出 JSONL 路径")
    t.add_argument(
        "--backend",
        "--transcriber",
        dest="backend",
        default="local",
        choices=["local", "whisper"],
        help="转写后端（默认 local，完全离线；whisper 为真实模型）",
    )
    t.add_argument(
        "--whisper-model",
        default=DEFAULT_MODEL_SIZE,
        help="whisper 模型名称或本地模型路径（默认 small；仅 whisper 后端使用）",
    )
    t.add_argument(
        "--language",
        default=None,
        help="转写语言代码，如 zh / en；默认自动识别（仅 whisper 后端使用）",
    )
    t.add_argument(
        "--diarizer",
        default="auto",
        choices=["auto", "local", "pyannote", "single"],
        help="分离后端；auto 在 whisper 下优先 pyannote，不可用时降级 single",
    )
    t.add_argument("--stats", action="store_true", help="转写完成后打印统计摘要")

    a = sub.add_parser("analyze", help="对 JSONL 逐字稿做统计分析")
    a.add_argument("input", type=Path, help="转写产物 JSONL 路径")
    a.add_argument("--json", action="store_true", help="以 JSON 输出统计结果")

    w = sub.add_parser("web", help="启动极简本地 Web 界面（仅 127.0.0.1）")
    w.add_argument("--host", default="127.0.0.1")
    w.add_argument("--port", type=int, default=8000)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "transcribe":
        transcriber = get_transcriber(
            args.backend,
            model_size=args.whisper_model,
            language=args.language,
        )
        diarizer = None if args.diarizer == "auto" else get_diarizer(args.diarizer)
        summary = run_pipeline(
            args.input,
            args.output,
            transcriber=transcriber,
            diarizer=diarizer,
        )
        print(
            f"转写完成：{summary.segment_count} 段，说话人 {len(summary.speakers)} 位，"
            f"输出 {summary.output_path}"
        )
        if args.stats:
            print(render_summary_zh(analyze_jsonl(summary.output_path)))
        return 0
    if args.command == "analyze":
        stats = analyze_jsonl(args.input)
        if args.json:
            print(json.dumps(stats, ensure_ascii=False, indent=2))
        else:
            print(render_summary_zh(stats))
        return 0
    if args.command == "web":
        serve(host=args.host, port=args.port)
        return 0
    return 2
