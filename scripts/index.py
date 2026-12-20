#!/usr/bin/env python3
"""Index the repositories' structure, features, specs and tests (docs/adr/0017-cross-repo-index.md, issue #42).

    python3 scripts/index.py [HISTORY]  # reads sources.toml and dependencies.toml, writes HISTORY/index.json

The repositories read are the ones scripts/dependencies.py reads: the sources in sources.toml, the `repos` of
dependencies.toml and the `collector`. Each is read at the head of its default branch, as one tarball through gh
(GH_TOKEN), and indexed without running anything:

- **workspaces**: uv (`[tool.uv.workspace]` in the root pyproject.toml), pnpm (`pnpm-workspace.yaml`) and npm/yarn
  (`workspaces` in the root package.json), each with its member packages;
- **packages**: the workspace members, plus the root when it is a package itself (or the only one);
- **modules**: the source files that are code (not test support, not generated or vendored), each with its package, the
  features that own it and its lines (docs/adr/0035-size-is-lines-of-code-without-tests.md);
- **features**: from `features.toml` (ADR-0016), checked by scripts/features.py, each with the smallest unit that
  holds all its files (`home`);
- **specs**: each feature's spec, its statements and the test ids each cites;
- **tests**: every test id in the repository (pytest/unittest functions by AST, Vitest/Jest titles by scan), and
  whether a spec cites it;
- **decision records** (docs/adr/0022-decisions-in-the-index.md): every Markdown file under a `docs/adr` directory but
  a README, with its title, status, date and the records it supersedes and is superseded by; each feature lists the
  records its `features.toml` entry names (`adrs`);
- **metrics** per repository and in total: features with and without a spec, statements, statements citing tests,
  tests, tests no spec cites, decision records (by status), records no feature names, and the lines of code (`loc`)
  in how many files (`loc_files`), and the open issues (`open_issues`, pull requests not counted, read with the search
  API and left out when GitHub cannot say, never 0; #75), and the accepted non-conformances the repository records in
  files (#90): `baseline_entries` in `baseline_files` (the entries of every `*_baseline.txt`), `known_test_failures`
  (`docs/known-test-failures.tsv`) and `infrastructure_not_in_code` (the rows of the table in
  `docs/policies/infrastructure-not-in-code.md`), each left out when the repository has no such file. `changes`
  says where each of these counts and `statements_untested` last moved.

A repository that cannot be read keeps the entry of the last run that could, with that run's date and the error, and
the run exits 1 after writing everything else, as dependencies.py does.

Standard library only, Python 3.14+.
"""

from __future__ import annotations

import ast
import io
import json
import posixpath
import re
import sys
import tarfile
import tempfile
import tomllib
import urllib.parse
from collections import Counter
from collections.abc import Callable, Container, Iterable, Sequence
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath

import features as fx
import sources as sources_toml
from github import gh

ROOT = Path(__file__).resolve().parent.parent
OUTPUT = "index.json"
VERSION = 3

#: Files that are source code, so modules. Tests are listed as tests, not modules.
SOURCE = {".py", ".js", ".jsx", ".mjs", ".cjs", ".ts", ".tsx", ".mts", ".cts", ".svelte", ".vue", ".rs", ".go",
          ".cds", ".sql", ".sh"}
_PYTHON_TEST = re.compile(r"(?:test_[^/]*|[^/]*_test)\.py")
_JS_TEST = re.compile(r"[^/]*\.(?:test|spec)\.(?:js|jsx|mjs|cjs|ts|tsx|mts|cts)")
_UNTESTED = "`untested`"
_FRONT_MATTER = re.compile(r"\A---\n(.*?)\n---\n", re.DOTALL)
#: A `**Status:**`-style line, bulleted or not (a-bos writes `-   **Status:** Accepted`). The colon is inside the bold,
#: so finance-tools' `**Status note (…):**` is not one. my-svelte-app writes `**Superseded:** <date> by [ADR](path)`.
_RECORD_FIELD = re.compile(r"\s*(?:[-*]\s+)?\*\*(Status|Date|Supersedes|Superseded by|Superseded):\*\*(.*)")
_LINK = re.compile(r"\[[^\]]*\]\(([^)\s]+)\)")


