"""Tests for scripts/availability.py. Standard library only:  python3 -m unittest discover -s scripts"""

import contextlib
import io
import json
import tempfile
import unittest
import zipfile
from unittest import mock
from datetime import datetime, timedelta, timezone
from pathlib import Path

import availability

NOW = datetime(2026, 12, 20, 12, 0, tzinfo=timezone.utc)


def result(started="2026-12-20T07:00:01.000Z", outcome="ok", pages=None, schema=1) -> dict:
    pages = pages if pages is not None else [{"path": "/", "outcome": "up", "status": 200, "ms": 180, "checks": 1}]
    return {"schema": schema, "started_at": started, "outcome": outcome, "pages": pages}


def archive(content: bytes | None, name: str = "probe-result.json") -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as z:
        if content is not None:
            z.writestr(name, content)
    return buffer.getvalue()


class Api:
    """A GitHub stand-in: artifacts by name, newest first, each holding the bytes of a zip."""

    def __init__(self, artifacts: dict[str, bytes | None]):
        self.artifacts = artifacts
        self.calls: list[str] = []

    def __call__(self, *args: str) -> bytes:
        endpoint = args[-1]
        self.calls.append(endpoint)
        if "/zip" in endpoint:
            ident = int(endpoint.split("/artifacts/")[1].split("/")[0])
            return list(self.artifacts.values())[ident]
        listed = [{"id": i, "name": n, "expired": False} for i, n in enumerate(self.artifacts)]
        return json.dumps({"artifacts": listed}).encode()


class Parse(unittest.TestCase):
    def test_a_result_is_reduced_to_when_it_started_its_outcome_and_each_page(self):
        run = availability.parse_result(json.dumps(result(pages=[
            {"path": "/", "outcome": "up", "status": 200, "ms": 180, "checks": 1},
            {"path": "/financials", "outcome": "slow", "status": 200, "ms": 4120, "checks": 3}], outcome="incident")).encode())
        self.assertEqual(run, {"at": "2026-12-20T07:00:01Z", "outcome": "incident", "pages": [
            {"path": "/", "outcome": "up", "ms": 180}, {"path": "/financials", "outcome": "slow", "ms": 4120}]})

    def test_a_file_this_does_not_read_is_none(self):
        for bad in (b"not json", b"[]", json.dumps(result(schema=2)).encode(), json.dumps(result(outcome="meh")).encode(),
                    json.dumps(result(pages=[])).encode(), json.dumps(result(started="yesterday")).encode(),
                    json.dumps(result(pages=[{"path": "/", "outcome": "sideways"}])).encode()):
            with self.subTest(bad=bad[:30]):
                self.assertIsNone(availability.parse_result(bad))


