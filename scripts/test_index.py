"""Tests for scripts/index.py. Standard library only, no network: python3 -m unittest discover -s scripts"""

import contextlib
import io
import json
import tarfile
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

import index

NOW = datetime(2026, 12, 8, 6, 30, tzinfo=timezone.utc)
SHA = "0123456789abcdef0123456789abcdef01234567"


def tarball(files: dict[str, str], links: dict[str, str] | None = None, top: str = "jan-ru-demo-0123456") -> bytes:
    """A GitHub-style tarball: one top directory, then the files."""
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w:gz") as tar:
        directory = tarfile.TarInfo(top)
        directory.type = tarfile.DIRTYPE
        tar.addfile(directory)
        for path, text in files.items():
            data = text.encode()
            info = tarfile.TarInfo(f"{top}/{path}")
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))
        for path, target in (links or {}).items():
            info = tarfile.TarInfo(f"{top}/{path}")
            info.type, info.linkname = tarfile.SYMTYPE, target
            tar.addfile(info)
    return buffer.getvalue()


def write(root: Path, files: dict[str, str]) -> list[str]:
    for path, text in files.items():
        (root / path).parent.mkdir(parents=True, exist_ok=True)
        (root / path).write_text(text, encoding="utf-8")
    return sorted(files)


REPO = {
    "features.toml": """
ignore = ["docs/**", "pyproject.toml"]
untested = 1

[[feature]]
id = "parser"
name = "The parser"
spec = "docs/parser.md"
code = ["pkgs/a/src/parse.py", "pkgs/a/tests/test_parse.py"]

[[feature]]
id = "everything"
name = "The rest"
code = ["features.toml", "pkgs/**"]
""",
    "pyproject.toml": '[tool.uv.workspace]\nmembers = ["pkgs/*"]\nexclude = ["pkgs/old"]\n',
    "pkgs/a/pyproject.toml": '[project]\nname = "a"\n',
    "pkgs/a/src/parse.py": "def parse(): ...\n",
    "pkgs/a/tests/test_parse.py": (
        "class TestParse:\n    def test_reads(self): ...\n    def test_writes(self): ...\n    def helper(self): ...\n"
    ),
    "pkgs/b/pyproject.toml": '[project]\nname = "b"\n',
    "pkgs/b/b.py": "",
    "pkgs/old/pyproject.toml": '[project]\nname = "old"\n',
    "docs/parser.md": (
        "# Parser\n\n## Behaviour\n\n"
        "- It reads.\n  `pkgs/a/tests/test_parse.py::TestParse::test_reads[one]`\n"
        "- It reports, `untested`.\n"
    ),
}

FIRST = "docs/adr/workspace/0001-first.md"
SECOND = "docs/adr/fintran/0002-second.md"
ABOS = "a-bos/docs/adr/ADR-0001-EDAB.md"
BROKEN = "docs/adr/0009-broken.md"

#: REPO with decision records in the layouts the repositories use (ADR-0022): finance-tools' front matter and
#: `**Supersedes:**` bullets across element directories, a-bos's `**Status:**` lines, and files that are not records.
DECIDED = REPO | {
    "features.toml": REPO["features.toml"]
    .replace('ignore = ["docs/**", "pyproject.toml"]', 'ignore = ["docs/**", "pyproject.toml", "a-bos/**", "overview/**"]')
    .replace('spec = "docs/parser.md"\n', f'spec = "docs/parser.md"\nadrs = ["{SECOND}"]\n'),
    "docs/adr/README.md": "# Decision records\n",
    "docs/adr/index.qmd": "# Not Markdown\n",
    "docs/adrs/0001-not.md": "# ADR-0001: Not under docs/adr\n",
    "overview/tests/fixtures/adr/0001-fixture.md": "# ADR-0001: A test fixture\n",
    FIRST: ("---\nstatus: Superseded by ADR-002\ndate: 2026-12-01\n---\n# ADR-001: Parse first\n\n"
            "- **Superseded by:** [ADR-002](../fintran/0002-second.md#why), [a page](https://example.test/x.md), "
            "[gone](../0404-missing.md)\n"),
    SECOND: ("---\nstatus: 'Accepted'\ndate: 2026-12-02\n---\n# ADR-002: Parse twice\n\n"
             "- **Date:** 2026-11-30 (drafted)\n- **Supersedes:** [ADR-001](../workspace/0001-first.md); the rest stands\n"),
    ABOS: ("# ADR-0001: Adopt EDAB\n\n-   **Status note (2026-07-14):** read below.\n-   **Status:** Accepted\n"
           "-   **Date:** 2026-07-13\n\n## Context\n\n- Supersedes the custodian assumptions, in prose.\n"),
    BROKEN: "No heading, no status.\n\n## Later\n\n- **Status:** Accepted\n",
}


