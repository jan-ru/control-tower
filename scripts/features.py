"""Check the feature registry (docs/adr/0016-feature-registry.md): every tracked file belongs to a feature, and every
statement in a feature's spec cites a test that exists.

`features.toml` at the repository root lists the features. Each has an `id`, a `name`, the globs of the files it owns
(`code`) and, optionally, the path of its `spec` and the paths of the decision records that shaped it (`adrs`,
docs/adr/0022-decisions-in-the-index.md). `ignore` lists the globs that are not code (documentation, for
instance), so they need no owner. A spec's statements are the top-level bullets of its `## Behaviour` section; each
ends in one or more test ids in backticks:

    - A component without a versioned purl is counted as not checked.
      `scripts/test_collect.py::Sbom::test_a_component_without_a_versioned_purl_is_not_checked_and_counted`

A test id is the test file's path from the repository root, then each enclosing name, joined by `::`: pytest's node id
for Python (unittest classes and methods resolve the same way), and the `describe` and `it`/`test` titles for Vitest
and Jest. Each is resolved without running anything: Python by its AST, JavaScript and TypeScript by a scan of the
title strings and the parentheses that enclose them.

Two optional top-level keys set the repository's policy. `specs` lists globs of spec files checked even when no feature
links them (a `README.md` is an index, never a spec; a glob starting with `!` excludes). `untested` is the number of
statements marked `` `untested` `` the repository permits: a ratchet, so more fails and fewer fails until the number
is lowered to match (default 0).

Fails (exit 1) on: a tracked file no feature owns and no `ignore` glob matches; a citation that does not resolve; a
statement that neither cites a test nor says `untested`; an untested count other than the one permitted; a registry
that is malformed, names a missing spec or decision record, or has a glob that matches nothing. Reports, without
failing: features without a spec, and the statements marked `untested`.

Usage: python3 scripts/features.py [--json] [--root DIR]

Standard library only, Python 3.14+ (3.13 works: `PurePosixPath.full_match`).
"""

from __future__ import annotations

import argparse
import ast
import json
import re
import subprocess
import sys
import tomllib
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath

REGISTRY = "features.toml"
BEHAVIOUR = "## Behaviour"
UNTESTED = "`untested`"
_ID = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
_FEATURE_KEYS = {"id", "name", "code", "spec", "adrs", "first_cut"}
_TOP_KEYS = {"ignore", "feature", "specs", "untested"}
#: A code span that is a test id: a file path with an extension (any characters but spaces, so SvelteKit's
#: `(group)`, `[param]` and `+page` paths work), then at least one `::name`.
_CITATION = re.compile(r"`([^`\s]+?\.[A-Za-z]+)::([^`]+)`")
_PYTHON = {".py"}
_JAVASCRIPT = {".js", ".jsx", ".mjs", ".cjs", ".ts", ".tsx", ".mts", ".cts"}


@dataclass(frozen=True)
class Feature:
    id: str
    name: str
    code: tuple[str, ...]
    spec: str | None
    adrs: tuple[str, ...] = ()  # the decision records that shaped it, paths from the root (ADR-0022)
    first_cut: bool = False  # a whole package or tree, specced only as parts are split out (ADR-0024)


@dataclass(frozen=True)
class Statement:
    spec: str
    line: int
    text: str
    citations: tuple[str, ...]


@dataclass(frozen=True)
class Policy:
    specs: tuple[str, ...] = ()  # globs of specs checked even when no feature links them; `!glob` excludes
    untested: int = 0  # the statements marked `untested` the repository permits (a ratchet)


@dataclass
class Result:
    errors: list[str] = field(default_factory=list)
    features: list[dict] = field(default_factory=list)
    without_spec: list[str] = field(default_factory=list)
    first_cuts: list[str] = field(default_factory=list)
    uncited: list[dict] = field(default_factory=list)  # the statements marked `untested`
    unlinked_specs: list[str] = field(default_factory=list)  # checked through `specs`, linked by no feature
    untested: dict = field(default_factory=lambda: {"count": 0, "permitted": 0})


