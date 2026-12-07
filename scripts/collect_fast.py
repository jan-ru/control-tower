#!/usr/bin/env python3
"""scripts/collect.py with its I/O made fast, for the benchmark against the Rust port (collector/README.md).

    python3 scripts/collect_fast.py [HISTORY]  # the same run, the same files; needs GH_TOKEN (or gh signed in)

It reuses every decision of collect.py (release status, deliveries, advisories, the summary) and changes only how
the data arrives:

1. One check-jsonschema process validates every fetched metrics.json, instead of one process per file.
2. GitHub is called over HTTPS from this process, one kept-alive connection per thread, instead of a `gh` process
   per call. Downloads follow GitHub's redirect without the token, as gh does.
3. Independent calls run side by side: the sources, the metrics.json downloads, and the advisories OSV names in a
   querybatch, fetched as soon as the batch answers.
4. A repository's releases are listed once: the metrics stage takes its newest `releases` from the listing the
   release status reads anyway.

The files written are the same as collect.py's; collector/parity/parity.py checks that. The schema's error messages
in the summary are per file, without check-jsonschema's heading. Standard library only, Python 3.11+.
"""

from __future__ import annotations

import http.client
import json
import os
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
from concurrent.futures import Future, ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

import collect as base

IO_WORKERS = 16  # leaf calls only (downloads, advisories), so a task never waits on another in the same pool


# --- 2. GitHub over kept-alive HTTPS connections ------------------------------------------------------------------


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
        headers = {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "control-tower-collect-fast"}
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
        raise base.GhError(1, ["gh", "api", endpoint], b"", f"gh: {message} (HTTP {status})".encode())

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


# --- 1. one schema check for every file ----------------------------------------------------------------------------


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
        result = subprocess.run([*command, "--schemafile", str(base.SCHEMA), *files], capture_output=True, text=True)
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


# --- 3 and 4. the run, side by side ---------------------------------------------------------------------------------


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
                future.set_result(base.all_releases(self.api, repo))
            except Exception as error:  # noqa: BLE001 (handed to whoever asks, as collect.py would raise it)
                future.set_exception(error)
        return future.result()


def fetch_releases(source: dict, api: Callable[..., bytes], listings: Listings, pool: ThreadPoolExecutor) -> list[base.Candidate]:
    """collect.fetch_releases from the shared listing, the downloads side by side."""
    repo = source["repo"]
    releases = listings.get(repo)[: int(source.get("releases", 10))]
    assets = [a for r in releases for a in r.get("assets", []) if a["name"] == "metrics.json"]
    futures = [pool.submit(api, "-H", "Accept: application/octet-stream", f"repos/{repo}/releases/assets/{a['id']}") for a in assets]
    return [base.Candidate(a["browser_download_url"], f.result()) for a, f in zip(assets, futures)]


class PrefetchingOsv:
    """OSV, fetching every advisory a querybatch names right away, side by side; collect.py then asks for each in turn."""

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


def check_source(source: dict, history: Path, api, osv, vulns: dict, now: datetime, listings: Listings) -> base.Report:
    """collect.collect's second loop, for one source."""
    report = base.Report()
    repo = source["repo"]
    try:
        releases = [r for r in listings.get(repo) if not r.get("draft")]
        shared: dict[str, base.Lookups] = {}
        status = base.release_status(source, history, api, now, releases, shared)
    except Exception as error:  # noqa: BLE001
        report.errors.append(f"{repo}: could not read releases: {error}")
        return report
    (history / repo).mkdir(parents=True, exist_ok=True)
    (history / repo / "releases.json").write_text(json.dumps(status, indent=2) + "\n", encoding="utf-8")
    report.releases[repo] = status
    try:
        delivered = base.deliveries_status(source, history, releases, status["branch"], api, now, shared)
    except Exception as error:  # noqa: BLE001
        report.errors.append(f"{repo}: could not read its delivery history: {error}")
    else:
        (history / repo / "deliveries.json").write_text(json.dumps(delivered, indent=2) + "\n", encoding="utf-8")
        report.deliveries[repo] = delivered
    try:
        doc, unreadable = base.advisories_status(source, history, status, releases, api, osv, vulns, now)
    except Exception as error:  # noqa: BLE001
        report.errors.append(f"{repo}: could not check advisories: {error}")
        return report
    report.errors += unreadable
    path = history / repo / "advisories.json"
    if doc is None:
        path.unlink(missing_ok=True)
    else:
        path.write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8")
        report.advisories[repo] = doc
    return report


def collect(sources: list[dict], history: Path, api: Callable[..., bytes], osv: Callable[..., dict] = base.osv_api,
            now: datetime | None = None, schemas: Callable[[list[dict]], list[str | None]] = check_schemas,
            clock: Callable[[], float] = time.monotonic) -> base.Report:
    report = base.Report()
    now = now or datetime.now(timezone.utc)
    listings = Listings(api)
    with ThreadPoolExecutor(IO_WORKERS) as pool, ThreadPoolExecutor(max(1, len(sources))) as per_source:
        def fetch(source: dict) -> list[base.Candidate]:
            started = clock()
            try:
                if source["kind"] == "release":
                    return fetch_releases(source, api, listings, pool)
                return base.fetch_artifact(source, api)
            finally:
                fetching[id(source)] = clock() - started

        fetching: dict[int, float] = {}  # the time each source's fetch took, beside the others
        fetched = [per_source.submit(fetch, s) for s in sources]
        parsed: list[tuple[str, base.Candidate, object]] = []  # (repo, candidate, its JSON or why it is none)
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
            found = base.problems(data, repo, lambda d: verdicts[id(d)])
            if found:
                report.invalid.append(f"{candidate.origin}: " + "; ".join(found))
                continue
            path = base.target(history, data)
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
        base.write_latest(history)

        # Sources of one repository run in their order, as one later one reads what an earlier one wrote.
        groups: dict[str, list[int]] = {}
        for i, source in enumerate(sources):
            groups.setdefault(source["repo"], []).append(i)
        # Each source keeps its own advisory cache, which collect.py reads while it adds to it; PrefetchingOsv asks
        # OSV for each advisory once per run, across sources.
        prefetching = PrefetchingOsv(osv, pool)

        def run_group(members: list[int]) -> list[tuple[int, base.Report, float]]:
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


def main() -> int:
    sources = tomllib.loads((base.ROOT / "sources.toml").read_text(encoding="utf-8"))["source"]
    for source in sources:
        if source.get("kind") not in base.FETCHERS:
            print(f"sources.toml: {source.get('repo')}: unknown kind {source.get('kind')!r}", file=sys.stderr)
            return 2
    history = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else base.ROOT / "history"
    (history / base.RUN_FILE).unlink(missing_ok=True)  # a run that crashes must not leave the last run's timing behind
    started = datetime.now(timezone.utc)
    report = collect(sources, history, GitHub())
    record = base.run_record(started, datetime.now(timezone.utc), report.timings, os.environ)
    (history / base.RUN_FILE).write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    text = base.summary(report)
    print(text)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
            f.write(text + "\n")
    return 1 if report.failed else 0


if __name__ == "__main__":
    sys.exit(main())