class Unpack(unittest.TestCase):
    def test_paths_are_relative_to_the_top_directory_and_symlinks_are_listed_not_written(self):
        with tempfile.TemporaryDirectory() as tmp:
            paths = index.unpack(tarball({"a/b.py": "x", "c.md": "y"}, {"CLAUDE.md": "c.md"}), Path(tmp))
            self.assertEqual(paths, ["CLAUDE.md", "a/b.py", "c.md"])
            self.assertEqual((Path(tmp) / "a/b.py").read_text(), "x")
            self.assertFalse((Path(tmp) / "CLAUDE.md").exists())  # a symlink is listed, not written

    def test_a_path_that_climbs_out_is_skipped(self):
        with tempfile.TemporaryDirectory() as tmp:
            paths = index.unpack(tarball({"../evil.py": "x", "ok.py": "y"}), Path(tmp) / "repo")
            self.assertEqual(paths, ["ok.py"])
            self.assertFalse((Path(tmp) / "evil.py").exists())


class Workspaces(unittest.TestCase):
    def test_a_uv_workspace_lists_its_members_less_the_excluded(self):
        with tempfile.TemporaryDirectory() as tmp:
            files = write(Path(tmp), REPO)
            self.assertEqual(index.workspaces(Path(tmp), files),
                             [{"kind": "uv", "manifest": "pyproject.toml", "members": ["pkgs/a", "pkgs/b"]}])

    def test_pnpm_globs_read_block_and_flow_lists_with_negation(self):
        block = "# c\npackages:\n  - 'apps/*'\n  - \"lib\"  # shared\n  - '!apps/skip'\nnodeLinker: hoisted\n"
        self.assertEqual(index.pnpm_globs(block), ["apps/*", "lib", "!apps/skip"])
        self.assertEqual(index.pnpm_globs("packages: ['a', \"b/*\"]\n"), ["a", "b/*"])
        with tempfile.TemporaryDirectory() as tmp:
            files = write(Path(tmp), {"pnpm-workspace.yaml": block, "package.json": '{"name": "root"}',
                                      "apps/web/package.json": '{"name": "web"}', "apps/skip/package.json": "{}",
                                      "lib/package.json": '{"name": "lib"}'})
            spaces = index.workspaces(Path(tmp), files)
            self.assertEqual(spaces, [{"kind": "pnpm", "manifest": "pnpm-workspace.yaml", "members": ["apps/web", "lib"]}])
            self.assertEqual([(p["path"], p["name"], p["workspace"]) for p in index.packages(Path(tmp), spaces)],
                             [(".", "root", "pnpm"), ("apps/web", "web", "pnpm"), ("lib", "lib", "pnpm")])

    def test_npm_workspaces_as_a_list_or_under_packages(self):
        for spec in (["apps/*"], {"packages": ["apps/*"]}):
            with tempfile.TemporaryDirectory() as tmp:
                files = write(Path(tmp), {"package.json": json.dumps({"workspaces": spec}),
                                          "apps/x/package.json": '{"name": "x"}'})
                self.assertEqual(index.workspaces(Path(tmp), files),
                                 [{"kind": "npm", "manifest": "package.json", "members": ["apps/x"]}])

    def test_a_repository_without_a_workspace_is_one_package_at_the_root(self):
        with tempfile.TemporaryDirectory() as tmp:
            write(Path(tmp), {"package.json": "{}"})
            self.assertEqual(index.packages(Path(tmp), []),
                             [{"path": ".", "name": None, "manifest": "package.json", "workspace": None}])
            self.assertEqual(index.package_of("src/x.ts", ["."]), ".")
            self.assertEqual(index.package_of("pkgs/ab/x.py", [".", "pkgs/a"]), ".")
            self.assertEqual(index.package_of("pkgs/a/x.py", [".", "pkgs/a"]), "pkgs/a")


