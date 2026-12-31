#!/usr/bin/env python3
"""Collect each repository's metrics.json into history/ (docs/adr/0002-pull-metrics-do-not-push.md).

    python3 scripts/collect.py [HISTORY]  # reads sources.toml, writes HISTORY (default history/); needs GH_TOKEN or gh signed in

CI keeps HISTORY on the `history` branch, because the ruleset on main takes changes only through pull requests.

How the data arrives: GitHub is called over HTTPS from this process, one kept-alive connection per thread (a download
follows GitHub's redirect without the token); one check-jsonschema process validates every fetched file; the sources,
the metrics.json downloads and the advisories an OSV querybatch names are fetched side by side; and a repository's
releases are listed once, for both the metrics and the release status. This replaced a run of one `gh` process per call
and one check-jsonschema per file, which wrote the same files in about 61 s where this takes 18 s (2026-12-07, live); a
Rust port took 15 s, too little to pay for a second language and a build step (control-tower#38).

This module is the run: fetching, validation, storing and the summary. What it derives per source lives beside it
(#185): the GitHub client in github.py, release status and delivery performance in releases.py, current advisories
in advisories.py.

For every source in sources.toml it fetches what the repository published (a workflow artifact or release assets),
validates each file and stores the valid ones as

    history/<owner>/<name>/<artifact>/<commit>.json      (<artifact> is `_repository` when the file names none)

One file per commit and artifact: a measurement already stored is not replaced. history/latest.json then lists the
newest measurement per repository and artifact, by `measured_at`, for the page.

A file is valid when it passes schema/metrics.v1.schema.json (checked by the same check-jsonschema as
scripts/validate.sh, set with CHECK) and the checks JSON Schema cannot express: its `repo` is the repository it was
fetched from, and its package names are unique (ADR-0004). An invalid file is reported and not stored (ADR-0002).

After the metrics it reads each source's release status (docs/adr/0007-release-status.md), whatever its kind, and
stores it as history/<owner>/<name>/releases.json, rewritten every run: the newest release per artifact and the commits
on the default branch since it, and the date of the branch's last commit (`last_change`). A release's artifact is the
one of the stored file whose `ref` is the release's tag,
never of an unvalidated asset.
Before the first release that has a stored file, the newest release is the repository's single entry. From it onwards a
release without a stored file gives no entry, while a stored file that names no artifact still counts for the repository;
releases before it without a file are ignored, and each later release without one is listed in `missing_metrics` (tag, published_at, url; omitted when empty). An artifact whose file lists `packages` counts the
commits that touch those paths, the others every commit. Counting every commit is also the fallback when a package name
is no path on the branch (the report names it) and when the compare lists fewer commits than `ahead_by`: never an
undercount. The collector reads only the first 300 files of a commit (the API pages up to 3000) and does not page
them. A source whose releases cannot be read keeps its old file.

From the same releases it keeps each artifact's delivery history (docs/adr/0010-delivery-performance.md) in
history/<owner>/<name>/deliveries.json, rewritten every run: one entry per release attributed to an artifact, and for
each that has an earlier one the commits between them (by packages, as above) with each commit's lead time, from its
committer date to the release's published_at, in hours. An entry already stored with the same previous release is
reused, so only new releases cost a compare. A source whose history cannot be read keeps its old file.

Then it keeps each latest release's advisories current (docs/adr/0008-current-advisories.md): for each entry of
releases.json whose release carries sbom.cdx.json, it reads the SBOM's purls (nested components included, deduplicated;
one without a version is counted as not_checked), asks api.osv.dev which advisories affect them (querybatch, then each
advisory once per run) and stores history/<owner>/<name>/advisories.json, rewritten every run: per release the
components, the advisories by severity and each advisory. Only the purls are sent. Ids that are aliases of each other
count as one advisory, with the highest score; an advisory counts once per affected package version. An npm advisory
that OSV lists only through an open range, while GitHub's stated range (`last_known_affected_version_range`) ends before
the version, is not counted but listed in `outside_stated_range` (docs/adr/0014-github-stated-range.md). Severity is the highest CVSS v3.x base score, computed by FIRST's formula;
an advisory without a v3 vector is `unscored`. Releases with a stored file but no SBOM, from the first release that
carried one, are listed in `missing_sbom`. A source none of whose releases carries an SBOM gets no file (an old one is
removed). When GitHub or OSV fails for a source its old file stays; an unreadable SBOM is an error for that release only.
For a source with `development_apart` (docs/adr/0049-development-tools-apart.md) the advisories against the components
that the SBOM marks as development dependencies are counted apart, in `development`, and `counts` is the product's.
From the same downloads it stores history/<owner>/<name>/components.json: each latest release's direct dependencies,
their footprint and its components, and one totals row per tag ever read
(docs/adr/0037-direct-dependencies-from-the-sboms-graph.md), without the development tools of such a source.
The SBOM's VEX (docs/adr/0013-recorded-not-affected-analyses.md): a `not_affected` entry with a justification from
CycloneDX's list and a detail is stored as `analysis` beside each advisory it names (by id or alias) on the components its
`affects` names (by bom-ref). Such an advisory leaves the severity counts for `not_affected`; an analysis that applies to
nothing is counted in `ignored_analyses`.

Standard library only, Python 3.14+. Exits 1 when any file was invalid, a source could not be read or checked, after storing
everything else, so one broken repository does not hold back the others.
"""