# --- the registry -----------------------------------------------------------------------------------------------------


def load(text: str) -> tuple[list[Feature], tuple[str, ...], list[str]]:
    """The features and the ignore globs of a `features.toml`, and what is wrong with it."""
    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError as err:
        return [], (), [f"{REGISTRY} does not parse: {err}"]
    errors = [f"{REGISTRY}: unknown key {key!r}" for key in sorted(set(data) - _TOP_KEYS)]
    ignore = data.get("ignore", [])
    if not _strings(ignore):
        errors.append(f"{REGISTRY}: ignore must be a list of globs")
        ignore = []
    features: list[Feature] = []
    seen: set[str] = set()
    for number, entry in enumerate(data.get("feature", []), start=1):
        where = f"{REGISTRY}: feature {number}"
        if not isinstance(entry, dict):
            errors.append(f"{where} is not a table")
            continue
        errors += [f"{where}: unknown key {key!r}" for key in sorted(set(entry) - _FEATURE_KEYS)]
        fid, name, code, spec = entry.get("id"), entry.get("name"), entry.get("code"), entry.get("spec")
        if not isinstance(fid, str) or not _ID.fullmatch(fid):
            errors.append(f"{where}: id must be lowercase words joined by hyphens")
            continue
        where = f"{REGISTRY}: {fid}"
        if fid in seen:
            errors.append(f"{where}: id used twice")
        seen.add(fid)
        if not isinstance(name, str) or not name.strip():
            errors.append(f"{where}: name is missing")
        if not _strings(code) or not code:
            errors.append(f"{where}: code must be a non-empty list of globs")
            code = []
        if spec is not None and not isinstance(spec, str):
            errors.append(f"{where}: spec must be a path")
            spec = None
        adrs = entry.get("adrs", [])
        if not _strings(adrs):
            errors.append(f"{where}: adrs must be a list of paths")
            adrs = []
        first_cut = entry.get("first_cut", False)
        if not isinstance(first_cut, bool):
            errors.append(f"{where}: first_cut must be true or false")
            first_cut = False
        elif first_cut and spec is not None:
            errors.append(f"{where}: a first cut has no spec; split the specced part into its own feature")
        features.append(Feature(fid, name if isinstance(name, str) else "", tuple(code), spec, tuple(adrs),
                                first_cut))
    return features, tuple(ignore), errors


def policy(text: str) -> tuple[Policy, list[str]]:
    """The repository's `specs` and `untested` settings in a `features.toml`, and what is wrong with them."""
    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError:
        return Policy(), []  # load() reports it
    errors = []
    specs = data.get("specs", [])
    if not _strings(specs):
        errors.append(f"{REGISTRY}: specs must be a list of globs")
        specs = []
    untested = data.get("untested", 0)
    if isinstance(untested, bool) or not isinstance(untested, int) or untested < 0:
        errors.append(f"{REGISTRY}: untested must be a whole number, 0 or more")
        untested = 0
    return Policy(tuple(specs), untested), errors


def spec_files(files: Iterable[str], globs: Sequence[str]) -> list[str]:
    """The *files* the `specs` *globs* select: matched by one, excluded by no `!` glob, and not a `README.md`."""
    include = [g for g in globs if not g.startswith("!")]
    exclude = [g[1:] for g in globs if g.startswith("!")]
    return [p for p in sorted(files) if PurePosixPath(p).name != "README.md"
            and any(matches(p, g) for g in include) and not any(matches(p, g) for g in exclude)]


def _strings(value: object) -> bool:
    return isinstance(value, list) and all(isinstance(item, str) for item in value)


def matches(path: str, glob: str) -> bool:
    """Whether a repository-relative *path* matches *glob*; `**` spans directories."""
    return PurePosixPath(path).full_match(glob)


