#!/usr/bin/env python3
"""The release overview (docs/adr/0040-one-release-overview.md, spec docs/specs/release-overview.md).

    python3 scripts/overview.py --root . --repo jan-ru/cap-tools --tag 2026.12.18 --out overview [--no-pdf]

Reads a repository checked out at *root* and its curated `docs/overview.toml`, and writes one overview per audience
whose train the tag belongs to: `overview-<audience>.html`, printed to `overview-<audience>.pdf` by Playwright's
Chromium. The pages so far: Cover, In the system, Design and Decisions. What the repository uses and where it deploys
come from control-tower's own `dependencies.toml` and `sources.toml` (this checkout, the action's pinned commit) and
from the repository's own workflows and manifests; the decisions from its records, parsed as the index parses them
(ADR-0022). The C4 model's format is not decided yet (ADR-0040 part 7), so the design page says the model is not there.

A curation that breaks the schema, or a tag no audience's train matches, fails with every problem named, and nothing
is written. Standard library only, Python 3.14+, but for the print: Playwright is imported only to print.
"""

from __future__ import annotations

import argparse
import html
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
_PROJECT = {"name": (str, True), "summary": (str, True)}
_AUDIENCE = {"id": (str, True), "title": (str, True), "reader": (str, True), "train": (str, False),
             "intro": (str, False), "focus": (list, False)}
_THEME = {"title": (str, True), "adrs": (list, True)}
_TOP = {"project": dict, "audiences": list, "themes": list}
_AUDIENCE_ID = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")


@dataclass(frozen=True)
class Audience:
    id: str
    title: str
    reader: str
    train: str = ""  # what comes before YYYY.0M.0D in this train's tags: "" for the main train, "edu-" for another
    intro: str = ""
    focus: tuple[str, ...] = ()


@dataclass(frozen=True)
class Theme:
    title: str
    adrs: tuple[int, ...]  # record numbers: the leading digits of each record's file name


@dataclass(frozen=True)
class Curation:
    name: str
    summary: str
    audiences: tuple[Audience, ...]
    themes: tuple[Theme, ...] = field(default=())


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
        elif not isinstance(value[key], kind):
            errors.append(f"{where}: `{key}` must be {'text' if kind is str else 'a list'}")
        else:
            good[key] = value[key]
    return good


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
                                      tuple(a.get("focus", []))))
    raw_themes = doc.get("themes", [])
    if not isinstance(raw_themes, list):
        errors.append(f"{CURATION}: `themes` must be [[themes]] tables")
        raw_themes = []
    themes = []
    for n, raw in enumerate(raw_themes, 1):
        t = _table(f"[[themes]] {n}", raw, _THEME, errors)
        numbers = [record_number(str(a)) for a in t.get("adrs", [])]
        if None in numbers:
            errors.append(f"[[themes]] {n}: `adrs` must list record numbers, such as \"0012\"")
        elif "title" in t and "adrs" in t:
            themes.append(Theme(t["title"], tuple(n for n in numbers if n is not None)))
    if errors:
        return None, errors
    return Curation(project["name"], project["summary"], tuple(audiences), tuple(themes)), []


def audiences_for(cur: Curation, tag: str) -> list[Audience]:
    """The audiences whose train the tag belongs to: its prefix, then YYYY.0M.0D (finance-tools ADR-075 part 3)."""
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


def decisions(records: Sequence[dict], themes: Sequence[Theme]) -> list[tuple[str, list[dict]]]:
    """The Decisions page's groups, in order: each theme's accepted records, the other accepted ones, the proposed
    ones, and those no longer in force (superseded, rejected, deprecated). A group with no record is left out."""
    by_number: dict[int, dict] = {}
    for r in records:
        if (n := record_number(r["path"])) is not None:
            by_number.setdefault(n, r)
    accepted = [r for r in records if index.status_kind(r["status"]).lower() == "accepted"]
    themed: set[str] = set()
    groups: list[tuple[str, list[dict]]] = []
    for theme in themes:
        found = [by_number[n] for n in theme.adrs if n in by_number and by_number[n] in accepted]
        themed |= {r["path"] for r in found}
        groups.append((theme.title, found))
    other = [r for r in accepted if r["path"] not in themed]
    groups.append(("Other decisions in force" if themes else "Decisions in force", other))
    groups.append(("Proposed", [r for r in records if index.status_kind(r["status"]).lower() == "proposed"]))
    gone = {"superseded", "rejected", "deprecated"}
    groups.append(("No longer in force", [r for r in records if index.status_kind(r["status"]).lower() in gone]))
    return [(title, rs) for title, rs in groups if rs]


# --- the pages ------------------------------------------------------------------------------------------------------

e = html.escape


def inline(text: str) -> str:
    """Escaped text with Markdown's `code` spans, as record titles write them, shown as code."""
    return re.sub(r"`([^`]+)`", r"<code>\1</code>", e(text))


