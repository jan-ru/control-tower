"""The Performance section of REPORT.md (docs/adr/0010-delivery-performance.md), from each repository's
deliveries.json. Split from report.py (#186).
"""

from __future__ import annotations

import json
import statistics
from datetime import datetime, timedelta
from pathlib import Path

from report_text import NM, days_text, frozen_text, label, lighthouse_short, num
from timestamps import instant


def read_deliveries(history: Path, listed: list[str]) -> dict[str, tuple[datetime, list[dict]]]:
    """repo -> (when checked, its delivery entries, each carrying its repo), for each deliveries.json stored."""
    found = {}
    for repo in listed:
        path = history / repo / "deliveries.json"
        if path.exists():
            data = json.loads(path.read_text(encoding="utf-8"))
            found[repo] = (instant(data["checked_at"]), [{"repo": repo, **e} for e in data["releases"]])
    return found


def lead_text(hours: float) -> str:
    return f"{hours:.1f} h" if hours < 48 else f"{hours / 24:.1f} days"


def delivery(entries: list[dict], now: datetime, window_days: int, fix_days: int) -> dict:
    """One artifact's figures over the window (ADR-0010): releases, median lead time, fix releases among settled ones."""
    ordered = sorted(entries, key=lambda e: instant(e["published_at"]))
    start = now - timedelta(days=window_days)
    leads, releases, fixed, settled = [], 0, 0, 0
    for i, e in enumerate(ordered):
        published = instant(e["published_at"])
        if published < start:
            continue
        releases += 1
        leads += e.get("lead_time_hours", [])
        following = instant(ordered[i + 1]["published_at"]) if i + 1 < len(ordered) else None
        if following is not None or now - published > timedelta(days=fix_days):
            settled += 1
            fixed += following is not None and following - published <= timedelta(days=fix_days)
    first = instant(ordered[0]["published_at"])
    return {"releases": releases, "lead": statistics.median(leads) if leads else None, "commits": len(leads),
            "fixed": fixed, "settled": settled, "since": max(start, first), "full": first <= start}


def performance_section(deliveries: dict[str, tuple[datetime, list[dict]]], docs: list[dict], now: datetime,
                        window_days: int, fix_days: int) -> list[str]:
    out = ["## Performance", ""]
    by_artifact: dict[tuple[str, str | None], list[dict]] = {}
    checked: dict[str, datetime] = {}
    for repo, (checked_at, entries) in deliveries.items():
        checked[repo] = checked_at
        for e in entries:
            by_artifact.setdefault((repo, e.get("artifact")), []).append(e)
    if not by_artifact:
        return [*out, "No delivery history collected yet (docs/adr/0010-delivery-performance.md).", ""]
    lighthouse = {(d["repo"], d.get("artifact")): lighthouse_short(d.get("performance", {})) for d in docs}
    out += ["| Repository | Releases | Lead time, median | Fix releases | Over | Lighthouse |", "|---|---|---|---|---|---|"]
    for key in sorted(by_artifact, key=lambda k: (k[0], k[1] is not None, k[1] or "")):
        entries = by_artifact[key]
        f = delivery(entries, now, window_days, fix_days)
        lead = f"{lead_text(f['lead'])} <sub>{num(f['commits'])} {'commit' if f['commits'] == 1 else 'commits'}</sub>" if f["lead"] is not None \
            else "— <sub>needs two releases</sub>"
        fixes = "— <sub>none settled yet</sub>" if not f["settled"] else \
            f"{f['fixed']} of {f['settled']} settled <sub>{100 * f['fixed'] / f['settled']:.0f} %</sub>"
        over = f"last {days_text(window_days)}" if f["full"] else f"since {f['since']:%Y-%m-%d}"
        out.append(f"| {label(entries[0])} | {num(f['releases'])} | {lead} | {fixes} | {over}{frozen_text(checked[key[0]], now)} | "
                   f"{lighthouse.get(key, NM)} |")
    return [*out, "", f"<sub>DORA's keys with release in place of deployment, from each artifact's releases since its first with a "
            f"metrics.json (docs/adr/0010-delivery-performance.md). Lead time: from a commit's committer date to its release, "
            f"the median over the window's commits. A fix release is the artifact's next release within {days_text(fix_days)}; a "
            f"release is settled once it is older than that or has a next one. Time to restore is left out: nothing records an "
            f"incident. Shown, never rated against DORA's bands.</sub>", ""]
