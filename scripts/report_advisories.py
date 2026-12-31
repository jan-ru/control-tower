"""Current advisories in REPORT.md (docs/specs/advisory-checks.md): advisories.json read per latest release, the
counts, the table and their lines under Needs attention. Split from report.py (#186).
"""

from __future__ import annotations

import json
import urllib.parse
from datetime import datetime
from pathlib import Path

from flags import Flag, Part, Value
from report_text import NM, SEVERITIES, cell, days_text, frozen_text, num, osv_cell
from timestamps import instant


def advisories_short(security: dict) -> str:
    v = security.get("vulnerabilities")
    if v is None:
        return NM
    mark = "🔴" if v["critical"] else "🟠" if v["high"] else "✅"
    return f"{mark} {v['critical']} critical, {v['high']} high <sub>{cell(v['scanner'])}</sub>"


def advisories_long(security: dict) -> str:
    v = security.get("vulnerabilities")
    if v is None:
        return NM
    parts = [f"{v[s]} {s}" if s in v else f"{s} {NM}" for s in ("critical", "high", "medium", "low")]
    return " · ".join(parts) + f" <sub>{cell(v['scanner'])}</sub>"


Current = dict  # an entry of advisories.json, carrying its repo and the time it was checked


def read_advisories(history: Path, listed: list[str]) -> tuple[dict[tuple[str, str | None], Current], list[dict]]:
    """((repo, artifact) -> its current advisories, the releases without an SBOM), from each advisories.json stored."""
    current, without_sbom = {}, []
    for repo in listed:
        path = history / repo / "advisories.json"
        if not path.exists():
            continue
        data = json.loads(path.read_text(encoding="utf-8"))
        for e in data["releases"]:
            current[(repo, e.get("artifact"))] = {"repo": repo, "checked_at": data["checked_at"], **e}
        without_sbom += [{"repo": repo, **m} for m in data.get("missing_sbom", [])]
    return current, without_sbom


TOOLS = "🔧 development tools: "  # docs/adr/0049-development-tools-apart.md


def tools_short(c: Current) -> str:
    """The development tools' part of the short cell; nothing for a source that does not count them apart."""
    if "development" not in c:
        return ""
    if c["development"] is None:
        return f" · {TOOLS}{NM}"
    n = c["development"]["counts"]
    critical = f"{n['critical']} critical, " if n["critical"] else ""
    excused = f", {n['not_affected']} not affected" if n.get("not_affected") else ""
    return f" · {TOOLS}{critical}{n['high']} high{excused}"


def counts_long(counts: dict) -> str:
    text = " · ".join(f"{counts[s]} {s}" for s in SEVERITIES)
    return text + (f" · {counts['not_affected']} not affected" if counts.get("not_affected") else "")


def tools_long(c: Current) -> str:
    if "development" not in c:
        return ""
    return f"<br>{TOOLS}{counts_long(c['development']['counts']) if c['development'] else NM}"


def current_short(c: Current, now: datetime) -> str:
    frozen = frozen_text(instant(c["checked_at"]), now)
    if "error" in c:
        return f"❌ SBOM of {cell(c['tag'])} unreadable{frozen}"
    n = c["counts"]
    mark = "🔴" if n["critical"] else "🟠" if n["high"] else "✅"
    excused = f", {n['not_affected']} not affected" if n.get("not_affected") else ""
    return f"{mark} {n['critical']} critical, {n['high']} high{excused}{tools_short(c)} <sub>osv · {cell(c['tag'])}</sub>{frozen}"


def current_long(c: Current, now: datetime) -> str:
    frozen = frozen_text(instant(c["checked_at"]), now)
    if "error" in c:
        return f"❌ {cell(c['error'])}{frozen}"
    unchecked = f", {num(c['not_checked'])} not checked" if c["not_checked"] else ""
    # `components` covers the whole SBOM, the counts beside it the product only (docs/adr/0049-development-tools-apart.md).
    tools = f", {num(c['development']['components'])} of them development tools" if c.get("development") else ""
    release = f"release {cell(c['tag'])}, {num(c['components'])} components{tools}{unchecked}"
    return f"{counts_long(c['counts'])} <sub>osv, {release}</sub>{frozen}{tools_long(c)}"


def package_of(purl: str) -> str:
    """`pkg:pypi/polars@1.35.2` as `polars 1.35.2`, `pkg:npm/%40scope/x@1` as `@scope/x 1`."""
    path, _, version = purl.removeprefix("pkg:").partition("@")
    name = urllib.parse.unquote(path.split("/", 1)[1] if "/" in path else path)
    return f"{name} {urllib.parse.unquote(version)}"