@dataclass(frozen=True)
class Release:
    repo: str
    tag: str
    date: str  # the tagged commit's date, YYYY-MM-DD
    commit: str


def cover(cur: Curation, audience: Audience, rel: Release) -> str:
    intro = f"<p class='intro'>{e(audience.intro)}</p>" if audience.intro else ""
    return (f"<section class='cover'><p class='repo'>{e(rel.repo)}</p><h1>{e(audience.title)}</h1>"
            f"<p class='reader'>{e(audience.reader)}</p><p class='summary'>{e(cur.summary)}</p>{intro}"
            f"<dl><dt>Release</dt><dd>{e(rel.tag)}</dd><dt>Date</dt><dd>{e(rel.date)}</dd>"
            f"<dt>Commit</dt><dd><code>{e(rel.commit[:12])}</code></dd></dl></section>")


def _edges(edges: Sequence[dep.Edge], other: Callable[[dep.Edge], str]) -> str:
    rows = "".join(f"<tr><td>{e(other(x))}</td><td>{e(x.kind)}</td><td>{e(x.detail)}</td></tr>" for x in edges)
    return f"<table><tr><th>Repository</th><th>How</th><th>Where it is stated</th></tr>{rows}</table>"


def in_the_system(sys_: System) -> str:
    parts = ["<section><h2>In the system</h2>"]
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


def design() -> str:
    return ("<section><h2>Design</h2><p class='absent'>The C4 model is not there yet: its format is left to a later "
            "decision (control-tower ADR-0040, part 7). This page shows the model's views once it is.</p></section>")


def decisions_page(groups: Sequence[tuple[str, list[dict]]]) -> str:
    parts = ["<section><h2>Decisions</h2>"]
    if not groups:
        parts.append("<p class='absent'>No decision records.</p>")
    for title, rs in groups:
        items = "".join(f"<li><span class='title'>{inline(r['title'] or r['path'])}</span>"
                        f"<span class='meta'>{e(r['status'])}{' · ' + e(r['date']) if r['date'] else ''}</span></li>"
                        for r in rs)
        parts.append(f"<h3>{e(title)}</h3><ul class='records'>{items}</ul>")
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
.absent { color: #59636e; font-style: italic; }
code { font-size: 9pt; }
"""


def document(cur: Curation, audience: Audience, rel: Release, sys_: System, groups: Sequence) -> str:
    """One audience's overview as one self-contained HTML page: no script, no font or style from elsewhere."""
    pages = [cover(cur, audience, rel), in_the_system(sys_), design(), decisions_page(groups)]
    return (f"<!DOCTYPE html><html lang='en'><head><meta charset='utf-8'><title>{e(audience.title)} {e(rel.tag)}"
            f"</title><style>{STYLE}</style></head><body>{''.join(pages)}</body></html>")


# --- printing and the run -------------------------------------------------------------------------------------------


def print_pdf(page: Path, pdf: Path, playwright: Callable | None = None) -> None:
    """Print the HTML file *page* to an A4 PDF with Chromium, backgrounds included."""
    if playwright is None:
        from playwright.sync_api import sync_playwright as playwright  # only the print needs it
    with playwright() as p:
        browser = p.chromium.launch()
        try:
            tab = browser.new_page()
            tab.goto(page.resolve().as_uri(), wait_until="load")
            tab.pdf(path=str(pdf), format="A4", print_background=True, prefer_css_page_size=True)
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


def build(root: Path, repo: str, tag: str, out: Path, pdf: bool = True,
          playwright: Callable | None = None, tower: Path = ROOT) -> tuple[list[Path], list[str]]:
    """Write each audience's overview for *tag* into *out*; the files written, or the errors and nothing written."""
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
    groups = decisions(index.records(root, paths), cur.themes)
    out.mkdir(parents=True, exist_ok=True)
    written = []
    for audience in chosen:
        page = out / f"overview-{audience.id}.html"
        page.write_text(document(cur, audience, rel, sys_, groups), encoding="utf-8")
        written.append(page)
        if pdf:
            print_pdf(page, page.with_suffix(".pdf"), playwright)
            written.append(page.with_suffix(".pdf"))
    return written, []


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", default=".", help="the repository, checked out")
    parser.add_argument("--repo", default=os.environ.get("GITHUB_REPOSITORY", ""), help="owner/name")
    parser.add_argument("--tag", default=os.environ.get("GITHUB_REF_NAME", ""), help="the release tag")
    parser.add_argument("--out", default="overview", help="the directory to write into")
    parser.add_argument("--no-pdf", action="store_true", help="write the HTML only")
    args = parser.parse_args(argv)
    if not args.repo or not args.tag:
        print("overview: --repo and --tag are needed (or GITHUB_REPOSITORY and GITHUB_REF_NAME)", file=sys.stderr)
        return 2
    written, errors = build(Path(args.root), args.repo, args.tag, Path(args.out), pdf=not args.no_pdf)
    for error in errors:
        print(f"overview: {error}", file=sys.stderr)
    for path in written:
        print(path.as_posix())
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
