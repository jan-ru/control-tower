#!/usr/bin/env python3
"""The release overview (docs/adr/0040-one-release-overview.md, spec docs/specs/release-overview.md).

    python3 scripts/overview.py --root . --repo jan-ru/cap-tools --tag 2026.12.18 --out overview [--no-pdf]

Reads a repository checked out at *root* and its curated `docs/overview.toml`, and writes one overview per audience
whose train the tag belongs to: `overview-<audience>.html`, printed to `overview-<audience>.pdf` by Playwright's
Chromium. The pages: Cover, In the system, Design, Decisions, Releases, Quality and security, Roadmap, and then the
repository's own pages (`--pages`). What the repository uses and where it deploys
come from control-tower's own `dependencies.toml` and `sources.toml` (this checkout, the action's pinned commit) and
from the repository's own workflows and manifests; the decisions from its records, parsed as the index parses them
(ADR-0022); the releases from its changelog; the measures from the release run's metrics.json and SBOM (`--metrics`,
`--sbom`); the roadmap from its open issues (through `gh api`, GH_TOKEN), its squash-merge history since the train's
previous tag, and the curation. The C4 model's format is not decided yet (ADR-0040 part 7), so the design page says the
model is not there, and there are no fiches.

A curation that breaks the schema, or a tag no audience's train matches, fails with every problem named, and nothing
is written. Standard library only, Python 3.14+, but for the print: Playwright is imported only to print.
"""

from __future__ import annotations

import argparse
import html
import json
import os
import re
import subprocess
import sys
import tomllib
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from pathlib import Path

import dependencies as dep
import index

ROOT = Path(__file__).resolve().parent.parent  # control-tower: its dependencies.toml and sources.toml
CURATION = "docs/overview.toml"
CALVER = r"\d{4}\.\d{2}\.\d{2}"

# --- the curated file -----------------------------------------------------------------------------------------------

# Each table's keys: name -> (type, required). Any other key is an error, so a misspelled key is named, not ignored.
_PROJECT = {"name": (str, True), "summary": (str, True), "releases_shown": (int, False)}
_AUDIENCE = {"id": (str, True), "title": (str, True), "reader": (str, True), "train": (str, False),
             "intro": (str, False), "focus": (list, False), "changelog": (str, False)}
_THEME = {"title": (str, True), "adrs": (list, True)}
_LANE = {"title": (str, True), "labels": (list, True)}
_LATER = {"title": (str, True), "text": (str, False), "lane": (str, False)}
_INTROS = {page: (str, False) for page in ("in_the_system", "design", "decisions", "releases", "quality", "roadmap")}
_HISTORY = {"date": (str, True), "text": (str, True)}
_TOP = {"project": dict, "audiences": list, "themes": list, "lanes": list, "later": list, "history": list,
        "intros": dict}
_KIND = {str: "text", list: "a list", int: "a whole number"}
_AUDIENCE_ID = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")


@dataclass(frozen=True)
class Audience:
    id: str
    title: str
    reader: str
    train: str = ""  # what comes before YYYY.0M.0D in this train's tags: "" for the main train, "edu-" for another
    intro: str = ""
    focus: tuple[str, ...] = ()
    changelog: str = "CHANGELOG.md"  # the changelog whose sections are this train's releases


@dataclass(frozen=True)
class Lane:
    title: str
    labels: tuple[str, ...]  # an open issue with any of these labels is in the lane; the first lane that has it wins


@dataclass(frozen=True)
class Theme:
    title: str
    adrs: tuple[int | str, ...]  # record numbers (the leading digits of a file name), or paths where a number is shared


@dataclass(frozen=True)
class Curation:
    name: str
    summary: str
    audiences: tuple[Audience, ...]
    themes: tuple[Theme, ...] = field(default=())
    lanes: tuple[Lane, ...] = field(default=())
    later: tuple[tuple[str, str, str], ...] = field(default=())  # (title, text, lane): the roadmap's *Later* items
    history: tuple[tuple[str, str], ...] = field(default=())  # (date, text): what came before the first release
    releases_shown: int = 5  # the tag's release and the ones before it, on the Releases page
    intros: dict[str, str] = field(default_factory=dict)  # a common page's opening paragraph, by page


def _table(where: str, value: object, keys: dict[str, tuple[type, bool]], errors: list[str]) -> dict:
    """The keys of one table that have the right type; every missing, unknown or mistyped key added to errors."""
    if not isinstance(value, dict):
        errors.append(f"{where} must be a table")
        return {}
    good = {}
    for key in value:
        if key not in keys:
            errors.append(f"{where} has an unknown key `{key}`")
    for key, (kind, required) in keys.items():
        if key not in value:
            if required:
                errors.append(f"{where} needs `{key}`")
        elif not isinstance(value[key], kind) or (kind is int and isinstance(value[key], bool)):
            errors.append(f"{where}: `{key}` must be {_KIND[kind]}")
        else:
            good[key] = value[key]
    return good


