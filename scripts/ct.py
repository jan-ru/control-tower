#!/usr/bin/env python3
"""ct: read the cross-repository index from the command line (docs/adr/0018-ct-cli.md, issue #42).

    python3 scripts/ct.py index                                    # builds the local index, with your own GitHub login
    python3 scripts/ct.py repos                                    # every repository, its metrics, any read error
    python3 scripts/ct.py show finance-tools/fintran --specs       # a package, with the specs of its features
    python3 scripts/ct.py show finance-tools#camt053-reader --tests  # a feature, with the tests its spec cites
    python3 scripts/ct.py features cap-tools --without-spec
    python3 scripts/ct.py gaps                                     # features without a spec, untested statements
    python3 scripts/ct.py find camt053
    python3 scripts/ct.py adrs finance-tools --unnamed             # decision records, their status, who names them
    python3 scripts/ct.py show control-tower/docs/adr/0022-decisions-in-the-index.md   # one record
    python3 scripts/ct.py changes yesterday.json                   # what changed since a saved index, by meaning
    ... --json                                                     # any command, as JSON for agents and scripts

A reference names a repository (`finance-tools` or `jan-ru/finance-tools`) and optionally something in it:
`<repo>/<path>` for a package (by path or name), a directory, a module, a spec, a decision record or a test file;
`<repo>/<file>::<names>` for a test, or the tests under a class or `describe`; `<repo>#<feature>` for a feature.

The index (docs/adr/0017-cross-repo-index.md) is read from `--index` (a path or URL), else `CT_INDEX`, else the local
one `ct index` built (docs/adr/0050-each-repository-reports-for-itself.md), else `index.json` on the `history` branch; a
downloaded copy is kept in the user cache for an hour. `--refresh` fetches that one, past the local one;
with `--index` or `CT_INDEX` it does nothing. `ct index` itself takes only `--json` after it.

It writes only in its own cache directory: `ct index` the local index, and a command that fetches the `history` branch's
index the downloaded copy. Standard library only, Python 3.14+. Exit codes: 0 found, 1 nothing matches the reference or
`index` could not read a repository, 2 usage (a local index, or an earlier one for `changes`, that cannot be read
included).
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
import tempfile
import time
import urllib.request
from collections.abc import Callable, Iterable, Mapping, Sequence
from datetime import datetime, timezone
from pathlib import Path

INDEX_URL = "https://raw.githubusercontent.com/jan-ru/control-tower/history/index.json"
CACHE_SECONDS = 3600
LOCAL_INDEX = "local-index.json"  # beside the downloaded copy, which it never replaces
SCRATCH_PREFIX = "local-index-build-"  # of the directory `ct index` builds in, beside the local index
DAY_SECONDS = 86400
DEFAULT_LIMIT = 100


class NotFound(Exception):
    """A reference that matches nothing in the index; `candidates` are near matches."""

    def __init__(self, message: str, candidates: Sequence[str] = ()) -> None:
        super().__init__(message)
        self.candidates = list(candidates)


class LocalUnreadable(Exception):
    """The local index is there and cannot be read: the public one is not read in its place without saying."""


# --- loading and building the index (the only I/O) ------------------------------------------------------------------


def settings(environ: Mapping[str, str]) -> dict:
    """The environment this tool reads, in one place: `CT_INDEX` and the cache directory."""
    cache = environ.get("XDG_CACHE_HOME") or str(Path(environ.get("HOME", ".")) / ".cache")
    return {"index": environ.get("CT_INDEX") or None, "cache": Path(cache) / "ct" / "index.json"}


def _download(url: str) -> bytes:
    with urllib.request.urlopen(url, timeout=60) as response:
        return response.read()


def _an_index(data: object) -> dict:
    if not isinstance(data, dict) or not isinstance(data.get("repos"), dict):
        raise ValueError("not an index: no repos")
    return data


def _read_local(local: Path) -> dict:
    """Raises OSError or ValueError."""
    return _an_index(json.loads(local.read_text(encoding="utf-8")))


def load(source: str | None, cache: Path, *, refresh: bool = False, now: float | None = None,
         fetch: Callable[[str], bytes] = _download) -> dict:
    """The index from a path, a URL, or (with no source) the local one when it is there, else GitHub through a cache
    younger than an hour. Raises LocalUnreadable."""
    if source and not source.startswith(("http://", "https://")):
        return json.loads(Path(source).read_text(encoding="utf-8"))
    url = source or INDEX_URL
    now = time.time() if now is None else now
    local = cache.with_name(LOCAL_INDEX)
    if source is None and not refresh and local.exists():
        try:
            data = _read_local(local)
            days = int((now - local.stat().st_mtime) // DAY_SECONDS)
        except (OSError, ValueError) as unreadable:
            raise LocalUnreadable(f"cannot read {local}: {unreadable}; run `ct index` to build it again") from None
        if days > 0:  # a file time in the future says nothing
            print(f"ct: the local index is {days} day{'s' if days > 1 else ''} old; `ct index` builds it again",
                  file=sys.stderr)
        return data
    if source is None and not refresh and cache.exists() and now - cache.stat().st_mtime < CACHE_SECONDS:
        return json.loads(cache.read_text(encoding="utf-8"))
    data = fetch(url)
    if source is None:
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.write_bytes(data)
    return json.loads(data)


def _remove_leftovers(directory: Path, now: float) -> None:
    """An interrupted build leaves its directory behind, with private names in it. One younger than a day may belong to
    a build that is still running."""
    for path in directory.glob(f"{SCRATCH_PREFIX}*"):
        if path.is_dir() and not path.is_symlink() and now - path.stat().st_mtime > DAY_SECONDS:
            shutil.rmtree(path, ignore_errors=True)


def build_local(local: Path, api: Callable[..., bytes], now: datetime) -> tuple[dict, bool]:
    """Builds the index of every repository into *local*, readable by its owner only: it names private repositories'
    features and tests. The one before it gives each repository's `changes`, and its entry where one cannot be read.
    Returns the index and whether it was written: one without any repository read would only hide a better one."""
    import index as collector  # only this command needs the collector's modules

    local.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    _remove_leftovers(local.parent, now.timestamp())
    # Beside the local index, so that the rename replaces it whole.
    with tempfile.TemporaryDirectory(prefix=SCRATCH_PREFIX, dir=local.parent) as scratch:
        work = Path(scratch) / collector.OUTPUT  # where `build` looks for the index before
        lost = None
        try:
            work.write_text(json.dumps(_read_local(local)), encoding="utf-8")
        except FileNotFoundError:
            pass
        except (OSError, ValueError) as unreadable:
            lost = unreadable
        data = collector.build(collector.repositories(collector.ROOT), work.parent, api, now)
        if all("error" in entry for entry in data["repos"].values()):
            return data, False
        if lost:
            print(f"ct: the earlier local index cannot be read ({lost}); its `changes` are lost", file=sys.stderr)
        work.write_text(json.dumps(data, indent=1) + "\n", encoding="utf-8")
        work.chmod(0o600)
        os.replace(work, local)
    return data, True


# --- reading an entry ------------------------------------------------------------------------------------------------


def within(path: str, unit: str) -> bool:
    """Whether *path* lies in the directory or file *unit* (`.` is the whole repository)."""
    return unit == "." or path == unit or path.startswith(unit.rstrip("/") + "/")


def normalize(citation: str) -> str:
    """A citation as a test id: a pytest `[case]` suffix names a case of the same test (as index.normalize)."""
    file, _, rest = citation.partition("::")
    return "::".join([file, *(n.split("[", 1)[0] for n in rest.split("::"))]) if rest else file


def tests(entry: Mapping) -> list[dict]:
    """Every test of a repository, cited or not, with the statements citing it.

    Version 2 of the index lists only the uncited tests, by file (ADR-0019), and version 1 every test (ADR-0017); the
    cited ones are taken from the statements, so the result is the same either way.
    """
    cited: dict[str, list[dict]] = {}
    for spec in entry.get("specs", []):
        for statement in spec["statements"]:
            for test in statement["tests"]:
                cited.setdefault(normalize(test), []).append(
                    {"spec": spec["path"], "line": statement["line"], "text": statement["text"]})
    listed = {t["id"] for t in entry.get("tests", [])} | {
        f"{file}::{names}" for file, rows in entry.get("uncited_tests", {}).items() for names in rows}
    ids = sorted(listed | cited.keys())
    return [{"id": i, "cited": i in cited, "cited_by": cited.get(i, [])} for i in ids]


def home_path(feature: Mapping) -> str:
    """The path of a feature's home; a workspace's is the repository root, where its manifest is."""
    home = feature["home"]
    return home["path"] if home["kind"] in ("module", "package") else "."


def features_in(entry: Mapping, unit: str) -> tuple[list[dict], list[dict]]:
    """The features at home in *unit*, and those that own a module in it but live higher up."""
    homed = [f for f in entry.get("features", []) if within(home_path(f), unit)]
    owning = {fid for m in entry.get("modules", []) if within(m["path"], unit) for fid in m["features"]}
    ids = {f["id"] for f in homed}
    return homed, [f for f in entry.get("features", []) if f["id"] in owning and f["id"] not in ids]


def specs_of(entry: Mapping, feature_ids: Iterable[str]) -> list[dict]:
    wanted = set(feature_ids)
    return [s for s in entry.get("specs", []) if wanted & set(s["features"])]


def adrs_of(entry: Mapping, feature: Mapping) -> list[dict] | None:
    """The decision records a feature names, as the index lists them; a path it does not list has no title or status.

    None when the index has not read them: an absent key is "not read", not "none" (ADR-0022).
    """
    paths = feature.get("adrs")
    if paths is None:
        return None
    known = {r["path"]: r for r in entry.get("adrs") or []}
    return [known.get(p, {"path": p, "title": None, "status": None}) for p in paths]


def named_by(entry: Mapping, path: str) -> list[dict]:
    """The features that name the decision record at *path*."""
    return [f for f in entry.get("features", []) if path in (f.get("adrs") or [])]


def page(items: Sequence, limit: int) -> dict:
    """A long list as `{"total", "items"}`, cut to *limit* items (0 for all)."""
    return {"total": len(items), "items": list(items[:limit] if limit else items)}


# --- resolving a reference -------------------------------------------------------------------------------------------


def repo_of(index: Mapping, name: str) -> str:
    """The full name of a repository from its full or short name."""
    repos = index["repos"]
    if name in repos:
        return name
    short = [r for r in repos if r.split("/", 1)[-1] == name]
    if len(short) == 1:
        return short[0]
    raise NotFound(f"no repository {name!r}" if not short else f"{name!r} names several repositories",
                   short or sorted(repos))


def split(index: Mapping, ref: str) -> tuple[str, str, str]:
    """A reference as (repository, separator, rest): the separator is `/`, `#` or empty."""
    for full in sorted(index["repos"], key=len, reverse=True):  # `owner/repo` before the short form
        if ref == full or ref.startswith((full + "/", full + "#")):
            return full, ref[len(full):len(full) + 1], ref[len(full) + 1:]
    cut = min((i for i in (ref.find("/"), ref.find("#")) if i >= 0), default=len(ref))
    return repo_of(index, ref[:cut]), ref[cut:cut + 1], ref[cut + 1:]


def resolve(index: Mapping, ref: str) -> dict:
    """What a reference names: `{"kind", "repo", ...}` with the matching part of the index."""
    repo, sep, rest = split(index, ref)
    entry = index["repos"][repo]
    rest = rest.strip("/")
    if sep == "#":
        found = [f for f in entry.get("features", []) if f["id"] == rest]
        if not found:
            raise NotFound(f"no feature {rest!r} in {repo}",
                           [f["id"] for f in entry.get("features", []) if rest in f["id"]])
        return {"kind": "feature", "repo": repo, "feature": found[0]}
    if not rest or rest == ".":
        return {"kind": "repo", "repo": repo}
    if "::" in rest:
        return _tests_target(entry, repo, rest)
    for package in entry.get("packages", []):
        if rest in (package["path"], package["name"]):
            return {"kind": "package", "repo": repo, "path": package["path"], "package": package}
    for module in entry.get("modules", []):
        if module["path"] == rest:
            return {"kind": "module", "repo": repo, "path": rest, "module": module}
    for spec in entry.get("specs", []):
        if spec["path"] == rest:
            return {"kind": "spec", "repo": repo, "path": rest, "spec": spec}
    for found in entry.get("adrs") or []:
        if found["path"] == rest:
            return {"kind": "adr", "repo": repo, "path": rest, "adr": found}
    if any(t["id"].partition("::")[0] == rest for t in tests(entry)):
        return _tests_target(entry, repo, rest)
    if any(within(m["path"], rest) for m in entry.get("modules", [])) or any(
            within(t["id"].partition("::")[0], rest) for t in tests(entry)):
        return {"kind": "directory", "repo": repo, "path": rest}
    names = [p["path"] for p in entry.get("packages", [])] + [m["path"] for m in entry.get("modules", [])]
    raise NotFound(f"nothing at {rest!r} in {repo}", [n for n in names if rest in n][:10])


def _tests_target(entry: Mapping, repo: str, rest: str) -> dict:
    """A test id, or a prefix of one (a file, a class, a `describe`), as one test or the tests under it."""
    found = [t for t in tests(entry) if t["id"] == rest or t["id"].startswith(rest + "::")]
    if not found:
        raise NotFound(f"no test {rest!r} in {repo}", [t["id"] for t in tests(entry) if rest in t["id"]][:10])
    if len(found) == 1 and found[0]["id"] == rest:
        return {"kind": "test", "repo": repo, "test": found[0]}
    return {"kind": "tests", "repo": repo, "path": rest, "tests": found}


# --- views: pure functions from the index to a JSON-ready dict ------------------------------------------------------


def _feature_row(feature: Mapping) -> dict:
    return {"id": feature["id"], "name": feature["name"], "spec": feature["spec"],
            "first_cut": feature.get("first_cut") is True, "home": feature["home"]}


def repos_view(index: Mapping) -> dict:
    rows = [{"repo": r, "checked_at": e.get("checked_at"), "commit": e.get("commit"), "error": e.get("error"),
             "registry": e.get("registry"), "metrics": e.get("metrics", {})} for r, e in index["repos"].items()]
    return {"kind": "repos", "generated_at": index.get("generated_at"), "metrics": index.get("metrics", {}),
            "repos": rows}


def show_view(index: Mapping, target: Mapping, *, specs: bool = False, with_tests: bool = False,
              modules: bool = False, uncited: bool = False, limit: int = DEFAULT_LIMIT) -> dict:
    """What `ct show` prints for a resolved reference; the flags add specs, tests and modules."""
    entry = index["repos"][target["repo"]]
    kind = target["kind"]
    out: dict = {"kind": kind, "repo": target["repo"]}
    unit = "." if kind == "repo" else target.get("path")
    if kind == "repo":
        out |= {k: entry.get(k) for k in ("branch", "commit", "checked_at", "error", "registry", "check_errors",
                                          "metrics", "workspaces")}
        out["packages"] = [{"path": p["path"], "name": p["name"]} for p in entry.get("packages", [])]
    if kind == "package":
        out |= {"path": unit, "name": target["package"]["name"], "manifest": target["package"]["manifest"],
                "workspace": target["package"]["workspace"]}
    if kind == "directory":
        out["path"] = unit
    if kind in ("repo", "package", "directory"):
        homed, touching = features_in(entry, unit)
        out["features"] = [_feature_row(f) for f in homed]
        out["also_owned_by"] = [_feature_row(f) for f in touching]
        feature_ids = [f["id"] for f in homed]
        unit_tests = [t for t in tests(entry) if within(t["id"].partition("::")[0], unit)]
        unit_modules = [m for m in entry.get("modules", []) if within(m["path"], unit)]
        out["counts"] = {"modules": len(unit_modules), "tests": len(unit_tests),
                         "tests_cited": sum(1 for t in unit_tests if t["cited"])}
    elif kind == "module":
        out |= {"path": unit, "package": target["module"]["package"]}
        owners = [f for f in entry.get("features", []) if f["id"] in target["module"]["features"]]
        out["features"] = [_feature_row(f) for f in owners]
        feature_ids, unit_tests, unit_modules = [f["id"] for f in owners], [], []
    elif kind == "feature":
        feature = target["feature"]
        out |= _feature_row(feature) | {"files": feature["files"]}
        out["adrs"] = adrs_of(entry, feature)
        feature_ids = [feature["id"]]
        unit_modules = [m for m in entry.get("modules", []) if feature["id"] in m["features"]]
        cited = {normalize(c) for s in specs_of(entry, feature_ids) for st in s["statements"] for c in st["tests"]}
        unit_tests = [t for t in tests(entry) if t["id"] in cited]
        out["counts"] = {"modules": len(unit_modules), "tests_cited": len(unit_tests)}
    elif kind == "adr":
        return out | target["adr"] | {"features": [_feature_row(f) for f in named_by(entry, unit)]}
    elif kind == "spec":
        return out | target["spec"]
    elif kind == "test":
        return out | target["test"]
    else:  # tests under a file, class or describe
        unit_tests = target["tests"]
        return out | {"path": unit, "tests": page(_filter(unit_tests, uncited), limit)}
    if specs:
        out["specs"] = specs_of(entry, feature_ids)
    if with_tests or uncited:
        out["tests"] = page(_filter(unit_tests, uncited), limit)
    if modules:
        out["modules"] = page(unit_modules, limit)
    return out


def _filter(rows: Sequence[dict], uncited: bool) -> list[dict]:
    return [t for t in rows if not t["cited"]] if uncited else list(rows)


def _repos(index: Mapping, repo: str | None) -> list[str]:
    return [repo_of(index, repo)] if repo else list(index["repos"])


def features_view(index: Mapping, repo: str | None, *, without_spec: bool = False, with_spec: bool = False) -> dict:
    rows = [{"repo": r, **_feature_row(f)} for r in _repos(index, repo)
            for f in index["repos"][r].get("features", [])
            if not (without_spec and f["spec"]) and not (with_spec and not f["spec"])]
    return {"kind": "features", "features": rows}


def gaps_view(index: Mapping, repo: str | None) -> dict:
    """What the browser shows red: features without a spec (a first cut is not a gap, ADR-0024), statements without a
    test, the per-repository counts."""
    names = _repos(index, repo)
    entries = {r: index["repos"][r] for r in names}
    return {
        "kind": "gaps",
        "features_without_spec": [{"repo": r, **_feature_row(f)} for r, e in entries.items()
                                  for f in e.get("features", []) if not f["spec"] and f.get("first_cut") is not True],
        "statements_untested": [{"repo": r, "spec": s["path"], "line": st["line"], "text": st["text"],
                                "tests": st["tests"]}
                                for r, e in entries.items() for s in e.get("specs", []) for st in s["statements"]
                                if not st["tests"]],
        "repos_without_registry": [r for r, e in entries.items() if e.get("registry") is False],
        "check_errors": {r: e["check_errors"] for r, e in entries.items() if e.get("check_errors")},
        "tests_uncited": {r: e.get("metrics", {}).get("tests_uncited", 0) for r, e in entries.items()},
    }


def find_view(index: Mapping, text: str, repo: str | None, *, limit: int = DEFAULT_LIMIT) -> dict:
    """Features, statements, modules and tests whose id, name, text or path holds *text*, case ignored."""
    needle = text.casefold()
    hits: dict[str, list] = {"features": [], "statements": [], "modules": [], "tests": []}
    for r in _repos(index, repo):
        entry = index["repos"][r]
        hits["features"] += [{"repo": r, **_feature_row(f)} for f in entry.get("features", [])
                             if needle in f["id"].casefold() or needle in f["name"].casefold()]
        hits["statements"] += [{"repo": r, "spec": s["path"], "line": st["line"], "text": st["text"],
                                "tests": st["tests"]}
                               for s in entry.get("specs", []) for st in s["statements"]
                               if needle in st["text"].casefold()]
        hits["modules"] += [{"repo": r, "path": m["path"]} for m in entry.get("modules", [])
                            if needle in m["path"].casefold()]
        hits["tests"] += [{"repo": r, "id": t["id"], "cited": t["cited"]} for t in tests(entry)
                          if needle in t["id"].casefold()]
    return {"kind": "find", "text": text} | {k: page(v, limit) for k, v in hits.items()}


def adrs_view(index: Mapping, repo: str | None, *, status: str | None = None, unnamed: bool = False) -> dict:
    """Each repository's decision records with their status and the features naming them (ADR-0022).

    *status* keeps the records whose status starts with it, case ignored (`superseded` keeps `Superseded by ADR-N`);
    *unnamed* keeps those no feature names. A repository whose records the index has not read is listed apart.
    """
    rows, unread = [], []
    for r in _repos(index, repo):
        entry = index["repos"][r]
        if entry.get("adrs") is None:
            unread.append(r)
            continue
        for found in entry["adrs"]:
            names = [f["id"] for f in named_by(entry, found["path"])]
            if status and not (found.get("status") or "").casefold().startswith(status.casefold()):
                continue
            if unnamed and names:
                continue
            rows.append({"repo": r, **found, "features": names})
    return {"kind": "adrs", "adrs": rows, "repos_not_read": unread}


# --- changes between two indexes (ADR-0023) --------------------------------------------------------------------------


def _feature_brief(feature: Mapping) -> dict:
    return {"id": feature["id"], "name": feature["name"], "spec": feature.get("spec")}


def _record_brief(record: Mapping) -> dict:
    return {"path": record["path"], "title": record.get("title"), "status": record.get("status")}


def _split_changes(old: Mapping, new: Mapping, row: Callable[[Mapping], dict]) -> tuple[list, list, list]:
    """What only *new* has, what only *old* has (each as *row*), and the pairs both have, in their indexes' order."""
    return ([row(v) for k, v in new.items() if k not in old], [row(v) for k, v in old.items() if k not in new],
            [(old[k], v) for k, v in new.items() if k in old])


