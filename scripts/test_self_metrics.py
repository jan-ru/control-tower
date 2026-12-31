"""Tests for scripts/self_metrics.py and scripts/unittest_json.py: control-tower's own metrics.json."""

import contextlib
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
from datetime import datetime, timezone
from pathlib import Path

import self_metrics
import unittest_json

ROOT = Path(__file__).resolve().parent.parent

ENV = {"GITHUB_REPOSITORY": "jan-ru/control-tower", "GITHUB_SHA": "a" * 40, "GITHUB_REF": "refs/heads/main",
       "GITHUB_SERVER_URL": "https://github.com", "GITHUB_RUN_ID": "42"}
NOW = datetime(2026, 12, 7, 12, 0, tzinfo=timezone.utc)
UNITTEST = {"passed": 150, "failed": 1, "skipped": 2}
COVERAGE = {"totals": {"percent_covered": 90.94, "covered_lines": 1819, "num_statements": 2000}}
VITEST_COVERAGE = {"total": {"lines": {"total": 250, "covered": 200, "skipped": 0, "pct": 80}}}
VITEST = {"numPassedTests": 25, "numFailedTests": 0, "numPendingTests": 1, "numTodoTests": 1}
AUDIT = {"metadata": {"vulnerabilities": {"info": 3, "low": 1, "moderate": 2, "high": 0, "critical": 0}}}
APP_VITEST = {"numPassedTests": 100, "numFailedTests": 2, "numPendingTests": 0, "numTodoTests": 0}
APP_COVERAGE = {"total": {"lines": {"total": 750, "covered": 750, "skipped": 0, "pct": 100}}}
APP_AUDIT = {"metadata": {"vulnerabilities": {"info": 0, "low": 4, "moderate": 0, "high": 1, "critical": 1}}}
ALL = {"unittest.json": UNITTEST, "coverage.json": COVERAGE, "vitest.json": VITEST,
       "vitest-coverage/coverage-summary.json": VITEST_COVERAGE, "pnpm-audit.json": AUDIT,
       "report-app/vitest.json": APP_VITEST, "report-app/vitest-coverage/coverage-summary.json": APP_COVERAGE,
       "report-app/pnpm-audit.json": APP_AUDIT}
CONFIG_FOUND = {"scanner": "pnpm-audit", "critical": 0, "high": 0, "medium": 2, "low": 1}
APP_FOUND = {"scanner": "pnpm-audit", "critical": 1, "high": 1, "medium": 0, "low": 4}


