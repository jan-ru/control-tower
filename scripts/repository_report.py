#!/usr/bin/env python3
"""The report a repository makes of itself (docs/adr/0051-the-report-format-version-1.md, #229).

    python3 scripts/repository_report.py REPO CHECKOUT OUT

REPO is a repository in sources.toml, CHECKOUT a checkout of it with its full history and tags. It collects what the daily
collection collects, for this one repository and from an empty directory, and writes

- OUT/report.json, which passes schema/report.v1.schema.json: what may leave the repository (scripts/report_document.py);
- OUT/REPORT.md, the page of today for one repository, also added to GITHUB_STEP_SUMMARY.

Five parts are read side by side, and each fails on its own: what fails is named in `not_read` with the class of its error.
The text of an error goes nowhere, not to the output either: it could hold anything (Information Protection Policy, §5).
A document the schema refuses loses the parts that fail; when it fails elsewhere, it is not written.

The environment: GITHUB_TOKEN; PROGRAM_SHA, the commit of this program (without it, its checkout's); GITHUB_REPOSITORY_ID,
GITHUB_RUN_ID and GITHUB_RUN_ATTEMPT, 0 without them. Exits 0 when everything was read, 1 when something was not or no
document was made, 2 on a usage error: a repository that is not in sources.toml, or a checkout without its history.

Standard library only, Python 3.14+.
"""

from __future__ import annotations

import contextlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Callable, Mapping, Sequence
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path

import availability
import collect
import dependencies
import index
import report
import schedules
import sources as sources_toml
from advisories import osv_api
from git_commits import GitCommits
from github import GitHub
from report_document import FORMAT, SCHEMA, document, public_jobs, why

ROOT = Path(__file__).resolve().parent.parent
PRODUCTION_DAYS = 35  # the calendar month and the page's 30 days
LARGEST = 1_000_000  # bytes of report.json
PARTS = tuple(FORMAT["properties"]["not_read"]["items"]["properties"]["part"]["enum"])
MOST_NOT_READ = FORMAT["properties"]["not_read"]["maxItems"]

# What cannot be made without a part: releases are told apart by their measurements, and the SBOMs are the latest releases'.
NEEDED_BY = {"measurements": ("releases", "delivery", "advisories", "dependencies"),
             "releases": ("delivery", "advisories", "dependencies"),
             "advisories": ("dependencies",)}
FILES = {"releases": "releases.json", "delivery": "deliveries.json", "advisories": "advisories.json", "dependencies": "components.json"}

Api = Callable[..., bytes]
Failures = list[tuple[str, str]]  # (part, why)


class UsageError(Exception):
    """The text is the program's own, as in NoDocument, so it may be printed."""


class NoDocument(Exception):
    pass


def clock() -> datetime:
    return datetime.now(timezone.utc)


def git(checkout: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(checkout), *args], check=True, capture_output=True, text=True).stdout.strip()


def write(path: Path, data: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data), encoding="utf-8")


# --- the five parts: each gives what it read, and what it could not ------------------------------------------------------


def with_dependents(failures: Failures) -> Failures:
    """What needs a part that was not read was not read either, and is named too, once: left out alone, `advisories`
    would read as a repository without an SBOM."""
    found = list(failures)
    for part, reason in failures:
        found += [(p, reason) for p in NEEDED_BY.get(part, ()) if p not in {f[0] for f in found}]
    return found


def read_collection(repo: str, sources: list[dict], checkout: Path, history: Path, api: Api, now: datetime, window_days: int,
                    schemas: Callable, osv: Callable) -> Failures:
    """Writes what collect.py writes, in *history*; a file whose part was not read is not there."""
    try:
        result = collect.collect(sources, history, api=api, now=now, osv=osv, schemas=schemas, since=now - timedelta(days=window_days),
                                 commits=lambda _repo, branch: GitCommits(checkout, branch))
    except Exception as error:  # noqa: BLE001 (nothing half collected is reported)
        shutil.rmtree(history)
        history.mkdir()
        return with_dependents([("measurements", why(error))])
    unmeasured: Failures = [(p, why(e)) for p, e in zip(result.parts, result.errors, strict=True) if p == "measurements"]
    unmeasured += [("measurements", "invalid")] * len(result.invalid)
    others = [(p, why(e)) for p, e in zip(result.parts, result.errors, strict=True) if p != "measurements"]
    if unmeasured and any(s["kind"] == "release" for s in sources):
        if not result.stored:  # no release's artifact is known, so what is made of the releases would say there are none
            for name in FILES.values():
                (history / repo / name).unlink(missing_ok=True)
            return with_dependents(unmeasured)
        others = unmeasured + others  # the newest release of an artifact may be the one whose file was not read
        unmeasured = []
    path = history / repo / FILES["advisories"]
    if path.exists():
        read = json.loads(path.read_text(encoding="utf-8"))
        write(path, {**read, "releases": [{**e, "error": why(e["error"])} if "error" in e else e for e in read["releases"]]})
    return unmeasured + with_dependents(others)


