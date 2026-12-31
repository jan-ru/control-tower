"""Tests for scripts/ct.py. Standard library only, no network: python3 -m unittest discover -s scripts"""

import io
import json
import os
import tempfile
import time
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

import ct
import index
from test_index import SHA, tarball

T_PARSE = "pkgs/a/tests/test_parse.py::TestParse::test_reads_a_line"
T_CASE = "pkgs/a/tests/test_parse.py::TestParse::test_refuses[empty]"
T_FREE = "pkgs/a/tests/test_parse.py::test_nobody_cites_this"
T_JS = "web/src/app.test.ts::app::renders"


def feature(fid: str, spec: str | None, kind: str, path: str, files: int = 2) -> dict:
    return {"id": fid, "name": f"The {fid}", "spec": spec, "files": files, "home": {"kind": kind, "path": path}}


INDEX = {
    "version": 1,
    "generated_at": "2026-12-08T06:30:00Z",
    "metrics": {"features": 4},
    "repos": {
        "jan-ru/demo": {
            "checked_at": "2026-12-08T06:30:00Z", "branch": "main", "commit": "0123456789abcdef", "registry": True,
            "check_errors": [],
            "workspaces": [{"kind": "uv", "manifest": "pyproject.toml", "members": ["pkgs/a", "pkgs/b"]}],
            "packages": [{"path": "pkgs/a", "name": "alpha", "manifest": "pyproject.toml", "workspace": "uv"},
                         {"path": "pkgs/b", "name": "beta", "manifest": "pyproject.toml", "workspace": "uv"}],
            "modules": [{"path": "pkgs/a/src/parse.py", "package": "pkgs/a", "features": ["parser", "everything"]},
                        {"path": "pkgs/a/src/util.py", "package": "pkgs/a", "features": ["everything"]},
                        {"path": "pkgs/b/src/write.py", "package": "pkgs/b", "features": ["writer", "everything"]},
                        {"path": "web/src/app.ts", "package": None, "features": ["web"]}],
            "features": [feature("parser", "docs/parser.md", "package", "pkgs/a"),
                         feature("writer", None, "module", "pkgs/b/src/write.py", 1),
                         feature("everything", None, "workspace", "pyproject.toml", 3),
                         feature("web", "docs/web.md", "repo", ".")],
            "specs": [{"path": "docs/parser.md", "features": ["parser"], "statements": [
                          {"line": 5, "text": f"A line is read. `{T_PARSE}`", "tests": [T_PARSE], "untested": False},
                          {"line": 7, "text": f"An empty file is refused. `{T_CASE}`", "tests": [T_CASE],
                           "untested": False},
                          {"line": 9, "text": "Comments are kept. `untested`", "tests": [], "untested": True}]},
                      {"path": "docs/web.md", "features": ["web"], "statements": [
                          {"line": 3, "text": f"The app renders. `{T_JS}`", "tests": [T_JS], "untested": False}]}],
            "tests": [{"id": T_FREE, "cited": False},
                      {"id": "pkgs/a/tests/test_parse.py::TestParse::test_refuses", "cited": True},
                      {"id": T_PARSE, "cited": True},
                      {"id": T_JS, "cited": True}],
            "metrics": {"features": 4, "features_without_spec": 2, "statements": 4, "statements_citing_tests": 3,
                        "tests": 4, "tests_cited": 3, "tests_uncited": 1},
        },
        "jan-ru/other": {"checked_at": None, "error": "HTTP 403"},
        "someone/demo": {"checked_at": None, "error": "HTTP 404"},
    },
}

#: The same index with "everything", a whole workspace, marked a first cut (ADR-0024).
FIRST_CUT = json.loads(json.dumps(INDEX))
FIRST_CUT["repos"]["jan-ru/demo"]["features"][2]["first_cut"] = True

#: The same index in version 2's shape: only the uncited tests, by file (ADR-0019).
SMALL = json.loads(json.dumps(INDEX))
del SMALL["repos"]["jan-ru/demo"]["tests"]
SMALL["repos"]["jan-ru/demo"]["uncited_tests"] = {"pkgs/a/tests/test_parse.py": ["test_nobody_cites_this"]}


A_FIRST = "docs/adr/0001-parse-first.md"
A_SECOND = "docs/adr/0002-parse-twice.md"
A_WHOLE = "docs/adr/0003-one-repository.md"
A_GONE = "docs/adr/0009-gone.md"


def decision(path: str, title: str, status: str, date: str = "2026-12-01", supersedes: tuple[str, ...] = (),
             superseded_by: tuple[str, ...] = ()) -> dict:
    return {"path": path, "title": title, "status": status, "date": date, "supersedes": list(supersedes),
            "superseded_by": list(superseded_by)}


#: SMALL with decision records (ADR-0022). parser names one record the index lists and one it does not, writer names
#: none, and everything and web were not read for them; the other two repositories' records were not read either.
DECIDED = json.loads(json.dumps(SMALL))
_DEMO = DECIDED["repos"]["jan-ru/demo"]
_DEMO["adrs"] = [decision(A_FIRST, "ADR-0001: Parse first", "Superseded by ADR-0002", superseded_by=(A_SECOND,)),
                 decision(A_SECOND, "ADR-0002: Parse twice", "Accepted", "2026-12-02", supersedes=(A_FIRST,)),
                 decision(A_WHOLE, "ADR-0003: One repository", "", "")]
_DEMO["features"][0]["adrs"] = [A_SECOND, A_GONE]
_DEMO["features"][1]["adrs"] = []
_DEMO["metrics"] |= {"adrs": 3, "adrs_by_status": {"": 1, "Accepted": 1, "Superseded": 1}, "adrs_unnamed": 2}

A_NEW = "docs/adr/0004-parse-thrice.md"

