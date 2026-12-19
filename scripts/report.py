#!/usr/bin/env python3
"""Render what was collected into one Markdown page (docs/adr/0006-markdown-report.md).

    python3 scripts/report.py [HISTORY]  # reads HISTORY (default history/) and sources.toml, writes HISTORY/REPORT.md

It reads only what the collector stored: latest.json for the newest measurement per repository and artifact, and every
stored file for the trends. It fetches nothing and judges nothing beyond the rules ADR-0006 lists:

- a field left out is shown as not measured, never as 0 (ADR-0003);
- advisory counts are shown with the scanner that counted them;
- `extra` is shown and never compared;
- "Needs attention" lists critical or high advisories, failed gates, failed tests, measurements older than STALE_DAYS
  and sources in sources.toml that have published nothing;
- the same list flags secrets found (`security.secrets_found` above 0) once per repository, from its newest measurement
  that counted them (ADR-0011);
- the same list flags a latest release older than `release_overdue_days` (sources.toml, 28 when absent): the age of
  the release, never "no release" or a source whose releases were not collected yet;
- and flags each release listed in `missing_metrics`: one that came after the first release with a metrics.json and
  published none (docs/adr/0007-release-status.md).

"Security" (#13) puts exposure (current advisories and secrets found per artifact, with each artifact's advisory list)
before practices. Its "Practices: OpenSSF Scorecard" part compares Scorecard results check by check
(docs/adr/0005-openssf-scorecard.md): each repository's
overall score is shown and never ranked, the checks that reward a second reviewer are marked not actionable, and a
Scorecard version change between a repository's last two results is noted.

"Overview" has a Size column: each repository's non-blank lines of code without tests, from the index.json that
scripts/index.py stored (docs/adr/0035-size-is-lines-of-code-without-tests.md), on its default branch; for an artifact
of a repository with several, the lines of the modules in the paths its metrics.json lists. It is never flagged.
A Total row ends the Overview (#138): coverage weighted by Size, tests and Size summed, and the mean Scorecard, each
repository counted once (of several artifacts, the one whose packages include every other's) and each column over the
repositories that measure it, with the rest named, never counted as 0.

"Performance" shows each artifact's delivery figures, computed here from the deliveries.json the collector stored
(docs/adr/0010-delivery-performance.md): its releases in the last `dora_window_days` (sources.toml, 90), the median lead
time of their commits, and how many settled releases were followed by a fix release within `fix_release_days` (2), next
to its Lighthouse score. Nothing there is flagged.

"Dependencies" draws how the repositories depend on each other, from the dependencies.json that
scripts/dependencies.py stored (docs/adr/0015-dependency-graph.md): edges stated in files and read by the collector as
solid arrows, edges declared in dependencies.toml as dashed ones, each listed with where it is stated, and where each
repository deploys (dependencies.toml `[[deploy]]`, docs/adr/0039-deploy-targets.md) as thick arrows into a "Deploy
targets" box, listed with the workflow that deploys. It notes a repository that could not be read, a declared edge that
a file now states and a deploy whose workflow is gone. Nothing there is flagged.

"Releases" shows the status the collector stored in <owner>/<name>/releases.json, which it reads and does not refresh.

Advisories (docs/adr/0008-current-advisories.md): where the collector stored <owner>/<name>/advisories.json for a
repository and artifact, the Overview shows its current count, labelled osv, and the section lists each advisory beside
the count measured at the tag. "Needs attention" then flags a critical advisory, a high one published more than
`advisory_grace_days` ago (sources.toml, 14 when absent; counted from its publication in OSV), an SBOM that could not be
read and each release in `missing_sbom`; the tag-time advisory flag is not raised for that row. Rows without it show
`security.vulnerabilities` with its scanner, as before. An advisory the repository's VEX declares not affected
(docs/adr/0013-recorded-not-affected-analyses.md) is counted as "not affected" and listed with its justification and
detail, and raises no flag; a release whose VEX has analyses that applied to nothing gets a ⚪. Advisories the collector
left out because they fall outside GitHub's stated range (`outside_stated_range`, docs/adr/0014-github-stated-range.md)
are named under the list, not counted.

Standard library only, Python 3.14+.
"""

from __future__ import annotations

import json
import math
import statistics
import sys
import urllib.parse
from collections import Counter
from collections.abc import Sequence
from datetime import datetime, timedelta, timezone
from pathlib import Path

import sources as sources_toml
from timestamps import instant

ROOT = Path(__file__).resolve().parent.parent
SCHEMA_URL = "https://github.com/jan-ru/control-tower/blob/main/schema/metrics.v1.schema.json"
NM = "_not measured_"
STALE_DAYS = 7
OVERDUE_DAYS = 28  # the default of `release_overdue_days` in sources.toml
GRACE_DAYS = 14  # the default of `advisory_grace_days` in sources.toml
WINDOW_DAYS = 90  # the default of `dora_window_days` in sources.toml
FIX_DAYS = 2  # the default of `fix_release_days` in sources.toml
SEVERITIES = ("critical", "high", "medium", "low", "unscored")
TREND_POINTS = 30  # the newest measurements a trend chart shows


def cell(value: object) -> str:
    """A value from a file, safe inside a Markdown table cell."""
    return str(value).replace("\\", "\\\\").replace("|", "\\|").replace("\n", " ")


def osv_cell(value: object) -> str:
    """A value from OSV, safe in a table cell, as link text and inside <sub>."""
    return cell(value).replace("[", "\\[").replace("]", "\\]").replace("<", "&lt;").replace(">", "&gt;")


def num(n: int) -> str:
    return f"{n:,}"


def label(data: dict) -> str:
    name = data["repo"].split("/")[1]
    return f"{name} · {data['artifact']}" if "artifact" in data else name


def tests_text(quality: dict) -> str:
    t = quality.get("tests")
    if t is None:
        return NM
    mark = "✅" if t["failed"] == 0 else "❌"
    skipped = f", {num(t['skipped'])} skipped" if t.get("skipped") else ""
    return f"{mark} {num(t['passed'])} passed, {num(t['failed'])} failed{skipped}"


def coverage_text(quality: dict) -> str:
    return NM if "coverage_pct" not in quality else f"{quality['coverage_pct']:.1f} %"


