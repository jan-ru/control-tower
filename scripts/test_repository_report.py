"""Tests for scripts/repository_report.py and report_document.py, over a made-up repository: a checkout made in a temporary
directory, and an api that answers from it. The real schema is checked when CHECK_REAL=1, as test_collect.py does."""

import contextlib
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.error
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

import collect
import report
import report_document
import repository_report
from flags import Flag, Name, Value
from github import GhError
from report_document import document, why

REPO = "made/example"
NOW = datetime(2026, 12, 30, 5, 17, tzinfo=timezone.utc)
SETTINGS = {"release_overdue_days": 28, "advisory_grace_days": 14, "dora_window_days": 90, "fix_release_days": 2}
SOURCE = {"repo": REPO, "kind": "release", "watch": ["docs.yml"], "probe": True}
OTHER = {"repo": "made/other", "kind": "release"}  # of the same system: a link may name it
COLLECTED = ["measurements", "releases", "delivery", "advisories", "dependencies"]
RUN = "https://github.com/made/example/actions/runs/7"
HIDDEN = ("hidden-feature", "A hidden feature", "hidden statement", "test_hidden", "hidden_package", "hidden_module",
          "hidden_directory", "hidden note")
FILES = {
    "features.toml": '[[feature]]\nid = "hidden-feature"\nname = "A hidden feature"\nspec = "docs/specs/hidden.md"\ncode = ["**"]\n',
    "docs/specs/hidden.md": "# Spec\n\n## Behaviour\n\n- A hidden statement. `hidden_package/test_hidden.py::test_hidden`\n",
    "hidden_package/hidden_module.py": "a = 1\nb = 2\n",
    "hidden_package/test_hidden.py": "def test_hidden():\n    assert True\n",
    "hidden_directory/package.json": '{"dependencies": {"other": "github:made/other"}}',
    ".github/workflows/nightly.yml": 'on:\n  schedule:\n    - cron: "0 5 * * *"\n',
    ".github/workflows/docs.yml": "on: [push, hidden_directory]\n",
    ".github/dependabot.yml": "updates:\n" + "".join(
        f"  - package-ecosystem: npm\n    directory: /{d}\n    schedule:\n      interval: daily\n"
        for d in ("hidden_directory", "hidden_package")),
}


def passes(datas, schema=None):
    return [None] * len(datas)


def git(checkout: Path, *args: str, date: str = "2026-12-01T09:00:00Z") -> bytes:
    env = {**os.environ, "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_NOSYSTEM": "1", "GIT_AUTHOR_DATE": date,
           "GIT_COMMITTER_DATE": date, "GIT_AUTHOR_NAME": "A Tester", "GIT_AUTHOR_EMAIL": "tester@example.test",
           "GIT_COMMITTER_NAME": "A Tester", "GIT_COMMITTER_EMAIL": "tester@example.test"}
    return subprocess.run(["git", "-C", str(checkout), *args], check=True, capture_output=True, env=env).stdout


def make_checkout(path: Path) -> str:
    """v1, v2 a day later, and one commit after it on the remote main; its SHA."""
    path.mkdir()
    git(path, "init", "-q", "-b", "main")
    for name, content in FILES.items():
        (path / name).parent.mkdir(parents=True, exist_ok=True)
        (path / name).write_text(content, encoding="utf-8")
    for n, tag in ((1, "v1"), (2, "v2"), (3, None)):
        (path / "hidden_package/hidden_module.py").write_text("a = 1\n" * n, encoding="utf-8")
        git(path, "add", "-A")
        git(path, "commit", "-q", "-m", "change", date=f"2026-12-0{n}T09:00:00Z")
        if tag:
            git(path, "tag", tag)
    sha = git(path, "rev-parse", "HEAD").decode().strip()
    git(path, "update-ref", "refs/remotes/origin/main", sha)
    return sha


def measurement(tag: str, **over) -> dict:
    return {"schema_version": 1, "repo": REPO, "artifact": "app", "commit": "a" * 40, "ref": f"refs/tags/{tag}",
            "measured_at": "2026-12-28T10:00:00Z", "gates": [{"name": "lint", "passed": False}],
            "quality": {"coverage_pct": 91.5}, "packages": [{"name": "hidden_package"}],
            "extra": {"pages": 3, "note": "hidden note"}, **over}


SBOM = {"bomFormat": "CycloneDX", "metadata": {"component": {"bom-ref": "root"}},
        "components": [{"bom-ref": "a", "name": "left", "version": "1.0.0", "purl": "pkg:npm/left@1.0.0"}],
        "dependencies": [{"ref": "root", "dependsOn": ["a"]}, {"ref": "a"}]}


def archive(name: str, data: object) -> bytes:
    held = io.BytesIO()
    with zipfile.ZipFile(held, "w") as z:
        z.writestr(name, json.dumps(data))
    return held.getvalue()


