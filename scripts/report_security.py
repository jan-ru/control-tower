"""The Security section of REPORT.md: current advisories, OpenSSF Scorecard and secret scanning per repository, and
the secrets' lines under Needs attention. Split from report.py (#186).
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

from flags import Flag, Value
from report_advisories import Current, advisories_short, advisories_table, current_short
from report_text import NM, cell, label, num
from timestamps import instant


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


def secrets_flags(docs: list[dict]) -> list[Flag]:
    """🔴 once per repository whose newest measurement with `secrets_found` counts any (ADR-0011).

    The scan covers the whole tree, so every artifact of a repository carries the same count for the same tag;
    the newest measurement stands for the repository.
    """
    newest: dict[str, dict] = {}
    for d in docs:
        if "secrets_found" in d.get("security", {}) and (
                d["repo"] not in newest or instant(d["measured_at"]) > instant(newest[d["repo"]]["measured_at"])):
            newest[d["repo"]] = d
    return [Flag("🔴", "secrets", repo, None, (f"{num(n)} {'secret' if n == 1 else 'secrets'} found in the files at ",
                                              Value(d["ref"].removeprefix("refs/tags/")), " (gitleaks)"))
            for repo, d in sorted(newest.items()) if (n := d["security"]["secrets_found"])]