class Tests(unittest.TestCase):
    def test_python_tests_are_test_functions_at_module_level_and_in_nested_classes(self):
        source = ("def test_top(): ...\ndef helper(): ...\nclass Outer:\n    class Inner:\n"
                  "        async def test_deep(self): ...\n    def test_mid(self): ...\n")
        self.assertEqual(index.python_tests("t/test_x.py", source),
                         ["t/test_x.py::test_top", "t/test_x.py::Outer::Inner::test_deep", "t/test_x.py::Outer::test_mid"])
        self.assertEqual(index.python_tests("t/test_x.py", "def test_(:\n"), [])

    def test_javascript_tests_are_titles_under_their_describes_and_todos_are_left_out(self):
        source = """
describe('outer', () => {
  describe("inner", () => { it('works (really)', () => {}) })
  test.skip(`skipped`, () => {})
  it.todo('later')
})
test.describe('page', () => { test('loads', async () => {}) })
test('alone', () => {})
"""
        self.assertEqual(index.javascript_tests("a.test.ts", source), [
            "a.test.ts::outer::inner::works (really)", "a.test.ts::outer::skipped", "a.test.ts::page::loads",
            "a.test.ts::alone"])

    def test_test_files_are_found_by_name(self):
        for path in ("a/test_x.py", "x_test.py", "src/a.test.ts", "e2e/b.spec.js"):
            self.assertTrue(index.is_test_file(path), path)
        for path in ("a/testing.py", "conftest.py", "src/a.ts", "a.test.md"):
            self.assertFalse(index.is_test_file(path), path)


class Size(unittest.TestCase):
    """Lines of code without tests (docs/adr/0035-size-is-lines-of-code-without-tests.md)."""

    def test_a_line_counts_when_it_has_a_non_whitespace_character_comments_included(self):
        with tempfile.TemporaryDirectory() as tmp:
            write(Path(tmp), {"a.py": "# a comment\n\n   \nx = 1\n\t\ny = 2"})
            (Path(tmp) / "bad.py").write_bytes(b"x = '\xff'\n\n")
            self.assertEqual(index.line_count(Path(tmp), "a.py"), 3)
            self.assertEqual(index.line_count(Path(tmp), "bad.py"), 1)  # not UTF-8: read with replacements, counted
            self.assertIsNone(index.line_count(Path(tmp), "missing.py"))  # e.g. a symlink, listed but not written

    def test_test_support_is_a_test_name_a_test_directory_or_conftest(self):
        for path in ("pkg/test_a.py", "pkg/a_test.py", "web/app.test.ts", "web/app.spec.js", "tests/_compat.ts",
                     "pkg/test/helpers.py", "web/__tests__/setup.js", "e2e/login.ts", "pkg/fixtures/data.py",
                     "a/b/tests/c/d.py", "conftest.py", "pkg/conftest.py"):
            with self.subTest(path):
                self.assertTrue(index.is_test_support(path))
        for path in ("pkg/src/a.py", "pkg/testing.py", "pkg/contest.py", "latest/a.py", "tests.py"):
            with self.subTest(path):
                self.assertFalse(index.is_test_support(path))

    def test_generated_or_vendored_is_a_build_directory_a_minified_file_or_a_linguist_attribute(self):
        patterns = index.linguist_rules(
            "# comment\n*.pb.go linguist-generated\ngen/** linguist-generated=true\n/third/** linguist-vendored\n"
            "kept.js -linguist-generated\nalso.js linguist-generated=false\nlib/ linguist-vendored\n*.md text\n")
        self.assertEqual(patterns, [("*.pb.go", "linguist-generated", True), ("gen/**", "linguist-generated", True),
                                    ("/third/**", "linguist-vendored", True), ("kept.js", "linguist-generated", False),
                                    ("also.js", "linguist-generated", False), ("lib/", "linguist-vendored", True)])
        for path in ("dist/a.js", "web/build/b.js", "vendor/c.py", "x/vendor/y/z.go", "web/app.min.js",
                     "api/v1/x.pb.go", "gen/a/b.py", "third/lib.js"):
            with self.subTest(path):
                self.assertTrue(index.is_built(path, patterns))
        for path in ("src/a.js", "kept.js", "also.js", "lib/a.js", "x/third/lib.js", "src/gen/a.py", "distance.py"):
            with self.subTest(path):
                self.assertFalse(index.is_built(path, patterns))

    def test_the_last_line_that_matches_a_path_decides_each_linguist_attribute(self):
        rules = index.linguist_rules(
            "*.js linguist-vendored\nsrc/** -linguist-vendored\nsrc/old/** linguist-vendored\n"
            "gen/** linguist-generated\ngen/keep.py linguist-generated=false\ngen/mine.py !linguist-generated\n"
            "both.py linguist-vendored linguist-generated\nboth.py -linguist-generated\n")
        for path in ("lib/a.js", "src/old/a.js", "gen/x.py", "both.py"):  # both.py: still vendored
            with self.subTest(path):
                self.assertTrue(index.is_built(path, rules))
        for path in ("src/a.js", "src/b/c.js", "gen/keep.py", "gen/mine.py"):
            with self.subTest(path):
                self.assertFalse(index.is_built(path, rules))

    def test_a_pattern_without_a_slash_matches_the_name_at_any_depth_one_with_a_slash_from_the_root(self):
        self.assertTrue(index.attribute_matches("a/b/c.pb.go", "*.pb.go"))
        self.assertTrue(index.attribute_matches("gen/x/y.py", "gen/**"))
        self.assertFalse(index.attribute_matches("src/gen/y.py", "gen/**"))
        self.assertTrue(index.attribute_matches("third/a.js", "/third/**"))
        self.assertFalse(index.attribute_matches("lib/a.js", "lib/"))  # git applies no attribute to a directory's files
        self.assertFalse(index.attribute_matches("a/b.py", "a/*.js"))