class Api:
    """GitHub over the made-up checkout. An endpoint that holds one of `refused` answers 403, with CANARY in its text."""

    def __init__(self, checkout: Path, sha: str, refused=(), metrics=None, sbom=SBOM, probe=None):
        self.checkout, self.sha, self.refused = checkout, sha, refused
        self.files, self.probes = dict(FILES), 1
        self.assets = {"11": metrics or measurement("v1"), "12": metrics or measurement("v2", commit="b" * 40, measured_at="2026-12-29T10:00:00Z"),
                       "21": sbom, "22": sbom}
        self.probe = probe or {"schema": 1, "started_at": "2026-12-29T06:00:00Z", "outcome": "incident", "pages": [
            {"path": "/", "outcome": "up"}, {"path": "/about", "outcome": "down"}]}

    def __call__(self, *args):
        endpoint = args[-1]
        if any(r in endpoint for r in self.refused):
            raise GhError(1, ["gh", "api", endpoint], b"", b"gh: CANARY (HTTP 403)")
        answer = self.answer(endpoint.removeprefix(f"repos/{REPO}").removeprefix("/"))
        return answer if isinstance(answer, bytes) else json.dumps(answer).encode()

    def answer(self, rest):
        run = {"created_at": "2026-12-29T05:00:00Z", "conclusion": "failure", "html_url": RUN}
        path = rest.split("?")[0]
        match path.split("/"):
            case [""]:
                return {"default_branch": "main", "private": True}
            case ["branches", _]:
                return {"commit": {"commit": {"committer": {"date": "2026-12-03T09:00:00Z"}}}}
            case ["releases"]:
                return [{"tag_name": f"v{n}", "published_at": f"2026-12-0{n}T12:00:00Z",
                         "html_url": f"https://github.com/{REPO}/releases/tag/v{n}",
                         "assets": [{"id": 10 + n, "name": "metrics.json", "browser_download_url": f"https://example.test/{n}"},
                                    {"id": 20 + n, "name": "sbom.cdx.json"}]} for n in (2, 1)]
            case ["releases", "assets", number]:
                return self.assets[number]
            case ["commits", _]:
                return self.sha.encode()
            case ["commits"]:
                return [{"commit": {"committer": {"date": "2026-12-01T09:00:00Z"}}}]
            case ["tarball", _]:
                return git(self.checkout, "archive", "--format=tar", "--prefix=top/", self.sha)
            case ["search", "issues"]:
                return {"total_count": 4, "incomplete_results": False}
            case ["git", "trees", _]:
                return {"tree": [{"type": "blob", "path": p} for p in self.files]}
            case ["contents", *parts]:
                return self.files["/".join(parts)].encode()
            case ["actions", "workflows"]:
                return {"workflows": [{"id": i, "path": f".github/workflows/{n}.yml", "state": "active",
                                       "created_at": "2026-11-01T00:00:00Z"} for i, n in enumerate(("nightly", "docs"))]}
            case ["actions", "workflows", _, "runs"]:
                return {"workflow_runs": [run] if "status=success" not in rest else []}
            case ["actions", "artifacts"]:
                return {"artifacts": [{"id": i, "name": f"probe-{i}-1", "created_at": "2026-12-29T06:01:00Z"}
                                      for i in range(1, self.probes + 1)]}
            case ["actions", "artifacts", _, "zip"]:
                return archive("probe-result.json", self.probe)
        raise AssertionError(f"unexpected call {rest}")


def osv(path, body=None):
    if body is not None:
        return {"results": [{"vulns": [{"id": "GHSA-aaaa"}]} for _ in body["queries"]]}
    return {"id": "GHSA-aaaa", "published": "2026-12-01T00:00:00Z", "severity": [
        {"type": "CVSS_V3", "score": "CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H"}]}