def _tables(doc: dict, key: str, keys: dict[str, tuple[type, bool]], errors: list[str]) -> list[dict]:
    """Each [[key]] table's good keys, in order; a [[key]] that is not a list of tables is an error."""
    raw = doc.get(key, [])
    if not isinstance(raw, list):
        errors.append(f"{CURATION}: `{key}` must be [[{key}]] tables")
        return []
    return [_table(f"[[{key}]] {n}", value, keys, errors) for n, value in enumerate(raw, 1)]


def curation(text: str) -> tuple[Curation | None, list[str]]:
    """The curation in docs/overview.toml's text, or None and every way it breaks the schema."""
    try:
        doc = tomllib.loads(text)
    except tomllib.TOMLDecodeError as e:
        return None, [f"{CURATION} is not valid TOML: {e}"]
    errors: list[str] = []
    for key in doc:
        if key not in _TOP:
            errors.append(f"{CURATION} has an unknown table `{key}`")
    if "project" not in doc:
        errors.append(f"{CURATION} needs a [project] table")
    project = _table("[project]", doc.get("project", {}), _PROJECT, errors)
    raw_audiences = doc.get("audiences", [])
    if not isinstance(raw_audiences, list) or not raw_audiences:
        errors.append(f"{CURATION} needs at least one [[audiences]]")
        raw_audiences = []
    audiences, seen = [], set()
    for n, raw in enumerate(raw_audiences, 1):
        a = _table(f"[[audiences]] {n}", raw, _AUDIENCE, errors)
        if "id" in a and not _AUDIENCE_ID.fullmatch(a["id"]):
            errors.append(f"[[audiences]] {n}: `id` must be lowercase words joined by hyphens")
        if "id" in a and a["id"] in seen:
            errors.append(f"[[audiences]] {n}: `id` {a['id']} is used twice")
        seen.add(a.get("id"))
        if not all(isinstance(s, str) for s in a.get("focus", [])):
            errors.append(f"[[audiences]] {n}: `focus` must list text")
        elif {"id", "title", "reader"} <= a.keys():
            audiences.append(Audience(a["id"], a["title"], a["reader"], a.get("train", ""), a.get("intro", ""),
                                      tuple(a.get("focus", [])), a.get("changelog", "CHANGELOG.md")))
    raw_themes = doc.get("themes", [])
    if not isinstance(raw_themes, list):
        errors.append(f"{CURATION}: `themes` must be [[themes]] tables")
        raw_themes = []
    themes = []
    for n, raw in enumerate(raw_themes, 1):
        t = _table(f"[[themes]] {n}", raw, _THEME, errors)
        entries = [_theme_entry(a) for a in t.get("adrs", [])]
        if None in entries:
            errors.append(f"[[themes]] {n}: `adrs` must list record numbers, such as \"0012\", or record paths, such "
                          f"as \"docs/adr/0012-calver.md\"")
        elif "title" in t and "adrs" in t:
            themes.append(Theme(t["title"], tuple(e for e in entries if e is not None)))
    lanes = []
    for n, lane in enumerate(_tables(doc, "lanes", _LANE, errors), 1):
        if not lane.get("labels") or not all(isinstance(x, str) for x in lane.get("labels", [])):
            errors.append(f"[[lanes]] {n}: `labels` must list at least one label")
        elif "title" in lane:
            lanes.append(Lane(lane["title"], tuple(lane["labels"])))
    later = []
    titles = {lane.title for lane in lanes}
    for n, t in enumerate(_tables(doc, "later", _LATER, errors), 1):
        if t.get("lane") and t["lane"] not in titles:
            errors.append(f"[[later]] {n}: `lane` {t['lane']} is no [[lanes]] title")
        elif "title" in t:
            later.append((t["title"], t.get("text", ""), t.get("lane", "")))
    intros = _table("[intros]", doc["intros"], _INTROS, errors) if "intros" in doc else {}
    history = [(h["date"], h["text"]) for h in _tables(doc, "history", _HISTORY, errors) if {"date", "text"} <= h.keys()]
    shown = project.get("releases_shown", 5)
    if shown < 1:
        errors.append("[project]: `releases_shown` must be 1 or more")
    if errors:
        return None, errors
    return Curation(project["name"], project["summary"], tuple(audiences), tuple(themes), tuple(lanes), tuple(later),
                    tuple(history), shown, intros), []


def audiences_for(cur: Curation, tag: str | None) -> list[Audience]:
    """The audiences whose train the tag belongs to: its prefix, then YYYY.0M.0D (finance-tools ADR-075 part 3).
    A preview (no tag) is for every audience."""
    if tag is None:
        return list(cur.audiences)
    return [a for a in cur.audiences if re.fullmatch(re.escape(a.train) + CALVER, tag)]


# --- what the pages read --------------------------------------------------------------------------------------------


def record_number(name: str) -> int | None:
    """A record's number: the leading digits of a file name or of what a theme lists, `ADR-` dropped."""
    found = re.match(r"(?:adr-?)?(\d+)", Path(name).name, re.IGNORECASE)
    return int(found.group(1)) if found else None


@dataclass(frozen=True)
class System:
    """The repository's place in the system: where it deploys, what it uses, and what is declared to use it."""
    deploys: tuple[dep.Deploy, ...]
    uses: tuple[dep.Edge, ...]
    used_by: tuple[dep.Edge, ...]


