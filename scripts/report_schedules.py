"""The Scheduled jobs section of REPORT.md (#157) and its lines under Needs attention, from schedules.json. Split from
report.py (#186).
"""

from __future__ import annotations

import json
from datetime import datetime, timedelta
from pathlib import Path

from jobs import kind_text
from report_text import cell, days_text
from timestamps import instant


def read_schedules(history: Path) -> dict | None:
    """schedules.json, written by scripts/schedules.py; None before its first run."""
    path = history / "schedules.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def _run_link(run: dict | None) -> str:
    return f"[{instant(run['at']):%Y-%m-%d %H:%M}]({run['url']})" if run else "never"


STATE_TEXT = {"ok": "ok", "late": "⏰ late", "failing": "❌ failing", "disabled": "⚪ disabled", "missing": "❓ missing",
              "unrecognised": "❓ unrecognised"}


def schedules_section(schedules: dict | None, now: datetime) -> list[str]:
    """Every scheduled workflow, with its last run and state (docs/specs/report.md); nothing before the first check."""
    if schedules is None:
        return []
    out = ["## Scheduled jobs", "", "| Repository | Workflow | Schedule | Last run | Last success | State |", "|---|---|---|---|---|---|"]
    notes = []
    for repo, entry in schedules["repos"].items():
        name = repo.split("/")[1]
        if not entry["jobs"]:
            out.append(f"| {name} | _no scheduled workflows_ | | | | |")
        for j in entry["jobs"]:
            when = ", ".join(f"`{cell(s)}`" for s in j["schedule"]) + (f" {cell(j['cadence'])}" if j.get("cadence") else "")
            run = j["last_run"]
            last = f"{_run_link(run)} {cell(run['conclusion'])}" if run else "never"
            out.append(f"| {name} | {cell(j['workflow'])} | {when} | {last} | {_run_link(j['last_success'])} | "
                       f"{STATE_TEXT.get(j['state'], cell(j['state']))} |")
        if "error" in entry:
            kept = f"{instant(entry['checked_at']):%Y-%m-%d}" if entry.get("checked_at") else "no earlier run"
            notes.append(f"{name}: not read in the last run, its jobs are from {kept}: {cell(entry['error'])}")
    checked = instant(schedules["checked_at"])
    age = f", {days_text((now - checked).days)} ago" if now - checked > timedelta(days=1) else ""
    notes.append(f"Checked {checked:%Y-%m-%d %H:%M} UTC{age}. Scheduled GitHub Actions workflows, the workflows watched "
                 "in sources.toml (latest run that failed, timed out or succeeded; never late) and Dependabot entries "
                 "(their full update runs) of each repository in sources.toml; late is no scheduled run for twice the "
                 "longest gap its schedule allows.")
    return [*out, "", *[f"<sub>{n}</sub>" for n in notes], ""]


def schedule_flags(schedules: dict | None) -> list[str]:
    """A line under Needs attention for each job that is failing, late, disabled or missing, and one per repository
    whose Dependabot run titles are not recognised."""
    flags = []
    for repo, entry in (schedules or {"repos": {}})["repos"].items():
        name = repo.split("/")[1]
        for j in entry["jobs"]:
            job, run, every = cell(j["workflow"]), j["last_run"], cell(j.get("cadence") or ", ".join(j["schedule"]))
            kind = kind_text(j)
            if j["state"] == "failing":
                success = j["last_success"]
                since = f"last succeeded {instant(success['at']):%Y-%m-%d}" if success else "never succeeded"
                flags.append(f"❌ **{name}**: {kind} {job} failed on {instant(run['at']):%Y-%m-%d} ([run]({run['url']})), {since}")
            elif j["state"] == "late":
                ran = f"has not run since {instant(run['at']):%Y-%m-%d}" if run else "has never run"
                flags.append(f"⏰ **{name}**: {kind} {job} {ran} ({every})")
            elif j["state"] == "disabled":
                flags.append(f"⚪ **{name}**: {kind} {job} is disabled in GitHub Actions")
            elif j["state"] == "missing":
                flags.append(f"❓ **{name}**: {kind} {job} is not in GitHub Actions (`watch` in sources.toml)")
        unrecognised = sum(j["state"] == "unrecognised" for j in entry["jobs"])
        if unrecognised:
            flags.append(f"❓ **{name}**: Dependabot run titles not recognised, so its {unrecognised} "
                         f"{'entry' if unrecognised == 1 else 'entries'} cannot be matched to their runs "
                         "(`RUN_TITLE` in scripts/schedules.py)")
    return flags
