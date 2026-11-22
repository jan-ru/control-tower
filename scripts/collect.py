#!/usr/bin/env python3
"""Collect each repository's metrics.json into history/ (docs/adr/0002-pull-metrics-do-not-push.md).

    python3 scripts/collect.py [HISTORY]  # reads sources.toml, writes HISTORY (default history/); needs gh, GH_TOKEN

CI keeps HISTORY on the `history` branch, because the ruleset on main takes changes only through pull requests.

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
on the default branch since it. A release's artifact is the one of the stored file whose `ref` is the release's tag,
never of an unvalidated asset.
Before the first release that has a stored file, the newest release is the repository's single entry. From it onwards a
release without a stored file gives no entry, while a stored file that names no artifact still counts for the repository;
releases before it without a file are ignored, and each later release without one is listed in `missing_metrics` (tag, published_at, url; omitted when empty). An artifact whose file lists `packages` counts the
commits that touch those paths, the others every commit. Counting every commit is also the fallback when a package name
is no path on the branch (the report names it) and when the compare lists fewer commits than `ahead_by`: never an
undercount. The collector reads only the first 300 files of a commit (the API pages up to 3000) and does not page
them. A source whose releases cannot be read keeps its old file.

Standard library only, Python 3.11+. Exits 1 when any file was invalid or a source could not be read, after storing
everything else, so one broken repository does not hold back the others.
"""

from __future__ import annotations

import io
import json
import os
import shlex
import subprocess
import sys
import tempfile
import tomllib
import zipfile
from dataclasses import dataclass, field
import urllib.parse
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

ROOT = Path(__file__).resolve().parent.parent
SCHEMA = ROOT / "schema" / "metrics.v1.schema.json"
RELEASES_PER_PAGE = 100  # GitHub's largest page; a lower value only lets a test page a short list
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


def fetch_releases(source: dict, api: Callable[..., bytes] = gh) -> list[Candidate]:
    repo = source["repo"]
    releases = json.loads(api(f"repos/{repo}/releases?per_page={int(source.get('releases', 10))}"))
    found = []
    for release in releases:
        for asset in release.get("assets", []):
            if asset["name"] == "metrics.json":
                content = api("-H", "Accept: application/octet-stream", f"repos/{repo}/releases/assets/{asset['id']}")
                found.append(Candidate(asset["browser_download_url"], content))
    return found


FETCHERS = {"artifact": fetch_artifact, "release": fetch_releases}


# --- validation ---------------------------------------------------------------------------------------------------


def check_schema(data: dict) -> str | None:
    """None when the file passes the schema, else check-jsonschema's message."""
    command = shlex.split(os.environ.get("CHECK", "uvx check-jsonschema@0.39.0"))
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as f:
        json.dump(data, f)
    try:
        result = subprocess.run([*command, "--schemafile", str(SCHEMA), f.name], capture_output=True, text=True)
    finally:
        os.unlink(f.name)
    return None if result.returncode == 0 else (result.stdout + result.stderr).strip()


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


def release_status(source: dict, history: Path, api: Callable[..., bytes], now: datetime) -> dict:
    repo = source["repo"]
    branch = json.loads(api(f"repos/{repo}"))["default_branch"]
    releases = [r for r in all_releases(api, repo) if not r.get("draft")]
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
    touched: dict[str, list[str]] = {}  # commit SHA -> its file names, fetched once per source
    exists: dict[str, bool] = {}  # package name -> is it a path on the branch

    def is_path(name: str) -> bool:
        if name not in exists:
            try:
                api(f"repos/{repo}/contents/{urllib.parse.quote(name, safe='/')}?ref={urllib.parse.quote(branch, safe='')}")
                exists[name] = True
            except subprocess.CalledProcessError as error:
                if not is_not_found(error):
                    raise
                exists[name] = False
        return exists[name]

    def files_of(commit: str) -> list[str]:
        if commit not in touched:
            touched[commit] = [f["filename"] for f in json.loads(api(f"repos/{repo}/commits/{commit}")).get("files", [])]
        return touched[commit]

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
        missing = sorted(n for n in names or [] if not is_path(n))
        if missing:
            entry["unmatched"] = missing
        elif names and len(shas) == ahead:  # fewer SHAs than ahead_by would undercount: keep the repository count
            entry["counted"] = "paths"
            entry["commits_since"] = sum(1 for c in shas if any(f == n or f.startswith(n + "/") for f in files_of(c) for n in names))
        entries.append(entry)
    status = {"repo": repo, "branch": branch, "checked_at": now.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "releases": entries}
    if without_metrics:
        status["missing_metrics"] = sorted(without_metrics, key=lambda m: instant(m["published_at"]), reverse=True)
    return status


def collect(
    sources: list[dict],
    history: Path,
    fetchers: dict[str, Callable[[dict], list[Candidate]]] = FETCHERS,
    schema: Callable[[dict], str | None] = check_schema,
    api: Callable[..., bytes] = gh,
    now: datetime | None = None,
) -> Report:
    report = Report()
    for source in sources:
        repo = source["repo"]
        try:
            candidates = fetchers[source["kind"]](source)
        except Exception as error:  # one unreadable source must not stop the others
            report.errors.append(f"{repo}: could not fetch: {error}")
            continue
        if not candidates:
            report.empty.append(repo)
            continue
        for candidate in candidates:
            try:
                data = json.loads(candidate.content)
            except ValueError as error:
                report.invalid.append(f"{candidate.origin}: not JSON: {error}")
                continue
            found = problems(data, repo, schema)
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
    history.mkdir(parents=True, exist_ok=True)
    write_latest(history)
    for source in sources:
        repo = source["repo"]
        try:
            status = release_status(source, history, api, now or datetime.now(timezone.utc))
        except Exception as error:  # the old releases.json stays, and the other sources go on
            report.errors.append(f"{repo}: could not read releases: {error}")
            continue
        (history / repo).mkdir(parents=True, exist_ok=True)
        (history / repo / "releases.json").write_text(json.dumps(status, indent=2) + "\n", encoding="utf-8")
        report.releases[repo] = status
    return report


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
    return "\n".join(lines)


def main() -> int:
    sources = tomllib.loads((ROOT / "sources.toml").read_text(encoding="utf-8"))["source"]
    for source in sources:
        if source.get("kind") not in FETCHERS:
            print(f"sources.toml: {source.get('repo')}: unknown kind {source.get('kind')!r}", file=sys.stderr)
            return 2
    history = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else ROOT / "history"
    report = collect(sources, history)
    text = summary(report)
    print(text)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
            f.write(text + "\n")
    return 1 if report.failed else 0


if __name__ == "__main__":
    sys.exit(main())
