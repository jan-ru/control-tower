#!/usr/bin/env python3
"""Differential tests: edge cases from scripts/test_collect.py run through both collectors, which must agree.

    python3 -m unittest collector-effect/parity/test_scenarios.py      # or: python3 collector-effect/parity/test_scenarios.py -v

Each scenario builds a fake GitHub and OSV with the test suite's helpers, records what scripts/collect.py asks them
(parity.py's Recorder), then has both collectors answer from that recording and compares every file they write, their
summaries and exit codes, byte for byte. A call the Effect collector makes that collect.py did not make has no recorded
answer, so it shows up as a difference too. The metrics files go through the real schema check on both sides (CHECK,
as in CI). Revived from the Rust port's scenarios (control-tower#38).
"""

from __future__ import annotations

import io
import json
import sys
import tempfile
import unittest
import urllib.parse
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import parity  # noqa: E402  (loads scripts/collect.py as `collect`)

sys.path.insert(0, str(parity.ROOT / "scripts"))
from test_collect import CRITICAL, HIGH, NOW, FakeOsv, GhWithSboms, ghsa, measurement, not_affected, sbom, sha, vex_sbom, vuln  # noqa: E402

REPO = "jan-ru/cap-tools"
SCENARIOS = {}


def scenario(fn):
    SCENARIOS[fn.__name__] = fn
    return fn


class Gh(GhWithSboms):
    """The test suite's fake GitHub, plus the listing fetch_releases asks (`per_page` only), workflow artifacts and
    errors on chosen endpoints. `assets` holds every asset's content by id, metrics.json files included."""

    def __init__(self, assets=None, artifacts=None, zips=None, fail=(), **kwargs):
        super().__init__(sboms=assets or {}, **kwargs)
        self.artifacts, self.zips, self.fail = artifacts or [], zips or {}, set(fail)

    def __call__(self, *args):
        endpoint = args[-1]
        if any(endpoint.startswith(f) for f in self.fail):
            raise parity.collect.GhError(1, ["gh", "api", endpoint], b"", b"gh: Server Error (HTTP 500)")
        path, _, query = endpoint.partition("?")
        params = urllib.parse.parse_qs(query)
        if path == f"repos/{self.repo}/releases":  # page_size only pages the compares here
            size, page = int(params["per_page"][0]), int(params.get("page", ["1"])[0])
            return json.dumps(self.releases[(page - 1) * size : page * size]).encode()
        if path == f"repos/{self.repo}/actions/artifacts":
            return json.dumps({"total_count": len(self.artifacts), "artifacts": self.artifacts}).encode()
        if path.startswith(f"repos/{self.repo}/actions/artifacts/"):
            return self.zips[int(path.split("/")[-2])]
        return super().__call__(*args)


def asset(n: int, name: str = "metrics.json") -> dict:
    return {"id": n, "name": name, "browser_download_url": f"https://github.com/{REPO}/releases/download/x/{name}?{n}"}


def rel(tag: str, published_at: str, *assets: dict, **over) -> dict:
    data = {"tag_name": tag, "published_at": published_at, "html_url": f"https://github.com/{REPO}/releases/tag/{tag}",
            "draft": False, "prerelease": False, "assets": list(assets)}
    data.update(over)
    return data


def at_tag(tag: str, n: int, **over) -> bytes:
    return json.dumps(measurement(ref=f"refs/tags/{tag}", commit=sha(900 + n), **over)).encode()


def released(tag: str, published_at: str, n: int, sbom_id: int | None = None, **metrics) -> tuple[dict, dict]:
    """A release carrying metrics.json (asset n) and, given an id, sbom.cdx.json; with the assets' contents."""
    assets, contents = [asset(n)], {n: at_tag(tag, n, **metrics)}
    if sbom_id is not None:
        assets.append(asset(sbom_id, "sbom.cdx.json"))
    return rel(tag, published_at, *assets), contents


def build(*parts: tuple[dict, dict]) -> tuple[list[dict], dict]:
    releases, contents = [], {}
    for release, assets in parts:
        releases.append(release)
        contents.update(assets)
    return sorted(releases, key=lambda r: r["published_at"], reverse=True), contents