# --- reading a repository -------------------------------------------------------------------------------------------


def unpack(archive: bytes, dest: Path) -> list[str]:
    """Write the regular files of a GitHub tarball under *dest*; return their paths, symlinks included.

    GitHub's tarball has one top directory; paths are returned relative to it, as `git ls-files` gives them. A member
    that would land outside *dest* is skipped.
    """
    paths = []
    with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
        for member in tar:
            rest = member.name.partition("/")[2]
            parts = PurePosixPath(rest).parts
            if not rest or ".." in parts or rest.startswith("/") or not (member.isfile() or member.issym()):
                continue
            paths.append(rest)
            if member.isfile() and (source := tar.extractfile(member)) is not None:
                target = dest.joinpath(*parts)
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(source.read())
    return sorted(paths)


def read_repo(api: Callable[..., bytes], repo: str, dest: Path) -> tuple[str, str, bool, list[str]]:
    """The default branch, its head commit, whether the repository is private, and the files at that commit, unpacked
    under *dest*."""
    about = json.loads(api(f"repos/{repo}"))
    branch = about["default_branch"]
    commit = api("-H", "Accept: application/vnd.github.sha",
                 f"repos/{repo}/commits/{urllib.parse.quote(branch, safe='')}").decode().strip()
    return branch, commit, bool(about.get("private")), unpack(api(f"repos/{repo}/tarball/{commit}"), dest)


def open_issues(api: Callable[..., bytes], repo: str) -> int | None:
    """The repository's open issues, pull requests not counted, read with the collector's token; None when GitHub
    cannot say, so the value is left out and never shown as 0 (System Control Policy, principle 2; #75)."""
    query = urllib.parse.quote_plus(f"repo:{repo} type:issue state:open", safe=":/")
    try:
        found = json.loads(api(f"search/issues?q={query}&per_page=1"))
    except Exception as error:  # an unreadable count must not hold back the repository's other measurements
        print(f"{repo}: open issues not counted: {error}", file=sys.stderr)
        return None
    if found.get("incomplete_results"):  # a partial answer may undercount, even to 0
        print(f"{repo}: open issues not counted: GitHub's search answered incompletely", file=sys.stderr)
        return None
    count = found.get("total_count")
    return count if isinstance(count, int) and not isinstance(count, bool) else None


# --- accepted non-conformances (System Control Policy, §7; #90) -----------------------------------------------------

#: A ratchet baseline: a list of grandfathered entries, one per line under `#` comments (finance-tools' `scripts/checks/`).
_BASELINE = re.compile(r"(?:^|/)[^/]*_baseline\.txt\Z")
KNOWN_FAILURES = "docs/known-test-failures.tsv"
INFRASTRUCTURE = "docs/policies/infrastructure-not-in-code.md"
#: The counts whose change since the earlier index is kept (`changes`); a count not measured has none.
NONCONFORMANCES = ("statements_untested", "baseline_entries", "known_test_failures", "infrastructure_not_in_code")


def listed(text: str) -> int:
    """The entries of a list file: the lines that are neither blank nor a `#` comment."""
    return sum(1 for line in text.splitlines() if line.strip() and not line.lstrip().startswith("#"))


def table_rows(text: str) -> int:
    """The data rows of the first Markdown table in *text*: its header and separator are not entries."""
    rows = []
    for line in text.splitlines():
        if line.startswith("|"):
            rows.append(line)
        elif rows:
            break
    return max(len(rows) - 2, 0)


