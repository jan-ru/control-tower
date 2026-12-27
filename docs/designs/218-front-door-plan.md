# Front door Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A public page that links to every app and site and shows each one's latest release and last daily check.

**Architecture:** Four static files in `front-door/`. The HTML holds every entry and works without JavaScript; `figures.js` turns data into text without DOM or network; `app.js` fetches the data from the `history` branch and fills the text in. A release carries the directory as `front-door.tar.gz`.

**Tech Stack:** HTML, CSS, plain JavaScript (classic scripts, no build), Python 3.14 standard library `unittest` running the scripts in Node.

**Spec:** `docs/designs/218-front-door.md` (the approved design) and `docs/adr/0048-one-front-door.md`

## Global Constraints

- No build, no dependencies, no third-party code; classic scripts, not modules (ADR-0021, ADR-0025).
- Python is standard library only, 3.14.
- Texts, exactly: `No release yet`, `Daily check: not measured`, `Figures not available`, `Up on <date>`, `Problem found on <date>`, `Last checked on <date>, out of date`, `Latest release <tag>, <date>`, `Figures collected on <date>.` Dates read like `26 December 2026`, in UTC.
- A check is out of date when it is more than 3 days old.
- Text from the data goes into the page as text (`textContent`), never as HTML.
- A release is text, not a link.
- The page may contact only `https://raw.githubusercontent.com` besides its own files.
- Prose and code lines are at most 120 characters. No em dashes in user-facing text.
- Every commit message ends with `Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>`. Do not push.

---

### Task 1: The page

**Files:**
- Create: `front-door/index.html`, `front-door/front-door.css`, `front-door/figures.js`, `front-door/app.js`
- Test: `scripts/test_front_door.py`

**Interfaces:**
- Produces: `globalThis.frontDoor` = `{ UNAVAILABLE, releasesUrl(repo), probeUrl(repo), figuresText(releases, probe, now), collectedText(files) }`; `globalThis.frontDoorReady`, a promise that resolves when the page is filled. `front-door/` holds exactly the four files.
- Data, as the collector writes it: `<repo>/releases.json` is `{ checked_at, releases: [{ tag, published_at, artifact? }] }`; `<repo>/probe.json` is `{ checked_at, runs: [{ at, outcome: "ok" | "incident" }] }`. Times are ISO 8601 with `Z`.

- [ ] **Step 1: Write the failing tests**, `scripts/test_front_door.py`:

```python
"""Tests for the front door (front-door/, docs/adr/0048-one-front-door.md): its entries, its figures and its archive.

The page's JavaScript runs in Node, as in test_browser.py; no DOM, no network.
"""

import json
import re
import subprocess
import tomllib
import unittest
from html.parser import HTMLParser
from pathlib import Path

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
const warnings = [];
console.warn = (message) => warnings.push(String(message));
Date.now = () => Date.parse(now);
const elements = places.map((dataset) => ({ dataset, textContent: "" }));
const collected = { textContent: "" };
globalThis.document = {
  querySelectorAll: (selector) => (selector === "[data-repo]" ? elements : []),
  getElementById: (id) => (id === "collected" ? collected : null),
};
globalThis.fetch = async (url) => {
  asked.push(url);
  if (!(url in files)) return { ok: false, status: 404 };
  if (files[url] === "unreachable") throw new TypeError("fetch failed");
  return { ok: true, status: 200, json: async () => JSON.parse(files[url]) };
};
for (const name of ["figures.js", "app.js"]) require(path.join(process.argv[1], name));
globalThis.frontDoorReady.then(() => process.stdout.write(JSON.stringify(
  { texts: elements.map((e) => e.textContent), collected: collected.textContent, asked, warnings })));
"""


def release(tag: str, published_at: str, **more: str) -> dict:
    return {"tag": tag, "published_at": published_at, **more}


def releases(*entries: dict, checked_at: str = "2026-12-27T06:40:11Z") -> str:
    return json.dumps({"checked_at": checked_at, "releases": list(entries)})


def probe(*runs: tuple[str, str], checked_at: str = "2026-12-27T06:41:16Z") -> str:
    return json.dumps({"checked_at": checked_at, "runs": [{"at": at, "outcome": outcome} for at, outcome in runs]})


def fill(places: list[dict], files: dict[str, str], now: str = NOW) -> dict:
    """What the page shows for *places* (each a data-repo, and data-probe or not) when the history holds *files*."""
    given = {"places": places, "files": {HISTORY + name: text for name, text in files.items()}, "now": now}
    done = subprocess.run(["node", "-e", HARNESS, str(PAGE)], input=json.dumps(given), capture_output=True, text=True,
                          check=True)
    return json.loads(done.stdout)


ONE = release("2026.12.18", "2026-12-18T14:39:28Z")


class Figures(unittest.TestCase):
    """The text of an entry, from made-up data."""

    def line(self, released: str, probed: str | None = None, now: str = NOW) -> str:
        place = {"repo": "o/app"} | ({} if probed is None else {"probe": ""})
        files = {"o/app/releases.json": released} | ({} if probed is None else {"o/app/probe.json": probed})
        return fill([place], files, now)["texts"][0]

    def test_an_entry_shows_its_latest_release_and_that_it_has_no_daily_check(self):
        self.assertEqual(self.line(releases(ONE)),
                         "Latest release 2026.12.18, 18 December 2026 · Daily check: not measured")

    def test_of_several_releases_the_one_published_last_is_shown(self):
        several = releases(release("edu-2026.12.16", "2026-12-16T11:28:16Z", artifact="education"),
                           release("2026.12.25", "2026-12-25T14:59:35Z", artifact="finance"),
                           release("2026.12.20", "2026-12-20T09:00:00Z", artifact="other"))
        self.assertIn("Latest release 2026.12.25, 25 December 2026", self.line(several))

    def test_a_repository_without_a_release_says_so(self):
        self.assertEqual(self.line(releases()), "No release yet · Daily check: not measured")

    def test_the_newest_check_says_up_or_problem_found_with_its_day(self):
        up = probe(("2026-12-26T07:08:06Z", "ok"), ("2026-12-25T07:00:00Z", "incident"))
        self.assertTrue(self.line(releases(ONE), up).endswith(" · Up on 26 December 2026"))
        down = probe(("2026-12-25T07:00:00Z", "ok"), ("2026-12-26T07:08:06Z", "incident"))
        self.assertTrue(self.line(releases(ONE), down).endswith(" · Problem found on 26 December 2026"))

    def test_a_check_more_than_three_days_old_is_out_of_date_and_neither_up_nor_down(self):
        for outcome in ("ok", "incident"):
            checked = probe(("2026-12-24T12:00:00Z", outcome))
            self.assertNotIn("out of date", self.line(releases(ONE), checked, "2026-12-27T12:00:00Z"))
            self.assertTrue(self.line(releases(ONE), checked, "2026-12-27T12:00:01Z").endswith(
                " · Last checked on 24 December 2026, out of date"))

    def test_an_app_that_is_checked_but_has_no_result_yet_reads_not_measured(self):
        self.assertTrue(self.line(releases(ONE), probe()).endswith(" · Daily check: not measured"))

    def test_days_are_utc(self):
        late = releases(release("1", "2026-12-18T23:59:59Z"))
        self.assertIn("18 December 2026", self.line(late))


class Page(unittest.TestCase):
    """What the page asks for and shows as a whole."""

    def test_a_file_that_does_not_load_or_is_not_as_expected_affects_only_its_own_entries(self):
        good = {"o/good/releases.json": releases(ONE)}
        for bad in ({}, {"o/bad/releases.json": "unreachable"}, {"o/bad/releases.json": "<html>"},
                    {"o/bad/releases.json": "null"}, {"o/bad/releases.json": json.dumps({"releases": []})},
                    {"o/bad/releases.json": releases(release("1", "yesterday"))},
                    {"o/bad/releases.json": releases({"published_at": "2026-12-18T14:39:28Z"})}):
            shown = fill([{"repo": "o/bad"}, {"repo": "o/good"}], good | bad)
            self.assertEqual(shown["texts"][0], "Figures not available", bad)
            self.assertIn("Latest release 2026.12.18", shown["texts"][1], bad)
            self.assertEqual(len(shown["warnings"]), 1, bad)

    def test_a_check_that_does_not_load_or_has_an_unknown_outcome_makes_the_entry_unavailable(self):
        for bad in ({}, {"o/app/probe.json": probe(("2026-12-26T07:08:06Z", "maybe"))},
                    {"o/app/probe.json": probe(("soon", "ok"))}):
            shown = fill([{"repo": "o/app", "probe": ""}], {"o/app/releases.json": releases(ONE)} | bad)
            self.assertEqual(shown["texts"], ["Figures not available"], bad)

    def test_a_file_two_entries_need_is_asked_for_once(self):
        shown = fill([{"repo": "o/app", "probe": ""}, {"repo": "o/app"}],
                     {"o/app/releases.json": releases(ONE), "o/app/probe.json": probe(("2026-12-26T07:08:06Z", "ok"))})
        self.assertCountEqual(shown["asked"], [HISTORY + "o/app/releases.json", HISTORY + "o/app/probe.json"])
        self.assertIn("Up on", shown["texts"][0])
        self.assertIn("not measured", shown["texts"][1])

    def test_the_figures_date_is_the_oldest_collection_among_the_files_read(self):
        shown = fill([{"repo": "o/a"}, {"repo": "o/b"}, {"repo": "o/gone"}],
                     {"o/a/releases.json": releases(ONE),
                      "o/b/releases.json": releases(ONE, checked_at="2026-12-25T06:40:11Z")})
        self.assertEqual(shown["collected"], "Figures collected on 25 December 2026.")

    def test_no_date_is_shown_when_no_file_was_read(self):
        self.assertEqual(fill([{"repo": "o/gone"}], {})["collected"], "")

    def test_text_from_the_data_is_put_in_as_text(self):
        shown = fill([{"repo": "o/app"}], {"o/app/releases.json": releases(release("<b>1</b>", "2026-12-18T14:39:28Z"))})
        self.assertIn("Latest release <b>1</b>, ", shown["texts"][0])  # textContent: shown as typed, never as HTML
        for script in ("figures.js", "app.js"):
            self.assertNotRegex((PAGE / script).read_text(encoding="utf-8"),
                                r"innerHTML|outerHTML|insertAdjacentHTML|document\.write")


class Entries(HTMLParser):
    """The entries of index.html, read without running anything."""

    def __init__(self) -> None:
        super().__init__()
        self.entries: list[dict] = []
        self.sources: list[str] = []  # what the page loads
        self.policy = ""
        self.inline = False
        self._field: str | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        given = dict(attrs)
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

    def test_the_entries_are_the_six_apps_and_sites_with_the_glossary_first(self):
        self.assertEqual([(e["name"], e["url"], e["access"], e["repo"]) for e in self.page.entries], [
            ("Business glossary", "https://glossary.jrmuller.nl/", "open", "jan-ru/businessglossary"),
            ("Valuation multiples", "https://my-svelte-app-alpha.vercel.app/", "open", "jan-ru/my-svelte-app"),
            ("Valuation multiples: API reference", "https://my-svelte-app-docs.pages.dev/", "open",
             "jan-ru/my-svelte-app"),
            ("finance-tools", "https://finance-docs.jrmuller.nl/", "login", "jan-ru/finance-tools"),
            ("cap-tools", "https://cap-docs.jrmuller.nl/", "login", "jan-ru/cap-tools"),
            ("control-tower", "https://control-docs.jrmuller.nl/", "login", "jan-ru/control-tower")])

    def test_every_entry_says_what_it_is_for(self):
        for entry in self.page.entries:
            self.assertRegex(entry["purpose"], r"^[A-Z].+\.$", entry["name"])

    def test_every_repository_is_a_source_and_the_ones_with_a_daily_check_are_those_that_probe(self):
        sources = {s["repo"]: s for s in tomllib.loads((ROOT / "sources.toml").read_text(encoding="utf-8"))["source"]}
        self.assertLessEqual({e["repo"] for e in self.page.entries}, set(sources))
        self.assertEqual({e["repo"] for e in self.page.entries if e["probe"]},
                         {repo for repo, source in sources.items() if source.get("probe")})

    def test_the_policy_allows_the_pages_own_files_and_the_history_branchs_host_only(self):
        rules = dict(rule.split(maxsplit=1) for rule in self.page.policy.split("; "))
        self.assertEqual(rules, {"default-src": "'none'", "script-src": "'self'", "style-src": "'self'",
                                 "img-src": "data:", "connect-src": "https://raw.githubusercontent.com",
                                 "base-uri": "'none'", "form-action": "'none'"})
        self.assertFalse(self.page.inline)  # the policy would block it
        self.assertTrue(HISTORY.startswith(rules["connect-src"] + "/"))

    def test_the_directory_holds_the_page_and_the_files_it_loads_and_nothing_more(self):
        self.assertEqual({path.name for path in PAGE.iterdir()}, FILES)
        self.assertEqual({"index.html", *self.page.sources}, FILES)


if __name__ == "__main__":
    unittest.main()
```