#: DECIDED a run later (ADR-0023), with one of each change `ct changes` reports and some it must not: the statement
#: at line 5 moves to line 6 and cites one more test, a metric only one side has, checked_at, and jan-ru/other
#: unreadable on both runs.
CHANGED = json.loads(json.dumps(DECIDED))
CHANGED["generated_at"] = "2026-12-09T06:30:00Z"
CHANGED["metrics"] = {"features": 5}
_NEXT = CHANGED["repos"]["jan-ru/demo"]
_NEXT |= {"checked_at": "2026-12-09T06:30:00Z", "commit": "fedcba9876543210"}
_NEXT["features"][1]["spec"] = "docs/writer.md"   # writer gains a spec
_NEXT["features"][3]["spec"] = None               # web loses its spec
del _NEXT["features"][2]                          # everything is removed
_NEXT["features"].append(feature("reader", "docs/reader.md", "module", "pkgs/a/src/read.py"))
_NEXT["specs"][0]["statements"] = [
    {"line": 6, "text": f"A line is read. `{T_PARSE}` `{T_CASE}`", "tests": [T_PARSE, T_CASE], "untested": False},
    {"line": 7, "text": "An empty file is refused. `untested`", "tests": [], "untested": True},
    {"line": 9, "text": f"Comments are kept. `{T_FREE}`", "tests": [T_FREE], "untested": False},
    {"line": 11, "text": "Blank lines are skipped. `untested`", "tests": [], "untested": True}]
_NEXT["specs"][1]["statements"] = [
    {"line": 3, "text": f"The app renders twice. `{T_JS}`", "tests": [T_JS], "untested": False}]
_NEXT["adrs"] = [_NEXT["adrs"][1], decision(A_WHOLE, "ADR-0003: One repository", "Accepted", ""),
                 decision(A_NEW, "ADR-0004: Parse thrice", "Proposed", "2026-12-09")]
_NEXT["metrics"] |= {"statements": 5, "adrs_by_status": {"Accepted": 2, "Proposed": 1}, "modules": 4}
del _NEXT["metrics"]["tests_uncited"]
del CHANGED["repos"]["someone/demo"]
CHANGED["repos"]["jan-ru/new"] = {"checked_at": "2026-12-09T06:30:00Z", "branch": "main", "commit": "a" * 16,
                                  "registry": True, "features": [feature("lone", None, "repo", ".")], "specs": [],
                                  "adrs": [], "metrics": {"features": 1}}

#: DECIDED with jan-ru/demo unreadable on this run: none of its keys read, so nothing in it is compared.
ERRORED = json.loads(json.dumps(DECIDED))
ERRORED["repos"]["jan-ru/demo"] = {"checked_at": None, "error": "HTTP 502"}

#: DECIDED with one metric's keys in another order: the same value, so no change.
REORDERED = json.loads(json.dumps(DECIDED))
_STATUSES = REORDERED["repos"]["jan-ru/demo"]["metrics"]["adrs_by_status"]
REORDERED["repos"]["jan-ru/demo"]["metrics"]["adrs_by_status"] = dict(reversed(_STATUSES.items()))


def show(ref: str, index: dict = INDEX, **flags) -> dict:
    return ct.show_view(index, ct.resolve(index, ref), **flags)


def run(*argv: str, index: dict = INDEX) -> tuple[int, str, str]:
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "index.json"
        path.write_text(json.dumps(index), encoding="utf-8")
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = ct.main([*argv, "--index", str(path)], environ={})
    return code, out.getvalue(), err.getvalue()


def changes(old: dict, new: dict, *argv: str) -> tuple[int, str, str]:
    """`ct changes <old>` with *old* saved to a file and *new* as the index ct reads."""
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "old.json"
        path.write_text(json.dumps(old), encoding="utf-8")
        return run("changes", str(path), *argv, index=new)


def changed(view: dict, repo: str) -> dict:
    """One repository's row of a changes view."""
    return next(r for r in view["repos"] if r["repo"] == repo)


class Resolve(unittest.TestCase):
    def test_a_repository_is_named_in_full_or_by_its_short_name_when_that_is_unique(self):
        self.assertEqual(ct.resolve(INDEX, "jan-ru/other")["repo"], "jan-ru/other")
        self.assertEqual(ct.resolve(INDEX, "other")["kind"], "repo")
        self.assertEqual(ct.resolve(INDEX, "someone/demo")["repo"], "someone/demo")
        with self.assertRaises(ct.NotFound) as ambiguous:
            ct.resolve(INDEX, "demo")
        self.assertEqual(ambiguous.exception.candidates, ["jan-ru/demo", "someone/demo"])

    def test_a_path_names_a_package_by_path_or_name_a_module_a_spec_or_a_directory(self):
        self.assertEqual(ct.resolve(INDEX, "jan-ru/demo/pkgs/a")["kind"], "package")
        self.assertEqual(ct.resolve(INDEX, "jan-ru/demo/alpha")["path"], "pkgs/a")
        self.assertEqual(ct.resolve(INDEX, "jan-ru/demo/pkgs/a/src/parse.py")["kind"], "module")
        self.assertEqual(ct.resolve(INDEX, "jan-ru/demo/docs/parser.md")["kind"], "spec")
        self.assertEqual(ct.resolve(INDEX, "jan-ru/demo/web/src")["kind"], "directory")
        self.assertEqual(ct.resolve(INDEX, "jan-ru/demo/")["kind"], "repo")

    def test_a_hash_names_a_feature(self):
        target = ct.resolve(INDEX, "jan-ru/demo#parser")
        self.assertEqual((target["kind"], target["feature"]["id"]), ("feature", "parser"))

    def test_a_test_id_names_one_test_and_a_file_or_class_the_tests_under_it(self):
        self.assertEqual(ct.resolve(INDEX, f"jan-ru/demo/{T_PARSE}")["kind"], "test")
        under_class = ct.resolve(INDEX, "jan-ru/demo/pkgs/a/tests/test_parse.py::TestParse")
        self.assertEqual(under_class["kind"], "tests")
        self.assertEqual(len(under_class["tests"]), 2)
        self.assertEqual(len(ct.resolve(INDEX, "jan-ru/demo/pkgs/a/tests/test_parse.py")["tests"]), 3)
        self.assertEqual(ct.resolve(INDEX, "jan-ru/demo/web/src/app.test.ts::app")["kind"], "tests")

    def test_a_reference_that_matches_nothing_raises_with_near_matches(self):
        with self.assertRaises(ct.NotFound) as missing:
            ct.resolve(INDEX, "jan-ru/demo#pars")
        self.assertEqual(missing.exception.candidates, ["parser"])
        with self.assertRaises(ct.NotFound) as nowhere:
            ct.resolve(INDEX, "jan-ru/demo/pkgs/c")
        self.assertEqual(nowhere.exception.candidates, [])
        with self.assertRaises(ct.NotFound):
            ct.resolve(INDEX, "jan-ru/demo/pkgs/a/tests/test_parse.py::TestNone")