def nonconformances(root: Path, files: Sequence[str]) -> dict:
    """The accepted non-conformances a repository records in files, each only when the repository has the file: a
    repository without one is not measured, never 0 (principle 2). `statements_untested` is in `metrics()`."""
    result: dict = {}
    baselines = [f for f in files if _BASELINE.search(f)]
    if baselines:
        result["baseline_files"] = len(baselines)
        result["baseline_entries"] = sum(listed(_text(root, f) or "") for f in baselines)
    if (text := _text(root, KNOWN_FAILURES)) is not None:
        result["known_test_failures"] = listed(text)
    if (text := _text(root, INFRASTRUCTURE)) is not None:
        result["infrastructure_not_in_code"] = table_rows(text)
    return result


def changes(old: dict | None, new: dict, now: datetime) -> dict[str, dict]:
    """Where each non-conformance count last moved: {"from": earlier value, "on": date of the index that saw it}.

    A count that is the same as in the earlier entry keeps the move it had; one the earlier entry did not measure has
    none (there is nothing to compare). So a rise stays visible until the next one, long enough for a weekly review."""
    kept = (old or {}).get("changes", {})
    before = (old or {}).get("metrics", {})
    result = {}
    for name in NONCONFORMANCES:
        value, was = new.get("metrics", {}).get(name), before.get(name)
        if value is None or was is None:
            continue
        if value != was:
            result[name] = {"from": was, "on": f"{now:%Y-%m-%d}"}
        elif name in kept:
            result[name] = kept[name]
    return result


# --- workspaces and packages ----------------------------------------------------------------------------------------


def _text(root: Path, path: str) -> str | None:
    file = root / path
    return file.read_text(encoding="utf-8", errors="replace") if file.is_file() else None


def pnpm_globs(text: str) -> list[str]:
    """The `packages` list of a pnpm-workspace.yaml, read without a YAML parser (block or flow style)."""
    lines, globs, inside = text.splitlines(), [], False
    for line in lines:
        bare = line.split(" #", 1)[0].rstrip()
        if re.match(r"packages\s*:", bare):
            flow = bare.split(":", 1)[1].strip()
            if flow.startswith("["):
                return [g.strip().strip("'\"") for g in flow.strip("[]").split(",") if g.strip()]
            inside = True
        elif inside and bare and not bare[0].isspace() and not bare.startswith("-"):
            break
        elif inside and (item := re.match(r"\s*-\s*(.+)", bare)):
            globs.append(item.group(1).strip().strip("'\""))
    return globs


def _members(files: Sequence[str], manifest: str, include: Iterable[str], exclude: Iterable[str]) -> list[str]:
    """The directories holding *manifest* that a glob in *include* matches and none in *exclude* does."""
    dirs = sorted({str(PurePosixPath(p).parent) for p in files if PurePosixPath(p).name == manifest})
    include = [g.rstrip("/") for g in include]
    exclude = [g.rstrip("/") for g in exclude]
    return [d for d in dirs if d != "." and any(fx.matches(d, g) for g in include)
            and not any(fx.matches(d, g) for g in exclude)]


def workspaces(root: Path, files: Sequence[str]) -> list[dict]:
    """The workspaces declared at the root: kind, manifest and member directories."""
    found = []
    if (text := _text(root, "pyproject.toml")) is not None:
        uv = tomllib.loads(text).get("tool", {}).get("uv", {}).get("workspace")
        if isinstance(uv, dict):
            found.append({"kind": "uv", "manifest": "pyproject.toml",
                          "members": _members(files, "pyproject.toml", uv.get("members", []), uv.get("exclude", []))})
    if (text := _text(root, "pnpm-workspace.yaml")) is not None:
        globs = pnpm_globs(text)
        found.append({"kind": "pnpm", "manifest": "pnpm-workspace.yaml",
                      "members": _members(files, "package.json", [g for g in globs if not g.startswith("!")],
                                          [g[1:] for g in globs if g.startswith("!")])})
    elif (text := _text(root, "package.json")) is not None:
        spec = json.loads(text).get("workspaces")
        globs = spec.get("packages", []) if isinstance(spec, dict) else spec
        if isinstance(globs, list):
            found.append({"kind": "npm", "manifest": "package.json",
                          "members": _members(files, "package.json", globs, [])})
    return found