def statements_by_identity(entry: Mapping) -> dict[tuple[str, str], dict] | None:
    """Each statement as `{"spec", "line", "text", "tests"}` under its identity: its spec and its text without the
    citations, since citing a test changes the text but not the statement (ADR-0023). None when specs were not read."""
    if entry.get("specs") is None:
        return None
    return {(s["path"], statement_text(st)): {"spec": s["path"], "line": st["line"], "text": st["text"],
                                              "tests": st["tests"]}
            for s in entry["specs"] for st in s["statements"]}


def _feature_changes(old: Mapping, new: Mapping) -> dict | None:
    if old.get("features") is None or new.get("features") is None:
        return None
    added, removed, both = _split_changes({f["id"]: f for f in old["features"]},
                                          {f["id"]: f for f in new["features"]}, _feature_brief)
    return {"added": added, "removed": removed,
            "spec_gained": [_feature_brief(n) for o, n in both if n.get("spec") and not o.get("spec")],
            "spec_lost": [_feature_brief(o) for o, n in both if o.get("spec") and not n.get("spec")]}


def _statement_changes(old: Mapping, new: Mapping) -> dict | None:
    before, after = statements_by_identity(old), statements_by_identity(new)
    if before is None or after is None:
        return None
    added, removed, both = _split_changes(before, after, dict)
    return {"added": added, "removed": removed,
            "now_tested": [dict(n) for o, n in both if n["tests"] and not o["tests"]],
            "now_untested": [dict(n) for o, n in both if o["tests"] and not n["tests"]]}