def system(repo: str, files: dict[str, str], tower: Path = ROOT) -> System:
    """In the system (ADR-0040 part 3), from control-tower's dependencies.toml and sources.toml at *tower*, and the
    edges the repository's own *files* state, read as scripts/dependencies.py reads them (ADR-0015, ADR-0039)."""
    config = tomllib.loads((tower / "dependencies.toml").read_text(encoding="utf-8"))
    repos = index.repositories(tower)
    known = {r.lower(): r for r in repos}
    owners = {r.split("/")[0].lower() for r in repos}
    me = repo.lower()
    deploys = [d for d in dep.deploys(config, {}) if d.repo.lower() == me]
    declared = dep.declared_edges(config)
    sources = [s["repo"] for s in tomllib.loads((tower / "sources.toml").read_text(encoding="utf-8"))["source"]]
    collected = dep.collected_edges(config["collector"], sources, set())
    uses = dep.found_edges(repo, files, known, owners) + [e for e in declared if e.source.lower() == me]
    used_by = [e for e in declared + collected if e.target.lower() == me]
    return System(tuple(deploys), tuple(uses), tuple(sorted(used_by, key=lambda e: (e.source.lower(), e.kind))))


def _theme_entry(entry: object) -> int | str | None:
    """A theme's entry: a record path (it has a `/`), or a record number."""
    if isinstance(entry, str) and "/" in entry:
        return entry.removesuffix(".md")
    return record_number(str(entry))


def _theme_records(records: Sequence[dict]) -> tuple[dict[int, list[dict]], dict[str, dict]]:
    """The records by number (a number two series share has several) and by path without `.md`."""
    by_number: dict[int, list[dict]] = {}
    for r in records:
        if (n := record_number(r["path"])) is not None:
            by_number.setdefault(n, []).append(r)
    return by_number, {r["path"].removesuffix(".md"): r for r in records}


def _resolve(entry: int | str, by_number: dict[int, list[dict]], by_path: dict[str, dict]) -> dict | None:
    if isinstance(entry, str):
        return by_path.get(entry)
    found = by_number.get(entry, [])
    return found[0] if len(found) == 1 else None


def theme_errors(records: Sequence[dict], themes: Sequence[Theme]) -> list[str]:
    """A theme entry that names no record by its path, or a number that several records share: the theme would
    otherwise show the wrong record, or none, and say nothing."""
    by_number, by_path = _theme_records(records)
    errors = []
    for theme in themes:
        for entry in theme.adrs:
            if isinstance(entry, str) and entry not in by_path:
                errors.append(f"theme {theme.title}: {entry} is no record")
            elif isinstance(entry, int) and len(found := by_number.get(entry, [])) > 1:
                paths = ", ".join(r["path"] for r in found)
                errors.append(f"theme {theme.title}: number {entry} is shared by {paths}; name the record by its path")
    return errors


def decisions(records: Sequence[dict], themes: Sequence[Theme]) -> list[tuple[str, list[dict]]]:
    """The Decisions page's groups, in order: each theme's accepted records, the other accepted ones, the proposed
    ones, and those no longer in force (superseded, rejected, deprecated). A group with no record is left out. A theme
    names a record by its number, or by its path where several records share the number (`theme_errors`)."""
    by_number, by_path = _theme_records(records)
    accepted = [r for r in records if index.status_kind(r["status"]).lower() == "accepted"]
    themed: set[str] = set()
    groups: list[tuple[str, list[dict]]] = []
    for theme in themes:
        found = [r for e in theme.adrs if (r := _resolve(e, by_number, by_path)) is not None and r in accepted]
        themed |= {r["path"] for r in found}
        groups.append((theme.title, found))
    other = [r for r in accepted if r["path"] not in themed]
    groups.append(("Other decisions in force" if themes else "Decisions in force", other))
    groups.append(("Proposed", [r for r in records if index.status_kind(r["status"]).lower() == "proposed"]))
    gone = {"superseded", "rejected", "deprecated"}
    groups.append(("No longer in force", [r for r in records if index.status_kind(r["status"]).lower() in gone]))
    return [(title, rs) for title, rs in groups if rs]


@dataclass(frozen=True)
class Section:
    """One release's section of a Keep a Changelog file."""
    version: str
    date: str
    body: tuple[str, ...]


_SECTION = re.compile(r"## \[([^\]]+)\](.*)")
_LINK_DEFINITION = re.compile(r"\[[^\]]+\]:\s")


def changelog(text: str) -> list[Section]:
    """The released sections of a changelog, newest first as written: each `## [version] — date` heading and its
    lines up to the next `## `. `[Unreleased]` and the link definitions at the foot are left out."""
    found: list[list] = []
    current: list | None = None
    for line in text.replace("\r\n", "\n").splitlines():
        if line.startswith("## "):
            head = _SECTION.fullmatch(line.rstrip())
            current = None
            if head and head.group(1).lower() != "unreleased":
                date = re.search(r"\d{4}-\d{2}-\d{2}", head.group(2))
                current = [head.group(1), date.group(0) if date else "", []]
                found.append(current)
        elif current is not None and not _LINK_DEFINITION.match(line):
            current[2].append(line)
    return [Section(v, d, tuple(body)) for v, d, body in found]