def read_index(history: Path) -> dict | None:
    """index.json from the history directory (docs/adr/0035-size-is-lines-of-code-without-tests.md), or None."""
    path = history / "index.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def size_text(index: dict | None, repo: str, packages: Sequence[str] | None) -> str:
    """The Size cell: lines of code without tests on the default branch, for the whole repository or, given the
    paths of one of its artifacts, for the modules that lie in those paths (each counted once). A path holding no
    module is named; when none does, the whole repository is shown, as the Releases table does."""
    entry = (index or {}).get("repos", {}).get(repo) or {}
    loc = entry.get("metrics", {}).get("loc")
    if loc is None:
        return NM
    where = f"<sub>{cell(entry.get('branch', '?'))} · {cell(str(entry.get('commit', ''))[:7])}</sub>"
    if packages is None:
        return f"{num(loc)} lines {where}"
    modules = entry.get("modules", [])
    held = [p for p in packages if any(inside(m["path"], p) for m in modules)]
    missing = [p for p in packages if p not in held]
    named = f" <sub>no path for: {cell(', '.join(missing))}</sub>" if missing else ""
    if not held:
        return f"{num(loc)} lines {where} <sub>whole repository</sub>{named}"
    return f"{num(lines_in(modules, held))} lines {where} <sub>in its packages</sub>{named}"


def inside(path: str, p: str) -> bool:
    return p == "." or path == p or path.startswith(p + "/")


def lines_in(modules: list[dict], paths: Sequence[str]) -> int:
    """The lines of the modules that lie in any of the paths, each module once."""
    return sum(m.get("lines", 0) for m in modules if any(inside(m["path"], p) for p in paths))


def once_per_repository(docs: list[dict]) -> tuple[dict[str, dict | None], list[str]]:
    """repo -> the one measurement that stands for it in the Total row, or None when none can (#138), and notes.

    A repository with one measurement is that measurement. Of several artifacts, the one whose package names include
    every other's stands for all of them, since its tests and coverage already count theirs; when none does, the
    repository has no stand-in, so nothing is summed twice."""
    by_repo: dict[str, list[dict]] = {}
    for d in docs:
        by_repo.setdefault(d["repo"], []).append(d)
    chosen: dict[str, dict | None] = {}
    notes = []
    for repo, group in by_repo.items():
        if len(group) == 1:
            chosen[repo] = group[0]
            continue
        names = [{p["name"] for p in d.get("packages", [])} for d in group]
        wide = [d for d, n in zip(group, names) if n and all(other <= n for other in names)]
        name = repo.split("/")[1]
        if wide:
            chosen[repo] = wide[0]
            notes.append(f"{name}: its {cell(wide[0]['artifact'])} artifact, whose packages include the others'")
        else:
            chosen[repo] = None
            notes.append(f"{name}: no artifact's packages include the others', so its tests and coverage are left out")
    return chosen, notes


def total_lines(docs: list[dict], listed: list[str], index: dict | None) -> tuple[str, str]:
    """The Overview's Total row and its note (#138): each repository counted once, and a repository that does not
    measure a column left out of that column's total and named, never counted as 0."""
    repos = list(dict.fromkeys([*listed, *(d["repo"] for d in docs)]))
    chosen, notes = once_per_repository(docs)

    def short(repo: str) -> str:
        return repo.split("/")[1]

    def over(n: int) -> str:
        return f"over {n} of {len(repos)}"

    def loc(repo: str) -> int | None:
        return ((index or {}).get("repos", {}).get(repo) or {}).get("metrics", {}).get("loc")

    def weight(repo: str) -> int | None:
        """The lines a repository's coverage was measured over: for an artifact standing in for several, the lines of
        the modules in its paths, as its Size cell shows; otherwise the whole repository's."""
        d = chosen.get(repo)
        entry = (index or {}).get("repos", {}).get(repo) or {}
        if d is not None and "artifact" in d and d.get("packages"):
            within = lines_in(entry.get("modules", []), [p["name"] for p in d["packages"]])
            if within:
                return within
        return loc(repo)

    def newest_scorecard(repo: str) -> float | None:
        found = [d for d in docs if d["repo"] == repo and "scorecard" in d.get("security", {})]
        return max(found, key=lambda d: instant(d["measured_at"]))["security"]["scorecard"]["score"] if found else None

    tests, covered, sizes, scores = [], [], [], []
    left: dict[str, list[str]] = {"Coverage leaves out": [], "Tests leave out": [], "Size leaves out": [],
                                  "Scorecard leaves out": []}
    for r in repos:
        q = (chosen.get(r) or {}).get("quality", {})
        lines, score, weighed = loc(r), newest_scorecard(r), weight(r)
        if "coverage_pct" in q and weighed:
            covered.append((q["coverage_pct"], weighed))
        else:
            left["Coverage leaves out"].append(short(r))
        if "tests" in q:
            tests.append(q["tests"])
        else:
            left["Tests leave out"].append(short(r))
        if lines is not None:
            sizes.append(lines)
        else:
            left["Size leaves out"].append(short(r))
        if score is not None:
            scores.append(score)
        else:
            left["Scorecard leaves out"].append(short(r))

    coverage = NM
    if covered:
        pct = sum(c * n for c, n in covered) / sum(n for _, n in covered)
        coverage = f"{pct:.1f} % <sub>size-weighted, {over(len(covered))}</sub>"
    tested = NM
    if tests:
        summed = {k: sum(t.get(k, 0) for t in tests) for k in ("passed", "failed", "skipped")}
        tested = f"{tests_text({'tests': summed})} <sub>{over(len(tests))}</sub>"
    size = f"{num(sum(sizes))} lines <sub>{over(len(sizes))}</sub>" if sizes else NM
    scorecard = f"{statistics.fmean(scores):.1f} <sub>mean, not a ranking, {over(len(scores))}</sub>" if scores else NM
    row = f"| **Total** | | | {coverage} | {tested} | {size} | | {scorecard} | |"

    note = ("Total: each repository counted once. Coverage is each repository's coverage weighted by its Size (for an "
            "artifact standing in for its repository, the lines in its packages), not covered lines over all lines, which metrics.json does not carry yet (an average of percentages "
            "is not coverage, docs/adr/0004-artifact-and-packages.md). Tests and Size are sums. Scorecard is a mean, "
            "not a ranking: each repository's score is computed over a different set of checks. A repository that "
            "does not measure a column is left out of that total, never counted as 0.")
    note += "".join(f" {n}." for n in notes)
    note += "".join(f" {k} {', '.join(v)}." for k, v in left.items() if v)
    return row, note

def count_text(quality: dict, key: str) -> str:
    return NM if key not in quality else num(quality[key])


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


