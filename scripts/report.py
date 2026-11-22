#!/usr/bin/env python3
"""Render what was collected into one Markdown page (docs/adr/0006-markdown-report.md).

    python3 scripts/report.py [HISTORY]  # reads HISTORY (default history/) and sources.toml, writes HISTORY/REPORT.md

It reads only what the collector stored: latest.json for the newest measurement per repository and artifact, and every
stored file for the trends. It fetches nothing and judges nothing beyond the rules ADR-0006 lists:

- a field left out is shown as not measured, never as 0 (ADR-0003);
- advisory counts are shown with the scanner that counted them;
- `extra` is shown and never compared;
- "Needs attention" lists critical or high advisories, failed gates, failed tests, measurements older than STALE_DAYS
  and sources in sources.toml that have published nothing;
- the same list flags a latest release older than `release_overdue_days` (sources.toml, 28 when absent): the age of
  the release, never "no release" or a source whose releases were not collected yet;
- and flags each release listed in `missing_metrics`: one that came after the first release with a metrics.json and
  published none (docs/adr/0007-release-status.md).

"Releases" shows the status the collector stored in <owner>/<name>/releases.json, which it reads and does not refresh.

Standard library only, Python 3.11+.
"""

from __future__ import annotations

import json
import math
import sys
import tomllib
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCHEMA_URL = "https://github.com/jan-ru/system-health/blob/main/schema/metrics.v1.schema.json"
NM = "_not measured_"
STALE_DAYS = 7
OVERDUE_DAYS = 28  # the default of `release_overdue_days` in sources.toml
TREND_POINTS = 30  # the newest measurements a trend chart shows


def instant(timestamp: str) -> datetime:
    return datetime.fromisoformat(timestamp.replace("Z", "+00:00")).astimezone(timezone.utc)


def cell(value: object) -> str:
    """A value from a file, safe inside a Markdown table cell."""
    return str(value).replace("\\", "\\\\").replace("|", "\\|").replace("\n", " ")


def num(n: int) -> str:
    return f"{n:,}"


def label(data: dict) -> str:
    name = data["repo"].split("/")[1]
    return f"{name} · {data['artifact']}" if "artifact" in data else name


def tests_text(quality: dict) -> str:
    t = quality.get("tests")
    if t is None:
        return NM
    mark = "✅" if t["failed"] == 0 else "❌"
    skipped = f", {num(t['skipped'])} skipped" if t.get("skipped") else ""
    return f"{mark} {num(t['passed'])} passed, {num(t['failed'])} failed{skipped}"


def coverage_text(quality: dict) -> str:
    return NM if "coverage_pct" not in quality else f"{quality['coverage_pct']:.1f} %"


def count_text(quality: dict, key: str) -> str:
    return NM if key not in quality else num(quality[key])


def advisories_short(security: dict) -> str:
    v = security.get("vulnerabilities")
    if v is None:
        return NM
    mark = "🔴" if v["critical"] else "🟠" if v["high"] else "✅"
    return f"{mark} {v['critical']} critical, {v['high']} high <sub>{cell(v['scanner'])}</sub>"


def advisories_long(security: dict) -> str:
    v = security.get("vulnerabilities")
    if v is None:
        return NM
    parts = [f"{v[s]} {s}" if s in v else f"{s} {NM}" for s in ("critical", "high", "medium", "low")]
    return " · ".join(parts) + f" <sub>{cell(v['scanner'])}</sub>"


def gates_text(gates: list | None) -> str:
    if not gates:
        return NM
    passed = sum(g["passed"] for g in gates)
    return f"{'✅' if passed == len(gates) else '❌'} {passed} of {len(gates)} passed"


def lighthouse_short(performance: dict) -> str:
    lh = performance.get("lighthouse", {})
    return NM if "performance" not in lh else f"{lh['performance']:.2f}"


def lighthouse_long(performance: dict) -> str:
    lh = performance.get("lighthouse")
    if lh is None:
        return NM
    return " · ".join(f"{k.replace('_', ' ')} {v:.2f}" for k, v in lh.items())


def extra_text(extra: dict) -> str:
    return ", ".join(f"{cell(k)} {cell(v)}" for k, v in extra.items())