from __future__ import annotations

import io
import json
import os
import re
import shlex
import subprocess
import sys
import tempfile
import threading
import time
import zipfile
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Mapping

import components
import sources as sources_toml
from advisories import SBOM_ASSET, SEVERITIES, PrefetchingOsv, advisories_status, osv_api
from github import GitHub, all_releases, gh
from releases import WHOLE_REPOSITORY, Commits, deliveries_status, publishes_metrics, release_status
from timestamps import instant

ROOT = Path(__file__).resolve().parent.parent
SCHEMA = ROOT / "schema" / "metrics.v1.schema.json"
RUN_FILE = "run.json"  # when the last collection ran and how long it took, per source; report.py reads it
WINDOW_FLOOR = 10  # releases a windowed collection reads at least; a source's `releases` is the daily collection's


@dataclass
class Candidate:
    """One metrics.json as fetched, before it is trusted."""

    origin: str  # where it came from, for the report (an artifact or release asset URL)
    content: bytes
    release: dict | None = None  # in a windowed collection, the release it is an asset of
    error: Exception | None = None  # why it could not be downloaded, there too


@dataclass
class Lost:
    """A release of a windowed collection whose metrics.json tells nothing about it, so its artifact is unknown."""

    release: dict
    error: Exception | None  # None: its content is not right
    misattributed: bool = False  # a valid file about another ref than the release's tag
    may_be_latest: bool = False  # no release of its kind of tag that could be told apart is newer (as in in_window)


@dataclass
class Report:
    stored: list[str] = field(default_factory=list)
    already: list[str] = field(default_factory=list)
    invalid: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    empty: list[str] = field(default_factory=list)
    releases: dict[str, dict] = field(default_factory=dict)  # repo -> what was stored in its releases.json
    advisories: dict[str, dict] = field(default_factory=dict)  # repo -> what was stored in its advisories.json
    deliveries: dict[str, dict] = field(default_factory=dict)  # repo -> what was stored in its deliveries.json
    timings: dict[str, dict[str, float]] = field(default_factory=dict)  # repo -> seconds spent on it, per phase
    lost: list[Lost] = field(default_factory=list)
    parts: list[str] = field(default_factory=list)  # per entry of errors, the part of a report it costs (repository_report.py)

    def fail(self, part: str, error: str) -> None:
        self.errors.append(error)
        self.parts.append(part)

    @property
    def failed(self) -> bool:
        return bool(self.invalid or self.errors)


# --- fetching (through github.py's gh, which authenticates with GH_TOKEN) ---------------------------------------------