`re` is imported for Task 2; leave it out until then if a linter objects. Check that `sources.toml`'s table is named `source`; if it has another name, use that one in the test.

- [ ] **Step 2: Run them and see them fail.** Run `python3 -m unittest test_front_door` in `scripts/`. Expected: errors, because `front-door/` does not exist.

- [ ] **Step 3: Write `front-door/figures.js`:**

```js
// The front door's figures as text (docs/adr/0048-one-front-door.md). No DOM and no network, so Node can test it.
// A file that is not as expected throws; app.js then says that the entry's figures are not available.
"use strict";
(() => {
  const HISTORY = "https://raw.githubusercontent.com/jan-ru/control-tower/history";
  const OUT_OF_DATE_MS = 3 * 24 * 60 * 60 * 1000;
  const UNAVAILABLE = "Figures not available";
  const DAY = new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "long", year: "numeric", timeZone: "UTC" });

  const time = (text) => {
    const at = typeof text === "string" ? Date.parse(text) : NaN;
    if (Number.isNaN(at)) throw new Error(`not a time: ${text}`);
    return at;
  };
  const day = (text) => DAY.format(time(text));
  const newest = (entries, key) => entries.reduce((a, b) => (time(b[key]) > time(a[key]) ? b : a));

  const releaseText = ({ releases }) => {
    if (releases.length === 0) return "No release yet";
    const { tag, published_at: published } = newest(releases, "published_at");
    if (typeof tag !== "string" || tag === "") throw new Error("a release without a tag");
    return `Latest release ${tag}, ${day(published)}`;
  };

  // The collector runs once a day, so a result is a day's, never "now".
  const checkText = (probe, now) => {
    if (probe === undefined || probe.runs.length === 0) return "Daily check: not measured";
    const { at, outcome } = newest(probe.runs, "at");
    if (now - time(at) > OUT_OF_DATE_MS) return `Last checked on ${day(at)}, out of date`;
    if (outcome === "ok") return `Up on ${day(at)}`;
    if (outcome === "incident") return `Problem found on ${day(at)}`;
    throw new Error(`an unknown outcome: ${outcome}`);
  };

  globalThis.frontDoor = {
    UNAVAILABLE,
    releasesUrl: (repo) => `${HISTORY}/${repo}/releases.json`,
    probeUrl: (repo) => `${HISTORY}/${repo}/probe.json`,
    /** An entry's line. `probe` is undefined for an app without a daily check. */
    figuresText: (releases, probe, now) => `${releaseText(releases)} · ${checkText(probe, now)}`,
    /** The oldest collection among the files read, so no figure is older than the page says. */
    collectedText: (files) =>
      files.length === 0
        ? ""
        : `Figures collected on ${day(files.reduce((a, b) => (time(b.checked_at) < time(a.checked_at) ? b : a)).checked_at)}.`,
  };
})();
```