def attention(docs: list[dict], silent: list[str], now: datetime, releases: list[dict] | None = None, overdue_days: int = OVERDUE_DAYS,
              without_metrics: list[dict] | None = None) -> list[str]:
    flags = []
    for d in docs:
        name = label(d)
        v = d.get("security", {}).get("vulnerabilities")
        if v and (v["critical"] or v["high"]):
            flags.append(f"🔴 **{name}**: {v['critical']} critical and {v['high']} high advisories ({cell(v['scanner'])})")
        failed = [cell(g["name"]) for g in d.get("gates", []) if not g["passed"]]
        if failed:
            flags.append(f"❌ **{name}**: {'gate' if len(failed) == 1 else 'gates'} failed: {', '.join(failed)}")
        t = d.get("quality", {}).get("tests")
        if t and t["failed"]:
            flags.append(f"❌ **{name}**: {num(t['failed'])} {'test' if t['failed'] == 1 else 'tests'} failed")
        age = (now - instant(d["measured_at"])).days
        if age > STALE_DAYS:
            flags.append(f"⏳ **{name}**: last measured {age} days ago")
    for r in releases or []:
        age = (now - instant(r["published_at"])).days
        if age > overdue_days:
            flags.append(f"⏰ **{label(r)}**: last release {cell(r['tag'])} was {age} days ago, {num(r['commits_since'])} commits since")
    for m in without_metrics or []:
        flags.append(f"⚪ **{m['repo'].split('/')[1]}**: release {cell(m['tag'])} published no metrics.json")
    for repo in silent:
        flags.append(f"⚪ **{repo.split('/')[1]}**: listed in `sources.toml`, nothing published yet")
    return flags


Checked = tuple[datetime, list[dict], list[dict]]  # when checked, the release entries, the releases without metrics.json


def read_releases(history: Path, listed: list[str]) -> dict[str, Checked | None]:
    """repo -> its status as stored, every entry carrying its repo; None when releases.json is not stored yet."""
    found: dict[str, Checked | None] = {}
    for repo in listed:
        path = history / repo / "releases.json"
        if not path.exists():
            found[repo] = None
            continue
        data = json.loads(path.read_text(encoding="utf-8"))
        found[repo] = (instant(data["checked_at"]), [{"repo": repo, **e} for e in data["releases"]],
                       [{"repo": repo, **m} for m in data.get("missing_metrics", [])])
    return found


def days_text(days: int) -> str:
    return f"{days} day" if days == 1 else f"{days} days"


def frozen_text(checked_at: datetime, now: datetime) -> str:
    """A status the collector has not refreshed in over a day is frozen, and its age and counts look current."""
    return f" <sub>checked {days_text((now - checked_at).days)} ago</sub>" if now - checked_at > timedelta(days=1) else ""


def releases_section(releases: dict[str, Checked | None], now: datetime) -> list[str]:
    out = ["## Releases", "", "| Repository | Release | Published | Age | Commits since |", "|---|---|---|---|---|"]
    for repo, checked in releases.items():
        if checked is None:
            out.append(f"| {repo.split('/')[1]} | _not collected yet_ | | | |")
            continue
        frozen = frozen_text(checked[0], now)
        _, entries, missing = checked
        if not entries and not missing:
            out.append(f"| {repo.split('/')[1]} | _no release_ | | |{frozen} |")
        for e in entries:
            basis = "in its packages" if e["counted"] == "paths" else "whole repository"
            unmatched = f" <sub>no path for: {cell(', '.join(e['unmatched']))}</sub>" if e.get("unmatched") else ""
            out.append(f"| {label(e)} | [{cell(e['tag'])}]({e['url']}) | {instant(e['published_at']):%Y-%m-%d} | "
                       f"{days_text((now - instant(e['published_at'])).days)} | {num(e['commits_since'])} <sub>{basis}</sub>{unmatched}{frozen} |")
    for repo, checked in releases.items():
        if checked and checked[2]:
            tags = ", ".join(f"[{cell(m['tag'])}]({m['url']})" for m in checked[2])
            out.append(f"| {repo.split('/')[1]} | _no metrics.json_: {tags} | | |{frozen_text(checked[0], now)} |")
    return [*out, ""]