def releases(sections: Sequence[Section], tag: str | None, shown: int) -> list[Section] | None:
    """The tag's section and the ones before it, at most *shown*; None when the changelog has no section for the tag.
    A preview (no tag) shows the newest released sections."""
    if tag is None:
        return list(sections[:shown])
    for n, section in enumerate(sections):
        if section.version == tag:
            return list(sections[n:n + shown])
    return None


def _count(value: object) -> str | None:
    return None if value is None else f"{value:g}" if isinstance(value, float) else str(value)


def quality(doc: dict | None) -> list[tuple[str, str | None]]:
    """The Quality and security rows of a metrics.json (ADR-0003): (what, the figure); None where it was not measured,
    as ADR-0003 omits what was not measured. Lighthouse only when measured, as only a site measures it."""
    doc = doc or {}
    q, sec = doc.get("quality", {}), doc.get("security", {})
    tests = q.get("tests")
    tests_text = ", ".join(f"{tests[k]} {k}" for k in ("passed", "failed", "skipped") if k in tests) if tests else None
    coverage = q.get("coverage_pct")
    vulns = sec.get("vulnerabilities")
    vulns_text = None
    if vulns:
        levels = ", ".join(f"{vulns[k]} {k}" for k in ("critical", "high", "medium", "low") if k in vulns)
        vulns_text = f"{levels} ({vulns['scanner']})" if vulns.get("scanner") else levels
    card = sec.get("scorecard")
    rows = [("Tests", tests_text or None), ("Line coverage", None if coverage is None else f"{coverage:g} %"),
            ("Type errors", _count(q.get("type_errors"))), ("Lint errors", _count(q.get("lint_errors"))),
            ("Known vulnerabilities", vulns_text or None), ("Secrets found", _count(sec.get("secrets_found"))),
            ("OpenSSF Scorecard", None if not card else f"{card['score']:g} of 10 ({card.get('version', '')})".replace(" ()", ""))]
    lighthouse = doc.get("performance", {}).get("lighthouse")
    if lighthouse:
        rows.append(("Lighthouse", ", ".join(f"{k.replace('_', ' ')} {v:g}" for k, v in lighthouse.items())))
    return rows


def sbom(doc: dict | None) -> tuple[int, int, int] | None:
    """A CycloneDX SBOM's components, the distinct licences they state, and how many components state none; None
    without an SBOM."""
    if doc is None:
        return None
    components = doc.get("components", [])
    licences, without = set(), 0
    for c in components:
        names = {entry.get("expression") or entry.get("license", {}).get("id") or entry.get("license", {}).get("name")
                 for entry in c.get("licenses", [])} - {None, ""}
        licences |= names
        without += not names
    return len(components), len(licences), without


def _components(counted: tuple[int, int, int]) -> str:
    """The SBOM row: an SBOM that records no licence says so, instead of counting none."""
    components, licences, without = counted
    if components and without == components:
        return f"{components}; the SBOM records no licences"
    text = f"{components}, under {licences} {'licence' if licences == 1 else 'licences'}"
    return text + (f"; {without} record none" if without else "")


def open_issues(repo: str, api: Callable[..., bytes]) -> list[dict]:
    """The repository's open issues, pull requests left out, read a hundred at a time."""
    found: list[dict] = []
    for page in range(1, 21):
        batch = json.loads(api(f"repos/{repo}/issues?state=open&per_page=100&page={page}"))
        found += [i for i in batch if "pull_request" not in i]
        if len(batch) < 100:
            break
    return found


def in_lanes(issues: Sequence[dict], lanes: Sequence[Lane]) -> tuple[list[tuple[str, list[dict]]], int]:
    """Each lane's open issues, oldest number first, in the first lane whose labels an issue has; and how many open
    issues are in no lane."""
    placed: list[tuple[str, list[dict]]] = [(lane.title, []) for lane in lanes]
    outside = 0
    for issue in sorted(issues, key=lambda i: i["number"]):
        names = {label["name"] for label in issue.get("labels", [])}
        lane = next((n for n, lane in enumerate(lanes) if names & set(lane.labels)), None)
        if lane is None:
            outside += 1
        else:
            placed[lane][1].append(issue)
    return placed, outside


_MERGED = re.compile(r"(.*) \(#(\d+)\)")


def merged_since(root: Path, tag: str | None, train: str) -> tuple[str | None, list[tuple[int, str]]] | str:
    """The previous tag of the train, among the tags the checkout's commit contains, and the pull requests merged
    since, by their squash commits' `(#N)` subjects, newest first; or why they cannot be read (a shallow checkout has
    neither the tags nor the history). A preview (no tag) reads from the train's newest tag."""
    if _git(root, "rev-parse", "--is-shallow-repository").strip() == "true":
        return "the checkout is shallow: check out with fetch-depth: 0 to list what was merged since the last release"
    pattern = re.compile(re.escape(train) + CALVER)
    before = sorted(t for t in _git(root, "tag", "--list", "--merged", "HEAD").split()
                    if pattern.fullmatch(t) and (tag is None or t < tag))
    if not before:
        return None, []
    found = []
    for subject in _git(root, "log", "--format=%s", f"{before[-1]}..HEAD").splitlines():
        if (m := _MERGED.fullmatch(subject.strip())) is not None:
            found.append((int(m.group(2)), m.group(1)))
    return before[-1], found