class Repo(unittest.TestCase):
    def entry(self) -> dict:
        with tempfile.TemporaryDirectory() as tmp:
            return index.index_repo(Path(tmp), write(Path(tmp), REPO))

    def test_only_uncited_tests_are_listed_by_file_and_a_parametrized_citation_cites_its_test(self):
        entry = self.entry()
        self.assertEqual(entry["check_errors"], [])
        self.assertEqual(entry["uncited_tests"], {"pkgs/a/tests/test_parse.py": ["TestParse::test_writes"]})
        self.assertNotIn("tests", entry)
        statements = entry["specs"][0]["statements"]
        self.assertEqual([(s["line"], s["untested"], len(s["tests"])) for s in statements], [(5, False, 1), (7, True, 0)])
        self.assertEqual(entry["specs"][0]["features"], ["parser"])

    def test_modules_are_source_files_with_their_package_and_features_and_tests_are_not_modules(self):
        modules = {m["path"]: m for m in self.entry()["modules"]}
        self.assertEqual(sorted(modules), ["pkgs/a/src/parse.py", "pkgs/b/b.py"])
        self.assertEqual(modules["pkgs/a/src/parse.py"], {"path": "pkgs/a/src/parse.py", "package": "pkgs/a",
                                                          "features": ["parser", "everything"], "lines": 1})

    def test_test_support_and_generated_code_are_not_modules_and_no_test_id_is_lost(self):
        files = {**REPO, "pkgs/a/tests/helpers.py": "def make(): ...\n", "pkgs/a/conftest.py": "import pytest\n",
                 "pkgs/a/dist/built.py": "x = 1\n", "pkgs/a/src/gen.py": "y = 2\n",
                 ".gitattributes": "pkgs/a/src/gen.py linguist-generated\n"}
        with tempfile.TemporaryDirectory() as tmp:
            entry = index.index_repo(Path(tmp), write(Path(tmp), files))
        self.assertEqual(sorted(m["path"] for m in entry["modules"]), ["pkgs/a/src/parse.py", "pkgs/b/b.py"])
        self.assertEqual(entry["metrics"]["tests"], 2)

    def test_lines_are_counted_per_module_summed_per_package_and_per_repository(self):
        files = {**REPO, "pkgs/a/src/more.py": "a = 1\n\nb = 2\n", "tool.py": "print(1)\n"}
        with tempfile.TemporaryDirectory() as tmp:
            entry = index.index_repo(Path(tmp), write(Path(tmp), files))
        lines = {m["path"]: m["lines"] for m in entry["modules"]}
        self.assertEqual(lines, {"pkgs/a/src/more.py": 2, "pkgs/a/src/parse.py": 1, "pkgs/b/b.py": 0, "tool.py": 1})
        self.assertEqual({p["path"]: p["lines"] for p in entry["packages"]}, {"pkgs/a": 3, "pkgs/b": 0})
        # tool.py is in no package: it counts for the repository only
        self.assertEqual((entry["metrics"]["loc"], entry["metrics"]["loc_files"]), (4, 4))

    def test_a_feature_lives_in_the_smallest_unit_that_holds_its_files(self):
        homes = {f["id"]: f["home"] for f in self.entry()["features"]}
        self.assertEqual(homes["parser"], {"kind": "package", "path": "pkgs/a"})
        self.assertEqual(homes["everything"], {"kind": "repo", "path": "."})  # features.toml is outside every package
        spaces = [{"kind": "uv", "manifest": "pyproject.toml", "members": ["a", "b"]}]
        self.assertEqual(index.home(["a/x.py", "b/y.py"], ["a", "b"], spaces), {"kind": "workspace", "path": "pyproject.toml"})
        self.assertEqual(index.home(["a/x.py"], ["a"], spaces), {"kind": "module", "path": "a/x.py"})

    def test_the_metrics_count_features_statements_and_tests(self):
        self.assertEqual(self.entry()["metrics"], {
            "features": 2, "features_with_spec": 1, "features_without_spec": 1, "features_first_cut": 0, "specs": 1,
            "statements": 2,
            "statements_citing_tests": 1, "statements_untested": 1, "tests": 2, "tests_cited": 1, "tests_uncited": 1,
            "adrs": 0, "adrs_by_status": {}, "adrs_unnamed": 0, "loc": 1, "loc_files": 2})

    def test_a_first_cut_is_marked_and_counted_apart_from_the_features_without_a_spec(self):
        files = {**REPO, "features.toml": REPO["features.toml"] + "first_cut = true\n"}
        with tempfile.TemporaryDirectory() as tmp:
            entry = index.index_repo(Path(tmp), write(Path(tmp), files))
        self.assertEqual(entry["check_errors"], [])
        self.assertEqual([(f["id"], f["first_cut"]) for f in entry["features"]], [("parser", False), ("everything", True)])
        self.assertEqual((entry["metrics"]["features_without_spec"], entry["metrics"]["features_first_cut"]), (0, 1))

    def test_a_repository_without_a_registry_is_indexed_without_features(self):
        with tempfile.TemporaryDirectory() as tmp:
            entry = index.index_repo(Path(tmp), write(Path(tmp), {"test_a.py": "def test_x(): ...\n"}))
        self.assertFalse(entry["registry"])
        self.assertEqual((entry["features"], entry["metrics"]["tests_uncited"]), ([], 1))