def _adr_changes(old: Mapping, new: Mapping) -> dict | None:
    if old.get("adrs") is None or new.get("adrs") is None:
        return None
    added, removed, both = _split_changes({r["path"]: r for r in old["adrs"]}, {r["path"]: r for r in new["adrs"]},
                                          _record_brief)
    return {"added": added, "removed": removed,
            "status": [{"path": n["path"], "title": n.get("title"), "old": o.get("status"), "new": n.get("status")}
                       for o, n in both if o.get("status") != n.get("status")]}


def _metric_changes(old: Mapping | None, new: Mapping | None) -> dict:
    """Each metric both sides measured whose value changed, as [old, new]; one side's alone is not read on the other."""
    if old is None or new is None:
        return {}
    return {k: [old[k], v] for k, v in new.items() if k in old and old[k] != v}


def _repo_changes(name: str, old: Mapping | None, new: Mapping | None) -> dict:
    """One repository's changes; one added or removed is that alone, its contents not compared."""
    commits = [(old or {}).get("commit"), (new or {}).get("commit")]
    row = {"repo": name, "status": "added" if old is None else "removed" if new is None else "changed",
           "commit": commits if commits[0] != commits[1] else None,
           "features": None, "statements": None, "adrs": None, "metrics": {}}
    if old is not None and new is not None:
        row |= {"features": _feature_changes(old, new), "statements": _statement_changes(old, new),
                "adrs": _adr_changes(old, new), "metrics": _metric_changes(old.get("metrics"), new.get("metrics"))}
    return row