def outside_range_lines(c: Current, name: str | None = None) -> list[str]:
    """The advisories OSV lists but GitHub's stated range excludes (docs/adr/0014-github-stated-range.md), if any."""
    excluded = c.get("outside_stated_range") or []
    if not excluded:
        return []
    items = "; ".join(f"{osv_cell(e['id'])} ({osv_cell(package_of(e['purl']))}, affected {osv_cell(e['range'])})" for e in excluded)
    lead = f"{name}: not counted" if name else "Not counted"
    return [f"<sub>{lead}, outside the range GitHub states although OSV lists them: {items} "
            "(docs/adr/0014-github-stated-range.md)</sub>", ""]


def details(found: list[dict], unscored: int, title: str, c: Current, now: datetime) -> list[str]:
    """One collapsed list of a release's advisories, `unscored` of them counted so; nothing for none."""
    if not found:
        return []
    analysed = any("analysis" in a for a in found)
    out = [f"<details><summary>{title} against {cell(c['tag'])}: {len(found)}</summary>", "",
           "| Severity | Advisory | Package | Published |" + (" Not affected |" if analysed else ""),
           "|---|---|---|---|" + ("---|" if analysed else "")]
    for a in found:
        score = f" {a['score']:.1f}" if a.get("score") is not None else ""
        aliases = f" <sub>{osv_cell(', '.join(a['aliases']))}</sub>" if a.get("aliases") else ""
        published = f"{instant(a['published']):%Y-%m-%d}, {days_text((now - instant(a['published'])).days)} ago" if a.get("published") else ""
        link = f"[{osv_cell(a['id'])}](https://osv.dev/vulnerability/{urllib.parse.quote(a['id'], safe='')})"
        why = ""
        if analysed:
            x = a.get("analysis")
            why = f" {cell(x['justification'])}: {cell(x['detail'])} |" if x else " |"
        out.append(f"| {a['severity']}{score} | {link}{aliases} | {osv_cell(package_of(a['purl']))} | {published} |{why}")
    # Over the counted advisories only: `counts` leaves out those with an analysis (docs/adr/0013).
    v4 = sum(1 for a in found if a.get("unscored") == "cvss_v4_only" and "analysis" not in a)
    notes = ["An advisory counts once per affected package version."]
    if unscored:
        notes.append(f"Unscored: no CVSS v3 vector to score; {v4} of {unscored} have only a CVSS v4 one.")
    if any(a["severity"] == "none" for a in found):
        notes.append("Severity none: a CVSS score of 0.0, listed but not counted.")
    if analysed:
        notes.append("Not affected: the repository's own analysis, from the VEX in its SBOM; counted apart and not flagged "
                     "(docs/adr/0013-recorded-not-affected-analyses.md).")
    out += ["", f"<sub>{' '.join(notes)} (docs/adr/0008-current-advisories.md)</sub>"]
    return [*out, "", "</details>", ""]


def advisories_table(c: Current, now: datetime, name: str | None = None) -> list[str]:
    """The product's advisories, then those against development tools counted apart, each a collapsed list."""
    found = c.get("advisories") or []
    title = f"{name}: advisories" if name else "Advisories"
    product = [a for a in found if not a.get("development")]
    out = details(product, (c.get("counts") or {}).get("unscored", 0), title, c, now)
    if c.get("development"):
        out += details([a for a in found if a.get("development")], c["development"]["counts"]["unscored"],
                       f"{title} in development tools", c, now)
    return [*out, *outside_range_lines(c, name)]


def current_flags(current: dict[tuple[str, str | None], Current], now: datetime, grace_days: int) -> list[Flag]:
    flags = []
    for c in current.values():
        def flag(mark: str, *parts: Part) -> None:
            flags.append(Flag(mark, "advisories", c["repo"], c.get("artifact"), parts))

        if "error" in c:
            flag("❌", "the SBOM of ", Value(c["tag"]), " could not be read, so its advisories are not checked")
            continue
        if c["counts"]["critical"]:
            flag("🔴", f"{c['counts']['critical']} critical {'advisory' if c['counts']['critical'] == 1 else 'advisories'} against ",
                 Value(c["tag"]), " (osv)")
        tools = (c.get("development") or {}).get("counts", {}).get("critical", 0)
        if tools:
            noun = "advisory" if tools == 1 else "advisories"
            flag("🔴", f"{tools} critical {noun} in development tools against ", Value(c["tag"]), " (osv)")
        late = [a for a in c["advisories"] if a["severity"] == "high" and "analysis" not in a and a.get("published")
                and not a.get("development") and (now - instant(a["published"])).days > grace_days]
        if late:
            flag("🟠", f"{len(late)} high {'advisory' if len(late) == 1 else 'advisories'} against ", Value(c["tag"]),
                 f" published more than {days_text(grace_days)} ago (osv)")
        if c.get("ignored_analyses"):
            n = c["ignored_analyses"]
            flag("⚪", f"{n} not-affected {'analysis' if n == 1 else 'analyses'} in the SBOM of ", Value(c["tag"]),
                 " applied to no advisory: malformed, or naming none found (ADR-0013)")
    return flags