A file whose `checked_at` is missing or no time must count as "not as expected" for its own entry only: `app.js` validates it when it reads the file (Step 4), so `collectedText` never throws.

`newest` with one entry never looks at its time, so a single release with a bad time must still throw: `day(published)` does that. A single run's bad time throws in `time(at)`.

- [ ] **Step 4: Write `front-door/app.js`:**

```js
// Fills the front door's figures in, from the files the collector keeps on the history branch (ADR-0048). The links are
// in the HTML and work without this.
"use strict";
(() => {
  const { UNAVAILABLE, releasesUrl, probeUrl, figuresText, collectedText } = globalThis.frontDoor;

  const reads = new Map(); // two entries can need the same file
  const read = (url) => {
    if (!reads.has(url)) reads.set(url, load(url));
    return reads.get(url);
  };
  const load = async (url) => {
    const options = { credentials: "omit", referrerPolicy: "no-referrer", signal: AbortSignal.timeout(10_000) };
    const answer = await fetch(url, options);
    if (!answer.ok) throw new Error(`${url} answered ${answer.status}`);
    const file = await answer.json();
    collectedText([file]); // throws when the file does not say when it was collected
    return file;
  };

  /** Puts an entry's figures in its place, and gives the files they came from. */
  const fill = async (place, now) => {
    const { repo, probe } = place.dataset;
    try {
      const files = await Promise.all([
        read(releasesUrl(repo)),
        ...(probe === undefined ? [] : [read(probeUrl(repo))]),
      ]);
      place.textContent = figuresText(files[0], files[1], now);
      return files;
    } catch (error) {
      console.warn(`${repo}: ${error.message}`);
      place.textContent = UNAVAILABLE;
      return [];
    }
  };

  const main = async () => {
    const places = [...document.querySelectorAll("[data-repo]")];
    const files = await Promise.all(places.map((place) => fill(place, Date.now())));
    document.getElementById("collected").textContent = collectedText(files.flat());
  };
  globalThis.frontDoorReady = main();
})();
```