def extra_pages(directory: Path | None) -> list[str]:
    """A repository's own pages (ADR-0040 part 6): each `*.html` in *directory*, by name, its body's content as is."""
    if directory is None or not directory.is_dir():
        return []
    pages = []
    for path in sorted(directory.glob("*.html")):
        text = path.read_text(encoding="utf-8")
        body = re.search(r"<body[^>]*>(.*)</body>", text, re.DOTALL | re.IGNORECASE)
        pages.append(f"<section class='extra'>{body.group(1) if body else text}</section>")
    return pages


# --- the pages ------------------------------------------------------------------------------------------------------

e = html.escape


def _intro(text: str) -> str:
    return f"<p class='intro'>{inline(text)}</p>" if text else ""


def inline(text: str) -> str:
    """Escaped text with Markdown's `code` spans shown as code, `**bold**` as bold, and a link as its text."""
    text = re.sub(r"`([^`]+)`", r"<code>\1</code>", e(text, quote=False))
    text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)
    return re.sub(r"\[([^\]]+)\]\([^)\s]+\)", r"\1", text)


def markdown(lines: Sequence[str]) -> str:
    """The little Markdown a changelog section uses: `###` headings, top-level `-` items with their indented
    continuation lines (a nested item joins its parent's text), and paragraphs."""
    parts: list[str] = []
    items: list[list[str]] = []
    para: list[str] = []

    def end_para() -> None:
        if para:
            parts.append(f"<p>{inline(' '.join(para))}</p>")
            para.clear()

    def end_list() -> None:
        if items:
            parts.append("<ul>" + "".join(f"<li>{inline(' '.join(i))}</li>" for i in items) + "</ul>")
            items.clear()

    for line in lines:
        text = line.strip()
        if not text:
            end_para()
        elif text.startswith("#"):
            end_para()
            end_list()
            parts.append(f"<h4>{inline(text.lstrip('#').strip())}</h4>")
        elif re.match(r"[-*] ", text) and not line[:1].isspace():
            end_para()
            items.append([text[2:]])
        elif items and line[:1].isspace():
            items[-1].append(text)
        else:
            end_list()
            para.append(text)
    end_para()
    end_list()
    return "".join(parts)


@dataclass(frozen=True)
class Release:
    repo: str
    tag: str | None  # None: a preview of the commit, not a release
    date: str  # the tagged commit's date, YYYY-MM-DD
    commit: str


def cover(cur: Curation, audience: Audience, rel: Release) -> str:
    intro = f"<p class='intro'>{e(audience.intro)}</p>" if audience.intro else ""
    return (f"<section class='cover'><p class='repo'>{e(rel.repo)}</p><h1>{e(audience.title)}</h1>"
            f"<p class='reader'>{e(audience.reader)}</p><p class='summary'>{e(cur.summary)}</p>{intro}"
            f"<dl><dt>Release</dt><dd>{e(rel.tag) if rel.tag else 'Preview, not a release'}</dd>"
            f"<dt>Date</dt><dd>{e(rel.date)}</dd>"
            f"<dt>Commit</dt><dd><code>{e(rel.commit[:12])}</code></dd></dl></section>")


def _edges(edges: Sequence[dep.Edge], other: Callable[[dep.Edge], str]) -> str:
    rows = "".join(f"<tr><td>{e(other(x))}</td><td>{e(x.kind)}</td><td>{e(x.detail)}</td></tr>" for x in edges)
    return f"<table><tr><th>Repository</th><th>How</th><th>Where it is stated</th></tr>{rows}</table>"


def in_the_system(sys_: System, intro: str = "") -> str:
    parts = ["<section><h2>In the system</h2>", _intro(intro)]
    if sys_.deploys:
        rows = "".join(f"<tr><td>{e(d.target)}</td><td>{e(d.detail)}</td><td><code>{e(d.workflow)}</code></td></tr>"
                       for d in sys_.deploys)
        parts.append(f"<h3>Where it deploys</h3><table><tr><th>Target</th><th>What</th><th>Workflow</th></tr>"
                     f"{rows}</table>")
    else:
        parts.append("<h3>Where it deploys</h3><p>It deploys nothing.</p>")
    parts.append("<h3>What it uses</h3>")
    parts.append(_edges(sys_.uses, lambda x: x.target) if sys_.uses else "<p>No other repository of the system.</p>")
    if sys_.used_by:
        parts.append("<h3>What uses it, as declared and collected</h3>")
        parts.append(_edges(sys_.used_by, lambda x: x.source))
    parts.append("</section>")
    return "".join(parts)


def design(intro: str = "") -> str:
    return (f"<section><h2>Design</h2>{_intro(intro)}<p class='absent'>The C4 model is not there yet: its format is left to a later "
            "decision (control-tower ADR-0040, part 7). This page shows the model's views once it is.</p></section>")