SOURCE = {"repo": REPO, "kind": "release", "releases": 10}


# --- scenarios: each returns (sources, gh, osv, prepare), prepare being (gh, osv) for an earlier run or None ---------


@scenario
def paths_and_unmatched_packages():
    releases, assets = build(
        released("edu-1", "2026-11-15T10:00:00+02:00", 1, artifact="education", packages=[{"name": "edu"}, {"name": "shared/pipeline"}]),
        released("fin-1", "2026-11-15T09:00:00Z", 2, artifact="finance", packages=[{"name": "fin"}, {"name": "zz"}, {"name": "gone"}]),
        released("2026.11.16", "2026-11-16T00:00:00Z", 3),
    )
    releases.append(rel("draft", "2026-11-19T00:00:00Z", draft=True))
    files = {sha(1): ["edu/a.py"], sha(2): ["shared/pipeline/x.py", "edu/b.py"], sha(3): ["edux/z.py"], sha(4): ["edu"],
             sha(5): ["README.md"], sha(6): ["shared/pipelinex/y.py"]}
    gh = Gh(repo=REPO, releases=releases, assets=assets, files=files, paths={"edu", "shared/pipeline", "fin"}, page_size=2,
            unreleased={"edu-1": [sha(n) for n in range(1, 7)], "fin-1": [sha(n) for n in range(2, 7)], "2026.11.16": [sha(6)]})
    return [SOURCE], gh, FakeOsv(), None


@scenario
def a_compare_that_lists_fewer_commits_than_ahead_by():
    releases, assets = build(released("edu-1", "2026-11-15T10:00:00Z", 1, artifact="education", packages=[{"name": "edu"}]),
                             released("fin-1", "2026-11-15T10:00:00Z", 2, artifact="finance", packages=[{"name": "fin"}]))
    gh = Gh(repo=REPO, releases=releases, assets=assets, paths={"edu", "fin"}, max_listed=2, page_size=1,
            unreleased={"edu-1": [sha(1), sha(2), sha(3)], "fin-1": [sha(1)]}, files={sha(1): ["fin/x"]})
    return [SOURCE], gh, FakeOsv(), None


@scenario
def missing_metrics_and_the_split_point():
    releases, assets = build(released("v2", "2026-11-12T00:00:00Z", 2), released("v4", "2026-11-14T00:00:00+01:00", 4))
    releases += [rel("v3", "2026-11-13T00:00:00Z"), rel("v5", "2026-11-18T05:00:00+05:00"), rel("v1", "2026-11-01T00:00:00Z"),
                 rel("v6", "2026-11-18T00:00:00Z")]
    gh = Gh(repo=REPO, releases=sorted(releases, key=lambda r: r["tag_name"], reverse=True), assets=assets, unreleased={"v4": [sha(1)]})
    return [SOURCE], gh, FakeOsv(), None


@scenario
def a_moved_tag_and_a_repository_file_beside_artifacts():
    releases, assets = build(released("t1", "2026-11-15T00:00:00Z", 1, artifact="2fa"),
                             released("t2", "2026-11-16T00:00:00Z", 2))
    releases[0]["assets"].append(asset(3))  # a second metrics.json at t2, measured later, for another commit
    assets[3] = at_tag("t2", 3, measured_at="2026-11-20T09:00:00+01:00", artifact="2fa")
    gh = Gh(repo=REPO, releases=releases, assets=assets, unreleased={"t1": [], "t2": [sha(7)]})
    return [SOURCE], gh, FakeOsv(), None