class Program(unittest.TestCase):
    schemas = staticmethod(passes)

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.checkout, self.out = Path(tmp.name) / "checkout", Path(tmp.name) / "out"
        self.sha = make_checkout(self.checkout)
        self.source = dict(SOURCE)
        self.env = {"PROGRAM_SHA": "c" * 40}

    def run_main(self, api=None, osv=osv, schemas=None, repo=REPO):
        """(exit code, report.json or None, the page or None, everything printed)."""
        api = api or Api(self.checkout, self.sha)
        make, printed = repository_report.make, io.StringIO()

        def with_fakes(*args, **kwargs):
            return make(*args, **kwargs, schemas=schemas or self.schemas, osv=osv)

        with (mock.patch.object(repository_report, "make", with_fakes),
              mock.patch.object(repository_report, "GitHub", lambda: api),
              mock.patch.object(repository_report, "clock", lambda: NOW),
              mock.patch.object(repository_report.sources_toml, "load", lambda _: {**SETTINGS, "source": [self.source, OTHER]}),
              mock.patch.dict(os.environ, self.env, clear=False),
              contextlib.redirect_stdout(printed), contextlib.redirect_stderr(printed)):
            for name in ("GITHUB_STEP_SUMMARY", "GITHUB_REPOSITORY_ID", "GITHUB_RUN_ID", "GITHUB_RUN_ATTEMPT"):
                if name not in self.env:
                    os.environ.pop(name, None)
            code = repository_report.main([repo, str(self.checkout), str(self.out)])
        doc, page = self.out / "report.json", self.out / "REPORT.md"
        return (code, json.loads(doc.read_text("utf-8")) if doc.exists() else None,
                page.read_text("utf-8") if page.exists() else None, printed.getvalue())

    def not_read(self, doc):
        return [(n["part"], n["why"]) for n in doc["not_read"]]

    def test_a_complete_repository_gives_every_part_and_exit_0(self):
        code, doc, page, printed = self.run_main()
        self.assertEqual((code, doc["not_read"]), (0, []), printed)
        self.assertEqual(doc["repository"], {"name": REPO, "id": 0, "private": True, "default_branch": "main", "commit": self.sha})
        self.assertEqual(doc["run"], {"id": 0, "attempt": 0, "program": "c" * 40})
        self.assertEqual([m["commit"] for m in doc["measurements"]], ["b" * 40])  # the newest
        self.assertEqual(doc["measurements"][0]["extra"], {"pages": 3})
        self.assertEqual(doc["releases"]["latest"], [{
            "artifact": "app", "tag": "v2", "published_at": "2026-12-02T12:00:00Z",
            "url": f"https://github.com/{REPO}/releases/tag/v2", "commits_since": 1, "counted": "paths", "unmatched": 0}])
        self.assertEqual(doc["releases"]["without_sbom"], [])
        self.assertEqual(doc["delivery"], [{"artifact": "app", "since": "2026-12-01T12:00:00Z", "full": False, "releases": 2,
                                            "settled": 2, "fix_releases": 1, "commits": 1, "lead_time_hours": 3.0}])
        self.assertEqual(doc["advisories"]["releases"][0]["counts"]["critical"], 1)
        self.assertEqual(doc["dependencies"][0]["direct"], [
            {"name": "left", "version": "1.0.0", "ecosystem": "npm", "scope": "runtime", "footprint": 1}])
        self.assertEqual([(j["name"], j["schedule"]) for j in doc["jobs"]], [
            ("nightly", ["0 5 * * *"]), ("docs", ["push"]), ("dependabot npm", ["daily"]), ("dependabot npm 2", ["daily"])])
        self.assertEqual(doc["production"], [{"day": "2026-12-29", "passed": False, "failed_pages": ["/about"], "pages": 2}])
        self.assertEqual({k: doc["counts"][k] for k in ("features", "tests", "open_issues", "loc", "loc_per_artifact")},
                         {"features": 1, "tests": 1, "open_issues": 4, "loc": 3, "loc_per_artifact": {"app": 3}})
        self.assertEqual(doc["links"], [{"target": "made/other", "kind": "npm"}])
        self.assertNotIn("## Not read", page)

    def test_no_hidden_name_is_in_the_document_and_the_page_keeps_dependabot_s_directories(self):
        _, doc, page, printed = self.run_main()
        for name in (*HIDDEN, "CANARY"):
            with self.subTest(name=name):
                self.assertNotIn(name, json.dumps(doc))
                self.assertNotIn(name, printed)
        self.assertIn("dependabot npm /hidden_directory", page)

    def test_a_part_that_is_refused_costs_no_other_and_no_error_text_gets_out(self):
        _, whole, _, _ = self.run_main()
        for refused, unread in {
            "/releases/assets/1": COLLECTED,  # every metrics.json: what is made of the releases needs them
            "/branches/": COLLECTED[1:],
            "/releases/assets/22": COLLECTED[3:],
            "/actions/workflows": ["jobs"], "/actions/artifacts": ["production"], "/tarball/": ["counts"],
            "search/issues": ["open_issues"], "/git/trees/": ["links"],
        }.items():
            with self.subTest(refused=refused):
                code, doc, page, printed = self.run_main(Api(self.checkout, self.sha, [refused]))
                self.assertEqual(code, 1)
                self.assertEqual(list(dict.fromkeys(self.not_read(doc))), [(p, "HTTP 403") for p in unread])
                for part in whole.keys() - {"flags", "not_read", "counts"}:
                    self.assertEqual(part in doc, part not in unread, part)
                self.assertEqual(doc["repository"], whole["repository"])
                self.assertIn("## Not read\n\n- " + unread[0].replace("_", " ") + ": HTTP 403\n", page)
                self.assertNotIn("CANARY", json.dumps(doc) + page + printed)
                self.assertNotIn("nothing published yet", json.dumps(doc) + page)
                self.assertNotIn("_no scheduled workflows_", page)

    def test_open_issues_that_were_not_counted_are_left_out_and_not_0(self):
        _, doc, page, _ = self.run_main(Api(self.checkout, self.sha, ["search/issues"]))
        self.assertNotIn("open_issues", doc["counts"])
        self.assertEqual(doc["counts"]["features"], 1)
        self.assertIn("_not measured_", page)

    def test_a_delivery_history_git_cannot_read_costs_only_itself(self):
        git(self.checkout, "tag", "-d", "v1")
        code, doc, page, _ = self.run_main()
        self.assertEqual((code, self.not_read(doc)), (1, [("delivery", "not readable")]))
        self.assertNotIn("delivery", doc)
        self.assertNotIn("## Performance", page)

    def test_an_osv_error_names_its_state_and_keeps_the_releases(self):
        def refuses(path, body=None):
            raise urllib.error.HTTPError("https://example.test/CANARY", 503, "CANARY", None, None)

        code, doc, page, printed = self.run_main(osv=refuses)
        self.assertEqual((code, self.not_read(doc)), (1, [("advisories", "HTTP 503"), ("dependencies", "HTTP 503")]))
        self.assertEqual(len(doc["releases"]["latest"]), 1)
        self.assertNotIn("without_sbom", doc["releases"])
        self.assertNotIn("CANARY", json.dumps(doc) + page + printed)

    def test_an_unreadable_sbom_is_named_without_its_error(self):
        code, doc, page, printed = self.run_main(Api(self.checkout, self.sha, sbom={"CANARY": 1}))
        self.assertEqual((code, self.not_read(doc)), (1, [("advisories", "not readable"), ("dependencies", "not readable")]))
        self.assertEqual(doc["advisories"]["releases"], [{"artifact": "app", "tag": "v2", "sbom": "unreadable"}])
        self.assertNotIn("dependencies", doc)  # an empty list would say it was read
        self.assertIn("❌ not readable", page)
        self.assertNotIn("CycloneDX", json.dumps(doc) + page + printed)

    def test_when_every_measurement_is_invalid_nothing_says_there_is_no_release(self):
        def refuses(datas, schema=None):
            return ["CANARY" if d.get("schema_version") else None for d in datas]

        code, doc, page, printed = self.run_main(schemas=refuses)
        self.assertEqual(code, 1)
        self.assertEqual(self.not_read(doc), [("measurements", "invalid"), *((p, "invalid") for p in COLLECTED)])
        self.assertFalse(set(COLLECTED) & doc.keys())
        for text in ("CANARY", "nothing published yet", "_no release_", "0 of 1 sources"):
            self.assertNotIn(text, json.dumps(doc) + page + printed)

    def test_a_probe_result_that_cannot_be_read_is_not_a_day_without_a_run(self):
        code, doc, page, _ = self.run_main(Api(self.checkout, self.sha, probe={"schema": 2}))
        self.assertEqual((code, self.not_read(doc)), (1, [("production", "invalid")]))
        self.assertNotIn("production", doc)
        self.assertNotIn("_no result yet_", page)

    def test_an_invalid_measurement_beside_a_valid_one_also_names_what_is_told_from_it(self):
        def refuses(datas, schema=None):
            return ["odd" if d.get("ref") == "refs/tags/v2" else None for d in datas]

        code, doc, _, _ = self.run_main(schemas=refuses)
        self.assertEqual((code, self.not_read(doc)), (1, [(p, "invalid") for p in COLLECTED]))
        self.assertFalse(set(COLLECTED[1:]) & doc.keys())  # v1 would read as the latest release
        self.assertEqual([m["ref"] for m in doc["measurements"]], ["refs/tags/v1"])

    def test_a_metrics_json_that_cannot_be_downloaded_costs_the_releases_only_when_it_is_the_newest(self):
        for asset, unread, left_out in (("12", COLLECTED, COLLECTED[1:]), ("11", ["measurements", "delivery"], [])):
            with self.subTest(asset=asset):
                code, doc, page, printed = self.run_main(Api(self.checkout, self.sha, [f"/releases/assets/{asset}"]))
                self.assertEqual((code, self.not_read(doc)), (1, [(p, "HTTP 403") for p in unread]))
                self.assertEqual(len(doc["measurements"]), 1)
                self.assertEqual([p for p in COLLECTED if p not in doc], left_out)
                self.assertNotIn("CANARY", json.dumps(doc) + page + printed)

    def test_an_older_measurement_has_no_age_when_the_newest_could_not_be_read(self):
        api = Api(self.checkout, self.sha, ["/releases/assets/12"])
        api.assets["11"] = measurement("v1", measured_at="2026-11-20T10:00:00Z")
        code, doc, page, _ = self.run_main(api)
        self.assertEqual((code, self.not_read(doc)[0]), (1, ("measurements", "HTTP 403")))
        self.assertNotIn("last measured", json.dumps(doc) + page)
        self.assertIn("lint", "".join(f["text"] for f in doc["flags"]))  # what the older one says still stands

    def test_a_measurement_about_another_ref_than_its_release_is_not_no_release(self):
        odd = measurement("x", ref="refs/heads/main")
        only_newest = Api(self.checkout, self.sha)
        only_newest.assets["12"] = {**only_newest.assets["12"], "ref": "refs/heads/main"}
        for api in (Api(self.checkout, self.sha, metrics=odd), only_newest):
            code, doc, page, _ = self.run_main(api)
            self.assertEqual((code, self.not_read(doc)), (1, [(p, "invalid") for p in COLLECTED[1:]]))
            self.assertFalse(set(COLLECTED[1:]) & doc.keys())
            self.assertEqual(len(doc["measurements"]), 1)
            self.assertNotIn("_no release_", page)

    def test_an_older_measurement_about_another_ref_leaves_the_latest_release_and_names_the_parts(self):
        api = Api(self.checkout, self.sha)
        api.assets["11"] = {**api.assets["11"], "ref": "refs/heads/main"}
        code, doc, _, _ = self.run_main(api)
        self.assertEqual((code, self.not_read(doc)), (1, [(p, "invalid") for p in COLLECTED[1:]]))
        self.assertEqual([r["tag"] for r in doc["releases"]["latest"]], ["v2"])

    def commit(self, **files):
        """What is in the checkout now, with more files, on the remote main."""
        for name, content in files.items():
            path = self.checkout / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
        git(self.checkout, "add", "-A")
        git(self.checkout, "commit", "-q", "-m", "change")
        self.sha = git(self.checkout, "rev-parse", "HEAD").decode().strip()
        git(self.checkout, "update-ref", "refs/remotes/origin/main", self.sha)

    def test_a_registry_that_does_not_parse_names_no_feature_or_is_not_there_gives_no_figures_of_it(self):
        for broken in ("[[feature\nCANARY", "ignore = []\n", None):  # the second leaves every file without a feature
            not_read = [("counts", "invalid")] if broken else []
            with self.subTest(broken=broken):
                if broken:
                    self.commit(**{"features.toml": broken})
                else:
                    (self.checkout / "features.toml").unlink()
                    self.commit()
                code, doc, page, printed = self.run_main()
                self.assertEqual((code, self.not_read(doc)), (1 if broken else 0, not_read))
                self.assertEqual({k: v for k, v in doc["counts"].items() if k != "loc_per_artifact"},
                                 {"tests": 1, "adrs": 0, "loc": 3, "open_issues": 4})
                self.assertIn("| example | _not measured_ | _not measured_ | _not measured_ |", page)
                self.assertNotIn("CANARY", json.dumps(doc) + page + printed)

    def test_a_manifest_that_does_not_parse_leaves_the_links_that_were_read_and_is_named(self):
        api = Api(self.checkout, self.sha)
        for broken in ("tests/package.json", "a/__fixtures__/b/pyproject.toml"):  # may be broken on purpose
            api.files[broken] = "{CANARY"
        self.assertEqual(self.run_main(api)[0], 0)
        api.files["hidden_package/package.json"] = "{CANARY"
        code, doc, page, printed = self.run_main(api)
        self.assertEqual((code, self.not_read(doc)), (1, [("links", "invalid")]))
        self.assertEqual(doc["links"], [{"target": "made/other", "kind": "npm"}])
        self.assertNotIn("CANARY", json.dumps(doc) + page + printed)
        self.assertNotIn("hidden_package/package.json", page + printed)

    def test_links_name_only_repositories_of_the_system_as_it_spells_them(self):
        api = Api(self.checkout, self.sha)
        for name in ("other", "Other", "outside", "sixth", "tower"):
            api.files[f"{name}/package.json"] = json.dumps({"dependencies": {"a": f"github:made/{name}"}})
        with mock.patch.object(repository_report.index, "repositories", lambda _: [REPO, "made/other", "made/sixth", "made/tower"]):
            code, doc, _, _ = self.run_main(api)
        self.assertEqual((code, self.not_read(doc)), (0, []))
        self.assertEqual({e["target"] for e in doc["links"]}, {"made/other", "made/sixth", "made/tower"})

    def test_a_collection_that_raises_costs_what_it_makes_and_nothing_printed_meanwhile_gets_out(self):
        def raises(repo, sources, checkout, history, *_):
            (history / repo).mkdir(parents=True)
            (history / repo / "releases.json").write_text('{"half": "CANARY"}', encoding="utf-8")
            raise ValueError("CANARY")

        def prints(*_):
            time.sleep(0.2)  # after the collection has raised
            print("CANARY", file=sys.stderr)
            print("CANARY")
            return [], []

        with (mock.patch.object(repository_report, "read_collection", raises),
              mock.patch.object(repository_report, "read_links", prints)):
            code, doc, page, printed = self.run_main()
        self.assertNotIn("CANARY", printed)
        self.assertEqual((code, self.not_read(doc)), (1, [(p, "not readable") for p in COLLECTED]))
        self.assertFalse(set(COLLECTED) & doc.keys())
        self.assertEqual(doc["links"], [])
        self.assertIn("## Overview", page)
        self.assertNotIn("CANARY", json.dumps(doc) + page)

    def test_an_artifact_source_whose_artifacts_have_all_expired_has_not_published_nothing(self):
        self.source = {"repo": REPO, "kind": "artifact", "name": "metrics", "branch": "main"}
        api = Api(self.checkout, self.sha)

        def listing(*artifacts):
            return lambda *args: (json.dumps({"artifacts": list(artifacts)}).encode() if "artifacts?name=metrics" in args[-1]
                                  else api(*args))

        old = {"id": 5, "created_at": "2026-09-01T06:01:00Z", "expired": True, "workflow_run": {"id": 1, "head_branch": "main"}}
        code, doc, page, _ = self.run_main(listing(old))
        self.assertEqual((code, self.not_read(doc)), (1, [("measurements", "not readable")]))
        self.assertNotIn("measurements", doc)
        self.assertNotIn("nothing published yet", json.dumps(doc) + page)
        code, doc, page, _ = self.run_main(listing())
        self.assertEqual((code, doc["not_read"], doc["measurements"]), (0, [], []))
        self.assertIn("nothing published yet", page)

    def test_the_releases_are_those_of_the_delivery_window_and_the_production_results_those_of_35_days(self):
        api, asked = Api(self.checkout, self.sha), []

        def two_ages(*args):
            asked.append(args[-1])
            if "/actions/artifacts?" in args[-1]:
                return json.dumps({"artifacts": [{"id": i, "name": f"probe-{i}-1", "created_at": at} for i, at in (
                    (1, "2026-11-26T05:17:00Z"), (2, "2026-11-24T05:17:00Z"))]}).encode()  # 34 and 36 days ago
            return api(*args)

        with mock.patch.object(collect, "collect", wraps=collect.collect) as called:
            self.assertEqual(self.run_main(two_ages)[0], 0)
        self.assertEqual(called.call_args.kwargs["since"], datetime(2026, 10, 1, 5, 17, tzinfo=timezone.utc))
        self.assertEqual([a for a in asked if a.endswith("/zip")], [f"repos/{REPO}/actions/artifacts/1/zip"])

    def test_more_failures_than_the_format_takes_are_named_once_each(self):
        api = Api(self.checkout, self.sha, probe={"schema": 2})
        api.probes = 3
        self.assertEqual(self.not_read(self.run_main(api)[1]), [("production", "invalid")] * 3)
        with mock.patch.object(repository_report, "MOST_NOT_READ", 2):
            self.assertEqual(self.not_read(self.run_main(api)[1]), [("production", "invalid")])

    def test_a_production_result_that_cannot_be_downloaded_costs_only_itself(self):
        api = Api(self.checkout, self.sha, ["/artifacts/2/zip"])
        api.probes = 2
        code, doc, page, printed = self.run_main(api)
        self.assertEqual((code, self.not_read(doc)), (1, [("production", "HTTP 403")]))
        self.assertEqual(len(doc["production"]), 1)
        self.assertNotIn("CANARY", json.dumps(doc) + page + printed)

    def test_when_the_flags_cannot_be_told_there_is_a_page_and_no_document(self):
        with mock.patch.object(report, "all_flags", side_effect=KeyError("CANARY")):
            code, doc, page, printed = self.run_main(Api(self.checkout, self.sha, ["/git/trees/"]))
        self.assertEqual((code, doc), (1, None))
        self.assertIn("could not be made", page)
        self.assertIn("- links: HTTP 403", page)
        self.assertNotIn("CANARY", page + printed)

    def test_an_artifact_source_keeps_its_releases_which_no_measurement_names(self):
        self.source = {"repo": REPO, "kind": "artifact", "name": "metrics", "branch": "main"}
        api = Api(self.checkout, self.sha)
        listing = {"artifacts": [{"id": 5, "created_at": "2026-12-29T06:01:00Z", "workflow_run": {"id": 1, "head_branch": "main"}}]}
        measured = archive("metrics.json", measurement("x", ref="refs/heads/main"))

        def with_artifact(*args):
            if args[-1].endswith("artifacts?name=metrics&per_page=50"):
                return json.dumps(listing).encode()
            return measured if args[-1].endswith("/artifacts/5/zip") else api(*args)

        code, doc, _, _ = self.run_main(with_artifact)
        self.assertEqual((code, doc["not_read"]), (0, []))
        self.assertEqual([(r.get("artifact"), r["tag"]) for r in doc["releases"]["latest"]], [(None, "v2")])
        self.assertEqual(doc["releases"]["without_metrics"], [])
        for part in ("delivery", "advisories", "dependencies", "production"):
            self.assertNotIn(part, doc)
        api.refused = ["/actions/artifacts"]
        code, doc, _, _ = self.run_main(lambda *args: api(*args))
        self.assertEqual((code, self.not_read(doc)), (1, [("measurements", "HTTP 403")]))
        self.assertEqual([r["tag"] for r in doc["releases"]["latest"]], ["v2"])

    def test_a_field_the_schema_refuses_costs_its_part_and_is_named_without_its_value(self):
        def refuses(datas, schema=None):
            return ["<file 0>::$.counts.loc_per_artifact.CANARY: 'CANARY' is odd" if "counts" in d else None for d in datas]

        code, doc, page, printed = self.run_main(schemas=refuses)
        self.assertEqual((code, self.not_read(doc)), (1, [("counts", "invalid")]))
        self.assertNotIn("counts", doc)
        self.assertIn("counts: invalid", page)
        self.assertNotIn("CANARY", json.dumps(doc) + page + printed)

    def test_a_document_the_schema_refuses_is_not_written_and_only_the_field_is_named(self):
        self.out.mkdir()
        (self.out / "report.json").write_text("{}", encoding="utf-8")  # an earlier run's
        for answer, told in (("<file 0>::$.run.program: 'CANARY' is odd", "run.program"), ("CANARY", "the schema check did not run")):
            with self.subTest(told=told):
                code, doc, page, printed = self.run_main(
                    schemas=lambda datas, schema=None: [answer if "format" in d else None for d in datas])
                self.assertEqual((code, doc), (1, None))
                self.assertIn(told, printed)
                self.assertNotIn("CANARY", printed)
                self.assertIn("## Overview", page)

    def test_a_document_over_the_limit_is_not_written(self):
        with mock.patch.object(repository_report, "LARGEST", 100):
            code, doc, page, printed = self.run_main()
        self.assertEqual((code, doc), (1, None))
        self.assertIn("larger than", printed)
        self.assertIn("## Overview", page)

    def test_a_page_that_cannot_be_made_does_not_cost_the_document(self):
        with mock.patch.object(report, "render", side_effect=KeyError("CANARY")):
            code, doc, page, printed = self.run_main()
        self.assertEqual((code, doc["not_read"]), (1, []))
        self.assertIn("could not be made", page)
        self.assertNotIn("CANARY", page + printed)

    def test_an_unknown_repository_or_a_shallow_checkout_is_refused_before_any_call(self):
        def never(*args):
            raise AssertionError("called")

        code, doc, _, printed = self.run_main(never, repo="made/unknown")
        self.assertEqual((code, doc), (2, None))
        self.assertIn("sources.toml", printed)
        whole = self.checkout
        self.checkout = whole.parent / "shallow"
        subprocess.run(["git", "clone", "-q", "--depth", "1", whole.as_uri(), str(self.checkout)], check=True, capture_output=True)
        code, doc, _, printed = self.run_main(never)
        self.assertEqual((code, doc), (2, None))
        self.assertIn("full history", printed)
        self.checkout = whole.parent
        self.assertEqual(self.run_main(never)[0], 2)  # no checkout at all

    def test_the_wrong_number_of_arguments_is_a_usage_error(self):
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(repository_report.main([REPO]), 2)

    def test_without_the_repository_itself_there_is_no_document(self):
        self.out.mkdir()
        (self.out / "REPORT.md").write_text("an earlier run's", encoding="utf-8")
        code, doc, page, printed = self.run_main(Api(self.checkout, self.sha, ["repos/"]))
        self.assertEqual((code, doc), (1, None))
        self.assertIn("## Not read\n\n- measurements: HTTP 403\n", page)
        self.assertNotIn("an earlier run's", page)
        self.assertIn("HTTP 403", printed)
        self.assertNotIn("CANARY", printed)

    def test_in_a_workflow_the_run_is_named_and_the_page_is_its_summary(self):
        summary = self.checkout.parent / "summary.md"
        self.env |= {"GITHUB_REPOSITORY_ID": "42", "GITHUB_RUN_ID": "7", "GITHUB_RUN_ATTEMPT": "2", "GITHUB_STEP_SUMMARY": str(summary)}
        _, doc, page, _ = self.run_main()
        self.assertEqual(doc["repository"]["id"], 42)
        self.assertEqual(doc["run"], {"id": 7, "attempt": 2, "url": RUN, "program": "c" * 40})
        self.assertEqual(summary.read_text("utf-8"), page)

    def test_without_program_sha_the_program_is_its_own_checkout_s_head(self):
        self.env = {"PROGRAM_SHA": ""}
        _, doc, _, _ = self.run_main()
        head = git(repository_report.ROOT, "rev-parse", "HEAD").decode().strip()
        self.assertEqual(doc["run"]["program"], head)


