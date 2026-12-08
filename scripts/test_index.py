"""Tests for scripts/index.py. Standard library only, no network: python3 -m unittest discover -s scripts"""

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


class Repo(unittest.TestCase):
    def entry(self) -> dict:
        with tempfile.TemporaryDirectory() as tmp:
            return index.index_repo(Path(tmp), write(Path(tmp), REPO))

    def test_features_specs_and_tests_are_joined_and_a_parametrized_citation_cites_its_test(self):
        entry = self.entry()
        self.assertEqual(entry["check_errors"], [])
        self.assertEqual(entry["tests"], [{"id": "pkgs/a/tests/test_parse.py::TestParse::test_reads", "cited": True},
                                          {"id": "pkgs/a/tests/test_parse.py::TestParse::test_writes", "cited": False}])
        statements = entry["specs"][0]["statements"]
        self.assertEqual([(s["line"], s["untested"], len(s["tests"])) for s in statements], [(5, False, 1), (7, True, 0)])
        self.assertEqual(entry["specs"][0]["features"], ["parser"])

    def test_modules_are_source_files_with_their_package_and_features_and_tests_are_not_modules(self):
        modules = {m["path"]: m for m in self.entry()["modules"]}
        self.assertEqual(sorted(modules), ["pkgs/a/src/parse.py", "pkgs/b/b.py"])
        self.assertEqual(modules["pkgs/a/src/parse.py"], {"path": "pkgs/a/src/parse.py", "package": "pkgs/a",
                                                          "features": ["parser", "everything"]})

    def test_a_feature_lives_in_the_smallest_unit_that_holds_its_files(self):
        homes = {f["id"]: f["home"] for f in self.entry()["features"]}
        self.assertEqual(homes["parser"], {"kind": "package", "path": "pkgs/a"})
        self.assertEqual(homes["everything"], {"kind": "repo", "path": "."})  # features.toml is outside every package
        spaces = [{"kind": "uv", "manifest": "pyproject.toml", "members": ["a", "b"]}]
        self.assertEqual(index.home(["a/x.py", "b/y.py"], ["a", "b"], spaces), {"kind": "workspace", "path": "pyproject.toml"})
        self.assertEqual(index.home(["a/x.py"], ["a"], spaces), {"kind": "module", "path": "a/x.py"})

    def test_the_metrics_count_features_statements_and_tests(self):
        self.assertEqual(self.entry()["metrics"], {
            "features": 2, "features_with_spec": 1, "features_without_spec": 1, "specs": 1, "statements": 2,
            "statements_citing_tests": 1, "statements_untested": 1, "tests": 2, "tests_cited": 1, "tests_uncited": 1})

    def test_a_repository_without_a_registry_is_indexed_without_features(self):
        with tempfile.TemporaryDirectory() as tmp:
            entry = index.index_repo(Path(tmp), write(Path(tmp), {"test_a.py": "def test_x(): ...\n"}))
        self.assertFalse(entry["registry"])
        self.assertEqual((entry["features"], entry["metrics"]["tests_uncited"]), ([], 1))


class Build(unittest.TestCase):
    def api(self, broken: set[str]):
        def call(*args: str) -> bytes:
            endpoint = args[-1]
            repo = "/".join(endpoint.split("/")[1:3])
            if repo in broken:
                raise RuntimeError(f"cannot read {repo}")
            if endpoint.endswith(f"/tarball/{SHA}"):
                return tarball(REPO)
            if endpoint.endswith("/commits/main"):
                self.assertEqual(args[:2], ("-H", "Accept: application/vnd.github.sha"))
                return SHA.encode()
            return json.dumps({"default_branch": "main"}).encode()
        return call

    def test_each_repository_is_indexed_at_its_default_branch_head_with_totals(self):
        with tempfile.TemporaryDirectory() as tmp:
            data = index.build(["jan-ru/a", "jan-ru/b"], Path(tmp), self.api(set()), NOW)
        self.assertEqual((data["version"], data["generated_at"]), (1, "2026-12-08T06:30:00Z"))
        a = data["repos"]["jan-ru/a"]
        self.assertEqual((a["branch"], a["commit"], a["checked_at"]), ("main", SHA, "2026-12-08T06:30:00Z"))
        self.assertEqual(data["metrics"]["tests"], 4)

    def test_an_unreadable_repository_keeps_its_last_entry_and_says_why(self):
        with tempfile.TemporaryDirectory() as tmp:
            old = {"repos": {"jan-ru/b": {"checked_at": "2026-12-07T06:30:00Z", "metrics": {"tests": 7}}}}
            (Path(tmp) / index.OUTPUT).write_text(json.dumps(old))
            data = index.build(["jan-ru/a", "jan-ru/b", "jan-ru/c"], Path(tmp), self.api({"jan-ru/b", "jan-ru/c"}), NOW)
        self.assertEqual(data["repos"]["jan-ru/b"], {"checked_at": "2026-12-07T06:30:00Z", "metrics": {"tests": 7},
                                                     "error": "cannot read jan-ru/b"})
        self.assertEqual(data["repos"]["jan-ru/c"], {"checked_at": None, "error": "cannot read jan-ru/c"})
        self.assertEqual(data["metrics"]["tests"], 2 + 7)

    def test_the_repositories_are_those_the_dependency_graph_reads(self):
        repos = index.repositories(index.ROOT)
        self.assertIn("jan-ru/control-tower", repos)  # the collector, also a source
        self.assertIn("jan-ru/.github", repos)  # dependencies.toml's repos
        self.assertIn("jan-ru/finance-tools", repos)  # a source
        self.assertEqual(len(repos), len(set(repos)))


if __name__ == "__main__":
    unittest.main()
