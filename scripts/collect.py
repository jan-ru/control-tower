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
From the same downloads it stores history/<owner>/<name>/components.json: each latest release's direct dependencies,
their footprint and its components, and one totals row per tag ever read (docs/adr/0037-direct-dependencies-from-the-sboms-graph.md).
The SBOM's VEX (docs/adr/0013-recorded-not-affected-analyses.md): a `not_affected` entry with a justification from
CycloneDX's list and a detail is stored as `analysis` beside each advisory it names (by id or alias) on the components its
`affects` names (by bom-ref). Such an advisory leaves the severity counts for `not_affected`; an analysis that applies to
nothing is counted in `ignored_analyses`.

Standard library only, Python 3.14+. Exits 1 when any file was invalid, a source could not be read or checked, after storing
everything else, so one broken repository does not hold back the others.
"""

from __future__ import annotations

import http.client
import io
import json
import os
import re
import shlex
import ssl
import subprocess
import sys
import tempfile
import threading
import time
import tomllib
import urllib.parse
import urllib.request
import zipfile
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Mapping

import components

ROOT = Path(__file__).resolve().parent.parent
SCHEMA = ROOT / "schema" / "metrics.v1.schema.json"
RELEASES_PER_PAGE = 100  # GitHub's largest page; a lower value only lets a test page a short list
RUN_FILE = "run.json"  # when the last collection ran and how long it took, per source; report.py reads it
WHOLE_REPOSITORY = "_repository"  # `_` is not allowed in an artifact name, so it cannot collide with one


@dataclass
class Candidate:
    """One metrics.json as fetched, before it is trusted."""

    origin: str  # where it came from, for the report (an artifact or release asset URL)
    content: bytes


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

    @property
    def failed(self) -> bool:
        return bool(self.invalid or self.errors)


# --- fetching (through gh, which authenticates with GH_TOKEN) ---------------------------------------------------


class GhError(subprocess.CalledProcessError):
    """A failed `gh api` call whose message says why: CalledProcessError's own leaves gh's stderr out."""

    def __str__(self) -> str:
        stderr = self.stderr.decode(errors="replace") if isinstance(self.stderr, bytes) else str(self.stderr or "")
        endpoint = self.cmd[-1] if isinstance(self.cmd, (list, tuple)) and self.cmd else self.cmd  # the endpoint is the last argument
        return f"gh api {endpoint} failed ({self.returncode}): {stderr.strip() or 'no message'}"


def gh(*args: str) -> bytes:
    try:
        return subprocess.run(["gh", "api", *args], check=True, capture_output=True).stdout
    except subprocess.CalledProcessError as error:
        raise GhError(error.returncode, error.cmd, error.output, error.stderr) from None


class GitHub:
    """`gh api` as a callable with the same arguments and errors, over one HTTPS connection per thread."""

    def __init__(self, token: str | None = None, base: str = "https://api.github.com"):
        self.token = token or os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN") or gh_auth_token()
        self.base = urllib.parse.urlsplit(base)
        self.context = ssl.create_default_context()
        self.local = threading.local()
        proxy = os.environ.get("HTTPS_PROXY") or os.environ.get("https_proxy")
        self.proxy = urllib.parse.urlsplit(proxy) if proxy and self.base.scheme == "https" else None

    def connection(self, fresh: bool = False) -> http.client.HTTPConnection:
        if fresh or getattr(self.local, "conn", None) is None:
            host, port = self.base.hostname, self.base.port
            if self.base.scheme == "http":  # tests only
                conn = http.client.HTTPConnection(host, port, timeout=60)
            elif self.proxy:  # CONNECT through the proxy, then TLS to GitHub inside the tunnel
                conn = http.client.HTTPSConnection(self.proxy.hostname, self.proxy.port or 80, context=self.context, timeout=60)
                conn.set_tunnel(host, port or 443)
            else:
                conn = http.client.HTTPSConnection(host, port, context=self.context, timeout=60)
            self.local.conn = conn
        return self.local.conn

    def __call__(self, *args: str) -> bytes:
        endpoint = args[-1]
        headers = {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "control-tower-collect"}
        for i, arg in enumerate(args[:-1]):
            if arg == "-H":
                name, _, value = args[i + 1].partition(":")
                headers[name.strip()] = value.strip()
        if self.token:
            headers["Authorization"] = f"token {self.token}"
        status, location, body = self.request(self.base.path.rstrip("/") + "/" + endpoint, headers)
        if status in (301, 302, 303, 307, 308) and location:
            # A download redirects to storage, which must not see the token.
            target = urllib.parse.urljoin(urllib.parse.urlunsplit(self.base), location)
            with urllib.request.urlopen(urllib.request.Request(target, headers={"Accept": headers["Accept"]}), timeout=60) as r:
                return r.read()
        if 200 <= status < 300:
            return body
        try:
            message = json.loads(body).get("message") or ""
        except ValueError:
            message = body.decode(errors="replace").strip()
        raise GhError(1, ["gh", "api", endpoint], b"", f"gh: {message} (HTTP {status})".encode())

    def request(self, path: str, headers: dict) -> tuple[int, str | None, bytes]:
        for attempt in (1, 2):  # a kept-alive connection the server closed meanwhile is opened again, once
            conn = self.connection(fresh=attempt == 2)
            try:
                conn.request("GET", path, headers=headers)
                response = conn.getresponse()
                return response.status, response.getheader("Location"), response.read()
            except (http.client.RemoteDisconnected, ConnectionResetError, BrokenPipeError, http.client.CannotSendRequest):
                conn.close()
                if attempt == 2:
                    raise
        raise AssertionError("unreachable")


def gh_auth_token() -> str | None:
    try:
        result = subprocess.run(["gh", "auth", "token"], capture_output=True, text=True)
    except FileNotFoundError:
        return None
    return result.stdout.strip() or None if result.returncode == 0 else None


def fetch_artifact(source: dict, api: Callable[..., bytes] = gh) -> list[Candidate]:
    repo, name, branch = source["repo"], source["name"], source["branch"]
    listing = json.loads(api(f"repos/{repo}/actions/artifacts?name={name}&per_page=50"))
    runs = [
        a
        for a in listing.get("artifacts", [])
        if not a.get("expired") and (a.get("workflow_run") or {}).get("head_branch") == branch
    ]
    if not runs:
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


def fetch_releases(source: dict, api: Callable[..., bytes], listings: Listings, pool: ThreadPoolExecutor) -> list[Candidate]:
    """The newest `releases` releases' metrics.json assets, from the shared listing, downloaded side by side."""
    repo = source["repo"]
    releases = listings.get(repo)[: int(source.get("releases", 10))]
    assets = [a for r in releases for a in r.get("assets", []) if a["name"] == "metrics.json"]
    futures = [pool.submit(api, "-H", "Accept: application/octet-stream", f"repos/{repo}/releases/assets/{a['id']}") for a in assets]
    return [Candidate(a["browser_download_url"], f.result()) for a, f in zip(assets, futures)]