class Show(unittest.TestCase):
    def test_a_unit_lists_the_features_at_home_in_it_and_those_homed_higher_that_own_its_files(self):
        package = show("jan-ru/demo/pkgs/a")
        self.assertEqual([f["id"] for f in package["features"]], ["parser"])
        self.assertEqual([f["id"] for f in package["also_owned_by"]], ["everything"])
        self.assertEqual([f["id"] for f in show("jan-ru/demo/pkgs/b")["features"]], ["writer"])
        self.assertEqual([f["id"] for f in show("jan-ru/demo")["features"]], ["parser", "writer", "everything", "web"])
        self.assertEqual(package["counts"], {"modules": 2, "tests": 3, "tests_cited": 2})

    def test_specs_adds_the_specs_of_the_features_at_home_there(self):
        self.assertEqual([s["path"] for s in show("jan-ru/demo/pkgs/a", specs=True)["specs"]], ["docs/parser.md"])
        self.assertEqual(show("jan-ru/demo/pkgs/b", specs=True)["specs"], [])
        self.assertEqual([s["path"] for s in show("jan-ru/demo/pkgs/a/src/parse.py", specs=True)["specs"]],
                         ["docs/parser.md"])
        self.assertNotIn("specs", show("jan-ru/demo/pkgs/a"))

    def test_tests_and_modules_are_paged_with_their_total_and_uncited_keeps_the_tests_no_spec_cites(self):
        tests = show("jan-ru/demo/pkgs/a", with_tests=True, limit=1)["tests"]
        self.assertEqual((tests["total"], len(tests["items"])), (3, 1))
        self.assertEqual(show("jan-ru/demo/pkgs/a", uncited=True)["tests"]["items"][0]["id"], T_FREE)
        self.assertEqual(show("jan-ru/demo", modules=True, limit=0)["modules"]["total"], 4)

    def test_a_feature_shows_its_modules_and_the_tests_its_spec_cites_a_parametrized_case_as_its_test(self):
        parser = show("jan-ru/demo#parser", with_tests=True, specs=True)
        self.assertEqual(parser["counts"], {"modules": 1, "tests_cited": 2})
        self.assertEqual([t["id"] for t in parser["tests"]["items"]],
                         [T_PARSE, "pkgs/a/tests/test_parse.py::TestParse::test_refuses"])
        self.assertEqual(parser["home"], {"kind": "package", "path": "pkgs/a"})

    def test_a_test_shows_the_statements_that_cite_it(self):
        test = show(f"jan-ru/demo/{T_PARSE}")
        self.assertTrue(test["cited"])
        self.assertEqual(test["cited_by"],
                         [{"spec": "docs/parser.md", "line": 5, "text": f"A line is read. `{T_PARSE}`"}])
        self.assertEqual(show(f"jan-ru/demo/{T_FREE}")["cited_by"], [])

    def test_the_answers_are_the_same_from_an_index_listing_every_test_or_only_the_uncited_ones_by_file(self):
        for ref, flags in [("jan-ru/demo/pkgs/a", {"with_tests": True}), ("jan-ru/demo#parser", {"with_tests": True}),
                           (f"jan-ru/demo/{T_PARSE}", {}), ("jan-ru/demo/pkgs/a/tests/test_parse.py", {})]:
            with self.subTest(ref=ref):
                self.assertEqual(show(ref, SMALL, **flags), show(ref, INDEX, **flags))


class Lists(unittest.TestCase):
    def test_repos_lists_every_repository_with_its_metrics_and_any_read_error(self):
        view = ct.repos_view(INDEX)
        self.assertEqual([r["repo"] for r in view["repos"]], ["jan-ru/demo", "jan-ru/other", "someone/demo"])
        self.assertEqual(view["repos"][1]["error"], "HTTP 403")
        self.assertEqual(view["repos"][0]["metrics"]["tests_uncited"], 1)

    def test_the_metrics_line_adds_the_lines_of_code_when_the_index_counts_them(self):
        self.assertTrue(ct._metrics_line({"features": 1, "loc": 1200}).endswith(", 1200 lines of code"))
        self.assertNotIn("lines of code", ct._metrics_line({"features": 1}))

    def test_features_filters_by_repository_and_by_whether_a_spec_exists(self):
        ids = lambda view: [f["id"] for f in view["features"]]  # noqa: E731
        self.assertEqual(ids(ct.features_view(INDEX, "jan-ru/demo", without_spec=True)), ["writer", "everything"])
        self.assertEqual(ids(ct.features_view(INDEX, None, with_spec=True)), ["parser", "web"])

    def test_gaps_lists_features_without_a_spec_and_statements_without_a_test(self):
        gaps = ct.gaps_view(INDEX, None)
        self.assertEqual([f["id"] for f in gaps["features_without_spec"]], ["writer", "everything"])
        self.assertEqual([(s["spec"], s["line"]) for s in gaps["statements_untested"]], [("docs/parser.md", 9)])
        self.assertEqual(gaps["tests_uncited"]["jan-ru/demo"], 1)

    def test_a_first_cut_is_not_a_gap_and_is_labelled_where_a_feature_is_listed(self):
        self.assertEqual([f["id"] for f in ct.gaps_view(FIRST_CUT, None)["features_without_spec"]], ["writer"])
        rows = ct.features_view(FIRST_CUT, "jan-ru/demo", without_spec=True)["features"]
        self.assertEqual([(f["id"], f["first_cut"]) for f in rows], [("writer", False), ("everything", True)])
        self.assertIn("demo#everything  The everything  [first cut]", ct.text(ct.features_view(FIRST_CUT, None)))
        self.assertIn("demo#writer  The writer  [NO SPEC]", ct.text(ct.features_view(FIRST_CUT, None)))

    def test_find_matches_feature_names_statements_modules_and_tests_ignoring_case(self):
        found = ct.find_view(INDEX, "PARSE", None)
        self.assertEqual([f["id"] for f in found["features"]["items"]], ["parser"])
        self.assertEqual(found["modules"]["items"], [{"repo": "jan-ru/demo", "path": "pkgs/a/src/parse.py"}])
        self.assertEqual(found["tests"]["total"], 3)
        self.assertEqual(ct.find_view(INDEX, "comments", "jan-ru/demo")["statements"]["items"][0]["line"], 9)