def current_short(c: Current, now: datetime) -> str:
    frozen = frozen_text(instant(c["checked_at"]), now)
    if "error" in c:
        return f"❌ SBOM of {cell(c['tag'])} unreadable{frozen}"
    n = c["counts"]
    mark = "🔴" if n["critical"] else "🟠" if n["high"] else "✅"
    excused = f", {n['not_affected']} not affected" if n.get("not_affected") else ""
    return f"{mark} {n['critical']} critical, {n['high']} high{excused} <sub>osv · {cell(c['tag'])}</sub>{frozen}"


def current_long(c: Current, now: datetime) -> str:
    frozen = frozen_text(instant(c["checked_at"]), now)
    if "error" in c:
        return f"❌ {cell(c['error'])}{frozen}"
    unchecked = f", {num(c['not_checked'])} not checked" if c["not_checked"] else ""
    counts = " · ".join(f"{c['counts'][s]} {s}" for s in SEVERITIES)
    if c["counts"].get("not_affected"):
        counts += f" · {c['counts']['not_affected']} not affected"
    return f"{counts} <sub>osv, release {cell(c['tag'])}, {num(c['components'])} components{unchecked}</sub>{frozen}"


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


def advisories_table(c: Current, now: datetime, name: str | None = None) -> list[str]:
    found = c.get("advisories") or []
    if not found:
        return outside_range_lines(c, name)
    analysed = any("analysis" in a for a in found)
    title = f"{name}: advisories" if name else "Advisories"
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
    if c["counts"]["unscored"]:
        notes.append(f"Unscored: no CVSS v3 vector to score; {v4} of {c['counts']['unscored']} have only a CVSS v4 one.")
    if any(a["severity"] == "none" for a in found):
        notes.append("Severity none: a CVSS score of 0.0, listed but not counted.")
    if analysed:
        notes.append("Not affected: the repository's own analysis, from the VEX in its SBOM; counted apart and not flagged "
                     "(docs/adr/0013-recorded-not-affected-analyses.md).")
    out += ["", f"<sub>{' '.join(notes)} (docs/adr/0008-current-advisories.md)</sub>"]
    return [*out, "", "</details>", "", *outside_range_lines(c, name)]


# Checks that reward a second person's review: with one maintainer they stay low whatever is done (ADR-0005).
NOT_ACTIONABLE = ("CII-Best-Practices", "Code-Review", "Contributors")


def scorecard_short(security: dict) -> str:
    sc = security.get("scorecard")
    return NM if sc is None else f"{sc['score']:.1f} <sub>{cell(sc['version'])}</sub>"


def scorecard_long(security: dict) -> str:
    sc = security.get("scorecard")
    if sc is None:
        return NM
    decided = len(sc.get("checks", {}))
    return f"{sc['score']:.1f} of 10 <sub>Scorecard {cell(sc['version'])}, {decided} {'check' if decided == 1 else 'checks'} decided</sub>"


def scorecard_versions(history: Path, key: str) -> list[tuple[datetime, str]]:
    """(measured_at, Scorecard version) of each stored file of one repository and artifact that has a result, oldest first."""
    found = []
    for path in (history / key).glob("*.json"):
        data = json.loads(path.read_text(encoding="utf-8"))
        sc = data.get("security", {}).get("scorecard")
        if sc:
            found.append((instant(data["measured_at"]), sc["version"]))
    return sorted(found)


def scorecard_section(history: Path, docs: list[dict], keys: list[str]) -> list[str]:
    """Check by check across repositories, never ranked by the overall score (ADR-0005)."""
    with_result = [(d, k) for d, k in zip(docs, keys) if "scorecard" in d.get("security", {})]
    out = ["### Practices: OpenSSF Scorecard", ""]
    if not with_result:
        return [*out, "No repository publishes an OpenSSF Scorecard result yet (docs/adr/0005-openssf-scorecard.md).", ""]
    checks = sorted({c for d, _ in with_result for c in d["security"]["scorecard"].get("checks", {})})
    out += ["| Check | " + " | ".join(label(d) for d, _ in with_result) + " |", "|---|" + "---|" * len(with_result)]
    for check in checks:
        name = f"{cell(check)} <sub>not actionable</sub>" if check in NOT_ACTIONABLE else cell(check)
        scores = [d["security"]["scorecard"].get("checks", {}).get(check) for d, _ in with_result]
        out.append(f"| {name} | " + " | ".join("—" if v is None else str(v) for v in scores) + " |")
    out.append("| _Overall_ | " + " | ".join(f"_{d['security']['scorecard']['score']:.1f}_ <sub>{cell(d['security']['scorecard']['version'])}</sub>"
                                            for d, _ in with_result) + " |")
    notes = ["Scores 0 to 10 per check; — is a check Scorecard could not decide there. Compare check by check: the overall "
             "scores can be computed over different checks, so they are not a ranking. Not actionable: the check rewards a "
             "second person's review, which a repository with one maintainer cannot have."]
    for d, key in with_result:
        versions = scorecard_versions(history, key)
        if len(versions) >= 2 and versions[-1][1] != versions[-2][1]:
            notes.append(f"{label(d)}: Scorecard changed from {cell(versions[-2][1])} to {cell(versions[-1][1])} at its latest "
                         "measurement, so its scores can move without a change in the repository.")
    return [*out, "", *[f"<sub>{n}</sub>" for n in notes], ""]


def secrets_cell(security: dict) -> str:
    if "secrets_found" not in security:
        return NM
    n = security["secrets_found"]
    return f"🔴 {num(n)}" if n else "0"


def security_section(history: Path, docs: list[dict], keys: list[str], current: dict[tuple[str, str | None], Current],
                     now: datetime) -> list[str]:
    """Exposure (current advisories, secrets found) apart from practices (Scorecard), per repository and artifact (#13)."""
    out = ["## Security", "",
           "<sub>Two kinds of figure. Exposure: what is known to be wrong now, the advisories against each latest "
           "release and the secrets found in its files (docs/adr/0008-current-advisories.md, "
           "docs/adr/0011-secret-scanning.md). Practices: OpenSSF Scorecard's checks of the safeguards that make a bad "
           "change or a tampered release harder (docs/adr/0005-openssf-scorecard.md); a high score is not the absence "
           "of exposure.</sub>", "",
           "### Exposure", ""]
    if not docs:
        out += ["Nothing measured yet.", ""]
    else:
        out += ["| Repository | Advisories | Secrets found |", "|---|---|---|"]
        details = []
        for d in docs:
            s, c = d.get("security", {}), current.get((d["repo"], d.get("artifact")))
            out.append(f"| **{label(d)}** | {current_short(c, now) if c else advisories_short(s)} | {secrets_cell(s)} |")
            if c:
                details += advisories_table(c, now, label(d))
        out += ["", *details]
    return [*out, *scorecard_section(history, docs, keys)]