def change_count(row: Mapping) -> int:
    """How many changes a repository's row holds: 1 for one added or removed, else one per item and metric. A moved
    commit alone is not counted: it moves on every run that finds a new commit."""
    if row["status"] != "changed":
        return 1
    parts = [row["features"], row["statements"], row["adrs"]]
    return sum(len(items) for part in parts if part for items in part.values()) + len(row["metrics"])


def changes_view(old: Mapping, new: Mapping, repo: str | None = None) -> dict:
    """What changed from *old* to *new*, by identity (ADR-0023); only the repositories with a change are listed.

    *repo* keeps one repository, named in either index; the index's own metrics are then left out.
    """
    names = ([repo_of({"repos": {**old["repos"], **new["repos"]}}, repo)] if repo
             else [*new["repos"], *(r for r in old["repos"] if r not in new["repos"])])
    rows = [_repo_changes(r, old["repos"].get(r), new["repos"].get(r)) for r in names]
    rows = [r for r in rows if r["commit"] or r["status"] != "changed" or change_count(r)]
    return {"kind": "changes", "old": {"generated_at": old.get("generated_at")},
            "new": {"generated_at": new.get("generated_at")}, "count": sum(change_count(r) for r in rows),
            "repos": rows, "metrics": {} if repo else _metric_changes(old.get("metrics"), new.get("metrics"))}