def package_name(root: Path, directory: str, manifest: str) -> str | None:
    text = _text(root, str(PurePosixPath(directory) / manifest))
    if text is None:
        return None
    try:
        data = tomllib.loads(text).get("project", {}) if manifest == "pyproject.toml" else json.loads(text)
    except (tomllib.TOMLDecodeError, ValueError):
        return None
    name = data.get("name") if isinstance(data, dict) else None
    return name if isinstance(name, str) else None


def packages(root: Path, found: Sequence[dict]) -> list[dict]:
    """One entry per workspace member, plus the root when it names itself a package (or there is no workspace)."""
    manifests = {"uv": "pyproject.toml", "pnpm": "package.json", "npm": "package.json"}
    result = [{"path": d, "name": package_name(root, d, manifests[w["kind"]]), "manifest": manifests[w["kind"]],
               "workspace": w["kind"]} for w in found for d in w["members"]]
    for manifest in ("pyproject.toml", "package.json"):
        name = package_name(root, ".", manifest)
        if name is not None or (not found and (root / manifest).is_file()):
            space = next((w["kind"] for w in found if manifests[w["kind"]] == manifest), None)
            result.append({"path": ".", "name": name, "manifest": manifest, "workspace": space})
    return sorted(result, key=lambda p: (p["path"], p["manifest"]))


def package_of(path: str, dirs: Sequence[str]) -> str | None:
    """The innermost package directory holding *path*, or None."""
    holding = [d for d in dirs if d == "." or path.startswith(d + "/")]
    return max(holding, key=lambda d: 0 if d == "." else d.count("/") + 1, default=None)


# --- tests ----------------------------------------------------------------------------------------------------------


def is_test_file(path: str) -> bool:
    name = PurePosixPath(path).name
    return bool(_PYTHON_TEST.fullmatch(name) or _JS_TEST.fullmatch(name))


# --- size (docs/adr/0035-size-is-lines-of-code-without-tests.md) ----------------------------------------------------

#: A directory, anywhere in a path, that holds tests' helpers and data: its files are not modules.
TEST_DIRS = frozenset({"test", "tests", "__tests__", "e2e", "fixtures"})
#: A directory, anywhere in a path, that holds generated or vendored code: its files are not modules.
BUILT_DIRS = frozenset({"dist", "build", "vendor"})
#: The two .gitattributes attributes that mark a path generated or vendored.
LINGUIST = ("linguist-generated", "linguist-vendored")


def is_test_support(path: str) -> bool:
    """A test file, a file under a test directory, or a conftest.py: part of the tests, so not code."""
    p = PurePosixPath(path)
    return is_test_file(path) or p.name == "conftest.py" or any(d in TEST_DIRS for d in p.parts[:-1])


def linguist_rules(text: str | None) -> list[tuple[str, str, bool]]:
    """The .gitattributes lines that name linguist-generated or linguist-vendored, in order, as (pattern, attribute,
    on): set or `=true` is on; unset (`-attr`), unspecified (`!attr`) and any other value are off."""
    found = []
    for line in (text or "").splitlines():
        fields = line.split()
        if len(fields) < 2 or fields[0].startswith("#"):
            continue
        for field in fields[1:]:
            name, _, value = field.lstrip("-!").partition("=")
            if name in LINGUIST:
                found.append((fields[0], name, field[0] not in "-!" and value in ("", "true")))
    return found


def attribute_matches(path: str, pattern: str) -> bool:
    """Whether a .gitattributes *pattern* applies to *path*, as git matches it.

    A pattern without a slash matches the file name at any depth; one with a slash matches the path from the root
    (a leading slash is dropped); `**` spans directories. A pattern ending in a slash names a directory, and git
    applies no attribute to the files in it.
    """
    if pattern.endswith("/"):
        return False
    if "/" in pattern:
        return PurePosixPath(path).full_match(pattern.lstrip("/"))
    return PurePosixPath(PurePosixPath(path).name).full_match(pattern)