def decisions_page(groups: Sequence[tuple[str, list[dict]]], intro: str = "") -> str:
    parts = ["<section><h2>Decisions</h2>", _intro(intro)]
    if not groups:
        parts.append("<p class='absent'>No decision records.</p>")
    for title, rs in groups:
        items = "".join(f"<li><span class='title'>{inline(r['title'] or r['path'])}</span>"
                        f"<span class='meta'>{e(r['status'])}{' · ' + e(r['date']) if r['date'] else ''}</span></li>"
                        for r in rs)
        parts.append(f"<h3>{e(title)}</h3><ul class='records'>{items}</ul>")
    parts.append("</section>")
    return "".join(parts)


def releases_page(shown: list[Section] | None, tag: str | None, changelog_path: str,
                  history: Sequence[tuple[str, str]], exists: bool = True, intro: str = "") -> str:
    parts = ["<section><h2>Releases</h2>", _intro(intro)]
    if not exists:
        parts.append(f"<p class='absent'>There is no {e(changelog_path)}.</p>")
    elif shown is None:
        parts.append(f"<p class='absent'>{e(changelog_path)} has no section for {e(tag)}.</p>")
    else:
        for s in shown:
            date = f" <span class='meta'>{e(s.date)}</span>" if s.date else ""
            parts.append(f"<div class='release'><h3>{e(s.version)}{date}</h3>{markdown(s.body)}</div>")
    if history:
        items = "".join(f"<li><span class='title'>{inline(text)}</span><span class='meta'>{e(date)}</span></li>"
                        for date, text in history)
        parts.append(f"<h3>Before the first release</h3><ul class='records'>{items}</ul>")
    parts.append("</section>")
    return "".join(parts)


NOT_MEASURED = "<span class='absent'>not measured</span>"


def quality_page(doc: dict | None, components: tuple[int, int, int] | None, commit: str, intro: str = "") -> str:
    parts = ["<section><h2>Quality and security</h2>", _intro(intro)]
    if doc is None:
        parts.append("<p class='absent'>No metrics.json was given to the overview: nothing here was measured.</p>")
    elif doc.get("commit") and doc["commit"] != commit:
        parts.append(f"<p class='warn'>This metrics.json measures commit <code>{e(doc['commit'][:12])}</code>, not the "
                     f"release's <code>{e(commit[:12])}</code>.</p>")
    rows = "".join(f"<tr><td>{e(what)}</td><td>{e(value) if value is not None else NOT_MEASURED}</td></tr>"
                   for what, value in quality(doc))
    if components is not None:
        rows += f"<tr><td>Components in the SBOM</td><td>{e(_components(components))}</td></tr>"
    else:
        rows += f"<tr><td>Components in the SBOM</td><td>{NOT_MEASURED}</td></tr>"
    parts.append(f"<table><tr><th>Measure</th><th>At this release</th></tr>{rows}</table>")
    gates = (doc or {}).get("gates", [])
    if gates:
        items = "".join(f"<tr><td>{e(g['name'])}</td><td>{'passed' if g['passed'] else 'failed'}</td></tr>" for g in gates)
        parts.append(f"<h3>Gates</h3><table><tr><th>Gate</th><th>On this commit</th></tr>{items}</table>")
    packages = (doc or {}).get("packages", [])
    if packages:
        items = ""
        for pkg in packages:
            q = pkg.get("quality", {})
            tests = q.get("tests")
            t = ", ".join(f"{tests[k]} {k}" for k in ("passed", "failed", "skipped") if k in tests) if tests else None
            cov = q.get("coverage_pct")
            items += (f"<tr><td>{e(pkg['name'])}</td><td>{e(t) if t else NOT_MEASURED}</td>"
                      f"<td>{f'{cov:g} %' if cov is not None else NOT_MEASURED}</td></tr>")
        parts.append(f"<h3>Packages</h3><table><tr><th>Package</th><th>Tests</th><th>Line coverage</th></tr>{items}"
                     "</table>")
    parts.append("</section>")
    return "".join(parts)


def _later(items: Sequence[tuple[str, str, str]]) -> str:
    return "".join(f"<li><span class='title'>{inline(t)}</span>"
                   f"{f'<span class=meta>{inline(x)}</span>' if x else ''}</li>" for t, x, _ in items)