class Decisions(unittest.TestCase):
    def entry(self) -> dict:
        with tempfile.TemporaryDirectory() as tmp:
            return index.index_repo(Path(tmp), write(Path(tmp), DECIDED))

    def by_path(self) -> dict[str, dict]:
        return {r["path"]: r for r in self.entry()["adrs"]}

    def test_every_markdown_file_under_a_docs_adr_directory_but_a_readme_is_a_record(self):
        entry = self.entry()
        self.assertEqual(entry["check_errors"], [])
        self.assertEqual([r["path"] for r in entry["adrs"]], [ABOS, BROKEN, SECOND, FIRST])
        for path in ("docs/adr/README.md", "docs/adr/index.qmd", "docs/adrs/0001-not.md",
                     "overview/tests/fixtures/adr/0001-fixture.md"):
            self.assertFalse(index.is_record(path), path)

    def test_status_and_date_come_from_the_front_matter_else_from_a_line_above_the_first_section(self):
        found = {p: (r["title"], r["status"], r["date"]) for p, r in self.by_path().items()}
        self.assertEqual(found, {
            FIRST: ("ADR-001: Parse first", "Superseded by ADR-002", "2026-12-01"),
            SECOND: ("ADR-002: Parse twice", "Accepted", "2026-12-02"),   # the front matter wins, unquoted
            ABOS: ("ADR-0001: Adopt EDAB", "Accepted", "2026-07-13"),     # a-bos: `-   **Status:**` lines
            BROKEN: ("", "", ""),                                         # below the first `## ` is not read
        })

    def test_supersession_links_resolve_from_the_record_s_directory_to_records_of_the_repository(self):
        found = {p: (r["supersedes"], r["superseded_by"]) for p, r in self.by_path().items()}
        self.assertEqual(found[SECOND], ([FIRST], []))
        self.assertEqual(found[FIRST], ([], [SECOND]))   # the anchor dropped; a URL and a missing file left out
        self.assertEqual(found[ABOS], ([], []))          # prose, not a link

    def relations(self, files: dict[str, str]) -> dict[str, tuple[list[str], list[str]]]:
        with tempfile.TemporaryDirectory() as tmp:
            found = write(Path(tmp), files)
            return {r["path"]: (r["supersedes"], r["superseded_by"]) for r in index.records(Path(tmp), found)}

    def test_supersession_is_closed_both_ways_when_only_one_record_states_it(self):
        old, new = "docs/adr/0010-old.md", "docs/adr/0011-new.md"
        found = self.relations({old: "# ADR-0010\n\n- **Status:** Accepted\n",
                                new: "# ADR-0011\n\n- **Supersedes:** [ADR-0010](0010-old.md)\n"})
        self.assertEqual(found, {old: ([], [new]), new: ([old], [])})
        found = self.relations({old: "# ADR-0010\n\n- **Superseded by:** [ADR-0011](0011-new.md)\n",
                                new: "# ADR-0011\n"})
        self.assertEqual(found, {old: ([], [new]), new: ([old], [])})

    def test_a_superseded_line_with_a_date_counts_like_superseded_by(self):
        old, new = "docs/adr/0010-old.md", "docs/adr/0011-new.md"
        found = self.relations({
            old: "# ADR-0010\n\n- **Superseded:** 2026-11-19 by [ADR-011](0011-new.md)\n", new: "# ADR-0011\n"})
        self.assertEqual(found, {old: ([], [new]), new: ([old], [])})

    def test_a_record_that_cannot_be_read_is_listed_with_empty_fields(self):
        empty = {"title": "", "status": "", "date": "", "supersedes": [], "superseded_by": []}
        self.assertEqual(index.record("docs/adr/0001-x.md", None, set()), {"path": "docs/adr/0001-x.md", **empty})
        self.assertEqual(self.by_path()[BROKEN], {"path": BROKEN, **empty})

    def test_a_feature_carries_the_records_it_names_and_the_metrics_count_them_by_status_and_unnamed(self):
        entry = self.entry()
        self.assertEqual({f["id"]: f["adrs"] for f in entry["features"]}, {"parser": [SECOND], "everything": []})
        m = entry["metrics"]
        self.assertEqual((m["adrs"], m["adrs_by_status"], m["adrs_unnamed"]),
                         (4, {"": 1, "Accepted": 2, "Superseded": 1}, 3))


