"""统计与分析输出：说话人时长、轮次等聚合。

输入是管线产出的 JSONL 逐字稿，输出结构化 dict 与中文摘要。
"""

from __future__ import annotations

import json
from pathlib import Path


def analyze_jsonl(path: str | Path) -> dict:
    """聚合 JSONL 逐字稿：总时长、每位说话人的时长/轮次/字数。"""
    records: list[dict] = []
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                records.append(json.loads(line))

    speakers: dict[str, dict] = {}
    total_duration = 0.0
    for rec in records:
        name = rec["speaker"]
        duration = float(rec["end"]) - float(rec["start"])
        total_duration = max(total_duration, float(rec["end"]))
        entry = speakers.setdefault(name, {"duration": 0.0, "turns": 0, "chars": 0})
        entry["duration"] += duration
        entry["turns"] += 1
        entry["chars"] += len(rec["text"])

    return {
        "records": len(records),
        "total_duration": round(total_duration, 3),
        "turns_total": sum(v["turns"] for v in speakers.values()),
        "speakers": {
            name: {
                "duration": round(value["duration"], 3),
                "turns": value["turns"],
                "chars": value["chars"],
            }
            for name, value in sorted(speakers.items())
        },
    }


def render_summary_zh(stats: dict) -> str:
    """把聚合结果渲染为中文摘要。"""
    lines = [
        "语音消息转写统计",
        "================",
        f"分段总数：{stats['records']}",
        f"音频时长：{stats['total_duration']:.3f} 秒",
        f"说话人数量：{len(stats['speakers'])}",
        "",
    ]
    for name, entry in stats["speakers"].items():
        lines.append(
            f"{name}：发言 {entry['turns']} 轮，累计 {entry['duration']:.3f} 秒，"
            f"共 {entry['chars']} 字"
        )
    return "\n".join(lines)