def read_jobs(repo: str, watch: list[str], history: Path, api: Api, now: datetime) -> tuple[dict | None, Failures]:
    read, errors = schedules.collect([repo], history, api, now, {repo: watch})
    return (None, [("jobs", why(errors[0]))]) if errors else (read, [])


def read_production(repo: str, history: Path, api: Api, now: datetime) -> tuple[dict | None, Failures]:
    downloaded = []

    def counting(*args: str) -> bytes:
        answer = api(*args)
        if args[-1].endswith("/zip"):
            downloaded.append(args[-1])
        return answer

    read, errors = availability.collect([repo], history, counting, now, since=now - timedelta(days=PRODUCTION_DAYS))
    if errors:
        return None, [("production", why(errors[0]))]
    runs = read[repo]["runs"]
    if len(downloaded) == len(runs):
        return read[repo], []
    return read[repo] if runs else None, [("production", "invalid")]  # else a day would read as one without a run


def read_index(repo: str, api: Api, now: datetime) -> tuple[dict | None, Failures]:
    refused: list[Exception] = []

    def noting(*args: str) -> bytes:
        try:
            return api(*args)
        except Exception as error:
            if args[-1].startswith("search/issues"):  # index.py prints this one and goes on
                refused.append(error)
            raise

    entry = index.scan([repo], noting, {}, now)[repo]
    if "error" in entry:
        return None, [("counts", why(entry["error"]))]
    counted = "open_issues" in entry["metrics"]
    return entry, [] if counted else [("open_issues", why(refused[-1] if refused else ""))]


def read_links(repo: str, api: Api, now: datetime) -> tuple[list[dict] | None, Failures]:
    read = dependencies.scan([repo], api, {}, now)[repo]
    return (None, [("links", why(read["error"]))]) if "error" in read else (read["edges"], [])


def about(repo: str, checkout: Path, api: Api) -> dict:
    """The repository's branch, commit and whether it is private, when the index could not be read."""
    try:
        answer = json.loads(api(f"repos/{repo}"))
        branch = answer["default_branch"]
        return {"branch": branch, "private": answer["private"], "commit": GitCommits(checkout, branch).at(None)}
    except Exception as error:  # noqa: BLE001
        raise NoDocument(f"the repository itself could not be read ({why(error)})") from None


# --- the document ------------------------------------------------------------------------------------------------------


def field_names(schema: object) -> set[str]:
    """Every name the schema gives a field."""
    if isinstance(schema, list):
        return set().union(*map(field_names, schema))
    if not isinstance(schema, dict):
        return set()
    return set(schema.get("properties", {})).union(*map(field_names, schema.values()))


def failing_fields(verdict: str) -> list[str]:
    """The fields a check names, such as `counts.loc`: never the value, nor a key that is not the schema's own."""
    known, found = field_names(FORMAT), []
    for path in re.findall(r"^<file 0>::\$(\S*?): ", verdict, re.MULTILINE):
        names = []
        for name in re.sub(r"\[[0-9]+\]", "", path).split(".")[1:]:
            if name not in known:
                break
            names.append(name)
        found.append(".".join(names) or "the document")
    return list(dict.fromkeys(found))


def refused_fields(doc: dict, schemas: Callable) -> list[str]:
    try:
        [verdict] = schemas([doc], schema=SCHEMA)
    except Exception:  # noqa: BLE001
        raise NoDocument("the schema check did not run") from None
    if verdict is None:
        return []
    fields = failing_fields(verdict)
    if not fields:
        raise NoDocument("the schema check did not run")
    return fields


def checked(doc: dict, schemas: Callable) -> dict:
    """The document as the schema takes it: a part it refuses is left out and named."""
    fields = refused_fields(doc, schemas)
    parts = {f.split(".")[0] for f in fields} & set(PARTS)
    if parts:
        kept = {name: value for name, value in doc.items() if name not in parts}
        doc = {**kept, "not_read": doc["not_read"] + [{"part": p, "why": "invalid"} for p in PARTS if p in parts]}
        fields = refused_fields(doc, schemas)
    if fields:
        raise NoDocument(f"the schema refuses {', '.join(fields)}")
    return doc


def serialised(doc: dict) -> bytes:
    try:
        content = json.dumps(doc, allow_nan=False).encode() + b"\n"
    except ValueError:
        raise NoDocument("it holds a number that is not finite") from None
    if len(content) > LARGEST:
        raise NoDocument(f"it is larger than {LARGEST:,} bytes")
    return content


# --- the program -------------------------------------------------------------------------------------------------------


def run_of(repo: str, env: Mapping[str, str]) -> dict:
    number = int(env.get("GITHUB_RUN_ID") or 0)
    return {"repository_id": int(env.get("GITHUB_REPOSITORY_ID") or 0), "id": number,
            "attempt": int(env.get("GITHUB_RUN_ATTEMPT") or 0),
            **({"url": f"https://github.com/{repo}/actions/runs/{number}"} if number else {}),
            "program": env.get("PROGRAM_SHA") or git(ROOT, "rev-parse", "HEAD")}


