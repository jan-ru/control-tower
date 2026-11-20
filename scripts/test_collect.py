"""Tests for scripts/collect.py. Standard library only:  python3 -m unittest discover -s scripts

The schema check is replaced by a stub here (scripts/validate.sh tests the schema itself); one test runs the real
check-jsonschema over the examples when CHECK_REAL=1, as CI does.
"""

import io
import json
import os
import tempfile
import unittest
import zipfile
from pathlib import Path

import collect

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"


def example(name: str) -> dict:
    return json.loads((EXAMPLES / "valid" / name).read_text(encoding="utf-8"))


def measurement(**over) -> dict:
    data = {
        "schema_version": 1,
        "repo": "jan-ru/cap-tools",
        "commit": "7f6184d7f3d91f780fbcfc9e385e5f3702c22e90",
        "ref": "refs/heads/main",
        "measured_at": "2026-11-20T10:05:00Z",
    }
    data.update(over)
    return data


def candidate(data) -> collect.Candidate:
    return collect.Candidate("https://example.test/run/1", json.dumps(data).encode())


def passes(_data):
    return None


class Collect(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.history = Path(self.tmp.name) / "history"

    def tearDown(self):
        self.tmp.cleanup()

    def run_collect(self, *candidates, repo="jan-ru/cap-tools", schema=passes):
        sources = [{"repo": repo, "kind": "fake"}]
        return collect.collect(sources, self.history, {"fake": lambda _s: list(candidates)}, schema)

    def test_stores_a_valid_file_by_repo_artifact_and_commit(self):
        report = self.run_collect(candidate(measurement()))
        self.assertEqual(report.stored, ["jan-ru/cap-tools/_repository/7f6184d7f3d91f780fbcfc9e385e5f3702c22e90.json"])
        self.assertFalse(report.failed)
        stored = json.loads((self.history / report.stored[0]).read_text(encoding="utf-8"))
        self.assertEqual(stored, measurement())

    def test_a_named_artifact_gets_its_own_directory(self):
        report = self.run_collect(candidate(measurement(repo="jan-ru/cap-tools", artifact="education")))
        self.assertTrue(report.stored[0].startswith("jan-ru/cap-tools/education/"))

    def test_a_commit_already_stored_is_not_replaced(self):
        self.run_collect(candidate(measurement()))
        report = self.run_collect(candidate(measurement(measured_at="2026-11-21T00:00:00Z")))
        self.assertEqual(report.stored, [])
        self.assertEqual(len(report.already), 1)
        stored = json.loads(next(self.history.glob("*/*/*/*.json")).read_text(encoding="utf-8"))
        self.assertEqual(stored["measured_at"], "2026-11-20T10:05:00Z")

    def test_schema_failure_is_reported_not_stored(self):
        report = self.run_collect(candidate(measurement()), schema=lambda _d: "commit: too short")
        self.assertEqual(report.stored, [])
        self.assertIn("schema: commit: too short", report.invalid[0])
        self.assertTrue(report.failed)

    def test_a_file_naming_another_repo_is_rejected(self):
        report = self.run_collect(candidate(measurement(repo="jan-ru/finance-tools")))
        self.assertIn("fetched from jan-ru/cap-tools", report.invalid[0])
        self.assertFalse(list(self.history.glob("*/*/*/*.json")))

    def test_duplicate_package_names_are_rejected(self):
        report = self.run_collect(candidate(measurement(packages=[{"name": "cap_aas"}, {"name": "cap_aas"}])))
        self.assertIn("not unique: cap_aas", report.invalid[0])

    def test_not_json_is_reported(self):
        report = self.run_collect(collect.Candidate("https://example.test/x", b"{broken"))
        self.assertIn("not JSON", report.invalid[0])

    def test_a_source_that_fails_does_not_stop_the_others(self):
        def broken(_s):
            raise RuntimeError("HTTP 404")

        sources = [{"repo": "jan-ru/gone", "kind": "broken"}, {"repo": "jan-ru/cap-tools", "kind": "fake"}]
        fetchers = {"broken": broken, "fake": lambda _s: [candidate(measurement())]}
        report = collect.collect(sources, self.history, fetchers, passes)
        self.assertEqual(len(report.errors), 1)
        self.assertEqual(len(report.stored), 1)
        self.assertTrue(report.failed)

    def test_nothing_published_is_not_a_failure(self):
        report = self.run_collect()
        self.assertEqual(report.empty, ["jan-ru/cap-tools"])
        self.assertFalse(report.failed)

    def test_latest_compares_instants_not_strings(self):
        # 10:30+02:00 is 08:30Z, earlier than 09:00Z, although it sorts later as a string.
        older = measurement(commit="a" * 40, measured_at="2026-11-20T10:30:00+02:00")
        newer = measurement(commit="b" * 40, measured_at="2026-11-20T09:00:00Z")
        self.run_collect(candidate(older), candidate(newer))
        latest = json.loads((self.history / "latest.json").read_text(encoding="utf-8"))
        self.assertEqual(len(latest), 1)
        self.assertEqual(latest[0]["commit"], "b" * 40)
        self.assertEqual(latest[0]["file"], f"jan-ru/cap-tools/_repository/{'b' * 40}.json")

    def test_latest_has_one_entry_per_repo_and_artifact(self):
        self.run_collect(candidate(measurement(artifact="finance")), candidate(measurement(artifact="education")), candidate(measurement()))
        latest = json.loads((self.history / "latest.json").read_text(encoding="utf-8"))
        self.assertEqual(sorted(e.get("artifact", "-") for e in latest), ["-", "education", "finance"])


class Fetchers(unittest.TestCase):
    @staticmethod
    def zipped(files: dict) -> bytes:
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w") as z:
            for name, content in files.items():
                z.writestr(name, content)
        return buffer.getvalue()

    def test_artifact_takes_the_newest_unexpired_one_from_the_branch(self):
        listing = {
            "artifacts": [
                {"id": 1, "created_at": "2026-11-19T00:00:00Z", "expired": False, "workflow_run": {"id": 11, "head_branch": "main"}},
                {"id": 2, "created_at": "2026-11-21T00:00:00Z", "expired": False, "workflow_run": {"id": 12, "head_branch": "feature"}},
                {"id": 3, "created_at": "2026-11-22T00:00:00Z", "expired": True, "workflow_run": {"id": 13, "head_branch": "main"}},
                {"id": 4, "created_at": "2026-11-20T00:00:00Z", "expired": False, "workflow_run": {"id": 14, "head_branch": "main"}},
            ]
        }
        calls = []

        def api(*args):
            calls.append(args[-1])
            if "artifacts?" in args[-1]:
                return json.dumps(listing).encode()
            return self.zipped({"metrics.json": "{}"})

        found = collect.fetch_artifact({"repo": "jan-ru/cap-tools", "name": "metrics", "branch": "main"}, api)
        self.assertEqual(calls[-1], "repos/jan-ru/cap-tools/actions/artifacts/4/zip")
        self.assertEqual(found[0].origin, "https://github.com/jan-ru/cap-tools/actions/runs/14")
        self.assertEqual(found[0].content, b"{}")

    def test_artifact_without_metrics_json_is_an_error(self):
        def api(*args):
            if "artifacts?" in args[-1]:
                return json.dumps({"artifacts": [{"id": 1, "created_at": "x", "workflow_run": {"id": 1, "head_branch": "main"}}]}).encode()
            return self.zipped({"other.txt": ""})

        with self.assertRaises(ValueError):
            collect.fetch_artifact({"repo": "r/r", "name": "metrics", "branch": "main"}, api)

    def test_no_artifact_yet_is_empty(self):
        found = collect.fetch_artifact({"repo": "r/r", "name": "metrics", "branch": "main"}, lambda *_a: b'{"artifacts": []}')
        self.assertEqual(found, [])

    def test_releases_take_only_metrics_json_assets(self):
        releases = [
            {"assets": [{"id": 7, "name": "metrics.json", "browser_download_url": "https://x/2026.11.15/metrics.json"}, {"id": 8, "name": "coverage.md", "browser_download_url": "u"}]},
            {"assets": [{"id": 9, "name": "overview.pdf", "browser_download_url": "u"}]},
        ]

        def api(*args):
            return json.dumps(releases).encode() if "releases?" in args[-1] else b'{"asset": 7}'

        found = collect.fetch_releases({"repo": "jan-ru/finance-tools", "releases": 5}, api)
        self.assertEqual([c.origin for c in found], ["https://x/2026.11.15/metrics.json"])
        self.assertEqual(found[0].content, b'{"asset": 7}')


@unittest.skipUnless(os.environ.get("CHECK_REAL"), "set CHECK_REAL=1 to run check-jsonschema")
class RealSchema(unittest.TestCase):
    def test_valid_examples_pass_and_an_invalid_one_fails(self):
        for path in (EXAMPLES / "valid").glob("*.json"):
            data = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(collect.problems(data, data["repo"]), [], path.name)
        bad = json.loads((EXAMPLES / "invalid" / "null-for-not-measured.json").read_text(encoding="utf-8"))
        self.assertTrue(collect.problems(bad, bad["repo"]))


if __name__ == "__main__":
    unittest.main()