def ownership(files: Iterable[str], features: Sequence[Feature], ignore: Sequence[str]) -> list[str]:
    """The errors of ownership: files no feature owns, and globs that match no file."""
    files = sorted(files)
    errors = [
        f"{path}: owned by no feature (add it to a feature's code in {REGISTRY}, or to ignore)"
        for path in files
        if not any(matches(path, g) for g in ignore) and not any(matches(path, g) for f in features for g in f.code)
    ]
    for feature in features:
        errors += [
            f"{REGISTRY}: {feature.id}: {glob!r} matches no tracked file"
            for glob in feature.code
            if not any(matches(path, glob) for path in files)
        ]
    errors += [f"{REGISTRY}: ignore {glob!r} matches no tracked file" for glob in ignore if not any(matches(p, glob) for p in files)]
    return errors


# --- specs ------------------------------------------------------------------------------------------------------------


def statements(spec: str, text: str) -> list[Statement]:
    """The top-level bullets of the `## Behaviour` section of *text*, with their citations.

    The section runs to the next `## ` heading; its `###` subsections are part of it. A spec with no such section is
    all statements (finance-tools' ADR-131 layout), so every top-level bullet in it counts. A bullet's continuation
    lines are indented; nested bullets belong to the bullet above them.
    """
    lines = text.splitlines()
    whole = not any(line.rstrip() == BEHAVIOUR for line in lines)
    found: list[tuple[int, list[str]]] = []
    inside, open_bullet = whole, False
    for number, line in enumerate(lines, start=1):
        if line.startswith("## "):
            inside = whole or line.rstrip() == BEHAVIOUR
            open_bullet = False
        elif inside and line.startswith("- "):
            found.append((number, [line[2:].strip()]))
            open_bullet = True
        elif inside and open_bullet and line.startswith("  ") and line.strip():
            found[-1][1].append(line.strip())
        else:
            open_bullet = False
    result = []
    for number, lines in found:
        joined = " ".join(lines)
        cites = tuple(f"{m.group(1)}::{m.group(2)}" for m in _CITATION.finditer(joined))
        result.append(Statement(spec, number, joined, cites))
    return result


def resolve(root: Path, citation: str) -> str | None:
    """Why *citation* does not name a test, or None when it does."""
    file, _, rest = citation.partition("::")
    names = rest.split("::")
    path = root / file
    if not path.is_file():
        return f"{file} does not exist"
    suffix = PurePosixPath(file).suffix
    source = path.read_text(encoding="utf-8")
    if suffix in _PYTHON:
        return resolve_python(source, names)
    if suffix in _JAVASCRIPT:
        return resolve_javascript(source, names)
    return f"no resolver for {suffix} files"


def resolve_python(source: str, names: Sequence[str]) -> str | None:
    """Why *names* (classes, then a `test_` function) is not a test in *source*, or None."""
    try:
        scope: list[ast.stmt] = ast.parse(source).body
    except SyntaxError as err:
        return f"does not parse ({err.msg})"
    names = [n.split("[", 1)[0] for n in names]  # a pytest parametrize suffix names a case of the same test
    found: ast.stmt | None = None
    for name in names:
        found = next((n for n in scope if _defines(n, name)), None)
        if found is None:
            return f"{name} not found"
        scope = found.body  # type: ignore[attr-defined]
    if not isinstance(found, ast.FunctionDef | ast.AsyncFunctionDef) or not names[-1].startswith("test"):
        return f"{names[-1]} is not a test function"
    return None


def _defines(node: ast.stmt, name: str) -> bool:
    return isinstance(node, ast.ClassDef | ast.FunctionDef | ast.AsyncFunctionDef) and node.name == name


# A call to describe/it/test (with modifiers such as `.skip`, `.each`, `.effect`) whose first argument is a string.
_JS_CALL = re.compile(r"""(?<![\w.$])(describe|suite|it|test)((?:\.\w+)*)\s*\(\s*(["'`])((?:\\.|(?!\3)[^\\\n])*)\3""")
GROUPS = {"describe", "suite"}