def fetch_artifact(source: dict, api: Callable[..., bytes] = gh, *, expired_is_unread: bool = False) -> list[Candidate]:
    """The metrics.json of the newest unexpired artifact from the branch. Without one: nothing published yet, but with
    `expired_is_unread` an error when an expired one is listed. The daily collection still has that one's measurement stored;
    a history that starts empty would say that nothing was ever published."""
    repo, name, branch = source["repo"], source["name"], source["branch"]
    listing = json.loads(api(f"repos/{repo}/actions/artifacts?name={name}&per_page=50"))
    of_branch = [a for a in listing.get("artifacts", []) if (a.get("workflow_run") or {}).get("head_branch") == branch]
    runs = [a for a in of_branch if not a.get("expired")]
    if not runs:
        if expired_is_unread and of_branch:
            raise ValueError(f"every artifact {name} of {repo} from {branch} has expired")
        return []
    newest = max(runs, key=lambda a: a["created_at"])
    archive = zipfile.ZipFile(io.BytesIO(api(f"repos/{repo}/actions/artifacts/{newest['id']}/zip")))
    if "metrics.json" not in archive.namelist():
        raise ValueError(f"artifact {newest['id']} of {repo} has no metrics.json (it holds {archive.namelist()})")
    return [Candidate(f"https://github.com/{repo}/actions/runs/{newest['workflow_run']['id']}", archive.read("metrics.json"))]


class Listings:
    """Each repository's releases, listed once (or the error listing them raised), shared by both stages."""

    def __init__(self, api: Callable[..., bytes]):
        self.api, self.lock, self.found = api, threading.Lock(), {}

    def get(self, repo: str) -> list[dict]:
        with self.lock:
            future = self.found.get(repo)
            if future is None:
                future = self.found[repo] = Future()
                owner = True
            else:
                owner = False
        if owner:
            try:
                future.set_result(all_releases(self.api, repo))
            except Exception as error:  # noqa: BLE001 (handed to whoever asks, as a listing of their own would raise it)
                future.set_exception(error)
        return future.result()


def tag_kind(release: dict) -> str:
    """The text of its tag before the first digit, such as `edu-`."""
    return re.split(r"\d", release["tag_name"], maxsplit=1)[0]


def mark_latest(lost: list[Lost], told: list[dict]) -> None:
    """`told`: the releases whose file names their artifact."""
    for x in lost:
        x.may_be_latest = not any(tag_kind(r) == tag_kind(x.release) and instant(r["published_at"]) > instant(x.release["published_at"])
                                  for r in told)


def in_window(releases: list[dict], since: datetime, floor: int) -> list[dict]:
    """By published_at, newest first: every release since *since*; for each kind of tag (the text before its first digit)
    the newest one before that and the newest one before that with a metrics.json; and never fewer than the newest
    *floor*. So an artifact last released long ago is still found, unless it shares its kind of tag with another: the
    list of files does not tell artifacts apart. Drafts are left out."""
    ordered = sorted((r for r in releases if not r.get("draft")), key=lambda r: instant(r["published_at"]), reverse=True)
    kept, covered = [], set()  # covered: (kind, with a metrics.json) of the releases before the window seen so far
    for i, release in enumerate(ordered):
        covers = set()
        if instant(release["published_at"]) < since:
            kind = tag_kind(release)
            covers = {(kind, False), (kind, True)} if publishes_metrics(release) else {(kind, False)}
        if instant(release["published_at"]) >= since or i < floor or covers - covered:
            kept.append(release)
        covered |= covers
    return kept


def fetch_releases(source: dict, api: Callable[..., bytes], listings: Listings, pool: ThreadPoolExecutor,
                   since: datetime | None = None) -> list[Candidate]:
    """The metrics.json assets of the newest `releases` releases, or with `since` of those in_window chooses (never fewer
    than WINDOW_FLOOR), from the shared listing, downloaded side by side. With `since`, one that cannot be downloaded costs
    no other."""
    repo = source["repo"]
    if since is None:
        releases = listings.get(repo)[: int(source.get("releases", 10))]
    else:
        releases = in_window(listings.get(repo), since, WINDOW_FLOOR)
    of_release = [(r, a) for r in releases for a in r.get("assets", []) if a["name"] == "metrics.json"]
    assets = [a for _, a in of_release]
    futures = [pool.submit(api, "-H", "Accept: application/octet-stream", f"repos/{repo}/releases/assets/{a['id']}") for a in assets]
    if since is None:
        return [Candidate(a["browser_download_url"], f.result()) for a, f in zip(assets, futures)]
    return [Candidate(a["browser_download_url"], b"" if (error := f.exception()) else f.result(), r, error)
            for (r, a), f in zip(of_release, futures)]