def gates_text(gates: list | None) -> str:
    if not gates:
        return NM
    passed = sum(g["passed"] for g in gates)
    return f"{'✅' if passed == len(gates) else '❌'} {passed} of {len(gates)} passed"


def lighthouse_short(performance: dict) -> str:
    lh = performance.get("lighthouse", {})
    return NM if "performance" not in lh else f"{lh['performance']:.2f}"


def lighthouse_long(performance: dict) -> str:
    lh = performance.get("lighthouse")
    if lh is None:
        return NM
    return " · ".join(f"{k.replace('_', ' ')} {v:.2f}" for k, v in lh.items())


def extra_text(extra: dict) -> str:
    return ", ".join(f"{cell(k)} {cell(v)}" for k, v in extra.items())


def current_flags(current: dict[tuple[str, str | None], Current], now: datetime, grace_days: int) -> list[str]:
    flags = []
    for c in current.values():
        name = label(c)
        if "error" in c:
            flags.append(f"❌ **{name}**: the SBOM of {cell(c['tag'])} could not be read, so its advisories are not checked")
            continue
        if c["counts"]["critical"]:
            flags.append(f"🔴 **{name}**: {c['counts']['critical']} critical {'advisory' if c['counts']['critical'] == 1 else 'advisories'} "
                         f"against {cell(c['tag'])} (osv)")
        late = [a for a in c["advisories"] if a["severity"] == "high" and "analysis" not in a and a.get("published")
                and (now - instant(a["published"])).days > grace_days]
        if late:
            flags.append(f"🟠 **{name}**: {len(late)} high {'advisory' if len(late) == 1 else 'advisories'} against {cell(c['tag'])} "
                         f"published more than {days_text(grace_days)} ago (osv)")
        if c.get("ignored_analyses"):
            n = c["ignored_analyses"]
            flags.append(f"⚪ **{name}**: {n} not-affected {'analysis' if n == 1 else 'analyses'} in the SBOM of {cell(c['tag'])} "
                         "applied to no advisory: malformed, or naming none found (ADR-0013)")
    return flags


def secrets_flags(docs: list[dict]) -> list[str]:
    """🔴 once per repository whose newest measurement with `secrets_found` counts any (ADR-0011).

    The scan covers the whole tree, so every artifact of a repository carries the same count for the same tag;
    the newest measurement stands for the repository.
    """
    newest: dict[str, dict] = {}
    for d in docs:
        if "secrets_found" in d.get("security", {}) and (
                d["repo"] not in newest or instant(d["measured_at"]) > instant(newest[d["repo"]]["measured_at"])):
            newest[d["repo"]] = d
    return [f"🔴 **{repo.split('/')[1]}**: {num(n)} {'secret' if n == 1 else 'secrets'} found in the files at "
            f"{cell(d['ref'].removeprefix('refs/tags/'))} (gitleaks)"
            for repo, d in sorted(newest.items()) if (n := d["security"]["secrets_found"])]


def attention(docs: list[dict], silent: list[str], now: datetime, releases: list[dict] | None = None, overdue_days: int = OVERDUE_DAYS,
              without_metrics: list[dict] | None = None, current: dict[tuple[str, str | None], Current] | None = None,
              without_sbom: list[dict] | None = None, grace_days: int = GRACE_DAYS) -> list[str]:
    flags = current_flags(current or {}, now, grace_days) + secrets_flags(docs)
    for d in docs:
        name = label(d)
        v = d.get("security", {}).get("vulnerabilities")
        if v and (v["critical"] or v["high"]) and "counts" not in (current or {}).get((d["repo"], d.get("artifact")), {}):  # osv's count replaces it
            flags.append(f"🔴 **{name}**: {v['critical']} critical and {v['high']} high advisories ({cell(v['scanner'])})")
        failed = [cell(g["name"]) for g in d.get("gates", []) if not g["passed"]]
        if failed:
            flags.append(f"❌ **{name}**: {'gate' if len(failed) == 1 else 'gates'} failed: {', '.join(failed)}")
        t = d.get("quality", {}).get("tests")
        if t and t["failed"]:
            flags.append(f"❌ **{name}**: {num(t['failed'])} {'test' if t['failed'] == 1 else 'tests'} failed")
        age = (now - instant(d["measured_at"])).days
        if age > STALE_DAYS:
            flags.append(f"⏳ **{name}**: last measured {age} days ago")
    for r in releases or []:
        age = (now - instant(r["published_at"])).days
        if age > overdue_days:
            flags.append(f"⏰ **{label(r)}**: last release {cell(r['tag'])} was {age} days ago, {num(r['commits_since'])} commits since")
    for m in without_metrics or []:
        flags.append(f"⚪ **{m['repo'].split('/')[1]}**: release {cell(m['tag'])} published no metrics.json")
    for m in without_sbom or []:
        flags.append(f"⚪ **{m['repo'].split('/')[1]}**: release {cell(m['tag'])} published no sbom.cdx.json")
    for repo in silent:
        flags.append(f"⚪ **{repo.split('/')[1]}**: listed in `sources.toml`, nothing published yet")
    return flags


Checked = tuple[datetime, list[dict], list[dict], str | None]  # when checked, the release entries, the releases without metrics.json, the last change


def read_releases(history: Path, listed: list[str]) -> dict[str, Checked | None]:
    """repo -> its status as stored, every entry carrying its repo; None when releases.json is not stored yet."""
    found: dict[str, Checked | None] = {}
    for repo in listed:
        path = history / repo / "releases.json"
        if not path.exists():
            found[repo] = None
            continue
        data = json.loads(path.read_text(encoding="utf-8"))
        found[repo] = (instant(data["checked_at"]), [{"repo": repo, **e} for e in data["releases"]],
                       [{"repo": repo, **m} for m in data.get("missing_metrics", [])], data.get("last_change"))
    return found


def days_text(days: int) -> str:
    return f"{days} day" if days == 1 else f"{days} days"


def frozen_text(checked_at: datetime, now: datetime) -> str:
    """A status the collector has not refreshed in over a day is frozen, and its age and counts look current."""
    return f" <sub>checked {days_text((now - checked_at).days)} ago</sub>" if now - checked_at > timedelta(days=1) else ""


