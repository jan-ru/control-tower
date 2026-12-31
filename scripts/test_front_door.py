"""Tests for the front door (front-door/, docs/adr/0048-one-front-door.md): its entries, its figures and its archive.

The page's JavaScript runs in Node, as in test_browser.py; no DOM, no network.
"""

import json
import os
import re
import subprocess
import tarfile
import tempfile
import tomllib
import unittest
from datetime import datetime
from html.parser import HTMLParser
from pathlib import Path

import availability
import releases as collector
import test_availability
from test_collect import FakeGh, measurement, release as github_release

ROOT = Path(__file__).resolve().parent.parent
PAGE = ROOT / "front-door"
FILES = {"index.html", "front-door.css", "figures.js", "app.js"}
NOW = "2026-12-27T12:00:00Z"
HISTORY = "https://raw.githubusercontent.com/jan-ru/control-tower/history/"

#: Loads the page's scripts over a stand-in for the page and the network, and answers with the texts they put in it.
HARNESS = """
const fs = require("fs");
const path = require("path");
const { places, files, now } = JSON.parse(fs.readFileSync(0, "utf8"));
const asked = [];
const options = [];
AbortSignal.timeout = (milliseconds) => ({ milliseconds });  // records the time limit, and starts no timer
const warnings = [];
console.warn = (message) => warnings.push(String(message));
Date.now = () => Date.parse(now);
const elements = places.map((dataset) => ({ dataset, textContent: "" }));
const collected = { textContent: "" };
globalThis.document = {
  querySelectorAll: (selector) => (selector === "[data-repo]" ? elements : []),
  getElementById: (id) => (id === "collected" ? collected : null),
};
globalThis.fetch = async (url, given) => {
  asked.push(url);
  options.push(given);
  if (!(url in files)) return { ok: false, status: 404 };
  if (files[url] === "unreachable") throw new TypeError("fetch failed");
  return { ok: true, status: 200, json: async () => JSON.parse(files[url]) };
};
for (const name of ["figures.js", "app.js"]) require(path.join(process.argv[1], name));
globalThis.frontDoorReady.then(() => process.stdout.write(JSON.stringify(
  { texts: elements.map((e) => e.textContent), collected: collected.textContent, asked, options, warnings })));
"""


def release(tag: str, published_at: str, **more: str) -> dict:
    return {"tag": tag, "published_at": published_at, **more}


def releases(*entries: dict, checked_at: str = "2026-12-27T06:40:11Z") -> str:
    return json.dumps({"checked_at": checked_at, "releases": list(entries)})


def probe(*runs: tuple[str, str], checked_at: str = "2026-12-27T06:41:16Z") -> str:
    return json.dumps({"checked_at": checked_at, "runs": [{"at": at, "outcome": outcome} for at, outcome in runs]})


def fill(places: list[dict], files: dict[str, str], now: str = NOW, zone: str = "UTC") -> dict:
    """What the page shows for *places* (each a data-repo, and data-probe or not) when the history holds *files*.

    *zone* is the visitor's time zone.
    """
    given = {"places": places, "files": {HISTORY + name: text for name, text in files.items()}, "now": now}
    done = subprocess.run(["node", "-e", HARNESS, str(PAGE)], input=json.dumps(given), capture_output=True, text=True,
                          check=True, env=os.environ | {"TZ": zone})
    return json.loads(done.stdout)


ONE = release("2026.12.18", "2026-12-18T14:39:28Z")


