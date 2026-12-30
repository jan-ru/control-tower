#!/usr/bin/env python3
"""Render the third-party dependencies into DEPENDENCIES.md (docs/adr/0037-direct-dependencies-from-the-sboms-graph.md).

    python3 scripts/third_party.py [HISTORY]  # reads HISTORY/<owner>/<repo>/components.json and sources.toml,
                                              # writes HISTORY/DEPENDENCIES.md

It reads only what the collector stored and fetches nothing. Three sections: the direct dependencies of each artifact
with their footprint, the version drift of direct dependencies across artifacts and the packages at several versions
inside one artifact, and the component totals per release. Shown, never flagged.
"""

from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import sources as sources_toml
from components import split_purl

ROOT = Path(__file__).resolve().parent.parent
OUTPUT = "DEPENDENCIES.md"
NOT_MEASURED = "_not measured_"


def _cell(value: object) -> str:
    return str(value).replace("|", "\\|")


def _row(cells: list[str]) -> str:
    """A table row; an empty cell is written `| |`."""
    return "|" + "|".join(f" {c} " if c else " " for c in cells) + "|"


def _stored(history: Path, sources: list[dict]) -> list[tuple[str, dict]]:
    """(repo, components.json) in the order of sources.toml, for each repository that has one."""
    found = []
    for repo in dict.fromkeys(s["repo"] for s in sources):
        path = history / repo / "components.json"
        if path.exists():
            found.append((repo, json.loads(path.read_text(encoding="utf-8"))))
    return found


def _label(repo: str, artifact: str | None) -> str:
    return repo.split("/")[1] + (f" · {artifact}" if artifact else "")


def _direct(releases: list[tuple[str, dict]]) -> list[str]:
    out = ["## Direct dependencies", ""]
    for label, r in releases:
        out += [f"### {label} @ {r['tag']}", ""]
        totals = r["totals"]
        if not r.get("graph"):
            out += [f"No dependency graph in its SBOM: {totals['all']} components in all.", ""]
            continue
        out += [f"{totals['direct']} direct, {totals['transitive']} transitive, {totals['all']} in all.", "",
                "| Package | Version | Ecosystem | Scope | Footprint |", "|---|---|---|---|---|"]
        out += [f"| {_cell(d['name'])} | {_cell(d['version'])} | {d['ecosystem']} | {d['scope']} | {d['footprint']} |"
                for d in r["direct"]]
        out.append("")
    return out


def _drift(releases: list[tuple[str, dict]]) -> list[str]:
    out = ["## Version drift", ""]
    with_graph = [(label, r) for label, r in releases if r.get("graph")]
    used: dict[tuple[str, str], dict[str, str]] = {}
    for label, r in with_graph:
        for d in r["direct"]:
            used.setdefault((d["name"], d["ecosystem"]), {})[label] = d["version"]
    shared = [(key, versions) for key, versions in used.items() if len(versions) >= 2]
    if shared:
        labels = [label for label, _ in with_graph]
        out += ["| | Package | " + " | ".join(labels) + " |", "|---|---|" + "---|" * len(labels)]
        rows = sorted(shared, key=lambda kv: (len(set(kv[1].values())) == 1, kv[0][0].lower()))
        for (name, ecosystem), versions in rows:
            mark = "⚠" if len(set(versions.values())) > 1 else ""
            out.append(_row([mark, f"{_cell(name)} ({ecosystem})", *(_cell(versions.get(label, "")) for label in labels)]))
    else:
        out.append("No direct dependency is shared by two artifacts.")
    out += ["", "### Several versions in one artifact", ""]
    lines = []
    for label, r in releases:
        versions: dict[tuple[str, str], list[str]] = {}
        for purl in r["components"]:
            ecosystem, name, version = split_purl(purl)
            versions.setdefault((name, ecosystem), []).append(version)
        several = sorted(((k, v) for k, v in versions.items() if len(set(v)) > 1), key=lambda kv: kv[0][0].lower())
        if several:
            lines.append(f"- **{label}**: " + "; ".join(f"{_cell(n)} ({e}) {', '.join(sorted(set(v)))}" for (n, e), v in several))
    return [*out, *(lines or ["None."]), ""]


def _totals(stored: list[tuple[str, dict]]) -> list[str]:
    out = ["## Totals", ""]
    for repo, doc in stored:
        artifacts = list(dict.fromkeys(t.get("artifact") for t in doc.get("totals", [])))
        for artifact in artifacts:
            out += [f"### {_label(repo, artifact)}", "", "| Tag | Published | Direct | Transitive | All |", "|---|---|---|---|---|"]
            for t in doc["totals"]:
                if t.get("artifact") == artifact:
                    out.append(f"| {t['tag']} | {t['published_at'][:10]} | {t.get('direct', NOT_MEASURED)} | "
                               f"{t.get('transitive', NOT_MEASURED)} | {t['all']} |")
            out.append("")
    return out


def render(history: Path, sources: list[dict], now: datetime) -> str:
    stored = _stored(history, sources)
    apart = {s["repo"] for s in sources if s.get("development_apart")}
    left_out = ", ".join(_label(repo, None) for repo, _ in stored if repo in apart)
    tools = f"Development tools are left out for {left_out} (docs/adr/0049-development-tools-apart.md). " if left_out else ""
    out = ["# Third-party dependencies", "", f"Generated {now:%Y-%m-%d %H:%M} UTC", "",
           "<sub>Read from each latest release's `sbom.cdx.json` and its dependency graph "
           "(docs/adr/0037-direct-dependencies-from-the-sboms-graph.md). Footprint: the components a direct dependency "
           "alone brings in, itself included, which leave the artifact with it. "
           "A footprint of 0 means another direct dependency also brings it in. "
           f"{tools}"
           "This page is shown, never flagged: drift and size are input for decisions, not failures.</sub>", ""]
    releases = [(_label(repo, r.get("artifact")), r) for repo, doc in stored for r in doc.get("releases", [])]
    if not stored:
        return "\n".join([*out, "Nothing stored yet: no release carries an SBOM."]) + "\n"
    out += _direct(releases) + _drift(releases) + _totals(stored)
    return "\n".join(out).rstrip("\n") + "\n"


def main() -> int:
    history = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else ROOT / "history"
    config = sources_toml.load(ROOT)
    history.mkdir(parents=True, exist_ok=True)
    (history / OUTPUT).write_text(render(history, config["source"], datetime.now(timezone.utc)), encoding="utf-8")
    print(f"Wrote {history / OUTPUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