class Compose(unittest.TestCase):
    def test_every_report_present(self):
        doc = self_metrics.compose(ALL, [("tests", "success"), ("github-config", "failure")], ENV, NOW)
        self.assertEqual(doc, {
            "schema_version": 1, "repo": "jan-ru/control-tower", "commit": "a" * 40, "ref": "refs/heads/main",
            "measured_at": "2026-12-07T12:00:00Z",
            "source": {"run_url": "https://github.com/jan-ru/control-tower/actions/runs/42"},
            "quality": {"tests": {"passed": 275, "failed": 3, "skipped": 4}, "coverage_pct": 92.3},
            "security": {"vulnerabilities": {"scanner": "pnpm-audit", "critical": 1, "high": 1, "medium": 2, "low": 5}},
            "gates": [{"name": "tests", "passed": True}, {"name": "github-config", "passed": False}],
            "packages": [
                {"name": "scripts", "quality": {"tests": UNITTEST, "coverage_pct": 90.9}},
                {"name": "github-config", "quality": {"tests": {"passed": 25, "failed": 0, "skipped": 2}, "coverage_pct": 80.0},
                 "security": {"vulnerabilities": CONFIG_FOUND}},
                {"name": "report-app",
                 "quality": {"tests": {"passed": 100, "failed": 2, "skipped": 0}, "coverage_pct": 100.0},
                 "security": {"vulnerabilities": APP_FOUND}},
            ],
        })

    def test_the_repository_coverage_is_over_every_measured_line_not_an_average(self):
        # (1819 + 200 + 750) / (2000 + 250 + 750) = 92.3 %; the average of 90.9, 80.0 and 100.0 would be 90.3
        doc = self_metrics.compose(ALL, [], ENV, NOW)
        self.assertEqual(doc["quality"]["coverage_pct"], 92.3)

    def test_without_every_coverage_report_the_repository_has_no_coverage_figure(self):
        for missing in ("coverage.json", "vitest-coverage/coverage-summary.json",
                        "report-app/vitest-coverage/coverage-summary.json"):
            with self.subTest(missing):
                doc = self_metrics.compose({k: v for k, v in ALL.items() if k != missing}, [], ENV, NOW)
                self.assertNotIn("coverage_pct", doc["quality"])
        doc = self_metrics.compose({k: v for k, v in ALL.items() if k != "coverage.json"}, [], ENV, NOW)
        self.assertEqual(doc["packages"][1]["quality"]["coverage_pct"], 80.0)  # the package keeps its own

    def test_a_coverage_report_with_no_lines_measures_nothing(self):
        empty = {"total": {"lines": {"total": 0, "covered": 0, "skipped": 0, "pct": "Unknown"}}}
        doc = self_metrics.compose({**ALL, "vitest-coverage/coverage-summary.json": empty}, [], ENV, NOW)
        self.assertNotIn("coverage_pct", doc["quality"])
        self.assertNotIn("coverage_pct", doc["packages"][1]["quality"])

    def test_without_both_audits_the_repository_has_no_advisories_and_each_package_keeps_its_own(self):
        cases = (("pnpm-audit.json", None, APP_FOUND), ("report-app/pnpm-audit.json", CONFIG_FOUND, None))
        for missing, config, app in cases:
            with self.subTest(missing):
                doc = self_metrics.compose({k: v for k, v in ALL.items() if k != missing}, [], ENV, NOW)
                self.assertNotIn("security", doc)
                found = [p.get("security", {}).get("vulnerabilities") for p in doc["packages"][1:]]
                self.assertEqual(found, [config, app])

    def test_an_audit_that_failed_is_not_measured(self):
        failed = {"error": {"code": "ERR_PNPM_AUDIT_BAD_RESPONSE", "message": "The audit endpoint did not answer"}}
        cases = (("pnpm-audit.json", [None, APP_FOUND]), ("report-app/pnpm-audit.json", [CONFIG_FOUND, None]))
        for name, others in cases:
            with self.subTest(name):
                doc = self_metrics.compose({**ALL, name: failed}, [], ENV, NOW)
                self.assertNotIn("security", doc)
                found = [p.get("security", {}).get("vulnerabilities") for p in doc["packages"][1:]]
                self.assertEqual(found, others)

    def test_a_missing_report_leaves_its_figure_out(self):
        doc = self_metrics.compose({"unittest.json": UNITTEST}, [], ENV, NOW)
        self.assertEqual(doc["quality"], {"tests": UNITTEST})
        self.assertEqual(doc["packages"], [{"name": "scripts", "quality": {"tests": UNITTEST}},
                                           {"name": "github-config"}, {"name": "report-app"}])
        self.assertNotIn("security", doc)
        self.assertNotIn("gates", doc)

    def test_nothing_measured_is_still_a_valid_shape(self):
        doc = self_metrics.compose({}, [], {k: v for k, v in ENV.items() if k != "GITHUB_RUN_ID"}, NOW)
        self.assertNotIn("quality", doc)
        self.assertNotIn("source", doc)
        self.assertEqual(doc["packages"], [{"name": "scripts"}, {"name": "github-config"}, {"name": "report-app"}])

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

    def test_the_secrets_found_are_the_repositorys_and_none_is_not_measured(self):
        doc = self_metrics.compose(ALL, [], ENV, NOW, secrets_found=0)
        self.assertEqual(doc["security"]["secrets_found"], 0)  # 0 is a measurement, and is written
        self.assertEqual(doc["security"]["vulnerabilities"]["scanner"], "pnpm-audit")
        for package in doc["packages"][1:]:
            self.assertNotIn("secrets_found", package["security"])  # never a package's (ADR-0005)
        self.assertEqual(self_metrics.compose({}, [], ENV, NOW, secrets_found=3)["security"], {"secrets_found": 3})
        self.assertNotIn("secrets_found", self_metrics.compose(ALL, [], ENV, NOW)["security"])
        self.assertNotIn("security", self_metrics.compose({}, [], ENV, NOW, secrets_found=None))

    def test_a_secrets_found_argument_is_a_count_and_empty_is_not_measured(self):
        self.assertEqual(self_metrics.secrets_count("0"), 0)
        self.assertEqual(self_metrics.secrets_count("12"), 12)
        self.assertIsNone(self_metrics.secrets_count(""))
        for bad in ("-1", "two", "1.5", " 3"):
            with self.subTest(bad), self.assertRaises(Exception):
                self_metrics.secrets_count(bad)


