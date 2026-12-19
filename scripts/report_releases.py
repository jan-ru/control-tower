"""The Releases section of REPORT.md (docs/adr/0007-release-status.md), from each repository's releases.json. Split
from report.py (#186).
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

from report_text import cell, days_text, frozen_text, label, num
from timestamps import instant


Checked = tuple[datetime, list[dict], list[dict], str | None]  # when checked, the release entries, the releases without metrics.json, the last change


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
                       [{"repo": repo, **m} for m in data.get("missing_metrics", [])], data.get("last_change"))
    return found


def releases_section(releases: dict[str, Checked | None], now: datetime) -> list[str]:
    out = ["## Releases", "", "| Repository | Release | Published | Age | Commits since | Last change |", "|---|---|---|---|---|---|"]
    for repo, checked in releases.items():
        if checked is None:
            out.append(f"| {repo.split('/')[1]} | _not collected yet_ | | | | |")
            continue
        frozen = frozen_text(checked[0], now)
        _, entries, missing, changed = checked
        last = f"{instant(changed):%Y-%m-%d}" if changed else "—"
        if not entries and not missing:
            out.append(f"| {repo.split('/')[1]} | _no release_ | | |{frozen} | {last} |")
        for e in entries:
            basis = "in its packages" if e["counted"] == "paths" else "whole repository"
            unmatched = f" <sub>no path for: {cell(', '.join(e['unmatched']))}</sub>" if e.get("unmatched") else ""
            out.append(f"| {label(e)} | [{cell(e['tag'])}]({e['url']}) | {instant(e['published_at']):%Y-%m-%d} | "
                       f"{days_text((now - instant(e['published_at'])).days)} | {num(e['commits_since'])} <sub>{basis}</sub>{unmatched}{frozen} | {last} |")
    for repo, checked in releases.items():
        if checked and checked[2]:
            tags = ", ".join(f"[{cell(m['tag'])}]({m['url']})" for m in checked[2])
            out.append(f"| {repo.split('/')[1]} | _no metrics.json_: {tags} | | |{frozen_text(checked[0], now)} | |")
    return [*out, ""]
