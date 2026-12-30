"""The Production availability section of REPORT.md and its line under Needs attention (#91), from each probing
repository's probe.json (scripts/availability.py). Split like the other sections (#186).
"""

from __future__ import annotations

import json
from datetime import datetime, timedelta
from pathlib import Path

from flags import Flag
from report_text import cell, num
from timestamps import instant

WINDOW_DAYS = 30  # the days the share of passed days and page checks is taken over
ALLOWANCE = 2  # the most days of a calendar month a web application may fail its daily check (Service Level Policy, §5)


def read_availability(history: Path, repos: list[str]) -> dict[str, dict]:
    """repo -> its probe.json, for the repositories that have one."""
    found = {}
    for repo in repos:
        path = history / repo / "probe.json"
        if path.exists():
            found[repo] = json.loads(path.read_text(encoding="utf-8"))
    return found


def days(runs: list[dict]) -> dict[str, dict]:
    """UTC date -> the newest run of that day, which is the day's result: a re-run after a fix restores the day, and a
    day with no run has no result (a dropped schedule is not a failure, and not a pass)."""
    newest: dict[str, dict] = {}
    for run in sorted(runs, key=lambda r: r["at"]):
        newest[f"{instant(run['at']):%Y-%m-%d}"] = run
    return newest


def failed_days(entry: dict, month: str) -> list[str]:
    """The days of *month* (YYYY-MM) whose result was an incident."""
    return [d for d, run in days(entry["runs"]).items() if d.startswith(month) and run["outcome"] == "incident"]


def window(entry: dict, now: datetime) -> dict:
    """The last WINDOW_DAYS days up to *now*: days with a result, days passed, and the page checks that were up."""
    first = f"{now - timedelta(days=WINDOW_DAYS - 1):%Y-%m-%d}"
    kept = {d: r for d, r in days(entry["runs"]).items() if first <= d <= f"{now:%Y-%m-%d}"}
    pages = [p for r in kept.values() for p in r["pages"]]
    return {"days": len(kept), "passed": sum(r["outcome"] == "ok" for r in kept.values()),
            "pages": len(pages), "up": sum(p["outcome"] == "up" for p in pages)}


def last_text(entry: dict) -> str:
    if not entry["runs"]:
        return "_no result yet_"
    run = max(entry["runs"], key=lambda r: r["at"])
    bad = [p for p in run["pages"] if p["outcome"] != "up"]
    result = "ok" if run["outcome"] == "ok" else "❌ incident: " + ", ".join(
        f"`{cell(p['path'])}` {p['outcome']}" for p in bad)
    return f"{instant(run['at']):%Y-%m-%d %H:%M} UTC {result}"


def availability_section(probes: dict[str, dict], now: datetime) -> list[str]:
    """Nothing when no repository has a probe.json."""
    if not probes:
        return []
    month = f"{now:%Y-%m}"
    out = ["## Production availability", "",
           f"| Repository | Last result | {month}: failed days | Last {WINDOW_DAYS} days: days passed | Page checks up |",
           "|---|---|---|---|---|"]
    notes = []
    for repo, entry in probes.items():
        name = repo.split("/")[1]
        w = window(entry, now)
        failed = len(failed_days(entry, month))
        month_cell = f"{failed} <sub>of at most {ALLOWANCE}</sub>" if entry["runs"] else "_not measured_"
        passed = f"{w['passed']} of {w['days']}" if w["days"] else "_not measured_"
        up = f"{100 * w['up'] / w['pages']:.1f} % <sub>{num(w['up'])} of {num(w['pages'])}</sub>" if w["pages"] else "_not measured_"
        out.append(f"| {name} | {last_text(entry)} | {month_cell} | {passed} | {up} |")
        if w["days"] and w["days"] < WINDOW_DAYS:
            notes.append(f"{name}: {w['days']} of the last {WINDOW_DAYS} days have a result; a day without a run is neither "
                         "passed nor failed")
        if "error" in entry:
            kept = f"{instant(entry['checked_at']):%Y-%m-%d}" if entry.get("checked_at") else "no earlier run"
            notes.append(f"{name}: not read in the last run, its results are from {kept}: {cell(entry['error'])}")
    out += ["", "<sub>The production probe's daily results (Service Level Policy, §5, Available), read from each repository's "
            "`probe-*` artifacts and kept here after GitHub drops them at 90 days. A day's result is its newest run: "
            "an incident is a page that ended down or slow after its retries. Page checks up counts each page of each "
            "day's result.</sub>"]
    out += [f"<sub>{n}</sub>" for n in notes]
    return [*out, ""]


def availability_flags(probes: dict[str, dict], now: datetime) -> list[Flag]:
    """A line under Needs attention for each repository that failed more days of this calendar month than the policy
    allows. Fewer failed days raise nothing: the section shows them."""
    month = f"{now:%Y-%m}"
    flags = []
    for repo, entry in probes.items():
        failed = failed_days(entry, month)
        if len(failed) > ALLOWANCE:
            flags.append(Flag("🔴", "production", repo, None, (
                f"failed its daily production check on {len(failed)} days of {month} "
                f"({', '.join(d[8:] for d in failed)}); the Service Level Policy allows {ALLOWANCE}",)))
    return flags
