"""Tests for the static browser (browser/, docs/adr/0021-static-browser.md): its views against ct.py's, and its HTML.

The browser's JavaScript runs in Node, which CI's runner has; no DOM, no network.
python3 -m unittest discover -s scripts
"""

import json
import re
import shutil
import subprocess
import unittest
import urllib.parse
from pathlib import Path

import ct
from test_ct import (A_FIRST, A_GONE, A_NEW, A_SECOND, A_WHOLE, CHANGED, DECIDED, ERRORED, FIRST_CUT, INDEX, REORDERED,
                     SMALL, T_CASE, T_FREE, T_PARSE, decision)

BROWSER = Path(__file__).resolve().parent.parent / "browser"

#: Loads the page's scripts as Node would see them in a browser, then answers each call in stdin's JSON.
HARNESS = """
const fs = require("fs");
const path = require("path");
for (const name of ["ct.js", "history.js", "render.js"]) require(path.join(process.argv[1], name));
const { ct, ctHistory, ctRender } = globalThis;
const { index, calls } = JSON.parse(fs.readFileSync(0, "utf8"));
const answer = ([what, ...args]) => {
  try {
    switch (what) {
      case "show": return ct.showView(index, ct.resolve(index, args[0]), args[1]);
      case "repos": return ct.reposView(index);
      case "features": return ct.featuresView(index, args[0], args[1]);
      case "gaps": return ct.gapsView(index, args[0]);
      case "find": return ct.findView(index, args[0], args[1], args[2]);
      case "adrs": return ct.adrsView(index, args[0], args[1]);
      case "changes": return ct.changesView(args[0], args[1], args[2]);
      case "chooseBase": return ctHistory.chooseBase(args[0], args[1]);
      case "versionOf": return ctHistory.versionOf(args[0], args[1]);
      case "urls": return { commits: ctHistory.COMMITS_URL, index: ctHistory.indexAt(args[0]),
        commit: ctHistory.commitUrl(args[0]) };
      case "changesPage": return ctRender.changesPage(args[0], args[1], ctRender.parseRoute(args[2]), args[3]);
      case "changesNote": return ctRender.changesNote(args[0], args[1]);
      case "sinceVisit": return ctRender.sinceVisit(...args);
      case "page": return ctRender.page(index, ctRender.parseRoute(args[0]));
      case "statement": return ct.statementText(args[0]);
      case "href": return ctRender.href(...args);
      case "route": { const r = ctRender.parseRoute(args[0]); return { ...r, params: Object.fromEntries(r.params) }; }
    }
  } catch (error) {
    if (error instanceof ct.NotFound) return { error: error.message, candidates: error.candidates };
    throw error;
  }
};
process.stdout.write(JSON.stringify(calls.map(answer)));
"""

#: Every flag of `ct show`, as ct.py names it and as ct.js does.
FLAGS = [{}, {"specs": True}, {"with_tests": True}, {"uncited": True}, {"modules": True, "limit": 1},
         {"specs": True, "with_tests": True, "modules": True, "limit": 0}]
JS_FLAG = {"specs": "specs", "with_tests": "withTests", "modules": "modules", "uncited": "uncited", "limit": "limit"}

REFS = ["jan-ru/demo", "jan-ru/other", "other", "jan-ru/demo/", "jan-ru/demo/pkgs/a", "jan-ru/demo/alpha",
        "jan-ru/demo/pkgs/b", "jan-ru/demo/pkgs/a/src/parse.py", "jan-ru/demo/docs/parser.md", "jan-ru/demo/web/src",
        "jan-ru/demo#parser", "jan-ru/demo#writer", "jan-ru/demo#everything", "jan-ru/demo#web",
        f"jan-ru/demo/{T_PARSE}", f"jan-ru/demo/{T_CASE}", f"jan-ru/demo/{T_FREE}",
        "jan-ru/demo/pkgs/a/tests/test_parse.py", "jan-ru/demo/pkgs/a/tests/test_parse.py::TestParse",
        "jan-ru/demo/web/src/app.test.ts::app",
        f"jan-ru/demo/{A_FIRST}", f"jan-ru/demo/{A_SECOND}", f"jan-ru/demo/{A_WHOLE}",
        # references that match nothing, each with its near matches
        "demo", "nowhere", "jan-ru/demo#pars", "jan-ru/demo/pkgs/c", "jan-ru/demo/pkgs/a/tests/test_parse.py::TestNone",
        f"jan-ru/demo/{A_GONE}"]