class Limit(unittest.TestCase):
    """The largest report, which the receiver holds too (ADR-0052)."""

    def test_a_document_of_the_limit_is_written_and_one_byte_more_is_not(self):
        def of(size: int) -> dict:
            return {"text": "a" * (size - len('{"text": ""}\n'))}

        self.assertEqual(len(repository_report.serialised(of(200_000))), 200_000)
        with self.assertRaisesRegex(repository_report.NoDocument, "larger than 200,000 bytes"):
            repository_report.serialised(of(200_001))

    def test_the_program_and_the_receiver_hold_the_same_limit(self):
        def limit(path: str, pattern: str) -> int:
            [number] = re.findall(pattern, (repository_report.ROOT / path).read_text("utf-8"), re.MULTILINE)
            return int(number)

        self.assertEqual(limit("scripts/repository_report.py", r"^LARGEST = ([0-9_]+)"),
                         limit("report-app/src/receiver.ts", r"^export const LARGEST = ([0-9_]+)"))


@unittest.skipUnless(os.environ.get("CHECK_REAL"), "set CHECK_REAL=1 to run check-jsonschema")
class ProgramAgainstTheSchema(Program):
    """Every report above, checked against the real schemas unless a test gives its own."""

    schemas = staticmethod(collect.check_schemas)


