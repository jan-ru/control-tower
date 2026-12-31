"""control-tower's own metrics.json, format v1 (docs/adr/0003-metrics-format-v1.md), from the reports its metrics
workflow (.github/workflows/metrics.yml) leaves in one directory. The collector pulls it like any other source's
(sources.toml, kind "artifact"): control-tower is measured by the rules it applies to the others.

Three packages (docs/adr/0004-artifact-and-packages.md), each figure read from a report that may be missing, or be no
JSON, or be an audit that counted nothing; each leaves the figure out (not measured, never 0):

- `scripts`, the collector and the report: tests from unittest.json (scripts/unittest_json.py), line coverage from
  coverage.json (coverage.py's JSON report, test files omitted).
- the pnpm packages, `github-config` (docs/adr/0012-github-config-as-code.md) and `report-app`
  (docs/specs/report-app.md): tests from vitest.json (Vitest's JSON reporter), line coverage from
  vitest-coverage/coverage-summary.json (@vitest/coverage-v8's json-summary report, every file under src/), advisories
  from pnpm-audit.json (`pnpm audit --json`, scanner `pnpm-audit`; pnpm's `moderate` is the format's `medium`).
  report-app's three are in report-app/.

The repository's tests are the three packages' together. Its coverage is computed over every measured line of all
three, covered lines over all lines, never an average of the percentages (ADR-0004); with any coverage report missing
it is left out, as a figure over part of them would claim more than was measured. Its advisories are the two pnpm
packages' audits added up, and are left out when either is missing (the scripts are standard library only); each
package keeps its own. The gates are given as --gate NAME=OUTCOME, a step's outcome; `success` passed, anything else
did not.

The secrets found are given as --secrets-found N, the count gitleaks found in the files tracked at the measured commit
(docs/adr/0011-secret-scanning.md). It is the repository's, written in the top-level `security` object and never in a
package's (ADR-0005). Empty, which is what a failed scan leaves, means not measured: the field is left out, never 0.

Usage: python3 scripts/self_metrics.py REPORTS [--gate NAME=OUTCOME ...] [--secrets-found N] > metrics.json
The commit, ref and run come from GitHub Actions' environment (GITHUB_REPOSITORY, GITHUB_SHA, GITHUB_REF,
GITHUB_HEAD_REF on a pull request, GITHUB_SERVER_URL, GITHUB_RUN_ID).

Standard library only, Python 3.14+.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from collections.abc import Mapping
from datetime import datetime, timezone
from pathlib import Path


VITEST_COVERAGE = "vitest-coverage/coverage-summary.json"
PNPM_PACKAGES = {"github-config": "", "report-app": "report-app/"}  # each with the directory of its reports


def read(reports: Path, name: str) -> dict | None:
    """The report, or None (not measured) when it is missing or no JSON object: a broken step may leave it empty or half
    written."""
    try:
        report = json.loads((reports / name).read_text(encoding="utf-8"))
    except (FileNotFoundError, ValueError):
        return None
    return report if isinstance(report, dict) else None


def vitest_tests(report: dict) -> dict[str, int]:
    return {"passed": report["numPassedTests"], "failed": report["numFailedTests"],
            "skipped": report.get("numPendingTests", 0) + report.get("numTodoTests", 0)}


def lines(covered: int, total: int) -> tuple[int, int] | None:
    """(covered, total) lines, or None when nothing was measured."""
    return (covered, total) if total > 0 else None


def pnpm_vulnerabilities(report: dict) -> dict | None:
    """None when the audit counted nothing, as when the registry did not answer: pnpm then writes only an `error`."""
    found = report.get("metadata", {}).get("vulnerabilities")
    if found is None:
        return None
    return {"scanner": "pnpm-audit", "critical": found.get("critical", 0), "high": found.get("high", 0),
            "medium": found.get("moderate", 0), "low": found.get("low", 0)}


def ref(env: Mapping[str, str]) -> str:
    """GITHUB_REF; on a pull request, whose ref is refs/pull/N/merge and outside the format, its head branch instead.

    A pull request's file is only built and checked against the schema, never uploaded (metrics.yml), so the ref need
    only have the format's shape; the commit stays the merge commit that was measured.
    """
    if env["GITHUB_REF"].startswith("refs/pull/") and env.get("GITHUB_HEAD_REF"):
        return f"refs/heads/{env['GITHUB_HEAD_REF']}"
    return env["GITHUB_REF"]


def compose(reports: Mapping[str, dict | None], gates: list[tuple[str, str]], env: Mapping[str, str], now: datetime,
            secrets_found: int | None = None) -> dict:
    """metrics.json from the reports by file name (None: missing), the gates as (name, outcome), the CI environment and
    the secrets gitleaks found in the tree (None: not measured)."""
    scripts = {}
    scripts_lines = None
    if reports.get("unittest.json") is not None:
        scripts["tests"] = reports["unittest.json"]
    if reports.get("coverage.json") is not None:
        totals = reports["coverage.json"]["totals"]
        scripts["coverage_pct"] = round(totals["percent_covered"], 1)
        scripts_lines = lines(totals["covered_lines"], totals["num_statements"])
    measured, covered_lines, audits = [scripts], [scripts_lines], []
    packages = [{"name": "scripts", **({"quality": scripts} if scripts else {})}]
    for name, directory in PNPM_PACKAGES.items():
        quality, package_lines, package = {}, None, {"name": name}
        if (vitest := reports.get(f"{directory}vitest.json")) is not None:
            quality["tests"] = vitest_tests(vitest)
        if (coverage := reports.get(directory + VITEST_COVERAGE)) is not None:
            total = coverage["total"]["lines"]
            package_lines = lines(total["covered"], total["total"])
            if package_lines:
                quality["coverage_pct"] = round(100 * package_lines[0] / package_lines[1], 1)
        if quality:
            package["quality"] = quality
        audit = reports.get(f"{directory}pnpm-audit.json")
        if audit is not None and (vulnerabilities := pnpm_vulnerabilities(audit)) is not None:
            package["security"] = {"vulnerabilities": vulnerabilities}
        measured.append(quality)
        covered_lines.append(package_lines)
        audits.append(package.get("security", {}).get("vulnerabilities"))
        packages.append(package)
    doc: dict = {
        "schema_version": 1,
        "repo": env["GITHUB_REPOSITORY"],
        "commit": env["GITHUB_SHA"],
        "ref": ref(env),
        "measured_at": now.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    if env.get("GITHUB_RUN_ID"):
        doc["source"] = {"run_url": f"{env.get('GITHUB_SERVER_URL', 'https://github.com')}/{env['GITHUB_REPOSITORY']}"
                                    f"/actions/runs/{env['GITHUB_RUN_ID']}"}
    tests = [q["tests"] for q in measured if "tests" in q]
    if tests:
        doc["quality"] = {"tests": {k: sum(t.get(k, 0) for t in tests) for k in ("passed", "failed", "skipped")}}
    if all(covered_lines):
        covered, total = map(sum, zip(*covered_lines))
        doc.setdefault("quality", {})["coverage_pct"] = round(100 * covered / total, 1)
    if all(audits):
        added = {k: sum(a[k] for a in audits) for k in ("critical", "high", "medium", "low")}
        doc["security"] = {"vulnerabilities": {"scanner": "pnpm-audit", **added}}
    if secrets_found is not None:
        doc.setdefault("security", {})["secrets_found"] = secrets_found
    if gates:
        doc["gates"] = [{"name": name, "passed": outcome == "success"} for name, outcome in gates]
    doc["packages"] = packages
    return doc


def gate(text: str) -> tuple[str, str]:
    name, sep, outcome = text.partition("=")
    if not sep or not name:
        raise argparse.ArgumentTypeError(f"not NAME=OUTCOME: {text!r}")
    return name, outcome


def secrets_count(text: str) -> int | None:
    """--secrets-found: a count of 0 or more, or None for an empty value (the scan failed: not measured)."""
    if text == "":
        return None
    if not text.isdigit():
        raise argparse.ArgumentTypeError(f"not a count: {text!r}")
    return int(text)


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("reports", type=Path)
    parser.add_argument("--gate", type=gate, action="append", default=[])
    parser.add_argument("--secrets-found", type=secrets_count, default=None)
    args = parser.parse_args(argv[1:])
    names = ["unittest.json", "coverage.json"]
    names += [d + n for d in PNPM_PACKAGES.values() for n in ("vitest.json", VITEST_COVERAGE, "pnpm-audit.json")]
    doc = compose({n: read(args.reports, n) for n in names}, args.gate, os.environ, datetime.now(timezone.utc),
                  args.secrets_found)
    print(json.dumps(doc, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