def section(d: dict) -> list[str]:
    q, s, p = d.get("quality", {}), d.get("security", {}), d.get("performance", {})
    out = [f"## {label(d)}", "", f"`{d['ref']}` at `{d['commit'][:7]}`, measured {instant(d['measured_at']):%Y-%m-%d %H:%M} UTC", ""]
    rows = [
        ("Coverage", coverage_text(q)),
        ("Tests", tests_text(q)),
        ("Type errors", count_text(q, "type_errors")),
        ("Lint errors", count_text(q, "lint_errors")),
        ("Advisories", advisories_long(s)),
        ("Secrets found", NM if "secrets_found" not in s else num(s["secrets_found"])),
        ("Lighthouse", lighthouse_long(p)),
    ]
    out += ["| | |", "|---|---|", *[f"| {k} | {v} |" for k, v in rows], ""]
    gates = d.get("gates", [])
    if len(gates) > 1:
        out += [f"<details><summary>Gates: {gates_text(gates)}</summary>", ""]
        out += [f"- {'✅' if g['passed'] else '❌'} {cell(g['name'])}" for g in gates]
        out += ["", "</details>", ""]
    if d.get("packages"):
        # The advisories column only when some package has them: a column of "not measured" says nothing.
        vulns = any("vulnerabilities" in pk.get("security", {}) for pk in d["packages"])
        out += ["| Package | Coverage | Tests |" + (" Advisories |" if vulns else "") + " Extra |",
                "|---|---|---|" + ("---|" if vulns else "") + "---|"]
        for pk in d["packages"]:
            pq, ps = pk.get("quality", {}), pk.get("security", {})
            advisories = f" {advisories_short(ps)} |" if vulns else ""
            out.append(f"| {cell(pk['name'])} | {coverage_text(pq)} | {tests_text(pq)} |{advisories} "
                       f"{extra_text(pk.get('extra', {}))} |")
        out.append("")
    if d.get("extra"):
        out += [f"<sub>Repository-specific, shown and never compared: {extra_text(d['extra'])}</sub>", ""]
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


def render(history: Path, sources: list[dict], now: datetime, overdue_days: int = OVERDUE_DAYS) -> str:
    latest = json.loads((history / "latest.json").read_text(encoding="utf-8")) if (history / "latest.json").exists() else []
    entries = sorted(latest, key=lambda e: e["file"])
    docs = [json.loads((history / e["file"]).read_text(encoding="utf-8")) for e in entries]
    listed = [s["repo"] for s in sources]
    reporting = {d["repo"] for d in docs}
    silent = [r for r in listed if r not in reporting]

    out = ["# System health", ""]
    out += [f"Generated {now:%Y-%m-%d %H:%M} UTC · {len([r for r in listed if r in reporting])} of {len(listed)} "
            f"sources reporting · format [v1]({SCHEMA_URL})", ""]

    releases = read_releases(history, listed)
    released = [e for checked in releases.values() for e in (checked[1] if checked else [])]
    without_metrics = [m for checked in releases.values() for m in (checked[2] if checked else [])]
    flags = attention(docs, silent, now, released, overdue_days, without_metrics)
    out += ["## Needs attention", "", *([f"- {f}" for f in flags] or ["Nothing."]), ""]

    out += ["## Overview", "",
            "| Repository | Measured | Gates | Coverage | Tests | Advisories | Lighthouse |",
            "|---|---|---|---|---|---|---|"]
    for d in docs:
        q, s, p = d.get("quality", {}), d.get("security", {}), d.get("performance", {})
        day = f"{instant(d['measured_at']):%Y-%m-%d}"
        run = d.get("source", {}).get("run_url")
        measured = f"[{day}]({run})" if run else day
        out.append(f"| **{label(d)}** | {measured} · `{d['commit'][:7]}` | {gates_text(d.get('gates'))} | "
                   f"{coverage_text(q)} | {tests_text(q)} | {advisories_short(s)} | {lighthouse_short(p)} |")
    for repo in silent:
        out.append(f"| {repo.split('/')[1]} | _nothing published yet_ | | | | | |")
    out += ["", "<sub>Coverage of the whole repository or artifact; per-package figures are in its section. "
            "Lighthouse: performance score of the measured page, 0 to 1. Advisory counts are comparable only between "
            "files from the same scanner.</sub>", ""]

    out += releases_section(releases, now)

    for d in docs:
        out += section(d)
    out += trends(history, [Path(e["file"]).parent.as_posix() for e in entries])
    return "\n".join(out).rstrip("\n") + "\n"


def main() -> int:
    history = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else ROOT / "history"
    config = tomllib.loads((ROOT / "sources.toml").read_text(encoding="utf-8"))
    text = render(history, config["source"], datetime.now(timezone.utc), config.get("release_overdue_days", OVERDUE_DAYS))
    history.mkdir(parents=True, exist_ok=True)
    (history / "REPORT.md").write_text(text, encoding="utf-8")
    print(f"Wrote {history / 'REPORT.md'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
