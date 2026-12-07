"""Tests for scripts/self_metrics.py and scripts/unittest_json.py: control-tower's own metrics.json."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

import self_metrics
import unittest_json

ENV = {"GITHUB_REPOSITORY": "jan-ru/control-tower", "GITHUB_SHA": "a" * 40, "GITHUB_REF": "refs/heads/main",
       "GITHUB_SERVER_URL": "https://github.com", "GITHUB_RUN_ID": "42"}
NOW = datetime(2026, 12, 7, 12, 0, tzinfo=timezone.utc)
UNITTEST = {"passed": 150, "failed": 1, "skipped": 2}
COVERAGE = {"totals": {"percent_covered": 90.94}}
VITEST = {"numPassedTests": 25, "numFailedTests": 0, "numPendingTests": 1, "numTodoTests": 1}
AUDIT = {"metadata": {"vulnerabilities": {"info": 3, "low": 1, "moderate": 2, "high": 0, "critical": 0}}}
ALL = {"unittest.json": UNITTEST, "coverage.json": COVERAGE, "vitest.json": VITEST, "pnpm-audit.json": AUDIT}


class Compose(unittest.TestCase):
    def test_every_report_present(self):
        doc = self_metrics.compose(ALL, [("tests", "success"), ("github-config", "failure")], ENV, NOW)
        self.assertEqual(doc, {
            "schema_version": 1, "repo": "jan-ru/control-tower", "commit": "a" * 40, "ref": "refs/heads/main",
            "measured_at": "2026-12-07T12:00:00Z",
            "source": {"run_url": "https://github.com/jan-ru/control-tower/actions/runs/42"},
            "quality": {"tests": {"passed": 175, "failed": 1, "skipped": 4}},
            "security": {"vulnerabilities": {"scanner": "pnpm-audit", "critical": 0, "high": 0, "medium": 2, "low": 1}},
            "gates": [{"name": "tests", "passed": True}, {"name": "github-config", "passed": False}],
            "packages": [
                {"name": "scripts", "quality": {"tests": UNITTEST, "coverage_pct": 90.9}},
                {"name": "github-config", "quality": {"tests": {"passed": 25, "failed": 0, "skipped": 2}},
                 "security": {"vulnerabilities": {"scanner": "pnpm-audit", "critical": 0, "high": 0, "medium": 2, "low": 1}}},
            ],
        })

    def test_the_repository_has_no_coverage_figure(self):
        self.assertNotIn("coverage_pct", self_metrics.compose(ALL, [], ENV, NOW)["quality"])

    def test_a_missing_report_leaves_its_figure_out(self):
        doc = self_metrics.compose({"unittest.json": UNITTEST}, [], ENV, NOW)
        self.assertEqual(doc["quality"], {"tests": UNITTEST})
        self.assertEqual(doc["packages"], [{"name": "scripts", "quality": {"tests": UNITTEST}}, {"name": "github-config"}])
        self.assertNotIn("security", doc)
        self.assertNotIn("gates", doc)

    def test_nothing_measured_is_still_a_valid_shape(self):
        doc = self_metrics.compose({}, [], {k: v for k, v in ENV.items() if k != "GITHUB_RUN_ID"}, NOW)
        self.assertNotIn("quality", doc)
        self.assertNotIn("source", doc)
        self.assertEqual(doc["packages"], [{"name": "scripts"}, {"name": "github-config"}])

    def test_a_pull_request_names_its_head_branch_as_the_ref(self):
        env = {**ENV, "GITHUB_REF": "refs/pull/36/merge", "GITHUB_HEAD_REF": "feat/self-metrics"}
        doc = self_metrics.compose({}, [], env, NOW)
        self.assertEqual((doc["ref"], doc["commit"]), ("refs/heads/feat/self-metrics", "a" * 40))
        self.assertEqual(self_metrics.compose({}, [], ENV, NOW)["ref"], "refs/heads/main")

    def test_a_gate_passes_only_on_success(self):
        doc = self_metrics.compose({}, [("a", "success"), ("b", "failure"), ("c", "cancelled"), ("d", "skipped")], ENV, NOW)
        self.assertEqual([g["passed"] for g in doc["gates"]], [True, False, False, False])

    def test_a_gate_argument_must_be_name_equals_outcome(self):
        self.assertEqual(self_metrics.gate("unit tests=success"), ("unit tests", "success"))
        for bad in ("nothing", "=success"):
            with self.subTest(bad), self.assertRaises(Exception):
                self_metrics.gate(bad)


class Main(unittest.TestCase):
    def test_reads_the_reports_directory_and_validates_against_the_schema(self):
        with tempfile.TemporaryDirectory() as tmp:
            reports = Path(tmp)
            for name, content in ALL.items():
                (reports / name).write_text(json.dumps(content), encoding="utf-8")
            out = subprocess.run([sys.executable, str(Path(__file__).with_name("self_metrics.py")), str(reports), "--gate", "tests=success"],
                                 capture_output=True, text=True, env={**os.environ, **ENV}, check=True)
            doc = json.loads(out.stdout)
            self.assertEqual(doc["packages"][0]["quality"]["coverage_pct"], 90.9)
            check = os.environ.get("CHECK")
            if os.environ.get("CHECK_REAL") and check:
                path = reports / "metrics.json"
                path.write_text(out.stdout, encoding="utf-8")
                schema = Path(__file__).resolve().parent.parent / "schema" / "metrics.v1.schema.json"
                subprocess.run([*check.split(), "--schemafile", str(schema), str(path)], check=True, capture_output=True)


class UnittestJson(unittest.TestCase):
    def test_counts(self):
        class Case(unittest.TestCase):
            def test_pass(self): pass
            def test_fail(self): self.fail("x")
            def test_error(self): raise OSError("x")
            @unittest.skip("x")
            def test_skip(self): pass
            @unittest.expectedFailure
            def test_expected(self): self.fail("x")
            @unittest.expectedFailure
            def test_unexpected(self): pass
        result = unittest.TestResult()
        unittest.defaultTestLoader.loadTestsFromTestCase(Case).run(result)
        self.assertEqual(unittest_json.counts(result), {"passed": 1, "failed": 3, "skipped": 1})


if __name__ == "__main__":
    unittest.main()