class Figures(unittest.TestCase):
    """The text of an entry, from made-up data."""

    def line(self, released: str, probed: str | None = None, now: str = NOW, zone: str = "UTC") -> str:
        place = {"repo": "o/app"} | ({} if probed is None else {"probe": ""})
        files = {"o/app/releases.json": released} | ({} if probed is None else {"o/app/probe.json": probed})
        return fill([place], files, now, zone)["texts"][0]

    def test_an_entry_shows_its_latest_release_and_that_it_has_no_daily_check(self):
        self.assertEqual(self.line(releases(ONE)),
                         "Latest release 2026.12.18, 18 December 2026 · Daily check: not measured")

    def test_of_several_releases_the_one_published_last_is_shown(self):
        several = releases(release("edu-2026.12.16", "2026-12-16T11:28:16Z", artifact="education"),
                           release("2026.12.25", "2026-12-25T14:59:35Z", artifact="finance"),
                           release("2026.12.20", "2026-12-20T09:00:00Z", artifact="other"))
        self.assertIn("Latest release 2026.12.25, 25 December 2026", self.line(several))

    def test_a_newer_release_without_a_metrics_json_is_the_latest(self):
        missing = [release("2026.12.26", "2026-12-26T10:00:00Z"), release("2026.12.19", "2026-12-19T10:00:00Z")]
        file = json.dumps(json.loads(releases(ONE)) | {"missing_metrics": missing})
        self.assertIn("Latest release 2026.12.26, 26 December 2026", self.line(file))

    def test_a_repository_without_a_release_says_so(self):
        self.assertEqual(self.line(releases()), "No release yet · Daily check: not measured")

    def test_the_newest_check_says_up_or_problem_found_with_its_day(self):
        up = probe(("2026-12-26T07:08:06Z", "ok"), ("2026-12-25T07:00:00Z", "incident"))
        self.assertTrue(self.line(releases(ONE), up).endswith(" · Up on 26 December 2026"))
        down = probe(("2026-12-25T07:00:00Z", "ok"), ("2026-12-26T07:08:06Z", "incident"))
        self.assertTrue(self.line(releases(ONE), down).endswith(" · Problem found on 26 December 2026"))

    def test_a_check_more_than_three_days_old_is_out_of_date_and_neither_up_nor_down(self):
        for outcome in ("ok", "incident", "maybe"):
            checked = probe(("2026-12-24T12:00:00Z", outcome))
            self.assertNotIn("out of date", self.line(releases(ONE), checked, "2026-12-27T12:00:00Z"))
            self.assertTrue(self.line(releases(ONE), checked, "2026-12-27T12:00:01Z").endswith(
                " · Last checked on 24 December 2026, out of date"))

    def test_an_app_that_is_checked_but_has_no_result_yet_reads_not_measured(self):
        self.assertTrue(self.line(releases(ONE), probe()).endswith(" · Daily check: not measured"))

    def test_days_are_utc(self):
        # A visitor far ahead of UTC is already on the next day late on a UTC day, one far behind it still on the
        # previous day early on a UTC day. CI runs in UTC, so the test sets the zone.
        for zone, at in (("Pacific/Kiritimati", "2026-12-18T23:59:59Z"), ("Pacific/Honolulu", "2026-12-18T00:00:01Z")):
            with self.subTest(zone=zone):
                files = {"o/app/releases.json": releases(release("1", at), checked_at=at),
                         "o/app/probe.json": probe((at, "ok"), checked_at=at)}
                shown = fill([{"repo": "o/app", "probe": ""}], files, at, zone)
                self.assertEqual(shown["texts"], ["Latest release 1, 18 December 2026 · Up on 18 December 2026"])
                self.assertEqual(shown["collected"], "Figures collected on 18 December 2026.")