def node(index: dict, calls: list) -> list:
    """The browser's answers to *calls*, run in Node over *index*."""
    done = subprocess.run(["node", "-e", HARNESS, str(BROWSER)], input=json.dumps({"index": index, "calls": calls}),
                          capture_output=True, text=True, check=False, timeout=60)
    if done.returncode:
        raise AssertionError(f"node failed: {done.stderr}")
    return json.loads(done.stdout)


def at(ref: str) -> str:
    """The hash of `#/show/<ref>`, the reference encoded whole as render.js's href encodes it."""
    return "#/show/" + urllib.parse.quote(ref, safe="")


def python(call) -> dict:
    """ct.py's answer to one call, a NotFound as the error that `ct --json` prints."""
    try:
        return call()
    except ct.NotFound as missing:
        return {"error": str(missing), "candidates": missing.candidates}


def commit(sha: str, date: str) -> dict:
    """One entry of GitHub's list of commits, as much of it as the browser reads."""
    return {"sha": sha, "commit": {"committer": {"date": date}}}


SHA_C, SHA_B, SHA_A, SHA_9, SHA_8 = "c" * 40, "b" * 40, "a" * 40, "9" * 40, "8" * 40
#: The commits that changed index.json on `history`, newest first, as GitHub's API lists them.
COMMITS = [commit(SHA_C, "2026-12-09T09:50:30Z"), commit(SHA_B, "2026-12-09T06:52:00Z"),
           commit(SHA_A, "2026-12-08T06:31:00Z"), commit(SHA_9, "2026-12-07T06:31:00Z"),
           commit(SHA_8, "2026-12-06T06:31:00Z")]
#: The generated_at of the index commit c holds: a run generates the index, then commits it.
SHOWN = "2026-12-09T09:50:05Z"


def version(sha: str) -> dict:
    """A version as history.js gives it: its commit and the date of that commit."""
    return {"sha": sha, "date": next(c["commit"]["committer"]["date"] for c in COMMITS if c["sha"] == sha)}


#: How app.js describes the versions it compares: the earlier one chosen for a reason, and the one shown.
META = {"base": {"sha": SHA_B, "reason": "last-seen"}, "current": SHA_C}


@unittest.skipUnless(shutil.which("node"), "the browser's tests run its JavaScript in Node")
class Views(unittest.TestCase):
    def assert_same(self, index: dict, calls: list[tuple]) -> None:
        """ct.js answers each call as ct.py does, compared as JSON."""
        js = node(index, [c[0] for c in calls])
        for (call, expected), got in zip(calls, js, strict=True):
            with self.subTest(call=call):
                self.assertEqual(got, json.loads(json.dumps(python(expected))))

    def test_changes_answers_as_ct_does_for_every_pair_of_indexes(self):
        pairs = [(INDEX, DECIDED), (SMALL, DECIDED), (DECIDED, DECIDED), (DECIDED, INDEX), (DECIDED, REORDERED),
                 (DECIDED, CHANGED), (CHANGED, DECIDED), (INDEX, CHANGED), (DECIDED, ERRORED), (ERRORED, DECIDED)]
        calls = [(["changes", old, new, repo], lambda o=old, n=new, r=repo: ct.changes_view(o, n, r))
                 for old, new in pairs
                 for repo in (None, "jan-ru/demo", "someone/demo", "new", "demo", "nowhere")]
        self.assert_same(INDEX, calls)

    def test_show_answers_as_ct_does_for_every_reference_and_flag_from_either_index_version(self):
        for index in (INDEX, SMALL, DECIDED):
            calls = [(["show", ref, {JS_FLAG[k]: v for k, v in flags.items()}],
                      lambda ref=ref, flags=flags, index=index: ct.show_view(index, ct.resolve(index, ref), **flags))
                     for ref in REFS for flags in FLAGS]
            self.assert_same(index, calls)

    def test_adrs_answers_as_ct_does_from_an_index_with_decision_records_or_without(self):
        for index in (INDEX, DECIDED):
            calls = [(["adrs", repo, {"status": status, "unnamed": unnamed}],
                      lambda r=repo, s=status, u=unnamed, i=index: ct.adrs_view(i, r, status=s, unnamed=u))
                     for repo in (None, "jan-ru/demo", "demo") for status in (None, "superseded")
                     for unnamed in (False, True)]
            self.assert_same(index, calls)

    def test_repos_features_gaps_and_find_answer_as_ct_does(self):
        calls = [(["repos"], lambda: ct.repos_view(INDEX)),
                 (["gaps", None], lambda: ct.gaps_view(INDEX, None)),
                 (["gaps", "jan-ru/demo"], lambda: ct.gaps_view(INDEX, "jan-ru/demo")),
                 (["gaps", "demo"], lambda: ct.gaps_view(INDEX, "demo")),
                 (["features", None, {}], lambda: ct.features_view(INDEX, None)),
                 (["features", "jan-ru/demo", {"withoutSpec": True}],
                  lambda: ct.features_view(INDEX, "jan-ru/demo", without_spec=True)),
                 (["features", None, {"withSpec": True}], lambda: ct.features_view(INDEX, None, with_spec=True))]
        calls += [(["find", text, repo, {"limit": limit}], lambda t=text, r=repo, n=limit: ct.find_view(INDEX, t, r,
                                                                                                         limit=n))
                  for text in ("PARSE", "renders", "nothing at all", "write") for repo in (None, "jan-ru/demo")
                  for limit in (100, 1)]
        self.assert_same(INDEX, calls)

    def test_a_statement_reads_without_its_citations_and_the_commas_between_them(self):
        two = {"text": "Both are refused. `a::x`, `a::y`", "tests": ["a::x", "a::y"]}
        statements = [two, *(st for s in INDEX["repos"]["jan-ru/demo"]["specs"] for st in s["statements"])]
        self.assert_same(INDEX, [(["statement", st], lambda st=st: ct.statement_text(st)) for st in statements])
        self.assertEqual(ct.statement_text(two), "Both are refused.")