def releases_section(releases: dict[str, Checked | None], now: datetime) -> list[str]:
    out = ["## Releases", "", "| Repository | Release | Published | Age | Commits since | Last change |", "|---|---|---|---|---|---|"]
    for repo, checked in releases.items():
        if checked is None:
            out.append(f"| {repo.split('/')[1]} | _not collected yet_ | | | | |")
            continue
        frozen = frozen_text(checked[0], now)
        _, entries, missing, changed = checked
        last = f"{instant(changed):%Y-%m-%d}" if changed else "—"
        if not entries and not missing:
            out.append(f"| {repo.split('/')[1]} | _no release_ | | |{frozen} | {last} |")
        for e in entries:
            basis = "in its packages" if e["counted"] == "paths" else "whole repository"
            unmatched = f" <sub>no path for: {cell(', '.join(e['unmatched']))}</sub>" if e.get("unmatched") else ""
            out.append(f"| {label(e)} | [{cell(e['tag'])}]({e['url']}) | {instant(e['published_at']):%Y-%m-%d} | "
                       f"{days_text((now - instant(e['published_at'])).days)} | {num(e['commits_since'])} <sub>{basis}</sub>{unmatched}{frozen} | {last} |")
    for repo, checked in releases.items():
        if checked and checked[2]:
            tags = ", ".join(f"[{cell(m['tag'])}]({m['url']})" for m in checked[2])
            out.append(f"| {repo.split('/')[1]} | _no metrics.json_: {tags} | | |{frozen_text(checked[0], now)} | |")
    return [*out, ""]


def read_schedules(history: Path) -> dict | None:
    """schedules.json, written by scripts/schedules.py; None before its first run."""
    path = history / "schedules.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def _run_link(run: dict | None) -> str:
    return f"[{instant(run['at']):%Y-%m-%d %H:%M}]({run['url']})" if run else "never"


STATE_TEXT = {"ok": "ok", "late": "⏰ late", "failing": "❌ failing", "disabled": "⚪ disabled", "missing": "❓ missing",
              "unrecognised": "❓ unrecognised"}


def schedules_section(schedules: dict | None, now: datetime) -> list[str]:
    """Every scheduled workflow, with its last run and state (docs/specs/report.md); nothing before the first check."""
    if schedules is None:
        return []
    out = ["## Scheduled jobs", "", "| Repository | Workflow | Schedule | Last run | Last success | State |", "|---|---|---|---|---|---|"]
    notes = []
    for repo, entry in schedules["repos"].items():
        name = repo.split("/")[1]
        if not entry["jobs"]:
            out.append(f"| {name} | _no scheduled workflows_ | | | | |")
        for j in entry["jobs"]:
            when = ", ".join(f"`{cell(s)}`" for s in j["schedule"]) + (f" {cell(j['cadence'])}" if j.get("cadence") else "")
            run = j["last_run"]
            last = f"{_run_link(run)} {cell(run['conclusion'])}" if run else "never"
            out.append(f"| {name} | {cell(j['workflow'])} | {when} | {last} | {_run_link(j['last_success'])} | "
                       f"{STATE_TEXT.get(j['state'], cell(j['state']))} |")
        if "error" in entry:
            kept = f"{instant(entry['checked_at']):%Y-%m-%d}" if entry.get("checked_at") else "no earlier run"
            notes.append(f"{name}: not read in the last run, its jobs are from {kept}: {cell(entry['error'])}")
    checked = instant(schedules["checked_at"])
    age = f", {days_text((now - checked).days)} ago" if now - checked > timedelta(days=1) else ""
    notes.append(f"Checked {checked:%Y-%m-%d %H:%M} UTC{age}. Scheduled GitHub Actions workflows, the workflows watched "
                 "in sources.toml (latest run that failed, timed out or succeeded; never late) and Dependabot entries "
                 "(their full update runs) of each repository in sources.toml; late is no scheduled run for twice the "
                 "longest gap its schedule allows.")
    return [*out, "", *[f"<sub>{n}</sub>" for n in notes], ""]


def schedule_flags(schedules: dict | None) -> list[str]:
    """A line under Needs attention for each job that is failing, late, disabled or missing, and one per repository
    whose Dependabot run titles are not recognised."""
    flags = []
    for repo, entry in (schedules or {"repos": {}})["repos"].items():
        name = repo.split("/")[1]
        for j in entry["jobs"]:
            job, run, every = cell(j["workflow"]), j["last_run"], cell(j.get("cadence") or ", ".join(j["schedule"]))
            kind = "watched workflow" if j.get("watched") else "scheduled job"
            if j["state"] == "failing":
                success = j["last_success"]
                since = f"last succeeded {instant(success['at']):%Y-%m-%d}" if success else "never succeeded"
                flags.append(f"❌ **{name}**: {kind} {job} failed on {instant(run['at']):%Y-%m-%d} ([run]({run['url']})), {since}")
            elif j["state"] == "late":
                ran = f"has not run since {instant(run['at']):%Y-%m-%d}" if run else "has never run"
                flags.append(f"⏰ **{name}**: {kind} {job} {ran} ({every})")
            elif j["state"] == "disabled":
                flags.append(f"⚪ **{name}**: {kind} {job} is disabled in GitHub Actions")
            elif j["state"] == "missing":
                flags.append(f"❓ **{name}**: {kind} {job} is not in GitHub Actions (`watch` in sources.toml)")
        unrecognised = sum(j["state"] == "unrecognised" for j in entry["jobs"])
        if unrecognised:
            flags.append(f"❓ **{name}**: Dependabot run titles not recognised, so its {unrecognised} "
                         f"{'entry' if unrecognised == 1 else 'entries'} cannot be matched to their runs "
                         "(`RUN_TITLE` in scripts/schedules.py)")
    return flags


def read_deliveries(history: Path, listed: list[str]) -> dict[str, tuple[datetime, list[dict]]]:
    """repo -> (when checked, its delivery entries, each carrying its repo), for each deliveries.json stored."""
    found = {}
    for repo in listed:
        path = history / repo / "deliveries.json"
        if path.exists():
            data = json.loads(path.read_text(encoding="utf-8"))
            found[repo] = (instant(data["checked_at"]), [{"repo": repo, **e} for e in data["releases"]])
    return found


def lead_text(hours: float) -> str:
    return f"{hours:.1f} h" if hours < 48 else f"{hours / 24:.1f} days"


