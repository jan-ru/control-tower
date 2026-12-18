#!/usr/bin/env python3
"""What got worse between two indexes (ADR-0028): the body of the daily issue, or nothing.

    python3 scripts/worse.py OLD_INDEX NEW_INDEX [--date YYYY-MM-DD] [--schedules OLD_SCHEDULES NEW_SCHEDULES]

Prints the issue's Markdown body to stdout when any repository got worse, and nothing when none did; the workflow
opens, updates or closes the one issue from that. Exit 0 either way; 2 on a usage error or an unreadable index.

Worse, per repository read in both indexes (a repository new in NEW is not compared, as in `ct changes`):

- a count in WORSE that went up: features without a spec, untested statements;
- more check errors (the registry check's errors, `check_errors`);
- not read in NEW (`error`) where it was read in OLD;
- a scheduled job (schedules.json, scripts/schedules.py) that was `ok` in OLD_SCHEDULES and is `failing`, `late` or
  `disabled` in NEW_SCHEDULES. When either file is missing, no job is compared.

A gap that was there in OLD as well raises nothing (ADR-0028 point 4). What improved is listed under the worse, and
only when something got worse, so the issue is never noise. Standard library only.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Mapping, Sequence
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote

WORSE = {"features_without_spec": "features without a spec", "statements_untested": "untested statements"}


def _counts(entry: Mapping) -> dict[str, int]:
    metrics = entry.get("metrics", {})
    return {**{k: metrics.get(k, 0) for k in WORSE}, "check_errors": len(entry.get("check_errors") or [])}


LABELS = {**WORSE, "check_errors": "registry check errors"}


def compare(old: Mapping, new: Mapping) -> list[dict]:
    """One row per repository read in both indexes whose numbers changed: {repo, worse, better, unread}.

    *worse* and *better* map a count's key to [old, new]; *unread* is the read error, when NEW could not read a
    repository OLD did. Only rows with something worse or better are returned, in NEW's order.
    """
    rows = []
    for repo, n in new.get("repos", {}).items():
        o = old.get("repos", {}).get(repo)
        if o is None:
            continue
        unread = n.get("error") if "error" in n and "error" not in o else None
        before, after = _counts(o), _counts(n)
        worse = {k: [before[k], after[k]] for k in after if after[k] > before[k]}
        better = {k: [before[k], after[k]] for k in after if after[k] < before[k]}
        if worse or better or unread:
            rows.append({"repo": repo, "worse": worse, "better": better, "unread": unread})
    return rows


def compare_jobs(old: Mapping, new: Mapping) -> list[dict]:
    """One row per scheduled job in both files that went from `ok` to another state, or back: {repo, workflow, before,
    after}. A job new in NEW, or one that moves between two states other than `ok`, is not compared."""
    rows = []
    for repo, entry in new.get("repos", {}).items():
        before = {j["workflow"]: j["state"] for j in old.get("repos", {}).get(repo, {}).get("jobs", [])}
        for job in entry.get("jobs", []):
            was = before.get(job["workflow"])
            if was is not None and was != job["state"] and "ok" in (was, job["state"]):
                rows.append({"repo": repo, "workflow": job["workflow"], "before": was, "after": job["state"],
                             **({"watched": True} if job.get("watched") else {})})
    return rows


def got_worse(rows: Sequence[Mapping], jobs: Sequence[Mapping] = ()) -> bool:
    return any(r["worse"] or r["unread"] for r in rows) or any(j["before"] == "ok" for j in jobs)


def _kind(job: Mapping) -> str:
    return "watched workflow" if job.get("watched") else "scheduled job"


def _where(repo: str) -> str:
    return f"browser `#/gaps/{quote(repo, safe='')}`, or `ct gaps {repo.split('/')[-1]}`"


def body(rows: Sequence[Mapping], old: Mapping, new: Mapping, date: str, jobs: Sequence[Mapping] = ()) -> str:
    """The issue's body: what got worse, then what improved; empty when nothing got worse."""
    if not got_worse(rows, jobs):
        return ""
    lines = [f"The collection of {date} found numbers that got worse since the index before it "
             f"({old.get('generated_at')} → {new.get('generated_at')}). "
             "This issue is updated by each run while something is worse, and closed by the first run where nothing "
             "is ([ADR-0028](https://github.com/jan-ru/control-tower/blob/main/docs/adr/0028-the-quality-loop.md)).", "", "## Worse", ""]
    for r in rows:
        if r["unread"]:
            lines.append(f"- **{r['repo']}**: not read in this run, kept from the run before: {r['unread']}")
        for k, (a, b) in r["worse"].items():
            lines.append(f"- **{r['repo']}**: {LABELS[k]} {a} → **{b}** ({_where(r['repo'])})")
    for j in jobs:
        if j["before"] == "ok":
            lines.append(f"- **{j['repo']}**: {_kind(j)} {j['workflow']} ok → **{j['after']}** (REPORT.md, Scheduled jobs)")
    better = [f"- {repo}: {LABELS[k]} {a} → {b}" for repo, k, a, b in
              ((r["repo"], k, a, b) for r in rows for k, (a, b) in r["better"].items())]
    better += [f"- {j['repo']}: {_kind(j)} {j['workflow']} {j['before']} → ok" for j in jobs if j["after"] == "ok"]
    if better:
        lines += ["", "## Better", ""] + better
    lines += ["", f"The full comparison: `ct changes <previous index.json>`, or the browser's `#/changes`."]
    return "\n".join(lines) + "\n"


def _read(path: str) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def main(argv: Sequence[str] | None = None) -> int:
    args = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    args.add_argument("old")
    args.add_argument("new")
    args.add_argument("--date", default=f"{datetime.now(timezone.utc):%Y-%m-%d}")
    args.add_argument("--schedules", nargs=2, metavar=("OLD_SCHEDULES", "NEW_SCHEDULES"))
    ns = args.parse_args(argv)
    try:
        old, new = _read(ns.old), _read(ns.new)
    except (OSError, ValueError) as error:
        print(f"worse.py: cannot read an index: {error}", file=sys.stderr)
        return 2
    jobs: list[dict] = []
    if ns.schedules and all(Path(p).is_file() for p in ns.schedules):
        try:
            jobs = compare_jobs(_read(ns.schedules[0]), _read(ns.schedules[1]))
        except (OSError, ValueError, KeyError, AttributeError, TypeError) as error:
            print(f"worse.py: cannot compare the scheduled jobs, left out: {error}", file=sys.stderr)
    if hasattr(sys.stdout, "reconfigure"):  # the arrows, whatever the locale
        sys.stdout.reconfigure(encoding="utf-8")
    sys.stdout.write(body(compare(old, new), old, new, ns.date, jobs))
    return 0


if __name__ == "__main__":
    sys.exit(main())