class Page(unittest.TestCase):
    """What the page asks for and shows as a whole."""

    def test_a_file_that_does_not_load_or_is_not_as_expected_affects_only_its_own_entries(self):
        good = {"o/good/releases.json": releases(ONE)}
        for bad in ({}, {"o/bad/releases.json": "unreachable"}, {"o/bad/releases.json": "<html>"},
                    {"o/bad/releases.json": "null"}, {"o/bad/releases.json": json.dumps({"releases": []})},
                    {"o/bad/releases.json": releases(release("1", "yesterday"))},
                    {"o/bad/releases.json": releases({"published_at": "2026-12-18T14:39:28Z"})},
                    {"o/bad/releases.json": json.dumps({"checked_at": NOW, "releases": ""})},
                    {"o/bad/releases.json": json.dumps({"checked_at": NOW, "releases": [], "missing_metrics": ""})}):
            shown = fill([{"repo": "o/bad"}, {"repo": "o/good"}], good | bad)
            self.assertEqual(shown["texts"][0], "Figures not available", bad)
            self.assertIn("Latest release 2026.12.18", shown["texts"][1], bad)
            self.assertEqual(len(shown["warnings"]), 1, bad)

    def test_a_check_that_does_not_load_or_has_an_unknown_outcome_makes_the_entry_unavailable(self):
        for bad in ({}, {"o/app/probe.json": probe(("2026-12-26T07:08:06Z", "maybe"))},
                    {"o/app/probe.json": probe(("soon", "ok"))},
                    {"o/app/probe.json": json.dumps({"checked_at": NOW, "runs": ""})}):
            shown = fill([{"repo": "o/app", "probe": ""}], {"o/app/releases.json": releases(ONE)} | bad)
            self.assertEqual(shown["texts"], ["Figures not available"], bad)

    def test_a_file_two_entries_need_is_asked_for_once(self):
        shown = fill([{"repo": "o/app", "probe": ""}, {"repo": "o/app"}],
                     {"o/app/releases.json": releases(ONE), "o/app/probe.json": probe(("2026-12-26T07:08:06Z", "ok"))})
        self.assertCountEqual(shown["asked"], [HISTORY + "o/app/releases.json", HISTORY + "o/app/probe.json"])
        self.assertIn("Up on", shown["texts"][0])
        self.assertIn("not measured", shown["texts"][1])

    def test_the_figures_date_is_the_oldest_collection_among_the_files_read(self):
        shown = fill([{"repo": "o/a"}, {"repo": "o/b"}, {"repo": "o/c"}, {"repo": "o/gone"}],
                     {"o/a/releases.json": releases(ONE),
                      "o/b/releases.json": releases(ONE, checked_at="2026-12-25T06:40:11Z"),
                      "o/c/releases.json": releases(ONE, checked_at="2026-12-26T06:40:11Z")})
        self.assertEqual(shown["collected"], "Figures collected on 25 December 2026.")

    def test_the_figures_date_counts_the_daily_checks_file(self):
        shown = fill([{"repo": "o/a", "probe": ""}, {"repo": "o/b"}],
                     {"o/a/releases.json": releases(ONE),
                      "o/a/probe.json": probe(checked_at="2026-12-24T06:41:16Z"),
                      "o/b/releases.json": releases(ONE, checked_at="2026-12-25T06:40:11Z")})
        self.assertEqual(shown["collected"], "Figures collected on 24 December 2026.")

    def test_the_figures_date_leaves_out_the_files_of_an_entry_without_figures(self):
        shown = fill([{"repo": "o/bad", "probe": ""}, {"repo": "o/good"}],
                     {"o/bad/releases.json": releases(ONE, checked_at="2026-12-20T06:40:11Z"),
                      "o/good/releases.json": releases(ONE, checked_at="2026-12-25T06:40:11Z")})
        self.assertEqual(shown["texts"][0], "Figures not available")  # its probe.json does not load
        self.assertEqual(shown["collected"], "Figures collected on 25 December 2026.")

    def test_no_date_is_shown_when_no_file_was_read(self):
        self.assertEqual(fill([{"repo": "o/gone"}], {})["collected"], "")

    def test_text_from_the_data_is_put_in_as_text(self):
        marked_up = releases(release("<b>1</b>", "2026-12-18T14:39:28Z"))
        shown = fill([{"repo": "o/app"}], {"o/app/releases.json": marked_up})
        self.assertIn("Latest release <b>1</b>, ", shown["texts"][0])  # textContent: shown as typed, never as HTML
        for script in ("figures.js", "app.js"):
            self.assertNotRegex((PAGE / script).read_text(encoding="utf-8"),
                                r"innerHTML|outerHTML|insertAdjacentHTML|document\.write")