KINDS = ("artifact", "release")  # what a source in sources.toml can be


# --- validation ---------------------------------------------------------------------------------------------------


def check_schemas(datas: list[dict]) -> list[str | None]:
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
        result = subprocess.run([*command, "--schemafile", str(SCHEMA), *files], capture_output=True, text=True)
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


def instant(timestamp: str) -> datetime:
    return datetime.fromisoformat(timestamp)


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


# --- release status -----------------------------------------------------------------------------------------------


def is_not_found(error: subprocess.CalledProcessError) -> bool:
    stderr = error.stderr.decode(errors="replace") if isinstance(error.stderr, bytes) else str(error.stderr or "")
    return "HTTP 404" in stderr


def stored_at_tags(history: Path, repo: str) -> dict[str, list[tuple[str | None, list[str] | None]]]:
    """tag -> the (artifact, package names) of each stored file whose ref is that tag. Packages are None when it lists none."""
    found: dict[str, dict[str | None, tuple[datetime, list[str] | None]]] = {}
    for path in sorted((history / repo).glob("*/*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        prefix = "refs/tags/"
        if not data["ref"].startswith(prefix):
            continue
        names = [p["name"] for p in data.get("packages", [])] or None
        measured = instant(data["measured_at"])
        by_artifact = found.setdefault(data["ref"][len(prefix):], {})
        artifact = data.get("artifact")
        if artifact not in by_artifact or measured > by_artifact[artifact][0]:
            by_artifact[artifact] = (measured, names)
    return {tag: [(artifact, names) for artifact, (_, names) in by_artifact.items()] for tag, by_artifact in found.items()}


def all_releases(api: Callable[..., bytes], repo: str) -> list[dict]:
    """Every release, newest first, page by page until a page is short: an artifact's newest one may be far back."""
    found: list[dict] = []
    page = 1
    while True:
        listed = json.loads(api(f"repos/{repo}/releases?per_page={RELEASES_PER_PAGE}&page={page}"))
        found += listed
        if len(listed) < RELEASES_PER_PAGE:
            return found
        page += 1


def unreleased_commits(api: Callable[..., bytes], repo: str, tag: str, branch: str, *, listing: bool) -> tuple[int, list[str]]:
    """(ahead_by, the SHAs of the commits after the tag). The SHAs are paged only when `listing`: a count needs one call.

    The SHAs can fall short of ahead_by when a page lists nothing new, and the caller must not count them then.
    """
    spec = f"{urllib.parse.quote(tag, safe='')}...{urllib.parse.quote(branch, safe='')}"
    shas: list[str] = []
    page = 1
    while True:
        compared = json.loads(api(f"repos/{repo}/compare/{spec}?per_page=100&page={page}"))
        ahead = compared["ahead_by"]
        listed = [c["sha"] for c in compared.get("commits", [])]
        shas += listed
        if not listing or not listed or len(shas) >= ahead:
            return ahead, shas
        page += 1


class Lookups:
    """Which package names are paths on the branch, and which files a commit touches: each asked once per source."""

    def __init__(self, api: Callable[..., bytes], repo: str, branch: str):
        self.api, self.repo, self.branch = api, repo, branch
        self.exists: dict[str, bool] = {}
        self.touched: dict[str, list[str]] = {}

    def is_path(self, name: str) -> bool:
        if name not in self.exists:
            try:
                self.api(f"repos/{self.repo}/contents/{urllib.parse.quote(name, safe='/')}?ref={urllib.parse.quote(self.branch, safe='')}")
                self.exists[name] = True
            except subprocess.CalledProcessError as error:
                if not is_not_found(error):
                    raise
                self.exists[name] = False
        return self.exists[name]

    def files_of(self, commit: str) -> list[str]:
        if commit not in self.touched:
            self.touched[commit] = [f["filename"] for f in json.loads(self.api(f"repos/{self.repo}/commits/{commit}")).get("files", [])]
        return self.touched[commit]

    def touches(self, commit: str, names: list[str]) -> bool:
        return any(f == n or f.startswith(n + "/") for f in self.files_of(commit) for n in names)


def published_releases(api: Callable[..., bytes], repo: str) -> list[dict]:
    return [r for r in all_releases(api, repo) if not r.get("draft")]


def release_status(source: dict, history: Path, api: Callable[..., bytes], now: datetime, releases: list[dict] | None = None,
                   shared: dict[str, Lookups] | None = None) -> dict:
    """`releases`: the repository's published releases, newest first, when the caller has listed them already."""
    repo = source["repo"]
    branch = json.loads(api(f"repos/{repo}"))["default_branch"]
    head = json.loads(api(f"repos/{repo}/branches/{urllib.parse.quote(branch, safe='')}"))
    last_change = instant(head["commit"]["commit"]["committer"]["date"]).astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    releases = published_releases(api, repo) if releases is None else releases
    at_tags = stored_at_tags(history, repo)
    newest: dict[str, tuple[dict, list[str] | None]] = {}  # key -> (release, package names)
    # From the first release that carried a metrics.json onwards, every release must carry one. Before it there is no
    # artifact to attribute a release to, and the newest release is the repository's single entry.
    stamped = [instant(r["published_at"]) for r in releases if at_tags.get(r["tag_name"])]
    split_at = min(stamped) if stamped else None
    without_metrics = []
    for release in releases:
        found = at_tags.get(release["tag_name"])
        if not found and split_at is not None:
            if instant(release["published_at"]) >= split_at:
                without_metrics.append({"tag": release["tag_name"], "published_at": release["published_at"], "url": release["html_url"]})
            continue  # older than the split: pre-metrics history
        for artifact, names in found or [(None, None)]:
            key = artifact or WHOLE_REPOSITORY
            if key not in newest or instant(release["published_at"]) > instant(newest[key][0]["published_at"]):
                newest[key] = (release, names if artifact else None)  # a repository-level status counts every commit

    compared: dict[str, tuple[int, list[str], bool]] = {}  # tag -> (ahead_by, SHAs, were they listed), shared by the artifacts released at that tag
    lookups = (shared if shared is not None else {}).setdefault(branch, Lookups(api, repo, branch))

    entries = []
    for key, (release, names) in sorted(newest.items(), key=lambda kv: (kv[0] != WHOLE_REPOSITORY, kv[0])):
        tag = release["tag_name"]
        if tag not in compared or (names and not compared[tag][2]):
            compared[tag] = (*unreleased_commits(api, repo, tag, branch, listing=bool(names)), bool(names))
        ahead, shas, _ = compared[tag]
        entry = {
            **({} if key == WHOLE_REPOSITORY else {"artifact": key}),
            "tag": tag,
            "published_at": release["published_at"],
            "url": release["html_url"],
            "commits_since": ahead,
            "counted": "repository",
        }
        missing = sorted(n for n in names or [] if not lookups.is_path(n))
        if missing:
            entry["unmatched"] = missing
        elif names and len(shas) == ahead:  # fewer SHAs than ahead_by would undercount: keep the repository count
            entry["counted"] = "paths"
            entry["commits_since"] = sum(1 for c in shas if lookups.touches(c, names))
        entries.append(entry)
    status = {"repo": repo, "branch": branch, "checked_at": now.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
              "last_change": last_change, "releases": entries}
    if without_metrics:
        status["missing_metrics"] = sorted(without_metrics, key=lambda m: instant(m["published_at"]), reverse=True)
    return status


# --- delivery performance (docs/adr/0010-delivery-performance.md) -------------------------------------------------


def released_commits(api: Callable[..., bytes], repo: str, base: str, head: str) -> tuple[int, list[tuple[str, str]]]:
    """(ahead_by, the (SHA, committer date) of each commit in `head` and not in `base`), page by page.

    The list can fall short of ahead_by when a page lists nothing new; the caller must not filter it then.
    """
    spec = f"{urllib.parse.quote(base, safe='')}...{urllib.parse.quote(head, safe='')}"
    found: list[tuple[str, str]] = []
    page = 1
    while True:
        compared = json.loads(api(f"repos/{repo}/compare/{spec}?per_page=100&page={page}"))
        ahead = compared["ahead_by"]
        listed = [(c["sha"], c["commit"]["committer"]["date"]) for c in compared.get("commits", [])]
        found += listed
        if not listed or len(found) >= ahead:
            return ahead, found
        page += 1


def hours_between(start: datetime, end: datetime) -> float:
    return round((end - start).total_seconds() / 3600, 1)


DELIVERED = ("previous", "commits", "counted", "lead_time_hours")  # what an entry keeps from its compare


def deliveries_status(source: dict, history: Path, releases: list[dict], branch: str, api: Callable[..., bytes], now: datetime,
                      shared: dict[str, Lookups] | None = None) -> dict:
    """deliveries.json: one entry per release attributed to an artifact, oldest first per artifact (ADR-0010).

    An entry with an earlier release of its artifact carries the commits between the two and each commit's lead time,
    from its committer date to the release's published_at. A release's commits never change, so an entry already stored
    with the same previous release is reused, and only new releases cost a compare.
    """
    repo = source["repo"]
    at_tags = stored_at_tags(history, repo)
    path = history / repo / "deliveries.json"
    stored = json.loads(path.read_text(encoding="utf-8"))["releases"] if path.exists() else []
    known = {(e.get("artifact"), e["tag"]): e for e in stored}
    by_artifact: dict[str | None, list[tuple[dict, list[str] | None]]] = {}
    for release in releases:
        for artifact, names in at_tags.get(release["tag_name"], []):
            by_artifact.setdefault(artifact, []).append((release, names if artifact else None))
    lookups = (shared if shared is not None else {}).setdefault(branch, Lookups(api, repo, branch))
    entries = []
    for artifact in sorted(by_artifact, key=lambda a: (a is not None, a or "")):
        ordered = sorted(by_artifact[artifact], key=lambda rn: instant(rn[0]["published_at"]))
        for i, (release, names) in enumerate(ordered):
            tag = release["tag_name"]
            entry = {**({"artifact": artifact} if artifact else {}), "tag": tag, "published_at": release["published_at"]}
            if i == 0:  # an artifact's first counted release has nothing to compare with
                entries.append(entry)
                continue
            previous = ordered[i - 1][0]["tag_name"]
            reused = known.get((artifact, tag))
            if reused and reused.get("previous") == previous and all(k in reused for k in DELIVERED):
                entries.append({**entry, **{k: reused[k] for k in DELIVERED}})
                continue
            ahead, commits = released_commits(api, repo, previous, tag)
            counted, count = "repository", ahead
            # As ADR-0007: only the commits in the artifact's packages, unless a name is no path or the list fell short.
            if names and len(commits) == ahead and all(lookups.is_path(n) for n in names):
                commits = [c for c in commits if lookups.touches(c[0], names)]
                counted, count = "paths", len(commits)
            published = instant(release["published_at"])
            entries.append({**entry, "previous": previous, "commits": count, "counted": counted,
                            "lead_time_hours": [hours_between(instant(date), published) for _, date in commits]})
    return {"repo": repo, "checked_at": now.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "releases": entries}


# --- current advisories (docs/adr/0008-current-advisories.md) ----------------------------------------------------

SBOM_ASSET = "sbom.cdx.json"
OSV_API = "https://api.osv.dev"
OSV_BATCH = 1000  # the most queries OSV takes in one querybatch call
SEVERITIES = ("critical", "high", "medium", "low", "unscored")


def osv_api(path: str, body: dict | None = None) -> dict:
    """One call to api.osv.dev: a POST with `body` as JSON, or a GET without it. It sends nothing but `body`."""
    request = urllib.request.Request(
        OSV_API + path,
        data=None if body is None else json.dumps(body).encode(),
        headers={"Content-Type": "application/json", "Accept": "application/json"},
        method="GET" if body is None else "POST",
    )
    with urllib.request.urlopen(request, timeout=60) as response:
        return json.load(response)


def roundup(value: float) -> float:
    """CVSS v3.1's Roundup: the smallest number with one decimal that is not below `value`, free of float noise."""
    whole = round(value * 100_000)
    return whole / 100_000 if whole % 10_000 == 0 else (whole // 10_000 + 1) / 10


CVSS3_WEIGHTS = {
    "AV": {"N": 0.85, "A": 0.62, "L": 0.55, "P": 0.2},
    "AC": {"L": 0.77, "H": 0.44},
    "UI": {"N": 0.85, "R": 0.62},
    "C": {"H": 0.56, "L": 0.22, "N": 0.0},
    "I": {"H": 0.56, "L": 0.22, "N": 0.0},
    "A": {"H": 0.56, "L": 0.22, "N": 0.0},
}
CVSS3_PR = {"U": {"N": 0.85, "L": 0.62, "H": 0.27}, "C": {"N": 0.85, "L": 0.68, "H": 0.5}}  # by scope


def cvss3_score(vector: str) -> float | None:
    """The base score of a CVSS v3.0 or v3.1 vector, by the FIRST specification's formula; None if it is not one."""
    parts = vector.strip().split("/")
    if not parts or parts[0] not in ("CVSS:3.0", "CVSS:3.1"):
        return None
    pairs = [p.split(":", 1) for p in parts[1:]]
    metrics = dict(p for p in pairs if len(p) == 2)
    if len(metrics) != len(pairs):  # a metric given twice, or a part that is no metric, makes the vector invalid
        return None
    try:
        scope = metrics["S"]
        w = {k: CVSS3_WEIGHTS[k][metrics[k]] for k in CVSS3_WEIGHTS}
        pr = CVSS3_PR[scope][metrics["PR"]]
    except KeyError:
        return None
    iss = 1 - (1 - w["C"]) * (1 - w["I"]) * (1 - w["A"])
    impact = 6.42 * iss if scope == "U" else 7.52 * (iss - 0.029) - 3.25 * (iss - 0.02) ** 15
    exploitability = 8.22 * w["AV"] * w["AC"] * pr * w["UI"]
    if impact <= 0:
        return 0.0
    total = impact + exploitability if scope == "U" else 1.08 * (impact + exploitability)
    return roundup(min(total, 10))


def band(score: float) -> str:
    """critical ≥ 9.0, high ≥ 7.0, medium ≥ 4.0, low > 0; a score of 0.0 is `none`, listed but not counted."""
    return "critical" if score >= 9 else "high" if score >= 7 else "medium" if score >= 4 else "low" if score > 0 else "none"


def severity_of(vuln: dict) -> tuple[str, float | None, str | None]:
    """(severity, score, why unscored): the highest CVSS v3.x score among the advisory's severity entries."""
    entries = list(vuln.get("severity") or []) + [s for a in vuln.get("affected") or [] for s in a.get("severity") or []]
    scores = [s for s in (cvss3_score(str(e.get("score", ""))) for e in entries if e.get("type") == "CVSS_V3") if s is not None]
    if scores:
        return band(max(scores)), max(scores), None
    return "unscored", None, "cvss_v4_only" if any(e.get("type") == "CVSS_V4" for e in entries) else "no_cvss"


def checkable(purl: object) -> str | None:
    """The purl as sent to OSV, without qualifiers or subpath; None when it is not a purl with a version."""
    if not isinstance(purl, str) or not purl.startswith("pkg:"):
        return None
    bare = purl.split("#")[0].split("?")[0]
    version = bare.rsplit("/", 1)[-1].partition("@")[2]  # after the last `/`: an npm scope's `@` is no version
    return bare if version else None


def sbom_purls(content: bytes) -> tuple[int, list[str], int]:
    """(components, the distinct purls to check, components not checked). ValueError when it is no CycloneDX JSON."""
    try:
        bom = json.loads(content)
    except ValueError as error:
        raise ValueError(f"not JSON: {error}") from None
    if not isinstance(bom, dict) or bom.get("bomFormat") != "CycloneDX":
        raise ValueError("not a CycloneDX SBOM (bomFormat is not CycloneDX)")
    components, purls, not_checked = 0, set(), 0
    pending = list(bom.get("components") or [])
    while pending:
        component = pending.pop()
        if not isinstance(component, dict):
            raise ValueError("a component is not a JSON object")
        components += 1
        pending += component.get("components") or []
        purl = checkable(component.get("purl"))
        if purl is None:
            not_checked += 1
        else:
            purls.add(purl)
    return components, sorted(purls), not_checked


# CycloneDX's `analysis.justification` values (docs/adr/0013-recorded-not-affected-analyses.md).
JUSTIFICATIONS = frozenset({
    "code_not_present", "code_not_reachable", "requires_configuration", "requires_dependency", "requires_environment",
    "protected_by_compiler", "protected_at_runtime", "protected_at_perimeter", "protected_by_mitigating_control",
})


def sbom_analyses(content: bytes) -> list[dict]:
    """The `not_affected` entries of the SBOM's VEX, `vulnerabilities[]` (docs/adr/0013-recorded-not-affected-analyses.md).

    Each as {"ids": the advisory ids it names (`id` and `references[].id`), "purls": the checkable purls of the
    components its `affects[].ref` names by `bom-ref`, "analysis": what is stored beside the advisory, or None when the
    entry lacks a justification from CycloneDX's list or a detail}. An entry in another state changes nothing and is
    left out; one that is no JSON object counts as an analysis that applies to nothing. Called after sbom_purls, which
    has refused what is no CycloneDX JSON; ValueError when `vulnerabilities` is not a list.
    """
    bom = json.loads(content)
    refs: dict[str, str] = {}
    pending = list(bom.get("components") or [])
    while pending:
        component = pending.pop()
        pending += component.get("components") or []
        purl = checkable(component.get("purl"))
        if isinstance(component.get("bom-ref"), str) and purl:
            refs[component["bom-ref"]] = purl
    entries = bom.get("vulnerabilities") or []
    if not isinstance(entries, list):
        raise ValueError("vulnerabilities is not a list")
    found = []
    for entry in entries:
        if not isinstance(entry, dict):
            found.append({"ids": set(), "purls": set(), "analysis": None})
            continue
        analysis = entry.get("analysis") if isinstance(entry.get("analysis"), dict) else {}
        if analysis.get("state") != "not_affected":
            continue
        names = [entry.get("id"), *(r.get("id") for r in entry.get("references") or [] if isinstance(r, dict))]
        affects = [a.get("ref") for a in entry.get("affects") or [] if isinstance(a, dict)]
        detail = analysis.get("detail")
        valid = analysis.get("justification") in JUSTIFICATIONS and isinstance(detail, str) and detail.strip()
        found.append({
            "ids": {n for n in names if isinstance(n, str)},
            "purls": {refs[r] for r in affects if isinstance(r, str) and r in refs},
            "analysis": {"state": "not_affected", "justification": analysis["justification"], "detail": detail.strip()} if valid else None,
        })
    return found


def apply_analyses(found: list[dict], analyses: list[dict]) -> int:
    """Store each valid analysis beside the advisories it names (by id or alias) on the components it affects.

    Returns the analyses that applied to none: malformed, or naming no advisory found against those components.
    """
    used: set[int] = set()
    for adv in found:
        names = {adv["id"], *adv["aliases"]}
        matching = [i for i, a in enumerate(analyses) if a["analysis"] and adv["purl"] in a["purls"] and names & a["ids"]]
        if matching:
            adv["analysis"] = analyses[matching[0]]["analysis"]
            used.update(matching)
    return len(analyses) - len(used)


def affecting(purls: list[str], osv: Callable[..., dict]) -> dict[str, list[str]]:
    """purl -> the ids of the advisories OSV lists for it, every page of every batch."""
    found: dict[str, list[str]] = {p: [] for p in purls}
    pending = [(p, None) for p in purls]
    while pending:
        batch, pending = pending[:OSV_BATCH], pending[OSV_BATCH:]
        queries = [{"package": {"purl": p}, **({"page_token": t} if t else {})} for p, t in batch]
        results = osv("/v1/querybatch", {"queries": queries}).get("results", [])
        if len(results) != len(batch):
            raise ValueError(f"OSV answered {len(results)} results to {len(batch)} queries")
        for (purl, _), result in zip(batch, results):
            found[purl] += [v["id"] for v in result.get("vulns") or []]
            if result.get("next_page_token"):
                pending.append((purl, result["next_page_token"]))
    return found


def grouped(vulns: list[dict]) -> list[list[dict]]:
    """The advisories of one package, grouped so that ids that are aliases of each other count once."""
    groups: list[tuple[set[str], list[dict]]] = []
    for vuln in vulns:
        names = {vuln["id"], *(vuln.get("aliases") or [])}
        joined = [g for g in groups if g[0] & names]
        groups = [g for g in groups if not g[0] & names]
        groups.append((names.union(*[g[0] for g in joined]), [v for g in joined for v in g[1]] + [vuln]))
    return [members for _, members in groups]


def advisory(purl: str, members: list[dict]) -> dict:
    scored = [(severity_of(v), v) for v in members]
    ranked = sorted(scored, key=lambda sv: (sv[0][1] is None, -(sv[0][1] or 0), sv[1]["id"]))
    (severity, score, why), first = ranked[0]
    if why == "no_cvss" and any(s[2] == "cvss_v4_only" for s, _ in scored):
        why = "cvss_v4_only"
    ids = {v["id"] for v in members}
    entry = {
        "id": first["id"],
        "aliases": sorted((ids | {a for v in members for a in v.get("aliases") or []}) - {first["id"]}),
        "purl": purl,
        "severity": severity,
        "score": score,
        "published": min((v["published"] for v in members if v.get("published")), default=None, key=utc),
    }
    if why:
        entry["unscored"] = why
    return entry


def utc(timestamp: str) -> datetime:
    """An OSV timestamp as an aware instant; one without a zone (or a bare date) is taken as UTC."""
    parsed = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


RANK = {s: i for i, s in enumerate(("critical", "high", "medium", "low", "none", "unscored"))}


# --- GitHub's stated range where OSV's is open (docs/adr/0014-github-stated-range.md) ---------------------------------

SEMVER = re.compile(r"v?(\d+)\.(\d+)\.(\d+)(?:-([0-9A-Za-z.-]+))?(?:\+[0-9A-Za-z.-]+)?")
CONSTRAINT = re.compile(r"(<=|>=|<|>|=)?\s*(\S+)")


def semver(version: str) -> tuple | None:
    """A Semantic Versioning 2.0 version as a key that sorts by its precedence; None when it is not one."""
    match = SEMVER.fullmatch(version.strip())
    if not match:
        return None
    major, minor, patch, pre = match.groups()
    # A release sorts after its pre-releases; numeric identifiers sort below alphanumeric ones and by value.
    ids = tuple((0, int(i), "") if i.isdigit() else (1, 0, i) for i in pre.split(".")) if pre else ()
    return int(major), int(minor), int(patch), not pre, ids


def outside_stated_range(version: str, stated: str) -> bool:
    """Whether `version` lies outside a GitHub range such as `< 0.19.3` or `>= 7.0.0, < 11.0.1`.

    True only when the range ends in an exclusive upper bound, which names the first fixed version: past `<= X`
    nothing is known, so a version there is not taken as fixed. False whenever a part cannot be read.
    """
    key = semver(version)
    parts = [CONSTRAINT.fullmatch(p.strip()) for p in stated.split(",")]
    if key is None or not parts or not all(parts):
        return False
    bounds = [(m.group(1) or "=", semver(m.group(2))) for m in parts]
    if any(k is None for _, k in bounds) or not any(op == "<" for op, _ in bounds):
        return False
    holds = {"<": lambda k: key < k, "<=": lambda k: key <= k, ">": lambda k: key > k, ">=": lambda k: key >= k,
             "=": lambda k: key == k}
    return not all(holds[op](k) for op, k in bounds)


def purl_package(purl: str) -> tuple[str, str, str]:
    """(OSV ecosystem name for the purl type, package name, version): `pkg:npm/%40s/x@1.0` as `npm`, `@s/x`, `1.0`."""
    path, _, version = purl.removeprefix("pkg:").rpartition("@")
    kind, _, name = path.partition("/")
    return kind, urllib.parse.unquote(name), urllib.parse.unquote(version)


def stated_range(purl: str, vuln: dict) -> str | None:
    """GitHub's stated range when it shows that this npm version is not affected although OSV lists it; else None.

    GitHub publishes an advisory whose fix is not on the registry (SheetJS's xlsx ships from its own CDN) with an
    open OSV range, `introduced: 0` and nothing after it, and puts the advisory's range in
    `database_specific.last_known_affected_version_range`. OSV then matches every version. This returns that range
    only when every entry of the advisory for the package is such an open range, whose version list (OSV fills it from
    the registry) does not name this version, and the version lies outside it; any other shape keeps OSV's answer.
    """
    kind, name, version = purl_package(purl)
    if kind != "npm":  # the ranges are compared as SemVer, which is npm's ordering
        return None
    entries = [a for a in vuln.get("affected") or []
               if (a.get("package") or {}).get("ecosystem") == "npm" and (a.get("package") or {}).get("name") == name]
    stated = [str((a.get("database_specific") or {}).get("last_known_affected_version_range") or "") for a in entries]
    open_only = all(
        version not in (a.get("versions") or []) and a.get("ranges")
        and all(set(e) <= {"introduced"} for r in a["ranges"] for e in r.get("events") or [])
        for a in entries
    )
    if entries and open_only and all(s and outside_stated_range(version, s) for s in stated):
        return "; ".join(dict.fromkeys(stated))
    return None


def release_advisories(purls: list[str], ids: dict[str, list[str]], vulns: dict[str, dict]) -> tuple[list[dict], list[dict]]:
    """(the advisories that affect the purls, those OSV lists that GitHub's stated range excludes)."""
    found, excluded = [], []
    for purl in purls:
        live = [vulns[i] for i in dict.fromkeys(ids[purl]) if not vulns[i].get("withdrawn")]
        outside = {v["id"]: r for v in live if (r := stated_range(purl, v))}
        excluded += [{"id": i, "purl": purl, "range": r} for i, r in outside.items()]
        found += [advisory(purl, members) for members in grouped([v for v in live if v["id"] not in outside])]
    ranked = sorted(found, key=lambda a: (RANK[a["severity"]], -(a["score"] or 0), a["id"], a["purl"]))
    return ranked, sorted(excluded, key=lambda e: (e["purl"], e["id"]))


def sbom_asset(release: dict) -> dict | None:
    return next((a for a in release.get("assets", []) if a.get("name") == SBOM_ASSET), None)


def advisories_status(
    source: dict, history: Path, status: dict, releases: list[dict], api: Callable[..., bytes], osv: Callable[..., dict],
    vulns: dict[str, dict], now: datetime,
) -> tuple[dict | None, list[str], dict[str, dict]]:
    """(advisories.json for the source, or None when none of its releases carries an SBOM; the SBOMs it could not read;
    the tree of each SBOM read, by tag (docs/adr/0037-direct-dependencies-from-the-sboms-graph.md)).

    The latest release per artifact is the one in `status` (releases.json), so the SBOM comes from the release whose
    metrics.json names the artifact. `vulns` caches each advisory fetched in this run, across sources. An error from
    GitHub or OSV is raised, so the caller keeps the old file.
    """
    repo = source["repo"]
    at_tags = stored_at_tags(history, repo)
    stamped = [instant(r["published_at"]) for r in releases if at_tags.get(r["tag_name"]) and sbom_asset(r)]
    if not stamped:
        return None, [], {}
    split_at = min(stamped)
    without_sbom = [
        {"tag": r["tag_name"], "published_at": r["published_at"], "url": r["html_url"]}
        for r in releases
        if at_tags.get(r["tag_name"]) and not sbom_asset(r) and instant(r["published_at"]) >= split_at
    ]
    by_tag = {r["tag_name"]: r for r in releases}
    trees: dict[str, dict] = {}
    unreadable: list[str] = []
    read: dict[str, tuple[int, list[str], int, list[dict]] | str] = {}  # tag -> what its SBOM holds, or why it could not be read
    for entry in status["releases"]:
        asset = sbom_asset(by_tag.get(entry["tag"], {}))
        if asset and entry["tag"] not in read:
            content = api("-H", "Accept: application/octet-stream", f"repos/{repo}/releases/assets/{asset['id']}")
            try:
                read[entry["tag"]] = (*sbom_purls(content), sbom_analyses(content))
            except ValueError as error:
                read[entry["tag"]] = str(error)
            else:
                try:
                    trees[entry["tag"]] = components.tree(content)
                except Exception as error:  # noqa: BLE001 - the advisories of this release stand
                    unreadable.append(f"{repo}: components of {entry['tag']}: {error}")
    purls = sorted({p for r in read.values() if not isinstance(r, str) for p in r[1]})
    ids = affecting(purls, osv)
    for vuln_id in sorted({i for found in ids.values() for i in found} - vulns.keys()):
        vulns[vuln_id] = osv(f"/v1/vulns/{urllib.parse.quote(vuln_id, safe='')}")
    entries = []
    for entry in status["releases"]:
        if entry["tag"] not in read:
            continue
        head = {**({"artifact": entry["artifact"]} if "artifact" in entry else {}), "tag": entry["tag"]}
        held = read[entry["tag"]]
        if isinstance(held, str):
            entries.append({**head, "error": f"{SBOM_ASSET} could not be read: {held}"})
            unreadable.append(f"{repo}: {SBOM_ASSET} of {entry['tag']}: {held}")
            continue
        n_components, release_purls, not_checked, analyses = held
        found, excluded = release_advisories(release_purls, ids, vulns)
        ignored = apply_analyses(found, analyses)
        counts = {s: sum(1 for a in found if a["severity"] == s and "analysis" not in a) for s in SEVERITIES}
        counts["not_affected"] = sum(1 for a in found if "analysis" in a)
        entries.append({**head, "components": n_components, "not_checked": not_checked, "counts": counts,
                        "ignored_analyses": ignored, "advisories": found,
                        **({"outside_stated_range": excluded} if excluded else {})})
    doc = {"repo": repo, "checked_at": now.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "source": "osv", "releases": entries}
    if without_sbom:
        doc["missing_sbom"] = sorted(without_sbom, key=lambda m: instant(m["published_at"]), reverse=True)
    return doc, unreadable, trees


IO_WORKERS = 16  # leaf calls only (downloads, advisories), so a task never waits on another in the same pool


class PrefetchingOsv:
    """OSV, fetching every advisory a querybatch names right away, side by side; advisories_status then asks for each in turn."""

    def __init__(self, osv: Callable[..., dict], pool: ThreadPoolExecutor):
        self.osv, self.pool, self.lock, self.pending = osv, pool, threading.Lock(), {}

    def path(self, vuln_id: str) -> str:
        return f"/v1/vulns/{urllib.parse.quote(vuln_id, safe='')}"

    def __call__(self, path: str, body: dict | None = None) -> dict:
        if body is not None:
            answer = self.osv(path, body)
            with self.lock:
                for result in answer.get("results", []):
                    for v in result.get("vulns") or []:
                        if self.path(v["id"]) not in self.pending:
                            self.pending[self.path(v["id"])] = self.pool.submit(self.osv, self.path(v["id"]))
            return answer
        with self.lock:
            future = self.pending.get(path)
        return future.result() if future else self.osv(path)


def check_source(source: dict, history: Path, api, osv, vulns: dict, now: datetime, listings: Listings) -> Report:
    """Write one source's releases.json, deliveries.json, advisories.json and components.json."""
    report = Report()
    repo = source["repo"]
    try:
        releases = [r for r in listings.get(repo) if not r.get("draft")]
        shared: dict[str, Lookups] = {}
        status = release_status(source, history, api, now, releases, shared)
    except Exception as error:  # noqa: BLE001
        report.errors.append(f"{repo}: could not read releases: {error}")  # the old releases.json stays
        return report
    (history / repo).mkdir(parents=True, exist_ok=True)
    (history / repo / "releases.json").write_text(json.dumps(status, indent=2) + "\n", encoding="utf-8")
    report.releases[repo] = status
    try:
        delivered = deliveries_status(source, history, releases, status["branch"], api, now, shared)
    except Exception as error:  # noqa: BLE001
        report.errors.append(f"{repo}: could not read its delivery history: {error}")  # the old file stays
    else:
        (history / repo / "deliveries.json").write_text(json.dumps(delivered, indent=2) + "\n", encoding="utf-8")
        report.deliveries[repo] = delivered
    try:
        doc, unreadable, trees = advisories_status(source, history, status, releases, api, osv, vulns, now)
    except Exception as error:  # noqa: BLE001
        report.errors.append(f"{repo}: could not check advisories: {error}")
        return report
    report.errors += unreadable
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
                            and isinstance(row.get("artifact", ""), str)):
                        raise ValueError("a totals row without a string tag, date or artifact")
            except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
                previous = None
                report.errors.append(f"{repo}: components.json could not be read, its totals start again: {error!r}")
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
) -> Report:
    """One collection. `fetchers` (by kind) and `schema` (per file) replace the fetching and the schema check, for tests."""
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
                    return fetch_releases(source, api, listings, pool)
                return fetch_artifact(source, api)
            finally:
                fetching[id(source)] = clock() - started

        fetching: dict[int, float] = {}  # the time each source's fetch took, beside the others
        fetched = [per_source.submit(fetch, s) for s in sources]
        parsed: list[tuple[str, Candidate, object]] = []  # (repo, candidate, its JSON or why it is none)
        for source, future in zip(sources, fetched):
            try:
                candidates = future.result()
            except Exception as error:  # noqa: BLE001 (one unreadable source must not stop the others)
                report.errors.append(f"{source['repo']}: could not fetch: {error}")
                continue
            if not candidates:
                report.empty.append(source["repo"])
            for candidate in candidates:
                try:
                    parsed.append((source["repo"], candidate, json.loads(candidate.content)))
                except ValueError as error:
                    parsed.append((source["repo"], candidate, ValueError(f"not JSON: {error}")))
        validating = clock()
        objects = [data for _, _, data in parsed if isinstance(data, dict)]
        verdicts = dict(zip(map(id, objects), schemas(objects)))
        for repo, candidate, data in parsed:
            if isinstance(data, ValueError):
                report.invalid.append(f"{candidate.origin}: {data}")
                continue
            found = problems(data, repo, lambda d: verdicts[id(d)])
            if found:
                report.invalid.append(f"{candidate.origin}: " + "; ".join(found))
                continue
            path = target(history, data)
            label = path.relative_to(history).as_posix()
            if path.exists():
                report.already.append(label)
                continue
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
            report.stored.append(label)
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
                part = check_source(sources[i], history, api, prefetching, {}, now, listings)
                done.append((i, part, clock() - started))
            return done
        outcomes = sorted((pair for f in [per_source.submit(run_group, m) for m in groups.values()] for pair in f.result()),
                          key=lambda pair: pair[0])
    for i, part, took in outcomes:
        report.timings.setdefault(sources[i]["repo"], {})["status"] = round(took, 2)
        report.errors += part.errors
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
    sources = tomllib.loads((ROOT / "sources.toml").read_text(encoding="utf-8"))["source"]
    for source in sources:
        if source.get("kind") not in KINDS:
            print(f"sources.toml: {source.get('repo')}: unknown kind {source.get('kind')!r}", file=sys.stderr)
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
