"""Release status (docs/adr/0007-release-status.md) and delivery performance (docs/adr/0010-delivery-performance.md)
of one repository: releases.json and deliveries.json, from its releases and what the history stores. Split from
collect.py (#185).
"""

from __future__ import annotations

import json
import subprocess
import urllib.parse
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Protocol

from github import all_releases, is_not_found
from timestamps import instant

WHOLE_REPOSITORY = "_repository"  # `_` is not allowed in an artifact name, so it cannot collide with one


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


def publishes_metrics(release: dict) -> bool:
    """By its list of files, whether or not the file was fetched."""
    return any(a["name"] == "metrics.json" for a in release.get("assets", []))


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


class Commits(Protocol):
    """What the statuses ask about one repository's commits: Lookups asks GitHub, git_commits.GitCommits a checkout."""

    def unreleased(self, tag: str, *, listing: bool) -> tuple[int, list[str]]: ...

    def released(self, base: str, head: str) -> tuple[int, list[tuple[str, str]]]: ...

    def is_path(self, name: str, tag: str | None = None) -> bool: ...  # None: on the default branch

    def touches(self, commit: str, names: list[str]) -> bool: ...


class Lookups:
    """Commits from GitHub's API. Which package names are paths on the branch, and which files a commit touches: each
    asked once per source."""

    def __init__(self, api: Callable[..., bytes], repo: str, branch: str):
        self.api, self.repo, self.branch = api, repo, branch
        self.exists: dict[str, bool] = {}
        self.touched: dict[str, list[str]] = {}

    def unreleased(self, tag: str, *, listing: bool) -> tuple[int, list[str]]:
        return unreleased_commits(self.api, self.repo, tag, self.branch, listing=listing)

    def released(self, base: str, head: str) -> tuple[int, list[tuple[str, str]]]:
        return released_commits(self.api, self.repo, base, head)

    def is_path(self, name: str, tag: str | None = None) -> bool:
        """On the branch whatever the tag: a release's own tree would cost another request per name."""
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


def commits_of(repo: str, branch: str, api: Callable[..., bytes], commits: Callable[[str, str], Commits] | None,
               shared: dict[str, Commits] | None) -> Commits:
    """The branch's one Commits, made on first use: `commits(repo, branch)`, without one GitHub's API."""
    shared = {} if shared is None else shared
    if branch not in shared:
        shared[branch] = commits(repo, branch) if commits else Lookups(api, repo, branch)
    return shared[branch]


def published_releases(api: Callable[..., bytes], repo: str) -> list[dict]:
    return [r for r in all_releases(api, repo) if not r.get("draft")]


def release_status(source: dict, history: Path, api: Callable[..., bytes], now: datetime, releases: list[dict] | None = None,
                   shared: dict[str, Commits] | None = None, commits: Callable[[str, str], Commits] | None = None,
                   by_assets: bool = False) -> dict:
    """`releases`: the repository's published releases, newest first, when the caller has listed them already.

    `by_assets`: whether a release published a metrics.json is read from its list of files, for a history that does not
    hold the file of every release."""
    repo = source["repo"]
    branch = json.loads(api(f"repos/{repo}"))["default_branch"]
    head = json.loads(api(f"repos/{repo}/branches/{urllib.parse.quote(branch, safe='')}"))
    last_change = instant(head["commit"]["commit"]["committer"]["date"]).astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    releases = published_releases(api, repo) if releases is None else releases
    at_tags = stored_at_tags(history, repo)
    newest: dict[str, tuple[dict, list[str] | None]] = {}  # key -> (release, package names)

    def carries(release: dict) -> bool:
        return by_assets and publishes_metrics(release)

    # From the first release that carried a metrics.json onwards, every release must carry one. Before it there is no
    # artifact to attribute a release to, and the newest release is the repository's single entry.
    stamped = [instant(r["published_at"]) for r in releases if at_tags.get(r["tag_name"]) or carries(r)]
    split_at = min(stamped) if stamped else None
    without_metrics = []
    for release in releases:
        found = at_tags.get(release["tag_name"])
        if not found and split_at is not None:
            if instant(release["published_at"]) >= split_at and not carries(release):
                without_metrics.append({"tag": release["tag_name"], "published_at": release["published_at"], "url": release["html_url"]})
            continue  # older than the split (pre-metrics history), without the file, or with one whose artifact is unknown
        for artifact, names in found or [(None, None)]:
            key = artifact or WHOLE_REPOSITORY
            if key not in newest or instant(release["published_at"]) > instant(newest[key][0]["published_at"]):
                newest[key] = (release, names if artifact else None)  # a repository-level status counts every commit

    compared: dict[str, tuple[int, list[str], bool]] = {}  # tag -> (ahead_by, SHAs, were they listed), shared by the artifacts released at that tag
    lookups = commits_of(repo, branch, api, commits, shared)

    entries = []
    for key, (release, names) in sorted(newest.items(), key=lambda kv: (kv[0] != WHOLE_REPOSITORY, kv[0])):
        tag = release["tag_name"]
        if tag not in compared or (names and not compared[tag][2]):
            compared[tag] = (*lookups.unreleased(tag, listing=bool(names)), bool(names))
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
                      shared: dict[str, Commits] | None = None, commits: Callable[[str, str], Commits] | None = None) -> dict:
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
    lookups = commits_of(repo, branch, api, commits, shared)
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
            ahead, between = lookups.released(previous, tag)
            counted, count = "repository", ahead
            # As ADR-0007: only the commits in the artifact's packages, unless a name is no path or the list fell short.
            if names and len(between) == ahead and all(lookups.is_path(n, tag) for n in names):
                between = [c for c in between if lookups.touches(c[0], names)]
                counted, count = "paths", len(between)
            published = instant(release["published_at"])
            entries.append({**entry, "previous": previous, "commits": count, "counted": counted,
                            "lead_time_hours": [hours_between(instant(date), published) for _, date in between]})
    return {"repo": repo, "checked_at": now.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "releases": entries}