def delivery_gh(between=None):
    packages = [{"name": "edu"}]
    releases, assets = build(
        released("edu-1", "2026-11-12T00:00:00Z", 1, artifact="education", packages=packages),
        released("fin-1", "2026-11-15T00:00:00Z", 3, artifact="finance"),
        released("edu-2", "2026-11-18T00:00:00Z", 2, artifact="education", packages=packages),
        released("fin-2", "2026-11-18T00:15:00Z", 4, artifact="finance"),
    )
    between = between if between is not None else {
        ("edu-1", "edu-2"): [(sha(1), "2026-11-17T00:00:00Z"), (sha(2), "2026-11-16T00:00:00+02:00"), (sha(3), "2026-11-17T23:45:00Z")],
        ("fin-1", "fin-2"): [(sha(4), "2026-11-18T00:00:00Z"), (sha(5), "2026-11-18T01:00:00Z"), (sha(6), "2026-11-17T23:51:00Z")],
    }
    return Gh(repo=REPO, releases=releases, assets=assets, between=between, paths={"edu"}, page_size=2,
              files={sha(1): ["edu/a.py"], sha(2): ["fin/b.py"], sha(3): ["edu/c.py", "edu/d.py"]},
              unreleased={"edu-2": [], "fin-2": [sha(9)]})


@scenario
def deliveries_with_lead_times_and_packages():
    return [SOURCE], delivery_gh(), FakeOsv(), None


@scenario
def a_stored_delivery_is_reused_without_a_compare():
    return [SOURCE], delivery_gh(between={}), FakeOsv(), (delivery_gh(), FakeOsv())


def advisory_db():
    return {
        "pkg:pypi/a@1.0": [vuln("GHSA-aaaa", aliases=["CVE-2026-1"], vector=HIGH, published="2026-11-02T00:00:00Z"),
                           vuln("PYSEC-1", aliases=["CVE-2026-1"], vector=CRITICAL, published="2026-11-01"),
                           vuln("GHSA-gone", withdrawn="2026-11-03T00:00:00Z"),
                           vuln("GHSA-v4", vector=None, severity=[{"type": "CVSS_V4", "score": "CVSS:4.0/AV:N/AC:L/AT:N/PR:N/UI:N/VC:H/VI:H/VA:H/SC:N/SI:N/SA:N"}]),
                           vuln("GHSA-none", vector="CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:N/I:N/A:N", published="2026-11-05T10:00:00.5Z"),
                           vuln("GHSA-bare", vector=None, aliases=None, published=None)],
        "pkg:npm/xlsx@0.20.3": [ghsa("GHSA-4r6h-8v6p-xvw6", "< 0.19.3"), ghsa("GHSA-5pgg-2g8v-p4x9", "< 0.20.2"),
                                ghsa("GHSA-past", "<= 0.19.2"), ghsa("GHSA-cdn", "< 1.0.0")],
        "pkg:npm/%40scope/x@2.0.0": [ghsa("GHSA-scope", "< 1.0.0", name="@scope/x"),
                                     vuln("GHSA-medium", vector="CVSS:3.0/AV:L/AC:L/PR:L/UI:N/S:U/C:H/I:N/A:N",
                                          affected=[{"severity": [{"type": "CVSS_V3", "score": CRITICAL}]}])],
        "pkg:pypi/b@2.0": [vuln("GHSA-b", vector="CVSS:3.1/AV:N/AC:L/PR:N/UI:R/S:C/C:L/I:L/A:N", aliases=["CVE-2026-1"])],
    }


@scenario
def advisories_aliases_scores_and_stated_ranges():
    sboms = {
        11: sbom("pkg:pypi/a@1.0?extra=1#sub", "pkg:npm/xlsx@0.20.3", nested=["pkg:npm/%40scope/x@2.0.0", "pkg:pypi/a@1.0"],
                 extra=[{"type": "library", "name": "noversion", "purl": "pkg:npm/%40scope/y"}, {"type": "file", "name": "f"}]),
        12: sbom("pkg:pypi/b@2.0", "pkg:pypi/a@1.0"),
        13: json.dumps({"bomFormat": "SPDX"}).encode(),
        14: json.dumps({"bomFormat": "CycloneDX", "components": ["x"]}).encode(),
    }
    releases, assets = build(
        released("fin-0", "2026-11-10T00:00:00Z", 1, sbom_id=12, artifact="finance"),
        released("fin-1", "2026-11-14T00:00:00Z", 2, artifact="finance"),
        released("fin-2", "2026-11-16T00:00:00Z", 3, sbom_id=11, artifact="finance"),
        released("edu-1", "2026-11-15T00:00:00Z", 4, sbom_id=12, artifact="education"),
        released("ops-1", "2026-11-15T00:00:00Z", 5, sbom_id=13, artifact="ops"),
        released("web-1", "2026-11-15T00:00:00Z", 6, sbom_id=14, artifact="web"),
    )
    assets.update(sboms)
    gh = Gh(repo=REPO, releases=releases, assets=assets, unreleased={t: [] for t in ("fin-2", "edu-1", "ops-1", "web-1")})
    return [SOURCE], gh, FakeOsv(advisory_db(), page_size=2), None


