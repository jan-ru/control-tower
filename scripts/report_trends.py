"""The trend charts of REPORT.md and the last run's timings, from the stored measurements and run.json. Split from
report.py (#186).
"""

from __future__ import annotations

import json
import math
from datetime import datetime
from pathlib import Path

from report_text import label
from timestamps import instant


TREND_POINTS = 30  # the newest measurements a trend chart shows


def duration(seconds: float) -> str:
    """Seconds as a reader wants them: 0.4 s, 1 min 52 s, 1 h 2 min."""
    if seconds < 60:
        return f"{seconds:.1f} s"
    whole = int(round(seconds))
    if whole < 3600:
        return f"{whole // 60} min {whole % 60} s"
    return f"{whole // 3600} h {whole % 3600 // 60} min"


def run_lines(history: Path) -> list[str]:
    """When the last collection ran and how long it took, overall and per source (collect.py's run.json)."""
    path = history / "run.json"
    if not path.exists():
        return []
    run = json.loads(path.read_text(encoding="utf-8"))
    line = f"Collected {instant(run['started']):%Y-%m-%d %H:%M:%S} UTC in {duration(run['seconds'])}"
    if run.get("url"):
        line += f" ([run]({run['url']}))"
    rows = [f"| {s['repo'].split('/')[1]} | {duration(s.get('metrics', 0))} | {duration(s.get('status', 0))} | "
            f"{duration(s.get('metrics', 0) + s.get('status', 0))} |" for s in run.get("sources", [])]
    out = [line, ""]
    if rows:
        out += ["<details><summary>Collection time per source</summary>", "",
                "| Source | Metrics | Releases and advisories | Total |", "|---|---|---|---|", *rows, "", "</details>", ""]
    return out


def trend(name: str, points: list[tuple[datetime, float]]) -> list[str]:
    """A Mermaid line chart of coverage over the newest TREND_POINTS measurements."""
    points = points[-TREND_POINTS:]
    labels = [f"{t:%m-%d}" for t, _ in points]
    if len(set(labels)) < len(labels):
        labels = [f"{t:%m-%d %H:%M}" for t, _ in points]
    values = [v for _, v in points]
    low = max(0, math.floor(min(values)) - 2)
    high = min(100, math.ceil(max(values)) + 1)
    if high <= low:
        low, high = max(0, high - 5), min(100, low + 5)
    return [
        "```mermaid",
        "xychart-beta",
        f'    title "{name}: line coverage (%)"',
        "    x-axis [" + ", ".join(f'"{x}"' for x in labels) + "]",
        f'    y-axis "coverage %" {low} --> {high}',
        "    line [" + ", ".join(f"{v:g}" for v in values) + "]",
        "```",
        "",
    ]


def trends(history: Path, keys: list[str]) -> list[str]:
    series: dict[str, list[tuple[datetime, float]]] = {}
    names: dict[str, str] = {}
    for path in history.glob("*/*/*/*.json"):
        data = json.loads(path.read_text(encoding="utf-8"))
        key = path.parent.relative_to(history).as_posix()
        names[key] = label(data)
        if "coverage_pct" in data.get("quality", {}):
            series.setdefault(key, []).append((instant(data["measured_at"]), data["quality"]["coverage_pct"]))
    out = ["## Trends", ""]
    charts = [key for key in keys if len(series.get(key, [])) >= 2]
    single = [names[key] for key in keys if len(series.get(key, [])) == 1]
    for key in charts:
        out += trend(names[key], sorted(series[key]))
    if single:
        out += [f"<sub>A coverage trend needs two measurements with coverage; one so far: {', '.join(single)}.</sub>", ""]
    elif not charts:
        out += ["No coverage measured yet.", ""]
    return out