class Requests(unittest.TestCase):
    """How app.js asks for the files."""

    def options(self) -> list[dict]:
        shown = fill([{"repo": "o/app", "probe": ""}],
                     {"o/app/releases.json": releases(ONE), "o/app/probe.json": probe()})
        self.assertEqual(len(shown["options"]), 2)
        return shown["options"]

    def test_a_request_is_given_up_after_10_seconds(self):
        for options in self.options():
            self.assertEqual(options.get("signal"), {"milliseconds": 10_000})

    def test_a_request_sends_no_credentials_and_no_referrer(self):
        for options in self.options():
            self.assertEqual((options.get("credentials"), options.get("referrerPolicy")), ("omit", "no-referrer"))


class Collector(unittest.TestCase):
    """The files as the collector's own functions write them, from made-up data."""

    def test_the_page_reads_what_the_collector_writes(self):
        now = datetime.fromisoformat(NOW)
        with tempfile.TemporaryDirectory() as temp:
            history = Path(temp)
            # o/app has a metrics.json at its older release only; o/plain has one at none.
            stored = history / "o/app" / "_repository" / "stored.json"
            stored.parent.mkdir(parents=True)
            stored.write_text(json.dumps(measurement(ref="refs/tags/v1")), encoding="utf-8")
            apps = {"o/app": [github_release("v2", "2026-12-25T10:00:00Z"),
                              github_release("v1", "2026-12-20T10:00:00Z")],
                    "o/plain": [github_release("v3", "2026-12-24T10:00:00Z")]}
            files = {}
            for repo, published in apps.items():
                status = collector.release_status({"repo": repo}, history, FakeGh(releases=published), now)
                files[f"{repo}/releases.json"] = json.dumps(status)
            run = test_availability.result("2026-12-26T07:00:00Z")
            api = test_availability.Api({"probe-1-1": test_availability.archive(json.dumps(run).encode())})
            probes, errors = availability.collect(["o/app"], history, api, now)
            self.assertEqual(errors, [])
            files["o/app/probe.json"] = json.dumps(probes["o/app"])
        shown = fill([{"repo": "o/app", "probe": ""}, {"repo": "o/plain"}], files)
        self.assertEqual(shown["texts"], ["Latest release v2, 25 December 2026 · Up on 26 December 2026",
                                          "Latest release v3, 24 December 2026 · Daily check: not measured"])
        self.assertEqual(shown["collected"], "Figures collected on 27 December 2026.")


class Entries(HTMLParser):
    """The entries of index.html, read without running anything."""

    def __init__(self) -> None:
        super().__init__()
        self.entries: list[dict] = []
        self.sources: list[str] = []  # what the page loads
        self.policy = ""
        self.inline = False
        self.ids: list[str] = []
        self._field: str | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        given = dict(attrs)
        if "id" in given:
            self.ids.append(given["id"] or "")
        self.inline = self.inline or "style" in given or tag == "style" or any(name.startswith("on") for name in given)
        if tag == "meta" and given.get("http-equiv") == "Content-Security-Policy":
            self.policy = given["content"] or ""
        if tag == "script":
            self.inline = self.inline or "src" not in given
            self.sources.append(given.get("src") or "")
        if tag == "link" and given.get("rel") == "stylesheet":
            self.sources.append(given["href"] or "")
        if tag == "li":
            self.entries.append({"name": "", "purpose": "", "access": "", "url": None, "repo": None, "probe": False})
        if not self.entries:
            return
        entry = self.entries[-1]
        if tag == "a":
            entry["url"], self._field = given["href"], "name"
        elif given.get("class") in ("purpose", "access"):
            self._field = given["class"]
        elif "data-repo" in given:
            entry["repo"], entry["probe"] = given["data-repo"], "data-probe" in given

    def handle_endtag(self, tag: str) -> None:
        if tag in ("a", "p", "span"):
            self._field = None

    def handle_data(self, data: str) -> None:
        if self._field:
            self.entries[-1][self._field] += data