class Decisions(unittest.TestCase):
    def test_adrs_lists_the_records_of_each_repository_with_their_status_and_the_features_naming_them(self):
        view = ct.adrs_view(DECIDED, None)
        self.assertEqual([(r["repo"], r["path"], r["status"], r["features"]) for r in view["adrs"]], [
            ("jan-ru/demo", A_FIRST, "Superseded by ADR-0002", []),
            ("jan-ru/demo", A_SECOND, "Accepted", ["parser"]),
            ("jan-ru/demo", A_WHOLE, "", [])])
        self.assertEqual(view["repos_not_read"], ["jan-ru/other", "someone/demo"])
        self.assertEqual(ct.adrs_view(INDEX, "jan-ru/demo"),
                         {"kind": "adrs", "adrs": [], "repos_not_read": ["jan-ru/demo"]})

    def test_adrs_keeps_the_records_whose_status_starts_with_a_text_or_that_no_feature_names(self):
        paths = lambda view: [r["path"] for r in view["adrs"]]  # noqa: E731
        self.assertEqual(paths(ct.adrs_view(DECIDED, "jan-ru/demo", status="superseded")), [A_FIRST])
        self.assertEqual(paths(ct.adrs_view(DECIDED, "jan-ru/demo", status="ACC")), [A_SECOND])
        self.assertEqual(paths(ct.adrs_view(DECIDED, None, unnamed=True)), [A_FIRST, A_WHOLE])

    def test_a_record_path_names_the_record_with_its_supersessions_and_the_features_naming_it(self):
        second = show(f"jan-ru/demo/{A_SECOND}", DECIDED)
        self.assertEqual((second["kind"], second["title"], second["status"], second["supersedes"]),
                         ("adr", "ADR-0002: Parse twice", "Accepted", [A_FIRST]))
        self.assertEqual([f["id"] for f in second["features"]], ["parser"])
        first = show(f"jan-ru/demo/{A_FIRST}", DECIDED)
        self.assertEqual((first["superseded_by"], first["features"]), ([A_SECOND], []))
        with self.assertRaises(ct.NotFound):
            ct.resolve(INDEX, f"jan-ru/demo/{A_SECOND}")

    def test_a_feature_shows_its_records_none_as_an_empty_list_and_unread_as_null(self):
        second = DECIDED["repos"]["jan-ru/demo"]["adrs"][1]
        self.assertEqual(show("jan-ru/demo#parser", DECIDED)["adrs"],
                         [second, {"path": A_GONE, "title": None, "status": None}])
        self.assertEqual(show("jan-ru/demo#writer", DECIDED)["adrs"], [])
        self.assertIsNone(show("jan-ru/demo#web", DECIDED)["adrs"])
        self.assertIsNone(show("jan-ru/demo#parser", INDEX)["adrs"])

    def test_adrs_a_record_and_a_feature_print_their_decisions_as_text_or_json(self):
        code, out, _ = run("adrs", index=DECIDED)
        self.assertEqual(code, 0)
        self.assertIn(f"demo/{A_FIRST}  [Superseded by ADR-0002]  ADR-0001: Parse first  (no feature)\n", out)
        self.assertIn(f"demo/{A_SECOND}  [Accepted]  ADR-0002: Parse twice\n", out)
        self.assertIn("not read: other", out)
        self.assertIn(f"  superseded by {A_SECOND}", run("show", f"jan-ru/demo/{A_FIRST}", index=DECIDED)[1])
        parser = run("show", "jan-ru/demo#parser", index=DECIDED)[1]
        self.assertIn(f"  {A_SECOND}  [Accepted]  ADR-0002: Parse twice\n", parser)
        self.assertIn(f"  {A_GONE}  [NO STATUS]", parser)
        self.assertIn("decisions: not read", run("show", "jan-ru/demo#web", index=DECIDED)[1])
        self.assertIn("3 decisions (2 named by no feature)", run("repos", index=DECIDED)[1])
        self.assertEqual(json.loads(run("adrs", "--unnamed", "--json", index=DECIDED)[1])["kind"], "adrs")


