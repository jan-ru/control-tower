#!/usr/bin/env python3
"""The report a repository makes of itself (docs/adr/0051-the-report-format-version-1.md, #229).

    python3 scripts/repository_report.py REPO CHECKOUT OUT

REPO is a repository in sources.toml, CHECKOUT a checkout of it with its full history and tags. It collects what the daily
collection collects, for this one repository and from an empty directory, and writes

- OUT/report.json, which passes schema/report.v1.schema.json: what may leave the repository (scripts/report_document.py);
- OUT/REPORT.md, the page of today for one repository, also added to GITHUB_STEP_SUMMARY.

Five parts are read side by side, and each fails on its own: what fails is named in `not_read` with the class of its error.
The text of an error goes nowhere, not to the output either: it could hold anything (Information Protection Policy, §5).
A part that is present and also named is incomplete. A document the schema refuses loses the parts that fail; when it
fails elsewhere, it is not written, and the page still is.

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
from pathlib import Path, PurePosixPath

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
from report_document import FORMAT, OF_THE_REGISTRY, SCHEMA, document, public_jobs, why

ROOT = Path(__file__).resolve().parent.parent
PRODUCTION_DAYS = 35  # the calendar month and the page's 30 days
LARGEST = 200_000  # bytes of report.json; report-app/src/receiver.ts holds the same number (ADR-0052)
PARTS = tuple(FORMAT["properties"]["not_read"]["items"]["properties"]["part"]["enum"])
MOST_NOT_READ = FORMAT["properties"]["not_read"]["maxItems"]

# What cannot be made without a part: releases are told apart by their measurements, and the SBOMs are the latest releases'.
NEEDED_BY = {"measurements": ("releases", "delivery", "advisories", "dependencies"),
             "releases": ("delivery", "advisories", "dependencies"),
             "advisories": ("dependencies",)}
FILES = {"releases": "releases.json", "delivery": "deliveries.json", "advisories": "advisories.json", "dependencies": "components.json"}
TEST_DIRECTORIES = frozenset({"test", "tests", "fixtures", "__fixtures__", "testdata"})  # a file there may be broken on purpose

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
    if any(s["kind"] == "release" for s in sources):
        nothing = bool(unmeasured) and not result.stored
        told = dict(with_dependents(unmeasured)[len(unmeasured):]) if nothing else {}
        for lost in result.lost:  # an older one is missing from the delivery figures only
            for part in NEEDED_BY["measurements"] if lost.may_be_latest or lost.misattributed else ("delivery",):
                told.setdefault(part, why(lost.error) if lost.error else "invalid")
        if nothing or any(lost.may_be_latest for lost in result.lost):
            # What is made of the releases would say there is none, or that an older one is the latest.
            for name in FILES.values():
                (history / repo / name).unlink(missing_ok=True)
            return unmeasured + list(told.items())
        unmeasured += told.items()
    path = history / repo / FILES["advisories"]
    if path.exists():
        read = json.loads(path.read_text(encoding="utf-8"))
        write(path, {**read, "releases": [{**e, "error": why(e["error"])} if "error" in e else e for e in read["releases"]]})
    return unmeasured + with_dependents(others)


def read_jobs(repo: str, watch: list[str], history: Path, api: Api, now: datetime) -> tuple[dict | None, Failures]:
    read, errors = schedules.collect([repo], history, api, now, {repo: watch})
    return (None, [("jobs", why(errors[0]))]) if errors else (read, [])


def read_production(repo: str, history: Path, api: Api, now: datetime) -> tuple[dict | None, Failures]:
    downloaded, refused = [], []

    def noting(*args: str) -> bytes:
        """A result that cannot be downloaded costs no other: availability.py skips an empty one."""
        if not args[-1].endswith("/zip"):
            return api(*args)
        try:
            answer = api(*args)
        except Exception as error:  # noqa: BLE001
            refused.append(error)
            return b""
        downloaded.append(args[-1])
        return answer

    read, errors = availability.collect([repo], history, noting, now, since=now - timedelta(days=PRODUCTION_DAYS))
    if errors:
        return None, [("production", why(errors[0]))]
    runs = read[repo]["runs"]
    failures = [("production", why(e)) for e in refused] + [("production", "invalid")] * (len(downloaded) - len(runs))
    return read[repo] if runs or not failures else None, failures  # unsaid, its day would read as a day without a run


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
    failures = [] if "open_issues" in entry["metrics"] else [("open_issues", why(refused[-1] if refused else ""))]
    # Of a features.toml that does not parse index.py keeps the errors only. One that parses but names no feature, with
    # errors, looks the same, and its zeros say as little.
    unusable = entry["registry"] and entry["check_errors"] and not entry["features"]
    if unusable or not entry["registry"]:  # index.py writes 0 for what it could not count
        measured = {k: v for k, v in entry["metrics"].items() if k not in OF_THE_REGISTRY}
        entry = {**entry, "registry": False, "metrics": measured}
    return entry, [("counts", "invalid")] * bool(unusable) + failures


def read_links(repo: str, api: Api, now: datetime) -> tuple[list[dict] | None, Failures]:
    """Its edges to the repositories of the system, spelled as the system does: a file may name others, which are not for a report."""
    system = {r.lower(): r for r in index.repositories(ROOT)}
    unparsed: list[str] = []
    read = dependencies.scan([repo], api, {}, now, unparsed)[repo]
    if "error" in read:
        return None, [("links", why(read["error"]))]
    broken = any(not TEST_DIRECTORIES & set(PurePosixPath(path).parts[:-1]) for path in unparsed)
    edges = [{**e, "target": system[e["target"].lower()]} for e in read["edges"] if e["target"].lower() in system]
    return edges, [("links", "invalid")] if broken else []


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


def bare_page(not_read: list[dict]) -> str:
    return "\n".join(["# System health", "", "The page could not be made.", "",
                      *(["## Not read", "", *report.not_read_lines(not_read), ""] if not_read else [])])


def make(repo: str, checkout: Path, out: Path, api: Api, env: Mapping[str, str], now: datetime, *,
         schemas: Callable = collect.check_schemas, osv: Callable = osv_api) -> tuple[dict, str, bool]:
    """(the document, the page, whether everything was read), both written to *out*. Without a document the page is still
    written, and NoDocument says why."""
    for name in ("report.json", "REPORT.md"):  # those of an earlier run must not be sent or read for this one's
        (out / name).unlink(missing_ok=True)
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
        # The pool inside the redirects: on leaving it waits for its threads, which may still print.
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()), ThreadPoolExecutor(5) as pool:
            collection = pool.submit(read_collection, repo, sources, checkout, history, api, now, window, schemas, osv)
            reading = {"jobs": pool.submit(read_jobs, repo, watch, history, api, now),
                       "counts": pool.submit(read_index, repo, api, now),
                       "links": pool.submit(read_links, repo, api, now)}
            if any(s.get("probe") for s in sources):
                reading["production"] = pool.submit(read_production, repo, history, api, now)
            try:
                failures, collected = collection.result(), True
            except Exception as error:  # noqa: BLE001
                failures, collected = with_dependents([("measurements", why(error))]), False
            read = {}
            for part, future in reading.items():
                try:
                    read[part], failed = future.result()
                except Exception as error:  # noqa: BLE001
                    read[part], failed = None, [(part, why(error))]
                failures += failed
        if not collected:  # nothing half collected is reported
            shutil.rmtree(history)
            history.mkdir()
        if len(failures) > MOST_NOT_READ:
            failures = list(dict.fromkeys(failures))
        not_read = [{"part": part, "why": reason} for part, reason in sorted(failures, key=lambda f: PARTS.index(f[0]))]
        unread = {n["part"] for n in not_read}

        if read["counts"]:
            write(history / "index.json", {"repos": {repo: read["counts"]}})
        if read.get("production"):
            write(history / repo / availability.OUTPUT, read["production"])
        public = None
        if jobs := read["jobs"]:  # the page takes the full names, the flags of the document those that may leave
            write(history / schedules.OUTPUT, jobs)
            public = {**jobs, "repos": {repo: {"jobs": public_jobs(jobs["repos"][repo]["jobs"])}}}

        out.mkdir(parents=True, exist_ok=True)
        doc, refusal = None, None
        try:
            entry = read["counts"] or about(repo, checkout, api)
            flags = report.all_flags(history, sources, now, overdue, grace, unread=unread, schedules=public)
            doc = document(repo, history, entry, read["links"], flags, not_read, run_of(repo, env), now, window_days=window, fix_days=fix)
            doc = checked(doc, schemas)
            (out / "report.json").write_bytes(serialised(doc))
        except NoDocument as error:
            refusal = error
        except Exception as error:  # noqa: BLE001 (without a document there is still a page)
            refusal = NoDocument(f"{type(error).__name__}, {why(error)}")
        not_read = doc["not_read"] if doc else not_read
        made = True
        try:
            page = report.render(history, sources, now, overdue, grace, window, fix, single=True, not_read=not_read)
        except Exception:  # noqa: BLE001 (nor may the page cost the document)
            page, made = bare_page(not_read), False
    (out / "REPORT.md").write_text(page, encoding="utf-8", errors="replace")
    if env.get("GITHUB_STEP_SUMMARY"):
        with open(env["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8", errors="replace") as f:
            f.write(page)
    if refusal:
        raise refusal
    return doc, page, made and not not_read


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