def delivery(entries: list[dict], now: datetime, window_days: int, fix_days: int) -> dict:
    """One artifact's figures over the window (ADR-0010): releases, median lead time, fix releases among settled ones."""
    ordered = sorted(entries, key=lambda e: instant(e["published_at"]))
    start = now - timedelta(days=window_days)
    leads, releases, fixed, settled = [], 0, 0, 0
    for i, e in enumerate(ordered):
        published = instant(e["published_at"])
        if published < start:
            continue
        releases += 1
        leads += e.get("lead_time_hours", [])
        following = instant(ordered[i + 1]["published_at"]) if i + 1 < len(ordered) else None
        if following is not None or now - published > timedelta(days=fix_days):
            settled += 1
            fixed += following is not None and following - published <= timedelta(days=fix_days)
    first = instant(ordered[0]["published_at"])
    return {"releases": releases, "lead": statistics.median(leads) if leads else None, "commits": len(leads),
            "fixed": fixed, "settled": settled, "since": max(start, first), "full": first <= start}


def performance_section(deliveries: dict[str, tuple[datetime, list[dict]]], docs: list[dict], now: datetime,
                        window_days: int, fix_days: int) -> list[str]:
    out = ["## Performance", ""]
    by_artifact: dict[tuple[str, str | None], list[dict]] = {}
    checked: dict[str, datetime] = {}
    for repo, (checked_at, entries) in deliveries.items():
        checked[repo] = checked_at
        for e in entries:
            by_artifact.setdefault((repo, e.get("artifact")), []).append(e)
    if not by_artifact:
        return [*out, "No delivery history collected yet (docs/adr/0010-delivery-performance.md).", ""]
    lighthouse = {(d["repo"], d.get("artifact")): lighthouse_short(d.get("performance", {})) for d in docs}
    out += ["| Repository | Releases | Lead time, median | Fix releases | Over | Lighthouse |", "|---|---|---|---|---|---|"]
    for key in sorted(by_artifact, key=lambda k: (k[0], k[1] is not None, k[1] or "")):
        entries = by_artifact[key]
        f = delivery(entries, now, window_days, fix_days)
        lead = f"{lead_text(f['lead'])} <sub>{num(f['commits'])} {'commit' if f['commits'] == 1 else 'commits'}</sub>" if f["lead"] is not None \
            else "— <sub>needs two releases</sub>"
        fixes = "— <sub>none settled yet</sub>" if not f["settled"] else \
            f"{f['fixed']} of {f['settled']} settled <sub>{100 * f['fixed'] / f['settled']:.0f} %</sub>"
        over = f"last {days_text(window_days)}" if f["full"] else f"since {f['since']:%Y-%m-%d}"
        out.append(f"| {label(entries[0])} | {num(f['releases'])} | {lead} | {fixes} | {over}{frozen_text(checked[key[0]], now)} | "
                   f"{lighthouse.get(key, NM)} |")
    return [*out, "", f"<sub>DORA's keys with release in place of deployment, from each artifact's releases since its first with a "
            f"metrics.json (docs/adr/0010-delivery-performance.md). Lead time: from a commit's committer date to its release, "
            f"the median over the window's commits. A fix release is the artifact's next release within {days_text(fix_days)}; a "
            f"release is settled once it is older than that or has a next one. Time to restore is left out: nothing records an "
            f"incident. Shown, never rated against DORA's bands.</sub>", ""]


def duration(seconds: float) -> str:
    """Seconds as a reader wants them: 0.4 s, 1 min 52 s, 1 h 2 min."""
    if seconds < 60:
        return f"{seconds:.1f} s"
    whole = int(round(seconds))
    if whole < 3600:
        return f"{whole // 60} min {whole % 60} s"
    return f"{whole // 3600} h {whole % 3600 // 60} min"


def run_lines(history: Path) -> list[str]:
    """When the last collection ran and how long it took, overall and per source (collect.py's run.json)."""
    path = history / "run.json"
    if not path.exists():
        return []
    run = json.loads(path.read_text(encoding="utf-8"))
    line = f"Collected {instant(run['started']):%Y-%m-%d %H:%M:%S} UTC in {duration(run['seconds'])}"
    if run.get("url"):
        line += f" ([run]({run['url']}))"
    rows = [f"| {s['repo'].split('/')[1]} | {duration(s.get('metrics', 0))} | {duration(s.get('status', 0))} | "
            f"{duration(s.get('metrics', 0) + s.get('status', 0))} |" for s in run.get("sources", [])]
    out = [line, ""]
    if rows:
        out += ["<details><summary>Collection time per source</summary>", "",
                "| Source | Metrics | Releases and advisories | Total |", "|---|---|---|---|", *rows, "", "</details>", ""]
    return out


def section(d: dict, current: Current | None = None, now: datetime | None = None) -> list[str]:
    q, s, p = d.get("quality", {}), d.get("security", {}), d.get("performance", {})
    now = now or datetime.now(timezone.utc)
    out = [f"## {label(d)}", "", f"`{d['ref']}` at `{d['commit'][:7]}`, measured {instant(d['measured_at']):%Y-%m-%d %H:%M} UTC", ""]
    rows = [
        ("Coverage", coverage_text(q)),
        ("Tests", tests_text(q)),
        ("Type errors", count_text(q, "type_errors")),
        ("Lint errors", count_text(q, "lint_errors")),
        *([("Advisories", current_long(current, now)), ("Advisories at measurement", advisories_long(s))] if current
          else [("Advisories", advisories_long(s))]),
        ("Secrets found", NM if "secrets_found" not in s else num(s["secrets_found"])),
        ("Scorecard", scorecard_long(s)),
        ("Lighthouse", lighthouse_long(p)),
    ]
    out += ["| | |", "|---|---|", *[f"| {k} | {v} |" for k, v in rows], ""]
    gates = d.get("gates", [])
    if len(gates) > 1:
        out += [f"<details><summary>Gates: {gates_text(gates)}</summary>", ""]
        out += [f"- {'✅' if g['passed'] else '❌'} {cell(g['name'])}" for g in gates]
        out += ["", "</details>", ""]
    if d.get("packages"):
        # The advisories column only when some package has them: a column of "not measured" says nothing.
        vulns = any("vulnerabilities" in pk.get("security", {}) for pk in d["packages"])
        out += ["| Package | Coverage | Tests |" + (" Advisories |" if vulns else "") + " Extra |",
                "|---|---|---|" + ("---|" if vulns else "") + "---|"]
        for pk in d["packages"]:
            pq, ps = pk.get("quality", {}), pk.get("security", {})
            advisories = f" {advisories_short(ps)} |" if vulns else ""
            out.append(f"| {cell(pk['name'])} | {coverage_text(pq)} | {tests_text(pq)} |{advisories} "
                       f"{extra_text(pk.get('extra', {}))} |")
        out.append("")
    if d.get("extra"):
        out += [f"<sub>Repository-specific, shown and never compared: {extra_text(d['extra'])}</sub>", ""]
    return out