@unittest.skipUnless(shutil.which("node"), "the browser's tests run its JavaScript in Node")
class History(unittest.TestCase):
    def test_since_takes_a_commit_or_the_last_version_on_or_before_a_date(self):
        got = node(INDEX, [["chooseBase", COMMITS, {"since": since, "generatedAt": SHOWN}]
                           for since in ("BBBB", "2026-12-08", "2026-12-09", "2026-12-05", "1234", "last week")])
        self.assertEqual(got[0], {"reason": "since", **version(SHA_B)})   # a commit by its first digits, any case
        self.assertEqual(got[1], {"reason": "since", **version(SHA_A)})   # the day itself counts
        self.assertEqual(got[2]["sha"], SHA_C)
        self.assertEqual(got[3], {"error": "No version of the index on or before 2026-12-05."})
        self.assertEqual(got[4], {"error": "No version of the index at commit 1234."})
        self.assertEqual(got[5], {"error": '?since= takes a commit or a date (YYYY-MM-DD), not "last week".'})

    def test_without_since_the_version_last_shown_else_up_to_three_earlier_ones_newest_first(self):
        got = node(INDEX, [["chooseBase", COMMITS, {"lastSeen": "2026-12-08T06:30:00Z", "generatedAt": SHOWN}],
                           ["chooseBase", COMMITS, {"lastSeen": SHOWN, "generatedAt": SHOWN}],
                           ["chooseBase", COMMITS, {"generatedAt": SHOWN}],
                           ["chooseBase", COMMITS, {"generatedAt": "2026-12-07T06:30:00Z"}],
                           ["chooseBase", COMMITS, {"generatedAt": "2026-12-06T06:30:00Z"}],
                           ["chooseBase", COMMITS, {"lastSeen": "2026-12-09T09:50:20Z", "generatedAt": SHOWN}]])
        self.assertEqual(got[0], {"reason": "last-seen", **version(SHA_A)})
        three = {"reason": "search", "candidates": [version(SHA_B), version(SHA_A), version(SHA_9)]}
        self.assertEqual(got[1], three)   # the version last shown is this one: look back instead
        self.assertEqual(got[2], three)
        self.assertEqual(got[3], {"reason": "search", "candidates": [version(SHA_8)]})
        self.assertEqual(got[4], {"error": "There is no earlier version of the index to compare with."})
        self.assertEqual(got[5], three)   # a stale copy is shown: the version last seen is newer than it

    def test_an_index_is_the_oldest_version_committed_at_or_after_it_was_generated(self):
        full = [commit(f"{n:040x}", f"2026-11-01T{n // 60:02d}:{n % 60:02d}:00Z") for n in range(99, -1, -1)]
        got = node(INDEX, [["versionOf", COMMITS, SHOWN], ["versionOf", COMMITS, "2026-12-09T06:51:05Z"],
                           ["versionOf", COMMITS, "2026-12-10T00:00:00Z"],
                           ["versionOf", full, "2026-10-31T00:00:00Z"],
                           ["versionOf", full[:99], "2026-10-31T00:00:00Z"]])
        self.assertEqual(got[0], version(SHA_C))
        self.assertEqual(got[1], version(SHA_B))
        self.assertIsNone(got[2])                         # generated after every version listed
        self.assertIsNone(got[3])                         # a full page may not reach back far enough
        self.assertEqual(got[4]["sha"], f"{1:040x}")      # a shorter list is all there is

    def test_without_github_s_list_or_the_history_branch_only_since_can_name_the_earlier_version(self):
        got = node(INDEX, [["chooseBase", None, {"generatedAt": SHOWN}],
                           ["chooseBase", None, {"since": SHA_B.upper(), "generatedAt": SHOWN}],
                           ["chooseBase", None, {"since": "bbbb", "generatedAt": SHOWN}],
                           ["chooseBase", COMMITS, {"generatedAt": SHOWN, "fromHistory": False}],
                           ["chooseBase", COMMITS, {"since": "2026-12-08", "fromHistory": False}],
                           ["urls", SHA_B]])
        self.assertIn("60 requests an hour", got[0]["error"])
        self.assertIn("#/changes?since=", got[0]["error"])
        self.assertEqual(got[1], {"reason": "since", "sha": SHA_B, "date": None})
        self.assertIn("60 requests an hour", got[2]["error"])
        self.assertIn("not read from the history branch", got[3]["error"])
        self.assertEqual(got[4], {"reason": "since", **version(SHA_A)})
        self.assertEqual(got[5], {
            "commits": "https://api.github.com/repos/jan-ru/control-tower/commits?sha=history&path=index.json"
                       "&per_page=100",
            "index": f"https://raw.githubusercontent.com/jan-ru/control-tower/{SHA_B}/index.json",
            "commit": f"https://github.com/jan-ru/control-tower/commit/{SHA_B}"})