def is_built(path: str, rules: Sequence[tuple[str, str, bool]]) -> bool:
    """Generated or vendored code: under a build directory, minified, or marked so by .gitattributes, where, as in
    git, the last line that names an attribute and matches the path decides it."""
    p = PurePosixPath(path)
    if p.name.endswith(".min.js") or any(d in BUILT_DIRS for d in p.parts[:-1]):
        return True
    state = {name: False for name in LINGUIST}
    for pattern, name, on in rules:
        if attribute_matches(path, pattern):
            state[name] = on
    return any(state.values())


def line_count(root: Path, path: str) -> int | None:
    """The lines of *path* with a non-whitespace character; None when it is not a regular file (a symlink)."""
    file = root / path
    if not file.is_file() or file.is_symlink():
        return None
    return sum(1 for line in file.read_text(encoding="utf-8", errors="replace").splitlines() if line.strip())


def python_tests(path: str, source: str) -> list[str]:
    """The test ids in a Python file: `test` functions at module level and in classes, nested classes included."""
    try:
        body = ast.parse(source).body
    except SyntaxError:
        return []

    def walk(nodes: list[ast.stmt], prefix: str) -> Iterable[str]:
        for node in nodes:
            if isinstance(node, ast.ClassDef):
                yield from walk(node.body, f"{prefix}::{node.name}")
            elif isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef) and node.name.startswith("test"):
                yield f"{prefix}::{node.name}"

    return list(walk(body, path))


def javascript_tests(path: str, source: str) -> list[str]:
    """The test ids in a Vitest or Jest file: each `it`/`test` title under the `describe` titles that enclose it.

    Titles are taken as written, as features.resolve_javascript compares them. `test.describe` (Playwright) is a group.
    """
    calls = [(kind in fx.GROUPS or modifiers.startswith(".describe"), modifiers, title, start, end)
             for kind, modifiers, title, start, end in fx.javascript_calls(source)]
    ids = []
    for group, modifiers, title, start, end in calls:
        if group or ".todo" in modifiers:
            continue
        outer = [t for g, _, t, s, e in calls if g and s < start and end <= e]
        ids.append("::".join([path, *outer, title]))
    return list(dict.fromkeys(ids))


def tests(root: Path, files: Iterable[str]) -> list[str]:
    found: list[str] = []
    for path in files:
        if not is_test_file(path) or not (root / path).is_file():
            continue
        source = (root / path).read_text(encoding="utf-8", errors="replace")
        found += python_tests(path, source) if path.endswith(".py") else javascript_tests(path, source)
    return sorted(set(found))


def normalize(citation: str) -> str:
    """A citation as a test id: a pytest parametrize suffix (`[case]`) names a case of the same test."""
    file, _, rest = citation.partition("::")
    return "::".join([file, *(n.split("[", 1)[0] for n in rest.split("::"))])


def uncited_tests(found: Iterable[str], cited: set[str]) -> dict[str, list[str]]:
    """The tests no statement cites, by file: `{"path/test_x.py": ["TestY::test_z", ...]}` (ADR-0019).

    A cited test is not listed: the statement that cites it names it. Grouping by file writes each path once.
    """
    result: dict[str, list[str]] = {}
    for test in found:
        if test not in cited:
            file, _, names = test.partition("::")
            result.setdefault(file, []).append(names)
    return result


# --- decision records -----------------------------------------------------------------------------------------------


def is_record(path: str) -> bool:
    """A decision record: a Markdown file under a `docs/adr` directory at any depth, not a README (ADR-0022)."""
    name = PurePosixPath(path).name
    return name.endswith(".md") and name != "README.md" and "/docs/adr/" in f"/{path}"


