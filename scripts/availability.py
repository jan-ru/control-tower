#!/usr/bin/env python3
"""The production probe's daily results of the repositories that run one (#91, docs/specs/availability.md).

    python3 scripts/availability.py [HISTORY]

A source in sources.toml with `probe = true` runs a scheduled probe that uploads one `probe-<run>-<attempt>` artifact
per run, kept 90 days (my-svelte-app's probe.yml, its ADR-018): `probe-result.json`, `{"schema": 1, "started_at",
"outcome": "ok" | "incident", "pages": [{"path", "outcome": "up" | "slow" | "down", "status", "ms", "checks"}]}`.
This script downloads the artifacts it has not stored yet, with the collector's token (Actions: read), and keeps every
run it read in HISTORY/<owner>/<name>/probe.json, so the record outlives the artifacts' 90 days: per run its artifact
name, start time, outcome and each page's outcome and time. Runs are only added, never rewritten.

An artifact that is not a result this script understands is skipped and counted, not stored. A repository that cannot
be read keeps its file from the run before, with the error, and the script exits 1 after writing; 0 otherwise.
Standard library only.
"""

from __future__ import annotations

import io
import json
import sys
import zipfile
from collections.abc import Callable, Sequence
from datetime import datetime, timezone
from pathlib import Path

import sources as sources_toml
from github import GitHub
from timestamps import instant

ROOT = Path(__file__).resolve().parent.parent
OUTPUT = "probe.json"
PREFIX = "probe-"
PAGES_PER_LISTING = 100  # GitHub's largest page
MAX_LISTINGS = 10  # pages of artifacts read in one run: 1,000, far beyond what the 90 days keep of a daily probe
OUTCOMES = ("ok", "incident")
PAGE_OUTCOMES = ("up", "slow", "down")


def parse_result(content: bytes) -> dict | None:
    """The run in a probe-result.json, reduced to what is kept, or None when the file is not one this reads."""
    try:
        data = json.loads(content)
        pages = data["pages"]
        if data["schema"] != 1 or data["outcome"] not in OUTCOMES or not isinstance(pages, list) or not pages:
            return None
        kept = [{"path": str(p["path"]), "outcome": p["outcome"], "ms": p.get("ms")} for p in pages]
        if any(p["outcome"] not in PAGE_OUTCOMES for p in kept):
            return None
        started = instant(data["started_at"])
    except (ValueError, KeyError, TypeError, AttributeError):
        return None
    return {"at": f"{started:%Y-%m-%dT%H:%M:%SZ}", "outcome": data["outcome"], "pages": kept}


def listing(api: Callable[..., bytes], repo: str, known: set[str], since: datetime | None = None) -> list[dict]:
    """The unexpired probe artifacts not stored yet, newest first, with `since` only those created from then on. Paging
    stops at a page whose probe artifacts are all stored already, at one that holds an artifact created before `since`
    (the artifacts are listed newest first), or at a short one."""
    found: list[dict] = []
    for page in range(1, MAX_LISTINGS + 1):
        listed = json.loads(api(f"repos/{repo}/actions/artifacts?per_page={PAGES_PER_LISTING}&page={page}")).get("artifacts", [])
        probes = [a for a in listed if a["name"].startswith(PREFIX) and not a.get("expired")]
        new = [a for a in probes if a["name"] not in known]
        found += [a for a in new if since is None or instant(a["created_at"]) >= since]
        past = since is not None and any(instant(a["created_at"]) < since for a in listed)
        if len(listed) < PAGES_PER_LISTING or (probes and not new) or past:
            break
    return found


def read_artifact(api: Callable[..., bytes], repo: str, artifact: dict) -> dict | None:
    """One artifact's run, with its name, or None when its zip does not hold a result this reads."""
    try:
        archive = zipfile.ZipFile(io.BytesIO(api(f"repos/{repo}/actions/artifacts/{artifact['id']}/zip")))
        run = parse_result(archive.read("probe-result.json"))
    except (zipfile.BadZipFile, KeyError):
        return None
    return {"id": artifact["name"], **run} if run else None


def collect(repos: Sequence[str], history: Path, api: Callable[..., bytes], now: datetime,
            since: datetime | None = None) -> tuple[dict[str, dict], list[str]]:
    """repo -> the document written to its probe.json, and the errors (one per repository that could not be read).
    An artifact created before `since` is not downloaded."""
    result: dict[str, dict] = {}
    errors: list[str] = []
    for repo in repos:
        path = history / repo / OUTPUT
        old = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {"runs": []}
        known = {r["id"] for r in old["runs"]}
        try:
            read, skipped = [], 0
            for artifact in listing(api, repo, known, since):
                run = read_artifact(api, repo, artifact)
                if run:
                    read.append(run)
                else:
                    skipped += 1
        except Exception as error:  # one unreadable repository must not hold back the others
            result[repo] = {**old, "repo": repo, "error": str(error)}
            errors.append(f"{repo}: probe results not read, kept those of {old.get('checked_at') or 'no earlier run'}: {error}")
            continue
        if skipped:
            print(f"{repo}: {skipped} probe artifact(s) skipped: not a result this reads", file=sys.stderr)
        runs = sorted([*old["runs"], *read], key=lambda r: (r["at"], r["id"]))
        result[repo] = {"repo": repo, "checked_at": f"{now:%Y-%m-%dT%H:%M:%SZ}", "runs": runs}
    return result, errors


def probed(config: dict) -> list[str]:
    """The repositories of the sources that say `probe = true`, once each."""
    return list(dict.fromkeys(s["repo"] for s in config["source"] if s.get("probe")))


def main(argv: Sequence[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else list(argv)
    history = Path(args[0]).resolve() if args else ROOT / "history"
    repos = probed(sources_toml.load(ROOT))
    docs, errors = collect(repos, history, GitHub(), datetime.now(timezone.utc))
    for repo, doc in docs.items():
        (history / repo).mkdir(parents=True, exist_ok=True)
        (history / repo / OUTPUT).write_text(json.dumps(doc, indent=1) + "\n", encoding="utf-8")
    print(f"Wrote the probe results of {len(docs)} repositor{'y' if len(docs) == 1 else 'ies'}: "
          + ", ".join(f"{r.split('/')[1]} {len(d['runs'])} runs" for r, d in docs.items()))
    for error in errors:
        print(error, file=sys.stderr)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