def trend(name: str, points: list[tuple[datetime, float]]) -> list[str]:
    """A Mermaid line chart of coverage over the newest TREND_POINTS measurements."""
    points = points[-TREND_POINTS:]
    labels = [f"{t:%m-%d}" for t, _ in points]
    if len(set(labels)) < len(labels):
        labels = [f"{t:%m-%d %H:%M}" for t, _ in points]
    values = [v for _, v in points]
    low = max(0, math.floor(min(values)) - 2)
    high = min(100, math.ceil(max(values)) + 1)
    if high <= low:
        low, high = max(0, high - 5), min(100, low + 5)
    return [
        "```mermaid",
        "xychart-beta",
        f'    title "{name}: line coverage (%)"',
        "    x-axis [" + ", ".join(f'"{x}"' for x in labels) + "]",
        f'    y-axis "coverage %" {low} --> {high}',
        "    line [" + ", ".join(f"{v:g}" for v in values) + "]",
        "```",
        "",
    ]


def trends(history: Path, keys: list[str]) -> list[str]:
    series: dict[str, list[tuple[datetime, float]]] = {}
    names: dict[str, str] = {}
    for path in history.glob("*/*/*/*.json"):
        data = json.loads(path.read_text(encoding="utf-8"))
        key = path.parent.relative_to(history).as_posix()
        names[key] = label(data)
        if "coverage_pct" in data.get("quality", {}):
            series.setdefault(key, []).append((instant(data["measured_at"]), data["quality"]["coverage_pct"]))
    out = ["## Trends", ""]
    charts = [key for key in keys if len(series.get(key, [])) >= 2]
    single = [names[key] for key in keys if len(series.get(key, [])) == 1]
    for key in charts:
        out += trend(names[key], sorted(series[key]))
    if single:
        out += [f"<sub>A coverage trend needs two measurements with coverage; one so far: {', '.join(single)}.</sub>", ""]
    elif not charts:
        out += ["No coverage measured yet.", ""]
    return out


DEPENDENCY_KINDS = {"workflow": "reusable workflow", "action": "action", "npm": "npm", "python": "Python",
                    "submodule": "submodule"}


def mermaid_text(text: str) -> str:
    return text.replace('"', "#quot;")


def dependencies_section(history: Path) -> list[str]:
    """The graph of how the repositories depend on each other and where they deploy, from dependencies.json
    (docs/adr/0015-dependency-graph.md, docs/adr/0039-deploy-targets.md)."""
    path = history / "dependencies.json"
    if not path.exists():
        return []
    data = json.loads(path.read_text(encoding="utf-8"))
    found = [e for r in data["repos"].values() for e in r["edges"]]
    edges = found + data["collected"] + data["declared"]
    deploys = data.get("deploys", [])
    names = sorted({*data["repos"], *(e["source"] for e in edges), *(e["target"] for e in edges),
                    *(d["repo"] for d in deploys)}, key=str.lower)
    one_owner = len({n.split("/")[0] for n in names}) == 1
    node = {n: f"n{i}" for i, n in enumerate(names)}

    def how(e: dict) -> str:
        return {"collects": f"collects {e['detail']}", "declared": e["detail"]}.get(e["kind"], DEPENDENCY_KINDS.get(e["kind"], e["kind"]))

    out = ["## Dependencies", "", "```mermaid", "flowchart LR"]
    out += [f'    {node[n]}["{mermaid_text(n.split("/")[1] if one_owner else n)}"]' for n in names]
    pairs: dict[tuple[str, str], list[dict]] = {}
    for e in edges:
        pairs.setdefault((e["source"], e["target"]), []).append(e)
    for (source, target), group in sorted(pairs.items(), key=lambda p: (p[0][0].lower(), p[0][1].lower())):
        text = mermaid_text(", ".join(dict.fromkeys(how(e) for e in group)))
        if all(e["kind"] == "declared" for e in group):
            out.append(f'    {node[source]} -. "{text}" .-> {node[target]}')
        else:
            out.append(f'    {node[source]} -- "{text}" --> {node[target]}')
    out += deploy_graph(deploys, node)
    out += ["```", "",
            "<sub>An arrow points from a repository to what it depends on. Solid: stated in its files or read by the "
            "collector; dashed: declared in `dependencies.toml`, which no file states"
            + ("; thick: where a repository deploys, declared in `dependencies.toml` with the workflow that does it"
               if deploys else "") + ".</sub>", ""]

    notes = [f"- **{r}** could not be read; its edges are from "
             f"{v['checked_at'][:10] if v.get('checked_at') else 'no earlier run (none shown)'}: {cell(v['error'])}"
             for r, v in sorted(data["repos"].items()) if "error" in v]
    notes += [f"- {e['source']} → {e['target']} is declared in `dependencies.toml` and now stated by a file or the "
              "collector: drop it there." for e in data.get("redundant", [])]
    notes += [f"- {d['repo']} deploys to {d['target']} through `{d['workflow']}`, which it no longer has: fix or drop "
              "the deploy in `dependencies.toml`." for d in deploys if d.get("found") is False]
    out += [*notes, *([""] if notes else [])]

    out += ["| From | To | How | Where |", "|---|---|---|---|"]
    for e in sorted(edges, key=lambda e: (e["source"].lower(), e["target"].lower(), e["kind"], e["detail"])):
        if e["kind"] == "declared":
            where = "`dependencies.toml`" + (f" · [source]({e['url']})" if e.get("url") else "")
        else:
            where = "`sources.toml`" if e["kind"] == "collects" else f"`{e['detail']}`"
            where = f"[{where}]({e['url']})" if e.get("url") else where
        kind = "declared" if e["kind"] == "declared" else "collected" if e["kind"] == "collects" else DEPENDENCY_KINDS.get(e["kind"], e["kind"])
        what = f"{kind}: {e['detail']}" if e["kind"] in ("declared", "collects") else kind
        out.append(f"| {e['source']} | {e['target']} | {cell(what)} | {where} |")
    out.append("")
    if deploys:
        out += ["| Repository | Deploys to | What | Workflow |", "|---|---|---|---|"]
        out += [f"| {d['repo']} | {cell(d['target'])} | {cell(d['detail'])} | [`{cell(d['workflow'])}`]({d['url']})"
                f"{' (missing)' if d.get('found') is False else ''} |" for d in deploys]
        out.append("")
    return out