# --- text output -----------------------------------------------------------------------------------------------------


def _short(repo: str) -> str:
    return repo.split("/", 1)[-1]


def _metrics_line(m: Mapping) -> str:
    if not m:
        return "no metrics"
    line = (f"{m.get('features', 0)} features ({m.get('features_without_spec', 0)} without spec), "
            f"{m.get('statements_citing_tests', 0)}/{m.get('statements', 0)} statements tested, "
            f"{m.get('tests_cited', 0)}/{m.get('tests', 0)} tests cited")
    if "adrs" in m:
        line += f", {m['adrs']} decisions ({m.get('adrs_unnamed', 0)} named by no feature)"
    if "loc" in m:
        line += f", {m['loc']} lines of code"
    return line


def _feature_lines(rows: Iterable[Mapping], indent: str = "  ") -> list[str]:
    return [f"{indent}{r['id']}  {r['name']}  [{_spec_label(r)}]" for r in rows]


def _spec_label(feature: Mapping) -> str:
    return feature["spec"] or ("first cut" if feature.get("first_cut") is True else "NO SPEC")


def _page_lines(title: str, paged: Mapping, line: Callable[[Mapping], str]) -> list[str]:
    more = paged["total"] - len(paged["items"])
    return [f"{title} ({paged['total']}):", *("  " + line(i) for i in paged["items"]),
            *([f"  ... {more} more (--limit 0 for all)"] if more else [])]