- [ ] **Step 5: Write `front-door/index.html`:** a complete document, `lang="en"`, with `charset`, `viewport`, a `description`, the title `Jan-Ru Muller: apps and documentation`, `<link rel="icon" href="data:,">`, the stylesheet, and this policy in one `<meta http-equiv="Content-Security-Policy">`:
`default-src 'none'; script-src 'self'; style-src 'self'; img-src data:; connect-src https://raw.githubusercontent.com; base-uri 'none'; form-action 'none'`

The body is one `<main>`: an `<h1>` with the title's text, then `<h2>Apps</h2>` and `<h2>Documentation</h2>`, each followed by a `<ul>`. Every entry has this form (`data-probe` only on the Valuation multiples app):

```html
<li>
  <h3><a href="https://my-svelte-app-alpha.vercel.app/">Valuation multiples</a></h3>
  <span class="access">open</span>
  <p class="purpose">Compares valuation multiples between industries.</p>
  <p class="figures" data-repo="jan-ru/my-svelte-app" data-probe></p>
</li>
```

Names, addresses, access and order are in the test `test_the_entries_are_the_six_apps_and_sites_with_the_glossary_first`. The purposes:

| Entry | Purpose |
|---|---|
| Business glossary | Terms for an enterprise software project, and how they relate. |
| Valuation multiples | Compares valuation multiples between industries. |
| Valuation multiples: API reference | The functions behind Valuation multiples, for developers. |
| finance-tools | How the finance and education tools work. |
| cap-tools | How the SAP CAP and UI5 tools work. |
| control-tower | How the system is run: its policies, procedures and decisions. |

`<p id="collected"></p>` closes `<main>`. The two scripts come last in the body, `figures.js` before `app.js`.

- [ ] **Step 6: Write `front-door/front-door.css`:** the system's fonts; colours as custom properties, the ones in `browser/index.html`'s `:root`, with its dark set under `prefers-color-scheme: dark` and `color-scheme: light dark`. One column, at most 44rem wide, centred, with padding. Lists without bullets; each `li` a card with a 1px border and rounded corners, the name and the access label on one line (the label at the right, a small outlined pill), purpose and figures below, figures smaller and muted. Reserve one line's height for `.figures` and `#collected`, so filling them in does not move the page. A visible `:focus-visible` outline. No horizontal scrolling at 320px width. No `@import`, `url(` or animation.

- [ ] **Step 7: Run the tests until they pass**, then the whole suite: `python3 -m unittest discover -s scripts`. `python3 scripts/features.py` still reports `front-door/` and the test as orphans: Task 2 registers them.

- [ ] **Step 8: Commit** as `feat: the front door's page (#218)`.

---

### Task 2: The release, the spec and the registry