def roadmap_page(lanes: tuple[list[tuple[str, list[dict]]], int] | str, merged: tuple | str,
                 later: Sequence[tuple[str, str, str]], intro: str = "") -> str:
    parts = ["<section><h2>Roadmap</h2>", _intro(intro)]
    placed_later = set()
    if isinstance(merged, str):
        parts.append(f"<h3>Merged since the last release</h3><p class='absent'>Not read: {e(merged)}.</p>")
    else:
        previous, prs = merged
        if previous is None:
            parts.append("<h3>Merged since the last release</h3><p>This is the train's first release.</p>")
        else:
            items = "".join(f"<li>#{n} {inline(title)}</li>" for n, title in prs) or "<li>Nothing.</li>"
            parts.append(f"<h3>Merged since {e(previous)}</h3><ul>{items}</ul>")
    if isinstance(lanes, str):
        parts.append(f"<h3>Open issues</h3><p class='absent'>Not read: {e(lanes)}.</p>")
    else:
        placed, outside = lanes
        for title, issues in placed:
            items = "".join(f"<li>#{i['number']} {inline(i['title'])}</li>" for i in issues) or "<li>None open.</li>"
            parts.append(f"<h3>{e(title)}</h3><ul>{items}</ul>")
            mine = [item for item in later if item[2] == title]
            if mine:
                placed_later.add(title)
                parts.append(f"<h4>Later</h4><ul class='records'>{_later(mine)}</ul>")
        word = "issue" if outside == 1 else "issues"
        if placed:
            parts.append(f"<p class='meta'>{outside} other open {word}, in no lane.</p>")
        else:
            parts.append(f"<h3>Open issues</h3><p>{outside} open {word}.</p>")
    rest = [item for item in later if item[2] not in placed_later]  # no lane, or its lane was not drawn
    if rest:
        parts.append(f"<h3>Later</h3><ul class='records'>{_later(rest)}</ul>")
    parts.append("</section>")
    return "".join(parts)


STYLE = """
@page { size: A4; margin: 18mm 16mm; }
body { font: 10.5pt/1.45 system-ui, -apple-system, "Segoe UI", Roboto, sans-serif; color: #1f2328; margin: 0; }
section { break-after: page; }
section:last-child { break-after: auto; }
h1 { font-size: 26pt; margin: 4mm 0; } h2 { font-size: 17pt; border-bottom: 1px solid #d0d7de; padding-bottom: 2mm; }
h3 { font-size: 12pt; margin-top: 6mm; }
.cover { padding-top: 50mm; } .cover .repo { color: #59636e; letter-spacing: .04em; }
.cover .reader { font-size: 12pt; color: #59636e; } .cover dl { display: grid; grid-template-columns: 30mm auto; }
.cover dt { color: #59636e; } .cover dd { margin: 0; }
table { border-collapse: collapse; width: 100%; } th, td { text-align: left; padding: 1.5mm 2mm; vertical-align: top; }
th { border-bottom: 1px solid #1f2328; } td { border-bottom: 1px solid #d0d7de; }
ul.records { list-style: none; padding: 0; }
ul.records li { padding: 1mm 0; border-bottom: 1px solid #eaeef2; break-inside: avoid; }
ul.records .meta { display: block; color: #59636e; font-size: 9pt; }
.absent { color: #59636e; font-style: italic; } .warn { color: #9a6700; } .intro { margin-bottom: 4mm; }
.meta { color: #59636e; font-size: 9pt; } h4 { font-size: 10.5pt; margin: 3mm 0 1mm; }
.release { break-inside: avoid-page; } li { break-inside: avoid; }
code { font-size: 9pt; }
"""


def document(cur: Curation, audience: Audience, rel: Release, sys_: System, groups: Sequence,
             later_pages: Sequence[str] = ()) -> str:
    """One audience's overview as one self-contained HTML page: the common pages in ADR-0040's order, then the
    repository's own. No script, and no font or style from elsewhere but what a repository's own page brings."""
    i = cur.intros
    pages = [cover(cur, audience, rel), in_the_system(sys_, i.get("in_the_system", "")), design(i.get("design", "")),
             decisions_page(groups, i.get("decisions", "")), *later_pages]
    return (f"<!DOCTYPE html><html lang='en'><head><meta charset='utf-8'><title>{e(audience.title)} "
            f"{e(rel.tag or 'preview')}"
            f"</title><style>{STYLE}</style></head><body>{''.join(pages)}</body></html>")


# --- printing and the run -------------------------------------------------------------------------------------------


def footer(text: str) -> str:
    """The footer Chromium prints on every page: *text* on the left, the page and the page count on the right."""
    return ("<div style='font: 8pt system-ui, sans-serif; color: #59636e; width: 100%; margin: 0 16mm; display: flex; "
            f"justify-content: space-between'><span>{e(text)}</span><span><span class='pageNumber'></span> / "
            "<span class='totalPages'></span></span></div>")


def print_pdf(page: Path, pdf: Path, playwright: Callable | None = None, foot: str = "") -> None:
    """Print the HTML file *page* to an A4 PDF with Chromium, backgrounds included, with the footer of *foot*."""
    if playwright is None:
        from playwright.sync_api import sync_playwright as playwright  # only the print needs it
    with playwright() as p:
        browser = p.chromium.launch()
        try:
            tab = browser.new_page()
            tab.goto(page.resolve().as_uri(), wait_until="load")
            tab.pdf(path=str(pdf), format="A4", print_background=True, prefer_css_page_size=True,
                    display_header_footer=True, header_template="<span></span>", footer_template=footer(foot))
        finally:
            browser.close()


def _git(root: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True, text=True).stdout


def read_files(root: Path, paths: Sequence[str]) -> dict[str, str]:
    """The tracked files that state edges (workflows, actions, manifests), by path."""
    found = {}
    for path in paths:
        if dep.parser_for(path) is not None:
            try:
                found[path] = (root / path).read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError):
                continue
    return found