class Main(unittest.TestCase):
    def run_script(self, reports: Path, *args: str) -> dict:
        out = subprocess.run([sys.executable, str(Path(__file__).with_name("self_metrics.py")), str(reports), *args],
                             capture_output=True, text=True, env={**os.environ, **ENV}, check=True)
        return json.loads(out.stdout)

    def test_reads_the_reports_directory_and_validates_against_the_schema(self):
        with tempfile.TemporaryDirectory() as tmp:
            reports = Path(tmp)
            for name, content in ALL.items():
                (reports / name).parent.mkdir(parents=True, exist_ok=True)
                (reports / name).write_text(json.dumps(content), encoding="utf-8")
            doc = self.run_script(reports, "--gate", "tests=success", "--secrets-found", "0")
            self.assertEqual(doc["packages"][0]["quality"]["coverage_pct"], 90.9)
            self.assertEqual(doc["quality"]["coverage_pct"], 92.3)
            self.assertEqual(doc["security"]["secrets_found"], 0)
            check = os.environ.get("CHECK")
            if os.environ.get("CHECK_REAL") and check:
                path = reports / "metrics.json"
                path.write_text(json.dumps(doc), encoding="utf-8")
                schema = Path(__file__).resolve().parent.parent / "schema" / "metrics.v1.schema.json"
                subprocess.run([*check.split(), "--schemafile", str(schema), str(path)], check=True, capture_output=True)

    def test_a_report_that_is_no_json_is_not_measured(self):
        for content in (b"", b'{"numPassedTests": 2', b"\xff"):
            with self.subTest(content), tempfile.TemporaryDirectory() as tmp:
                for name in ALL:
                    (Path(tmp) / name).parent.mkdir(parents=True, exist_ok=True)
                    (Path(tmp) / name).write_bytes(content)
                doc = self.run_script(Path(tmp))
                self.assertNotIn("quality", doc)
                self.assertNotIn("security", doc)
                self.assertEqual([p["name"] for p in doc["packages"]], ["scripts", "github-config", "report-app"])
                self.assertEqual([list(p) for p in doc["packages"]], [["name"]] * 3)

    def test_an_empty_secrets_found_from_a_failed_scan_leaves_the_field_out(self):
        with tempfile.TemporaryDirectory() as tmp:
            doc = self.run_script(Path(tmp), "--secrets-found", "")
            self.assertNotIn("security", doc)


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

    def test_exits_1_when_the_suite_fails_after_writing_its_file_and_2_on_bad_usage(self):
        class Case(unittest.TestCase):
            def test_pass(self): pass
            def test_fail(self): self.fail("x")
        suite = unittest.defaultTestLoader.loadTestsFromTestCase(Case)
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "reports" / "unittest.json"
            with (mock.patch.object(unittest.defaultTestLoader, "discover", return_value=suite),
                  contextlib.redirect_stderr(io.StringIO())):
                self.assertEqual(unittest_json.main(["unittest_json.py", str(out)]), 1)
            self.assertEqual(json.loads(out.read_text(encoding="utf-8")), {"passed": 1, "failed": 1, "skipped": 0})
        stderr = io.StringIO()
        with contextlib.redirect_stderr(stderr):
            self.assertEqual(unittest_json.main(["unittest_json.py"]), 2)
        self.assertIn("usage:", stderr.getvalue())