class Collect(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.history = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def collect(self, artifacts, repos=("jan-ru/a",)):
        with contextlib.redirect_stderr(io.StringIO()) as err:
            docs, errors = availability.collect(repos, self.history, Api(artifacts), NOW)
        return docs, errors, err.getvalue()

    def test_each_probe_artifact_becomes_a_run_in_time_order_and_other_artifacts_are_ignored(self):
        docs, errors, _ = self.collect({
            "probe-2-1": archive(json.dumps(result("2026-12-20T07:00:00Z")).encode()),
            "metrics": archive(b"{}"),
            "probe-1-1": archive(json.dumps(result("2026-12-19T07:00:00Z", "incident",
                                                   [{"path": "/", "outcome": "down", "status": "timeout", "ms": 10000}])).encode())})
        self.assertEqual(errors, [])
        doc = docs["jan-ru/a"]
        self.assertEqual([(r["id"], r["outcome"]) for r in doc["runs"]], [("probe-1-1", "incident"), ("probe-2-1", "ok")])
        self.assertEqual(doc["checked_at"], "2026-12-20T12:00:00Z")

    def test_a_stored_run_is_kept_and_not_downloaded_again(self):
        path = self.history / "jan-ru/a"
        path.mkdir(parents=True)
        old = {"id": "probe-1-1", "at": "2026-12-19T07:00:00Z", "outcome": "ok", "pages": [{"path": "/", "outcome": "up", "ms": 1}]}
        (path / "probe.json").write_text(json.dumps({"runs": [old]}))
        api = Api({"probe-2-1": archive(json.dumps(result()).encode()), "probe-1-1": archive(b"gone")})
        with contextlib.redirect_stderr(io.StringIO()):
            docs, _ = availability.collect(["jan-ru/a"], self.history, api, NOW)
        self.assertEqual([r["id"] for r in docs["jan-ru/a"]["runs"]], ["probe-1-1", "probe-2-1"])
        self.assertEqual(docs["jan-ru/a"]["runs"][0], old)
        self.assertEqual([c for c in api.calls if "/zip" in c], ["repos/jan-ru/a/actions/artifacts/0/zip"])

    def test_an_artifact_that_is_not_a_result_is_skipped_and_counted_never_stored(self):
        docs, errors, err = self.collect({"probe-1-1": archive(b"nonsense"), "probe-2-1": archive(None),
                                          "probe-3-1": b"not a zip"})
        self.assertEqual((docs["jan-ru/a"]["runs"], errors), ([], []))
        self.assertIn("3 probe artifact(s) skipped", err)

    def test_a_repository_that_cannot_be_read_keeps_its_runs_and_says_why(self):
        path = self.history / "jan-ru/a"
        path.mkdir(parents=True)
        (path / "probe.json").write_text(json.dumps({"checked_at": "2026-12-19T12:00:00Z", "runs": [{"id": "probe-1-1"}]}))

        def broken(*args):
            raise RuntimeError("no access")
        with contextlib.redirect_stderr(io.StringIO()):
            docs, errors = availability.collect(["jan-ru/a", "jan-ru/b"], self.history, broken, NOW)
        self.assertEqual(docs["jan-ru/a"]["runs"], [{"id": "probe-1-1"}])
        self.assertEqual(docs["jan-ru/a"]["error"], "no access")
        self.assertEqual(len(errors), 2)  # jan-ru/b too: one broken source does not hide the other

    def test_listing_pages_until_a_page_holds_only_artifacts_already_stored(self):
        pages = {1: ["probe-5-1", "probe-4-1"], 2: ["probe-3-1", "probe-2-1"], 3: ["probe-1-1", "x"]}
        asked = []

        def api(*args):
            asked.append(args[-1])
            page = int(args[-1].split("&page=")[1])
            return json.dumps({"artifacts": [{"id": 0, "name": n, "expired": False} for n in pages[page]]}).encode()
        with mock.patch.object(availability, "PAGES_PER_LISTING", 2):
            found = availability.listing(api, "jan-ru/a", {"probe-3-1", "probe-2-1", "probe-1-1"})
        self.assertEqual([a["name"] for a in found], ["probe-5-1", "probe-4-1"])
        self.assertEqual(len(asked), 2)  # page 2 held only stored runs: page 3 is not read

    def test_an_artifact_created_before_since_is_not_downloaded(self):
        ages = {"probe-2-1": 34, "probe-1-1": 36}
        downloaded = []

        def api(*args):
            if "/zip" in args[-1]:
                downloaded.append(args[-1])
                return archive(json.dumps(result()).encode())
            return json.dumps({"artifacts": [{"id": i, "name": n, "expired": False,
                                              "created_at": f"{NOW - timedelta(days=days):%Y-%m-%dT%H:%M:%SZ}"}
                                             for i, (n, days) in enumerate(ages.items())]}).encode()
        docs, errors = availability.collect(["jan-ru/a"], self.history, api, NOW, since=NOW - timedelta(days=35))
        self.assertEqual(([r["id"] for r in docs["jan-ru/a"]["runs"]], errors), (["probe-2-1"], []))
        self.assertEqual(downloaded, ["repos/jan-ru/a/actions/artifacts/0/zip"])

    def test_listing_stops_at_a_page_that_holds_any_artifact_created_before_since(self):
        pages = {1: [("probe-2-1", "2026-12-19T07:00:00Z"), ("metrics", "2026-11-01T07:00:00Z")],
                 2: [("probe-1-1", "2026-10-01T07:00:00Z"), ("x", "2026-10-01T07:00:00Z")]}
        asked = []

        def api(*args):
            asked.append(args[-1])
            page = int(args[-1].split("&page=")[1])
            return json.dumps({"artifacts": [{"id": 0, "name": n, "expired": False, "created_at": at} for n, at in pages[page]]}).encode()
        with mock.patch.object(availability, "PAGES_PER_LISTING", 2):
            found = availability.listing(api, "jan-ru/a", set(), datetime(2026, 11, 15, tzinfo=timezone.utc))
        self.assertEqual([a["name"] for a in found], ["probe-2-1"])
        self.assertEqual(len(asked), 1)

    def test_the_repositories_are_those_whose_source_says_probe_true_once_each(self):
        config = {"source": [{"repo": "jan-ru/a", "probe": True}, {"repo": "jan-ru/b"}, {"repo": "jan-ru/a", "probe": True},
                             {"repo": "jan-ru/c", "probe": False}]}
        self.assertEqual(availability.probed(config), ["jan-ru/a"])

    def test_the_repository_s_own_sources_toml_lists_my_svelte_app_as_probed(self):
        import sources
        self.assertIn("jan-ru/my-svelte-app", availability.probed(sources.load(availability.ROOT)))


if __name__ == "__main__":
    unittest.main()