def check_checkout(checkout: Path) -> None:
    """In a shallow one git counts too few commits without a word."""
    try:
        shallow = git(checkout, "rev-parse", "--is-shallow-repository")
    except (OSError, subprocess.CalledProcessError):
        raise UsageError("CHECKOUT is no git checkout") from None
    if shallow != "false":
        raise UsageError("CHECKOUT is shallow: it must have its full history (fetch-depth: 0)")


def make(repo: str, checkout: Path, out: Path, api: Api, env: Mapping[str, str], now: datetime, *,
         schemas: Callable = collect.check_schemas, osv: Callable = osv_api) -> tuple[dict, str, bool]:
    """(the document, the page, whether everything was read), both written to *out*. Without a document the page is still
    written, and NoDocument says why."""
    (out / "report.json").unlink(missing_ok=True)  # one of an earlier run must not be sent for this one
    config = sources_toml.load(ROOT)
    sources = [s for s in config["source"] if s["repo"] == repo]
    if not sources:
        raise UsageError("REPO is not in sources.toml")
    check_checkout(checkout)
    overdue, grace = config.get("release_overdue_days", report.OVERDUE_DAYS), config.get("advisory_grace_days", report.GRACE_DAYS)
    window, fix = config.get("dora_window_days", report.WINDOW_DAYS), config.get("fix_release_days", report.FIX_DAYS)
    watch = [name for s in sources for name in s.get("watch", [])]

    # The history holds the texts of errors for a while, so it is not in *out*. What the scripts print holds them too.
    with tempfile.TemporaryDirectory() as tmp:
        history = Path(tmp) / "history"
        history.mkdir()
        with ThreadPoolExecutor(5) as pool, contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            collection = pool.submit(read_collection, repo, sources, checkout, history, api, now, window, schemas, osv)
            reading = {"jobs": pool.submit(read_jobs, repo, watch, history, api, now),
                       "counts": pool.submit(read_index, repo, api, now),
                       "links": pool.submit(read_links, repo, api, now)}
            if any(s.get("probe") for s in sources):
                reading["production"] = pool.submit(read_production, repo, history, api, now)
            failures = collection.result()
            read = {}
            for part, future in reading.items():
                try:
                    read[part], failed = future.result()
                except Exception as error:  # noqa: BLE001
                    read[part], failed = None, [(part, why(error))]
                failures += failed
        if len(failures) > MOST_NOT_READ:
            failures = list(dict.fromkeys(failures))
        not_read = [{"part": part, "why": reason} for part, reason in sorted(failures, key=lambda f: PARTS.index(f[0]))]
        unread = {n["part"] for n in not_read}

        entry = read["counts"] or about(repo, checkout, api)
        if read["counts"]:
            write(history / "index.json", {"repos": {repo: entry}})
        if read.get("production"):
            write(history / repo / availability.OUTPUT, read["production"])
        jobs = read["jobs"]
        if jobs:  # the flags and the document take the names that may leave, the page the full ones
            write(history / schedules.OUTPUT, {**jobs, "repos": {repo: {"jobs": public_jobs(jobs["repos"][repo]["jobs"])}}})
        flags = report.all_flags(history, sources, now, overdue, grace, unread=unread)
        doc = document(repo, history, entry, read["links"], flags, not_read, run_of(repo, env), now, window_days=window, fix_days=fix)
        if jobs:
            write(history / schedules.OUTPUT, jobs)

        out.mkdir(parents=True, exist_ok=True)
        refusal = None
        try:
            doc = checked(doc, schemas)
            (out / "report.json").write_bytes(serialised(doc))
        except NoDocument as error:
            refusal = error
        made = True
        try:
            page = report.render(history, sources, now, overdue, grace, window, fix, single=True, not_read=doc["not_read"])
        except Exception:  # noqa: BLE001 (the document is made)
            page, made = "# System health\n\nThe page could not be made.\n", False
    (out / "REPORT.md").write_text(page, encoding="utf-8", errors="replace")
    if env.get("GITHUB_STEP_SUMMARY"):
        with open(env["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8", errors="replace") as f:
            f.write(page)
    if refusal:
        raise refusal
    return doc, page, made and not doc["not_read"]


def main(argv: Sequence[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else list(argv)
    if len(args) != 3:
        print("usage: repository_report.py REPO CHECKOUT OUT", file=sys.stderr)
        return 2
    repo, checkout, out = args[0], Path(args[1]).resolve(), Path(args[2]).resolve()
    try:
        doc, _, complete = make(repo, checkout, out, GitHub(), os.environ, clock())
    except UsageError as error:
        print(error, file=sys.stderr)
        return 2
    except NoDocument as error:
        print(f"No report.json: {error}", file=sys.stderr)
        return 1
    except Exception as error:  # noqa: BLE001 (a traceback would print the error's text)
        print(f"No report.json: {type(error).__name__}, {why(error)}", file=sys.stderr)
        return 1
    print(f"Wrote {out / 'report.json'} ({(out / 'report.json').stat().st_size:,} bytes, {len(doc['flags'])} flags) and REPORT.md")
    for text in dict.fromkeys(f"not read: {n['part']} ({n['why']})" for n in doc["not_read"]):
        print(text, file=sys.stderr)
    return 0 if complete else 1


if __name__ == "__main__":
    sys.exit(main())