@unittest.skipUnless(shutil.which("node"), "the browser's tests run its JavaScript in Node")
class Page(unittest.TestCase):
    def test_a_route_is_the_location_hash_and_a_reference_survives_it_whole(self):
        ref = "jan-ru/demo#parser"
        got = node(INDEX, [["href", "show", ref, {"uncited": 1}], ["route", "#/show/jan-ru%2Fdemo%23parser?uncited=1"],
                           ["route", ""], ["route", "#/find/a%20b"]])
        self.assertEqual(got[0], "#/show/jan-ru%2Fdemo%23parser?uncited=1")
        self.assertEqual(got[1], {"command": "show", "arg": ref, "params": {"uncited": "1"}})
        self.assertEqual(got[2]["command"], "repos")
        self.assertEqual(got[3]["arg"], "a b")

    def test_each_view_is_a_page_linking_to_what_it_names_and_red_marks_what_is_missing(self):
        repos, unit, feature, gaps = node(INDEX, [["page", "#/"], ["page", "#/show/jan-ru%2Fdemo%2Fpkgs%2Fa"],
                                                  ["page", "#/show/jan-ru%2Fdemo%23writer"], ["page", "#/gaps"]])
        self.assertIn('href="#/show/jan-ru%2Fdemo"', repos)
        self.assertIn("error: HTTP 403", repos)
        self.assertIn('href="#/show/jan-ru%2Fdemo%23parser"', unit)          # a feature at home in the package
        self.assertIn('href="#/show/jan-ru%2Fdemo%2Fdocs%2Fparser.md"', unit)  # its spec
        self.assertIn("Comments are kept.", unit)                            # a statement, without its citation
        self.assertNotIn("`untested`", unit)
        self.assertIn('<span class="gap">untested</span>', unit)
        self.assertIn('<span class="gap">no spec</span>', feature)
        self.assertIn("Features without a spec (2)", gaps)
        self.assertIn("Statements without a test (1)", gaps)

    def test_a_first_cut_is_not_marked_red_and_not_listed_as_a_gap(self):
        gaps, features, everything = node(FIRST_CUT, [["page", "#/gaps"], ["page", "#/features"],
                                                      ["page", "#/show/jan-ru%2Fdemo%23everything"]])
        self.assertIn("Features without a spec (1)", gaps)
        self.assertNotIn("everything", gaps)
        row = re.search(r'<tr class="([^"]*)"><td><a href="#/show/jan-ru%2Fdemo%23everything">.*?</tr>', features)
        self.assertEqual(row.group(1), "")
        self.assertIn('<span class="none">first cut</span>', row.group(0))
        self.assertIn('spec <span class="none">first cut</span>', everything)
        self.assertEqual(node(FIRST_CUT, [["gaps", None]]), [ct.gaps_view(FIRST_CUT, None)])

    def test_tests_and_lists_are_paged_with_links_to_all_and_to_only_the_uncited(self):
        cut, uncited = node(INDEX, [["page", "#/show/jan-ru%2Fdemo?limit=1"], ["page", "#/show/jan-ru%2Fdemo?uncited=1"]])
        self.assertIn("Tests (4)", cut)
        self.assertIn('href="#/show/jan-ru%2Fdemo?limit=0"', cut)
        self.assertIn('href="#/show/jan-ru%2Fdemo?limit=1&#38;uncited=1"', cut)
        self.assertIn("Tests (1)", uncited)
        self.assertIn(T_FREE, uncited)

    def test_a_reference_that_matches_nothing_shows_the_error_and_links_its_near_matches(self):
        feature, repo = node(INDEX, [["page", "#/show/jan-ru%2Fdemo%23pars"], ["page", "#/show/demo"]])
        self.assertIn("no feature &#39;pars&#39; in jan-ru/demo", feature)
        self.assertIn('href="#/show/jan-ru%2Fdemo%23parser"', feature)
        self.assertIn('href="#/show/someone%2Fdemo"', repo)

    def test_a_decision_links_to_its_file_at_the_indexed_commit_its_supersessions_and_the_features_naming_it(self):
        first, second, parser, web, adrs, unnamed, repos, filtered = node(DECIDED, [
            ["page", at(f"jan-ru/demo/{A_FIRST}")], ["page", at(f"jan-ru/demo/{A_SECOND}")],
            ["page", at("jan-ru/demo#parser")], ["page", at("jan-ru/demo#web")], ["page", "#/adrs"],
            ["page", "#/adrs?unnamed=1"], ["page", "#/"], ["page", "#/adrs?status=superseded"]])
        self.assertIn(f'href="https://github.com/jan-ru/demo/blob/0123456789abcdef/{A_FIRST}"', first)
        self.assertIn("Superseded by ADR-0002", first)
        self.assertIn(f'href="{at("jan-ru/demo/" + A_SECOND)}"', first)   # the record that replaced it
        self.assertIn(f'href="{at("jan-ru/demo/" + A_FIRST)}"', second)   # the record it supersedes
        self.assertIn(f'href="{at("jan-ru/demo#parser")}"', second)       # the feature that names it
        self.assertIn("ADR-0002: Parse twice", parser)                    # a feature's records
        self.assertIn(f"{A_GONE} <span", parser)                          # plain text, marked, not a link to an error page
        self.assertIn("(not in the index)", parser)
        self.assertNotIn(at(f"jan-ru/demo/{A_GONE}"), parser)
        self.assertIn("decisions not read", web)
        self.assertIn("no feature", adrs)
        self.assertIn('href="#/show/jan-ru%2Fother"', adrs)                # a repository whose records were not read
        self.assertIn(f'href="https://github.com/jan-ru/demo/blob/0123456789abcdef/{A_WHOLE}"', adrs)
        self.assertNotIn(A_SECOND, unnamed)
        self.assertIn("<h1>Decisions (3)</h1>", adrs)                      # the count follows the heading
        self.assertNotIn("feature (", adrs)
        self.assertIn("<h1>Decisions (1)</h1>", filtered)
        self.assertIn('href="#/adrs?status=superseded"', filtered)         # an active status stays on "all"
        self.assertIn('href="#/adrs?unnamed=1&#38;status=superseded"', filtered)
        self.assertIn('href="#/adrs/jan-ru%2Fdemo"', repos)

    def test_the_decisions_page_sorts_by_a_column_and_filters_by_the_first_word_of_a_status(self):
        pages = ["#/adrs?sort=date", "#/adrs?sort=date&desc=1", "#/adrs?sort=status", "#/adrs?sort=features",
                 "#/adrs?sort=record&desc=1", "#/adrs", "#/adrs?status=accepted&sort=date"]
        by_date, by_date_desc, by_status, by_features, by_record_desc, plain, accepted = node(
            DECIDED, [["page", p] for p in pages])

        def order(html: str) -> list[str]:
            return sorted((A_FIRST, A_SECOND, A_WHOLE), key=lambda path: html.index(f"demo/{path}"))

        def attr(hash_: str) -> str:
            return f'href="{hash_.replace("&", "&#38;")}"'

        self.assertEqual(order(plain), [A_FIRST, A_SECOND, A_WHOLE])          # unsorted: the index's order
        self.assertEqual(order(by_date), [A_FIRST, A_SECOND, A_WHOLE])        # an empty value sorts last
        self.assertEqual(order(by_date_desc), [A_SECOND, A_FIRST, A_WHOLE])   # ... in either direction
        self.assertEqual(order(by_status), [A_SECOND, A_FIRST, A_WHOLE])      # Accepted, Superseded, none
        self.assertEqual(order(by_features), [A_SECOND, A_FIRST, A_WHOLE])    # parser, then the index's order
        self.assertEqual(order(by_record_desc), [A_WHOLE, A_SECOND, A_FIRST])
        self.assertIn(attr("#/adrs?sort=date&desc=1") + ">Date ▲", by_date)   # the sorted column turns around
        self.assertIn(attr("#/adrs?sort=date") + ">Date ▼", by_date_desc)
        self.assertIn(attr("#/adrs?sort=status") + ">Status<", by_date)
        self.assertNotIn("<th></th>", plain)                                  # no column without a header
        self.assertIn('<td class="nowrap">2026-12-02</td>', plain)          # a date does not wrap at its hyphens
        self.assertIn(attr("#/adrs?status=accepted") + ">Accepted (1)<", plain)
        self.assertIn(attr("#/adrs?status=superseded") + ">Superseded (1)<", plain)
        self.assertNotIn(">Accepted (1)</a>", accepted)                       # the active status is not a link
        self.assertIn("<b>Accepted (1)</b>", accepted)
        self.assertIn(attr("#/adrs?status=superseded&sort=date") + ">Superseded (1)<", accepted)  # the sort stays
        self.assertIn(attr("#/adrs?sort=date") + ">any status<", accepted)
        self.assertNotIn(A_FIRST, accepted)

    def test_every_text_from_the_index_is_escaped(self):
        hostile = json.loads(json.dumps(DECIDED))
        entry = hostile["repos"]["jan-ru/demo"]
        entry["features"][0]["name"] = '<img src=x onerror="alert(1)">'
        entry["specs"][0]["statements"][2]["text"] = "<script>alert(2)</script> `untested`"
        entry["adrs"][1]["title"] = '<img src=x onerror="alert(3)">'
        entry["adrs"][1]["status"] = "<script>alert(4)</script>"
        html = "".join(node(hostile, [["page", "#/show/jan-ru%2Fdemo%2Fpkgs%2Fa"], ["page", "#/features"],
                                      ["page", "#/find/alert"], ["page", "#/gaps"], ["page", "#/adrs"],
                                      ["page", at(f"jan-ru/demo/{A_SECOND}")], ["page", at("jan-ru/demo#parser")]]))
        self.assertNotRegex(html, re.compile(r"<(img|script)", re.IGNORECASE))
        self.assertIn("&#60;script&#62;alert(2)&#60;/script&#62;", html)
        self.assertIn("&#60;script&#62;alert(4)&#60;/script&#62;", html)


    def test_the_changes_page_names_both_versions_and_links_what_each_change_names(self):
        html = node(INDEX, [["changesPage", DECIDED, CHANGED, "#/changes", META]])[0]
        self.assertIn(f'version <code>bbbbbbb</code> <a class="gh" href="https://github.com/jan-ru/control-tower/'
                      f'commit/{SHA_B}"', html)
        self.assertIn("generated 2026-12-08T06:30:00Z (the version you last saw)", html)
        self.assertIn("<code>ccccccc</code>", html)
        self.assertIn(": 16 changes.</p>", html)
        self.assertIn('<h2><a href="#/show/jan-ru%2Fdemo">jan-ru/demo</a> <span class="line">changed</span></h2>', html)
        self.assertIn("commit <code>0123456</code> → <code>fedcba9</code>", html)
        self.assertIn(f'added feature <a href="{at("jan-ru/demo#reader")}">reader</a> The reader', html)
        self.assertIn("removed feature everything The everything", html)
        self.assertNotIn(at("jan-ru/demo#everything"), html)                     # not in the shown index
        self.assertIn(f'gained its spec <a href="{at("jan-ru/demo/docs/writer.md")}">', html)
        self.assertIn('lost its spec</span> docs/web.md <a class="gh" '
                      'href="https://github.com/jan-ru/demo/blob/0123456789abcdef/docs/web.md"', html)
        self.assertIn('Blank lines are skipped. <a class="gh" '
                      'href="https://github.com/jan-ru/demo/blob/fedcba9876543210/docs/parser.md#L11"', html)
        self.assertIn('removed statement docs/web.md:3 The app renders. <a class="gh" '
                      'href="https://github.com/jan-ru/demo/blob/0123456789abcdef/docs/web.md#L3"', html)
        self.assertIn(f'now tested <a href="{at("jan-ru/demo/docs/parser.md")}">docs/parser.md:9</a> '
                      "Comments are kept.", html)
        self.assertIn('<span class="gap">now untested</span>', html)
        self.assertNotIn("`untested`", html)
        self.assertIn(f'added decision <a href="{at("jan-ru/demo/" + A_NEW)}">ADR-0004: Parse thrice</a>', html)
        self.assertIn(f'decision <a href="{at("jan-ru/demo/" + A_WHOLE)}">ADR-0003: One repository</a>: '
                      "no status → Accepted", html)
        self.assertIn('removed decision ADR-0001: Parse first <a class="gh" '
                      f'href="https://github.com/jan-ru/demo/blob/0123456789abcdef/{A_FIRST}"', html)
        self.assertNotIn(at(f"jan-ru/demo/{A_FIRST}"), html)
        self.assertIn("<li>statements: 4 → 5</li>", html)
        self.assertIn('<h2><a href="#/show/jan-ru%2Fnew">jan-ru/new</a> <span class="line">added</span></h2>', html)
        self.assertIn('<h2>someone/demo <span class="line">removed</span></h2>', html)
        self.assertNotIn('href="#/show/someone%2Fdemo"', html)
        self.assertIn("<h2>The index's metrics</h2><ul class=\"list\"><li>features: 4 → 5</li>", html)

    def test_a_new_or_removed_spec_folds_its_statements_and_each_repository_counts_its_changes(self):
        newer = json.loads(json.dumps(CHANGED))
        demo = newer["repos"]["jan-ru/demo"]
        demo["specs"] = [spec for spec in demo["specs"] if spec["path"] != "docs/web.md"] + [
            {"path": "docs/reader.md", "features": ["reader"], "statements": [
                {"line": 3, "text": "A file is read. `untested`", "tests": [], "untested": True},
                {"line": 4, "text": "A folder is read. `untested`", "tests": [], "untested": True}]}]
        folded, listed = node(INDEX, [["changesPage", DECIDED, newer, "#/changes", META],
                                      ["changesPage", DECIDED, CHANGED, "#/changes", META]])
        added = (f'<li><details><summary>new spec <a href="{at("jan-ru/demo/docs/reader.md")}">docs/reader.md</a>: '
                 "2 statements added</summary><ul class=\"list\"><li>added statement")
        self.assertIn(added, folded)                                            # a new spec's statements, folded
        self.assertIn("A folder is read.", folded.split(added, 1)[1].split("</details>", 1)[0])
        self.assertIn("<li><details><summary>removed spec docs/web.md: 1 statement removed</summary>", folded)
        self.assertIn("The app renders.", folded.split("removed spec docs/web.md", 1)[1].split("</details>", 1)[0])
        self.assertEqual(folded.count("<details>"), 2)                          # Blank lines... stays a line
        self.assertNotIn("<details>", listed)                                   # a spec on both sides: listed
        self.assertIn('<p class="nav">features: 1 added, 1 removed, 1 gained a spec, 1 lost a spec · statements: '
                      "2 added, 1 removed, 1 now tested, 1 now untested · decisions: 1 added, 1 removed, "
                      "1 changed status · metrics: 2 changed</p>", listed)       # each repository's counts
        one = json.loads(json.dumps(DECIDED))
        one["repos"]["jan-ru/demo"]["adrs"].append(decision(A_NEW, "ADR-0004: Parse thrice", "Proposed"))
        only = node(INDEX, [["changesPage", DECIDED, one, "#/changes", META]])[0]
        self.assertIn('</h2><p class="nav">decisions: 1 added</p>', only)        # kinds with none left out
        self.assertIn('<span class="line">added</span></h2><ul', listed)         # reported alone: nothing to count
        self.assertIn('<span class="line">removed</span></h2><ul', listed)

    def test_an_empty_comparison_and_an_unread_repository_say_so_and_a_repository_narrows_it(self):
        same, down, nowhere, one, unknown, none = node(INDEX, [
            ["changesPage", DECIDED, DECIDED, "#/changes", META], ["changesPage", DECIDED, ERRORED, "#/changes", META],
            ["changesPage", DECIDED, CHANGED, "#/changes/nowhere", META],
            ["changesPage", DECIDED, CHANGED, "#/changes/jan-ru%2Fnew", META],
            ["changesPage", DECIDED, CHANGED, "#/changes", {"base": {"sha": SHA_B, "reason": "search"},
                                                            "current": None}],
            ["changesPage", DECIDED, CHANGED, "#/changes", {"base": {"sha": SHA_B, "reason": "search-none"},
                                                            "current": SHA_C}]])
        only, two = (node(INDEX, [["changesPage", DECIDED, CHANGED, "#/changes",
                                   {"base": {"sha": SHA_B, "reason": "search-none", "tried": tried},
                                    "current": SHA_C}]])[0] for tried in (1, 2))
        self.assertIn(": 0 changes.</p><p class=\"none\">Nothing changed.</p>", same)
        self.assertIn("commit <code>0123456</code> → <code>none</code>", down)
        self.assertIn("not compared, not read in one of the two: features, statements, decisions", down)
        self.assertIn("<h1>Nothing found</h1>", nowhere)
        self.assertIn("no repository &#39;nowhere&#39;", nowhere)
        self.assertIn("<h1>Changes in jan-ru/new</h1>", one)
        self.assertIn(": 1 change.</p>", one)
        self.assertNotIn("fedcba9", one)
        self.assertNotIn("The index's metrics", one)
        self.assertIn("to the index shown, generated 2026-12-09T06:30:00Z", unknown)
        self.assertIn("(the newest earlier version that differs)", unknown)
        self.assertIn("(the oldest of the last 3 earlier versions; none of them differs)", none)
        self.assertIn("(the only earlier version, which does not differ)", only)   # fewer tried: say how many
        self.assertIn("(the oldest of the last 2 earlier versions; none of them differs)", two)

    def test_the_changes_route_waits_for_the_earlier_index_and_the_repositories_page_holds_the_visit_line(self):
        changes, repos, twelve, one, note, hostile, metrics, nothing, both = node(CHANGED, [
            ["page", "#/changes"], ["page", "#/"], ["sinceVisit", 12, SHA_B], ["sinceVisit", 1, SHA_B],
            ["changesNote", "<b>x</b>", "gap"], ["sinceVisit", 2, '"><script>x</script>'],
            ["sinceVisit", 0, SHA_B, 2], ["sinceVisit", 0, SHA_B, 0], ["sinceVisit", 3, SHA_B, 2]])
        self.assertEqual(metrics, f'<a href="#/changes?since={SHA_B}">the index&#39;s metrics changed since your '
                         "last visit</a>")                                        # only the index's metrics moved
        self.assertEqual(nothing, "")
        self.assertIn(">3 changes since your last visit<", both)
        self.assertEqual(changes, '<h1>Changes</h1><p class="none">Loading the earlier version of the index …</p>')
        self.assertIn('<p id="since-visit" class="nav"></p>', repos)
        self.assertEqual(twelve, f'<a href="#/changes?since={SHA_B}">12 changes since your last visit</a>')
        self.assertIn(">1 change since your last visit<", one)
        self.assertEqual(note, '<h1>Changes</h1><p class="gap">&#60;b&#62;x&#60;/b&#62;</p>')
        self.assertNotIn("<script", hostile)
        self.assertNotIn('"><', hostile)
        self.assertIn(">2 changes since your last visit<", hostile)
        html = (BROWSER / "index.html").read_text(encoding="utf-8")
        self.assertIn('<a href="#/changes">Changes</a>', html)
        self.assertLess(html.index('src="ct.js"'), html.index('src="history.js"'))
        self.assertLess(html.index('src="history.js"'), html.index('src="render.js"'))

    def test_every_text_on_the_changes_page_is_escaped(self):
        old, new = json.loads(json.dumps(DECIDED)), json.loads(json.dumps(CHANGED))
        before, after = old["repos"]["jan-ru/demo"], new["repos"]["jan-ru/demo"]
        before["features"][2]["name"] = '<img src=x onerror="alert(1)">'          # everything: removed
        before["adrs"][0]["title"] = "<script>alert(2)</script>"                  # the first record: removed
        after["features"][3]["name"] = "<script>alert(3)</script>"                # reader: added
        after["specs"][0]["statements"][3]["text"] = "<img src=x> `untested`"     # added
        after["adrs"][2] |= {"title": "<script>alert(4)</script>", "status": "<img src=x>"}
        before["metrics"]["<script>m</script>"], after["metrics"]["<script>m</script>"] = 1, "<img src=x>"
        new["metrics"]["features"] = "<script>alert(5)</script>"
        new["repos"]["<img src=x>/r"] = {"checked_at": None, "commit": "<script>"}
        meta = {"base": {"sha": "<script>", "reason": "<img src=x>"}, "current": "<img src=x>"}
        html = node(INDEX, [["changesPage", old, new, "#/changes", meta]])[0]
        self.assertNotRegex(html, re.compile(r"<(img|script)", re.IGNORECASE))
        self.assertIn("&#60;script&#62;alert(2)&#60;/script&#62;", html)
        self.assertIn("&#60;script&#62;alert(5)", html)


if __name__ == "__main__":
    unittest.main()