class Changes(unittest.TestCase):
    def test_nothing_changed_and_what_one_index_did_not_read_is_no_change(self):
        pairs = {"DECIDED > DECIDED": (DECIDED, DECIDED), "INDEX > DECIDED": (INDEX, DECIDED),
                 "SMALL > DECIDED": (SMALL, DECIDED), "DECIDED > INDEX": (DECIDED, INDEX),
                 "DECIDED > REORDERED": (DECIDED, REORDERED)}
        for name, (old, new) in pairs.items():
            with self.subTest(pair=name):
                view = ct.changes_view(old, new)
                self.assertEqual((view["repos"], view["metrics"], view["count"]), ([], {}, 0))
        self.assertEqual(ct.changes_view(DECIDED, DECIDED)["kind"], "changes")

    def test_features_are_added_removed_and_gain_or_lose_their_spec(self):
        self.assertEqual(changed(ct.changes_view(DECIDED, CHANGED), "jan-ru/demo")["features"], {
            "added": [{"id": "reader", "name": "The reader", "spec": "docs/reader.md"}],
            "removed": [{"id": "everything", "name": "The everything", "spec": None}],
            "spec_gained": [{"id": "writer", "name": "The writer", "spec": "docs/writer.md"}],
            "spec_lost": [{"id": "web", "name": "The web", "spec": "docs/web.md"}]})

    def test_a_statement_is_its_spec_and_its_text_without_citations_and_reports_gaining_or_losing_tests(self):
        self.assertEqual(changed(ct.changes_view(DECIDED, CHANGED), "jan-ru/demo")["statements"], {
            "added": [{"spec": "docs/parser.md", "line": 11, "text": "Blank lines are skipped. `untested`",
                       "tests": []},
                      {"spec": "docs/web.md", "line": 3, "text": f"The app renders twice. `{T_JS}`", "tests": [T_JS]}],
            "removed": [{"spec": "docs/web.md", "line": 3, "text": f"The app renders. `{T_JS}`", "tests": [T_JS]}],
            "now_tested": [{"spec": "docs/parser.md", "line": 9, "text": f"Comments are kept. `{T_FREE}`",
                            "tests": [T_FREE]}],
            "now_untested": [{"spec": "docs/parser.md", "line": 7, "text": "An empty file is refused. `untested`",
                              "tests": []}]})
        self.assertEqual(list(ct.statements_by_identity(CHANGED["repos"]["jan-ru/demo"]))[0],
                         ("docs/parser.md", "A line is read."))
        self.assertIsNone(ct.statements_by_identity(ERRORED["repos"]["jan-ru/demo"]))

    def test_decision_records_are_added_removed_and_change_status(self):
        self.assertEqual(changed(ct.changes_view(DECIDED, CHANGED), "jan-ru/demo")["adrs"], {
            "added": [{"path": A_NEW, "title": "ADR-0004: Parse thrice", "status": "Proposed"}],
            "removed": [{"path": A_FIRST, "title": "ADR-0001: Parse first", "status": "Superseded by ADR-0002"}],
            "status": [{"path": A_WHOLE, "title": "ADR-0003: One repository", "old": "", "new": "Accepted"}]})

    def test_repositories_are_added_removed_or_changed_with_their_commit_and_metrics_old_and_new(self):
        view = ct.changes_view(DECIDED, CHANGED)
        self.assertEqual([(r["repo"], r["status"], r["commit"]) for r in view["repos"]], [
            ("jan-ru/demo", "changed", ["0123456789abcdef", "fedcba9876543210"]),
            ("jan-ru/new", "added", [None, "aaaaaaaaaaaaaaaa"]),
            ("someone/demo", "removed", None)])
        self.assertEqual(changed(view, "jan-ru/demo")["metrics"], {
            "statements": [4, 5],
            "adrs_by_status": [{"": 1, "Accepted": 1, "Superseded": 1}, {"Accepted": 2, "Proposed": 1}]})
        self.assertEqual(changed(view, "jan-ru/new"), {
            "repo": "jan-ru/new", "status": "added", "commit": [None, "aaaaaaaaaaaaaaaa"], "features": None,
            "statements": None, "adrs": None, "metrics": {}})
        self.assertEqual((view["old"], view["new"]), ({"generated_at": "2026-12-08T06:30:00Z"},
                                                      {"generated_at": "2026-12-09T06:30:00Z"}))
        self.assertEqual((view["metrics"], view["count"]), ({"features": [4, 5]}, 16))
        self.assertEqual([ct.change_count(r) for r in view["repos"]], [14, 1, 1])

    def test_a_repository_unread_on_one_side_reports_its_commit_and_compares_nothing_inside(self):
        down = ct.changes_view(DECIDED, ERRORED)
        self.assertEqual(down["repos"], [{"repo": "jan-ru/demo", "status": "changed",
                                          "commit": ["0123456789abcdef", None], "features": None,
                                          "statements": None, "adrs": None, "metrics": {}}])
        self.assertEqual(down["count"], 0)
        up = ct.changes_view(ERRORED, DECIDED)
        self.assertEqual([(r["commit"], r["features"], r["adrs"]) for r in up["repos"]],
                         [([None, "0123456789abcdef"], None, None)])

    def test_repo_narrows_to_one_repository_named_in_either_index(self):
        gone = ct.changes_view(DECIDED, CHANGED, "someone/demo")
        self.assertEqual(([r["repo"] for r in gone["repos"]], gone["metrics"], gone["count"]),
                         (["someone/demo"], {}, 1))
        self.assertEqual([r["status"] for r in ct.changes_view(DECIDED, CHANGED, "new")["repos"]], ["added"])
        with self.assertRaises(ct.NotFound) as missing:
            ct.changes_view(DECIDED, CHANGED, "nowhere")
        self.assertEqual(missing.exception.candidates, ["jan-ru/demo", "jan-ru/new", "jan-ru/other", "someone/demo"])

    def test_changes_prints_text_or_json_and_an_earlier_index_that_cannot_be_read_exits_2(self):
        code, out, _ = changes(DECIDED, CHANGED)
        self.assertEqual(code, 0)
        self.assertTrue(out.startswith("changes from 2026-12-08T06:30:00Z to 2026-12-09T06:30:00Z: 16 changes\n"))
        for line in ("jan-ru/demo changed  0123456 -> fedcba9",
                     "  + feature reader  The reader  [docs/reader.md]", "  - feature everything  The everything",
                     "  + spec docs/writer.md of writer", "  - spec docs/web.md of web",
                     "  + statement docs/parser.md:11  Blank lines are skipped.",
                     "  - statement docs/web.md:3  The app renders.",
                     "  ~ now tested docs/parser.md:9  Comments are kept.",
                     "  ~ now untested docs/parser.md:7  An empty file is refused.",
                     f"  + decision {A_NEW}  [Proposed]  ADR-0004: Parse thrice",
                     f"  - decision {A_FIRST}  [Superseded by ADR-0002]  ADR-0001: Parse first",
                     f"  ~ decision {A_WHOLE}  NO STATUS -> Accepted", "  ~ statements: 4 -> 5",
                     '  ~ adrs_by_status: {"": 1, "Accepted": 1, "Superseded": 1} -> {"Accepted": 2, "Proposed": 1}',
                     "jan-ru/new added  none -> aaaaaaa", "someone/demo removed", "index metric features: 4 -> 5"):
            with self.subTest(line=line):
                self.assertIn(line + "\n", out)
        self.assertEqual(changes(DECIDED, DECIDED)[1],
                         "changes from 2026-12-08T06:30:00Z to 2026-12-08T06:30:00Z: 0 changes\n")
        self.assertIn("jan-ru/demo changed  0123456 -> none\n"
                      "  not compared (not read in one of the two): features, statements, decisions\n",
                      changes(DECIDED, ERRORED)[1])
        code, out, _ = changes(DECIDED, CHANGED, "--repo", "new", "--json")
        self.assertEqual((code, [r["repo"] for r in json.loads(out)["repos"]]), (0, ["jan-ru/new"]))
        code, out, err = changes(DECIDED, CHANGED, "--repo", "nowhere")
        self.assertEqual((code, out), (1, ""))
        self.assertEqual(err, "ct: no repository 'nowhere'; did you mean: jan-ru/demo, jan-ru/new, jan-ru/other, "
                              "someone/demo\n")
        code, out, _ = changes(DECIDED, CHANGED, "--repo", "nowhere", "--json")
        self.assertEqual((code, json.loads(out)), (1, {"error": "no repository 'nowhere'",
                                                       "candidates": ["jan-ru/demo", "jan-ru/new", "jan-ru/other",
                                                                      "someone/demo"]}))
        code, out, err = run("changes", "/nonexistent/old.json")
        self.assertEqual((code, out), (2, ""))
        self.assertIn("ct: cannot read /nonexistent/old.json: ", err)
        code, out, _ = changes({"version": 2}, CHANGED, "--json")
        self.assertEqual(code, 2)
        self.assertTrue(json.loads(out)["error"].endswith(": not an index: no repos"))
        self.assertEqual(json.loads(out)["candidates"], [])