**Files:**
- Modify: `.github/workflows/metrics.yml` (header comment, step `release-assets`), `scripts/test_self_metrics.py` (the release test), `scripts/test_front_door.py`, `features.toml`, `docs/specs/self-metrics.md` (lines 73 to 77 and the statement at line 128), `README.md` (the table at line 64, the commands at line 95, Releasing at lines 113 and 114), `CHANGELOG.md`
- Create: `docs/specs/front-door.md`

**Interfaces:**
- Consumes: `front-door/` with its four files, and the test names of Task 1.
- Produces: `front-door.tar.gz` among a release's files, with `index.html` at its root, which jan-ru/infra will unpack.

- [ ] **Step 1: Write the failing test** in `scripts/test_front_door.py` (add `import os`, `import tarfile`, `import tempfile`):

```python
class Release(unittest.TestCase):
    """What a release carries, for infra to publish."""

    def test_a_release_packs_the_four_files_at_the_root_of_the_archive(self):
        workflow = (ROOT / ".github" / "workflows" / "metrics.yml").read_text(encoding="utf-8")
        command = re.search(r"^ *(tar .*front-door\.tar\.gz.*)$", workflow, re.MULTILINE)
        self.assertIsNotNone(command)
        with tempfile.TemporaryDirectory() as temp:
            (Path(temp) / "release-assets").mkdir()
            env = os.environ | {"RUNNER_TEMP": temp, "COPYFILE_DISABLE": "1"}  # macOS tar adds files of its own otherwise
            subprocess.run(["bash", "-c", command.group(1)], cwd=ROOT, env=env, check=True)
            with tarfile.open(Path(temp) / "release-assets" / "front-door.tar.gz") as archive:
                names = {Path(member.name).as_posix() for member in archive.getmembers() if member.isfile()}
        self.assertEqual(names, FILES)
```

In `test_self_metrics.py`'s release test, also assert that the step `release-assets` contains `front-door.tar.gz`.

- [ ] **Step 2: Run both and see them fail** because the workflow has no such command.

- [ ] **Step 3: Add the command** to the step `release-assets`, after its `mkdir`:

```yaml
          tar -czf "$RUNNER_TEMP/release-assets/front-door.tar.gz" -C front-door . # jan-ru/infra publishes it (ADR-0048)
```

In the header comment, name the front door's page among what a release carries, and correct "the four" to "the five".

- [ ] **Step 4: Write `docs/specs/front-door.md`** in the form of `docs/specs/docs-site.md`: date 2026-12-27; status "built for each release; jan-ru/infra does not publish it yet"; decision record ADR-0048; code; goal; the table of entries (name, address, access, repository, daily check); how to see it locally (`python3 -m http.server -d front-door`); how to add or move an app (change the entry in `index.html` and the test's list, release control-tower, deploy with infra); behaviour, one present-tense statement for each test in `test_front_door.py`, each followed by its citation on the next line as in `docs/specs/browser.md`; out of scope (ADR-0048's "Not decided here"). Every test is cited once.

- [ ] **Step 5: Register the feature** in `features.toml`, after `docs-site`:

```toml
[[feature]]
id = "front-door"
name = "One public page that links to every app and site"   # #218
spec = "docs/specs/front-door.md"
adrs = ["docs/adr/0048-one-front-door.md", "docs/adr/0021-static-browser.md"]
code = ["front-door/**", "scripts/test_front_door.py", ".github/workflows/metrics.yml"]
```

- [ ] **Step 6: Update the documents.** `README.md`: a row for `front-door/` after the `browser/` row, a line to serve it beside the browser's, and the release now has five files, one of them `front-door.tar.gz`. `docs/specs/self-metrics.md`: the same five files, and the statement of the release test. `CHANGELOG.md`, under Unreleased, an `### Added` section before `### Changed`: the front door, that a release now carries it, and that infra does not publish it yet.

- [ ] **Step 7: Check everything:** `python3 -m unittest discover -s scripts`, `scripts/validate.sh`, `python3 scripts/features.py`, and `python3 scripts/docs_site.py stage <a new temporary folder>`. All pass, with no orphan file and no untested statement.

- [ ] **Step 8: Commit** as `feat: a release carries the front door (#218)`.
