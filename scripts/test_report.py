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
import flags
import report
import report_text
import report_trends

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

    def write_run(self, **over):
        run = {"started": "2026-11-20T11:58:08Z", "finished": "2026-11-20T12:00:00Z", "seconds": 112.0,
               "sources": [{"repo": "jan-ru/cap-tools", "metrics": 1.25, "status": 30.5},
                           {"repo": "jan-ru/finance-tools", "metrics": 2.0, "status": 78.25}],
               "url": "https://github.com/jan-ru/control-tower/actions/runs/123"}
        run.update(over)
        (self.history / "run.json").write_text(json.dumps(run), encoding="utf-8")

    def header(self, text):
        return text.split("## Needs attention")[0]

    def write_index(self, repos: dict):
        (self.history / "index.json").write_text(json.dumps({"version": 3, "repos": repos}), encoding="utf-8")

    def overview(self, text):
        return text.split("## Overview")[1].split("\n## ")[0]

    def test_the_size_is_the_whole_repository_s_lines_on_its_default_branch(self):
        self.store(measurement())
        self.write_index({"jan-ru/cap-tools": {"branch": "main", "commit": "b" * 40, "metrics": {"loc": 48210},
                                               "packages": []}})
        overview = self.overview(self.render())
        self.assertIn("| Repository | Measured | Gates | Coverage | Tests | Size | Open issues | Advisories | Scorecard | Lighthouse |",
                      overview)
        self.assertIn("| 48,210 lines <sub>main · bbbbbbb</sub> |", overview)
        self.assertIn("Size: non-blank lines of code without tests", overview)

    def test_the_overview_shows_each_repository_s_open_issues_and_their_sum(self):
        self.store(measurement())
        self.write_index({"jan-ru/cap-tools": {"metrics": {"open_issues": 12}},
                          "jan-ru/finance-tools": {"metrics": {"open_issues": 0}}})
        overview = self.overview(self.render())
        self.assertIn("| **cap-tools** |", overview)
        self.assertIn("_not measured_ | 12 | _not measured_ |", overview)  # Size, Open issues, Advisories
        self.assertIn("| finance-tools | _nothing published yet_ | | | | _not measured_ | 0 | | | |", overview)
        self.assertIn("| 12 <sub>over 2 of 3</sub> |", overview)
        self.assertIn("Open issues leaves out my-svelte-app.", overview)

    def non_conformances(self, text):
        return text.split("## Non-conformances")[1].split("\n## ")[0]

    def test_the_non_conformances_show_each_count_with_where_it_last_moved(self):
        self.store(measurement())
        self.write_index({
            "jan-ru/finance-tools": {"metrics": {"statements_untested": 4, "baseline_entries": 455, "baseline_files": 22,
                                                 "known_test_failures": 0},
                                     "changes": {"statements_untested": {"from": 2, "on": "2026-12-14"},
                                                 "known_test_failures": {"from": 3, "on": "2026-12-10"}}},
            "jan-ru/cap-tools": {"metrics": {"statements_untested": 2}},
            "jan-ru/control-tower": {"metrics": {"statements_untested": 0, "infrastructure_not_in_code": 19}}})
        section = self.non_conformances(self.render())
        self.assertIn("| Repository | `untested` statements | Ratchet baselines | Known test failures |", section)
        self.assertIn("| finance-tools | 4 <sub>▲ +2 since 2026-12-14</sub> | 455 <sub>in 22 files</sub> | "
                      "0 <sub>▼ -3 since 2026-12-10</sub> |", section)
        self.assertIn("| cap-tools | 2 | _not measured_ | _not measured_ |", section)  # never 0
        self.assertIn("Infrastructure not yet in code (control-tower): 19 entries.", section)

    def test_without_an_index_the_non_conformances_say_so(self):
        self.store(measurement())
        self.assertIn("No index yet.", self.non_conformances(self.render()))

    def probe(self, repo, *runs):
        path = self.history / repo
        path.mkdir(parents=True, exist_ok=True)
        (path / "probe.json").write_text(json.dumps({"checked_at": "2026-11-20T06:00:00Z", "runs": [
            {"id": f"probe-{i}-1", "at": at, "outcome": outcome,
             "pages": [{"path": "/", "outcome": "up" if outcome == "ok" else "down", "ms": 100},
                       {"path": "/financials", "outcome": "up", "ms": 100}]} for i, (at, outcome) in enumerate(runs)]}))

    def availability(self, text):
        return text.split("## Production availability")[1].split("\n## ")[0]

    def test_the_availability_shows_the_last_result_the_month_s_failed_days_and_the_window(self):
        self.store(measurement("jan-ru/my-svelte-app"))
        self.probe("jan-ru/my-svelte-app", ("2026-11-01T07:00:00Z", "incident"), ("2026-11-02T07:00:00Z", "ok"),
                   ("2026-11-19T07:00:00Z", "ok"), ("2026-11-20T07:00:00Z", "incident"))
        text = self.availability(self.render())
        self.assertIn("2026-11-20 07:00 UTC ❌ incident: `/` down", text)
        self.assertIn("| 2 <sub>of at most 2</sub> | 2 of 4 | 75.0 % <sub>6 of 8</sub> |", text)
        self.assertNotIn("failed its daily production check", self.render().split("## Overview")[0])

    def test_a_day_s_result_is_its_newest_run_so_a_rerun_after_a_fix_restores_the_day(self):
        self.store(measurement("jan-ru/my-svelte-app"))
        self.probe("jan-ru/my-svelte-app", ("2026-11-05T07:00:00Z", "incident"), ("2026-11-05T09:00:00Z", "ok"))
        self.assertIn("| 0 <sub>of at most 2</sub> | 1 of 1 |", self.availability(self.render()))

    def test_more_failed_days_this_month_than_the_policy_allows_is_flagged_and_other_months_do_not_count(self):
        self.store(measurement("jan-ru/my-svelte-app"))
        self.probe("jan-ru/my-svelte-app", ("2026-10-30T07:00:00Z", "incident"), ("2026-11-03T07:00:00Z", "incident"),
                   ("2026-11-04T07:00:00Z", "incident"), ("2026-11-09T07:00:00Z", "incident"))
        header = self.render().split("## Overview")[0]
        self.assertIn("🔴 **my-svelte-app**: failed its daily production check on 3 days of 2026-11 (03, 04, 09); "
                      "the Service Level Policy allows 2", header)

    def test_a_probe_without_results_is_not_measured_and_without_a_probe_there_is_no_section(self):
        self.store(measurement("jan-ru/my-svelte-app"))
        self.assertNotIn("Production availability", self.render())
        self.probe("jan-ru/my-svelte-app")
        text = self.availability(self.render())
        self.assertIn("| my-svelte-app | _no result yet_ | _not measured_ | _not measured_ | _not measured_ |", text)

    def several(self, finance, education, modules, loc=1000):
        self.store(measurement("jan-ru/finance-tools", artifact="finance", packages=[{"name": n} for n in finance]),
                   measurement("jan-ru/finance-tools", artifact="education", packages=[{"name": n} for n in education]))
        self.write_index({"jan-ru/finance-tools": {"branch": "main", "commit": "c" * 40, "metrics": {"loc": loc},
                                                   "packages": [], "modules": [{"path": p, "lines": n} for p, n in modules]}})
        return self.overview(self.render())

    def test_an_artifact_of_a_repository_with_several_counts_the_lines_of_the_modules_in_its_paths(self):
        # courses/x is not an index package, but its files are modules.
        overview = self.several(["a", "courses/x"], ["b"],
                                [("a/m.py", 10), ("b/m.py", 20), ("courses/x/s.py", 5), ("courses/xy/t.py", 99)])
        self.assertIn("| 15 lines <sub>main · ccccccc</sub> <sub>in its packages</sub> |", overview)
        self.assertIn("| 20 lines <sub>main · ccccccc</sub> <sub>in its packages</sub> |", overview)

    def test_a_module_counts_once_when_the_listed_paths_overlap_or_nest(self):
        overview = self.several(["a", "a/sub", "a"], ["."], [("a/m.py", 10), ("a/sub/n.py", 4), ("b/o.py", 1)])
        self.assertIn("| 14 lines <sub>main · ccccccc</sub> <sub>in its packages</sub> |", overview)
        self.assertIn("| 15 lines <sub>main · ccccccc</sub> <sub>in its packages</sub> |", overview)

    def test_a_listed_path_with_no_module_is_named_and_the_rest_is_still_summed(self):
        overview = self.several(["a", "gone", "nor"], ["b"], [("a/m.py", 10), ("b/m.py", 20)])
        self.assertIn("| 10 lines <sub>main · ccccccc</sub> <sub>in its packages</sub> "
                      "<sub>no path for: gone, nor</sub> |", overview)

    def test_when_no_listed_path_holds_a_module_the_whole_repository_is_shown_and_they_are_named(self):
        overview = self.several(["gone"], ["a"], [("a/m.py", 10)], loc=77)
        self.assertIn("| 77 lines <sub>main · ccccccc</sub> <sub>whole repository</sub> "
                      "<sub>no path for: gone</sub> |", overview)

    def test_an_artifact_that_lists_no_packages_in_a_repository_with_several_shows_the_whole_repository(self):
        self.store(measurement("jan-ru/finance-tools", artifact="finance"),
                   measurement("jan-ru/finance-tools", artifact="education", packages=[{"name": "a"}]))
        self.write_index({"jan-ru/finance-tools": {"branch": "main", "commit": "c" * 40, "metrics": {"loc": 50},
                                                   "modules": [{"path": "a/m.py", "lines": 10}]}})
        overview = self.overview(self.render())
        self.assertIn("| 50 lines <sub>main · ccccccc</sub> <sub>whole repository</sub> |", overview)
        self.assertIn("| 10 lines <sub>main · ccccccc</sub> <sub>in its packages</sub> |", overview)

    def test_a_repository_that_published_nothing_still_has_its_size(self):
        self.store(measurement())
        self.write_index({"jan-ru/finance-tools": {"branch": "main", "commit": "d" * 40, "metrics": {"loc": 7}}})
        self.assertIn("| finance-tools | _nothing published yet_ | | | | 7 lines <sub>main · ddddddd</sub> | _not measured_ | | | |",
                      self.overview(self.render()))

    # --- The Total row (#138) ---

    def total(self, text):
        """The Total row's cells: 0 the name, 3 coverage, 4 tests, 5 size, 7 Scorecard."""
        row = next(line for line in self.overview(text).splitlines() if line.startswith("| **Total**"))
        return [c.strip() for c in row.strip("|").split("|")]

    @staticmethod
    def q(passed, failed=0, skipped=0, coverage=None):
        quality = {"tests": {"passed": passed, "failed": failed, "skipped": skipped}}
        return quality | ({"coverage_pct": coverage} if coverage is not None else {})

    def index_loc(self, **loc):
        self.write_index({f"jan-ru/{r.replace('_', '-')}": {"branch": "main", "commit": "e" * 40, "metrics": {"loc": n}}
                          for r, n in loc.items()})

    def test_the_total_coverage_is_weighted_by_each_repository_s_size_and_labelled(self):
        self.store(measurement(quality=self.q(10, coverage=90.0)),
                   measurement("jan-ru/my-svelte-app", quality=self.q(5, coverage=60.0)))
        self.index_loc(cap_tools=3000, my_svelte_app=1000)
        row = self.total(self.render())
        # (90 * 3000 + 60 * 1000) / 4000 = 82.5; the plain mean of the two would be 75.
        self.assertEqual(row[3], "82.5 % <sub>size-weighted, over 2 of 3</sub>")
        self.assertIn("coverage weighted by its Size", self.overview(self.render()))

    def test_the_total_counts_a_repository_with_several_artifacts_once(self):
        finance = [{"name": n} for n in ("shared/a", "apps/b", "fintran")]
        education = [{"name": n} for n in ("shared/a", "apps/b")]
        self.store(measurement("jan-ru/finance-tools", artifact="finance", packages=finance,
                               quality=self.q(17000, skipped=28, coverage=92.0)),
                   measurement("jan-ru/finance-tools", artifact="education", packages=education,
                               quality=self.q(8000, skipped=1, coverage=96.0)),
                   measurement(quality=self.q(1000, coverage=80.0)))
        self.index_loc(finance_tools=9000, cap_tools=1000)
        text = self.render()
        row = self.total(text)
        self.assertEqual(row[4], "✅ 18,000 passed, 0 failed, 28 skipped <sub>over 2 of 3</sub>")
        self.assertEqual(row[3], "90.8 % <sub>size-weighted, over 2 of 3</sub>")  # (92 * 9000 + 80 * 1000) / 10000
        self.assertEqual(row[5], "10,000 lines <sub>over 2 of 3</sub>")
        self.assertIn("finance-tools: its finance artifact, whose packages include the others'", self.overview(text))

    def test_an_artifact_standing_in_for_its_repository_weighs_its_coverage_by_the_lines_in_its_packages(self):
        self.store(measurement("jan-ru/finance-tools", artifact="finance", packages=[{"name": "a"}, {"name": "b"}],
                               quality=self.q(1, coverage=90.0)),
                   measurement("jan-ru/finance-tools", artifact="education", packages=[{"name": "a"}],
                               quality=self.q(1, coverage=10.0)),
                   measurement(quality=self.q(1, coverage=60.0)))
        modules = [{"path": "a/m.py", "lines": 600}, {"path": "b/m.py", "lines": 400}, {"path": "c/m.py", "lines": 8000}]
        self.write_index({"jan-ru/finance-tools": {"branch": "main", "commit": "c" * 40, "metrics": {"loc": 9000},
                                                   "modules": modules},
                          "jan-ru/cap-tools": {"branch": "main", "commit": "c" * 40, "metrics": {"loc": 1000}}})
        row = self.total(self.render())
        # finance's 1,000 lines in its packages weigh, not the repository's 9,000: (90 * 1000 + 60 * 1000) / 2000.
        self.assertEqual(row[3], "75.0 % <sub>size-weighted, over 2 of 3</sub>")
        self.assertEqual(row[5], "10,000 lines <sub>over 2 of 3</sub>")  # Size still counts the repository once

    def test_a_repository_whose_artifacts_do_not_nest_is_left_out_of_tests_and_coverage_and_named(self):
        self.store(measurement("jan-ru/finance-tools", artifact="finance", packages=[{"name": "a"}],
                               quality=self.q(7, coverage=50.0)),
                   measurement("jan-ru/finance-tools", artifact="education", packages=[{"name": "b"}],
                               quality=self.q(3, coverage=70.0)),
                   measurement(quality=self.q(1, coverage=80.0)))
        self.index_loc(finance_tools=9000, cap_tools=1000)
        text = self.render()
        row = self.total(text)
        self.assertEqual(row[4], "✅ 1 passed, 0 failed <sub>over 1 of 3</sub>")
        self.assertEqual(row[3], "80.0 % <sub>size-weighted, over 1 of 3</sub>")
        self.assertIn("finance-tools: no artifact's packages include the others', so its tests and coverage are left out",
                      self.overview(text))

    def test_an_unmeasured_column_leaves_the_repository_out_not_zero_and_names_it(self):
        self.store(measurement(quality={"tests": {"passed": 4, "failed": 1, "skipped": 0}}),
                   measurement("jan-ru/my-svelte-app", quality=self.q(6, coverage=70.0)))
        self.index_loc(cap_tools=500, my_svelte_app=100)
        text = self.render()
        row = self.total(text)
        self.assertEqual(row[3], "70.0 % <sub>size-weighted, over 1 of 3</sub>")  # cap-tools left out, not 0 %
        self.assertEqual(row[4], "❌ 10 passed, 1 failed <sub>over 2 of 3</sub>")
        self.assertIn("Coverage leaves out cap-tools, finance-tools", self.overview(text))
        self.assertIn("Tests leave out finance-tools", self.overview(text))

    def test_a_repository_with_coverage_but_no_size_is_left_out_of_the_coverage_total(self):
        self.store(measurement(quality=self.q(1, coverage=10.0)),
                   measurement("jan-ru/my-svelte-app", quality=self.q(1, coverage=70.0)))
        self.index_loc(my_svelte_app=100)
        self.assertEqual(self.total(self.render())[3], "70.0 % <sub>size-weighted, over 1 of 3</sub>")

    def test_the_total_scorecard_is_the_mean_once_per_repository_and_labelled(self):
        sc = lambda score: {"scorecard": {"version": "v5.7.0", "score": score}}
        self.store(measurement("jan-ru/finance-tools", artifact="finance", security=sc(5.0)),
                   measurement("jan-ru/finance-tools", artifact="education", security=sc(5.0)),
                   measurement(security=sc(8.0)))
        text = self.render()
        # Once per repository: (5 + 8) / 2 = 6.5, not (5 + 5 + 8) / 3.
        self.assertEqual(self.total(text)[8], "6.5 <sub>mean, not a ranking, over 2 of 3</sub>")
        self.assertIn("each repository's score is computed over a different set of checks", self.overview(text))

    def test_with_nothing_measured_the_total_reads_not_measured(self):
        self.store(measurement())
        row = self.total(self.render())
        self.assertEqual([row[3], row[4], row[5], row[6], row[8]], [report_text.NM] * 5)

    def test_without_an_index_or_a_count_the_size_is_not_measured_and_raises_nothing(self):
        self.store(measurement())
        row = next(line for line in self.overview(self.render()).splitlines() if line.startswith("| **cap-tools**"))
        self.assertEqual(row.split(" | ")[5], report_text.NM)
        self.write_index({"jan-ru/cap-tools": {"checked_at": None, "error": "cannot read"}})
        row = next(line for line in self.overview(self.render()).splitlines() if line.startswith("| **cap-tools**"))
        self.assertEqual(row.split(" | ")[5], report_text.NM)
        self.assertNotIn("lines", self.attention(self.render()))

    def test_the_header_says_when_the_collection_ran_and_how_long_it_took(self):
        self.store(measurement())
        self.write_run()
        self.assertIn("Collected 2026-11-20 11:58:08 UTC in 1 min 52 s ([run](https://github.com/jan-ru/control-tower/actions/runs/123))",
                      self.header(self.render()))

    def test_the_time_per_source_is_listed_by_phase(self):
        self.store(measurement())
        self.write_run()
        header = self.header(self.render())
        self.assertIn("| cap-tools | 1.2 s | 30.5 s | 31.8 s |", header)
        self.assertIn("| finance-tools | 2.0 s | 1 min 18 s | 1 min 20 s |", header)

    def test_a_local_run_has_no_link(self):
        self.store(measurement())
        self.write_run(url=None)
        self.assertIn("Collected 2026-11-20 11:58:08 UTC in 1 min 52 s\n", self.header(self.render()))

    def test_without_a_run_record_there_is_no_collection_line(self):
        self.store(measurement())
        self.assertNotIn("Collected", self.render())

    def test_durations_read_in_seconds_minutes_and_hours(self):
        self.assertEqual([report_trends.duration(s) for s in (0.4, 9.96, 59.9, 60, 112, 3599, 3600, 3725)],
                         ["0.4 s", "10.0 s", "59.9 s", "1 min 0 s", "1 min 52 s", "59 min 59 s", "1 h 0 min", "1 h 2 min"])

    def test_an_omitted_field_is_not_measured_and_zero_is_zero(self):
        self.store(measurement(quality={"lint_errors": 0}))
        text = self.render()
        self.assertIn("| Lint errors | 0 |", text)
        self.assertIn(f"| Type errors | {report_text.NM} |", text)
        self.assertIn(f"| Coverage | {report_text.NM} |", text)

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

    def test_secrets_found_are_flagged_once_per_repository_with_the_tag(self):
        tag = {"ref": "refs/tags/2026.11.25", "security": {"secrets_found": 2}}
        self.store(measurement(repo="jan-ru/finance-tools", artifact="finance", **tag),
                   measurement(repo="jan-ru/finance-tools", artifact="education", **tag))
        flags = self.attention(self.render())
        self.assertIn("🔴 **finance-tools**: 2 secrets found in the files at 2026.11.25 (gitleaks)", flags)
        self.assertEqual(flags.count("secrets found"), 1)

    def test_one_secret_is_singular(self):
        self.store(measurement(ref="refs/tags/2026.11.25", security={"secrets_found": 1}))
        self.assertIn("**cap-tools**: 1 secret found in the files at 2026.11.25 (gitleaks)", self.attention(self.render()))

    def test_no_secrets_or_none_counted_is_not_flagged(self):
        self.store(measurement(security={"secrets_found": 0}), measurement(repo="jan-ru/my-svelte-app"))
        self.assertNotIn("secret", self.attention(self.render()))

    def test_the_newest_count_stands_for_the_repository(self):
        self.store(measurement(repo="jan-ru/finance-tools", artifact="education", ref="refs/tags/edu-2026.11.24",
                               measured_at="2026-11-19T10:00:00Z", security={"secrets_found": 3}),
                   measurement(repo="jan-ru/finance-tools", artifact="finance", ref="refs/tags/2026.11.25",
                               measured_at="2026-11-20T10:00:00Z", security={"secrets_found": 0}))
        self.assertNotIn("secret", self.attention(self.render()))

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
        self.assertIn(f"| shared/logger | {report_text.NM} | {report_text.NM} |  |", text)
        self.assertIn("| cap_aas | 81.4 % |", text)
        self.assertIn("| Package | Coverage | Tests | Extra |", text)

    def test_package_advisories_get_a_column_when_any_package_has_them(self):
        vulns = {"scanner": "pip-audit", "critical": 1, "high": 0}
        self.store(measurement(packages=[{"name": "fintran", "security": {"vulnerabilities": vulns}}, {"name": "edu"}]))
        text = self.render()
        self.assertIn("| fintran | _not measured_ | _not measured_ | 🔴 1 critical, 0 high <sub>pip-audit</sub> |", text)
        self.assertIn(f"| edu | {report_text.NM} | {report_text.NM} | {report_text.NM} |", text)

    def test_text_from_a_file_cannot_break_a_table(self):
        self.store(measurement(extra={"note": "a | b"}, gates=[{"name": "x|y", "passed": True},
                                                                {"name": "z", "passed": True}]))
        text = self.render()
        self.assertIn("note a \\| b", text)
        self.assertIn("- ✅ x\\|y", text)

    def test_a_single_repository_s_page_has_no_run_lines_total_graph_or_trends(self):
        self.store(measurement())
        self.write_run()
        (self.history / "dependencies.json").write_text(json.dumps({"repos": {}, "collected": [], "declared": []}), encoding="utf-8")
        (self.history / "jan-ru/cap-tools/components.json").write_text("{}", encoding="utf-8")
        absent = ("Collected 2026", "| **Total** |", "Total: each repository", "## Dependencies", "DEPENDENCIES.md", "## Trends")
        whole, single = self.render(), report.render(self.history, SOURCES, NOW, single=True)
        for text in absent:
            with self.subTest(text=text):
                self.assertIn(text, whole)
                self.assertNotIn(text, single)
        self.assertIn("## cap-tools\n", single)

    def test_what_was_not_read_is_named_and_not_shown_as_empty(self):
        parts = ("measurements", "delivery", "counts", "open_issues", "open_issues")
        text = report.render(self.history, SOURCES[:1], NOW, single=True, not_read=[{"part": p, "why": "HTTP 403"} for p in parts])
        self.assertIn("## Not read\n\n- measurements: HTTP 403\n- delivery: HTTP 403\n- counts: HTTP 403\n- open issues: HTTP 403\n\n", text)
        self.assertIn("Nothing in what was read.", self.attention(text))
        self.assertIn("| cap-tools | _not read_ |", text)
        for none in ("published yet", "sources reporting", "## Performance", "## Security", "## Non-conformances", "Nothing."):
            self.assertNotIn(none, text)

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

    def test_a_chart_shows_only_the_newest_30_measurements_with_coverage(self):
        first = datetime(2026, 10, 1, 10, 0, tzinfo=timezone.utc)
        self.store(*(measurement(commit=f"{i:040x}", measured_at=f"{first + timedelta(days=i):%Y-%m-%dT%H:%M:%SZ}",
                                 quality={"coverage_pct": 60 + i}) for i in range(32)))
        self.store(measurement(commit="f" * 40, measured_at="2026-11-20T10:00:00Z"))  # newest, but no coverage
        text = self.render()
        axis = next(line for line in text.splitlines() if line.strip().startswith("x-axis"))
        labels = json.loads(axis.split("x-axis", 1)[1])
        self.assertEqual(len(labels), 30)
        self.assertEqual((labels[0], labels[-1]), ("10-03", "11-01"))  # the two oldest are left out
        self.assertIn("line [62, 63,", text)

    def test_the_overview_date_links_to_the_run_that_measured_it_when_it_names_one(self):
        run = "https://github.com/jan-ru/cap-tools/actions/runs/7"
        self.store(measurement(source={"run_url": run}), measurement(repo="jan-ru/my-svelte-app"))
        overview = self.render().split("## Overview")[1]
        self.assertIn(f"| **cap-tools** | [2026-11-20]({run}) · `aaaaaaa` |", overview)
        self.assertIn("| **my-svelte-app** | 2026-11-20 · `aaaaaaa` |", overview)

    def test_main_reads_the_delivery_window_and_the_fix_release_days_from_sources_toml(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for toml, expected in (('dora_window_days = 30\nfix_release_days = 5\n', (30, 5)),
                                   ("", (report.WINDOW_DAYS, report.FIX_DAYS))):
                (root / "sources.toml").write_text(toml + '[[source]]\nrepo = "jan-ru/a"\nkind = "release"\n', encoding="utf-8")
                with (mock.patch.object(report, "ROOT", root), mock.patch.object(report, "render", return_value="x\n")
                      as render, mock.patch("sys.argv", ["report.py", str(root / "history")]),
                      contextlib.redirect_stdout(io.StringIO())):
                    self.assertEqual(report.main(), 0)
                self.assertEqual(render.call_args.args[5:7], expected, toml)

    def test_an_empty_history_renders(self):
        text = self.render()
        self.assertIn("0 of 3 sources reporting", text)
        self.assertTrue(text.endswith("\n"))

    # --- release status (docs/adr/0007-release-status.md) ---

    def store_releases(self, repo="jan-ru/cap-tools", *releases, branch="main", checked_at="2026-11-20T06:30:00Z", missing=(),
                       last_change="2026-11-18T08:30:00Z"):
        path = self.history / repo / "releases.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"repo": repo, "branch": branch, "checked_at": checked_at,
                                    **({"last_change": last_change} if last_change else {}), "releases": list(releases),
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

    def test_the_last_change_of_the_default_branch_is_shown_on_every_row_of_a_repository_that_has_one(self):
        self.store_releases("jan-ru/finance-tools", self.release(), self.release(tag="edu", artifact="education"),
                            last_change="2026-11-18T08:30:00Z")
        self.store_releases("jan-ru/cap-tools", last_change="2026-10-02T23:59:00Z")
        self.store_releases("jan-ru/my-svelte-app", self.release(), last_change=None)  # stored before the date was kept
        section = self.releases_section(self.render())
        self.assertIn("| Commits since | Last change |", section)
        self.assertEqual([r.rsplit("|", 2)[1] for r in section.splitlines() if r.startswith("| finance-tools")], [" 2026-11-18 "] * 2)
        self.assertTrue(any(r.startswith("| cap-tools | _no release_") and r.endswith("| 2026-10-02 |") for r in section.splitlines()))
        self.assertTrue(any(r.startswith("| my-svelte-app") and r.endswith("| — |") for r in section.splitlines()))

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
                                "[edu-2026.11.15](https://github.com/jan-ru/finance-tools/releases/tag/edu-2026.11.15) | | | | |"])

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

    # --- current advisories (docs/adr/0008-current-advisories.md) ---

    def store_advisories(self, repo="jan-ru/finance-tools", *entries, checked_at="2026-11-20T06:30:00Z", missing=()):
        path = self.history / repo / "advisories.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        data = {"repo": repo, "checked_at": checked_at, "source": "osv", "releases": list(entries)}
        if missing:
            data["missing_sbom"] = list(missing)
        path.write_text(json.dumps(data), encoding="utf-8")

    @staticmethod
    def current(tag="2026.11.29", artifact="finance", advisories=(), not_checked=0, **counts) -> dict:
        found = list(advisories)
        full = {s: sum(1 for a in found if a["severity"] == s) for s in report_text.SEVERITIES}
        full.update(counts)
        entry = {"tag": tag, "components": 243, "not_checked": not_checked, "counts": full, "advisories": found}
        return {"artifact": artifact, **entry} if artifact else entry

    @staticmethod
    def advisory(id="GHSA-xxxx", severity="high", score=7.5, published="2026-11-01T00:00:00Z", purl="pkg:pypi/polars@1.35.2", **over):
        return {"id": id, "aliases": [], "purl": purl, "severity": severity, "score": score, "published": published, **over}

    def finance(self, **over):
        return measurement(**{"repo": "jan-ru/finance-tools", "artifact": "finance", "ref": "refs/tags/2026.11.29", **over})

    def overview(self, text):
        return text.split("## Overview")[1].split("## Releases")[0]

    def test_the_overview_shows_the_current_count_labelled_osv(self):
        self.store(self.finance(security={"vulnerabilities": {"scanner": "pip-audit", "critical": 0, "high": 0}}))
        self.store_advisories("jan-ru/finance-tools", self.current(advisories=[self.advisory()]))
        overview = self.overview(self.render())
        self.assertIn("🟠 0 critical, 1 high <sub>osv · 2026.11.29</sub>", overview)
        self.assertNotIn("pip-audit", overview)
        self.assertIn("Advisories marked osv are current", overview)
        self.assertNotIn("comparable only", overview)  # no row shows a tag-time count

    def test_a_row_without_an_sbom_keeps_its_scanner_and_the_footnote(self):
        self.store(measurement(security={"vulnerabilities": {"scanner": "npm-audit", "critical": 0, "high": 0}}), self.finance())
        self.store_advisories("jan-ru/finance-tools", self.current())
        overview = self.overview(self.render())
        self.assertIn("✅ 0 critical, 0 high <sub>npm-audit</sub>", overview)
        self.assertIn("The other advisory counts are as measured, comparable only between files from the same scanner.", overview)

    def test_the_section_lists_the_advisories_and_the_count_at_measurement(self):
        late = self.advisory("GHSA-late", "critical", 9.8, "2026-11-19T00:00:00Z", "pkg:npm/%40scope/pkg@2.0.0", aliases=["CVE-2026-1"])
        unscored = self.advisory("PYSEC-1", "unscored", None, unscored="cvss_v4_only")
        self.store(self.finance(security={"vulnerabilities": {"scanner": "pip-audit", "critical": 0, "high": 0, "medium": 0, "low": 0}}))
        self.store_advisories("jan-ru/finance-tools", self.current(advisories=[late, self.advisory(), unscored], not_checked=2))
        text = self.render()
        self.assertIn("| Advisories | 1 critical · 1 high · 0 medium · 0 low · 1 unscored <sub>osv, release 2026.11.29, 243 components, "
                      "2 not checked</sub> |", text)
        self.assertIn("| Advisories at measurement | 0 critical · 0 high · 0 medium · 0 low <sub>pip-audit</sub> |", text)
        self.assertIn("| critical 9.8 | [GHSA-late](https://osv.dev/vulnerability/GHSA-late) <sub>CVE-2026-1</sub> | @scope/pkg 2.0.0 | "
                      "2026-11-19, 1 day ago |", text)
        self.assertIn("| unscored | [PYSEC-1]", text)
        self.assertIn("1 of 1 have only a CVSS v4 one", text)

    def test_a_critical_is_flagged_and_replaces_the_tag_time_flag(self):
        self.store(self.finance(security={"vulnerabilities": {"scanner": "pip-audit", "critical": 0, "high": 2}}))
        self.store_advisories("jan-ru/finance-tools", self.current(advisories=[self.advisory("GHSA-c", "critical", 9.8)]))
        flags = self.attention(self.render())
        self.assertIn("🔴 **finance-tools · finance**: 1 critical advisory against 2026.11.29 (osv)", flags)
        self.assertNotIn("pip-audit", flags)

    def test_a_high_is_flagged_only_after_the_grace_period_counted_from_its_publication(self):
        for published, flagged in (("2026-11-05T11:00:00Z", True), ("2026-11-06T13:00:00Z", False)):  # 15 and 13 whole days before NOW
            with self.subTest(published):
                self.store(self.finance())
                self.store_advisories("jan-ru/finance-tools", self.current(advisories=[self.advisory(published=published)]))
                flags = self.attention(self.render())
                self.assertEqual("1 high advisory against 2026.11.29 published more than 14 days ago (osv)" in flags, flagged)

    def test_the_grace_period_is_a_setting(self):
        self.store(self.finance())
        self.store_advisories("jan-ru/finance-tools", self.current(advisories=[self.advisory(published="2026-11-15T00:00:00Z")]))
        text = report.render(self.history, SOURCES, NOW, grace_days=3)
        self.assertIn("published more than 3 days ago", self.attention(text))

    def test_a_release_without_an_sbom_is_flagged(self):
        self.store(self.finance())
        missing = {"tag": "edu-2026.11.29", "published_at": "2026-11-19T00:00:00Z", "url": "https://example.test/r"}
        self.store_advisories("jan-ru/finance-tools", self.current(), missing=[missing])
        self.assertIn("⚪ **finance-tools**: release edu-2026.11.29 published no sbom.cdx.json", self.attention(self.render()))

    def test_an_unreadable_sbom_is_shown_and_flagged(self):
        self.store(self.finance())
        self.store_advisories("jan-ru/finance-tools", {"artifact": "finance", "tag": "2026.11.29", "error": "sbom.cdx.json could not be read: not JSON"})
        text = self.render()
        self.assertIn("❌ SBOM of 2026.11.29 unreadable", self.overview(text))
        self.assertIn("**finance-tools · finance**: the SBOM of 2026.11.29 could not be read", self.attention(text))
        self.assertIn("| Advisories | ❌ sbom.cdx.json could not be read: not JSON |", text)

    def test_an_unreadable_sbom_does_not_hide_the_count_at_measurement(self):
        self.store(self.finance(security={"vulnerabilities": {"scanner": "pip-audit", "critical": 2, "high": 0}}))
        self.store_advisories("jan-ru/finance-tools", {"artifact": "finance", "tag": "2026.11.29", "error": "sbom.cdx.json could not be read: x"})
        self.assertIn("0 high advisories (pip-audit)", self.attention(self.render()))

    def test_advisories_outside_githubs_stated_range_are_named_not_counted(self):
        self.store(self.finance())
        excluded = [{"id": "GHSA-4r6h-8v6p-xvw6", "purl": "pkg:npm/xlsx@0.20.3", "range": "< 0.19.3"}]
        for found in ([], [self.advisory()]):
            with self.subTest(found=found):
                self.store_advisories("jan-ru/finance-tools", {**self.current(advisories=found), "outside_stated_range": excluded})
                text = self.render()
                self.assertIn("not counted, outside the range GitHub states although OSV lists them: GHSA-4r6h-8v6p-xvw6 "
                              "(xlsx 0.20.3, affected &lt; 0.19.3)", text)
                if not found:
                    self.assertNotIn("high advisory against", self.attention(text))

    def test_values_from_osv_cannot_break_the_table(self):
        self.store(self.finance())
        odd = self.advisory("GHSA-[x]|y", aliases=["<b>CVE</b>"])
        self.store_advisories("jan-ru/finance-tools", self.current(advisories=[odd]))
        text = self.render()
        self.assertIn("[GHSA-\\[x\\]\\|y](https://osv.dev/vulnerability/GHSA-%5Bx%5D%7Cy) <sub>&lt;b&gt;CVE&lt;/b&gt;</sub>", text)

    # --- recorded not-affected analyses (docs/adr/0013-recorded-not-affected-analyses.md) ---

    NOT_AFFECTED = {"state": "not_affected", "justification": "code_not_reachable", "detail": "no reference:// is opened; #1470"}

    def excused(self, **over):
        """One high advisory, published long ago, that the repository's VEX declares not affected."""
        return self.current(advisories=[self.advisory(analysis=self.NOT_AFFECTED)], high=0, not_affected=1, **over)

    def test_a_not_affected_high_is_not_flagged_and_is_counted_apart(self):
        self.store(self.finance())
        self.store_advisories("jan-ru/finance-tools", self.excused())
        text = self.render()
        self.assertNotIn("high advisory", self.attention(text))
        self.assertIn("✅ 0 critical, 0 high, 1 not affected <sub>osv · 2026.11.29</sub>", self.overview(text))
        self.assertIn("| Advisories | 0 critical · 0 high · 0 medium · 0 low · 0 unscored · 1 not affected <sub>osv", text)

    def test_the_section_shows_the_justification_and_the_detail(self):
        self.store(self.finance())
        other = self.advisory("GHSA-open", published="2026-11-18T00:00:00Z")
        self.store_advisories("jan-ru/finance-tools", self.current(advisories=[self.advisory(analysis=self.NOT_AFFECTED), other],
                                                                   high=1, not_affected=1))
        text = self.render()
        self.assertIn("| Severity | Advisory | Package | Published | Not affected |", text)
        self.assertIn("| polars 1.35.2 | 2026-11-01, 19 days ago | code_not_reachable: no reference:// is opened; #1470 |", text)
        self.assertIn("[GHSA-open](https://osv.dev/vulnerability/GHSA-open) | polars 1.35.2 | 2026-11-18, 2 days ago | |", text)
        self.assertIn("Not affected: the repository's own analysis", text)

    def test_without_analyses_the_table_keeps_its_four_columns(self):
        self.store(self.finance())
        self.store_advisories("jan-ru/finance-tools", self.current(advisories=[self.advisory()]))
        text = self.render()
        self.assertIn("| Severity | Advisory | Package | Published |\n|---|---|---|---|\n", text)
        self.assertNotIn("not affected", text.lower())

    def test_an_analysis_that_applied_to_nothing_is_flagged_white(self):
        for ignored, flagged in ((2, True), (0, False)):
            with self.subTest(ignored):
                self.store(self.finance())
                self.store_advisories("jan-ru/finance-tools", {**self.current(), "ignored_analyses": ignored})
                flags = self.attention(self.render())
                self.assertEqual("⚪ **finance-tools · finance**: 2 not-affected analyses in the SBOM of 2026.11.29 applied to no advisory"
                                 in flags, flagged)

    def test_a_detail_cannot_break_the_table(self):
        self.store(self.finance())
        odd = {**self.NOT_AFFECTED, "detail": "a|b\nc"}
        self.store_advisories("jan-ru/finance-tools", self.current(advisories=[self.advisory(analysis=odd)], high=0, not_affected=1))
        self.assertIn("| code_not_reachable: a\\|b c |\n", self.render())

    def test_a_check_older_than_a_day_says_so(self):
        self.store(self.finance())
        self.store_advisories("jan-ru/finance-tools", self.current(), checked_at="2026-11-17T06:30:00Z")
        self.assertIn("<sub>osv · 2026.11.29</sub> <sub>checked 3 days ago</sub>", self.overview(self.render()))

    def test_main_reads_the_grace_setting_and_defaults_to_14(self):
        for config, days, flagged in (('advisory_grace_days = 5\n', 6, True), ('', 15, True), ('', 14, False)):
            with self.subTest(config=config, days=days), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                (root / "sources.toml").write_text(config + '[[source]]\nrepo = "jan-ru/finance-tools"\nkind = "release"\n', encoding="utf-8")
                self.history = root / "history"
                published = (datetime.now(timezone.utc) - timedelta(days=days, hours=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
                self.store(self.finance(measured_at=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")))
                self.store_advisories("jan-ru/finance-tools", self.current(advisories=[self.advisory(published=published)]),
                                      checked_at=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"))
                with mock.patch.object(report, "ROOT", root), mock.patch.object(sys, "argv", ["report.py", str(self.history)]), contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(report.main(), 0)
                text = (self.history / "REPORT.md").read_text(encoding="utf-8")
                self.assertEqual("1 high advisory" in self.attention(text), flagged)

    def test_what_the_collector_writes_renders(self):
        sys.path.insert(0, str(Path(__file__).parent))
        import test_collect as tc
        api = tc.GhWithSboms(releases=[tc.with_sbom("2026.11.29", 7)], sboms={7: tc.sbom("pkg:pypi/polars@1.35.2")})
        osv = tc.FakeOsv({"pkg:pypi/polars@1.35.2": [tc.vuln("GHSA-1", vector=tc.CRITICAL)]})
        doc = self.finance()
        collect.collect([{"repo": "jan-ru/finance-tools", "kind": "fake"}], self.history, {"fake": lambda _s: [tc.candidate(doc)]},
                        tc.passes, api=api, now=NOW, osv=osv)
        text = self.render()
        self.assertIn("🔴 1 critical, 0 high <sub>osv · 2026.11.29</sub>", self.overview(text))
        self.assertIn("| critical 9.8 | [GHSA-1]", text)

    # --- OpenSSF Scorecard (docs/adr/0005-openssf-scorecard.md) ---

    @staticmethod
    def scorecard(score=7.4, version="v5.3.0", **checks):
        return {"scorecard": {"version": version, "score": score, **({"checks": checks} if checks else {})}}

    def scorecard_part(self, text):
        return text.split("### Practices: OpenSSF Scorecard")[1].split("\n## ")[0]

    def test_without_results_the_section_says_so_and_the_cell_is_not_measured(self):
        self.store(measurement())
        text = self.render()
        self.assertIn("No repository publishes an OpenSSF Scorecard result yet", self.scorecard_part(text))
        self.assertIn(f"| Scorecard | {report_text.NM} |", text)

    def test_checks_are_compared_side_by_side_and_an_undecided_one_is_a_dash(self):
        self.store(measurement(security=self.scorecard(7.4, **{"Pinned-Dependencies": 10, "SAST": 0})),
                   measurement(repo="jan-ru/my-svelte-app", commit="b" * 40, security=self.scorecard(6.1, "v5.2.1", **{"SAST": 7})))
        part = self.scorecard_part(self.render())
        self.assertIn("| Check | cap-tools | my-svelte-app |", part)
        self.assertIn("| Pinned-Dependencies | 10 | — |", part)
        self.assertIn("| SAST | 0 | 7 |", part)
        self.assertIn("| _Overall_ | _7.4_ <sub>v5.3.0</sub> | _6.1_ <sub>v5.2.1</sub> |", part)
        self.assertIn("not a ranking", part)

    def test_checks_that_need_a_second_reviewer_are_marked_not_actionable(self):
        self.store(measurement(security=self.scorecard(**{"Code-Review": 0, "Contributors": 3, "Token-Permissions": 10})))
        part = self.scorecard_part(self.render())
        self.assertIn("| Code-Review <sub>not actionable</sub> | 0 |", part)
        self.assertIn("| Contributors <sub>not actionable</sub> | 3 |", part)
        self.assertIn("| Token-Permissions | 10 |", part)

    def test_the_overview_and_the_section_show_the_overall_score_and_version(self):
        self.store(measurement(security=self.scorecard(7.4, **{"SAST": 0, "Maintained": 10})))
        text = self.render()
        self.assertIn("| 7.4 <sub>v5.3.0</sub> |", text.split("## Overview")[1].split("## Releases")[0])
        self.assertIn("| Scorecard | 7.4 of 10 <sub>Scorecard v5.3.0, 2 checks decided</sub> |", text)

    def test_a_version_change_between_the_last_two_results_is_noted(self):
        self.store(measurement(commit="a" * 40, measured_at="2026-11-18T10:00:00Z", security=self.scorecard(version="v5.2.1", SAST=0)),
                   measurement(commit="b" * 40, measured_at="2026-11-19T10:00:00Z", security=self.scorecard(version="v5.2.1", SAST=0)),
                   measurement(commit="c" * 40, security=self.scorecard(version="v5.3.0", SAST=0)))
        self.assertIn("cap-tools: Scorecard changed from v5.2.1 to v5.3.0 at its latest measurement", self.scorecard_part(self.render()))

    def test_the_same_version_is_not_noted(self):
        self.store(measurement(commit="a" * 40, measured_at="2026-11-18T10:00:00Z", security=self.scorecard(SAST=0)),
                   measurement(commit="b" * 40, security=self.scorecard(SAST=0)))
        self.assertNotIn("Scorecard changed", self.render())

    # --- The Security section (#13) ---

    @staticmethod
    def security_part(text):
        return text.split("\n## Security\n")[1].split("\n## ")[0]

    def test_the_security_section_separates_exposure_from_practices(self):
        self.store(measurement(security={"secrets_found": 0, **self.scorecard(SAST=10)}),
                   self.finance(security={"vulnerabilities": {"scanner": "pip-audit", "critical": 0, "high": 0}}))
        self.store_advisories("jan-ru/finance-tools", self.current(advisories=[self.advisory()]))
        text = self.render()
        part = self.security_part(text)
        self.assertNotIn("\n## Scorecard", text)
        self.assertLess(text.index("## Performance"), text.index("## Security"))
        self.assertLess(text.index("## Security"), text.index("## cap-tools"))
        self.assertLess(part.index("### Exposure"), part.index("### Practices: OpenSSF Scorecard"))
        self.assertIn("| Repository | Advisories | Secrets found |", part)
        self.assertIn("| **cap-tools** | _not measured_ | 0 |", part)
        self.assertIn("| **finance-tools · finance** | 🟠 0 critical, 1 high <sub>osv · 2026.11.29</sub> | _not measured_ |", part)
        self.assertIn("| SAST | 10 |", part)
        self.assertIn("a high score is not the absence of exposure", part)

    def test_secrets_found_above_zero_are_marked_in_the_exposure_table(self):
        self.store(measurement(security={"secrets_found": 2}))
        self.assertIn("| **cap-tools** | _not measured_ | 🔴 2 |", self.security_part(self.render()))

    def test_the_advisory_list_is_in_the_security_section_not_the_repository_section(self):
        self.store(self.finance())
        self.store_advisories("jan-ru/finance-tools", self.current(advisories=[self.advisory("GHSA-moved")]))
        text = self.render()
        part = self.security_part(text)
        self.assertIn("<details><summary>finance-tools · finance: advisories against 2026.11.29: 1</summary>", part)
        self.assertIn("[GHSA-moved]", part)
        repo_section = text.split("\n## finance-tools · finance\n")[1].split("\n## ")[0]
        self.assertNotIn("GHSA-moved", repo_section)
        self.assertIn("| Advisories | 0 critical · 1 high", repo_section)

    def test_the_unscored_note_counts_only_advisories_without_an_analysis(self):
        self.store(self.finance())
        v4 = {"severity": "unscored", "score": None, "unscored": "cvss_v4_only"}
        self.store_advisories("jan-ru/finance-tools", self.current(
            advisories=[self.advisory("GHSA-a", **v4), self.advisory("GHSA-b", **v4, analysis=self.NOT_AFFECTED)],
            unscored=1, not_affected=1))
        self.assertIn("1 of 1 have only a CVSS v4 one", self.render())

    def test_advisories_outside_the_stated_range_name_their_repository_in_the_security_section(self):
        self.store(self.finance())
        excluded = [{"id": "GHSA-4r6h-8v6p-xvw6", "purl": "pkg:npm/xlsx@0.20.3", "range": "< 0.19.3"}]
        self.store_advisories("jan-ru/finance-tools", {**self.current(), "outside_stated_range": excluded})
        self.assertIn("<sub>finance-tools · finance: not counted, outside the range GitHub states although OSV lists them: "
                      "GHSA-4r6h-8v6p-xvw6", self.security_part(self.render()))

    def with_tools(self, *tools, advisories=(), **over) -> dict:
        """An entry whose development tools have these advisories, beside the product's `advisories`."""
        counts = {s: sum(1 for a in tools if a["severity"] == s and "analysis" not in a) for s in report_text.SEVERITIES}
        counts["not_affected"] = sum(1 for a in tools if "analysis" in a)
        entry = self.current(advisories=advisories, **over)
        return {**entry, "advisories": [*advisories, *({**a, "development": True} for a in tools)],
                "development": {"components": 120, "counts": counts}}

    def test_development_tools_stand_beside_the_product_and_leave_its_mark_alone(self):
        self.store(self.finance())
        for tools, text in (
            ([self.advisory("GHSA-t")], "✅ 0 critical, 0 high · 🔧 development tools: 1 high <sub>osv · 2026.11.29</sub>"),
            ([self.advisory("GHSA-c", "critical", 9.8), self.advisory("GHSA-t")],
             "✅ 0 critical, 0 high · 🔧 development tools: 1 critical, 1 high <sub>osv · 2026.11.29</sub>"),
            ([], "✅ 0 critical, 0 high · 🔧 development tools: 0 high <sub>osv · 2026.11.29</sub>"),
        ):
            with self.subTest(text):
                self.store_advisories("jan-ru/finance-tools", self.with_tools(*tools))
                page = self.render()
                self.assertIn(text, self.overview(page))
                self.assertIn(text, page.split("### Exposure")[1])

    def test_development_tools_that_the_sbom_does_not_mark_are_not_measured(self):
        self.store(self.finance())
        self.store_advisories("jan-ru/finance-tools", {**self.current(), "development": None})
        page = self.render()
        self.assertIn("✅ 0 critical, 0 high · 🔧 development tools: _not measured_ <sub>osv", self.overview(page))
        self.assertIn("<br>🔧 development tools: _not measured_ |", page)

    def test_only_a_critical_in_the_development_tools_is_flagged(self):
        self.store(self.finance())
        self.store_advisories("jan-ru/finance-tools", self.with_tools(
            self.advisory("GHSA-c", "critical", 9.8), self.advisory("GHSA-old", published="2026-01-01T00:00:00Z")))
        flags = self.attention(self.render())
        self.assertIn("🔴 **finance-tools · finance**: 1 critical advisory in development tools against 2026.11.29 (osv)", flags)
        self.assertNotIn("1 critical advisory against", flags)
        self.assertNotIn("published more than", flags)

    def test_a_not_affected_critical_in_the_development_tools_is_not_flagged(self):
        analysis = {"state": "not_affected", "justification": "code_not_reachable", "detail": "never called"}
        self.store(self.finance())
        self.store_advisories("jan-ru/finance-tools", self.with_tools(self.advisory("GHSA-c", "critical", 9.8, analysis=analysis)))
        page = self.render()
        self.assertNotIn("development tools", self.attention(page))
        self.assertIn("🔧 development tools: 0 high, 1 not affected <sub>", self.overview(page))

    def test_the_development_tools_have_a_list_of_their_own(self):
        self.store(self.finance())
        self.store_advisories("jan-ru/finance-tools", self.with_tools(self.advisory("GHSA-t"), advisories=[self.advisory("GHSA-p")]))
        text = self.render()
        product, tools = text.split("advisories against 2026.11.29: 1</summary>")[1].split(
            "advisories in development tools against 2026.11.29: 1</summary>")
        self.assertIn("GHSA-p", product)
        self.assertNotIn("GHSA-t", product)
        self.assertIn("GHSA-t", tools.split("</details>")[0])

    def test_the_repository_section_counts_the_development_tools_per_severity(self):
        self.store(self.finance())
        self.store_advisories("jan-ru/finance-tools", self.with_tools(self.advisory("GHSA-t")))
        self.assertIn("<br>🔧 development tools: 0 critical · 1 high · 0 medium · 0 low · 0 unscored |", self.render())

    def test_the_repository_section_says_how_many_components_are_development_tools(self):
        self.store(self.finance())
        for entry, text in (
            (self.with_tools(), "release 2026.11.29, 243 components, 120 of them development tools</sub>"),
            ({**self.current(), "development": None}, "release 2026.11.29, 243 components</sub>"),
            (self.current(), "release 2026.11.29, 243 components</sub>"),
        ):
            with self.subTest(text):
                self.store_advisories("jan-ru/finance-tools", entry)
                self.assertIn(text, self.render())

    def test_the_real_examples_render(self):
        for path in sorted((collect.ROOT / "examples" / "valid").glob("*.json")):
            data = json.loads(path.read_text(encoding="utf-8"))
            with self.subTest(path.name), tempfile.TemporaryDirectory() as tmp:
                history = Path(tmp)
                target = collect.target(history, data)
                target.parent.mkdir(parents=True)
                target.write_text(json.dumps(data), encoding="utf-8")
                collect.write_latest(history)
                self.assertIn(f"## {report_text.label(data)}", report.render(history, SOURCES, NOW))


class NeedsAttention(unittest.TestCase):
    """Every kind of flag at once, as data and as the lines of the page."""

    LINES = [
        ("advisories", "🔴 **finance-tools · finance**: 1 critical advisory against v\\|1 (osv)"),
        ("advisories", "🔴 **finance-tools · finance**: 1 critical advisory in development tools against v\\|1 (osv)"),
        ("advisories", "🟠 **finance-tools · finance**: 1 high advisory against v\\|1 published more than 14 days ago (osv)"),
        ("advisories", "⚪ **finance-tools · finance**: 1 not-affected analysis in the SBOM of v\\|1 applied to no advisory: "
                       "malformed, or naming none found (ADR-0013)"),
        ("advisories", "❌ **finance-tools · education**: the SBOM of e\\|1 could not be read, so its advisories are not checked"),
        ("secrets", "🔴 **cap-tools**: 1 secret found in the files at s\\|1 (gitleaks)"),
        ("advisories", "🔴 **cap-tools**: 1 critical and 0 high advisories (npm\\|audit)"),
        ("quality", "❌ **cap-tools**: gates failed: lint\\|a, types"),
        ("quality", "❌ **cap-tools**: 2 tests failed"),
        ("measurement", "⏳ **cap-tools**: last measured 10 days ago"),
        ("releases", "⏰ **finance-tools · finance**: last release r\\|1 was 50 days ago, 3 commits since"),
        ("releases", "⚪ **finance-tools**: release m\\|1 published no metrics.json"),
        ("releases", "⚪ **finance-tools**: release b\\|1 published no sbom.cdx.json"),
        ("measurement", "⚪ **my-svelte-app**: listed in `sources.toml`, nothing published yet"),
        ("jobs", "❌ **cap-tools**: scheduled job a\\|b failed on 2026-11-19 ([run](https://example.com/2)), never succeeded"),
        ("jobs", "⏰ **cap-tools**: scheduled job late has never run (weekly\\|ish)"),
        ("jobs", "⚪ **cap-tools**: scheduled job off is disabled in GitHub Actions"),
        ("jobs", "❓ **cap-tools**: scheduled job gone is not in GitHub Actions (`watch` in sources.toml)"),
        ("jobs", "❓ **cap-tools**: Dependabot run titles not recognised, so its 1 entry cannot be matched to their runs "
                 "(`RUN_TITLE` in scripts/schedules.py)"),
        ("production", "🔴 **finance-tools**: failed its daily production check on 3 days of 2026-11 (03, 04, 09); "
                       "the Service Level Policy allows 2"),
    ]

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.history = Path(self.tmp.name)
        for data in (
            measurement(measured_at="2026-11-10T10:05:00Z", ref="refs/tags/s|1",
                        security={"secrets_found": 1, "vulnerabilities": {"scanner": "npm|audit", "critical": 1, "high": 0}},
                        gates=[{"name": "lint|a", "passed": False}, {"name": "types", "passed": False}],
                        quality={"tests": {"passed": 1, "failed": 2}}),
            measurement("jan-ru/finance-tools", artifact="finance"),
        ):
            path = collect.target(self.history, data)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(data), encoding="utf-8")
        collect.write_latest(self.history)

        checked = "2026-11-20T06:30:00Z"
        advisory = {"id": "GHSA-xxxx", "aliases": [], "purl": "pkg:pypi/example@1.0.0", "severity": "high", "score": 7.5,
                    "published": "2026-10-01T00:00:00Z"}
        counts = dict.fromkeys(report_text.SEVERITIES, 0)
        self.write("jan-ru/finance-tools/advisories.json", {
            "checked_at": checked,
            "releases": [{"artifact": "finance", "tag": "v|1", "components": 1, "not_checked": 0, "ignored_analyses": 1,
                          "counts": {**counts, "critical": 1, "high": 1}, "advisories": [advisory],
                          "development": {"components": 1, "counts": {**counts, "critical": 1}, "advisories": []}},
                         {"artifact": "education", "tag": "e|1", "error": "made up"}],
            "missing_sbom": [{"tag": "b|1", "published_at": checked}]})
        self.write("jan-ru/finance-tools/releases.json", {
            "checked_at": checked,
            "releases": [{"artifact": "finance", "tag": "r|1", "published_at": "2026-10-01T10:00:00Z", "commits_since": 3,
                          "counted": "repository", "url": "https://example.com/r"}],
            "missing_metrics": [{"tag": "m|1", "published_at": checked, "url": "https://example.com/m"}]})

        def job(workflow, state, last_run=None):
            return {"workflow": workflow, "schedule": ["0 9 * * 6"], "cadence": "weekly|ish", "kind": "schedule",
                    "state": state, "last_run": last_run, "last_success": None}

        failed = {"at": "2026-11-19T18:00:00Z", "conclusion": "failure", "url": "https://example.com/2"}
        self.write("schedules.json", {"checked_at": checked, "repos": {"jan-ru/cap-tools": {"checked_at": checked, "jobs": [
            job("a|b", "failing", failed), job("late", "late"), job("off", "disabled"), job("gone", "missing"),
            job("dependabot", "unrecognised")]}}})
        self.write("jan-ru/finance-tools/probe.json", {"runs": [
            {"at": f"2026-11-{day}T07:00:00Z", "outcome": "incident", "url": "https://example.com/p", "pages": []}
            for day in ("03", "04", "09")]})

    def write(self, name, data):
        path = self.history / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data), encoding="utf-8")

    def listed(self):
        page = report.render(self.history, SOURCES, NOW)
        return page.split("## Needs attention\n\n")[1].split("\n\n## ")[0].splitlines()

    def test_the_page_lists_every_kind_of_flag_in_order(self):
        self.assertEqual(self.listed(), [f"- {line}" for _, line in self.LINES])

    def test_all_flags_are_the_lines_of_the_page_each_with_its_area(self):
        found = report.all_flags(self.history, SOURCES, NOW, report.OVERDUE_DAYS, report.GRACE_DAYS)
        self.assertEqual([(f.area, f.markdown()) for f in found], self.LINES)
        self.assertEqual([f"- {f.markdown()}" for f in found], self.listed())
        self.assertEqual({f.area for f in found}, set(flags.AREAS))

    def test_no_flag_s_plain_text_holds_markdown(self):
        found = report.all_flags(self.history, SOURCES, NOW, report.OVERDUE_DAYS, report.GRACE_DAYS)
        self.assertEqual(len(found), len(self.LINES))
        for f in found:
            with self.subTest(f.plain()):
                self.assertNotRegex(f.plain(), r"[*`\[\\]")
        self.assertIn("scheduled job a|b failed on 2026-11-19, never succeeded", [f.plain() for f in found])

    def test_without_the_measurements_no_source_is_said_to_have_published_none(self):
        found = report.all_flags(self.history, SOURCES, NOW, report.OVERDUE_DAYS, report.GRACE_DAYS, unread={"measurements"})
        gone = ("nothing published yet", "last measured")  # both would be false of a measurement that was not read
        self.assertEqual([f.markdown() for f in found], [line for _, line in self.LINES if not any(g in line for g in gone)])


class ScheduledJobs(unittest.TestCase):
    """The Scheduled jobs section and its lines under Needs attention, from schedules.json (scripts/schedules.py)."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.history = Path(self.tmp.name)

    def job(self, workflow="weekly-builds", state="ok", last_run=("2026-11-14T09:04:02Z", "success"), last_success="2026-11-14T09:04:02Z",
            schedule=("0 9 * * 6",), cadence="weekly on Saturday at 09:00 UTC"):
        return {"workflow": workflow, "path": f".github/workflows/{workflow}.yml", "schedule": list(schedule), "cadence": cadence,
                "interval_hours": 168.0,
                "last_run": last_run and {"at": last_run[0], "conclusion": last_run[1], "url": "https://github.com/jan-ru/x/actions/runs/2"},
                "last_success": last_success and {"at": last_success, "url": "https://github.com/jan-ru/x/actions/runs/1"},
                "state": state, "kind": "schedule"}

    def write(self, repos: dict, checked_at="2026-11-20T06:30:00Z"):
        doc = {"checked_at": checked_at, "repos": {r: v if "jobs" in v else {"checked_at": checked_at, "jobs": v["list"]}
                                                    for r, v in repos.items()}}
        (self.history / "schedules.json").write_text(json.dumps(doc), encoding="utf-8")

    def render(self):
        return report.render(self.history, SOURCES, NOW)

    def section(self, text):
        return text.split("## Scheduled jobs")[1].split("\n## ")[0]

    def attention(self, text):
        return text.split("## Needs attention")[1].split("## Overview")[0]

    def test_a_watched_workflow_reads_as_such_and_a_missing_one_needs_attention(self):
        watched = {**self.job("dependabot-quality-docs", "failing", ("2026-11-15T05:17:37Z", "failure"), "2026-11-01T05:10:00Z",
                              ("pull_request", "workflow_dispatch"), None), "interval_hours": None, "kind": "watched"}
        missing = {**self.job("docs", "missing", None, None, (), None), "interval_hours": None, "watched": True}
        del missing["kind"]  # as #176 wrote it: the old flag still reads as a watched workflow
        self.write({"jan-ru/cap-tools": {"list": [watched, missing]}})
        text = self.render()
        self.assertIn("| cap-tools | dependabot-quality-docs | `pull_request`, `workflow_dispatch` | "
                      "[2026-11-15 05:17](https://github.com/jan-ru/x/actions/runs/2) failure | "
                      "[2026-11-01 05:10](https://github.com/jan-ru/x/actions/runs/1) | ❌ failing |", self.section(text))
        self.assertIn("| cap-tools | docs |  | never | never | ❓ missing |", self.section(text))
        flags = self.attention(text)
        self.assertIn("❌ **cap-tools**: watched workflow dependabot-quality-docs failed on 2026-11-15 "
                      "([run](https://github.com/jan-ru/x/actions/runs/2)), last succeeded 2026-11-01", flags)
        self.assertIn("❓ **cap-tools**: watched workflow docs is not in GitHub Actions (`watch` in sources.toml)", flags)

    def test_unrecognised_dependabot_run_titles_are_one_flag_per_repository_naming_the_cause(self):
        jobs = [{**self.job(f"dependabot {eco} /", "unrecognised", None, None, ("weekly",), "weekly"),
                 "path": ".github/dependabot.yml", "kind": "dependabot"} for eco in ("uv", "pip")]
        self.write({"jan-ru/cap-tools": {"list": jobs}})
        text = self.render()
        self.assertIn("| cap-tools | dependabot uv / | `weekly` weekly | never | never | ❓ unrecognised |", self.section(text))
        flags = [line for line in self.attention(text).splitlines() if "unrecognised" in line or "not recognised" in line]
        self.assertEqual(flags, ["- ❓ **cap-tools**: Dependabot run titles not recognised, so its 2 entries cannot be "
                                 "matched to their runs (`RUN_TITLE` in scripts/schedules.py)"])

    def test_each_job_is_a_row_with_its_schedule_last_run_last_success_and_state(self):
        self.write({"jan-ru/cap-tools": {"list": [self.job()]},
                    "jan-ru/finance-tools": {"list": [self.job("backup-freshness", "failing", ("2026-11-19T18:10:14Z", "failure"), None,
                                                               ("0 18 * * *",), "daily at 18:00 UTC")]}})
        section = self.section(self.render())
        self.assertIn("| Repository | Workflow | Schedule | Last run | Last success | State |", section)
        self.assertIn("| cap-tools | weekly-builds | `0 9 * * 6` weekly on Saturday at 09:00 UTC | "
                      "[2026-11-14 09:04](https://github.com/jan-ru/x/actions/runs/2) success | "
                      "[2026-11-14 09:04](https://github.com/jan-ru/x/actions/runs/1) | ok |", section)
        self.assertIn("| finance-tools | backup-freshness | `0 18 * * *` daily at 18:00 UTC | "
                      "[2026-11-19 18:10](https://github.com/jan-ru/x/actions/runs/2) failure | never | ❌ failing |", section)

    def test_a_job_that_never_ran_and_a_schedule_without_words_read_as_such(self):
        self.write({"jan-ru/cap-tools": {"list": [self.job(last_run=None, last_success=None, schedule=("0 6 1-7 2 1", "0 7 * * *"),
                                                           cadence=None)]}})
        self.assertIn("| cap-tools | weekly-builds | `0 6 1-7 2 1`, `0 7 * * *` | never | never | ok |", self.section(self.render()))

    def test_a_repository_without_scheduled_workflows_says_so(self):
        self.write({"jan-ru/cap-tools": {"list": []}})
        self.assertIn("| cap-tools | _no scheduled workflows_ | | | | |", self.section(self.render()))

    def test_a_repository_not_read_says_why_and_since_when_its_jobs_are_kept(self):
        self.write({"jan-ru/cap-tools": {"checked_at": "2026-11-18T06:30:00Z", "jobs": [self.job()], "error": "gh: Bad | thing (HTTP 500)"}})
        section = self.section(self.render())
        self.assertIn("| cap-tools | weekly-builds |", section)
        self.assertIn("cap-tools: not read in the last run, its jobs are from 2026-11-18: gh: Bad \\| thing (HTTP 500)", section)

    def test_a_check_older_than_a_day_says_so(self):
        self.write({"jan-ru/cap-tools": {"list": [self.job()]}}, checked_at="2026-11-17T06:30:00Z")
        self.assertIn("Checked 2026-11-17 06:30 UTC, 3 days ago.", self.section(self.render()))

    def test_failing_late_and_disabled_jobs_need_attention_and_ok_ones_do_not(self):
        self.write({"jan-ru/cap-tools": {"list": [
            self.job("a", "failing", ("2026-11-19T18:10:14Z", "failure"), "2026-11-12T18:00:00Z"),
            self.job("b", "late", ("2026-11-01T09:00:00Z", "success")),
            self.job("c", "late", None, None),
            self.job("d", "disabled"),
            self.job("e", "ok"),
            self.job("f", "failing", ("2026-11-19T18:10:14Z", "failure"), None),
        ]}})
        flags = self.attention(self.render())
        self.assertIn("❌ **cap-tools**: scheduled job a failed on 2026-11-19 ([run](https://github.com/jan-ru/x/actions/runs/2)), "
                      "last succeeded 2026-11-12", flags)
        self.assertIn("❌ **cap-tools**: scheduled job f failed on 2026-11-19 ([run](https://github.com/jan-ru/x/actions/runs/2)), "
                      "never succeeded", flags)
        self.assertIn("⏰ **cap-tools**: scheduled job b has not run since 2026-11-01 (weekly on Saturday at 09:00 UTC)", flags)
        self.assertIn("⏰ **cap-tools**: scheduled job c has never run (weekly on Saturday at 09:00 UTC)", flags)
        self.assertIn("⚪ **cap-tools**: scheduled job d is disabled in GitHub Actions", flags)
        self.assertNotIn("job e", flags)

    def test_without_schedules_json_there_is_no_section_and_nothing_to_flag(self):
        text = self.render()
        self.assertNotIn("## Scheduled jobs", text)
        self.assertNotIn("scheduled job", self.attention(text))

    def test_the_section_comes_after_the_releases_and_before_the_performance(self):
        self.write({"jan-ru/cap-tools": {"list": [self.job()]}})
        text = self.render()
        self.assertLess(text.index("## Releases"), text.index("## Scheduled jobs"))
        self.assertLess(text.index("## Scheduled jobs"), text.index("## Performance"))


class Performance(unittest.TestCase):
    """The Performance section (docs/adr/0010-delivery-performance.md)."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.history = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def deliveries(self, entries, repo="jan-ru/cap-tools", checked_at="2026-11-20T06:00:00Z"):
        path = self.history / repo / "deliveries.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"repo": repo, "checked_at": checked_at, "releases": entries}), encoding="utf-8")

    def section(self, **kw):
        text = report.render(self.history, SOURCES, NOW, **kw)
        return text.split("## Performance")[1].split("\n## ")[0]

    def row(self, section, name):
        return next(line for line in section.splitlines() if line.startswith(f"| {name} |"))

    def test_figures_over_the_window_with_a_median_lead_time_and_fix_releases(self):
        self.deliveries([
            {"tag": "t1", "published_at": "2026-11-01T12:00:00Z"},
            {"tag": "t2", "published_at": "2026-11-02T12:00:00Z", "previous": "t1", "commits": 3, "counted": "repository",
             "lead_time_hours": [2.0, 4.0, 30.0]},  # one day after t1: t1 was followed by a fix release
            {"tag": "t3", "published_at": "2026-11-10T12:00:00Z", "previous": "t2", "commits": 2, "counted": "repository",
             "lead_time_hours": [10.0, 100.0]},
        ])
        row = self.row(self.section(), "cap-tools")
        self.assertIn("| 3 |", row)
        self.assertIn("10.0 h <sub>5 commits</sub>", row)  # the median of 2, 4, 10, 30, 100
        self.assertIn("1 of 3 settled <sub>33 %</sub>", row)
        self.assertIn("since 2026-11-01", row)

    def test_a_release_younger_than_the_fix_window_without_a_next_one_is_not_settled(self):
        self.deliveries([{"tag": "t1", "published_at": "2026-11-19T12:00:00Z"}])
        row = self.row(self.section(), "cap-tools")
        self.assertIn("| 1 |", row)
        self.assertIn("— <sub>none settled yet</sub>", row)
        self.assertIn("— <sub>needs two releases</sub>", row)

    def test_releases_before_the_window_are_left_out_and_a_full_window_is_named(self):
        self.deliveries([
            {"tag": "old", "published_at": "2026-07-01T12:00:00Z"},
            {"tag": "new", "published_at": "2026-11-10T12:00:00Z", "previous": "old", "commits": 1, "counted": "repository",
             "lead_time_hours": [72.0]},
        ])
        row = self.row(self.section(), "cap-tools")
        self.assertIn("| 1 |", row)
        self.assertIn("3.0 days <sub>1 commit</sub>", row)
        self.assertIn("last 90 days", row)
        self.assertIn("0 of 1 settled <sub>0 %</sub>", row)

    def test_the_settings_change_the_window_and_the_fix_releases(self):
        self.deliveries([
            {"tag": "t1", "published_at": "2026-11-01T12:00:00Z"},
            {"tag": "t2", "published_at": "2026-11-05T12:00:00Z", "previous": "t1", "commits": 1, "counted": "repository",
             "lead_time_hours": [1.0]},
        ])
        row = self.row(self.section(window_days=18, fix_days=5), "cap-tools")
        self.assertIn("| 1 |", row)  # the window starts on 2026-11-02, after t1
        self.assertIn("last 18 days", row)
        self.assertIn("1.0 h <sub>1 commit</sub>", row)
        self.assertIn("1 of 2 settled", self.row(self.section(window_days=30, fix_days=5), "cap-tools"))  # t2 came 4 days after t1
        self.assertIn("0 of 2 settled", self.row(self.section(window_days=30), "cap-tools"))  # not within the default 2 days
        # only t2 is in the window; it is 15 days old with no next release, so it is settled and was not fixed
        self.assertIn("0 of 1 settled", row)

    def test_each_artifact_has_its_own_row_with_its_lighthouse_score(self):
        self.deliveries([{"artifact": "education", "tag": "e1", "published_at": "2026-11-01T12:00:00Z"},
                         {"artifact": "finance", "tag": "f1", "published_at": "2026-11-02T12:00:00Z"}], repo="jan-ru/finance-tools")
        path = collect.target(self.history, measurement(repo="jan-ru/finance-tools", artifact="finance",
                                                        performance={"lighthouse": {"performance": 0.91}}))
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(measurement(repo="jan-ru/finance-tools", artifact="finance",
                                               performance={"lighthouse": {"performance": 0.91}})), encoding="utf-8")
        collect.write_latest(self.history)
        section = self.section()
        self.assertIn(f"| {report_text.NM} |", self.row(section, "finance-tools · education"))
        self.assertTrue(self.row(section, "finance-tools · finance").endswith("| 0.91 |"))

    def test_a_file_the_collector_has_not_refreshed_is_marked(self):
        self.deliveries([{"tag": "t1", "published_at": "2026-11-01T12:00:00Z"}], checked_at="2026-11-17T06:00:00Z")
        self.assertIn("checked 3 days ago", self.row(self.section(), "cap-tools"))

    def test_without_any_history_the_section_says_so_and_nothing_is_flagged(self):
        text = report.render(self.history, SOURCES, NOW)
        self.assertIn("No delivery history collected yet", text)
        self.deliveries([{"tag": "t1", "published_at": "2026-11-01T12:00:00Z"},
                         {"tag": "t2", "published_at": "2026-11-02T00:00:00Z", "previous": "t1", "commits": 1,
                          "counted": "repository", "lead_time_hours": [500.0]}])
        attention = report.render(self.history, SOURCES, NOW).split("## Needs attention")[1].split("## Overview")[0]
        self.assertNotIn("fix release", attention)
        self.assertNotIn("lead time", attention.lower())


if __name__ == "__main__":
    unittest.main()