def front_matter(text: str) -> dict[str, str]:
    """The `key: value` lines of a leading `---` block, read without a YAML parser; quotes around a value dropped."""
    found = _FRONT_MATTER.match(text)
    fields: dict[str, str] = {}
    for line in found.group(1).splitlines() if found else []:
        key, sep, value = line.partition(":")
        if sep and key.strip() and not line[0].isspace():
            fields[key.strip()] = value.strip().strip("'\"")
    return fields


def _record_links(path: str, value: str, known: Container[str]) -> list[str]:
    """The records a `**Supersedes:**` line links to, resolved from *path*'s directory; any other link is dropped."""
    found: list[str] = []
    for target in _LINK.findall(value):
        target = target.split("#", 1)[0]
        if not target or ":" in target or target.startswith("/"):
            continue  # an anchor alone, a URL (`https:`, `mailto:`) or an absolute path
        resolved = posixpath.normpath(posixpath.join(posixpath.dirname(path), target))
        if resolved in known and resolved not in found:
            found.append(resolved)
    return found


def record(path: str, text: str | None, known: Container[str]) -> dict:
    """One decision record (ADR-0022): its title, status and date, and the records it supersedes and is superseded by.

    The title is the first `# ` heading, as written. Status and date come from the front matter, else from a
    `**Status:**` / `**Date:**` line above the first `## ` heading; the supersessions are the links on a
    `**Supersedes:**` / `**Superseded by:**` line there that name a record in *known*. A field that cannot be read is
    empty, never an error: the index reports, the repository's own check gates.
    """
    entry: dict = {"path": path, "title": "", "status": "", "date": "", "supersedes": [], "superseded_by": []}
    if text is None:
        return entry
    text = text.replace("\r\n", "\n")
    front = front_matter(text)
    lines = text.splitlines()
    entry["title"] = next((line[2:].strip() for line in lines if line.startswith("# ")), "")
    stated: dict[str, str] = {}
    for line in lines:
        if line.startswith("## "):
            break
        if (field := _RECORD_FIELD.fullmatch(line)) is None:
            continue
        name, value = field.group(1), field.group(2).strip()
        if name in ("Status", "Date"):
            stated.setdefault(name.lower(), value)
        else:
            key = "supersedes" if name == "Supersedes" else "superseded_by"  # `Superseded:` is `Superseded by:`
            entry[key] += [p for p in _record_links(path, value, known) if p not in entry[key]]
    entry["status"] = front.get("status") or stated.get("status", "")
    entry["date"] = front.get("date") or stated.get("date", "")
    return entry


def records(root: Path, files: Sequence[str]) -> list[dict]:
    """Every decision record of a repository unpacked at *root*, by path (ADR-0022)."""
    paths = sorted(p for p in files if is_record(p))
    known = set(paths)
    found = [record(p, _text(root, p), known) for p in paths]
    by_path = {r["path"]: r for r in found}
    for r in found:  # the relation is one fact: either record stating it is enough
        for other in r["supersedes"]:
            by_path[other]["superseded_by"] = sorted({*by_path[other]["superseded_by"], r["path"]})
        for other in r["superseded_by"]:
            by_path[other]["supersedes"] = sorted({*by_path[other]["supersedes"], r["path"]})
    return found


def status_kind(status: str) -> str:
    """The word a status is counted under: `Superseded by ADR-0019` counts as `Superseded`, no status as ``."""
    words = status.split()
    return words[0].rstrip(",.;:") if words else ""


# --- one repository -------------------------------------------------------------------------------------------------


def home(files: Sequence[str], package_dirs: Sequence[str], spaces: Sequence[dict]) -> dict:
    """The smallest unit holding every file of a feature: a module, a package, a workspace or the repository."""
    if len(files) == 1:
        return {"kind": "module", "path": files[0]}
    owners = {package_of(f, package_dirs) for f in files}
    if len(owners) == 1 and None not in owners and owners != {"."}:
        return {"kind": "package", "path": owners.pop()}
    for space in spaces:
        if owners and None not in owners and owners <= set(space["members"]):
            return {"kind": "workspace", "path": space["manifest"]}
    return {"kind": "repo", "path": "."}


