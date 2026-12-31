"""Tests for scripts/collect.py. Standard library only:  python3 -m unittest discover -s scripts

The schema check is replaced by a stub here (scripts/validate.sh tests the schema itself); one test runs the real
check-jsonschema over the examples when CHECK_REAL=1, as CI does.
"""

import io
import json
import os
import subprocess
from unittest import mock
import tempfile
import unittest
import urllib.parse
import zipfile
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path

import advisories
import collect
import components
import github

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


NOW = datetime(2026, 11, 20, 12, 0, tzinfo=timezone.utc)


class FakeGh:
    """A stand-in for `gh api` over one repository: its branch, releases, compare lists, commit files and paths.

    Like GitHub, it lists at most `page_size` commits per compare page and answers 404 for a path it does not have.
    """

    def __init__(self, repo=None, branch="main", releases=(), unreleased=None, files=None, paths=(), page_size=100, max_listed=None,
                 between=None, last_change="2026-11-18T09:30:00+01:00"):
        self.repo, self.branch, self.releases, self.last_change = repo, branch, list(releases), last_change
        self.between = between or {}  # (base tag, head tag) -> the (SHA, committer date) of the commits in head only
        self.unreleased = unreleased or {}  # tag -> the SHAs of the commits after it, oldest first
        self.files = files or {}  # SHA -> the file names it touches
        self.paths, self.page_size, self.max_listed = set(paths), page_size, max_listed  # max_listed: compare never lists more
        self.calls = []
        self.compare_calls = {}  # tag -> how many compares asked for it

    def __call__(self, *args):
        endpoint = args[-1]
        self.calls.append(endpoint)
        base = f"repos/{self.repo or '/'.join(endpoint.split('/')[1:3])}"  # no repo given: any repository
        if endpoint == base:
            return json.dumps({"default_branch": self.branch}).encode()
        if endpoint == f"{base}/branches/{urllib.parse.quote(self.branch, safe='')}":
            return json.dumps({"commit": {"commit": {"committer": {"date": self.last_change}}}}).encode()
        if endpoint.startswith(f"{base}/releases?"):
            params = urllib.parse.parse_qs(endpoint.split("?")[1])
            size, page = min(int(params["per_page"][0]), self.page_size), int(params["page"][0])
            return json.dumps(self.releases[(page - 1) * size : page * size]).encode()
        if endpoint.startswith(f"{base}/compare/"):
            return self.compare(endpoint.removeprefix(f"{base}/compare/"))
        if endpoint.startswith(f"{base}/commits/"):
            sha = endpoint.removeprefix(f"{base}/commits/")
            return json.dumps({"files": [{"filename": f} for f in self.files.get(sha, [])]}).encode()
        if endpoint.startswith(f"{base}/contents/"):
            path = urllib.parse.unquote(endpoint.removeprefix(f"{base}/contents/").split("?")[0])
            if path not in self.paths:
                raise subprocess.CalledProcessError(1, ["gh", "api", endpoint], stderr=b"gh: Not Found (HTTP 404)")
            return b"{}"
        raise AssertionError(f"unexpected call {endpoint}")

    def compare(self, rest):
        spec, query = rest.split("?")
        tag = urllib.parse.unquote(spec.split("...")[0])
        head = urllib.parse.unquote(spec.split("...")[1])
        params = urllib.parse.parse_qs(query)
        size, page = min(int(params["per_page"][0]), self.page_size), int(params["page"][0])
        if head != self.branch:  # two tags: the release's commits (ADR-0010)
            self.compare_calls[(tag, head)] = self.compare_calls.get((tag, head), 0) + 1
            commits = self.between.get((tag, head), [])
            listed = commits[: self.max_listed][(page - 1) * size : page * size]
            return json.dumps({"ahead_by": len(commits),
                               "commits": [{"sha": c, "commit": {"committer": {"date": d}}} for c, d in listed]}).encode()
        shas = self.unreleased.get(tag, [])
        self.compare_calls[tag] = self.compare_calls.get(tag, 0) + 1
        assert self.compare_calls[tag] < 20, "a compare loop that does not end"
        listed = shas[: self.max_listed][(page - 1) * size : page * size]
        return json.dumps({"ahead_by": len(shas), "commits": [{"sha": s} for s in listed]}).encode()

    def compares(self):
        """The compares against the branch (ADR-0007); those between two tags are in between_compares."""
        return [c for c in self.calls if "/compare/" in c and self.against_branch(c)]

    def between_compares(self):
        return [c for c in self.calls if "/compare/" in c and not self.against_branch(c)]

    def against_branch(self, call):
        return urllib.parse.unquote(call.split("?")[0].split("...")[1]) == self.branch

    def commit_calls(self):
        return [c for c in self.calls if "/commits/" in c]


def release(tag, published_at="2026-11-15T10:00:00Z", **over) -> dict:
    data = {"tag_name": tag, "published_at": published_at, "html_url": f"https://github.com/jan-ru/cap-tools/releases/tag/{tag}",
            "draft": False, "prerelease": True}
    data.update(over)
    return data


def sha(n: int) -> str:
    return f"{n:040x}"


