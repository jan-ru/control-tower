"""Tests for scripts/ct.py. Standard library only, no network: python3 -m unittest discover -s scripts"""

import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

import ct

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

    def test_features_filters_by_repository_and_by_whether_a_spec_exists(self):
        ids = lambda view: [f["id"] for f in view["features"]]  # noqa: E731
        self.assertEqual(ids(ct.features_view(INDEX, "jan-ru/demo", without_spec=True)), ["writer", "everything"])
        self.assertEqual(ids(ct.features_view(INDEX, None, with_spec=True)), ["parser", "web"])

    def test_gaps_lists_features_without_a_spec_and_statements_without_a_test(self):
        gaps = ct.gaps_view(INDEX, None)
        self.assertEqual([f["id"] for f in gaps["features_without_spec"]], ["writer", "everything"])
        self.assertEqual([(s["spec"], s["line"]) for s in gaps["statements_untested"]], [("docs/parser.md", 9)])
        self.assertEqual(gaps["tests_uncited"]["jan-ru/demo"], 1)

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


if __name__ == "__main__":
    unittest.main()