@dataclass(frozen=True)
class Given:
    """What the release job hands the overview besides the checkout: each optional."""
    metrics: Path | None = None  # the release run's metrics.json
    sbom: Path | None = None  # its sbom.cdx.json
    pages: Path | None = None  # a directory of the repository's own pages, *.html
    api: Callable[..., bytes] | None = None  # `gh api`, for the open issues; None: they are not read


def _json(path: Path | None, what: str, errors: list[str]) -> dict | None:
    if path is None:
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        errors.append(f"the {what} given, {path.as_posix()}, cannot be read: {error}")
        return None


def build(root: Path, repo: str, tag: str | None, out: Path, pdf: bool = True,
          playwright: Callable | None = None, tower: Path = ROOT, given: Given = Given()) -> tuple[list[Path], list[str]]:
    """Write each audience's overview for *tag* into *out*; the files written, or the errors and nothing written. A
    *tag* of None is a preview of the checked-out commit, for every audience, as a pull request shows it."""
    path = root / CURATION
    if not path.is_file():
        return [], [f"{CURATION} is missing: the overview needs it (control-tower ADR-0040 part 4)"]
    cur, errors = curation(path.read_text(encoding="utf-8"))
    if cur is None:
        return [], errors
    chosen = audiences_for(cur, tag)
    if not chosen:
        trains = ", ".join(f"{a.id}: {a.train or ''}YYYY.0M.0D" for a in cur.audiences)
        return [], [f"no audience's train matches the tag {tag} ({trains})"]
    paths = [p for p in _git(root, "ls-files", "-z").split("\0") if p]
    rel = Release(repo, tag, _git(root, "log", "-1", "--format=%cs", "HEAD").strip(),
                  _git(root, "rev-parse", "HEAD").strip())
    sys_ = system(repo, read_files(root, paths), tower)
    records = index.records(root, paths)
    groups = decisions(records, cur.themes)
    errors = theme_errors(records, cur.themes)
    metrics, bom = _json(given.metrics, "metrics.json", errors), _json(given.sbom, "SBOM", errors)
    if given.pages is not None and not given.pages.is_dir():
        errors.append(f"the pages directory given, {given.pages.as_posix()}, is not a directory")
    if errors:
        return [], errors
    lanes: tuple | str = "no GitHub API was given"
    if given.api is not None:
        try:
            lanes = in_lanes(open_issues(repo, given.api), cur.lanes)
        except Exception as error:  # the page says so; the release is not refused for its roadmap
            lanes = f"the open issues could not be read ({type(error).__name__})"
            print(f"overview: {lanes}", file=sys.stderr)
    own = extra_pages(given.pages)
    out.mkdir(parents=True, exist_ok=True)
    written = []
    for audience in chosen:
        log = root / audience.changelog
        sections = changelog(log.read_text(encoding="utf-8")) if log.is_file() else []
        i = cur.intros
        later_pages = [releases_page(releases(sections, tag, cur.releases_shown), tag, audience.changelog, cur.history,
                                     log.is_file(), i.get("releases", "")),
                       quality_page(metrics, sbom(bom), rel.commit, i.get("quality", "")),
                       roadmap_page(lanes, merged_since(root, tag, audience.train), cur.later, i.get("roadmap", "")),
                       *own]
        page = out / f"overview-{audience.id}.html"
        page.write_text(document(cur, audience, rel, sys_, groups, later_pages), encoding="utf-8")
        written.append(page)
        if pdf:
            print_pdf(page, page.with_suffix(".pdf"), playwright,
                      f"{cur.name} · {tag or 'preview of ' + rel.commit[:12]} · {audience.title}")
            written.append(page.with_suffix(".pdf"))
    return written, []


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", default=".", help="the repository, checked out")
    parser.add_argument("--repo", default=os.environ.get("GITHUB_REPOSITORY", ""), help="owner/name")
    parser.add_argument("--tag", default=os.environ.get("GITHUB_REF_NAME", ""), help="the release tag")
    parser.add_argument("--out", default="overview", help="the directory to write into")
    parser.add_argument("--no-pdf", action="store_true", help="write the HTML only")
    parser.add_argument("--metrics", type=Path, help="the release run's metrics.json")
    parser.add_argument("--sbom", type=Path, help="the release run's sbom.cdx.json")
    parser.add_argument("--pages", type=Path, help="a directory of the repository's own pages")
    parser.add_argument("--no-issues", action="store_true", help="do not read the open issues through gh")
    parser.add_argument("--preview", action="store_true", help="a preview of the commit, not a release: no tag")
    args = parser.parse_args(argv)
    if not args.repo or not (args.tag or args.preview):
        print("overview: --repo and --tag (or --preview) are needed (or GITHUB_REPOSITORY and GITHUB_REF_NAME)",
              file=sys.stderr)
        return 2
    from collect import gh  # gh api, with GH_TOKEN
    given = Given(args.metrics, args.sbom, args.pages, None if args.no_issues else gh)
    tag = None if args.preview else args.tag
    written, errors = build(Path(args.root), args.repo, tag, Path(args.out), pdf=not args.no_pdf, given=given)
    for error in errors:
        print(f"overview: {error}", file=sys.stderr)
    for path in written:
        print(path.as_posix())
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