@scenario
def not_affected_analyses():
    entries = [not_affected("CVE-2026-1", "pkg:pypi/a@1.0"), not_affected("GHSA-x", "pkg:pypi/b@1.0", references=[{"id": "GHSA-b2"}]),
               not_affected("GHSA-aaaa", "pkg:pypi/b@1.0", justification="we_checked"), not_affected("GHSA-aaaa", "pkg:pypi/b@1.0", detail="  "),
               "not an object", not_affected("GHSA-aaaa", "no-such-ref"), not_affected("GHSA-aaaa", "pkg:pypi/a@1.0", state="exploitable"),
               not_affected("GHSA-aaaa", "pkg:pypi/a@1.0", detail="  second  ")]
    db = {"pkg:pypi/a@1.0": [vuln("GHSA-aaaa", aliases=["CVE-2026-1"], vector=HIGH)],
          "pkg:pypi/b@1.0": [vuln("GHSA-aaaa", aliases=["CVE-2026-1"], vector=HIGH), vuln("GHSA-b2", vector=CRITICAL)]}
    releases, assets = build(released("v1", "2026-11-15T00:00:00Z", 1, sbom_id=7),
                             released("v0", "2026-11-14T00:00:00Z", 2, sbom_id=8, artifact="other"))
    assets[7] = vex_sbom(["pkg:pypi/a@1.0", "pkg:pypi/b@1.0"], entries)
    assets[8] = json.dumps({"bomFormat": "CycloneDX", "components": [], "vulnerabilities": {"id": "GHSA-1"}}).encode()
    gh = Gh(repo=REPO, releases=releases, assets=assets, unreleased={"v1": [], "v0": []})
    return [SOURCE], gh, FakeOsv(db), None


@scenario
def invalid_files_and_python_json_layout():
    releases, assets = build(released("v1", "2026-11-15T00:00:00Z", 1,
                                      extra={"naïve ✓ 😀": "café", "tiny": 0.00001, "big": 1e16, "ratio": 85.50, "n": 3}))
    releases[0]["assets"] += [asset(2), asset(3), asset(4), asset(5), asset(6)]
    assets[2] = json.dumps(measurement(repo="jan-ru/elsewhere", ref="refs/tags/v1")).encode()
    assets[3] = at_tag("v1", 3, packages=[{"name": "a"}, {"name": "b"}, {"name": "a"}])
    assets[4] = b"not json"
    assets[5] = json.dumps([1, 2]).encode()
    assets[6] = at_tag("v1", 6, schema_version=2)
    gh = Gh(repo=REPO, releases=releases, assets=assets, unreleased={"v1": []})
    return [SOURCE], gh, FakeOsv(), None


@scenario
def an_already_stored_file_and_latest_by_instant():
    releases, assets = build(released("v1", "2026-11-15T00:00:00Z", 1, measured_at="2026-11-20T10:00:00+02:00"),
                             released("v2", "2026-11-16T00:00:00Z", 2, measured_at="2026-11-20T09:00:00Z"))
    gh = Gh(repo=REPO, releases=releases, assets=assets, unreleased={"v2": []})
    return [SOURCE], gh, FakeOsv(), (gh, FakeOsv())


def zipped(files: dict[str, bytes]) -> bytes:
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as z:
        for name, content in files.items():
            z.writestr(name, content)
    return out.getvalue()


