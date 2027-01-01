"""sources.toml, read and checked in one place (#182).

Every script that reads sources.toml reads it through `load`, which refuses the file, naming every problem at once,
when it holds a key or setting this code does not know, misses one it needs, or holds a value of the wrong type. A
misspelt key (`wacth`) is an error rather than a setting that silently does nothing. The keys are the ones sources.toml's
header and docs/specs/collector.md describe.
"""

from __future__ import annotations

import re
import tomllib
from pathlib import Path

SETTINGS = ("release_overdue_days", "advisory_grace_days", "dora_window_days", "fix_release_days")  # whole days
# Keys of every source; all after `kind` are optional.
COMMON = ("repo", "kind", "id", "default_branch", "watch", "probe", "development_apart", "not_applicable")
KINDS = {"release": {"required": (), "optional": ("releases",)},  # what a source can be, with its own keys
         "artifact": {"required": ("name", "branch"), "optional": ()}}
REPO = re.compile(r"^[\w.-]+/[\w.-]+$")
# The figures that every repository is expected to measure; report-app/src/figures.ts has the same names.
FIGURES = ("tests", "coverage", "type_errors", "lint_errors", "secrets", "scorecard")


class SourcesError(ValueError):
    """sources.toml is not as this code reads it; `problems` names each thing wrong."""

    def __init__(self, problems: list[str]):
        self.problems = problems
        super().__init__("\n".join(f"sources.toml: {p}" for p in problems))


def _whole(value) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value > 0


def _text(value) -> bool:
    return isinstance(value, str) and value != ""


def _not_applicable_problems(repo: str, value: object) -> list[str]:
    if not isinstance(value, dict) or not value:
        return [f"{repo}: not_applicable is not a table of figures with reasons"]
    return [f"{repo}: not_applicable: unknown figure {name!r}" if name not in FIGURES
            else f"{repo}: not_applicable: no reason for {name}"
            for name, reason in value.items()
            if name not in FIGURES or not isinstance(reason, str) or not reason.strip()]


def _source_problems(index: int, source: dict) -> list[str]:
    repo = source.get("repo")
    if not isinstance(repo, str):
        return [f"source {index}: no repo"]
    if not REPO.match(repo):
        return [f"{repo}: repo is not owner/name"]
    kind = source.get("kind")
    if kind not in KINDS:
        return [f"{repo}: unknown kind {kind!r}"]
    out = []
    own = KINDS[kind]["required"] + KINDS[kind]["optional"]
    other = {k for name, keys in KINDS.items() if name != kind for k in keys["required"] + keys["optional"]}
    for key in source:
        if key in other:
            out.append(f"{repo}: {key!r} is not a key of {'an' if kind[0] in 'aeiou' else 'a'} {kind} source")
        elif key not in COMMON and key not in own:
            out.append(f"{repo}: unknown key {key!r}")
    out += [f"{repo}: no {key}" for key in KINDS[kind]["required"] if key not in source]
    out += [f"{repo}: {key} is not text" for key in own if key in source and key != "releases"
            and not isinstance(source[key], str)]
    if "releases" in source and not _whole(source["releases"]):
        out.append(f"{repo}: releases is not a whole number above 0")
    if "id" in source and not _whole(source["id"]):
        out.append(f"{repo}: id is not a whole number above 0")
    if "default_branch" in source and not _text(source["default_branch"]):
        out.append(f"{repo}: default_branch is not text")
    watch = source.get("watch", [])
    if not isinstance(watch, list) or not all(isinstance(w, str) and w for w in watch):
        out.append(f"{repo}: watch is not a list of workflow files")
    for key in ("probe", "development_apart"):
        if key in source and not isinstance(source[key], bool):
            out.append(f"{repo}: {key} is not true or false")
    if "not_applicable" in source:
        out += _not_applicable_problems(repo, source["not_applicable"])
    return out


def _disagreements(listed: list[dict]) -> list[str]:
    """What the sources say differently about one repository, and an id that two repositories share. A value of the
    wrong type is left out: it is named already. Leaving out not_applicable says that every figure applies."""
    out, values, owners, applies = [], {}, {}, {}
    for source in listed:
        repo = source.get("repo")
        if not _text(repo):
            continue
        for key, valid in (("id", _whole), ("default_branch", _text)):
            if valid(source.get(key)) and values.setdefault((repo, key), source[key]) != source[key]:
                out.append(f"{repo}: its sources differ in {key}")
        if _whole(source.get("id")) and (first := owners.setdefault(source["id"], repo)) != repo:
            out.append(f"{repo}: id {source['id']} is {first}'s")
        value = source.get("not_applicable")
        if "not_applicable" not in source or not _not_applicable_problems(repo, value):
            applies.setdefault(repo, []).append(value)
    out += [f"{repo}: its sources differ in not_applicable" for repo, given in applies.items()
            if any(value != given[0] for value in given)]
    return out


def parse(text: str) -> dict:
    """sources.toml's text, as tomllib reads it, once it is checked."""
    try:
        config = tomllib.loads(text)
    except tomllib.TOMLDecodeError as error:
        raise SourcesError([f"not TOML: {error}"]) from error
    out = []
    for key, value in config.items():
        if key == "source":
            continue
        if key not in SETTINGS:
            out.append(f"unknown setting {key!r}")
        elif not _whole(value):
            out.append(f"{key} is not a whole number above 0")
    listed = config.get("source")
    if not isinstance(listed, list) or not listed:
        out.append("no [[source]]")
        listed = []
    for index, source in enumerate(listed, 1):  # one repository may be several sources, run in their order
        out += _source_problems(index, source)
    out += _disagreements(listed)
    if out:
        raise SourcesError(out)
    return config


def load(root: Path) -> dict:
    """The checked sources.toml under *root*; a SourcesError names what is wrong with it."""
    return parse((root / "sources.toml").read_text(encoding="utf-8"))


def repos(config: dict) -> list[str]:
    """The repositories of the sources, in the order of sources.toml."""
    return [s["repo"] for s in config["source"]]