def _test_line(t: Mapping, repo: str = "") -> str:
    return f"{'cited  ' if t['cited'] else 'UNCITED'} {repo}{t['id']}"


def statement_text(statement: Mapping) -> str:
    """A statement without the citations at its end, for a person to read."""
    words = statement["text"]
    for cited in [*statement["tests"], "untested"]:
        words = words.replace(f"`{cited}`", "")
    return words.rstrip().rstrip(", ").strip()  # the commas between citations go with them


def _spec_lines(specs: Iterable[Mapping]) -> list[str]:
    lines = []
    for s in specs:
        lines.append(f"spec {s['path']}  (features: {', '.join(s['features'])})")
        for st in s["statements"]:
            mark = f"{len(st['tests'])} test(s)" if st["tests"] else "UNTESTED"
            lines.append(f"  :{st['line']} [{mark}] {statement_text(st)}")
    return lines


def _adr_line(r: Mapping) -> str:
    return f"{r['path']}  [{r.get('status') or 'NO STATUS'}]  {r.get('title') or ''}".rstrip()


def _adr_lines(records: Sequence[Mapping] | None) -> list[str]:
    """A feature's decision records, or that the index has not read them."""
    if records is None:
        return ["decisions: not read"]
    return ["decisions:", *("  " + _adr_line(r) for r in records)] if records else ["decisions: (none)"]


def _record_text(view: Mapping) -> list[str]:
    lines = [f"decision {_short(view['repo'])}/{view['path']}", f"  {view['title'] or '(no title)'}",
             f"  status {view['status'] or 'NONE'}, date {view['date'] or 'NONE'}"]
    lines += [f"  supersedes {p}" for p in view["supersedes"]]
    lines += [f"  superseded by {p}" for p in view["superseded_by"]]
    return [*lines, "features:", *(_feature_lines(view["features"]) or ["  (none)"])]


def text(view: Mapping) -> str:
    """A view as lines for a person; `--json` prints the view itself."""
    kind = view["kind"]
    lines: list[str] = []
    if kind == "repos":
        lines.append(f"index generated {view['generated_at']}: {_metrics_line(view['metrics'])}")
        for r in view["repos"]:
            state = f"ERROR {r['error'][:100]}" if r["error"] else _metrics_line(r["metrics"])
            lines.append(f"  {_short(r['repo']):<20} {(r['commit'] or '')[:7]:<8} {state}")
    elif kind in ("features", "gaps", "find", "adrs"):
        lines = _list_text(view)
    elif kind == "changes":
        lines = _changes_text(view)
    elif kind == "adr":
        lines = _record_text(view)
    elif kind == "test":
        lines.append(_test_line(view))
        lines += [f"  cited by {c['spec']}:{c['line']}" for c in view["cited_by"]]
    elif kind == "tests":
        lines += _page_lines(f"tests under {view['path']}", view["tests"], _test_line)
    elif kind == "spec":
        lines += _spec_lines([view])
    else:
        lines = _unit_text(view)
    return "\n".join(lines)


def _unit_text(view: Mapping) -> list[str]:
    kind = view["kind"]
    title = view.get("path") or view.get("id") or ""
    lines = [f"{kind} {_short(view['repo'])}{'#' if kind == 'feature' else '/' if title else ''}{title}"]
    if kind == "repo":
        lines.append(f"  {view['branch']} @ {(view['commit'] or '')[:7]}, read {view['checked_at']}"
                     + (f", ERROR {view['error']}" if view["error"] else ""))
        lines.append(f"  {_metrics_line(view['metrics'])}")
        lines += [f"  workspace {w['kind']} ({w['manifest']}): {len(w['members'])} members" for w in view["workspaces"]]
        lines += [f"  package {p['path']} ({p['name']})" for p in view["packages"]]
        lines += [f"  check error: {e}" for e in view["check_errors"] or []]
    if kind == "package":
        lines.append(f"  name {view['name']}, {view['manifest']}, workspace {view['workspace']}")
    if kind == "module":
        lines.append(f"  package {view['package']}")
    if kind == "feature":
        lines.append(f"  {view['name']}; spec {_spec_label(view)}; home {view['home']['kind']} "
                     f"{view['home']['path']}; {view['files']} files")
        lines += _adr_lines(view["adrs"])
    if "counts" in view:
        lines.append("  " + ", ".join(f"{v} {k.replace('_', ' ')}" for k, v in view["counts"].items()))
    if kind != "feature":
        lines += ["features:", *(_feature_lines(view["features"]) or ["  (none)"])]
    if view.get("also_owned_by"):
        lines += ["also owned by (features homed higher up):", *_feature_lines(view["also_owned_by"])]
    lines += _spec_lines(view.get("specs", []))
    if "tests" in view:
        lines += _page_lines("tests", view["tests"], _test_line)
    if "modules" in view:
        lines += _page_lines("modules", view["modules"], lambda m: m["path"])
    return lines