def repo_of(endpoint: str) -> str:
    return endpoint.split("repo:")[1].split("+")[0]


RECORDED = REPO | {
    "scripts/checks/a_baseline.txt": "# grandfathered\n\nx/one.py\nx/two.py\n",
    "scripts/checks/b_baseline.txt": "# grandfathered\ny/three.py\n",
    "scripts/checks/b_baseline.txt.bak": "not a baseline\n",
    "docs/known-test-failures.tsv": "# header\n#\npkg\ttest_a\t#12\twhy\npkg\ttest_b\t#13\twhy\n",
    "docs/policies/infrastructure-not-in-code.md": ("# Infrastructure\n\ntext\n\n| Resource | Repository |\n|---|---|\n"
                                                     "| one | a |\n| two | b |\n\nNote: | not a row |\n"),
}


class Recorded(unittest.TestCase):
    def counts(self, files):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for path, text in files.items():
                (root / path).parent.mkdir(parents=True, exist_ok=True)
                (root / path).write_text(text)
            return index.nonconformances(root, sorted(files))

    def test_baselines_known_failures_and_infrastructure_are_counted_by_their_entries(self):
        self.assertEqual(self.counts(RECORDED), {"baseline_files": 2, "baseline_entries": 3, "known_test_failures": 2,
                                                 "infrastructure_not_in_code": 2})

    def test_a_repository_without_the_file_is_not_measured_rather_than_0(self):
        self.assertEqual(self.counts(REPO), {})

    def test_a_list_file_with_no_entries_counts_0(self):
        self.assertEqual(self.counts({"docs/known-test-failures.tsv": "# none\n"}), {"known_test_failures": 0})

    def test_a_count_records_where_it_last_moved_and_keeps_it_while_it_stays(self):
        old = {"metrics": {"statements_untested": 2, "known_test_failures": 1, "baseline_entries": 5}, "changes": {}}
        new = {"metrics": {"statements_untested": 3, "known_test_failures": 1, "baseline_entries": 5,
                           "infrastructure_not_in_code": 4}}
        moved = index.changes(old, new, NOW)
        self.assertEqual(moved, {"statements_untested": {"from": 2, "on": "2026-12-08"}})  # new count: nothing to compare
        again = index.changes({**new, "changes": moved}, {"metrics": dict(new["metrics"])}, NOW.replace(day=9))
        self.assertEqual(again, {"statements_untested": {"from": 2, "on": "2026-12-08"}})
        self.assertEqual(index.changes(None, new, NOW), {})

    def test_a_count_that_is_no_longer_measured_has_no_move(self):
        old = {"metrics": {"known_test_failures": 1}, "changes": {"known_test_failures": {"from": 0, "on": "2026-12-01"}}}
        self.assertEqual(index.changes(old, {"metrics": {}}, NOW), {})

    def test_the_index_entry_carries_the_counts_and_their_changes(self):
        def api(*args):
            endpoint = args[-1]
            if endpoint.endswith(f"/tarball/{SHA}"):
                return tarball(RECORDED)
            if endpoint.endswith("/commits/main"):
                return SHA.encode()
            if endpoint.startswith("search/"):
                return json.dumps({"total_count": 1}).encode()
            return json.dumps({"default_branch": "main"}).encode()
        with tempfile.TemporaryDirectory() as tmp:
            old = {"repos": {"jan-ru/a": {"checked_at": "x", "metrics": {"statements_untested": 0, "known_test_failures": 1}}}}
            (Path(tmp) / index.OUTPUT).write_text(json.dumps(old))
            entry = index.build(["jan-ru/a"], Path(tmp), api, NOW)["repos"]["jan-ru/a"]
        self.assertEqual(entry["metrics"]["baseline_entries"], 3)
        self.assertEqual(entry["changes"], {"statements_untested": {"from": 0, "on": "2026-12-08"},
                                            "known_test_failures": {"from": 1, "on": "2026-12-08"}})