def spec_entries(root: Path, registry: Sequence[fx.Feature]) -> list[dict]:
    """Each spec the registry names, with the features it describes and its statements."""
    by_spec: dict[str, list[str]] = {}
    for feature in registry:
        if feature.spec is not None:
            by_spec.setdefault(feature.spec, []).append(feature.id)
    result = []
    for spec, ids in sorted(by_spec.items()):
        text = _text(root, spec)
        found = [] if text is None else fx.statements(spec, text)
        result.append({"path": spec, "features": ids, "statements": [
            {"line": s.line, "text": s.text, "tests": list(s.citations), "untested": _UNTESTED in s.text}
            for s in found]})
    return result


def metrics(entry: dict, found: Sequence[str]) -> dict:
    """The counts of one repository; *found* is every test id in it, cited or not."""
    cited = {normalize(t) for spec in entry["specs"] for s in spec["statements"] for t in s["tests"]}
    statements = [s for spec in entry["specs"] for s in spec["statements"]]
    named = {path for f in entry["features"] for path in f["adrs"]}
    return {
        "features": len(entry["features"]),
        "features_with_spec": sum(1 for f in entry["features"] if f["spec"]),
        "features_without_spec": sum(1 for f in entry["features"] if not f["spec"] and not f["first_cut"]),
        "features_first_cut": sum(1 for f in entry["features"] if f["first_cut"]),
        "specs": len(entry["specs"]),
        "statements": len(statements),
        "statements_citing_tests": sum(1 for s in statements if s["tests"]),
        "statements_untested": sum(1 for s in statements if not s["tests"]),
        "tests": len(found),
        "tests_cited": sum(1 for t in found if t in cited),
        "tests_uncited": sum(1 for t in found if t not in cited),
        "adrs": len(entry["adrs"]),
        "adrs_by_status": dict(sorted(Counter(status_kind(r["status"]) for r in entry["adrs"]).items())),
        "adrs_unnamed": sum(1 for r in entry["adrs"] if r["path"] not in named),
        "loc": sum(m.get("lines", 0) for m in entry["modules"]),
        "loc_files": sum(1 for m in entry["modules"] if "lines" in m),
    }


def index_repo(root: Path, files: Sequence[str]) -> dict:
    """The index entry of one repository unpacked at *root*, without branch, commit or date."""
    spaces = workspaces(root, files)
    pkgs = packages(root, spaces)
    dirs = sorted({p["path"] for p in pkgs})
    text = _text(root, fx.REGISTRY)
    registry, _, _ = fx.load(text) if text is not None else ([], (), [])
    checked = fx.check(root, files) if text is not None else fx.Result()
    owned = {f["id"]: f["files"] for f in checked.features}
    feature_entries = [{"id": f.id, "name": f.name, "spec": f.spec, "first_cut": f.first_cut, "adrs": list(f.adrs),
                        "files": len(owned.get(f.id, [])),
                        "home": home(owned.get(f.id, []), dirs, spaces)} for f in registry]
    owners: dict[str, list[str]] = {}
    for fid, paths in owned.items():
        for path in paths:
            owners.setdefault(path, []).append(fid)
    specs = spec_entries(root, registry)
    cited = {normalize(t) for spec in specs for s in spec["statements"] for t in s["tests"]}
    found = tests(root, files)
    built = linguist_rules(_text(root, ".gitattributes"))
    modules = []
    for p in files:
        if PurePosixPath(p).suffix not in SOURCE or is_test_support(p) or is_built(p, built):
            continue
        module = {"path": p, "package": package_of(p, dirs), "features": owners.get(p, [])}
        if (count := line_count(root, p)) is not None:
            module["lines"] = count
        modules.append(module)
    for pkg in pkgs:  # the root can be listed twice (pyproject.toml and package.json): both get its sum
        pkg["lines"] = sum(m.get("lines", 0) for m in modules if m["package"] == pkg["path"])
    entry = {
        "registry": text is not None,
        "check_errors": checked.errors,
        "workspaces": spaces,
        "packages": pkgs,
        "modules": modules,
        "features": feature_entries,
        "specs": specs,
        "uncited_tests": uncited_tests(found, cited),
        "adrs": records(root, files),
    }
    entry["metrics"] = {**metrics(entry, found), **nonconformances(root, files)}
    return entry