@scenario
def workflow_artifacts_and_failing_sources():
    def artifact(n, branch, created, expired=False):
        return {"id": n, "name": "metrics", "expired": expired, "created_at": created, "workflow_run": {"id": 100 + n, "head_branch": branch}}

    main = json.dumps(measurement(repo="jan-ru/control-tower", ref="refs/heads/main", commit=sha(42))).encode()
    gh = Gh(repo="jan-ru/control-tower", artifacts=[artifact(1, "main", "2026-11-19T00:00:00Z"), artifact(2, "main", "2026-11-20T00:00:00Z"),
                                                    artifact(3, "dev", "2026-11-21T00:00:00Z"), artifact(4, "main", "2026-11-22T00:00:00Z", True)],
            zips={2: zipped({"metrics.json": main})}, releases=[])
    other = Gh(repo="jan-ru/other", artifacts=[artifact(5, "main", "2026-11-20T00:00:00Z")], zips={5: zipped({"a.txt": b"x"})},
               fail=["repos/jan-ru/other/releases?per_page=100"])
    sources = [{"repo": "jan-ru/control-tower", "kind": "artifact", "name": "metrics", "branch": "main"},
               {"repo": "jan-ru/other", "kind": "artifact", "name": "metrics", "branch": "main"}]

    def route(*args):
        return (other if args[-1].startswith("repos/jan-ru/other") else gh)(*args)

    return sources, route, FakeOsv(), None


# --- running ----------------------------------------------------------------------------------------------------------


def toml(sources: list[dict]) -> str:
    out = []
    for s in sources:
        out.append("[[source]]")
        out += [f"{k} = {json.dumps(v)}" for k, v in s.items()]
        out.append("")
    return "\n".join(out)


def run(name: str, verbose: bool = False) -> int:
    sources, gh, osv, prepare = SCENARIOS[name]()
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        history, fixtures, sources_path = work / "history", work / "fixtures", work / "sources.toml"
        history.mkdir()
        sources_path.write_text(toml(sources), encoding="utf-8")
        if prepare:
            parity.run_python(sources, history, NOW, *prepare)
        recorder = parity.record(fixtures, sources, history, gh, osv, now=NOW)
        replay = parity.Replay(fixtures)
        if verbose:
            print(f"--- {name}: {len(recorder.index['github'])} GitHub answers, {len(recorder.index['osv']['vulns'])} advisories")
        return parity.compare_runs(sources_path, history, fixtures, replay.api, replay.osv, quiet=True)


class Scenarios(unittest.TestCase):
    """Each scenario: both collectors, answered alike, write the same files, summary and exit code."""

    def check(self, name: str) -> None:
        self.assertEqual(run(name), 0, f"{name}: the collectors differ (printed above)")

    def test_paths_and_unmatched_packages(self):
        self.check("paths_and_unmatched_packages")

    def test_a_compare_that_lists_fewer_commits_than_ahead_by(self):
        self.check("a_compare_that_lists_fewer_commits_than_ahead_by")

    def test_missing_metrics_and_the_split_point(self):
        self.check("missing_metrics_and_the_split_point")

    def test_a_moved_tag_and_a_repository_file_beside_artifacts(self):
        self.check("a_moved_tag_and_a_repository_file_beside_artifacts")

    def test_deliveries_with_lead_times_and_packages(self):
        self.check("deliveries_with_lead_times_and_packages")

    def test_a_stored_delivery_is_reused_without_a_compare(self):
        self.check("a_stored_delivery_is_reused_without_a_compare")

    def test_advisories_aliases_scores_and_stated_ranges(self):
        self.check("advisories_aliases_scores_and_stated_ranges")

    def test_not_affected_analyses(self):
        self.check("not_affected_analyses")

    def test_invalid_files_and_python_json_layout(self):
        self.check("invalid_files_and_python_json_layout")

    def test_an_already_stored_file_and_latest_by_instant(self):
        self.check("an_already_stored_file_and_latest_by_instant")

    def test_workflow_artifacts_and_failing_sources(self):
        self.check("workflow_artifacts_and_failing_sources")

    def test_every_scenario_has_a_test(self):
        tests = {n.removeprefix("test_") for n in dir(self) if n.startswith("test_")} - {"every_scenario_has_a_test"}
        self.assertEqual(tests, set(SCENARIOS))


if __name__ == "__main__":
    unittest.main()