def _list_text(view: Mapping) -> list[str]:
    kind = view["kind"]
    if kind == "adrs":
        return [*(f"{_short(r['repo'])}/{_adr_line(r)}" + ("" if r["features"] else "  (no feature)")
                  for r in view["adrs"]),
                *(f"not read: {_short(r)}" for r in view["repos_not_read"])]
    if kind == "features":
        return [f"{_short(r['repo'])}#{r['id']}  {r['name']}  [{_spec_label(r)}]" for r in view["features"]]
    if kind == "gaps":
        return [f"features without a spec ({len(view['features_without_spec'])}):",
                *(f"  {_short(f['repo'])}#{f['id']}  {f['name']}" for f in view["features_without_spec"]),
                f"statements without a test ({len(view['statements_untested'])}):",
                *(f"  {_short(s['repo'])}/{s['spec']}:{s['line']}  {s['text']}" for s in view["statements_untested"]),
                *(f"no features.toml: {_short(r)}" for r in view["repos_without_registry"]),
                *(f"check errors in {_short(r)}: {len(e)}" for r, e in view["check_errors"].items()),
                "tests no spec cites: " + ", ".join(f"{_short(r)} {n}" for r, n in view["tests_uncited"].items())]
    return [*_page_lines("features", view["features"], lambda f: f"{_short(f['repo'])}#{f['id']}  {f['name']}"),
            *_page_lines("statements", view["statements"],
                         lambda s: f"{_short(s['repo'])}/{s['spec']}:{s['line']}  {statement_text(s)}"),
            *_page_lines("modules", view["modules"], lambda m: f"{_short(m['repo'])}/{m['path']}"),
            *_page_lines("tests", view["tests"], lambda t: _test_line(t, _short(t["repo"]) + "/"))]


def _changes_text(view: Mapping) -> list[str]:
    lines = [f"changes from {view['old']['generated_at']} to {view['new']['generated_at']}: {view['count']} changes"]
    for row in view["repos"]:
        moved = row["commit"]
        lines.append(f"{row['repo']} {row['status']}"
                     + (f"  {(moved[0] or 'none')[:7]} -> {(moved[1] or 'none')[:7]}" if moved else ""))
        lines += _change_lines(row)
    return lines + [f"index metric {k}: {json.dumps(o)} -> {json.dumps(n)}" for k, (o, n) in view["metrics"].items()]


def _change_lines(row: Mapping) -> list[str]:
    """A repository's changes, one per line: `+` added, `-` removed, `~` changed."""
    features, statements, adrs = row["features"], row["statements"], row["adrs"]
    lines: list[str] = []
    if features is not None:
        lines += [f"  + feature {f['id']}  {f['name']}  [{_spec_label(f)}]" for f in features["added"]]
        lines += [f"  - feature {f['id']}  {f['name']}" for f in features["removed"]]
        lines += [f"  + spec {f['spec']} of {f['id']}" for f in features["spec_gained"]]
        lines += [f"  - spec {f['spec']} of {f['id']}" for f in features["spec_lost"]]
    if statements is not None:
        for mark, key in (("+ statement", "added"), ("- statement", "removed"), ("~ now tested", "now_tested"),
                          ("~ now untested", "now_untested")):
            lines += [f"  {mark} {s['spec']}:{s['line']}  {statement_text(s)}" for s in statements[key]]
    if adrs is not None:
        lines += [f"  + decision {_adr_line(r)}" for r in adrs["added"]]
        lines += [f"  - decision {_adr_line(r)}" for r in adrs["removed"]]
        lines += [f"  ~ decision {r['path']}  {r['old'] or 'NO STATUS'} -> {r['new'] or 'NO STATUS'}"
                  for r in adrs["status"]]
    lines += [f"  ~ {k}: {json.dumps(o)} -> {json.dumps(n)}" for k, (o, n) in row["metrics"].items()]
    unread = [name for name, part in (("features", features), ("statements", statements), ("decisions", adrs))
              if part is None]
    if unread and row["status"] == "changed":
        lines.append(f"  not compared (not read in one of the two): {', '.join(unread)}")
    return lines


# --- the command line ------------------------------------------------------------------------------------------------


