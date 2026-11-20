"""Tests for scripts/report.py. Standard library only:  python3 -m unittest discover -s scripts"""

import json
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

import collect
import report

NOW = datetime(2026, 11, 20, 12, 0, tzinfo=timezone.utc)
SOURCES = [{"repo": "jan-ru/cap-tools"}, {"repo": "jan-ru/my-svelte-app"}, {"repo": "jan-ru/finance-tools"}]


def measurement(repo="jan-ru/cap-tools", commit="a" * 40, measured_at="2026-11-20T10:05:00Z", **over) -> dict:
    data = {"schema_version": 1, "repo": repo, "commit": commit, "ref": "refs/heads/main", "measured_at": measured_at}
    data.update(over)
    return data


class Report(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.history = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def store(self, *docs):
        for data in docs:
            path = collect.target(self.history, data)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(data), encoding="utf-8")
        collect.write_latest(self.history)

    def render(self, now=NOW):
        return report.render(self.history, SOURCES, now)

    def attention(self, text):
        return text.split("## Needs attention")[1].split("## Overview")[0]

    def test_an_omitted_field_is_not_measured_and_zero_is_zero(self):
        self.store(measurement(quality={"lint_errors": 0}))
        text = self.render()
        self.assertIn("| Lint errors | 0 |", text)
        self.assertIn(f"| Type errors | {report.NM} |", text)
        self.assertIn(f"| Coverage | {report.NM} |", text)

    def test_sources_that_published_nothing_are_flagged_and_listed(self):
        self.store(measurement())
        text = self.render()
        self.assertIn("1 of 3 sources reporting", text)
        self.assertIn("**finance-tools**: listed in `sources.toml`, nothing published yet", self.attention(text))
        self.assertIn("| finance-tools | _nothing published yet_ |", text)

    def test_critical_or_high_advisories_are_flagged_with_their_scanner(self):
        vulns = {"scanner": "npm-audit", "critical": 0, "high": 3, "medium": 1}
        self.store(measurement(security={"vulnerabilities": vulns}))
        text = self.render()
        self.assertIn("**cap-tools**: 0 critical and 3 high advisories (npm-audit)", self.attention(text))
        self.assertIn("0 critical · 3 high · 1 medium · low _not measured_ <sub>npm-audit</sub>", text)

    def test_no_advisories_is_not_flagged(self):
        self.store(measurement(security={"vulnerabilities": {"scanner": "osv-scanner", "critical": 0, "high": 0}}))
        self.assertNotIn("cap-tools", self.attention(self.render()))

    def test_failed_gates_and_tests_are_flagged(self):
        self.store(measurement(gates=[{"name": "lint", "passed": True}, {"name": "build", "passed": False}],
                               quality={"tests": {"passed": 9, "failed": 1}}))
        flags = self.attention(self.render())
        self.assertIn("**cap-tools**: gate failed: build", flags)
        self.assertIn("**cap-tools**: 1 test failed", flags)

    def test_a_measurement_older_than_a_week_is_flagged(self):
        self.store(measurement(measured_at="2026-11-10T10:00:00Z"))
        self.assertIn("**cap-tools**: last measured 10 days ago", self.attention(self.render()))
        self.store(measurement(commit="b" * 40, measured_at="2026-11-14T10:00:00Z"))
        self.assertNotIn("last measured", self.attention(self.render()))

    def test_nothing_to_flag_says_so(self):
        sources = [{"repo": "jan-ru/cap-tools"}]
        self.store(measurement())
        self.assertIn("Nothing.", self.attention(report.render(self.history, sources, NOW)))

    def test_artifacts_are_shown_separately(self):
        self.store(measurement(repo="jan-ru/finance-tools", artifact="finance"),
                   measurement(repo="jan-ru/finance-tools", artifact="education"))
        text = self.render()
        self.assertIn("## finance-tools · education", text)
        self.assertIn("## finance-tools · finance", text)
        self.assertIn("| **finance-tools · finance** |", text)
        self.assertIn("1 of 3 sources reporting", text)  # one repository, two artifacts
        self.assertIn("No coverage measured yet.", text)

    def test_a_package_with_only_its_name_is_not_measured(self):
        self.store(measurement(packages=[{"name": "shared/logger"},
                                         {"name": "cap_aas", "quality": {"coverage_pct": 81.44}}]))
        text = self.render()
        self.assertIn(f"| shared/logger | {report.NM} | {report.NM} |  |", text)
        self.assertIn("| cap_aas | 81.4 % |", text)
        self.assertIn("| Package | Coverage | Tests | Extra |", text)

    def test_package_advisories_get_a_column_when_any_package_has_them(self):
        vulns = {"scanner": "pip-audit", "critical": 1, "high": 0}
        self.store(measurement(packages=[{"name": "fintran", "security": {"vulnerabilities": vulns}}, {"name": "edu"}]))
        text = self.render()
        self.assertIn("| fintran | _not measured_ | _not measured_ | 🔴 1 critical, 0 high <sub>pip-audit</sub> |", text)
        self.assertIn(f"| edu | {report.NM} | {report.NM} | {report.NM} |", text)

    def test_text_from_a_file_cannot_break_a_table(self):
        self.store(measurement(extra={"note": "a | b"}, gates=[{"name": "x|y", "passed": True},
                                                                {"name": "z", "passed": True}]))
        text = self.render()
        self.assertIn("note a \\| b", text)
        self.assertIn("- ✅ x\\|y", text)

    def test_a_trend_needs_two_measurements_with_coverage(self):
        self.store(measurement(quality={"coverage_pct": 97.5}))
        text = self.render()
        self.assertNotIn("```mermaid", text)
        self.assertIn("one so far: cap-tools.", text)

    def test_a_trend_shows_coverage_in_time_order(self):
        self.store(measurement(commit="b" * 40, measured_at="2026-11-19T10:00:00Z", quality={"coverage_pct": 98}),
                   measurement(commit="a" * 40, measured_at="2026-11-18T10:00:00Z", quality={"coverage_pct": 97.5}),
                   measurement(commit="c" * 40, measured_at="2026-11-20T10:00:00Z"))
        text = self.render()
        self.assertIn('x-axis ["11-18", "11-19"]', text)
        self.assertIn("line [97.5, 98]", text)
        self.assertIn('y-axis "coverage %" 95 --> 99', text)

    def test_two_measurements_on_one_day_get_their_time(self):
        self.store(measurement(commit="a" * 40, measured_at="2026-11-20T08:00:00+02:00", quality={"coverage_pct": 90}),
                   measurement(commit="b" * 40, measured_at="2026-11-20T09:30:00Z", quality={"coverage_pct": 91}))
        self.assertIn('x-axis ["11-20 06:00", "11-20 09:30"]', self.render())

    def test_an_empty_history_renders(self):
        text = self.render()
        self.assertIn("0 of 3 sources reporting", text)
        self.assertTrue(text.endswith("\n"))

    def test_the_real_examples_render(self):
        for path in sorted((collect.ROOT / "examples" / "valid").glob("*.json")):
            data = json.loads(path.read_text(encoding="utf-8"))
            with self.subTest(path.name), tempfile.TemporaryDirectory() as tmp:
                history = Path(tmp)
                target = collect.target(history, data)
                target.parent.mkdir(parents=True)
                target.write_text(json.dumps(data), encoding="utf-8")
                collect.write_latest(history)
                self.assertIn(f"## {report.label(data)}", report.render(history, SOURCES, NOW))


if __name__ == "__main__":
    unittest.main()