class Cli(unittest.TestCase):
    def test_json_prints_the_view_and_text_drops_the_citations_from_statements(self):
        code, out, _ = run("show", "jan-ru/demo/pkgs/a", "--specs", "--json")
        self.assertEqual((code, json.loads(out)["kind"]), (0, "package"))
        code, out, _ = run("show", "jan-ru/demo/pkgs/a", "--specs")
        self.assertIn(":5 [1 test(s)] A line is read.\n", out)
        self.assertIn(":9 [UNTESTED] Comments are kept.", out)
        for command in (["repos"], ["features"], ["gaps"], ["find", "parse"], ["show", "jan-ru/demo#parser"],
                        ["show", "jan-ru/demo", "--tests", "--modules"], ["show", f"jan-ru/demo/{T_PARSE}"],
                        ["show", "jan-ru/demo/docs/parser.md"], ["show", "jan-ru/demo/pkgs/a/tests/test_parse.py"]):
            with self.subTest(command=command):
                self.assertEqual(run(*command)[0], 0)
                self.assertIsInstance(json.loads(run(*command, "--json")[1]), dict)

    def test_a_reference_that_matches_nothing_exits_1_with_the_error_as_text_or_json(self):
        code, out, err = run("show", "nowhere")
        self.assertEqual((code, out), (1, ""))
        self.assertIn("ct: no repository 'nowhere'", err)
        code, out, _ = run("show", "jan-ru/demo#pars", "--json")
        self.assertEqual((code, json.loads(out)), (1, {"error": "no feature 'pars' in jan-ru/demo",
                                                       "candidates": ["parser"]}))


class Load(unittest.TestCase):
    def test_the_index_comes_from_a_path_a_url_or_github_through_a_cache_younger_than_an_hour(self):
        fetched: list[str] = []

        def fetch(url: str) -> bytes:
            fetched.append(url)
            return b'{"repos": {}}'

        with tempfile.TemporaryDirectory() as tmp:
            cache = Path(tmp) / "ct" / "index.json"
            local = Path(tmp) / "local.json"
            local.write_text('{"repos": {"a/b": {}}}', encoding="utf-8")
            self.assertEqual(ct.load(str(local), cache, fetch=fetch), {"repos": {"a/b": {}}})
            ct.load("https://example.test/i.json", cache, fetch=fetch)
            self.assertFalse(cache.exists())
            ct.load(None, cache, fetch=fetch)
            mtime = cache.stat().st_mtime
            ct.load(None, cache, now=mtime + 60, fetch=fetch)
            ct.load(None, cache, now=mtime + ct.CACHE_SECONDS + 1, fetch=fetch)
            ct.load(None, cache, now=mtime + 60, refresh=True, fetch=fetch)
        self.assertEqual(fetched, ["https://example.test/i.json", ct.INDEX_URL, ct.INDEX_URL, ct.INDEX_URL])

    def test_settings_read_ct_index_and_the_xdg_cache(self):
        self.assertEqual(ct.settings({"CT_INDEX": "x.json", "XDG_CACHE_HOME": "/c"}),
                         {"index": "x.json", "cache": Path("/c/ct/index.json")})
        self.assertEqual(ct.settings({"HOME": "/h"})["cache"], Path("/h/.cache/ct/index.json"))
        self.assertIsNone(ct.settings({})["index"])