def deploy_graph(deploys: list[dict], node: dict[str, str]) -> list[str]:
    """The deploy targets as one subgraph of rounded nodes, and a thick arrow per repository and target."""
    if not deploys:
        return []
    targets = {t: f"t{i}" for i, t in enumerate(sorted({d["target"] for d in deploys}, key=str.lower))}
    out = ['    subgraph deploy_targets["Deploy targets"]']
    out += [f'        {tid}(["{mermaid_text(t)}"])' for t, tid in targets.items()]
    out.append("    end")
    pairs: dict[tuple[str, str], list[str]] = {}
    for d in deploys:
        pairs.setdefault((d["repo"], d["target"]), []).append(d["detail"])
    for (repo, target), what in sorted(pairs.items(), key=lambda p: (p[0][0].lower(), p[0][1].lower())):
        out.append(f'    {node[repo]} == "{mermaid_text(", ".join(dict.fromkeys(what)))}" ==> {targets[target]}')
    return out


def third_party_line(history: Path) -> list[str]:
    """A link to DEPENDENCIES.md when the collector stored any components.json (docs/adr/0037-direct-dependencies-from-the-sboms-graph.md)."""
    if not any(history.glob("*/*/components.json")):
        return []
    return ["Third-party dependencies, their footprint and version drift: [DEPENDENCIES.md](DEPENDENCIES.md).", ""]


def render(history: Path, sources: list[dict], now: datetime, overdue_days: int = OVERDUE_DAYS, grace_days: int = GRACE_DAYS,
           window_days: int = WINDOW_DAYS, fix_days: int = FIX_DAYS) -> str:
    latest = json.loads((history / "latest.json").read_text(encoding="utf-8")) if (history / "latest.json").exists() else []
    entries = sorted(latest, key=lambda e: e["file"])
    docs = [json.loads((history / e["file"]).read_text(encoding="utf-8")) for e in entries]
    listed = [s["repo"] for s in sources]
    reporting = {d["repo"] for d in docs}
    silent = [r for r in listed if r not in reporting]

    out = ["# System health", ""]
    out += [f"Generated {now:%Y-%m-%d %H:%M} UTC · {len([r for r in listed if r in reporting])} of {len(listed)} "
            f"sources reporting · format [v1]({SCHEMA_URL})", ""]
    out += run_lines(history)

    releases = read_releases(history, listed)
    released = [e for checked in releases.values() for e in (checked[1] if checked else [])]
    without_metrics = [m for checked in releases.values() for m in (checked[2] if checked else [])]
    current, without_sbom = read_advisories(history, listed)
    schedules = read_schedules(history)
    flags = attention(docs, silent, now, released, overdue_days, without_metrics, current, without_sbom, grace_days)
    flags += schedule_flags(schedules)
    out += ["## Needs attention", "", *([f"- {f}" for f in flags] or ["Nothing."]), ""]

    index = read_index(history)
    artifacts = Counter(d["repo"] for d in docs)
    out += ["## Overview", "",
            "| Repository | Measured | Gates | Coverage | Tests | Size | Advisories | Scorecard | Lighthouse |",
            "|---|---|---|---|---|---|---|---|---|"]
    for d in docs:
        q, s, p = d.get("quality", {}), d.get("security", {}), d.get("performance", {})
        day = f"{instant(d['measured_at']):%Y-%m-%d}"
        run = d.get("source", {}).get("run_url")
        measured = f"[{day}]({run})" if run else day
        c = current.get((d["repo"], d.get("artifact")))
        advisories = current_short(c, now) if c else advisories_short(s)
        several = artifacts[d["repo"]] > 1
        names = [p["name"] for p in d.get("packages", [])] if several and d.get("packages") else None
        size = size_text(index, d["repo"], names)
        if several and names is None and "<sub>" in size:
            size += " <sub>whole repository</sub>"
        out.append(f"| **{label(d)}** | {measured} · `{d['commit'][:7]}` | {gates_text(d.get('gates'))} | "
                   f"{coverage_text(q)} | {tests_text(q)} | {size} | {advisories} | {scorecard_short(s)} | {lighthouse_short(p)} |")
    for repo in silent:
        out.append(f"| {repo.split('/')[1]} | _nothing published yet_ | | | | {size_text(index, repo, None)} | | | |")
    total, total_note = total_lines(docs, listed, index)
    out.append(total)
    tag_time = any((d["repo"], d.get("artifact")) not in current and "vulnerabilities" in d.get("security", {}) for d in docs)
    note = []
    if current:
        note.append("Advisories marked osv are current: looked up in OSV for the latest release's SBOM on every collection.")
    if tag_time:
        note.append(("The other advisory counts are" if current else "Advisory counts are") +
                    " as measured, comparable only between files from the same scanner.")
    out += ["", "<sub>Coverage of the whole repository or artifact; per-package figures are in its section. "
            "Scorecard: OpenSSF Scorecard's overall score, 0 to 10, compared check by check under Security. "
            "Lighthouse: performance score of the measured page, 0 to 1. "
            "Size: non-blank lines of code without tests, counted on the default branch at the commit shown, not at the "
            "release like the other columns (docs/adr/0035-size-is-lines-of-code-without-tests.md)." + "".join(f" {n}" for n in note) + "</sub>", "", f"<sub>{total_note}</sub>", ""]

    out += dependencies_section(history) + third_party_line(history)

    out += releases_section(releases, now)
    out += schedules_section(schedules, now)
    out += performance_section(read_deliveries(history, listed), docs, now, window_days, fix_days)
    out += security_section(history, docs, [Path(e["file"]).parent.as_posix() for e in entries], current, now)

    for d in docs:
        out += section(d, current.get((d["repo"], d.get("artifact"))), now)
    out += trends(history, [Path(e["file"]).parent.as_posix() for e in entries])
    return "\n".join(out).rstrip("\n") + "\n"


def main() -> int:
    history = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else ROOT / "history"
    config = sources_toml.load(ROOT)
    text = render(history, config["source"], datetime.now(timezone.utc), config.get("release_overdue_days", OVERDUE_DAYS),
                  config.get("advisory_grace_days", GRACE_DAYS), config.get("dora_window_days", WINDOW_DAYS),
                  config.get("fix_release_days", FIX_DAYS))
    history.mkdir(parents=True, exist_ok=True)
    (history / "REPORT.md").write_text(text, encoding="utf-8")
    print(f"Wrote {history / 'REPORT.md'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