def resolve_javascript(source: str, names: Sequence[str]) -> str | None:
    """Why *names* (`describe` titles, then an `it`/`test` title) is not a test in *source*, or None.

    Nesting is checked: each title must be called inside the parentheses of the one before it. Titles are compared as
    written, so a title built at run time (`it.each`'s `%s`, a template with `${}`) does not resolve.
    """
    calls = [(kind, title, start, end) for kind, _, title, start, end in javascript_calls(source)]
    candidates = [(0, len(source))]
    for depth, name in enumerate(names):
        last = depth == len(names) - 1
        kinds = {"it", "test"} if last else GROUPS
        candidates = [
            (start, end)
            for kind, title, start, end in calls
            if kind in kinds and title == name and any(lo <= start < hi for lo, hi in candidates)
        ]
        if not candidates:
            what = "test" if last else "describe block"
            return f"no {what} titled {name!r}" + ("" if depth == 0 else f" inside {names[depth - 1]!r}")
    return None


def javascript_calls(source: str) -> list[tuple[str, str, str, int, int]]:
    """Each `describe`/`suite`/`it`/`test` call with a literal title: kind, modifiers (`.skip`), title, and the span
    from the call's name to its closing parenthesis. The index (scripts/index.py) lists tests from the same scan."""
    calls = []
    for match in _JS_CALL.finditer(source):
        end = _closing_paren(source, source.index("(", match.end(2)))
        calls.append((match.group(1), match.group(2), _unescape(match.group(4)), match.start(), end))
    return calls


def _unescape(title: str) -> str:
    return re.sub(r"\\(.)", r"\1", title)


def _closing_paren(source: str, start: int) -> int:
    """The index after the parenthesis that closes the one at *start*, skipping strings and comments."""
    depth, i, n = 0, start, len(source)
    while i < n:
        char = source[i]
        if char in "\"'`":
            i = _string_end(source, i)
            continue
        if source.startswith("//", i):
            i = source.find("\n", i)
            i = n if i < 0 else i
            continue
        if source.startswith("/*", i):
            i = source.find("*/", i)
            i = n if i < 0 else i + 2
            continue
        if char == "(":
            depth += 1
        elif char == ")":
            depth -= 1
            if depth == 0:
                return i + 1
        i += 1
    return n


def _string_end(source: str, start: int) -> int:
    quote, i = source[start], start + 1
    while i < len(source):
        if source[i] == "\\":
            i += 2
            continue
        if source[i] == quote:
            return i + 1
        if quote == "`" and source.startswith("${", i):
            i = _closing_brace(source, i + 1)
            continue
        i += 1
    return len(source)


def _closing_brace(source: str, start: int) -> int:
    depth, i = 0, start
    while i < len(source):
        if source[i] in "\"'`":
            i = _string_end(source, i)
            continue
        if source[i] == "{":
            depth += 1
        elif source[i] == "}":
            depth -= 1
            if depth == 0:
                return i + 1
        i += 1
    return len(source)


# --- the check --------------------------------------------------------------------------------------------------------