# --- validation ---------------------------------------------------------------------------------------------------


def check_schemas(datas: list[dict], schema: Path = SCHEMA) -> list[str | None]:
    """Per file: None when it passes the schema, else its errors. One check-jsonschema process for all of them."""
    if not datas:
        return []
    command = shlex.split(os.environ.get("CHECK", "uvx check-jsonschema@0.40.0"))
    with tempfile.TemporaryDirectory() as tmp:
        files = []
        for i, data in enumerate(datas):
            path = Path(tmp) / f"{i}.json"
            path.write_text(json.dumps(data), encoding="utf-8")
            files.append(str(path))
        result = subprocess.run([*command, "--schemafile", str(schema), *files], capture_output=True, text=True)
    if result.returncode == 0:
        return [None] * len(datas)
    output = (result.stdout + result.stderr).strip()
    found: list[list[str]] = [[] for _ in datas]
    for line in output.splitlines():
        for i, name in enumerate(files):
            if line.strip().startswith(name + "::"):
                found[i].append(line.strip().replace(name, f"<file {i}>"))
    if not any(found):  # the check itself failed: then no file can count as valid
        return [output or f"check-jsonschema exited {result.returncode}"] * len(datas)
    return ["\n".join(lines) if lines else None for lines in found]


def check_schema(data: dict) -> str | None:
    """None when the file passes the schema, else its errors: check_schemas for one file."""
    return check_schemas([data])[0]


def problems(data: object, repo: str, schema: Callable[[dict], str | None] = check_schema) -> list[str]:
    if not isinstance(data, dict):
        return ["not a JSON object"]
    found = []
    message = schema(data)
    if message:
        found.append(f"schema: {message}")
    if data.get("repo") != repo:
        found.append(f"repo is {data.get('repo')!r}, but the file was fetched from {repo}")
    names = [p.get("name") for p in data.get("packages", []) if isinstance(p, dict)]
    duplicates = sorted({n for n in names if names.count(n) > 1})
    if duplicates:
        found.append(f"package names are not unique: {', '.join(map(str, duplicates))}")
    return found


# --- storing ------------------------------------------------------------------------------------------------------


def target(history: Path, data: dict) -> Path:
    """Only validated fields go into the path: repo, artifact and commit are all pattern-checked by the schema."""
    owner, name = data["repo"].split("/")
    return history / owner / name / data.get("artifact", WHOLE_REPOSITORY) / f"{data['commit']}.json"