# --- every repository -----------------------------------------------------------------------------------------------


def scan(repos: Sequence[str], api: Callable[..., bytes], previous: dict, now: datetime) -> dict[str, dict]:
    result = {}
    for repo in repos:
        try:
            with tempfile.TemporaryDirectory() as tmp:
                branch, commit, private, files = read_repo(api, repo, Path(tmp))
                entry = index_repo(Path(tmp), files)
            if (issues := open_issues(api, repo)) is not None:
                entry["metrics"]["open_issues"] = issues
        except Exception as error:  # one unreadable repository must not hold back the others
            old = previous.get(repo) or {"checked_at": None}
            if "metrics" in old:  # the issue count is current or absent, never a stale one beside a fresh date
                old = {**old, "metrics": {k: v for k, v in old["metrics"].items() if k != "open_issues"}}
            result[repo] = {**old, "error": str(error)}
            continue
        result[repo] = {"checked_at": f"{now:%Y-%m-%dT%H:%M:%SZ}", "branch": branch, "commit": commit,
                        "private": private, **entry, "changes": changes(previous.get(repo), entry, now)}
    return result


TOTALS = ("features", "features_with_spec", "features_without_spec", "features_first_cut", "specs", "statements",
          "statements_citing_tests", "statements_untested", "tests", "tests_cited", "tests_uncited", "adrs",
          "adrs_unnamed", "loc", "loc_files")


def build(repos: Sequence[str], history: Path, api: Callable[..., bytes], now: datetime) -> dict:
    path = history / OUTPUT
    previous = json.loads(path.read_text(encoding="utf-8")).get("repos", {}) if path.exists() else {}
    read = scan(repos, api, previous, now)
    totals: dict = {k: sum(r.get("metrics", {}).get(k, 0) for r in read.values()) for k in TOTALS}
    by_status: Counter[str] = Counter()
    for entry in read.values():  # a kept entry from before ADR-0022 has no records: it adds nothing
        by_status.update(entry.get("metrics", {}).get("adrs_by_status", {}))
    totals["adrs_by_status"] = dict(sorted(by_status.items()))
    return {
        "version": VERSION,
        "generated_at": f"{now:%Y-%m-%dT%H:%M:%SZ}",
        "metrics": totals,
        "repos": read,
    }


def repositories(root: Path) -> list[str]:
    """The repositories dependencies.py reads: the sources, dependencies.toml's `repos`, then the collector."""
    sources = sources_toml.repos(sources_toml.load(root))
    config = tomllib.loads((root / "dependencies.toml").read_text(encoding="utf-8"))
    return list(dict.fromkeys([*sources, *config.get("repos", []), config["collector"]]))


def main() -> int:
    history = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else ROOT / "history"
    data = build(repositories(ROOT), history, gh, datetime.now(timezone.utc))
    history.mkdir(parents=True, exist_ok=True)
    (history / OUTPUT).write_text(json.dumps(data, indent=1) + "\n", encoding="utf-8")
    m = data["metrics"]
    print(f"Wrote {history / OUTPUT}: {m['features']} features ({m['features_without_spec']} without a spec), "
          f"{m['statements_citing_tests']}/{m['statements']} statements citing tests, "
          f"{m['tests_uncited']}/{m['tests']} tests no spec cites, "
          f"{m['adrs']} decision records ({m['adrs_unnamed']} named by no feature)")
    failed = {r: v["error"] for r, v in data["repos"].items() if "error" in v}
    for repo, error in failed.items():
        print(f"{repo}: not read, kept the entry of {data['repos'][repo].get('checked_at') or 'no earlier run'}: {error}",
              file=sys.stderr)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