def job(**over) -> dict:
    return {"workflow": "nightly", "path": ".github/workflows/nightly.yml", "schedule": ["0 5 * * *"], "cadence": None,
            "interval_hours": 24.0, "last_run": None, "last_success": None, "state": "ok", "kind": "schedule", **over}


ENTRY = {"branch": "main", "commit": "a" * 40, "private": False}
RUN_OF = {"repository_id": 0, "id": 0, "attempt": 0, "program": "c" * 40}


class Document(unittest.TestCase):
    """document() over a history written by hand: one odd value is left out and the rest stays."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.history = Path(tmp.name)

    def store(self, name: str, data: object):
        (self.history / name).parent.mkdir(parents=True, exist_ok=True)
        (self.history / name).write_text(json.dumps(data), encoding="utf-8")

    def measured(self, **over):
        self.store(f"{REPO}/app/a.json", measurement("v1", **over))
        self.store("latest.json", [{"file": f"{REPO}/app/a.json"}])

    def jobs(self, *jobs):
        self.store("schedules.json", {"checked_at": "2026-12-30T05:00:00Z", "repos": {REPO: {"jobs": list(jobs)}}})

    def make(self, entry=ENTRY, links=None, flags=(), not_read=()):
        doc = document(REPO, self.history, entry, links, list(flags), list(not_read), RUN_OF, NOW, window_days=90, fix_days=2)
        if os.environ.get("CHECK_REAL"):
            self.assertIsNone(collect.check_schemas([doc], schema=repository_report.SCHEMA)[0])
        return doc

    def test_a_flag_is_one_plain_line_within_the_limit(self):
        text = "a\n b\u200e\x00c" + "x" * 3000
        flag = Flag("❌", "releases", REPO, "app", ("release ", Value(text)))
        empty = Flag("❌", "releases", REPO, None, (Value("\u200b"),))
        [made] = self.make(flags=[flag, empty])["flags"]
        self.assertEqual({k: v for k, v in made.items() if k != "text"}, {"level": "failed", "area": "releases", "artifact": "app"})
        self.assertTrue(made["text"].startswith("release a b cx"))
        self.assertTrue(made["text"].endswith("x…"))
        self.assertEqual(len(made["text"]), 2000)

    def test_a_path_in_a_gate_s_name_is_left_out_of_the_gate_and_the_flag(self):
        flag = Flag("❌", "quality", REPO, None, ("gates failed: ", Name("ruff src/hidden, lint"), " at ", Value("edu/v1")))
        self.measured(gates=[{"name": "ruff src/hidden", "passed": False}])
        doc = self.make(flags=[flag])
        self.assertEqual(doc["flags"][0]["text"], "gates failed: ruff …, lint at edu/v1")
        self.assertEqual(doc["measurements"][0]["gates"], [{"name": "ruff …", "passed": False}])

    def test_extra_keeps_finite_numbers_and_booleans(self):
        self.measured(extra={"n": 1, "f": 0.5, "b": True, "t": "text", "nan": float("nan"), "none": None, "a key": 1},
                      quality={"coverage_pct": float("nan"), "lint_errors": 0})
        [m] = self.make()["measurements"]
        self.assertEqual(m["extra"], {"n": 1, "f": 0.5, "b": True})
        self.assertEqual(m["quality"], {"lint_errors": 0})
        self.measured(extra={"t": "text"}, quality={"coverage_pct": float("nan")})
        [m] = self.make()["measurements"]
        self.assertFalse({"extra", "quality"} & m.keys())

    def test_a_path_in_a_scanner_s_name_is_left_out_of_the_measurement_and_the_flag(self):
        self.measured(security={"vulnerabilities": {"scanner": "npm in src/hidden", "critical": 1, "high": 0}}, gates=[])
        flags = report.all_flags(self.history, [{"repo": REPO}], NOW, 28, 14)
        doc = self.make(flags=flags)
        self.assertEqual(doc["measurements"][0]["security"]["vulnerabilities"]["scanner"], "npm in …")
        self.assertEqual([f["text"] for f in doc["flags"]], ["1 critical and 0 high advisories (npm in …)"])

    def test_of_more_than_50_extra_numbers_the_first_50_by_name_stay(self):
        self.measured(extra={"note": "text", **{f"n{i:02}": i for i in range(60, 0, -1)}})
        self.assertEqual(list(self.make()["measurements"][0]["extra"]), [f"n{i:02}" for i in range(1, 51)])

    def test_a_scorecard_with_an_odd_version_is_left_out(self):
        self.measured(security={"secrets_found": 0, "scorecard": {"version": "an odd one", "score": 7}})
        self.assertEqual(self.make()["measurements"][0]["security"], {"secrets_found": 0})

    def test_a_schedule_keeps_only_cron_lines_intervals_and_event_names(self):
        self.jobs(job(schedule=["@daily", "0 5 * * 1-5"]),
                  job(kind="watched", workflow="docs", schedule=["push", "src", "paths: [docs"]),
                  job(kind="dependabot", workflow="dependabot npm /src +2", schedule=["weekly", "src"]),
                  job(kind="dependabot", workflow="dependabot npm /lib", schedule=["0 5 * * *"]),
                  job(kind="dependabot", workflow="dependabot uv /", schedule=[]))
        self.assertEqual([(j["name"], j["schedule"]) for j in self.make()["jobs"]], [
            ("nightly", ["0 5 * * 1-5"]), ("docs", ["push"]), ("dependabot npm", ["weekly"]),
            ("dependabot npm 2", ["0 5 * * *"]), ("dependabot uv", [])])

    def test_a_local_dependency_and_an_empty_version_are_left_out(self):
        def direct(name, version):
            return {"name": name, "version": version, "ecosystem": "npm", "scope": "runtime", "footprint": 1}

        self.store(f"{REPO}/components.json", {"releases": [{
            "tag": "v1", "graph": True, "totals": {"direct": 5, "transitive": 0, "all": 5},
            "direct": [direct("a", ""), direct("@s/b", "1"), direct("c", "file:../src"), direct("./src", "1"), direct("d", None)],
            "components": ["pkg:npm/a@1", "pkg:npm/a@2%2Bx", "pkg:npm/a@file%3A..%2Fsrc", "pkg:npm/b@1", "pkg:npm/b@workspace%3Asrc",
                           "pkg:NPM/c@1", "pkg:NPM/c@2"]}]})
        [made] = self.make()["dependencies"]
        self.assertEqual([(d["name"], d.get("version")) for d in made["direct"]], [("a", None), ("@s/b", "1"), ("d", None)])
        self.assertEqual(made["several_versions"], [{"name": "npm/a", "versions": ["1", "2+x"]}])
        self.assertEqual(made["totals"], {"direct": 5, "transitive": 0, "all": 5})

    def test_an_sbom_without_a_graph_has_its_total_only(self):
        self.store(f"{REPO}/components.json", {"releases": [{"tag": "v1", "graph": False, "totals": {"all": 2}, "components": []}]})
        self.assertEqual(self.make()["dependencies"], [{"tag": "v1", "totals": {"all": 2}}])

    def test_an_analysis_keeps_its_justification_and_an_advisory_no_null(self):
        found = {"id": "GHSA-a", "aliases": ["CVE-1", "an odd one"], "purl": "pkg:npm/a@1", "severity": "unscored", "score": None,
                 "published": "2026-12-01", "unscored": "no_cvss", "development": True,
                 "analysis": {"state": "not_affected", "justification": "code_not_reachable", "detail": "see src/hidden.py"}}
        counts = {k: 0 for k in ("critical", "high", "medium", "low", "unscored", "not_affected")}
        self.store(f"{REPO}/advisories.json", {"checked_at": "2026-12-30T05:00:00Z", "releases": [
            {"tag": "v1", "components": 1, "not_checked": 0, "ignored_analyses": 0, "counts": counts, "development": None,
             "advisories": [found, {**found, "purl": "pkg:npm/a@file:src"}, {**found, "published": None}],
             "outside_stated_range": [{"id": "GHSA-b", "purl": "pkg:npm/b@1", "range": "< 1"}]}]})
        [made] = self.make()["advisories"]["releases"]
        self.assertEqual(made["found"], [
            {"id": "GHSA-a", "aliases": ["CVE-1"], "purl": "pkg:npm/a@1", "severity": "unscored", "unscored": "no_cvss",
             "development": True, "analysis": {"justification": "code_not_reachable"}, **published}
            for published in ({"published": "2026-12-01T00:00:00Z"}, {})])
        self.assertIsNone(made["development"])
        self.assertEqual(made["outside_stated_range"], [{"id": "GHSA-b", "purl": "pkg:npm/b@1", "range": "< 1"}])

    def test_a_part_that_cannot_be_made_is_named_and_the_others_stay(self):
        self.store(f"{REPO}/releases.json", {"CANARY": 1})
        self.jobs(job())
        doc = self.make()
        self.assertEqual(doc["not_read"], [{"part": "releases", "why": "not readable"}])
        self.assertEqual(len(doc["jobs"]), 1)

    def test_lines_per_artifact_only_when_every_package_holds_a_module(self):
        entry = {**ENTRY, "registry": False, "check_errors": [], "modules": [{"path": "pkg/a.py", "lines": 3}],
                 "metrics": {"features": 0, "statements": 0, "tests": 2, "loc": 3}}
        self.measured(packages=[{"name": "pkg"}])
        self.assertEqual(self.make(entry)["counts"], {"tests": 2, "loc": 3, "loc_per_artifact": {"app": 3}})  # no registry, no figures of it
        self.measured(packages=[{"name": "pkg"}, {"name": "gone"}])
        self.assertEqual(self.make(entry)["counts"], {"tests": 2, "loc": 3})

    def test_nothing_published_is_an_empty_list_and_not_read_is_no_list(self):
        self.store("latest.json", [])
        self.assertEqual(self.make()["measurements"], [])
        self.assertNotIn("measurements", self.make(not_read=[{"part": "measurements", "why": "HTTP 403"}]))

    def test_which_lists_are_empty_when_there_is_none_and_which_are_left_out(self):
        counts = {k: 0 for k in ("critical", "high", "medium", "low", "unscored", "not_affected")}
        found = {"id": "GHSA-a", "aliases": [], "purl": "pkg:npm/a@1", "severity": "high"}
        read = {"tag": "v2", "components": 1, "not_checked": 0, "ignored_analyses": 0, "counts": counts, "advisories": []}
        self.store("latest.json", [])
        self.jobs()
        self.store(f"{REPO}/probe.json", {"runs": []})
        self.store(f"{REPO}/releases.json", {"last_change": "2026-12-01T09:00:00Z", "releases": []})
        self.store(f"{REPO}/deliveries.json", {"releases": []})
        self.store(f"{REPO}/advisories.json", {"releases": [read, {**read, "tag": "v1", "advisories": [found]}]})
        self.store(f"{REPO}/components.json", {"releases": [
            {"tag": "v2", "graph": True, "totals": {"direct": 0, "transitive": 0, "all": 0}, "direct": [], "components": []}]})
        doc = self.make(links=[])
        for part in ("measurements", "jobs", "production", "links", "flags", "not_read"):
            self.assertEqual(doc[part], [], part)
        self.assertEqual(doc["releases"], {"last_change": "2026-12-01T09:00:00Z", "latest": [], "without_metrics": [], "without_sbom": []})
        self.assertNotIn("delivery", doc)
        [none, one] = doc["advisories"]["releases"]
        self.assertEqual(none["found"], [])
        self.assertNotIn("outside_stated_range", none)
        self.assertNotIn("aliases", one["found"][0])
        [tree] = doc["dependencies"]
        self.assertEqual(tree["direct"], [])
        self.assertNotIn("several_versions", tree)
        self.measured(gates=[])
        self.assertNotIn("gates", self.make()["measurements"][0])

    def test_links_are_the_distinct_targets_and_kinds(self):
        edge = {"source": REPO, "target": "made/other", "kind": "npm", "detail": "src/package.json", "url": "https://example.test"}
        self.assertEqual(self.make(links=[edge, {**edge, "detail": "lib/package.json"}])["links"], [{"target": "made/other", "kind": "npm"}])
        self.assertEqual(self.make(links=[])["links"], [])
        self.assertNotIn("links", self.make())

    def test_why_is_the_state_or_not_readable(self):
        self.assertEqual(why(GhError(1, ["gh", "api", "x"], b"", b"gh: HTTP 200 text (HTTP 403)")), "HTTP 403")
        self.assertEqual(why("HTTP Error 502: Bad Gateway"), "HTTP 502")
        self.assertEqual(why("no such file /src/a.py"), "not readable")

    def test_the_closed_sets_fit_the_schema(self):
        self.jobs(job(kind="watched", schedule=sorted(report_document.EVENTS)),
                  job(kind="dependabot", workflow="dependabot npm /", schedule=sorted(report_document.INTERVALS)))
        events, intervals = [j["schedule"] for j in self.make()["jobs"]]
        self.assertEqual((set(events), set(intervals)), (report_document.EVENTS, report_document.INTERVALS))


if __name__ == "__main__":
    unittest.main()