def write_latest(history: Path) -> None:
    latest = {}
    for path in sorted(history.glob("*/*/*/*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        key = f"{data['repo']}/{data.get('artifact', WHOLE_REPOSITORY)}"
        # Compared as instants: as strings, 10:00+02:00 would sort after 09:00Z, which is later.
        if key not in latest or instant(data["measured_at"]) > instant(latest[key]["measured_at"]):
            latest[key] = {
                "repo": data["repo"],
                **({"artifact": data["artifact"]} if "artifact" in data else {}),
                "commit": data["commit"],
                "ref": data["ref"],
                "measured_at": data["measured_at"],
                "file": path.relative_to(history).as_posix(),
            }
    (history / "latest.json").write_text(json.dumps(sorted(latest.values(), key=lambda e: e["file"]), indent=2) + "\n", encoding="utf-8")


IO_WORKERS = 16  # leaf calls only (downloads, advisories), so a task never waits on another in the same pool


def check_source(source: dict, history: Path, api, osv, vulns: dict, now: datetime, listings: Listings,
                 commits: Callable[[str, str], Commits] | None = None, by_assets: bool = False) -> Report:
    """Write one source's releases.json, deliveries.json, advisories.json and components.json."""
    report = Report()
    repo = source["repo"]
    try:
        releases = [r for r in listings.get(repo) if not r.get("draft")]
        shared: dict[str, Commits] = {}
        status = release_status(source, history, api, now, releases, shared, commits, by_assets)
    except Exception as error:  # noqa: BLE001
        report.fail("releases", f"{repo}: could not read releases: {error}")  # the old releases.json stays
        return report
    (history / repo).mkdir(parents=True, exist_ok=True)
    (history / repo / "releases.json").write_text(json.dumps(status, indent=2) + "\n", encoding="utf-8")
    report.releases[repo] = status
    try:
        delivered = deliveries_status(source, history, releases, status["branch"], api, now, shared, commits)
    except Exception as error:  # noqa: BLE001
        report.fail("delivery", f"{repo}: could not read its delivery history: {error}")  # the old file stays
    else:
        (history / repo / "deliveries.json").write_text(json.dumps(delivered, indent=2) + "\n", encoding="utf-8")
        report.deliveries[repo] = delivered
    try:
        doc, unreadable, trees = advisories_status(source, history, status, releases, api, osv, vulns, now, by_assets)
    except Exception as error:  # noqa: BLE001
        report.fail("advisories", f"{repo}: could not check advisories: {error}")
        return report
    for part, error in unreadable:
        report.fail(part, error)
    path = history / repo / "advisories.json"
    tree_path = history / repo / "components.json"
    if doc is None:
        path.unlink(missing_ok=True)  # no release of it carries an SBOM (any more): the page shows metrics.json's count
        tree_path.unlink(missing_ok=True)
    else:
        path.write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8")
        report.advisories[repo] = doc
        entries = [{**({"artifact": e["artifact"]} if "artifact" in e else {}), "tag": e["tag"], **trees[e["tag"]]}
                   for e in status["releases"] if e["tag"] in trees]
        previous = None
        if tree_path.exists():
            try:
                previous = json.loads(tree_path.read_text(encoding="utf-8"))
                for row in previous["totals"]:
                    if not (isinstance(row["tag"], str) and isinstance(row["published_at"], str)
                            and isinstance(row.get("artifact", ""), str) and isinstance(row["all"], int)
                            and all(isinstance(row.get(k, 0), int) for k in ("direct", "transitive"))):
                        raise ValueError("a totals row without a string tag, date or artifact, or a whole count")
            except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
                previous = None
                report.fail("dependencies", f"{repo}: components.json could not be read, its totals start again: {error!r}")
        published = {r["tag_name"]: r["published_at"] for r in releases}
        tree_path.write_text(json.dumps(components.document(repo, entries, previous, published, now), indent=2) + "\n",
                             encoding="utf-8")
    return report


def collect(
    sources: list[dict],
    history: Path,
    fetchers: dict[str, Callable[[dict], list[Candidate]]] | None = None,
    schema: Callable[[dict], str | None] | None = None,
    api: Callable[..., bytes] | None = None,
    now: datetime | None = None,
    osv: Callable[..., dict] = osv_api,
    clock: Callable[[], float] = time.monotonic,
    *,
    schemas: Callable[[list[dict]], list[str | None]] = check_schemas,
    commits: Callable[[str, str], Commits] | None = None,
    since: datetime | None = None,
) -> Report:
    """One collection. `fetchers` (by kind) and `schema` (per file) replace the fetching and the schema check, for tests.
    `commits` (repo, branch) replaces asking the API about commits. With `since`, for a history that starts empty,
    releases are chosen by time (in_window), one that was not fetched is not taken for one without a metrics.json, and expired
    artifacts are not taken for none."""
    report = Report()
    now = now or datetime.now(timezone.utc)
    api = api or GitHub()
    if schema is not None:
        schemas = lambda datas: [schema(d) for d in datas]  # noqa: E731
    listings = Listings(api)
    with ThreadPoolExecutor(IO_WORKERS) as pool, ThreadPoolExecutor(max(1, len(sources))) as per_source:
        def fetch(source: dict) -> list[Candidate]:
            started = clock()
            try:
                if fetchers is not None:
                    return fetchers[source["kind"]](source)
                if source["kind"] == "release":
                    return fetch_releases(source, api, listings, pool, since)
                return fetch_artifact(source, api, expired_is_unread=since is not None)
            finally:
                fetching[id(source)] = clock() - started

        fetching: dict[int, float] = {}  # the time each source's fetch took, beside the others
        fetched = [per_source.submit(fetch, s) for s in sources]
        parsed: list[tuple[str, Candidate, object]] = []  # (repo, candidate, its JSON or why it is none)
        for source, future in zip(sources, fetched):
            try:
                candidates = future.result()
            except Exception as error:  # noqa: BLE001 (one unreadable source must not stop the others)
                report.fail("measurements", f"{source['repo']}: could not fetch: {error}")
                continue
            if not candidates:
                report.empty.append(source["repo"])
            for candidate in candidates:
                if candidate.error is not None:
                    report.fail("measurements", f"{source['repo']}: could not fetch {candidate.origin}: {candidate.error}")
                    report.lost.append(Lost(candidate.release, candidate.error))
                    continue
                try:
                    parsed.append((source["repo"], candidate, json.loads(candidate.content)))
                except ValueError as error:
                    parsed.append((source["repo"], candidate, ValueError(f"not JSON: {error}")))
        validating = clock()
        objects = [data for _, _, data in parsed if isinstance(data, dict)]
        verdicts = dict(zip(map(id, objects), schemas(objects)))
        told = []
        for repo, candidate, data in parsed:
            found = [str(data)] if isinstance(data, ValueError) else problems(data, repo, lambda d: verdicts[id(d)])
            if found:
                report.invalid.append(f"{candidate.origin}: " + "; ".join(found))
                if candidate.release:
                    report.lost.append(Lost(candidate.release, None))
                continue
            if candidate.release:
                if data["ref"] == f"refs/tags/{candidate.release['tag_name']}":
                    told.append(candidate.release)
                else:
                    report.lost.append(Lost(candidate.release, None, misattributed=True))
            path = target(history, data)
            label = path.relative_to(history).as_posix()
            if path.exists():
                report.already.append(label)
                continue
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
            report.stored.append(label)
        mark_latest(report.lost, told)
        # A source's metrics time: its own fetch, beside the others, and its share of the one schema check and storing.
        shared = (clock() - validating) / max(1, len(sources))
        for source in sources:
            report.timings.setdefault(source["repo"], {})["metrics"] = round(fetching.get(id(source), 0.0) + shared, 2)
        history.mkdir(parents=True, exist_ok=True)
        write_latest(history)

        # Sources of one repository run in their order, as one later one reads what an earlier one wrote.
        groups: dict[str, list[int]] = {}
        for i, source in enumerate(sources):
            groups.setdefault(source["repo"], []).append(i)
        # Each source keeps its own advisory cache, which advisories_status reads while it adds to it; PrefetchingOsv asks
        # OSV for each advisory once per run, across sources.
        prefetching = PrefetchingOsv(osv, pool)

        def run_group(members: list[int]) -> list[tuple[int, Report, float]]:
            done = []
            for i in members:
                started = clock()
                # An artifact source's measurements are no release's, so none of its releases lacks a file it should have.
                part = check_source(sources[i], history, api, prefetching, {}, now, listings, commits,
                                    by_assets=since is not None and sources[i]["kind"] != "artifact")
                done.append((i, part, clock() - started))
            return done
        outcomes = sorted((pair for f in [per_source.submit(run_group, m) for m in groups.values()] for pair in f.result()),
                          key=lambda pair: pair[0])
    for i, part, took in outcomes:
        report.timings.setdefault(sources[i]["repo"], {})["status"] = round(took, 2)
        report.errors += part.errors
        report.parts += part.parts
        report.releases.update(part.releases)
        report.deliveries.update(part.deliveries)
        report.advisories.update(part.advisories)
    return report


def run_record(started: datetime, finished: datetime, timings: dict[str, dict[str, float]],
               env: Mapping[str, str]) -> dict:
    """What run.json says about this collection: when it ran, how long it took, per source, and its Actions run."""
    record: dict = {
        "started": started.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "finished": finished.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "seconds": round((finished - started).total_seconds(), 2),
        "sources": [{"repo": repo, **phases} for repo, phases in timings.items()],
    }
    if all(env.get(k) for k in ("GITHUB_SERVER_URL", "GITHUB_REPOSITORY", "GITHUB_RUN_ID")):
        record["url"] = f"{env['GITHUB_SERVER_URL']}/{env['GITHUB_REPOSITORY']}/actions/runs/{env['GITHUB_RUN_ID']}"
    return record


def summary(report: Report) -> str:
    lines = ["## Metrics collected", ""]
    for title, items in [
        ("Stored", report.stored),
        ("Invalid, not stored", report.invalid),
        ("Could not fetch", report.errors),
        ("Nothing published yet", report.empty),
        ("Already stored", report.already),
    ]:
        if items:
            lines += [f"**{title}** ({len(items)})", "", *[f"- {i}" for i in items], ""]
    if report.releases:
        lines += ["**Release status**", ""]
        for repo, status in report.releases.items():
            name = repo.split("/")[1]
            if not status["releases"]:
                lines.append(f"- {name}: no release")
            for e in status["releases"]:
                label = f"{name} · {e['artifact']}" if "artifact" in e else name
                lines.append(f"- {label}: {e['tag']}, {e['commits_since']} {'commit' if e['commits_since'] == 1 else 'commits'} since ({e['counted']})")
        lines.append("")
    if report.advisories:
        lines += ["**Advisories** (OSV)", ""]
        for repo, doc in report.advisories.items():
            name = repo.split("/")[1]
            for e in doc["releases"]:
                label = f"{name} · {e['artifact']}" if "artifact" in e else name
                if "error" in e:
                    lines.append(f"- {label}: {e['tag']}: {e['error']}")
                    continue
                counts = ", ".join(f"{e['counts'][s]} {s}" for s in (*SEVERITIES, "not_affected"))
                if e.get("development"):
                    tools = e["development"]["counts"]
                    counts += "; development tools: " + ", ".join(f"{tools[s]} {s}" for s in (*SEVERITIES, "not_affected"))
                lines.append(f"- {label}: {e['tag']}, {e['components']} components: {counts}")
            for m in doc.get("missing_sbom", []):
                lines.append(f"- {name}: {m['tag']} has no {SBOM_ASSET}")
        lines.append("")
    if report.deliveries:
        lines += ["**Deliveries**", ""]
        for repo, doc in report.deliveries.items():
            name = repo.split("/")[1]
            counts: dict[str | None, list[int]] = {}
            for e in doc["releases"]:
                counts.setdefault(e.get("artifact"), []).append(len(e.get("lead_time_hours", [])))
            for artifact, leads in counts.items():
                label = f"{name} · {artifact}" if artifact else name
                lines.append(f"- {label}: {len(leads)} {'release' if len(leads) == 1 else 'releases'}, lead times of {sum(leads)} commits")
        lines.append("")
    return "\n".join(lines)


def main() -> int:
    try:
        sources = sources_toml.load(ROOT)["source"]
    except sources_toml.SourcesError as error:
        print(error, file=sys.stderr)
        return 2
    history = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else ROOT / "history"
    (history / RUN_FILE).unlink(missing_ok=True)  # a run that crashes must not leave the last run's timing behind
    started = datetime.now(timezone.utc)
    report = collect(sources, history)
    record = run_record(started, datetime.now(timezone.utc), report.timings, os.environ)
    (history / RUN_FILE).write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    text = summary(report)
    print(text)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
            f.write(text + "\n")
    return 1 if report.failed else 0


if __name__ == "__main__":
    sys.exit(main())