class Html(unittest.TestCase):
    """index.html as it is without JavaScript."""

    def setUp(self):
        self.page = Entries()
        self.page.feed((PAGE / "index.html").read_text(encoding="utf-8"))

    def test_the_entries_are_the_seven_apps_and_sites_with_the_glossary_first(self):
        self.assertEqual([(e["name"], e["url"], e["access"], e["repo"], e["probe"]) for e in self.page.entries], [
            ("Business glossary", "https://glossary.jrmuller.nl/", "open", "jan-ru/businessglossary", False),
            ("Valuation multiples", "https://my-svelte-app-alpha.vercel.app/", "open", "jan-ru/my-svelte-app", True),
            ("Repository reports", "https://report.jrmuller.nl/", "login", "jan-ru/control-tower", False),
            ("Valuation multiples: API reference", "https://my-svelte-app-docs.pages.dev/", "open",
             "jan-ru/my-svelte-app", False),
            ("finance-tools", "https://finance-docs.jrmuller.nl/", "login", "jan-ru/finance-tools", False),
            ("cap-tools", "https://cap-docs.jrmuller.nl/", "login", "jan-ru/cap-tools", False),
            ("control-tower", "https://control-docs.jrmuller.nl/", "login", "jan-ru/control-tower", False)])

    def test_figures_js_runs_before_app_js_and_the_collection_date_has_one_place(self):
        scripts = [source for source in self.page.sources if source.endswith(".js")]
        self.assertEqual(scripts, ["figures.js", "app.js"])  # app.js uses what figures.js defines
        self.assertEqual(self.page.ids.count("collected"), 1)

    def test_every_entry_says_what_it_is_for(self):
        for entry in self.page.entries:
            self.assertRegex(entry["purpose"], r"^[A-Z].+\.$", entry["name"])

    def test_every_repository_is_a_source_and_the_ones_with_a_daily_check_are_those_that_probe(self):
        sources = {s["repo"]: s for s in tomllib.loads((ROOT / "sources.toml").read_text(encoding="utf-8"))["source"]}
        self.assertLessEqual({e["repo"] for e in self.page.entries}, set(sources))
        self.assertEqual({e["repo"] for e in self.page.entries if e["probe"]},
                         {repo for repo, source in sources.items() if source.get("probe")})

    def test_the_policy_allows_the_pages_own_files_and_the_history_branchs_host_only(self):
        rules = dict(rule.strip().split(maxsplit=1) for rule in self.page.policy.split(";"))
        self.assertEqual(rules, {"default-src": "'none'", "script-src": "'self'", "style-src": "'self'",
                                 "img-src": "data:", "connect-src": "https://raw.githubusercontent.com",
                                 "base-uri": "'none'", "form-action": "'none'"})
        self.assertFalse(self.page.inline)  # the policy would block it
        self.assertTrue(HISTORY.startswith(rules["connect-src"] + "/"))

    def test_the_directory_holds_the_page_and_the_files_it_loads_and_nothing_more(self):
        self.assertEqual({path.name for path in PAGE.iterdir()}, FILES)
        self.assertEqual({"index.html", *self.page.sources}, FILES)


class Release(unittest.TestCase):
    """What a release carries, for infra to publish."""

    def test_a_release_packs_the_four_files_at_the_root_of_the_archive(self):
        workflow = (ROOT / ".github" / "workflows" / "metrics.yml").read_text(encoding="utf-8")
        command = re.search(r"^ *(tar .*front-door\.tar\.gz.*)$", workflow, re.MULTILINE)
        self.assertIsNotNone(command)
        with tempfile.TemporaryDirectory() as temp:
            (Path(temp) / "release-assets").mkdir()
            env = os.environ | {"RUNNER_TEMP": temp, "COPYFILE_DISABLE": "1"}  # macOS tar adds its own files otherwise
            subprocess.run(["bash", "-c", command.group(1)], cwd=ROOT, env=env, check=True)
            with tarfile.open(Path(temp) / "release-assets" / "front-door.tar.gz") as archive:
                names = {Path(member.name).as_posix() for member in archive.getmembers() if member.isfile()}
        self.assertEqual(names, FILES)


if __name__ == "__main__":
    unittest.main()
