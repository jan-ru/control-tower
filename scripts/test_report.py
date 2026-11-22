"""Tests for scripts/report.py. Standard library only:  python3 -m unittest discover -s scripts"""

import json
import contextlib
import io
import sys
import tempfile
import unittest
from unittest import mock
from datetime import datetime, timedelta, timezone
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

    # --- release status (docs/adr/0007-release-status.md) ---

    def store_releases(self, repo="jan-ru/cap-tools", *releases, branch="main", checked_at="2026-11-20T06:30:00Z", missing=()):
        path = self.history / repo / "releases.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"repo": repo, "branch": branch, "checked_at": checked_at, "releases": list(releases),
                                    **({"missing_metrics": list(missing)} if missing else {})}),
                        encoding="utf-8")

    def release(self, published_at="2026-11-15T10:00:00Z", tag="2026.11.15", **over) -> dict:
        data = {"tag": tag, "published_at": published_at, "url": f"https://github.com/jan-ru/cap-tools/releases/tag/{tag}",
                "commits_since": 12, "counted": "repository"}
        data.update(over)
        return data

    def releases_section(self, text):
        return text.split("## Releases")[1].split("\n## ")[0]

    def test_the_releases_table_shows_tag_date_age_and_the_commits_with_their_basis(self):
        self.store_releases("jan-ru/finance-tools",
                            self.release(tag="2026.11.15", commits_since=68),
                            self.release("2026-11-12T08:00:00Z", tag="edu-2026.11.12", artifact="education", commits_since=12, counted="paths"))
        section = self.releases_section(self.render())
        self.assertIn("| Repository | Release | Published | Age | Commits since |", section)
        self.assertIn("| finance-tools | [2026.11.15](https://github.com/jan-ru/cap-tools/releases/tag/2026.11.15) | 2026-11-15 | 5 days | "
                      "68 <sub>whole repository</sub> |", section)
        self.assertIn("| finance-tools · education | [edu-2026.11.12](https://github.com/jan-ru/cap-tools/releases/tag/edu-2026.11.12) | "
                      "2026-11-12 | 8 days | 12 <sub>in its packages</sub> |", section)

    def test_an_age_of_one_day_is_singular(self):
        self.store_releases("jan-ru/cap-tools", self.release("2026-11-19T12:00:00Z"))
        self.assertIn("| 2026-11-19 | 1 day | ", self.releases_section(self.render()))

    def test_a_package_with_no_path_is_shown_beside_the_repository_count(self):
        self.store_releases("jan-ru/finance-tools", self.release(artifact="education", unmatched=["a", "b|c"]))
        self.assertIn("12 <sub>whole repository</sub> <sub>no path for: a, b\\|c</sub> |", self.releases_section(self.render()))

    def test_no_release_and_not_collected_yet_are_different_rows(self):
        self.store_releases("jan-ru/cap-tools")
        section = self.releases_section(self.render())
        self.assertIn("| cap-tools | _no release_ | | | |", section)
        self.assertIn("| my-svelte-app | _not collected yet_ | | | |", section)
        self.assertIn("| finance-tools | _not collected yet_ | | | |", section)
        for repo, only in (("cap-tools", "_no release_"), ("my-svelte-app", "_not collected yet_"), ("finance-tools", "_not collected yet_")):
            rows = [row for row in section.splitlines() if row.startswith(f"| {repo} |")]
            self.assertEqual(len(rows), 1, rows)  # one row each, and only the one status
            self.assertIn(only, rows[0])
            self.assertNotIn("_no release_" if only != "_no release_" else "_not collected yet_", rows[0])

    def test_the_releases_section_comes_after_the_overview_and_before_the_sections(self):
        self.store(measurement())
        text = self.render()
        self.assertLess(text.index("## Overview"), text.index("## Releases"))
        self.assertLess(text.index("## Releases"), text.index("## cap-tools"))

    def test_a_release_older_than_the_setting_is_flagged_at_29_days_and_not_at_28(self):
        self.store_releases("jan-ru/cap-tools", self.release("2026-10-23T12:00:00Z", tag="v1", commits_since=7))  # 28 days
        self.assertNotIn("last release", self.attention(self.render()))
        self.store_releases("jan-ru/cap-tools", self.release("2026-10-22T12:00:00Z", tag="v1", commits_since=7))  # 29 days
        self.assertIn("⏰ **cap-tools**: last release v1 was 29 days ago, 7 commits since", self.attention(self.render()))
        # 28 days 23 hours is 28 whole days: not overdue, and shown as 28.
        self.store_releases("jan-ru/cap-tools", self.release("2026-10-22T13:00:00Z", tag="v1", commits_since=7))
        text = self.render()
        self.assertNotIn("last release", self.attention(text))
        self.assertIn("| 2026-10-22 | 28 days |", self.releases_section(text))

    def test_a_status_checked_more_than_a_day_ago_says_so_in_every_row_of_its_source(self):
        # exactly 24 hours is not more than a day; 24 hours and a minute is.
        for checked_at, expected in (("2026-11-19T12:00:00Z", False), ("2026-11-19T11:59:00Z", True), ("2026-11-17T11:00:00Z", True)):
            with self.subTest(checked_at=checked_at):
                self.store_releases("jan-ru/cap-tools", self.release(), self.release(artifact="edu", tag="e1"), checked_at=checked_at)
                self.store_releases("jan-ru/my-svelte-app", checked_at=checked_at)
                section = self.releases_section(self.render())
                self.assertEqual(section.count("checked "), 3 if expected else 0)  # two rows and the empty row
                if checked_at == "2026-11-19T11:59:00Z":
                    self.assertIn("<sub>checked 1 day ago</sub>", section)  # singular, not "1 days"
        self.assertIn("<sub>checked 3 days ago</sub> |", section)
        self.assertIn("| my-svelte-app | _no release_ | | | <sub>checked 3 days ago</sub> |", section)
        self.assertIn("<sub>whole repository</sub> <sub>checked 3 days ago</sub> |", section)

    def missing(self, tag, published_at="2026-11-15T19:54:00Z") -> dict:
        return {"tag": tag, "published_at": published_at, "url": f"https://github.com/jan-ru/finance-tools/releases/tag/{tag}"}

    def test_a_pre_split_release_adds_nothing_and_finance_is_flagged_by_its_own_age_only(self):
        # The collector ignored 2026.09.01 (older than the first stored file), so only finance is stored.
        self.store_releases("jan-ru/finance-tools", self.release("2026-10-01T10:00:00Z", tag="2026.10.01", artifact="finance"))
        text = self.render()
        self.assertIn("⏰ **finance-tools · finance**: last release 2026.10.01 was 50 days ago", self.attention(text))
        self.assertNotIn("no metrics.json", text)
        self.assertNotIn("published no metrics.json", self.attention(text))

    def test_a_release_without_metrics_json_is_flagged_and_listed_in_one_row(self):
        self.store_releases("jan-ru/finance-tools", self.release("2026-11-15T19:43:00Z", tag="2026.11.15", artifact="finance"),
                            missing=[self.missing("edu-2026.11.16", "2026-11-16T19:54:00Z"), self.missing("edu-2026.11.15")])
        text = self.render()
        flags = self.attention(text)
        self.assertIn("⚪ **finance-tools**: release edu-2026.11.16 published no metrics.json", flags)
        self.assertIn("⚪ **finance-tools**: release edu-2026.11.15 published no metrics.json", flags)
        self.assertNotIn("last release", flags)  # finance is 5 days old
        rows = [r for r in self.releases_section(text).splitlines() if "no metrics.json" in r]
        self.assertEqual(rows, ["| finance-tools | _no metrics.json_: "
                                "[edu-2026.11.16](https://github.com/jan-ru/finance-tools/releases/tag/edu-2026.11.16), "
                                "[edu-2026.11.15](https://github.com/jan-ru/finance-tools/releases/tag/edu-2026.11.15) | | | |"])

    def test_a_source_with_only_missing_releases_is_not_also_no_release(self):
        self.store_releases("jan-ru/finance-tools", missing=[self.missing("edu-1")])
        self.assertNotIn("_no release_", [r for r in self.releases_section(self.render()).splitlines() if r.startswith("| finance-tools")][0])

    def test_the_missing_row_says_when_the_status_is_frozen(self):
        self.store_releases("jan-ru/finance-tools", self.release(artifact="finance"), missing=[self.missing("edu-1")],
                            checked_at="2026-11-17T11:00:00Z")
        self.assertIn("| | | <sub>checked 3 days ago</sub> |", [r for r in self.releases_section(self.render()).splitlines()
                                                             if "no metrics.json" in r][0])

    def test_a_repository_with_only_repository_level_releases_is_still_flagged(self):
        self.store_releases("jan-ru/finance-tools", self.release("2026-10-22T12:00:00Z", tag="v1"))  # 29 days
        text = self.render()
        self.assertIn("**finance-tools**: last release v1 was 29 days ago", self.attention(text))
        self.assertNotIn("_no metrics.json_", text)
        self.assertNotIn("published no metrics.json", text)

    def test_the_overdue_setting_is_a_parameter(self):
        self.store_releases("jan-ru/cap-tools", self.release("2026-11-10T12:00:00Z", tag="v1"), self.release("2026-11-09T12:00:00Z", tag="e1", artifact="edu"))
        text = report.render(self.history, SOURCES, NOW, overdue_days=10)
        self.assertNotIn("**cap-tools**: last release v1", self.attention(text))  # 10 days
        self.assertIn("**cap-tools · edu**: last release e1 was 11 days ago", self.attention(text))

    def test_no_release_and_not_collected_are_never_flagged(self):
        self.store_releases("jan-ru/cap-tools")
        self.assertNotIn("release", self.attention(self.render()))

    def test_releases_json_is_not_a_measurement_for_the_trends(self):
        self.store_releases("jan-ru/cap-tools", self.release())
        self.store(measurement(quality={"coverage_pct": 97.5}))
        self.assertIn("one so far: cap-tools.", self.render())

    def test_main_reads_the_overdue_setting_and_defaults_to_28(self):
        for config, days, flagged in (('release_overdue_days = 10\n', 15, True), ('release_overdue_days = 10\n', 10, False),
                                      ('', 29, True), ('', 28, False)):
            with self.subTest(config=config, days=days), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                (root / "sources.toml").write_text(config + '[[source]]\nrepo = "jan-ru/cap-tools"\nkind = "release"\n', encoding="utf-8")
                history = root / "history"
                self.history = history
                self.store_releases("jan-ru/cap-tools", self.release(
                    (datetime.now(timezone.utc) - timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%SZ"), tag="v1"))
                with mock.patch.object(report, "ROOT", root), mock.patch.object(sys, "argv", ["report.py", str(history)]), contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(report.main(), 0)
                text = (history / "REPORT.md").read_text(encoding="utf-8")
                self.assertEqual(f"last release v1 was {days} days ago" in self.attention(text), flagged)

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