def check(root: Path, files: Iterable[str]) -> Result:
    """Check the registry at *root* against its tracked *files*."""
    result = Result()
    registry = root / REGISTRY
    if not registry.is_file():
        result.errors.append(f"{REGISTRY} does not exist")
        return result
    text = registry.read_text(encoding="utf-8")
    features, ignore, result.errors = load(text)
    if result.errors and not features:
        return result  # nothing to check against; every file would read as an orphan
    rules, wrong = policy(text)
    result.errors += wrong
    files = sorted(files)
    result.errors += ownership(files, features, ignore)
    result.errors += [f"{REGISTRY}: specs {glob!r} matches no tracked file" for glob in rules.specs
                      if not glob.startswith("!") and not any(matches(p, glob) for p in files)]
    checked: dict[str, list[Statement]] = {}
    for feature in features:
        summary = {"id": feature.id, "name": feature.name, "spec": feature.spec, "adrs": list(feature.adrs),
                   "first_cut": feature.first_cut,
                   "files": [p for p in files if any(matches(p, g) for g in feature.code)],
                   "statements": 0, "cited": 0}
        result.features.append(summary)
        result.errors += [f"{REGISTRY}: {feature.id}: adr {path} is not a file"
                          for path in feature.adrs if not (root / path).is_file()]
        if feature.spec is None:
            (result.first_cuts if feature.first_cut else result.without_spec).append(feature.id)
            continue
        if not (root / feature.spec).is_file():
            result.errors.append(f"{REGISTRY}: {feature.id}: spec {feature.spec} does not exist")
            continue
        if feature.spec not in checked:
            checked[feature.spec] = check_spec(root, feature.spec, result)
        found = checked[feature.spec]
        summary["statements"] = len(found)
        summary["cited"] = sum(1 for s in found if s.citations)
    for spec in spec_files(files, rules.specs):
        if spec not in checked:
            result.unlinked_specs.append(spec)
            checked[spec] = check_spec(root, spec, result)
    count = len(result.uncited)
    result.untested = {"count": count, "permitted": rules.untested}
    if count > rules.untested:
        result.errors.append(f"{count} statements marked {UNTESTED}, {REGISTRY} permits {rules.untested}: "
                             "cite a test for the new ones")
    elif count < rules.untested:
        result.errors.append(f"{count} statements marked {UNTESTED}, down from {rules.untested}: "
                             f"set untested = {count} in {REGISTRY}")
    return result


def check_spec(root: Path, spec: str, result: Result) -> list[Statement]:
    """Check one spec's statements into *result*, once however many features link it, and return them."""
    found = statements(spec, (root / spec).read_text(encoding="utf-8"))
    if not found:
        result.errors.append(f"{spec}: no statements (top-level bullets, under {BEHAVIOUR!r} if it has one)")
    for statement in found:
        for citation in statement.citations:
            if (why := resolve(root, citation)) is not None:
                result.errors.append(f"{statement.spec}:{statement.line}: {citation}: {why}")
        if statement.citations:
            continue
        if UNTESTED in statement.text:
            result.uncited.append({"spec": statement.spec, "line": statement.line, "text": statement.text})
        else:
            result.errors.append(f"{statement.spec}:{statement.line}: cites no test (add one, or mark it {UNTESTED})")
    return found


def tracked(root: Path) -> list[str]:
    out = subprocess.run(["git", "ls-files", "-z"], cwd=root, check=True, capture_output=True, text=True).stdout
    return [p for p in out.split("\0") if p]


def render(result: Result) -> str:
    lines = [f"error: {e}" for e in result.errors]
    for f in result.features:
        spec = (f"{f['cited']}/{f['statements']} statements cited" if f["spec"] else
                "first cut" if f["first_cut"] else "no spec")
        count = len(f["files"])
        lines.append(f"{f['id']}: {count} file{'' if count == 1 else 's'}, {spec}")
    lines += [f"note: {s['spec']}:{s['line']}: statement marked untested" for s in result.uncited]
    if result.unlinked_specs:
        lines.append(f"note: specs linked by no feature, checked through specs: {', '.join(result.unlinked_specs)}")
    lines.append(f"untested: {result.untested['count']} of {result.untested['permitted']} permitted")
    if result.without_spec:
        lines.append(f"note: features without a spec: {', '.join(result.without_spec)}")
    if result.first_cuts:
        lines.append(f"note: first cuts, specced as parts are split out: {', '.join(result.first_cuts)}")
    lines.append("FAIL" if result.errors else "OK")
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--json", action="store_true", help="print the result as JSON")
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parent.parent)
    args = parser.parse_args(argv)
    result = check(args.root, tracked(args.root))
    if args.json:
        print(json.dumps({"ok": not result.errors, "errors": result.errors, "features": result.features,
                          "without_spec": result.without_spec, "first_cuts": result.first_cuts,
                          "uncited": result.uncited, "unlinked_specs": result.unlinked_specs,
                          "untested": result.untested}, indent=2))
    else:
        print(render(result))
    return 1 if result.errors else 0


if __name__ == "__main__":
    sys.exit(main())
