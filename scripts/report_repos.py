"""The overview's sizes and totals, and the section per repository and artifact of REPORT.md, from the index and each
latest metrics.json. Split from report.py (#186).
"""

from __future__ import annotations

import json
import statistics
from collections.abc import Sequence
from datetime import datetime, timezone
from pathlib import Path

from report_advisories import Current, advisories_long, advisories_short, current_long
from report_security import scorecard_long
from report_text import NM, cell, count_text, coverage_text, extra_text, gates_text, label, lighthouse_long, num, tests_text
from timestamps import instant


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


def issues_text(index: dict | None, repo: str) -> str:
    """The Open issues cell: the count the index read for the repository, or not measured (#75)."""
    count = ((index or {}).get("repos", {}).get(repo) or {}).get("metrics", {}).get("open_issues")
    return NM if count is None else num(count)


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

    tests, covered, sizes, scores, issues = [], [], [], [], []
    left: dict[str, list[str]] = {"Coverage leaves out": [], "Tests leave out": [], "Size leaves out": [],
                                  "Open issues leaves out": [], "Scorecard leaves out": []}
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
        count = ((index or {}).get("repos", {}).get(r) or {}).get("metrics", {}).get("open_issues")
        if count is not None:
            issues.append(count)
        else:
            left["Open issues leaves out"].append(short(r))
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
    opened = f"{num(sum(issues))} <sub>{over(len(issues))}</sub>" if issues else NM
    scorecard = f"{statistics.fmean(scores):.1f} <sub>mean, not a ranking, {over(len(scores))}</sub>" if scores else NM
    row = f"| **Total** | | | {coverage} | {tested} | {size} | {opened} | | {scorecard} | |"

    note = ("Total: each repository counted once. Coverage is each repository's coverage weighted by its Size (for an "
            "artifact standing in for its repository, the lines in its packages), not covered lines over all lines, which metrics.json does not carry yet (an average of percentages "
            "is not coverage, docs/adr/0004-artifact-and-packages.md). Tests, Size and Open issues are sums. Scorecard is a mean, "
            "not a ranking: each repository's score is computed over a different set of checks. A repository that "
            "does not measure a column is left out of that total, never counted as 0.")
    note += "".join(f" {n}." for n in notes)
    note += "".join(f" {k} {', '.join(v)}." for k, v in left.items() if v)
    return row, note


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
