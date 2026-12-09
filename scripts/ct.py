#!/usr/bin/env python3
"""ct: read the cross-repository index from the command line (docs/adr/0018-ct-cli.md, issue #42).

    python3 scripts/ct.py repos                                    # every repository, its metrics, any read error
    python3 scripts/ct.py show finance-tools/fintran --specs       # a package, with the specs of its features
    python3 scripts/ct.py show finance-tools#camt053-reader --tests  # a feature, with the tests its spec cites
    python3 scripts/ct.py features cap-tools --without-spec
    python3 scripts/ct.py gaps                                     # features without a spec, untested statements
    python3 scripts/ct.py find camt053
    python3 scripts/ct.py adrs finance-tools --unnamed             # decision records, their status, who names them
    python3 scripts/ct.py show control-tower/docs/adr/0022-decisions-in-the-index.md   # one record
    ... --json                                                     # any command, as JSON for agents and scripts

A reference names a repository (`finance-tools` or `jan-ru/finance-tools`) and optionally something in it:
`<repo>/<path>` for a package (by path or name), a directory, a module, a spec, a decision record or a test file;
`<repo>/<file>::<names>` for a test, or the tests under a class or `describe`; `<repo>#<feature>` for a feature.

The index is `index.json` on the `history` branch (docs/adr/0017-cross-repo-index.md), read from `--index` (a path or
URL), else `CT_INDEX`, else GitHub; a downloaded copy is kept in the user cache for an hour (`--refresh` to fetch).

Read-only, standard library only, Python 3.13+. Exit codes: 0 found, 1 nothing matches the reference, 2 usage.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.request
from collections.abc import Callable, Iterable, Mapping, Sequence
from pathlib import Path

INDEX_URL = "https://raw.githubusercontent.com/jan-ru/control-tower/history/index.json"
CACHE_SECONDS = 3600
DEFAULT_LIMIT = 100


class NotFound(Exception):
    """A reference that matches nothing in the index; `candidates` are near matches."""

    def __init__(self, message: str, candidates: Sequence[str] = ()) -> None:
        super().__init__(message)
        self.candidates = list(candidates)


# --- loading the index (the only I/O) -------------------------------------------------------------------------------


def settings(environ: Mapping[str, str]) -> dict:
    """The environment this tool reads, in one place: `CT_INDEX` and the cache directory."""
    cache = environ.get("XDG_CACHE_HOME") or str(Path(environ.get("HOME", ".")) / ".cache")
    return {"index": environ.get("CT_INDEX"), "cache": Path(cache) / "ct" / "index.json"}


def _download(url: str) -> bytes:
    with urllib.request.urlopen(url, timeout=60) as response:
        return response.read()


def load(source: str | None, cache: Path, *, refresh: bool = False, now: float | None = None,
         fetch: Callable[[str], bytes] = _download) -> dict:
    """The index from a path, a URL, or (with no source) GitHub through a cache younger than an hour."""
    if source and not source.startswith(("http://", "https://")):
        return json.loads(Path(source).read_text(encoding="utf-8"))
    url = source or INDEX_URL
    now = time.time() if now is None else now
    if source is None and not refresh and cache.exists() and now - cache.stat().st_mtime < CACHE_SECONDS:
        return json.loads(cache.read_text(encoding="utf-8"))
    data = fetch(url)
    if source is None:
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.write_bytes(data)
    return json.loads(data)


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
    return {"id": feature["id"], "name": feature["name"], "spec": feature["spec"], "home": feature["home"]}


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
    """What the browser shows red: features without a spec, statements without a test, the per-repository counts."""
    names = _repos(index, repo)
    entries = {r: index["repos"][r] for r in names}
    return {
        "kind": "gaps",
        "features_without_spec": [{"repo": r, **_feature_row(f)} for r, e in entries.items()
                                  for f in e.get("features", []) if not f["spec"]],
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
    return line


def _feature_lines(rows: Iterable[Mapping], indent: str = "  ") -> list[str]:
    return [f"{indent}{r['id']}  {r['name']}  [{r['spec'] or 'NO SPEC'}]" for r in rows]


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
        lines.append(f"  {view['name']}; spec {view['spec'] or 'NONE'}; home {view['home']['kind']} "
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
        return [f"{_short(r['repo'])}#{r['id']}  {r['name']}  [{r['spec'] or 'NO SPEC'}]" for r in view["features"]]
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


# --- the command line ------------------------------------------------------------------------------------------------


def parser() -> argparse.ArgumentParser:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--json", action="store_true", help="print JSON, for agents and scripts")
    common.add_argument("--index", help="index.json as a path or URL (default: CT_INDEX, else the history branch)")
    common.add_argument("--refresh", action="store_true", help="fetch the index even if the cached copy is fresh")
    top = argparse.ArgumentParser(prog="ct", description=__doc__.split("\n\n")[0], parents=[common])
    sub = top.add_subparsers(dest="command", required=True)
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
    return top


def run(args: argparse.Namespace, index: Mapping) -> dict:
    """The view a parsed command asks for; raises NotFound."""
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
        case _:
            return find_view(index, args.text, args.repo, limit=args.limit)


def main(argv: Sequence[str] | None = None, environ: Mapping[str, str] | None = None) -> int:
    args = parser().parse_args(argv)
    env = settings(os.environ if environ is None else environ)
    index = load(args.index or env["index"], env["cache"], refresh=args.refresh)
    try:
        view = run(args, index)
    except NotFound as missing:
        if args.json:
            print(json.dumps({"error": str(missing), "candidates": missing.candidates}, indent=1))
        else:
            print(f"ct: {missing}" + (f"; did you mean: {', '.join(missing.candidates)}" if missing.candidates
                                      else ""), file=sys.stderr)
        return 1
    print(json.dumps(view, indent=1) if args.json else text(view))
    return 0


if __name__ == "__main__":
    sys.exit(main())
