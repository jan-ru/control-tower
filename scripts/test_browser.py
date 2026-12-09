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
from test_ct import (A_FIRST, A_GONE, A_SECOND, A_WHOLE, CHANGED, DECIDED, ERRORED, INDEX, REORDERED, SMALL, T_CASE,
                     T_FREE, T_PARSE)

BROWSER = Path(__file__).resolve().parent.parent / "browser"

#: Loads the page's scripts as Node would see them in a browser, then answers each call in stdin's JSON.
HARNESS = """
const fs = require("fs");
const path = require("path");
for (const name of ["ct.js", "render.js"]) require(path.join(process.argv[1], name));
const { ct, ctRender } = globalThis;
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


if __name__ == "__main__":
    unittest.main()