def parser() -> argparse.ArgumentParser:
    def shared(default: str | None = None) -> argparse.ArgumentParser:
        flags = argparse.ArgumentParser(add_help=False, argument_default=default)
        flags.add_argument("--json", action="store_true", help="print JSON, for agents and scripts")
        flags.add_argument("--index", help="index.json as a path or URL (default: CT_INDEX, else the local index, else "
                           "the history branch)")
        flags.add_argument("--refresh", action="store_true", help="without --index and CT_INDEX: fetch the history "
                           "branch's index, past the local one and a fresh cached copy")
        return flags

    top = argparse.ArgumentParser(prog="ct", description=__doc__.split("\n\n")[0], parents=[shared()])
    common = shared(argparse.SUPPRESS)  # after the subcommand: absent there, it must not undo one given before it
    sub = top.add_subparsers(dest="command", required=True)
    build = sub.add_parser("index", help="build the local index of every repository, with your own GitHub login")
    build.add_argument("--json", action="store_true", default=argparse.SUPPRESS,
                       help="print JSON, for agents and scripts")
    sub.add_parser("repos", parents=[common], help="every repository, its metrics and any read error")
    show = sub.add_parser("show", parents=[common], help="a repository, package, directory, module, feature, spec "
                          "or test, e.g. finance-tools/fintran or finance-tools#camt053-reader")
    show.add_argument("ref")
    show.add_argument("--specs", action="store_true", help="the specs of its features, with their statements")
    show.add_argument("--tests", action="store_true", help="its tests, each cited or not")
    show.add_argument("--uncited", action="store_true", help="only the tests no spec cites (implies --tests)")
    show.add_argument("--modules", action="store_true", help="its modules")
    show.add_argument("--limit", type=int, default=DEFAULT_LIMIT, help="longest list printed, 0 for all")
    feats = sub.add_parser("features", parents=[common], help="features, in one repository or all")
    feats.add_argument("repo", nargs="?")
    which = feats.add_mutually_exclusive_group()
    which.add_argument("--without-spec", action="store_true")
    which.add_argument("--with-spec", action="store_true")
    gaps = sub.add_parser("gaps", parents=[common], help="features without a spec and statements without a test")
    gaps.add_argument("repo", nargs="?")
    find = sub.add_parser("find", parents=[common], help="features, statements, modules and tests holding a text")
    find.add_argument("text")
    find.add_argument("--repo")
    find.add_argument("--limit", type=int, default=DEFAULT_LIMIT, help="longest list printed, 0 for all")
    adrs = sub.add_parser("adrs", parents=[common], help="decision records, in one repository or all, with their status")
    adrs.add_argument("repo", nargs="?")
    adrs.add_argument("--status", help="only the records whose status starts with this text, case ignored")
    adrs.add_argument("--unnamed", action="store_true", help="only the records no feature names")
    changes = sub.add_parser("changes", parents=[common], help="what changed since an earlier index, by meaning: "
                             "features, statements, decision records, metrics")
    changes.add_argument("old", help="the earlier index.json, as a path or URL; --index is the later one")
    changes.add_argument("--repo", help="only this repository, named in either index")
    return top


def run(args: argparse.Namespace, index: Mapping, old: Mapping | None = None) -> dict:
    """The view a parsed command asks for; `changes` compares *old* with *index*. Raises NotFound."""
    match args.command:
        case "repos":
            return repos_view(index)
        case "show":
            return show_view(index, resolve(index, args.ref), specs=args.specs, with_tests=args.tests,
                             modules=args.modules, uncited=args.uncited, limit=args.limit)
        case "features":
            return features_view(index, args.repo, without_spec=args.without_spec, with_spec=args.with_spec)
        case "gaps":
            return gaps_view(index, args.repo)
        case "adrs":
            return adrs_view(index, args.repo, status=args.status, unnamed=args.unnamed)
        case "changes":
            return changes_view(old or {"repos": {}}, index, args.repo)
        case _:
            return find_view(index, args.text, args.repo, limit=args.limit)


def read_index(source: str, cache: Path) -> dict:
    """An index named on the command line; raises OSError or ValueError when it cannot be read or is not an index."""
    return _an_index(load(source, cache))


def _report(as_json: bool, message: str, candidates: Sequence[str] = ()) -> None:
    """An error as JSON on stdout with `--json`, else as one line on stderr."""
    if as_json:
        print(json.dumps({"error": message, "candidates": list(candidates)}, indent=1))
    else:
        print(f"ct: {message}" + (f"; did you mean: {', '.join(candidates)}" if candidates else ""), file=sys.stderr)


def _index_command(local: Path, as_json: bool, api: Callable[..., bytes]) -> int:
    data, written = build_local(local, api, datetime.now(timezone.utc))
    unread = {repo: entry for repo, entry in data["repos"].items() if "error" in entry}
    if as_json:
        print(json.dumps({"kind": "index", "path": str(local), "written": written, "repositories": len(data["repos"]),
                          "unread": {repo: entry["error"] for repo, entry in unread.items()}}, indent=1))
    elif not written:
        for repo, entry in unread.items():
            print(f"ct: {repo}: not read: {entry['error']}", file=sys.stderr)
        print(f"ct: no repository could be read; nothing was written to {local}", file=sys.stderr)
    else:
        print(f"Wrote {local}: {len(data['repos'])} repositories")
        for repo, entry in unread.items():
            print(f"ct: {repo}: not read, kept the entry of {entry.get('checked_at') or 'no earlier run'}: "
                  f"{entry['error']}", file=sys.stderr)
    return 1 if unread else 0


def main(argv: Sequence[str] | None = None, environ: Mapping[str, str] | None = None,
         api: Callable[..., bytes] | None = None) -> int:
    args = parser().parse_args(argv)
    env = settings(os.environ if environ is None else environ)
    if args.command == "index":
        from github import gh  # `gh api`, with your own login

        return _index_command(env["cache"].with_name(LOCAL_INDEX), args.json, api or gh)
    try:
        index = load(args.index or env["index"], env["cache"], refresh=args.refresh)
    except LocalUnreadable as unreadable:
        print(f"ct: {unreadable}", file=sys.stderr)
        return 2
    old = None
    if args.command == "changes":
        try:
            old = read_index(args.old, env["cache"])
        except (OSError, ValueError) as unreadable:  # a missing file, a failed download, not JSON, not an index
            _report(args.json, f"cannot read {args.old}: {unreadable}")
            return 2
    try:
        view = run(args, index, old)
    except NotFound as missing:
        _report(args.json, str(missing), missing.candidates)
        return 1
    print(json.dumps(view, indent=1) if args.json else text(view))
    return 0


if __name__ == "__main__":
    sys.exit(main())
