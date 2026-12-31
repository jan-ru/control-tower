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
are named under the list, not counted. Advisories against development tools that the collector counted apart
(`development`, docs/adr/0049-development-tools-apart.md) stand beside the product's count, which alone sets the mark,
and in a list of their own; only a critical one is flagged.

This module assembles the page and its Needs attention list; each section is its own module (#186): report_repos
(overview sizes, the section per repository), report_security, report_advisories, report_releases, report_schedules,
report_performance, report_trends, report_dependencies, report_nonconformance and report_availability, with the shared cells in report_text.

Standard library only, Python 3.14+.
"""

from __future__ import annotations

import json
import sys
from collections import Counter
from collections.abc import Collection, Sequence
from datetime import datetime, timezone
from pathlib import Path

import sources as sources_toml
from flags import Code, Flag, Name, Part, Value
from report_advisories import Current, advisories_short, current_flags, current_short, read_advisories
from report_availability import availability_flags, availability_section, read_availability
from report_dependencies import dependencies_section, third_party_line
from report_nonconformance import nonconformance_section
from report_performance import performance_section, read_deliveries
from report_releases import read_releases, releases_section
from report_repos import issues_text, read_index, section, size_text, total_lines
from report_schedules import read_schedules, schedule_flags, schedules_section
from report_security import scorecard_short, secrets_flags, security_section
from report_text import coverage_text, gates_text, label, lighthouse_short, num, tests_text
from report_trends import run_lines, trends
from timestamps import instant

ROOT = Path(__file__).resolve().parent.parent


SCHEMA_URL = "https://github.com/jan-ru/control-tower/blob/main/schema/metrics.v1.schema.json"


STALE_DAYS = 7


OVERDUE_DAYS = 28  # the default of `release_overdue_days` in sources.toml


GRACE_DAYS = 14  # the default of `advisory_grace_days` in sources.toml


WINDOW_DAYS = 90  # the default of `dora_window_days` in sources.toml


FIX_DAYS = 2  # the default of `fix_release_days` in sources.toml


def attention(docs: list[dict], silent: list[str], now: datetime, releases: list[dict] | None = None, overdue_days: int = OVERDUE_DAYS,
              without_metrics: list[dict] | None = None, current: dict[tuple[str, str | None], Current] | None = None,
              without_sbom: list[dict] | None = None, grace_days: int = GRACE_DAYS, unread: Collection[str] = ()) -> list[Flag]:
    flags = current_flags(current or {}, now, grace_days) + secrets_flags(docs)
    for d in docs:
        def flag(mark: str, area: str, *parts: Part) -> None:
            flags.append(Flag(mark, area, d["repo"], d.get("artifact"), parts))

        v = d.get("security", {}).get("vulnerabilities")
        if v and (v["critical"] or v["high"]) and "counts" not in (current or {}).get((d["repo"], d.get("artifact")), {}):  # osv's count replaces it
            flag("🔴", "advisories", f"{v['critical']} critical and {v['high']} high advisories (", Name(v["scanner"]), ")")
        failed = [g["name"] for g in d.get("gates", []) if not g["passed"]]
        if failed:
            flag("❌", "quality", f"{'gate' if len(failed) == 1 else 'gates'} failed: ", Name(", ".join(failed)))
        t = d.get("quality", {}).get("tests")
        if t and t["failed"]:
            flag("❌", "quality", f"{num(t['failed'])} {'test' if t['failed'] == 1 else 'tests'} failed")
        age = (now - instant(d["measured_at"])).days
        if age > STALE_DAYS and "measurements" not in unread:  # a newer one may be among what was not read
            flag("⏳", "measurement", f"last measured {age} days ago")
    for r in releases or []:
        age = (now - instant(r["published_at"])).days
        if age > overdue_days:
            flags.append(Flag("⏰", "releases", r["repo"], r.get("artifact"), (
                "last release ", Value(r["tag"]), f" was {age} days ago, {num(r['commits_since'])} commits since")))
    for m in without_metrics or []:
        flags.append(Flag("⚪", "releases", m["repo"], None, ("release ", Value(m["tag"]), " published no metrics.json")))
    for m in without_sbom or []:
        flags.append(Flag("⚪", "releases", m["repo"], None, ("release ", Value(m["tag"]), " published no sbom.cdx.json")))
    for repo in silent:
        flags.append(Flag("⚪", "measurement", repo, None, ("listed in ", Code("sources.toml"), ", nothing published yet")))
    return flags


def read_measurements(history: Path) -> tuple[list[dict], list[dict]]:
    """(latest.json's entries in file order, the measurement each names)."""
    latest = json.loads((history / "latest.json").read_text(encoding="utf-8")) if (history / "latest.json").exists() else []
    entries = sorted(latest, key=lambda e: e["file"])
    return entries, [json.loads((history / e["file"]).read_text(encoding="utf-8")) for e in entries]


def silent_sources(listed: list[str], docs: list[dict]) -> list[str]:
    reporting = {d["repo"] for d in docs}
    return [r for r in listed if r not in reporting]


def all_flags(history: Path, sources: list[dict], now: datetime, overdue_days: int, grace_days: int, *,
              unread: Collection[str] = (), schedules: dict | None = None) -> list[Flag]:
    """Everything under Needs attention, in the page's order, from what is stored. With "measurements" among the `unread`
    parts, a source without any is not said to have published none, and no measurement is said to be the last.
    `schedules` replaces the stored schedules.json."""
    listed = [s["repo"] for s in sources]
    _, docs = read_measurements(history)
    releases = read_releases(history, listed)
    released = [e for checked in releases.values() for e in (checked[1] if checked else [])]
    without_metrics = [m for checked in releases.values() for m in (checked[2] if checked else [])]
    current, without_sbom = read_advisories(history, listed)
    silent = [] if "measurements" in unread else silent_sources(listed, docs)
    flags = attention(docs, silent, now, released, overdue_days, without_metrics, current,
                      without_sbom, grace_days, unread)
    flags += schedule_flags(schedules or read_schedules(history))
    flags += availability_flags(read_availability(history, listed), now)
    return flags


def not_read_lines(not_read: Sequence[dict]) -> list[str]:
    return list(dict.fromkeys(f"- {n['part'].replace('_', ' ')}: {n['why']}" for n in not_read))


def render(history: Path, sources: list[dict], now: datetime, overdue_days: int = OVERDUE_DAYS, grace_days: int = GRACE_DAYS,
           window_days: int = WINDOW_DAYS, fix_days: int = FIX_DAYS, *, single: bool = False, not_read: Sequence[dict] = ()) -> str:
    """The page. `single`: for one repository's report of itself, without what needs several repositories or days (the
    run's times, the Total row, the graph, the trends). `not_read` (that report's own list) is named at the top, and a
    section that would show such a part as empty is left out."""
    entries, docs = read_measurements(history)
    listed = [s["repo"] for s in sources]
    silent = silent_sources(listed, docs)

    out = ["# System health", ""]
    unread = {n["part"] for n in not_read}
    reporting = "" if "measurements" in unread else f"{len(listed) - len(silent)} of {len(listed)} sources reporting · "
    out += [f"Generated {now:%Y-%m-%d %H:%M} UTC · {reporting}format [v1]({SCHEMA_URL})", ""]
    if not single:
        out += run_lines(history)
    if not_read:
        out += ["## Not read", "", *not_read_lines(not_read), ""]

    releases = read_releases(history, listed)
    current, _ = read_advisories(history, listed)
    schedules = read_schedules(history)
    probes = read_availability(history, listed)
    deliveries = read_deliveries(history, listed)
    flags = all_flags(history, sources, now, overdue_days, grace_days, unread=unread)
    nothing = "Nothing in what was read." if not_read else "Nothing."
    out += ["## Needs attention", "", *([f"- {f.markdown()}" for f in flags] or [nothing]), ""]

    index = read_index(history)
    artifacts = Counter(d["repo"] for d in docs)
    out += ["## Overview", "",
            "| Repository | Measured | Gates | Coverage | Tests | Size | Open issues | Advisories | Scorecard | Lighthouse |",
            "|---|---|---|---|---|---|---|---|---|---|"]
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
                   f"{coverage_text(q)} | {tests_text(q)} | {size} | {issues_text(index, d['repo'])} | {advisories} | {scorecard_short(s)} | {lighthouse_short(p)} |")
    for repo in silent:
        out.append(f"| {repo.split('/')[1]} | {'_not read_' if 'measurements' in unread else '_nothing published yet_'} | | | | {size_text(index, repo, None)} | {issues_text(index, repo)} | | | |")
    total, total_note = total_lines(docs, listed, index)
    if not single:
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
            "Open issues: issues, not pull requests, open on the default branch's repository when the index was last built. "
            "Size: non-blank lines of code without tests, counted on the default branch at the commit shown, not at the "
            "release like the other columns (docs/adr/0035-size-is-lines-of-code-without-tests.md)." + "".join(f" {n}" for n in note) + "</sub>", "",
            *([] if single else [f"<sub>{total_note}</sub>", ""])]

    if index or "counts" not in unread:
        out += nonconformance_section(index)
    out += availability_section(probes, now)

    if not single:
        out += dependencies_section(history) + third_party_line(history)

    out += releases_section(releases, now)
    out += schedules_section(schedules, now)
    if deliveries or "delivery" not in unread:
        out += performance_section(deliveries, docs, now, window_days, fix_days)
    if docs or "measurements" not in unread:
        out += security_section(history, docs, [Path(e["file"]).parent.as_posix() for e in entries], current, now)

    for d in docs:
        out += section(d, current.get((d["repo"], d.get("artifact"))), now)
    if not single:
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