class Workflow(unittest.TestCase):
    """.github/workflows/metrics.yml, read as text: the runner has no YAML parser in the standard library."""

    def steps(self) -> dict[str, str]:
        text = (ROOT / ".github" / "workflows" / "metrics.yml").read_text(encoding="utf-8")
        found = {}
        for step in text.split("\n      - ")[1:]:
            ident = re.search(r"^\s*(?:id|name): (.+)$", step, re.MULTILINE)
            found[ident.group(1).strip() if ident else step.splitlines()[0]] = step
        return found

    def test_metrics_yml_writes_the_file_whatever_its_steps_did_checks_it_and_uploads_it_only_on_a_push(self):
        steps = self.steps()
        for gate in ("schema", "tests", "github-config", "report-app"):
            self.assertIn("continue-on-error: true", steps[gate], gate)
        self.assertIn("--coverage.enabled --coverage.reporter=json-summary "
                      "--coverage.reportsDirectory=../reports/vitest-coverage", steps["github-config"])
        self.assertIn("working-directory: report-app", steps["report-app"])
        self.assertIn("--outputFile.json=../reports/report-app/vitest.json", steps["report-app"])
        self.assertIn("--coverage.enabled --coverage.reporter=json-summary", steps["report-app"])
        self.assertIn("--coverage.reportsDirectory=../reports/report-app/vitest-coverage", steps["report-app"])
        install = steps["Install report-app's dependencies"]
        self.assertIn("run: pnpm install --frozen-lockfile", install)
        self.assertIn("working-directory: report-app", install)
        self.assertIn("continue-on-error: true", install)  # it cannot stop the file
        audit = steps["Audit report-app's dependencies"]
        self.assertIn("mkdir -p ../reports/report-app", audit)  # a failed step before it leaves no directory
        self.assertIn("pnpm audit --json > ../reports/report-app/pnpm-audit.json || true", audit)
        write = steps["metrics.json"]
        self.assertNotIn("if:", write)  # runs whatever the four gates did; they cannot stop the job
        self.assertIn("${{ steps.schema.outcome }}", write)
        self.assertIn("${{ steps.tests.outcome }}", write)
        self.assertIn("${{ steps.github-config.outcome }}", write)
        self.assertIn("${{ steps.report-app.outcome }}", write)
        self.assertIn('--gate "report-app=$REPORT_APP"', write)
        self.assertIn("scripts/self_metrics.py reports", write)
        self.assertIn("--schemafile schema/metrics.v1.schema.json metrics.json", write)
        upload = next(s for s in steps.values() if "actions/upload-artifact@" in s)
        self.assertIn("if: github.event_name == 'push'", upload)
        self.assertIn("path: metrics.json", upload)
        later = list(steps)[list(steps).index("metrics.json"):]
        self.assertFalse(any("continue-on-error" in steps[k] for k in later))  # the check's failure fails the job

    def test_metrics_yml_counts_the_secrets_in_the_tree_right_after_the_checkout_and_passes_the_count_on(self):
        steps = self.steps()
        names = list(steps)
        self.assertIn("actions/checkout@", names[0])
        self.assertEqual(names[1], "secrets")  # before any step writes into the tree (ADR-0011, step 3)
        scan = steps["secrets"]
        self.assertIn("continue-on-error: true", scan)  # a failed scan never stops the file
        self.assertIn("uses: jan-ru/.github/actions/gitleaks@", scan)
        self.assertIn("scan: tree", scan)
        write = steps["metrics.json"]
        self.assertIn("SECRETS_FOUND: ${{ steps.secrets.outputs.count }}", write)
        self.assertIn('--secrets-found "$SECRETS_FOUND"', write)

    def test_metrics_yml_releases_a_tag_with_its_assets_through_the_shared_workflow(self):
        text = (ROOT / ".github" / "workflows" / "metrics.yml").read_text(encoding="utf-8")
        self.assertIn('tags: ["20[0-9][0-9].[0-9][0-9].[0-9][0-9]"]', text)
        steps = self.steps()
        names = list(steps)
        at_tag = ["sbom.cdx.json", "The release overview", "The docs site", "report-app.tar.gz", "release-assets"]
        self.assertLess(names.index("metrics.json"), names.index(at_tag[0]))
        self.assertEqual(names[names.index(at_tag[0]):names.index(at_tag[-1]) + 1], at_tag)
        for name in at_tag:
            self.assertIn("if: startsWith(github.ref, 'refs/tags/')", steps[name], name)
        self.assertIn("uses: ./overview", steps["The release overview"])
        self.assertIn("uses: ./docs-site", steps["The docs site"])
        self.assertIn("out: ${{ runner.temp }}/release-assets", steps["The docs site"])
        self.assertIn("ref: ${{ github.ref_name }}", steps["The docs site"])
        sbom = steps["sbom.cdx.json"]
        for package in ("github-config", "report-app"):  # each runs the pnpm that it pins
            self.assertIn(f"(cd {package} && pnpm sbom --sbom-format cyclonedx --lockfile-only)", sbom)
        self.assertNotIn("pnpm dlx", sbom)
        self.assertIn('scripts/merge_sboms.py control-tower "$GITHUB_REF_NAME" sbom.cdx.json', sbom)
        built = steps["report-app.tar.gz"]
        self.assertNotIn("continue-on-error", built)
        self.assertLess(built.index("pnpm bundle"), built.index(
            'tar -czf "$RUNNER_TEMP/release-assets/report-app.tar.gz" -C report-app/dist .'))
        check = (ROOT / ".github" / "workflows" / "report-app.yml").read_text(encoding="utf-8")
        self.assertIn("- run: pnpm bundle", check)  # and on every pull request
        # steps["release-assets"] is the upload step, whose artifact has the same name; this is the step that fills it
        fills = next(s for s in text.split("\n      - ") if s.startswith("name: release-assets\n"))
        self.assertIn("front-door.tar.gz", fills)
        self.assertIn("name: release-assets", steps[names[-1]])
        metrics = next(s for s in steps.values() if "name: metrics\n" in s)
        self.assertIn("if: github.event_name == 'push' && github.ref == 'refs/heads/main'", metrics)
        release = text.split("\n  release:\n", 1)[1]
        self.assertIn("needs: metrics", release)
        self.assertIn("if: startsWith(github.ref, 'refs/tags/')", release)
        self.assertRegex(release, r"uses: jan-ru/.github/.github/workflows/release.yml@[0-9a-f]{40} ")
        self.assertIn("changelog: CHANGELOG.md", release)
        self.assertIn("assets-artifact: release-assets", release)
        self.assertIn("contents: write", release)

    def test_validate_yml_checks_a_pull_requests_commits_for_secrets_under_the_required_name(self):
        text = (ROOT / ".github" / "workflows" / "validate.yml").read_text(encoding="utf-8")
        job = text.split("\n  secrets:\n", 1)[1].split("\n\n  #", 1)[0]
        self.assertIn("name: Secrets (gitleaks)", job)
        self.assertIn("if: github.event_name == 'pull_request'", job)
        self.assertIn("fetch-depth: 0", job)
        self.assertIn("uses: jan-ru/.github/actions/gitleaks@", job)
        self.assertIn("scan: commits", job)
        self.assertIn("base: ${{ github.event.pull_request.base.sha }}", job)
        self.assertIn("head: ${{ github.event.pull_request.head.sha }}", job)
        repos = (ROOT / "github-config" / "src" / "Repos.ts").read_text(encoding="utf-8")
        entry = repos.split('name: "control-tower"', 1)[1].split("}", 1)[0]
        self.assertIn('requiredChecks: ["validate", "Secrets (gitleaks)", "report-app"]', entry)


if __name__ == "__main__":
    unittest.main()