class Build(unittest.TestCase):
    def api(self, broken: set[str], files: dict[str, str] = REPO):
        def call(*args: str) -> bytes:
            endpoint = args[-1]
            repo = repo_of(endpoint) if endpoint.startswith("search/") else "/".join(endpoint.split("/")[1:3])
            if repo in broken:
                raise RuntimeError(f"cannot read {repo}")
            if endpoint.endswith(f"/tarball/{SHA}"):
                return tarball(files)
            if endpoint.endswith("/commits/main"):
                self.assertEqual(args[:2], ("-H", "Accept: application/vnd.github.sha"))
                return SHA.encode()
            if endpoint.startswith("search/issues"):
                self.assertIn(f"repo:{repo_of(endpoint)}+type:issue+state:open", endpoint)
                if repo_of(endpoint) == "jan-ru/b":
                    raise RuntimeError("rate limited")
                if repo_of(endpoint) == "jan-ru/partial":
                    return json.dumps({"total_count": 0, "incomplete_results": True}).encode()
                return json.dumps({"total_count": 5}).encode()
            return json.dumps({"default_branch": "main", "private": repo == "jan-ru/b"}).encode()
        return call

    def test_each_repository_is_indexed_at_its_default_branch_head_with_totals(self):
        with tempfile.TemporaryDirectory() as tmp:
            data = index.build(["jan-ru/a", "jan-ru/b"], Path(tmp), self.api(set()), NOW)
        self.assertEqual((data["version"], data["generated_at"]), (3, "2026-12-08T06:30:00Z"))
        a = data["repos"]["jan-ru/a"]
        self.assertEqual((a["branch"], a["commit"], a["checked_at"]), ("main", SHA, "2026-12-08T06:30:00Z"))
        self.assertEqual(data["metrics"]["tests"], 4)
        self.assertEqual((data["metrics"]["loc"], data["metrics"]["loc_files"]), (2, 4))  # 1 line in 2 files, twice

    def test_a_kept_entry_from_before_the_size_adds_nothing_to_the_totals(self):
        with tempfile.TemporaryDirectory() as tmp:
            old = {"repos": {"jan-ru/b": {"checked_at": "2026-12-07T06:30:00Z", "metrics": {"tests": 7}}}}
            (Path(tmp) / index.OUTPUT).write_text(json.dumps(old))
            data = index.build(["jan-ru/a", "jan-ru/b"], Path(tmp), self.api({"jan-ru/b"}), NOW)
        self.assertNotIn("loc", data["repos"]["jan-ru/b"]["metrics"])
        self.assertEqual(data["metrics"]["loc"], 1)

    def test_each_repository_records_its_open_issues_and_one_that_cannot_be_counted_leaves_it_out(self):
        with tempfile.TemporaryDirectory() as tmp:
            data = index.build(["jan-ru/a", "jan-ru/b"], Path(tmp), self.api(set()), NOW)
        self.assertEqual(data["repos"]["jan-ru/a"]["metrics"]["open_issues"], 5)
        self.assertNotIn("open_issues", data["repos"]["jan-ru/b"]["metrics"])  # not 0
        self.assertNotIn("error", data["repos"]["jan-ru/b"])

    def test_an_incomplete_search_answer_is_not_a_count(self):
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stderr(io.StringIO()) as err:
            data = index.build(["jan-ru/partial"], Path(tmp), self.api(set()), NOW)
        self.assertNotIn("open_issues", data["repos"]["jan-ru/partial"]["metrics"])
        self.assertIn("jan-ru/partial: open issues not counted", err.getvalue())

    def test_a_kept_entry_drops_its_open_issues(self):
        with tempfile.TemporaryDirectory() as tmp:
            old = {"repos": {"jan-ru/b": {"checked_at": "2026-12-07T06:30:00Z", "metrics": {"tests": 7, "open_issues": 9}}}}
            (Path(tmp) / index.OUTPUT).write_text(json.dumps(old))
            data = index.build(["jan-ru/b"], Path(tmp), self.api({"jan-ru/b"}), NOW)
        self.assertEqual(data["repos"]["jan-ru/b"]["metrics"], {"tests": 7})

    def test_the_index_records_whether_each_repository_is_private(self):
        with tempfile.TemporaryDirectory() as tmp:
            data = index.build(["jan-ru/a", "jan-ru/b"], Path(tmp), self.api(set()), NOW)
        self.assertEqual([data["repos"][r]["private"] for r in ("jan-ru/a", "jan-ru/b")], [False, True])

    def test_an_unreadable_repository_keeps_its_last_entry_and_says_why(self):
        with tempfile.TemporaryDirectory() as tmp:
            old = {"repos": {"jan-ru/b": {"checked_at": "2026-12-07T06:30:00Z", "metrics": {"tests": 7}}}}
            (Path(tmp) / index.OUTPUT).write_text(json.dumps(old))
            data = index.build(["jan-ru/a", "jan-ru/b", "jan-ru/c"], Path(tmp), self.api({"jan-ru/b", "jan-ru/c"}), NOW)
        self.assertEqual(data["repos"]["jan-ru/b"], {"checked_at": "2026-12-07T06:30:00Z", "metrics": {"tests": 7},
                                                     "error": "cannot read jan-ru/b"})
        self.assertEqual(data["repos"]["jan-ru/c"], {"checked_at": None, "error": "cannot read jan-ru/c"})
        self.assertEqual(data["metrics"]["tests"], 2 + 7)

    def test_the_totals_count_the_records_of_every_repository_by_status(self):
        with tempfile.TemporaryDirectory() as tmp:
            old = {"repos": {"jan-ru/b": {"checked_at": "2026-12-07T06:30:00Z", "metrics": {"tests": 7}}}}
            (Path(tmp) / index.OUTPUT).write_text(json.dumps(old))
            data = index.build(["jan-ru/a", "jan-ru/b", "jan-ru/c"], Path(tmp), self.api({"jan-ru/b"}, DECIDED), NOW)
        m = data["metrics"]
        self.assertEqual(data["version"], 3)
        self.assertEqual((m["adrs"], m["adrs_unnamed"]), (8, 6))   # jan-ru/b's kept entry predates records: 0
        self.assertEqual(m["adrs_by_status"], {"": 2, "Accepted": 4, "Superseded": 2})

    def test_the_repositories_are_those_the_dependency_graph_reads(self):
        repos = index.repositories(index.ROOT)
        self.assertIn("jan-ru/control-tower", repos)  # the collector, also a source
        self.assertIn("jan-ru/.github", repos)  # dependencies.toml's repos
        self.assertIn("jan-ru/finance-tools", repos)  # a source
        self.assertEqual(len(repos), len(set(repos)))


if __name__ == "__main__":
    unittest.main()