def github(broken: tuple[str, ...] = (), files: dict[str, str] | None = None):
    """A made-up GitHub for `ct index`: every repository holds one Python file; those in *broken* cannot be read."""
    def call(*args: str) -> bytes:
        endpoint = args[-1]
        if any(repo in endpoint for repo in broken):
            raise RuntimeError("HTTP 403")
        if endpoint.startswith("search/"):
            return b'{"total_count": 1}'
        if endpoint.endswith(f"/tarball/{SHA}"):
            return tarball(files or {"app.py": "x = 1\n"})
        if endpoint.endswith("/commits/main"):
            return SHA.encode()
        return b'{"default_branch": "main", "private": true}'
    return call


def made_up(generated_at: str) -> str:
    return json.dumps({"generated_at": generated_at, "metrics": {}, "repos": {}})


class Local(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.environ = {"XDG_CACHE_HOME": tmp.name}
        self.directory = Path(tmp.name) / "ct"
        self.local, self.downloaded = self.directory / "local-index.json", self.directory / "index.json"
        for patch in (mock.patch.object(index, "repositories", lambda _: ["made/a", "made/b"]),
                      mock.patch.object(ct.urllib.request, "urlopen", side_effect=AssertionError("fetched"))):
            patch.start()
            self.addCleanup(patch.stop)

    def ct(self, *argv: str, api=None, environ=None) -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = ct.main(list(argv), environ=environ or self.environ, api=api or github())
        return code, out.getvalue(), err.getvalue()

    def put(self, path: Path, content: str, hours_old: float = 0) -> Path:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        then = time.time() - hours_old * 3600
        os.utime(path, (then, then))
        return path

    def test_index_writes_the_local_index_for_its_owner_only_and_leaves_the_downloaded_copy(self):
        code, out, err = self.ct("index")
        self.assertEqual((code, out, err), (0, f"Wrote {self.local}: 2 repositories\n", ""))
        self.assertEqual(list(json.loads(self.local.read_text("utf-8"))["repos"]), ["made/a", "made/b"])
        self.assertEqual((self.local.stat().st_mode & 0o777, self.directory.stat().st_mode & 0o777), (0o600, 0o700))
        self.assertEqual(list(self.directory.iterdir()), [self.local])
        self.put(self.downloaded, "the public one", hours_old=5)
        before = self.downloaded.stat().st_mtime
        self.assertEqual(self.ct("index")[0], 0)
        self.assertEqual((self.downloaded.read_text("utf-8"), self.downloaded.stat().st_mtime), ("the public one", before))
        self.assertEqual(self.local.stat().st_mode & 0o777, 0o600)

    def test_a_repository_that_cannot_be_read_is_named_keeps_its_earlier_entry_and_exits_1(self):
        self.ct("index")
        first = json.loads(self.local.read_text("utf-8"))["repos"]["made/b"]
        code, _, err = self.ct("index", api=github(broken=("made/b",)))
        self.assertEqual(code, 1)
        self.assertIn(f"ct: made/b: not read, kept the entry of {first['checked_at']}: HTTP 403\n", err)
        kept = json.loads(self.local.read_text("utf-8"))["repos"]["made/b"]
        self.assertEqual((kept["commit"], kept["error"]), (SHA, "HTTP 403"))
        code, out, _ = self.ct("index", "--json", api=github(broken=("made/b",)))
        self.assertEqual((code, json.loads(out)), (1, {"kind": "index", "path": str(self.local), "written": True,
                                                       "repositories": 2, "unread": {"made/b": "HTTP 403"}}))

    def test_a_first_run_that_reads_no_repository_writes_nothing_and_ct_reads_the_public_index(self):
        code, out, err = self.ct("index", api=github(broken=("made/a", "made/b")))
        self.assertEqual((code, out), (1, ""))
        self.assertEqual(err, "ct: made/a: not read: HTTP 403\nct: made/b: not read: HTTP 403\n"
                              f"ct: no repository could be read; nothing was written to {self.local}\n")
        self.assertEqual(list(self.directory.iterdir()), [])
        self.put(self.downloaded, made_up("downloaded"))
        self.assertEqual(json.loads(self.ct("repos", "--json")[1])["generated_at"], "downloaded")

    def test_a_later_run_that_reads_no_repository_leaves_the_local_index_untouched(self):
        for before in (made_up("before"), '{"repos": {'):
            with self.subTest(before=before):
                self.put(self.local, before, hours_old=30)
                then = self.local.stat().st_mtime
                code, out, err = self.ct("index", "--json", api=github(broken=("made/a", "made/b")))
                self.assertEqual((code, json.loads(out), err), (1, {
                    "kind": "index", "path": str(self.local), "written": False, "repositories": 2,
                    "unread": {"made/a": "HTTP 403", "made/b": "HTTP 403"}}, ""))
                self.assertEqual((self.local.read_text("utf-8"), self.local.stat().st_mtime), (before, then))

    def test_a_count_that_moved_since_the_local_index_before_is_carried_over(self):
        def failures(*tests: str):
            return github(files={"app.py": "x = 1\n", "docs/known-test-failures.tsv": "".join(
                f"pkg\t{t}\t#1\twhy\n" for t in tests)})

        def entry() -> dict:
            return json.loads(self.local.read_text("utf-8"))["repos"]["made/a"]

        self.ct("index", api=failures("test_a"))
        self.assertEqual(entry()["changes"], {})
        self.ct("index", api=failures("test_a", "test_b"))
        moved = {"known_test_failures": {"from": 1, "on": entry()["checked_at"][:10]}}
        self.assertEqual(entry()["changes"], moved)
        self.ct("index", api=failures("test_a", "test_b"))
        self.assertEqual(entry()["changes"], moved)

    def test_temporary_directories_an_interrupted_run_left_are_removed_after_a_day(self):
        def left(path: Path, hours_old: float) -> Path:
            self.put(path / "index.json", "half")
            then = time.time() - hours_old * 3600
            os.utime(path, (then, then))
            return path

        old = left(self.directory / f"{ct.SCRATCH_PREFIX}old", 25)
        kept = [left(self.directory / f"{ct.SCRATCH_PREFIX}young", 23), left(self.directory / "tmp-other", 25),
                left(self.directory / "tmp-other" / f"{ct.SCRATCH_PREFIX}deeper", 25),
                self.put(self.directory / f"{ct.SCRATCH_PREFIX}file", "not a directory", hours_old=25)]
        os.utime(self.directory / "tmp-other", (0, 0))
        link = self.directory / f"{ct.SCRATCH_PREFIX}link"
        link.symlink_to(self.directory / "tmp-other", target_is_directory=True)
        self.assertEqual(self.ct("index")[0], 0)
        self.assertFalse(old.exists())
        self.assertEqual([p.exists() for p in [*kept, link]], [True] * 5)

    def test_a_build_works_in_a_directory_with_that_prefix(self):
        seen = []

        def watching(*args: str) -> bytes:
            seen.extend(p.name for p in self.directory.iterdir())
            return github()(*args)

        self.ct("index", api=watching)
        self.assertTrue(seen)
        self.assertEqual([name for name in seen if not name.startswith(ct.SCRATCH_PREFIX)], [])

    def test_an_empty_ct_index_counts_as_not_set(self):
        self.put(self.local, made_up("local"))
        code, out, _ = self.ct("repos", "--json", environ={**self.environ, "CT_INDEX": ""})
        self.assertEqual((code, json.loads(out)["generated_at"]), (0, "local"))

    def test_a_shared_flag_works_before_the_subcommand_and_after_it(self):
        named = self.put(self.directory / "named.json", made_up("named"))
        self.put(self.local, made_up("local"))
        for argv in (["--json", "--index", str(named), "repos"], ["repos", "--json", "--index", str(named)],
                     ["--index", str(named), "repos", "--json"]):
            with self.subTest(argv=argv):
                self.assertEqual(json.loads(self.ct(*argv)[1])["generated_at"], "named")
        for argv in (["--refresh", "repos", "--json"], ["repos", "--refresh", "--json"]):
            with self.subTest(argv=argv), mock.patch.object(ct.urllib.request, "urlopen",
                                                            lambda *_, **__: io.BytesIO(made_up("public").encode())):
                self.assertEqual(json.loads(self.ct(*argv)[1])["generated_at"], "public")
        for argv in (["--json", "index"], ["index", "--json"]):
            with self.subTest(argv=argv):
                self.assertEqual(json.loads(self.ct(*argv)[1])["kind"], "index")

    def test_a_write_that_fails_leaves_the_local_index_as_it_was(self):
        self.put(self.local, made_up("before"))
        with mock.patch.object(ct.os, "replace", side_effect=OSError("disk full")), self.assertRaises(OSError):
            self.ct("index")
        self.assertEqual(self.local.read_text("utf-8"), made_up("before"))
        self.assertEqual(list(self.directory.iterdir()), [self.local])

    def test_the_index_is_the_one_named_else_ct_index_s_else_the_local_else_the_downloaded_one(self):
        named = self.put(self.directory / "named.json", made_up("named"))
        variable = self.put(self.directory / "variable.json", made_up("variable"))
        self.put(self.local, made_up("local"))
        self.put(self.downloaded, made_up("downloaded"))
        with_variable = {**self.environ, "CT_INDEX": str(variable)}

        def read(*argv: str, environ=None) -> str:
            return json.loads(self.ct("repos", "--json", *argv, environ=environ)[1])["generated_at"]

        self.assertEqual(read("--index", str(named), environ=with_variable), "named")
        self.assertEqual(read(environ=with_variable), "variable")
        self.assertEqual(read(), "local")
        self.local.unlink()
        self.assertEqual(read(), "downloaded")
        self.downloaded.unlink()
        with self.assertRaisesRegex(AssertionError, "fetched"):  # no test here reaches the network unnoticed
            self.ct("repos")

    def test_refresh_fetches_the_public_index_past_the_local_one(self):
        self.put(self.local, made_up("local"))
        found = ct.load(None, self.downloaded, refresh=True, fetch=lambda _: made_up("public").encode())
        self.assertEqual(found["generated_at"], "public")
        self.assertEqual(self.local.read_text("utf-8"), made_up("local"))

    def test_a_local_index_older_than_a_day_says_its_age_on_stderr_and_json_stays_json(self):
        for hours, said in ((-30, ""), (23, ""), (25, "1 day"), (49, "2 days")):
            with self.subTest(hours=hours):
                self.put(self.local, made_up("local"), hours_old=hours)
                code, out, err = self.ct("repos", "--json")
                self.assertEqual((code, json.loads(out)["generated_at"]), (0, "local"))
                self.assertEqual(err, f"ct: the local index is {said} old; `ct index` builds it again\n" if said else "")

    def test_an_unreadable_local_index_exits_2_and_says_to_build_it_again(self):
        self.put(self.downloaded, made_up("downloaded"))
        for content in ('{"repos": {', "[]", '{"repos": []}'):
            for argv in (["repos"], ["repos", "--json"]):
                with self.subTest(content=content, argv=argv):
                    self.put(self.local, content)
                    code, out, err = self.ct(*argv)
                    self.assertEqual((code, out), (2, ""))
                    self.assertIn(f"ct: cannot read {self.local}: ", err)
                    self.assertIn("; run `ct index`", err)

    def test_index_replaces_a_local_index_that_cannot_be_read_and_says_its_changes_are_lost(self):
        self.assertEqual(self.ct("index")[2], "")  # there was none
        self.assertEqual(self.ct("index")[2], "")
        self.put(self.local, '{"repos": {')
        code, _, err = self.ct("index")
        self.assertEqual(code, 0)
        self.assertRegex(err, r"^ct: the earlier local index cannot be read \(.+\); its `changes` are lost\n$")
        self.assertEqual(self.ct("repos")[0], 0)


if __name__ == "__main__":
    unittest.main()