class Collect(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.history = Path(self.tmp.name) / "history"

    def tearDown(self):
        self.tmp.cleanup()

    def run_collect(self, *candidates, repo="jan-ru/cap-tools", schema=passes, api=None, expect_errors=False):
        sources = [{"repo": repo, "kind": "fake"}]
        api = api or FakeGh()
        report = collect.collect(sources, self.history, {"fake": lambda _s: list(candidates)}, schema, api=api, now=NOW)
        if not expect_errors:
            self.assertEqual(report.errors, [])  # an unexpected call of the fake must not hide here
        return report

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
        report = collect.collect(sources, self.history, fetchers, passes, api=FakeGh(), now=NOW)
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


class RunTiming(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.history = Path(self.tmp.name) / "history"

    def tearDown(self):
        self.tmp.cleanup()

    def test_each_source_is_timed_in_both_phases_even_when_it_fails(self):
        def broken(_s):
            raise RuntimeError("HTTP 404")

        sources = [{"repo": "jan-ru/gone", "kind": "broken"}, {"repo": "jan-ru/cap-tools", "kind": "fake"}]
        fetchers = {"broken": broken, "fake": lambda _s: [candidate(measurement())]}
        report = collect.collect(sources, self.history, fetchers, passes, api=FakeGh(), now=NOW, clock=lambda: 0.0)
        self.assertEqual(report.timings, {
            "jan-ru/gone": {"metrics": 0.0, "status": 0.0},
            "jan-ru/cap-tools": {"metrics": 0.0, "status": 0.0},
        })

    def test_a_sources_metrics_time_is_its_fetch_and_its_share_of_the_schema_check_and_storing(self):
        ticks = iter(range(0, 1000, 2))  # every call of the clock is 2 seconds after the last
        sources = [{"repo": "jan-ru/cap-tools", "kind": "fake"}]
        fetchers = {"fake": lambda _s: [candidate(measurement())]}
        report = collect.collect(sources, self.history, fetchers, passes, api=FakeGh(), now=NOW, clock=lambda: float(next(ticks)))
        # fetch 0 -> 2, the batch from 4 to 6, its status 8 -> 10
        self.assertEqual(report.timings, {"jan-ru/cap-tools": {"metrics": 4.0, "status": 2.0}})

    def test_the_run_record_has_start_finish_duration_sources_and_the_run_link(self):
        started = datetime(2026, 11, 20, 11, 58, 8, tzinfo=timezone.utc)
        finished = datetime(2026, 11, 20, 12, 0, 0, tzinfo=timezone.utc)
        timings = {"jan-ru/cap-tools": {"metrics": 1.25, "status": 30.5}, "jan-ru/finance-tools": {"metrics": 2.0, "status": 70.0}}
        env = {"GITHUB_SERVER_URL": "https://github.com", "GITHUB_REPOSITORY": "jan-ru/control-tower", "GITHUB_RUN_ID": "123"}
        self.assertEqual(collect.run_record(started, finished, timings, env), {
            "started": "2026-11-20T11:58:08Z",
            "finished": "2026-11-20T12:00:00Z",
            "seconds": 112.0,
            "sources": [
                {"repo": "jan-ru/cap-tools", "metrics": 1.25, "status": 30.5},
                {"repo": "jan-ru/finance-tools", "metrics": 2.0, "status": 70.0},
            ],
            "url": "https://github.com/jan-ru/control-tower/actions/runs/123",
        })

    def test_a_local_run_has_no_link(self):
        at = datetime(2026, 11, 20, 12, 0, tzinfo=timezone.utc)
        self.assertNotIn("url", collect.run_record(at, at, {}, {}))
        partial = {"GITHUB_SERVER_URL": "https://github.com", "GITHUB_REPOSITORY": "jan-ru/control-tower"}
        self.assertNotIn("url", collect.run_record(at, at, {}, partial))  # no run id: no link to a run that is not there


def ago(days: float) -> str:
    return f"{NOW - timedelta(days=days):%Y-%m-%dT%H:%M:%SZ}"


class Window(unittest.TestCase):
    """Releases chosen by time, for a collection that starts from an empty directory (#229)."""

    def kept(self, releases, floor=0, days=90) -> list[str]:
        return [r["tag_name"] for r in collect.in_window(releases, NOW - timedelta(days=days), floor)]

    def test_every_release_since_then_newest_first_by_instant_of_publication(self):
        # GitHub lists by creation, and as strings 13:00+02:00 (11:00Z) would sort after 12:00Z
        releases = [release("b", "2026-11-10T13:00:00+02:00"), release("c", "2026-11-10T12:00:00Z"),
                    release("edge", ago(90)), release("a", "2026-11-19T00:00:00Z")]
        self.assertEqual(self.kept(releases), ["a", "c", "b", "edge"])

    def test_each_kind_of_tag_keeps_its_newest_release_before_the_window(self):
        releases = [release("2026.11.01", ago(19)), release("edu-1", ago(300)), release("2026.01.01", ago(320)),
                    release("edu-2", ago(200)), release("2026.02.01", ago(280)), release("v1", ago(400))]
        self.assertEqual(self.kept(releases), ["2026.11.01", "edu-2", "2026.02.01", "v1"])

    def test_a_kind_also_keeps_its_newest_release_before_the_window_that_has_a_metrics_json(self):
        file = {"assets": [{"name": "metrics.json"}]}
        releases = [release("edu-3", ago(100)), release("edu-2", ago(200), **file), release("edu-1", ago(300), **file)]
        self.assertEqual(self.kept(releases), ["edu-3", "edu-2"])

    def test_a_release_published_exactly_then_is_in_the_window(self):
        # one kind: were they before the window, only one of them would be kept
        self.assertEqual(self.kept([release("v2", ago(90)), release("v1", ago(90))]), ["v2", "v1"])

    def test_a_tag_without_a_digit_is_its_own_kind(self):
        releases = [release("nightly", ago(100)), release("latest", ago(200))]
        self.assertEqual(self.kept(releases), ["nightly", "latest"])

    def test_never_fewer_than_the_newest_floor(self):
        releases = [release(f"v{n}", ago(100 + n)) for n in range(1, 6)]
        self.assertEqual(self.kept(releases, floor=3), ["v1", "v2", "v3"])

    def test_a_draft_is_never_in_the_window(self):
        releases = [release("v2", None, draft=True), release("v3", ago(1), draft=True), release("v1", ago(2))]
        self.assertEqual(self.kept(releases, floor=10), ["v1"])


class Published(FakeGh):
    """FakeGh whose releases may carry a metrics.json each, downloaded by the asset's id."""

    def __init__(self, published, **kwargs):
        """`published`: (tag, published_at, artifact or None for a release without the file), in the listing's order."""
        self.assets, releases = {}, []
        for n, (tag, at, artifact) in enumerate(published, 1):
            assets = []
            if artifact:
                data = measurement(ref=f"refs/tags/{tag}", commit=sha(n), artifact=artifact, measured_at="2026-11-01T00:00:00Z")
                self.assets[n] = json.dumps(data).encode()
                assets = [{"id": n, "name": "metrics.json", "browser_download_url": f"https://example.test/{tag}"}]
            releases.append(release(tag, at, assets=assets))
        super().__init__(releases=releases, **kwargs)

    def __call__(self, *args):
        endpoint = args[-1]
        if "/releases/assets/" in endpoint:
            self.calls.append(endpoint)
            return self.assets[int(endpoint.rsplit("/", 1)[1])]
        return super().__call__(*args)

    def downloaded(self) -> list[int]:
        return sorted(int(c.rsplit("/", 1)[1]) for c in self.calls if "/releases/assets/" in c)


class WindowCollection(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.history = Path(self.tmp.name) / "history"

    def tearDown(self):
        self.tmp.cleanup()

    def collect(self, api, since=NOW - timedelta(days=90), fetchers=None) -> dict:
        sources = [{"repo": "jan-ru/cap-tools", "kind": "release"}]
        report = collect.collect(sources, self.history, fetchers, passes, api=api, now=NOW, since=since)
        self.assertEqual(report.errors + report.invalid, [])
        return report.releases["jan-ru/cap-tools"]

    def stored(self, *releases) -> dict:
        """A fetcher that fetched only the files of these (tag, artifact)."""
        return {"release": lambda _s: [candidate(measurement(ref=f"refs/tags/{tag}", commit=sha(900 + n), artifact=artifact))
                                       for n, (tag, artifact) in enumerate(releases)]}

    def test_all_the_releases_of_the_window_are_fetched(self):
        api = Published([(f"v{n}", ago(n), "finance") for n in range(1, 13)])
        self.collect(api)
        self.assertEqual(api.downloaded(), list(range(1, 13)))

    def test_an_artifact_released_long_ago_is_still_in_the_status(self):
        api = Published([(f"v{n}", ago(n), "finance") for n in range(1, 11)] + [("edu-1", ago(200), "education")])
        status = self.collect(api)
        self.assertEqual({e["artifact"]: e["tag"] for e in status["releases"]}, {"education": "edu-1", "finance": "v1"})

    def test_without_since_the_fetched_files_are_those_of_the_first_ten_listed(self):
        # the listing's order, not the publication's, and a draft takes one of the ten places
        listed = [("edu-old", ago(200), "education")] + [(f"v{n}", ago(n), "finance") for n in range(1, 13)]
        api = Published(listed)
        api.releases[1]["draft"] = True
        self.collect(api, since=None)
        self.assertEqual(api.downloaded(), list(range(1, 11)))

    def test_a_release_with_the_file_that_was_not_fetched_is_not_flagged_and_one_without_it_is(self):
        api = Published([("v3", ago(1), "finance"), ("v2", ago(2), None), ("v1", ago(3), "finance"), ("v0", ago(4), "finance")])
        status = self.collect(api, fetchers=self.stored(("v0", "finance")))
        self.assertEqual([m["tag"] for m in status["missing_metrics"]], ["v2"])
        self.assertEqual([e["tag"] for e in status["releases"]], ["v0"])  # no repository entry for the unknown artifacts

    def test_a_release_without_the_file_newer_than_one_with_it_that_was_not_fetched_is_flagged(self):
        api = Published([("v3", ago(1), "finance"), ("v2", ago(2), None), ("v1", ago(3), "finance")])
        status = self.collect(api, fetchers=self.stored(("v3", "finance")))
        self.assertEqual([m["tag"] for m in status["missing_metrics"]], ["v2"])

    def test_an_artifact_whose_newest_release_published_no_file_is_still_in_the_status(self):
        api = Published([(f"v{n}", ago(n), "finance") for n in range(1, 11)]
                        + [("edu-2", ago(200), None), ("edu-1", ago(300), "education")])
        status = self.collect(api)
        self.assertEqual({e["artifact"]: e["tag"] for e in status["releases"]}, {"education": "edu-1", "finance": "v1"})
        self.assertEqual([m["tag"] for m in status["missing_metrics"]], ["edu-2"])

    def test_an_unfetched_release_with_a_metrics_json_and_no_sbom_is_missing_one(self):
        files, bom = [{"id": 1, "name": "metrics.json"}], {"id": 7, "name": "sbom.cdx.json"}
        releases = [release("v3", ago(1), assets=[*files, bom]), release("v2", ago(2), assets=files),
                    release("v1b", ago(3)), release("v1", ago(4), assets=[*files, bom])]
        for since, missing in ((NOW - timedelta(days=90), ["v2"]), (None, [])):  # without since, only what was fetched
            with self.subTest(since=since):
                api = GhWithSboms(sboms={7: graph_sbom("pkg:npm/a@1.0.0")}, releases=releases)
                report = collect.collect([{"repo": "jan-ru/cap-tools", "kind": "release"}], self.history,
                                         self.stored(("v3", "finance")), passes, api=api, now=NOW, osv=FakeOsv(), since=since)
                self.assertEqual(report.errors, [])
                doc = report.advisories["jan-ru/cap-tools"]
                self.assertEqual([m["tag"] for m in doc.get("missing_sbom", [])], missing)

    def test_with_the_file_published_but_nothing_fetched_no_release_is_the_repository_entry(self):
        api = Published([("v2", ago(1), "finance"), ("v1", ago(2), "finance")])
        status = self.collect(api, fetchers=self.stored())
        self.assertEqual(status["releases"], [])
        self.assertNotIn("missing_metrics", status)

    def windowed(self, api, **over):
        return collect.collect([{"repo": "jan-ru/cap-tools", "kind": "release"}], self.history, None, passes, api=api, now=NOW,
                               since=NOW - timedelta(days=90), **over)

    def test_a_file_that_cannot_be_downloaded_costs_only_itself_and_the_daily_collection_all(self):
        api = Published([("v3", ago(1), "finance"), ("v2", ago(2), "finance"), ("v1", ago(3), "finance")])
        del api.assets[2]
        report = self.windowed(api)
        self.assertEqual((len(report.stored), report.parts), (2, ["measurements"]))
        self.assertEqual([(x.release["tag_name"], x.may_be_latest, x.misattributed) for x in report.lost], [("v2", False, False)])
        daily = collect.collect([{"repo": "jan-ru/cap-tools", "kind": "release"}], self.history / "daily", None, passes, api=api, now=NOW)
        self.assertEqual((daily.stored, len(daily.errors), daily.lost), ([], 1, []))

    def test_a_lost_file_may_be_the_latest_when_no_newer_one_of_its_kind_of_tag_was_read(self):
        api = Published([("v3", ago(1), "finance"), ("edu-2", ago(2), "education"), ("edu-1", ago(3), "education")])
        for lost, latest in ((1, True), (2, True), (3, False)):
            with self.subTest(lost=lost):
                held = api.assets.pop(lost)
                self.assertEqual([x.may_be_latest for x in self.windowed(api).lost], [latest])
                api.assets[lost] = held

    def test_an_invalid_file_is_lost_as_one_that_cannot_be_downloaded(self):
        api = Published([("v3", ago(1), "finance"), ("v2", ago(2), "finance"), ("v1", ago(3), "finance")])
        for invalid, tag, latest in ((1, "v3", True), (2, "v2", False)):
            for content in (b"{", b'"no object"'):
                with self.subTest(tag=tag, content=content):
                    held, api.assets[invalid] = api.assets[invalid], content
                    report = self.windowed(api)
                    api.assets[invalid] = held
                    self.assertEqual((len(report.invalid), report.errors), (1, []))
                    self.assertEqual([(x.release["tag_name"], x.may_be_latest, x.misattributed, x.error) for x in report.lost],
                                     [(tag, latest, False, None)])

    def test_a_file_about_another_ref_than_its_release_s_is_lost_for_the_release(self):
        api = Published([("v2", ago(1), "finance"), ("v1", ago(2), "finance")])
        api.assets[1] = api.assets[1].replace(b"refs/tags/v2", b"refs/heads/main")
        report = self.windowed(api)
        self.assertEqual((len(report.stored), report.errors, report.invalid), (2, [], []))
        self.assertEqual([(x.release["tag_name"], x.may_be_latest, x.misattributed) for x in report.lost], [("v2", True, True)])

    def test_an_artifact_source_s_newest_release_is_the_repository_entry_whatever_files_it_has(self):
        api = Published([("v2", ago(1), "finance"), ("v1", ago(2), None)])
        report = collect.collect([{"repo": "jan-ru/cap-tools", "kind": "artifact"}], self.history,
                                 {"artifact": lambda _s: [candidate(measurement())]}, passes, api=api, now=NOW,
                                 since=NOW - timedelta(days=90))
        status = report.releases["jan-ru/cap-tools"]
        self.assertEqual([(e.get("artifact"), e["tag"]) for e in status["releases"]], [(None, "v2")])
        self.assertNotIn("missing_metrics", status)

    def test_where_no_release_has_the_file_the_newest_is_the_repository_entry(self):
        api = Published([("v2", ago(1), None), ("v1", ago(2), None)])
        status = self.collect(api)
        self.assertEqual([(e.get("artifact"), e["tag"]) for e in status["releases"]], [(None, "v2")])
        self.assertNotIn("missing_metrics", status)

    def test_without_since_a_release_is_judged_by_the_fetched_files_as_before(self):
        api = Published([("v2", ago(1), "finance"), ("v1", ago(2), "finance")])
        status = self.collect(api, since=None, fetchers=self.stored(("v1", "finance")))
        self.assertEqual([m["tag"] for m in status["missing_metrics"]], ["v2"])


class Releases(unittest.TestCase):
    """The release status of a source (docs/adr/0007-release-status.md), from the files the collector stored."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.history = Path(self.tmp.name) / "history"

    def tearDown(self):
        self.tmp.cleanup()

    def collect(self, api, *stored, sources=None, expect_errors=False):
        """Store `stored` (measurements) for jan-ru/cap-tools, then read its releases through `api`."""
        sources = sources or [{"repo": "jan-ru/cap-tools", "kind": "fake"}]
        fetchers = {"fake": lambda _s: [candidate(m) for m in stored]}
        report = collect.collect(sources, self.history, fetchers, passes, api=api, now=NOW)
        if not expect_errors:
            self.assertEqual(report.errors, [])  # an unexpected call of the fake must not hide here
        return report

    def status(self, repo="jan-ru/cap-tools") -> dict:
        return json.loads((self.history / repo / "releases.json").read_text(encoding="utf-8"))

    def entry(self, artifact=None, repo="jan-ru/cap-tools") -> dict:
        found = [e for e in self.status(repo)["releases"] if e.get("artifact") == artifact]
        self.assertEqual(len(found), 1, found)
        return found[0]

    def at_tag(self, tag, **over) -> dict:
        return measurement(ref=f"refs/tags/{tag}", commit=over.pop("commit", sha(900)), **over)

    def test_a_release_counts_for_the_artifact_of_the_stored_file_at_its_tag(self):
        api = FakeGh(releases=[release("edu-1"), release("2026.11.15", "2026-11-16T10:00:00Z")], unreleased={"edu-1": [sha(1)]})
        self.collect(api, self.at_tag("edu-1", artifact="education"))
        self.assertEqual([e["artifact"] for e in self.status()["releases"]], ["education"])
        self.assertEqual(self.entry("education")["tag"], "edu-1")
        self.assertEqual(self.entry("education")["commits_since"], 1)

    def test_the_repository_entry_comes_first_when_a_file_names_no_artifact(self):
        api = FakeGh(releases=[release("t1"), release("t2", "2026-11-16T00:00:00Z")])
        self.collect(api, self.at_tag("t1", artifact="2fa"), self.at_tag("t2", commit=sha(901)))  # "2fa" sorts before "_repository"
        self.assertEqual([e.get("artifact") for e in self.status()["releases"]], [None, "2fa"])

    def test_before_any_file_the_newest_release_is_the_single_repository_entry(self):
        api = FakeGh(releases=[release("v1", "2026-11-01T00:00:00Z"), release("v2", "2026-11-16T00:00:00Z")])
        self.collect(api)
        self.assertEqual([(e.get("artifact"), e["tag"]) for e in self.status()["releases"]], [(None, "v2")])
        self.assertNotIn("missing_metrics", self.status())

    def test_a_release_without_a_file_before_the_first_one_with_a_file_is_ignored(self):
        api = FakeGh(releases=[release("2026.11.15", "2026-11-15T10:00:00Z"), release("2026.09.01", "2026-09-01T10:00:00Z")])
        self.collect(api, self.at_tag("2026.11.15", artifact="finance"))
        self.assertEqual([e.get("artifact") for e in self.status()["releases"]], ["finance"])  # no repository entry
        self.assertNotIn("missing_metrics", self.status())  # omitted when empty

    def test_a_release_without_a_file_after_the_first_one_is_listed_as_missing_metrics_newest_first(self):
        api = FakeGh(releases=[release("edu-b", "2026-11-16T19:54:00Z"), release("edu-a", "2026-11-15T19:54:00Z"),
                               release("fin", "2026-11-15T19:43:00Z")])
        self.collect(api, self.at_tag("fin", artifact="finance"))
        status = self.status()
        self.assertEqual([e["artifact"] for e in status["releases"]], ["finance"])
        self.assertEqual(status["missing_metrics"], [
            {"tag": "edu-b", "published_at": "2026-11-16T19:54:00Z", "url": release("edu-b")["html_url"]},
            {"tag": "edu-a", "published_at": "2026-11-15T19:54:00Z", "url": release("edu-a")["html_url"]},
        ])

    def test_missing_releases_are_sorted_newest_first_by_instant_whatever_order_and_offsets_the_api_gives(self):
        # oldest first, 19:00Z, 20:30Z, 22:30Z; as strings the order would be 20:30Z, 21:00+02:00, 00:30+02:00 the next day
        api = FakeGh(releases=[release("a", "2026-11-15T21:00:00+02:00"), release("b", "2026-11-15T20:30:00Z"),
                               release("c", "2026-11-16T00:30:00+02:00"), release("fin", "2026-11-01T00:00:00Z")])
        self.collect(api, self.at_tag("fin", artifact="finance"))
        self.assertEqual([m["tag"] for m in self.status()["missing_metrics"]], ["c", "b", "a"])

    def test_the_split_point_is_compared_as_instants_and_a_tie_counts_as_after(self):
        # 21:43+02:00 is 19:43Z. edu-early is earlier by instant but later as a string; edu-tie is at the split instant.
        api = FakeGh(releases=[release("edu-tie", "2026-11-15T21:43:00+02:00"), release("edu-early", "2026-11-15T20:00:00+02:00"),
                               release("fin", "2026-11-15T19:43:00Z")])
        self.collect(api, self.at_tag("fin", artifact="finance"))
        self.assertEqual([m["tag"] for m in self.status()["missing_metrics"]], ["edu-tie"])

    def test_the_split_point_is_the_oldest_release_with_a_file_and_edu_before_or_after_finance(self):
        for edu_at, listed in (("2026-11-15T19:54:00Z", ["edu-2026.11.15"]), ("2026-11-15T19:30:00Z", [])):
            with self.subTest(edu_at=edu_at):
                self.tmp.cleanup()
                self.setUp()
                api = FakeGh(releases=[release("edu-2026.11.15", edu_at), release("fin", "2026-11-15T19:43:00Z")])
                self.collect(api, self.at_tag("fin", artifact="finance"))
                self.assertEqual([m["tag"] for m in self.status().get("missing_metrics", [])], listed)
        # with two files, the oldest one is the split: a file-less release between them is after it
        api = FakeGh(releases=[release("fin", "2026-11-15T00:00:00Z"), release("mid", "2026-11-12T00:00:00Z"), release("edu", "2026-11-10T00:00:00Z")])
        self.collect(api, self.at_tag("fin", artifact="finance"), self.at_tag("edu", artifact="education", commit=sha(901)))
        self.assertEqual([m["tag"] for m in self.status()["missing_metrics"]], ["mid"])

    def test_a_missing_release_never_costs_a_compare(self):
        api = FakeGh(releases=[release("edu-x", "2026-11-16T00:00:00Z"), release("fin")], unreleased={"fin": [sha(1)]})
        self.collect(api, self.at_tag("fin", artifact="finance"))
        self.assertEqual(len(api.compares()), 1)

    def test_the_releases_are_paged_so_an_artifact_is_not_lost_past_the_first_page(self):
        api = FakeGh(releases=[release("v3", "2026-11-17T00:00:00Z"), release("v2", "2026-11-16T00:00:00Z"),
                               release("edu-1", "2026-11-01T00:00:00Z"), release("v1", "2026-10-01T00:00:00Z")], page_size=2)
        with mock.patch.object(github, "RELEASES_PER_PAGE", 2):
            self.collect(api, self.at_tag("edu-1", artifact="education"))
        self.assertEqual(self.entry("education")["tag"], "edu-1")  # on page 2
        pages = [c for c in api.calls if "/releases?" in c]
        self.assertEqual(pages, ["repos/jan-ru/cap-tools/releases?per_page=2&page=1", "repos/jan-ru/cap-tools/releases?per_page=2&page=2",
                                 "repos/jan-ru/cap-tools/releases?per_page=2&page=3"])  # a full page 2 asks for page 3

    def test_an_error_from_gh_carries_its_stderr_into_the_report(self):
        class Failing(FakeGh):
            def compare(self, rest):
                raise github.GhError(1, ["gh", "api", "x"], stderr=b"gh: Not Found (HTTP 404)")

        report = self.collect(Failing(releases=[release("v1")]), expect_errors=True)
        self.assertEqual(len(report.errors), 1)
        self.assertIn("HTTP 404", report.errors[0])

    def test_gh_raises_an_error_that_shows_stderr_and_still_reads_as_not_found(self):
        failure = subprocess.CalledProcessError(1, ["gh", "api", "x"], stderr=b"gh: Not Found (HTTP 404)")
        with mock.patch.object(subprocess, "run", side_effect=failure):
            with self.assertRaises(subprocess.CalledProcessError) as caught:
                github.gh("x")
        self.assertIn("gh: Not Found (HTTP 404)", str(caught.exception))
        self.assertNotIn("b'", str(caught.exception))
        self.assertTrue(github.is_not_found(caught.exception))

    def test_the_endpoint_is_named_in_the_errors_of_the_metrics_fetch_and_of_the_release_step(self):
        def failing(*args):  # as the GitHub client fails: a GhError naming the endpoint
            raise github.GhError(1, ["gh", "api", args[-1]], b"", b"gh: Not Found (HTTP 404)")

        source = {"repo": "jan-ru/cap-tools", "kind": "artifact", "name": "metrics", "branch": "main"}
        report = collect.collect([source], self.history, api=failing, now=NOW)
        fetch, status = report.errors
        self.assertEqual(fetch, "jan-ru/cap-tools: could not fetch: gh api repos/jan-ru/cap-tools/actions/artifacts?name=metrics&per_page=50 "
                                "failed (1): gh: Not Found (HTTP 404)")
        self.assertTrue(status.startswith("jan-ru/cap-tools: could not read releases: gh api repos/jan-ru/cap-tools/releases?"), status)

    def test_the_release_step_error_names_its_own_endpoint(self):
        class Failing(FakeGh):
            def compare(self, rest):
                raise github.GhError(1, ["gh", "api", "-H", "Accept: x", f"repos/jan-ru/cap-tools/compare/{rest}"], stderr=b"gh: Not Found (HTTP 404)")

        report = self.collect(Failing(releases=[release("v1")]), expect_errors=True)
        self.assertIn("gh api repos/jan-ru/cap-tools/compare/v1...main?per_page=100&page=1 failed (1): gh: Not Found (HTTP 404)", report.errors[0])

    def test_a_compare_that_lists_fewer_commits_than_ahead_by_counts_every_commit(self):
        api = FakeGh(releases=[release("edu-1")], unreleased={"edu-1": [sha(n) for n in range(1, 8)]}, max_listed=2, paths={"edu"},
                     files={sha(1): ["edu/a"]})
        self.collect(api, self.at_tag("edu-1", artifact="education", packages=[{"name": "edu"}]))
        self.assertEqual((self.entry("education")["commits_since"], self.entry("education")["counted"]), (7, "repository"))
        self.assertNotIn("unmatched", self.entry("education"))
        self.assertEqual(len(api.compares()), 2)  # page 2 listed nothing new, so the loop stopped

    def test_a_compare_that_never_lists_anything_ends(self):
        api = FakeGh(releases=[release("edu-1")], unreleased={"edu-1": [sha(1), sha(2)]}, max_listed=0, paths={"edu"})
        self.collect(api, self.at_tag("edu-1", artifact="education", packages=[{"name": "edu"}]))
        self.assertEqual(self.entry("education")["counted"], "repository")
        self.assertEqual(len(api.compares()), 1)

    def test_for_a_moved_tag_the_newest_stored_file_decides_by_instant(self):
        for older_commit, newer_commit in ((sha(1), sha(2)), (sha(2), sha(1))):
            with self.subTest(older=older_commit):
                self.tmp.cleanup()
                self.setUp()
                api = FakeGh(releases=[release("edu-1")], unreleased={"edu-1": [sha(5), sha(6)]}, paths={"edu"}, files={sha(5): ["edu/a"]})
                # 12:00+02:00 is 10:00Z, earlier than 10:30Z, although it sorts later as a string.
                self.collect(api, self.at_tag("edu-1", artifact="education", commit=older_commit, measured_at="2026-11-15T12:00:00+02:00"),
                             self.at_tag("edu-1", artifact="education", commit=newer_commit, measured_at="2026-11-15T10:30:00Z",
                                         packages=[{"name": "edu"}]))
                self.assertEqual((self.entry("education")["commits_since"], self.entry("education")["counted"]), (1, "paths"))

    def test_two_artifacts_at_one_tag_where_only_the_second_needs_the_commits(self):
        api = FakeGh(releases=[release("t1")], unreleased={"t1": [sha(1), sha(2), sha(3)]}, page_size=2, paths={"edu"},
                     files={sha(3): ["edu/a"]})
        self.collect(api, self.at_tag("t1", artifact="a-all", commit=sha(901)),
                     self.at_tag("t1", artifact="b-edu", packages=[{"name": "edu"}], commit=sha(902)))
        self.assertEqual((self.entry("a-all")["commits_since"], self.entry("a-all")["counted"]), (3, "repository"))
        self.assertEqual((self.entry("b-edu")["commits_since"], self.entry("b-edu")["counted"]), (1, "paths"))

    def test_a_file_at_the_tag_that_names_no_artifact_counts_for_the_repository_by_its_commits(self):
        api = FakeGh(releases=[release("v1")], unreleased={"v1": [sha(1), sha(2)]}, files={sha(1): ["a/x"]}, paths={"a"})
        self.collect(api, self.at_tag("v1", packages=[{"name": "a"}]))
        self.assertEqual(self.entry(), {"tag": "v1", "published_at": "2026-11-15T10:00:00Z", "url": release("v1")["html_url"],
                                        "commits_since": 2, "counted": "repository"})
        self.assertEqual(api.commit_calls(), [])
        self.assertEqual(len(api.compares()), 1)  # a repository count is one compare call

    def test_the_newest_release_per_key_by_instant_and_drafts_are_skipped(self):
        # 10:30+02:00 is 08:30Z, earlier than 09:00Z, although it sorts later as a string.
        api = FakeGh(releases=[release("old", "2026-11-15T10:30:00+02:00"), release("new", "2026-11-15T09:00:00Z"),
                               release("draft", "2026-11-19T00:00:00Z", draft=True)], unreleased={"new": []})
        self.collect(api)
        self.assertEqual([e["tag"] for e in self.status()["releases"]], ["new"])
        self.assertEqual(self.entry()["commits_since"], 0)

    def test_only_commits_touching_a_package_path_count_and_a_commit_counts_once(self):
        files = {sha(1): ["edu/a.py"], sha(2): ["shared/pipeline/x.py", "edu/b.py"], sha(3): ["edux/z.py"],
                 sha(4): ["edu"], sha(5): ["README.md"], sha(6): ["shared/pipelinex/y.py"]}
        api = FakeGh(releases=[release("edu-1")], unreleased={"edu-1": [sha(n) for n in range(1, 7)]}, files=files,
                     paths={"edu", "shared/pipeline"})
        self.collect(api, self.at_tag("edu-1", artifact="education", packages=[{"name": "edu"}, {"name": "shared/pipeline"}]))
        self.assertEqual(self.entry("education")["commits_since"], 3)  # 1, 2 (once, though it touches both), 4
        self.assertEqual(self.entry("education")["counted"], "paths")
        self.assertNotIn("unmatched", self.entry("education"))

    def test_a_package_that_is_no_path_falls_back_to_every_commit_and_says_which(self):
        api = FakeGh(releases=[release("edu-1")], unreleased={"edu-1": [sha(1), sha(2), sha(3)]}, files={sha(1): ["edu/a.py"]},
                     paths={"edu"})
        self.collect(api, self.at_tag("edu-1", artifact="education", packages=[{"name": "edu"}, {"name": "zz"}, {"name": "gone"}]))
        found = self.entry("education")
        self.assertEqual((found["commits_since"], found["counted"], found["unmatched"]), (3, "repository", ["gone", "zz"]))

    def test_another_api_error_is_an_error_and_not_a_fallback(self):
        class Broken(FakeGh):
            def __call__(self, *args):
                if "/contents/" in args[-1]:
                    raise subprocess.CalledProcessError(1, ["gh"], stderr=b"gh: Server Error (HTTP 500)")
                return super().__call__(*args)

        api = Broken(releases=[release("edu-1")], unreleased={"edu-1": [sha(1)]}, paths={"edu"})
        report = self.collect(api, self.at_tag("edu-1", artifact="education", packages=[{"name": "edu"}]), expect_errors=True)
        self.assertEqual(len(report.errors), 1)
        self.assertIn("jan-ru/cap-tools: could not read releases:", report.errors[0])
        self.assertFalse((self.history / "jan-ru/cap-tools/releases.json").exists())

    def test_a_repository_count_is_one_compare_call_however_many_commits(self):
        api = FakeGh(releases=[release("v1")], unreleased={"v1": [sha(n) for n in range(1, 251)]})  # the fake serves 3 pages of them
        self.collect(api)
        self.assertEqual(self.entry()["commits_since"], 250)
        self.assertEqual(len(api.compares()), 1)

    def test_every_unreleased_commit_is_read_across_compare_pages(self):
        shas = [sha(n) for n in range(1, 6)]
        api = FakeGh(releases=[release("edu-1")], unreleased={"edu-1": shas}, page_size=2, paths={"edu"},
                     files={sha(1): ["edu/a"], sha(3): ["edu/a"], sha(5): ["edu/a"]})
        self.collect(api, self.at_tag("edu-1", artifact="education", packages=[{"name": "edu"}]))
        self.assertEqual(self.entry("education")["commits_since"], 3)  # sha(5) is on page 3
        self.assertEqual(len(api.compares()), 3)

    def test_a_tag_and_branch_are_quoted_in_the_compare_url(self):
        api = FakeGh(branch="feat/x y", releases=[release("rel/1 a")], unreleased={"rel/1 a": [sha(1)]})
        self.collect(api)
        self.assertEqual(api.compares()[0], "repos/jan-ru/cap-tools/compare/rel%2F1%20a...feat%2Fx%20y?per_page=100&page=1")

    def test_a_commits_files_are_fetched_once_per_source_for_two_artifacts_at_one_tag(self):
        packages = [{"name": "edu"}]
        api = FakeGh(releases=[release("t1")], unreleased={"t1": [sha(1), sha(2)]}, paths={"edu"},
                     files={sha(1): ["edu/a"], sha(2): ["other"]})
        self.collect(api, self.at_tag("t1", artifact="education", packages=packages, commit=sha(901)),
                     self.at_tag("t1", artifact="finance", packages=packages, commit=sha(902)))
        self.assertEqual([e["artifact"] for e in self.status()["releases"]], ["education", "finance"])  # the release counts for each
        self.assertEqual(self.entry("education")["commits_since"], 1)
        self.assertEqual(self.entry("finance")["commits_since"], 1)
        self.assertEqual(len(api.commit_calls()), 2)  # not 4
        self.assertEqual(len(api.compares()), 1)  # the compare of the tag is shared too
        self.assertEqual(len([c for c in api.calls if "/contents/" in c]), 1)  # a package path is checked once too

    def test_a_package_path_and_the_branch_are_quoted_when_checked(self):
        api = FakeGh(branch="feat/x", releases=[release("t1")], unreleased={"t1": [sha(1)]}, paths={"shared/pipe line"})
        self.collect(api, self.at_tag("t1", artifact="edu", packages=[{"name": "shared/pipe line"}]))
        self.assertIn("repos/jan-ru/cap-tools/contents/shared/pipe%20line?ref=feat%2Fx", api.calls)
        self.assertEqual(self.entry("edu")["counted"], "paths")

    def test_no_release_is_an_empty_list_with_the_branch_and_the_time_checked(self):
        self.collect(FakeGh(branch="trunk"))
        self.assertEqual(self.status(), {"repo": "jan-ru/cap-tools", "branch": "trunk", "checked_at": "2026-11-20T12:00:00Z",
                                         "last_change": "2026-11-18T08:30:00Z", "releases": []})

    def test_a_source_whose_releases_cannot_be_read_keeps_its_old_file_and_the_others_are_written(self):
        class Gone(FakeGh):
            def __call__(self, *args):
                if "jan-ru/gone" in args[-1]:
                    raise subprocess.CalledProcessError(1, ["gh"], stderr=b"gh: Bad credentials (HTTP 401)")
                return super().__call__(*args)

        old = self.history / "jan-ru/gone/releases.json"
        old.parent.mkdir(parents=True)
        old.write_text('{"old": true}', encoding="utf-8")
        sources = [{"repo": "jan-ru/gone", "kind": "fake"}, {"repo": "jan-ru/cap-tools", "kind": "fake"}]
        report = self.collect(Gone(releases=[release("v1")]), sources=sources, expect_errors=True)
        self.assertEqual(old.read_text(encoding="utf-8"), '{"old": true}')
        self.assertEqual(self.entry()["tag"], "v1")
        self.assertEqual(len(report.errors), 1)
        self.assertTrue(report.errors[0].startswith("jan-ru/gone: could not read releases:"))
        self.assertTrue(report.failed)

    def test_releases_json_is_not_a_measurement(self):
        self.collect(FakeGh(releases=[release("v1")]), measurement())
        self.assertTrue((self.history / "jan-ru/cap-tools/releases.json").exists())
        latest = json.loads((self.history / "latest.json").read_text(encoding="utf-8"))
        self.assertEqual([e["file"] for e in latest], [f"jan-ru/cap-tools/_repository/{measurement()['commit']}.json"])

    def test_the_summary_lists_each_release_status(self):
        api = FakeGh(releases=[release("edu-1"), release("v2", "2026-11-16T00:00:00Z")], unreleased={"edu-1": [], "v2": [sha(1)]})
        report = self.collect(api, self.at_tag("edu-1", artifact="education"), self.at_tag("v2", commit=sha(901)))
        text = collect.summary(report)
        self.assertIn("**Release status**", text)
        self.assertIn("- cap-tools: v2, 1 commit since (repository)", text)
        self.assertIn("- cap-tools · education: edu-1, 0 commits since (repository)", text)

    def test_a_source_without_a_release_is_summarised_as_such(self):
        self.assertIn("- cap-tools: no release", collect.summary(self.collect(FakeGh())))


def sbom(*purls, nested=(), extra=()) -> bytes:
    """A CycloneDX SBOM whose components have these purls; `nested` sits inside the first, `extra` are raw components."""
    components = [{"type": "library", "name": p, "purl": p} for p in purls]
    if nested:
        components[0]["components"] = [{"type": "library", "name": p, "purl": p} for p in nested]
    return json.dumps({"bomFormat": "CycloneDX", "specVersion": "1.5", "components": components + list(extra)}).encode()


def tool(purl) -> dict:
    """A component that pnpm marks as a development dependency."""
    return {"type": "library", "name": purl, "purl": purl, "bom-ref": purl,
            "properties": [{"name": components.DEV_PROPERTY, "value": "true"}]}


def vex_sbom(purls, vulnerabilities) -> bytes:
    """A CycloneDX SBOM whose components have these purls, each its own bom-ref, and this VEX."""
    components = [{"type": "library", "name": p, "purl": p, "bom-ref": p} for p in purls]
    return json.dumps({"bomFormat": "CycloneDX", "specVersion": "1.6", "components": components,
                       "vulnerabilities": vulnerabilities}).encode()


def not_affected(id, *refs, justification="code_not_reachable", detail="nothing opens it; #1470", state="not_affected", **over) -> dict:
    entry = {"id": id, "affects": [{"ref": r} for r in refs],
             "analysis": {k: v for k, v in (("state", state), ("justification", justification), ("detail", detail)) if v is not None}}
    entry.update(over)
    return entry


def vuln(id, published="2026-11-01T00:00:00Z", vector="CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:N/A:N", **over) -> dict:
    data = {"id": id, "published": published, "modified": published, "aliases": []}
    if vector:
        data["severity"] = [{"type": "CVSS_V3", "score": vector}]
    data.update(over)
    return data


CRITICAL = "CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H"  # 9.8
HIGH = "CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:N/A:N"  # 7.5


class FakeOsv:
    """A stand-in for api.osv.dev: `db` maps a purl to the advisories that affect it. Lists `page_size` ids per page."""

    def __init__(self, db=None, page_size=1000, fail=False):
        self.db, self.page_size, self.fail = db or {}, page_size, fail
        self.calls: list[tuple[str, dict | None]] = []

    def __call__(self, path, body=None):
        self.calls.append((path, body))
        if self.fail:
            raise OSError("api.osv.dev: connection refused")
        if path == "/v1/querybatch":
            results = []
            for query in body["queries"]:
                found = self.db.get(query["package"]["purl"], [])
                start = int(query.get("page_token", 0))
                page = found[start : start + self.page_size]
                result = {"vulns": [{"id": v["id"], "modified": v["modified"]} for v in page]} if page else {}
                if start + self.page_size < len(found):
                    result["next_page_token"] = str(start + self.page_size)
                results.append(result)
            return {"results": results}
        vuln_id = urllib.parse.unquote(path.removeprefix("/v1/vulns/"))
        return next(v for found in self.db.values() for v in found if v["id"] == vuln_id)

    def fetched(self):
        return [p for p, _ in self.calls if p.startswith("/v1/vulns/")]


class GhWithSboms(FakeGh):
    """FakeGh whose releases carry assets: `sboms` maps an asset id to its content."""

    def __init__(self, sboms=None, **kwargs):
        super().__init__(**kwargs)
        self.sboms = sboms or {}

    def __call__(self, *args):
        endpoint = args[-1]
        if "/releases/assets/" in endpoint:
            self.calls.append(endpoint)
            return self.sboms[int(endpoint.rsplit("/", 1)[1])]
        return super().__call__(*args)


def with_sbom(tag, asset_id, published_at="2026-11-15T10:00:00Z") -> dict:
    return release(tag, published_at, assets=[{"id": 1, "name": "metrics.json"}, {"id": asset_id, "name": "sbom.cdx.json"}])


def graph_sbom(*purls) -> bytes:
    """A CycloneDX SBOM whose root depends directly on every purl, each its own bom-ref."""
    comps = [{"type": "library", "name": p, "version": p.rsplit("@", 1)[1], "purl": p, "bom-ref": p} for p in purls]
    return json.dumps({"bomFormat": "CycloneDX", "specVersion": "1.5", "metadata": {"component": {"bom-ref": "root"}},
                       "components": comps, "dependencies": [{"ref": "root", "dependsOn": list(purls)}]}).encode()


class Cvss(unittest.TestCase):
    def test_base_scores_match_the_specification(self):
        for vector, score in [
            (CRITICAL, 9.8),
            ("CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:C/C:H/I:H/A:H", 10.0),
            (HIGH, 7.5),
            ("CVSS:3.1/AV:N/AC:L/PR:N/UI:R/S:C/C:L/I:L/A:N", 6.1),
            ("CVSS:3.1/AV:L/AC:L/PR:L/UI:N/S:U/C:H/I:H/A:H", 7.8),
            ("CVSS:3.1/AV:N/AC:H/PR:H/UI:R/S:U/C:L/I:N/A:N", 2.0),
            ("CVSS:3.0/AV:N/AC:L/PR:L/UI:N/S:C/C:L/I:L/A:N", 6.4),
            ("CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:N/I:N/A:N", 0.0),
        ]:
            with self.subTest(vector):
                self.assertEqual(advisories.cvss3_score(vector), score)

    def test_what_is_not_a_v3_vector_has_no_score(self):
        for vector in ["CVSS:4.0/AV:N/AC:L/AT:N/PR:N/UI:N/VC:H/VI:H/VA:H/SC:N/SI:N/SA:N", "AV:N/AC:L/Au:N/C:P/I:P/A:P",
                       "CVSS:3.1/AV:N/AC:L/PR:N/UI:N/C:H/I:H/A:H", "CVSS:3.1/AV:X/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H", "",
                       "CVSS:3.1/AV:N/AV:L/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H", "CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H/junk"]:
            with self.subTest(vector):
                self.assertIsNone(advisories.cvss3_score(vector))

    def test_the_bands(self):
        self.assertEqual([advisories.band(s) for s in (10, 9.0, 8.9, 7.0, 6.9, 4.0, 3.9, 0.1, 0.0)],
                         ["critical", "critical", "high", "high", "medium", "medium", "low", "low", "none"])

    def test_the_highest_v3_score_wins_and_affected_entries_count(self):
        data = vuln("GHSA-1", vector=HIGH, affected=[{"severity": [{"type": "CVSS_V3", "score": CRITICAL}]}])
        self.assertEqual(advisories.severity_of(data), ("critical", 9.8, None))

    def test_an_advisory_without_a_v3_vector_is_unscored_and_says_why(self):
        v4 = [{"type": "CVSS_V4", "score": "CVSS:4.0/AV:N/AC:L/AT:N/PR:N/UI:N/VC:H/VI:H/VA:H/SC:N/SI:N/SA:N"}]
        self.assertEqual(advisories.severity_of(vuln("A", vector=None, severity=v4)), ("unscored", None, "cvss_v4_only"))
        self.assertEqual(advisories.severity_of(vuln("B", vector=None, database_specific={"severity": "HIGH"})), ("unscored", None, "no_cvss"))


class Sbom(unittest.TestCase):
    def test_nested_components_count_and_purls_are_deduplicated(self):
        content = sbom("pkg:pypi/a@1.0", "pkg:npm/%40scope/b@2.0", "pkg:pypi/a@1.0", nested=["pkg:pypi/c@3.0"])
        self.assertEqual(advisories.sbom_purls(content), (4, ["pkg:npm/%40scope/b@2.0", "pkg:pypi/a@1.0", "pkg:pypi/c@3.0"], 0))

    def test_a_component_without_a_versioned_purl_is_not_checked_and_counted(self):
        content = sbom("pkg:pypi/a@1.0", extra=[{"type": "library", "name": "x"}, {"name": "y", "purl": "pkg:pypi/y"},
                                                {"name": "z", "purl": "pkg:pypi/z@"}])
        self.assertEqual(advisories.sbom_purls(content), (4, ["pkg:pypi/a@1.0"], 3))

    def test_an_npm_scope_is_no_version(self):
        self.assertIsNone(advisories.checkable("pkg:npm/@scope/name"))
        self.assertIsNone(advisories.checkable("pkg:npm/%40scope/name"))
        self.assertEqual(advisories.checkable("pkg:npm/@scope/name@1.0.0"), "pkg:npm/@scope/name@1.0.0")

    def test_qualifiers_and_subpath_are_not_sent(self):
        self.assertEqual(advisories.checkable("pkg:npm/left-pad@1.3.0?vcs_url=git%2Bhttps://x#sub/dir"), "pkg:npm/left-pad@1.3.0")

    def test_what_is_not_a_cyclonedx_sbom_is_refused(self):
        for content in [b"{broken", b"[]", json.dumps({"bomFormat": "SPDX"}).encode(), json.dumps({"bomFormat": "CycloneDX", "components": [1]}).encode()]:
            with self.subTest(content):
                with self.assertRaises(ValueError):
                    advisories.sbom_purls(content)


def ghsa(id, stated, name="xlsx", events=({"introduced": "0"},), vector=HIGH, **over) -> dict:
    """An advisory as GitHub publishes it to OSV, with its stated range in database_specific (the xlsx records' shape)."""
    affected = {"package": {"ecosystem": "npm", "name": name}, "ranges": [{"type": "ECOSYSTEM", "events": list(events)}]}
    if stated is not None:
        affected["database_specific"] = {"last_known_affected_version_range": stated}
    return vuln(id, vector=vector, affected=[affected], **over)


class StatedRange(unittest.TestCase):
    """GitHub's stated range where OSV's is open (docs/adr/0014-github-stated-range.md)."""

    def test_semver_precedence(self):
        ordered = ["0.9.9", "0.19.2", "0.19.3-alpha", "0.19.3-alpha.1", "0.19.3-alpha.beta", "0.19.3-beta.2",
                   "0.19.3-beta.11", "0.19.3-rc.1", "0.19.3", "0.20.3", "1.0.0+build"]
        self.assertEqual(sorted(ordered, key=advisories.semver), ordered)
        for bad in ("1.0", "latest", "1.0.0.0", "", "01.x.2"):
            with self.subTest(bad):
                self.assertIsNone(advisories.semver(bad))

    def test_only_a_version_past_an_exclusive_upper_bound_is_outside(self):
        for version, stated, outside in [
            ("0.20.3", "< 0.19.3", True), ("0.19.3", "< 0.19.3", True), ("0.19.2", "< 0.19.3", False),
            ("0.19.3-rc.1", "< 0.19.3", False),
            ("11.0.1", ">= 7.0.0, < 11.0.1", True), ("6.2.0", ">= 7.0.0, < 11.0.1", True), ("10.2.6", ">= 7.0.0, < 11.0.1", False),
            ("2.0.0", "<= 1.2.3", False),  # past the last known affected version nothing is known
            ("2.0.0", ">= 1.0.0", False), ("2.0.0", "= 1.0.0", False),
            ("2.0.0", "< 1.x", False), ("2.0.0", "", False), ("next", "< 1.0.0", False),
        ]:
            with self.subTest(version=version, stated=stated):
                self.assertEqual(advisories.outside_stated_range(version, stated), outside)

    def test_the_xlsx_records_are_outside_their_stated_range_at_the_cdn_version(self):
        self.assertEqual(advisories.stated_range("pkg:npm/xlsx@0.20.3", ghsa("GHSA-4r6h-8v6p-xvw6", "< 0.19.3")), "< 0.19.3")
        self.assertEqual(advisories.stated_range("pkg:npm/xlsx@0.20.3", ghsa("GHSA-5pgg-2g8v-p4x9", "< 0.20.2")), "< 0.20.2")
        self.assertIsNone(advisories.stated_range("pkg:npm/xlsx@0.18.5", ghsa("GHSA-4r6h-8v6p-xvw6", "< 0.19.3")))

    def test_osvs_answer_stands_for_any_other_shape(self):
        purl = "pkg:npm/xlsx@0.20.3"
        for why, data in [
            ("a bounded range", ghsa("A", "< 0.19.3", events=({"introduced": "0"}, {"fixed": "0.21.0"}))),
            ("no stated range", ghsa("B", None)),
            ("an inclusive bound", ghsa("C", "<= 0.19.2")),
            ("another package", ghsa("D", "< 0.19.3", name="other")),
            ("the version listed", vuln("E", affected=[{**ghsa("E", "< 0.19.3")["affected"][0], "versions": ["0.20.3"]}])),
            ("one entry without a stated range", vuln("F", affected=ghsa("F", "< 0.19.3")["affected"] + ghsa("F", None)["affected"])),
            ("no affected entries", vuln("G")),
        ]:
            with self.subTest(why):
                self.assertIsNone(advisories.stated_range(purl, data))
        self.assertIsNone(advisories.stated_range("pkg:pypi/xlsx@0.20.3", ghsa("H", "< 0.19.3")))  # SemVer is npm's ordering

    def test_a_registry_version_list_that_omits_the_version_does_not_keep_it(self):
        data = vuln("A", affected=[{**ghsa("A", "< 0.19.3")["affected"][0], "versions": ["0.18.5", "0.19.2"]}])
        self.assertEqual(advisories.stated_range("pkg:npm/xlsx@0.20.3", data), "< 0.19.3")

    def test_a_scoped_package_is_matched_by_its_decoded_name(self):
        self.assertEqual(advisories.stated_range("pkg:npm/%40s/x@2.0.0", ghsa("A", "< 1.0.0", name="@s/x")), "< 1.0.0")


class Advisories(unittest.TestCase):
    """The current advisories of each latest release (docs/adr/0008-current-advisories.md)."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.history = Path(self.tmp.name) / "history"

    def tearDown(self):
        self.tmp.cleanup()

    def collect(self, api, osv, *stored, sources=None, expect_errors=False):
        sources = sources or [{"repo": "jan-ru/cap-tools", "kind": "fake"}]
        fetchers = {"fake": lambda _s: [candidate(m) for m in stored]}
        report = collect.collect(sources, self.history, fetchers, passes, api=api, now=NOW, osv=osv)
        if not expect_errors:
            self.assertEqual(report.errors, [])
        return report

    def at_tag(self, tag, **over) -> dict:
        return measurement(ref=f"refs/tags/{tag}", commit=over.pop("commit", sha(900)), **over)

    def stored(self, repo="jan-ru/cap-tools") -> dict:
        return json.loads((self.history / repo / "advisories.json").read_text(encoding="utf-8"))

    def entry(self, artifact=None) -> dict:
        found = [e for e in self.stored()["releases"] if e.get("artifact") == artifact]
        self.assertEqual(len(found), 1, found)
        return found[0]

    def components(self, repo="jan-ru/cap-tools") -> dict:
        return json.loads((self.history / repo / "components.json").read_text(encoding="utf-8"))

    def test_components_json_is_written_from_the_same_download(self):
        api = GhWithSboms(releases=[with_sbom("v1", 7)], sboms={7: graph_sbom("pkg:pypi/a@1.0", "pkg:pypi/b@2.0")})
        self.collect(api, FakeOsv(), self.at_tag("v1", artifact="finance"))
        stored = self.components()
        self.assertEqual((stored["repo"], stored["checked_at"]), ("jan-ru/cap-tools", "2026-11-20T12:00:00Z"))
        [entry] = stored["releases"]
        self.assertEqual((entry["artifact"], entry["tag"], entry["graph"]), ("finance", "v1", True))
        self.assertEqual(entry["totals"], {"direct": 2, "transitive": 0, "all": 2})
        self.assertEqual(stored["totals"], [{"artifact": "finance", "tag": "v1", "published_at": "2026-11-15T10:00:00Z",
                                             "direct": 2, "transitive": 0, "all": 2}])
        self.assertEqual(len([c for c in api.calls if "/releases/assets/" in c]), 1)

    def test_components_totals_are_carried_to_the_next_release(self):
        api = GhWithSboms(releases=[with_sbom("v1", 7)], sboms={7: graph_sbom("pkg:pypi/a@1.0")})
        self.collect(api, FakeOsv(), self.at_tag("v1"))
        api = GhWithSboms(releases=[with_sbom("v2", 8, "2026-11-18T00:00:00Z"), with_sbom("v1", 7)],
                          sboms={7: graph_sbom("pkg:pypi/a@1.0"), 8: graph_sbom("pkg:pypi/a@1.0", "pkg:pypi/b@1.0")})
        self.collect(api, FakeOsv(), self.at_tag("v2", commit=sha(902)), self.at_tag("v1"))
        self.assertEqual([(t["tag"], t["all"]) for t in self.components()["totals"]], [("v2", 2), ("v1", 1)])

    def test_without_any_sbom_no_components_file_and_an_old_one_goes(self):
        (self.history / "jan-ru/cap-tools").mkdir(parents=True)
        (self.history / "jan-ru/cap-tools/components.json").write_text("{}", encoding="utf-8")
        self.collect(GhWithSboms(releases=[release("v1")]), FakeOsv(), self.at_tag("v1"))
        self.assertFalse((self.history / "jan-ru/cap-tools/components.json").exists())

    def test_an_unreadable_sbom_has_no_components_entry(self):
        api = GhWithSboms(releases=[with_sbom("v1", 7)], sboms={7: b"{broken"})
        self.collect(api, FakeOsv(), self.at_tag("v1"), expect_errors=True)
        self.assertEqual(self.components()["releases"], [])

    def test_an_unreadable_components_file_restarts_its_totals_and_is_an_error(self):
        (self.history / "jan-ru/cap-tools").mkdir(parents=True)
        (self.history / "jan-ru/cap-tools/components.json").write_text("{broken", encoding="utf-8")
        api = GhWithSboms(releases=[with_sbom("v1", 7)], sboms={7: graph_sbom("pkg:pypi/a@1.0")})
        report = self.collect(api, FakeOsv(), self.at_tag("v1"), expect_errors=True)
        self.assertEqual([t["tag"] for t in self.components()["totals"]], ["v1"])
        self.assertEqual(len(report.errors), 1)
        self.assertTrue(report.errors[0].startswith("jan-ru/cap-tools: components.json could not be read"), report.errors)

    def test_a_mistyped_components_file_restarts_its_totals_and_is_an_error(self):
        (self.history / "jan-ru/cap-tools").mkdir(parents=True)
        (self.history / "jan-ru/cap-tools/components.json").write_text(
            json.dumps({"totals": [{"tag": "v0", "published_at": None}]}), encoding="utf-8")
        api = GhWithSboms(releases=[with_sbom("v1", 7)], sboms={7: graph_sbom("pkg:pypi/a@1.0")})
        report = self.collect(api, FakeOsv(), self.at_tag("v1"), expect_errors=True)
        self.assertEqual([t["tag"] for t in self.components()["totals"]], ["v1"])
        self.assertEqual(len(report.errors), 1)
        self.assertTrue(report.errors[0].startswith("jan-ru/cap-tools: components.json could not be read"), report.errors)

    def test_a_totals_row_without_a_count_restarts_its_totals_and_is_an_error(self):
        (self.history / "jan-ru/cap-tools").mkdir(parents=True)
        (self.history / "jan-ru/cap-tools/components.json").write_text(
            json.dumps({"totals": [{"tag": "v0", "published_at": "2026-11-01T00:00:00Z"}]}), encoding="utf-8")
        api = GhWithSboms(releases=[with_sbom("v1", 7)], sboms={7: graph_sbom("pkg:pypi/a@1.0")})
        report = self.collect(api, FakeOsv(), self.at_tag("v1"), expect_errors=True)
        self.assertEqual([t["tag"] for t in self.components()["totals"]], ["v1"])
        self.assertEqual(len(report.errors), 1)
        self.assertTrue(report.errors[0].startswith("jan-ru/cap-tools: components.json could not be read"), report.errors)

    def test_a_components_failure_is_an_error_and_the_advisories_stand(self):
        api = GhWithSboms(releases=[with_sbom("v1", 7)], sboms={7: graph_sbom("pkg:pypi/a@1.0")})
        with mock.patch.object(collect.components, "tree", side_effect=TypeError("boom")):
            report = self.collect(api, FakeOsv(), self.at_tag("v1"), expect_errors=True)
        self.assertIn("counts", self.entry())
        self.assertEqual(self.components()["releases"], [])
        self.assertEqual(len(report.errors), 1)
        self.assertTrue(report.errors[0].startswith("jan-ru/cap-tools: components of v1:"), report.errors)

    def test_the_latest_release_is_looked_up_and_stored_as_adr_0008_shows(self):
        api = GhWithSboms(releases=[with_sbom("v1", 7)], sboms={7: sbom("pkg:pypi/a@1.0", "pkg:pypi/b@2.0")})
        osv = FakeOsv({"pkg:pypi/a@1.0": [vuln("GHSA-aaaa", aliases=["CVE-2026-1"], vector=CRITICAL)]})
        self.collect(api, osv, self.at_tag("v1", artifact="finance"))
        stored = self.stored()
        self.assertEqual((stored["repo"], stored["checked_at"], stored["source"]), ("jan-ru/cap-tools", "2026-11-20T12:00:00Z", "osv"))
        self.assertEqual(self.entry("finance"), {
            "artifact": "finance", "tag": "v1", "components": 2, "not_checked": 0,
            "counts": {"critical": 1, "high": 0, "medium": 0, "low": 0, "unscored": 0, "not_affected": 0},
            "ignored_analyses": 0,
            "advisories": [{"id": "GHSA-aaaa", "aliases": ["CVE-2026-1"], "purl": "pkg:pypi/a@1.0", "severity": "critical",
                            "score": 9.8, "published": "2026-11-01T00:00:00Z"}],
        })
        self.assertNotIn("missing_sbom", stored)

    def test_an_advisory_published_after_the_tag_appears_on_the_next_run_with_no_change_in_the_repository(self):
        api = GhWithSboms(releases=[with_sbom("v1", 7)], sboms={7: sbom("pkg:pypi/a@1.0")})
        osv = FakeOsv()
        self.collect(api, osv, self.at_tag("v1"))
        self.assertEqual(self.entry()["advisories"], [])
        osv.db["pkg:pypi/a@1.0"] = [vuln("GHSA-late", published="2026-11-19T00:00:00Z", vector=HIGH)]
        self.collect(api, osv, self.at_tag("v1"))
        self.assertEqual([(a["id"], a["severity"]) for a in self.entry()["advisories"]], [("GHSA-late", "high")])

    def test_only_purls_are_sent_to_osv(self):
        api = GhWithSboms(releases=[with_sbom("v1", 7)], sboms={7: sbom("pkg:pypi/a@1.0?arch=x86")})
        osv = FakeOsv({"pkg:pypi/a@1.0": [vuln("GHSA-1")]})
        self.collect(api, osv, self.at_tag("v1"))
        batches = [b for p, b in osv.calls if p == "/v1/querybatch"]
        self.assertEqual(batches, [{"queries": [{"package": {"purl": "pkg:pypi/a@1.0"}}]}])
        self.assertEqual([b for p, b in osv.calls if p != "/v1/querybatch"], [None])  # the advisory itself: a GET with no body

    def test_aliases_of_one_advisory_count_once_with_the_highest_score(self):
        api = GhWithSboms(releases=[with_sbom("v1", 7)], sboms={7: sbom("pkg:pypi/a@1.0")})
        osv = FakeOsv({"pkg:pypi/a@1.0": [vuln("PYSEC-2026-1", aliases=["CVE-2026-9"], vector=None, published="2026-11-02T00:00:00Z"),
                                          vuln("GHSA-zzzz", aliases=["CVE-2026-9"], vector=HIGH, published="2026-11-03T00:00:00Z")]})
        self.collect(api, osv, self.at_tag("v1"))
        [found] = self.entry()["advisories"]
        self.assertEqual((found["id"], found["aliases"], found["severity"], found["published"]),
                         ("GHSA-zzzz", ["CVE-2026-9", "PYSEC-2026-1"], "high", "2026-11-02T00:00:00Z"))

    def test_null_aliases_and_a_published_date_without_a_zone_are_read(self):
        api = GhWithSboms(releases=[with_sbom("v1", 7)], sboms={7: sbom("pkg:pypi/a@1.0")})
        osv = FakeOsv({"pkg:pypi/a@1.0": [vuln("GHSA-1", aliases=None, published="2026-11-02"),
                                          vuln("PYSEC-1", aliases=["GHSA-1"], published="2026-11-03T00:00:00Z")]})
        self.collect(api, osv, self.at_tag("v1"))
        [found] = self.entry()["advisories"]
        self.assertEqual((found["aliases"], found["published"]), (["PYSEC-1"], "2026-11-02"))

    def test_withdrawn_advisories_are_ignored_and_unscored_ones_counted(self):
        api = GhWithSboms(releases=[with_sbom("v1", 7)], sboms={7: sbom("pkg:pypi/a@1.0")})
        v4 = [{"type": "CVSS_V4", "score": "CVSS:4.0/AV:N/AC:L/AT:N/PR:N/UI:N/VC:H/VI:H/VA:H/SC:N/SI:N/SA:N"}]
        osv = FakeOsv({"pkg:pypi/a@1.0": [vuln("GHSA-gone", withdrawn="2026-11-10T00:00:00Z"), vuln("GHSA-v4", vector=None, severity=v4)]})
        self.collect(api, osv, self.at_tag("v1"))
        self.assertEqual(self.entry()["counts"], {"critical": 0, "high": 0, "medium": 0, "low": 0, "unscored": 1, "not_affected": 0})
        self.assertEqual(self.entry()["advisories"][0]["unscored"], "cvss_v4_only")

    def test_an_advisory_outside_githubs_stated_range_is_listed_not_counted(self):
        api = GhWithSboms(releases=[with_sbom("v1", 7)], sboms={7: sbom("pkg:npm/xlsx@0.20.3", "pkg:npm/minimatch@10.2.6")})
        osv = FakeOsv({"pkg:npm/xlsx@0.20.3": [ghsa("GHSA-4r6h-8v6p-xvw6", "< 0.19.3"), ghsa("GHSA-5pgg-2g8v-p4x9", "< 0.20.2")],
                       "pkg:npm/minimatch@10.2.6": [ghsa("GHSA-real", ">= 7.0.0, < 11.0.1", name="minimatch",
                                                          events=({"introduced": "7.0.0"}, {"fixed": "11.0.1"}))]})
        self.collect(api, osv, self.at_tag("v1"))
        entry = self.entry()
        self.assertEqual([(a["id"], a["purl"]) for a in entry["advisories"]], [("GHSA-real", "pkg:npm/minimatch@10.2.6")])
        self.assertEqual(entry["counts"]["high"], 1)
        self.assertEqual(entry["outside_stated_range"], [
            {"id": "GHSA-4r6h-8v6p-xvw6", "purl": "pkg:npm/xlsx@0.20.3", "range": "< 0.19.3"},
            {"id": "GHSA-5pgg-2g8v-p4x9", "purl": "pkg:npm/xlsx@0.20.3", "range": "< 0.20.2"},
        ])

    def test_osv_is_paged_and_batched(self):
        purls = ["pkg:pypi/a@1.0", "pkg:pypi/b@1.0", "pkg:pypi/c@1.0"]
        api = GhWithSboms(releases=[with_sbom("v1", 7)], sboms={7: sbom(*purls)})
        osv = FakeOsv({"pkg:pypi/b@1.0": [vuln("GHSA-1"), vuln("GHSA-2"), vuln("GHSA-3")]}, page_size=2)
        with mock.patch.object(advisories, "OSV_BATCH", 2):
            self.collect(api, osv, self.at_tag("v1"))
        self.assertEqual(sorted(a["id"] for a in self.entry()["advisories"]), ["GHSA-1", "GHSA-2", "GHSA-3"])
        self.assertTrue(all(len(b["queries"]) <= 2 for p, b in osv.calls if p == "/v1/querybatch"))

    def test_an_advisory_is_fetched_once_per_run_across_sources(self):
        sources = [{"repo": "jan-ru/cap-tools", "kind": "fake"}, {"repo": "jan-ru/other", "kind": "fake"}]
        api = GhWithSboms(releases=[with_sbom("v1", 7)], sboms={7: sbom("pkg:pypi/a@1.0")})
        osv = FakeOsv({"pkg:pypi/a@1.0": [vuln("GHSA-1")]})
        self.collect(api, osv, self.at_tag("v1"), self.at_tag("v1", repo="jan-ru/other"), sources=sources)
        self.assertEqual(osv.fetched(), ["/v1/vulns/GHSA-1"])
        self.assertEqual(len(self.stored("jan-ru/other")["releases"][0]["advisories"]), 1)

    def test_when_osv_fails_the_old_file_stays_and_the_run_fails(self):
        api = GhWithSboms(releases=[with_sbom("v1", 7)], sboms={7: sbom("pkg:pypi/a@1.0")})
        self.collect(api, FakeOsv(), self.at_tag("v1"))
        before = (self.history / "jan-ru/cap-tools/advisories.json").read_text(encoding="utf-8")
        report = self.collect(api, FakeOsv(fail=True), self.at_tag("v1"), expect_errors=True)
        self.assertEqual((self.history / "jan-ru/cap-tools/advisories.json").read_text(encoding="utf-8"), before)
        self.assertEqual(len(report.errors), 1)
        self.assertIn("jan-ru/cap-tools: could not check advisories: api.osv.dev", report.errors[0])
        self.assertTrue((self.history / "jan-ru/cap-tools/releases.json").exists())

    def test_a_malformed_sbom_is_an_error_for_its_release_and_the_others_are_still_checked(self):
        api = GhWithSboms(releases=[with_sbom("edu-1", 8), with_sbom("v1", 7, "2026-11-16T00:00:00Z")],
                          sboms={7: sbom("pkg:pypi/a@1.0"), 8: b"{broken"})
        osv = FakeOsv({"pkg:pypi/a@1.0": [vuln("GHSA-1")]})
        report = self.collect(api, osv, self.at_tag("edu-1", artifact="education"), self.at_tag("v1", artifact="finance", commit=sha(901)),
                              expect_errors=True)
        self.assertIn("could not be read: not JSON", self.entry("education")["error"])
        self.assertNotIn("counts", self.entry("education"))
        self.assertEqual(len(self.entry("finance")["advisories"]), 1)
        self.assertEqual(len(report.errors), 1)
        self.assertTrue(report.errors[0].startswith("jan-ru/cap-tools: sbom.cdx.json of edu-1:"))

    def test_a_release_without_an_sbom_after_the_first_one_is_listed_and_before_it_ignored(self):
        api = GhWithSboms(releases=[release("v3", "2026-11-18T00:00:00Z"), with_sbom("v2", 7, "2026-11-16T00:00:00Z"),
                                    release("v1", "2026-11-10T00:00:00Z")], sboms={7: sbom("pkg:pypi/a@1.0")})
        self.collect(api, FakeOsv(), self.at_tag("v3", commit=sha(903)), self.at_tag("v2", commit=sha(902)), self.at_tag("v1", commit=sha(901)))
        self.assertEqual(self.stored()["missing_sbom"],
                         [{"tag": "v3", "published_at": "2026-11-18T00:00:00Z", "url": "https://github.com/jan-ru/cap-tools/releases/tag/v3"}])
        self.assertEqual(self.stored()["releases"], [])  # the latest release, v3, has no SBOM to check

    def test_without_any_sbom_no_file_is_written_and_an_old_one_goes(self):
        (self.history / "jan-ru/cap-tools").mkdir(parents=True)
        (self.history / "jan-ru/cap-tools/advisories.json").write_text("{}", encoding="utf-8")
        osv = FakeOsv()
        self.collect(GhWithSboms(releases=[release("v1")]), osv, self.at_tag("v1"))
        self.assertFalse((self.history / "jan-ru/cap-tools/advisories.json").exists())
        self.assertEqual(osv.calls, [])

    def test_the_releases_are_listed_once_for_both_files(self):
        api = GhWithSboms(releases=[with_sbom("v1", 7)], sboms={7: sbom("pkg:pypi/a@1.0")})
        self.collect(api, FakeOsv(), self.at_tag("v1"))
        self.assertEqual(len([c for c in api.calls if "/releases?" in c]), 1)

    def test_advisories_json_is_not_a_measurement(self):
        api = GhWithSboms(releases=[with_sbom("v1", 7)], sboms={7: sbom("pkg:pypi/a@1.0")})
        self.collect(api, FakeOsv(), self.at_tag("v1"))
        latest = json.loads((self.history / "latest.json").read_text(encoding="utf-8"))
        self.assertEqual(len(latest), 1)

    # --- recorded not-affected analyses (docs/adr/0013-recorded-not-affected-analyses.md) ---

    def vex_run(self, vulnerabilities, db=None, purls=("pkg:pypi/a@1.0", "pkg:pypi/b@1.0")):
        api = GhWithSboms(releases=[with_sbom("v1", 7)], sboms={7: vex_sbom(list(purls), vulnerabilities)})
        osv = FakeOsv(db if db is not None else {"pkg:pypi/a@1.0": [vuln("GHSA-aaaa", aliases=["CVE-2026-1"], vector=HIGH)]})
        self.collect(api, osv, self.at_tag("v1"))
        return self.entry()

    def test_a_not_affected_analysis_is_stored_beside_its_advisory_and_counted_apart(self):
        e = self.vex_run([not_affected("GHSA-aaaa", "pkg:pypi/a@1.0")])
        self.assertEqual(e["counts"], {"critical": 0, "high": 0, "medium": 0, "low": 0, "unscored": 0, "not_affected": 1})
        self.assertEqual(e["advisories"][0]["analysis"],
                         {"state": "not_affected", "justification": "code_not_reachable", "detail": "nothing opens it; #1470"})
        self.assertEqual(e["ignored_analyses"], 0)

    def test_an_analysis_may_name_the_advisory_by_an_alias_or_a_reference(self):
        for entry in [not_affected("CVE-2026-1", "pkg:pypi/a@1.0"),
                      not_affected("PYSEC-0", "pkg:pypi/a@1.0", references=[{"id": "CVE-2026-1", "source": {"name": "NVD"}}])]:
            with self.subTest(entry["id"]):
                e = self.vex_run([entry])
                self.assertEqual((e["counts"]["high"], e["counts"]["not_affected"], e["ignored_analyses"]), (0, 1, 0))

    def test_an_analysis_covers_only_the_components_it_affects(self):
        db = {p: [vuln("GHSA-aaaa", vector=HIGH)] for p in ("pkg:pypi/a@1.0", "pkg:pypi/b@1.0")}
        e = self.vex_run([not_affected("GHSA-aaaa", "pkg:pypi/a@1.0")], db=db)
        self.assertEqual([(a["purl"], "analysis" in a) for a in e["advisories"]], [("pkg:pypi/a@1.0", True), ("pkg:pypi/b@1.0", False)])
        self.assertEqual((e["counts"]["high"], e["counts"]["not_affected"]), (1, 1))

    def test_an_analysis_without_a_listed_justification_or_a_detail_changes_nothing_and_is_counted(self):
        for entry in [not_affected("GHSA-aaaa", "pkg:pypi/a@1.0", justification=None),
                      not_affected("GHSA-aaaa", "pkg:pypi/a@1.0", justification="we_checked"),
                      not_affected("GHSA-aaaa", "pkg:pypi/a@1.0", detail=None),
                      not_affected("GHSA-aaaa", "pkg:pypi/a@1.0", detail="   "),
                      "not an object"]:
            with self.subTest(entry):
                e = self.vex_run([entry])
                self.assertEqual((e["counts"]["high"], e["counts"]["not_affected"], e["ignored_analyses"]), (1, 0, 1))
                self.assertNotIn("analysis", e["advisories"][0])

    def test_an_analysis_naming_no_advisory_found_or_no_known_component_is_counted(self):
        for entry in [not_affected("GHSA-other", "pkg:pypi/a@1.0"), not_affected("GHSA-aaaa", "pkg:pypi/b@1.0"),
                      not_affected("GHSA-aaaa", "no-such-ref"), not_affected("GHSA-aaaa")]:
            with self.subTest(entry):
                e = self.vex_run([entry])
                self.assertEqual((e["counts"]["high"], e["counts"]["not_affected"], e["ignored_analyses"]), (1, 0, 1))

    def test_other_states_change_nothing_and_are_not_counted(self):
        for state in ("exploitable", "in_triage", "resolved", "false_positive", None):
            with self.subTest(state):
                e = self.vex_run([not_affected("GHSA-aaaa", "pkg:pypi/a@1.0", state=state)])
                self.assertEqual((e["counts"]["high"], e["counts"]["not_affected"], e["ignored_analyses"]), (1, 0, 0))

    def test_two_analyses_of_one_advisory_are_both_used(self):
        e = self.vex_run([not_affected("GHSA-aaaa", "pkg:pypi/a@1.0"), not_affected("CVE-2026-1", "pkg:pypi/a@1.0", detail="again")])
        self.assertEqual((e["counts"]["not_affected"], e["ignored_analyses"]), (1, 0))
        self.assertEqual(e["advisories"][0]["analysis"]["detail"], "nothing opens it; #1470")

    def test_vulnerabilities_that_are_not_a_list_make_the_sbom_unreadable(self):
        api = GhWithSboms(releases=[with_sbom("v1", 7)],
                          sboms={7: json.dumps({"bomFormat": "CycloneDX", "components": [], "vulnerabilities": {"id": "GHSA-1"}}).encode()})
        self.collect(api, FakeOsv(), self.at_tag("v1"), expect_errors=True)
        self.assertIn("vulnerabilities is not a list", self.entry()["error"])

    def test_the_summary_lists_the_counts(self):
        api = GhWithSboms(releases=[with_sbom("v1", 7)], sboms={7: sbom("pkg:pypi/a@1.0")})
        report = self.collect(api, FakeOsv({"pkg:pypi/a@1.0": [vuln("GHSA-1", vector=HIGH)]}), self.at_tag("v1", artifact="finance"))
        self.assertIn("- cap-tools · finance: v1, 1 components: 0 critical, 1 high, 0 medium, 0 low, 0 unscored", collect.summary(report))


    APART = [{"repo": "jan-ru/cap-tools", "kind": "fake", "development_apart": True}]
    NONE = {"critical": 0, "high": 0, "medium": 0, "low": 0, "unscored": 0, "not_affected": 0}

    def test_development_tools_are_counted_apart_from_the_product(self):
        api = GhWithSboms(releases=[with_sbom("v1", 7)], sboms={7: sbom("pkg:npm/a@1.0", extra=[tool("pkg:npm/t@1.0")])})
        osv = FakeOsv({"pkg:npm/a@1.0": [vuln("GHSA-a", vector=HIGH)], "pkg:npm/t@1.0": [vuln("GHSA-t", vector=CRITICAL)]})
        self.collect(api, osv, self.at_tag("v1"), sources=self.APART)
        entry = self.entry()
        self.assertEqual(entry["counts"], {**self.NONE, "high": 1})
        self.assertEqual(entry["development"], {"components": 1, "counts": {**self.NONE, "critical": 1}})
        self.assertEqual({a["id"]: a.get("development") for a in entry["advisories"]}, {"GHSA-t": True, "GHSA-a": None})
        self.assertEqual(entry["components"], 2)

    def test_properties_that_are_no_list_count_as_product(self):
        odd = {"type": "library", "name": "o", "purl": "pkg:npm/o@1.0", "properties": 1}
        content = sbom(extra=[odd, tool("pkg:npm/t@1.0")])
        api = GhWithSboms(releases=[with_sbom("v1", 7)], sboms={7: content})
        osv = FakeOsv({"pkg:npm/o@1.0": [vuln("GHSA-o", vector=HIGH)], "pkg:npm/t@1.0": [vuln("GHSA-t", vector=CRITICAL)]})
        self.collect(api, osv, self.at_tag("v1"), sources=self.APART)
        self.assertEqual(self.entry()["counts"], {**self.NONE, "high": 1})
        self.assertEqual(self.entry()["development"], {"components": 1, "counts": {**self.NONE, "critical": 1}})

    def test_without_the_setting_development_tools_count_as_product(self):
        api = GhWithSboms(releases=[with_sbom("v1", 7)], sboms={7: sbom("pkg:npm/a@1.0", extra=[tool("pkg:npm/t@1.0")])})
        self.collect(api, FakeOsv({"pkg:npm/t@1.0": [vuln("GHSA-t", vector=CRITICAL)]}), self.at_tag("v1"))
        self.assertEqual(self.entry()["counts"], {**self.NONE, "critical": 1})
        self.assertNotIn("development", self.entry())
        self.assertNotIn("development", self.entry()["advisories"][0])

    def test_an_sbom_that_marks_no_development_tool_says_so(self):
        api = GhWithSboms(releases=[with_sbom("v1", 7)], sboms={7: sbom("pkg:npm/a@1.0")})
        self.collect(api, FakeOsv(), self.at_tag("v1"), sources=self.APART)
        self.assertIsNone(self.entry()["development"])

    def test_a_not_affected_analysis_applies_to_a_development_tool(self):
        doc = json.loads(sbom("pkg:npm/a@1.0", extra=[tool("pkg:npm/t@1.0")]))
        doc["vulnerabilities"] = [not_affected("GHSA-t", "pkg:npm/t@1.0")]
        api = GhWithSboms(releases=[with_sbom("v1", 7)], sboms={7: json.dumps(doc).encode()})
        self.collect(api, FakeOsv({"pkg:npm/t@1.0": [vuln("GHSA-t", vector=CRITICAL)]}), self.at_tag("v1"), sources=self.APART)
        self.assertEqual(self.entry()["development"]["counts"], {**self.NONE, "not_affected": 1})
        self.assertEqual(self.entry()["counts"], self.NONE)

    def test_components_json_leaves_out_development_tools_counted_apart(self):
        api = GhWithSboms(releases=[with_sbom("v1", 7)], sboms={7: sbom("pkg:npm/a@1.0", extra=[tool("pkg:npm/t@1.0")])})
        self.collect(api, FakeOsv(), self.at_tag("v1"), sources=self.APART)
        self.assertEqual(self.components()["releases"][0]["components"], ["pkg:npm/a@1.0"])

    def test_the_summary_names_the_development_tools_counts(self):
        api = GhWithSboms(releases=[with_sbom("v1", 7)], sboms={7: sbom("pkg:npm/a@1.0", extra=[tool("pkg:npm/t@1.0")])})
        report = self.collect(api, FakeOsv({"pkg:npm/t@1.0": [vuln("GHSA-t", vector=HIGH)]}), self.at_tag("v1"),
                              sources=self.APART)
        self.assertIn("; development tools: 0 critical, 1 high, 0 medium", collect.summary(report))


class Deliveries(unittest.TestCase):
    """Each artifact's delivery history (docs/adr/0010-delivery-performance.md)."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.history = Path(self.tmp.name) / "history"

    def tearDown(self):
        self.tmp.cleanup()

    def collect(self, api, *stored, expect_errors=False):
        fetchers = {"fake": lambda _s: [candidate(m) for m in stored]}
        report = collect.collect([{"repo": "jan-ru/cap-tools", "kind": "fake"}], self.history, fetchers, passes, api=api, now=NOW,
                                 osv=lambda *_a: {"results": []})
        if not expect_errors:
            self.assertEqual(report.errors, [])
        return report

    def at_tag(self, tag, n, **over) -> dict:
        return measurement(ref=f"refs/tags/{tag}", commit=sha(900 + n), **over)

    def stored(self) -> dict:
        return json.loads((self.history / "jan-ru/cap-tools/deliveries.json").read_text(encoding="utf-8"))

    def test_lead_time_runs_from_each_commits_committer_date_to_the_release(self):
        api = FakeGh(releases=[release("v2", "2026-11-18T12:00:00Z"), release("v1", "2026-11-10T12:00:00Z")],
                     between={("v1", "v2"): [(sha(1), "2026-11-17T12:00:00Z"), (sha(2), "2026-11-18T06:00:00Z")]})
        self.collect(api, self.at_tag("v1", 1), self.at_tag("v2", 2))
        self.assertEqual(self.stored()["releases"], [
            {"tag": "v1", "published_at": "2026-11-10T12:00:00Z"},
            {"tag": "v2", "published_at": "2026-11-18T12:00:00Z", "previous": "v1", "commits": 2, "counted": "repository",
             "lead_time_hours": [24.0, 6.0]},
        ])
        self.assertEqual(self.stored()["checked_at"], "2026-11-20T12:00:00Z")

    def test_each_artifact_compares_with_its_own_previous_release_and_counts_its_packages(self):
        packages = [{"name": "edu"}]
        api = FakeGh(releases=[release("edu-2", "2026-11-18T00:00:00Z"), release("fin-1", "2026-11-15T00:00:00Z"),
                               release("edu-1", "2026-11-12T00:00:00Z")],
                     between={("edu-1", "edu-2"): [(sha(1), "2026-11-17T00:00:00Z"), (sha(2), "2026-11-16T00:00:00Z")]},
                     paths={"edu"}, files={sha(1): ["edu/a.py"], sha(2): ["fin/b.py"]})
        self.collect(api, self.at_tag("edu-1", 1, artifact="education", packages=packages),
                     self.at_tag("edu-2", 2, artifact="education", packages=packages), self.at_tag("fin-1", 3, artifact="finance"))
        entries = {(e["artifact"], e["tag"]): e for e in self.stored()["releases"]}
        self.assertEqual(entries[("education", "edu-2")]["previous"], "edu-1")
        self.assertEqual((entries[("education", "edu-2")]["commits"], entries[("education", "edu-2")]["counted"]), (1, "paths"))
        self.assertEqual(entries[("education", "edu-2")]["lead_time_hours"], [24.0])
        self.assertNotIn("previous", entries[("finance", "fin-1")])  # its first release

    def test_a_package_that_is_no_path_counts_every_commit(self):
        packages = [{"name": "gone"}]
        api = FakeGh(releases=[release("v2", "2026-11-18T00:00:00Z"), release("v1", "2026-11-10T00:00:00Z")],
                     between={("v1", "v2"): [(sha(1), "2026-11-17T00:00:00Z")]})
        self.collect(api, self.at_tag("v1", 1, artifact="a", packages=packages), self.at_tag("v2", 2, artifact="a", packages=packages))
        self.assertEqual(self.stored()["releases"][1]["counted"], "repository")

    def test_releases_before_the_first_with_a_file_and_without_one_are_not_counted(self):
        api = FakeGh(releases=[release("v3", "2026-11-19T00:00:00Z"), release("v2", "2026-11-18T00:00:00Z"),
                               release("v0", "2026-10-01T00:00:00Z")])
        self.collect(api, self.at_tag("v2", 2))
        self.assertEqual([e["tag"] for e in self.stored()["releases"]], ["v2"])

    def test_a_stored_entry_is_reused_and_costs_no_compare(self):
        api = FakeGh(releases=[release("v2", "2026-11-18T00:00:00Z"), release("v1", "2026-11-10T00:00:00Z")],
                     between={("v1", "v2"): [(sha(1), "2026-11-17T00:00:00Z")]})
        self.collect(api, self.at_tag("v1", 1), self.at_tag("v2", 2))
        self.assertEqual(len(api.between_compares()), 1)
        self.collect(api)
        self.assertEqual(len(api.between_compares()), 1)
        self.assertEqual(self.stored()["releases"][1]["lead_time_hours"], [24.0])

    def test_an_entry_is_recomputed_when_its_previous_release_changed(self):
        api = FakeGh(releases=[release("v3", "2026-11-19T00:00:00Z"), release("v2", "2026-11-18T00:00:00Z"), release("v1", "2026-11-10T00:00:00Z")],
                     between={("v2", "v3"): [(sha(1), "2026-11-18T12:00:00Z")], ("v1", "v3"): [(sha(1), "2026-11-18T12:00:00Z"), (sha(2), "2026-11-11T00:00:00Z")]})
        self.collect(api, self.at_tag("v1", 1), self.at_tag("v2", 2), self.at_tag("v3", 3))
        api.releases = [r for r in api.releases if r["tag_name"] != "v2"]  # v2's release was deleted
        self.collect(api)
        v3 = self.stored()["releases"][-1]
        self.assertEqual((v3["previous"], v3["commits"]), ("v1", 2))

    def test_a_compare_over_several_pages_is_read_to_the_end(self):
        commits = [(sha(i), "2026-11-17T12:00:00Z") for i in range(1, 6)]
        api = FakeGh(releases=[release("v2", "2026-11-18T12:00:00Z"), release("v1", "2026-11-10T12:00:00Z")],
                     between={("v1", "v2"): commits}, page_size=2)
        self.collect(api, self.at_tag("v1", 1), self.at_tag("v2", 2))
        self.assertEqual(self.stored()["releases"][1]["commits"], 5)
        self.assertEqual(len(api.between_compares()), 3)

    def test_a_compare_that_lists_fewer_commits_than_ahead_by_counts_every_commit(self):
        packages = [{"name": "edu"}]
        api = FakeGh(releases=[release("v2", "2026-11-18T12:00:00Z"), release("v1", "2026-11-10T12:00:00Z")],
                     between={("v1", "v2"): [(sha(1), "2026-11-17T12:00:00Z"), (sha(2), "2026-11-17T12:00:00Z")]},
                     paths={"edu"}, files={sha(1): ["edu/a"], sha(2): ["other"]}, max_listed=1)
        self.collect(api, self.at_tag("v1", 1, artifact="a", packages=packages), self.at_tag("v2", 2, artifact="a", packages=packages))
        entry = self.stored()["releases"][1]
        self.assertEqual((entry["commits"], entry["counted"]), (2, "repository"))
        # Only a listed commit has a date: the lead times cover what the compare listed, and the page counts those.
        self.assertEqual(len(entry["lead_time_hours"]), 1)

    def test_a_path_lookup_is_shared_with_the_release_status(self):
        packages = [{"name": "edu"}]
        api = FakeGh(releases=[release("v2", "2026-11-18T12:00:00Z"), release("v1", "2026-11-10T12:00:00Z")],
                     unreleased={"v2": [sha(3)]}, between={("v1", "v2"): [(sha(1), "2026-11-17T12:00:00Z")]},
                     paths={"edu"}, files={sha(1): ["edu/a"], sha(3): ["edu/b"]})
        self.collect(api, self.at_tag("v1", 1, artifact="a", packages=packages), self.at_tag("v2", 2, artifact="a", packages=packages))
        self.assertEqual(sum(1 for c in api.calls if "/contents/edu" in c), 1)

    def test_when_a_compare_fails_the_old_file_stays_and_the_run_fails(self):
        api = FakeGh(releases=[release("v2", "2026-11-18T00:00:00Z"), release("v1", "2026-11-10T00:00:00Z")],
                     between={("v1", "v2"): [(sha(1), "2026-11-17T00:00:00Z")]})
        self.collect(api, self.at_tag("v1", 1), self.at_tag("v2", 2))
        before = (self.history / "jan-ru/cap-tools/deliveries.json").read_text(encoding="utf-8")
        api.releases.insert(0, release("v3", "2026-11-19T00:00:00Z"))

        class Broken(FakeGh):
            def compare(self, rest):
                if "...v3" in rest:
                    raise github.GhError(1, ["gh", "api", "x"], stderr=b"gh: Server Error (HTTP 502)")
                return super().compare(rest)

        broken = Broken(releases=api.releases, between=api.between)
        report = self.collect(broken, self.at_tag("v3", 3), expect_errors=True)
        self.assertEqual((self.history / "jan-ru/cap-tools/deliveries.json").read_text(encoding="utf-8"), before)
        self.assertEqual(len(report.errors), 1)
        self.assertIn("could not read its delivery history", report.errors[0])
        self.assertIn("HTTP 502", report.errors[0])


class CommitsOfARepository(unittest.TestCase):
    """Where the commits come from (scripts/releases.py): GitHub's API by default, or what the caller gives."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.history = Path(tmp.name) / "history"

    def collect(self, api, **over):
        stored = [measurement(ref=f"refs/tags/v{n}", commit=sha(900 + n), artifact="a", packages=[{"name": "edu"}]) for n in (1, 2)]
        report = collect.collect([{"repo": "jan-ru/cap-tools", "kind": "fake"}], self.history,
                                 {"fake": lambda _s: [candidate(m) for m in stored]}, passes, api=api, now=NOW,
                                 osv=lambda *_a: {"results": []}, **over)
        self.assertEqual(report.errors, [])
        return report

    def test_without_one_the_api_is_asked_as_before_in_the_same_order(self):
        api = FakeGh(releases=[release("v2", "2026-11-18T12:00:00Z"), release("v1", "2026-11-10T12:00:00Z")],
                     unreleased={"v2": [sha(3)]}, between={("v1", "v2"): [(sha(1), "2026-11-17T12:00:00Z")]},
                     paths={"edu"}, files={sha(1): ["edu/a"], sha(3): ["edu/b"]})
        self.collect(api)
        base = "repos/jan-ru/cap-tools"
        self.assertEqual([c for c in api.calls if "/releases" not in c], [
            base, f"{base}/branches/main",
            f"{base}/compare/v2...main?per_page=100&page=1", f"{base}/contents/edu?ref=main", f"{base}/commits/{sha(3)}",
            f"{base}/compare/v1...v2?per_page=100&page=1", f"{base}/commits/{sha(1)}",
        ])

    def test_the_callers_is_made_once_per_branch_and_asked_instead_of_the_api(self):
        made, asked = [], []

        class Fixed:
            def unreleased(self, tag, *, listing):
                return 2, [sha(3), sha(4)]

            def released(self, base, head):
                return 1, [(sha(1), "2026-11-17T12:00:00Z")]

            def is_path(self, name, tag=None):
                asked.append((name, tag))
                return True

            def touches(self, commit, names):
                return commit != sha(4)

        def commits(repo, branch):
            made.append((repo, branch))
            return Fixed()

        api = FakeGh(releases=[release("v2", "2026-11-18T12:00:00Z"), release("v1", "2026-11-10T12:00:00Z")])
        report = self.collect(api, commits=commits)
        self.assertEqual(made, [("jan-ru/cap-tools", "main")])
        self.assertEqual(asked, [("edu", None), ("edu", "v2")])
        self.assertEqual(report.releases["jan-ru/cap-tools"]["releases"][0]["commits_since"], 1)
        self.assertEqual(report.deliveries["jan-ru/cap-tools"]["releases"][1]["lead_time_hours"], [24.0])
        self.assertEqual([c for c in api.calls if "/compare/" in c or "/commits/" in c or "/contents/" in c], [])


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

    def test_with_since_only_expired_artifacts_from_the_branch_are_a_failure_and_without_it_nothing_published(self):
        def artifact(branch, expired):
            return {"id": 1, "created_at": "2026-08-01T00:00:00Z", "expired": expired, "workflow_run": {"id": 1, "head_branch": branch}}

        source, asked = {"repo": "r/r", "kind": "artifact", "name": "metrics", "branch": "main"}, []
        for held, failed in ([artifact("main", True)], True), ([artifact("feature", True)], False), ([], False):
            for since in (None, NOW - timedelta(days=90)):
                with self.subTest(held=held, since=since), tempfile.TemporaryDirectory() as tmp:
                    def api(*args):
                        asked.append(args[-1])
                        if "artifacts?" in args[-1]:
                            return json.dumps({"artifacts": held}).encode()
                        raise ValueError("no releases here")

                    report = collect.collect([source], Path(tmp), None, passes, api=api, now=NOW, since=since)
                    lost = [e for e, part in zip(report.errors, report.parts) if part == "measurements"]
                    self.assertEqual((len(lost), report.empty), (1, []) if failed and since else (0, ["r/r"]))
        self.assertEqual({a for a in asked if "/actions/" in a}, {"repos/r/r/actions/artifacts?name=metrics&per_page=50"})

    def test_releases_take_only_metrics_json_assets(self):
        releases = [
            {"assets": [{"id": 7, "name": "metrics.json", "browser_download_url": "https://x/2026.11.15/metrics.json"}, {"id": 8, "name": "coverage.md", "browser_download_url": "u"}]},
            {"assets": [{"id": 9, "name": "overview.pdf", "browser_download_url": "u"}]},
        ]

        def api(*args):
            return json.dumps(releases).encode() if "releases?" in args[-1] else b'{"asset": 7}'

        with ThreadPoolExecutor(2) as pool:
            found = collect.fetch_releases({"repo": "jan-ru/finance-tools", "releases": 5}, api, collect.Listings(api), pool)
        self.assertEqual([c.origin for c in found], ["https://x/2026.11.15/metrics.json"])
        self.assertEqual(found[0].content, b'{"asset": 7}')


class Main(unittest.TestCase):
    def test_an_unknown_kind_stops_the_run_before_it_starts(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, history = Path(tmp), Path(tmp) / "history"
            history.mkdir()
            (history / collect.RUN_FILE).write_text("{}", encoding="utf-8")  # the last run's timing
            (root / "sources.toml").write_text(
                '[[source]]\nrepo = "jan-ru/a"\nkind = "release"\n\n'
                '[[source]]\nrepo = "jan-ru/b"\nkind = "nightly"\n', encoding="utf-8")
            stderr = io.StringIO()
            with (mock.patch.object(collect, "ROOT", root), mock.patch.object(collect, "collect") as run,
                  mock.patch("sys.argv", ["collect.py", str(history)]), mock.patch("sys.stderr", stderr)):
                code = collect.main()
            self.assertEqual(code, 2)
            run.assert_not_called()  # not even the release source before it is collected
            self.assertTrue((history / collect.RUN_FILE).exists())  # nothing in the history is touched
            self.assertIn("jan-ru/b: unknown kind 'nightly'", stderr.getvalue())

    def test_a_misspelt_key_stops_the_run_before_it_starts_and_names_it(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, history = Path(tmp), Path(tmp) / "history"
            history.mkdir()
            (root / "sources.toml").write_text(
                '[[source]]\nrepo = "jan-ru/a"\nkind = "release"\nwacth = ["docs.yml"]\n', encoding="utf-8")
            stderr = io.StringIO()
            with (mock.patch.object(collect, "ROOT", root), mock.patch.object(collect, "collect") as run,
                  mock.patch("sys.argv", ["collect.py", str(history)]), mock.patch("sys.stderr", stderr)):
                code = collect.main()
            self.assertEqual(code, 2)
            run.assert_not_called()
            self.assertEqual(stderr.getvalue(), "sources.toml: jan-ru/a: unknown key 'wacth'\n")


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


class DailyRun(unittest.TestCase):
    """The step in collect.yml that runs the scripts, commits and pushes (docs/specs/collector.md, the daily run).

    What the step does is tested in scripts/test_collect_and_commit.py; this only checks that the workflow runs it.
    """

    def test_the_collect_step_runs_collect_and_commit_on_the_history_worktree(self):
        text = (collect.ROOT / ".github/workflows/collect.yml").read_text(encoding="utf-8")
        step = text.split("- name: Collect and commit", 1)[1].split("- name:", 1)[0]
        self.assertIn("\n          scripts/collect_and_commit.sh history\n", step)
        self.assertNotIn("python3 scripts/", step)
