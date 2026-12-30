"""Tests for scripts/dependencies.py and the report's Dependencies section. Standard library only:
python3 -m unittest discover -s scripts"""

import json
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

import dependencies as dep
import github
import report_dependencies

NOW = datetime(2026, 12, 7, 6, 30, tzinfo=timezone.utc)
KNOWN = {r.lower(): r for r in ("jan-ru/.github", "jan-ru/businessglossary", "jan-ru/finance-tools", "jan-ru/my-svelte-app")}
OWNERS = {"jan-ru"}


class Parsing(unittest.TestCase):
    def test_github_repo_reads_https_ssh_and_npm_urls(self):
        self.assertEqual(dep.github_repo("git+https://github.com/jan-ru/businessglossary@v0.1.0"), "jan-ru/businessglossary")
        self.assertEqual(dep.github_repo("git@github.com:jan-ru/finance-tools.git"), "jan-ru/finance-tools")
        self.assertEqual(dep.github_repo("github:jan-ru/my-svelte-app#main"), "jan-ru/my-svelte-app")
        self.assertEqual(dep.github_repo("https://github.com/jan-ru/.github"), "jan-ru/.github")
        self.assertIsNone(dep.github_repo("^1.2.3"))

    def test_uses_tells_reusable_workflows_from_actions_and_skips_local_and_docker(self):
        text = """
jobs:
  release:
    uses: jan-ru/.github/.github/workflows/release.yml@ecd9937 # 2026.11.22
  build:
    steps:
      - uses: actions/checkout@v6
      - uses: "jan-ru/shared-actions/setup@v1"
      - uses: ./.github/actions/gitleaks
      - uses: docker://alpine:3
"""
        self.assertEqual(list(dep.from_uses(text)), [("jan-ru/.github", "workflow"), ("actions/checkout", "action"),
                                                    ("jan-ru/shared-actions", "action")])

    def test_package_json_reads_github_specs_in_every_dependency_section(self):
        text = json.dumps({"dependencies": {"a": "github:jan-ru/x", "b": "^1.0.0", "@s/c": "workspace:*"},
                           "devDependencies": {"d": "jan-ru/y#v2", "e": "git+ssh://git@github.com/jan-ru/z.git"},
                           "scripts": {"build": "jan-ru/not-a-dependency"}})
        self.assertEqual(sorted(dep.from_package_json(text)), ["jan-ru/x", "jan-ru/y", "jan-ru/z"])

    def test_pyproject_reads_dependencies_groups_and_uv_sources(self):
        text = """
[project]
dependencies = ["pydantic>=2", "businessglossary @ git+https://github.com/jan-ru/businessglossary@v0.1.0"]
[project.optional-dependencies]
x = ["a @ git+https://github.com/jan-ru/a"]
[dependency-groups]
dev = ["b @ git+https://github.com/jan-ru/b"]
[tool.uv.sources]
c = { git = "https://github.com/jan-ru/c", tag = "v1" }
[project.urls]
Homepage = "https://github.com/jan-ru/not-a-dependency"
"""
        self.assertEqual(sorted(dep.from_pyproject(text)), ["jan-ru/a", "jan-ru/b", "jan-ru/businessglossary", "jan-ru/c"])

    def test_requirements_skip_comments(self):
        text = "# git+https://github.com/jan-ru/old\nrequests==2\ngit+https://github.com/jan-ru/new@v1  # pinned\n"
        self.assertEqual(list(dep.from_requirements(text)), ["jan-ru/new"])

    def test_gitmodules_read_url_lines_only(self):
        text = '[submodule "vendor/x"]\n\tpath = vendor/x\n\turl = https://github.com/jan-ru/x.git\n'
        self.assertEqual(list(dep.from_gitmodules(text)), ["jan-ru/x"])

    def test_parser_for_picks_the_files_that_state_dependencies(self):
        for path in (".github/workflows/ci.yml", ".github/workflows/x.yaml", ".github/actions/g/action.yml", "action.yaml",
                     "package.json", "apps/web/package.json", "pyproject.toml", "requirements-dev.txt", ".gitmodules"):
            self.assertIsNotNone(dep.parser_for(path), path)
        for path in ("README.md", ".github/workflows/sub/x.yml", "docs/workflows.yml", "requirements.in", "package-lock.json"):
            self.assertIsNone(dep.parser_for(path), path)


class FoundEdges(unittest.TestCase):
    def test_keeps_only_the_maintainers_other_repositories_in_the_configs_spelling(self):
        files = {
            ".github/workflows/release.yml": "uses: Jan-Ru/.GitHub/.github/workflows/release.yml@abc\n"
                                             "- uses: actions/checkout@v6\n- uses: jan-ru/my-svelte-app/x@v1\n",
            "pyproject.toml": '[project]\ndependencies = ["bg @ git+https://github.com/jan-ru/businessglossary"]\n',
        }
        edges = dep.found_edges("jan-ru/my-svelte-app", files, KNOWN, OWNERS, "https://github.com/jan-ru/my-svelte-app/blob/main")
        self.assertEqual([(e.target, e.kind, e.detail) for e in edges],
                         [("jan-ru/.github", "workflow", ".github/workflows/release.yml"),
                          ("jan-ru/businessglossary", "python", "pyproject.toml")])
        self.assertEqual(edges[0].url, "https://github.com/jan-ru/my-svelte-app/blob/main/.github/workflows/release.yml")

    def test_an_unknown_repository_of_the_same_owner_is_kept(self):
        edges = dep.found_edges("jan-ru/a", {"package.json": '{"dependencies": {"x": "github:jan-ru/new-lib"}}'}, KNOWN, OWNERS)
        self.assertEqual([e.target for e in edges], ["jan-ru/new-lib"])

    def test_an_unparsable_manifest_states_nothing(self):
        files = {"package.json": "{", "pyproject.toml": "[project", ".github/workflows/ci.yml": "uses: jan-ru/.github/w.yml@x"}
        self.assertEqual([e.target for e in dep.found_edges("jan-ru/a", files, KNOWN, OWNERS)], ["jan-ru/.github"])


def fake_api(trees: dict[str, dict[str, str]], failing: set[str] = frozenset()):
    """gh api over in-memory repositories: {repo: {path: text}}; a repo in failing answers 404."""
    calls = []

    def api(*args: str) -> bytes:
        endpoint = args[-1]
        calls.append(endpoint)
        repo = "/".join(endpoint.split("/")[1:3])
        if repo in failing:
            raise github.GhError(1, ["gh", "api", endpoint], b"", b"HTTP 404")
        files = trees[repo]
        if endpoint == f"repos/{repo}":
            return json.dumps({"default_branch": "main"}).encode()
        if "/git/trees/" in endpoint:
            return json.dumps({"tree": [{"path": p, "type": "blob"} for p in files] + [{"path": "src", "type": "tree"}]}).encode()
        path = endpoint.split("/contents/", 1)[1].split("?", 1)[0]
        return files[path].encode()

    api.calls = calls
    return api


class Build(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.history = Path(self.tmp.name)
        self.config = {"collector": "jan-ru/control-tower", "repos": ["jan-ru/businessglossary"],
                       "edge": [{"from": "jan-ru/my-svelte-app", "to": "jan-ru/finance-tools", "label": "follows its LOGGING.md"},
                                {"from": "jan-ru/finance-tools", "to": "jan-ru/businessglossary", "label": "uses its terms"}]}
        self.trees = {
            "jan-ru/my-svelte-app": {".github/workflows/r.yml": "uses: jan-ru/.github/.github/workflows/release.yml@a\n",
                                     "README.md": "jan-ru/finance-tools"},
            "jan-ru/finance-tools": {"pyproject.toml": '[project]\ndependencies = ["b @ git+https://github.com/jan-ru/businessglossary"]\n'},
            "jan-ru/businessglossary": {}, "jan-ru/control-tower": {},
        }

    def tearDown(self):
        self.tmp.cleanup()

    def build(self, api):
        return dep.build(["jan-ru/my-svelte-app", "jan-ru/finance-tools"], self.config, self.history, api, NOW)

    def test_found_collected_declared_and_redundant(self):
        (self.history / "jan-ru/my-svelte-app").mkdir(parents=True)
        (self.history / "jan-ru/my-svelte-app/advisories.json").write_text("{}")
        api = fake_api(self.trees)
        data = self.build(api)
        self.assertEqual(list(data["repos"]), ["jan-ru/my-svelte-app", "jan-ru/finance-tools", "jan-ru/businessglossary",
                                               "jan-ru/control-tower"])
        self.assertEqual([e["target"] for e in data["repos"]["jan-ru/my-svelte-app"]["edges"]], ["jan-ru/.github"])
        self.assertNotIn("repos/jan-ru/my-svelte-app/contents/README.md?ref=main", api.calls)  # only files that state edges
        self.assertEqual([(e["target"], e["detail"]) for e in data["collected"]],
                         [("jan-ru/my-svelte-app", "metrics.json, sbom.cdx.json"), ("jan-ru/finance-tools", "metrics.json")])
        self.assertEqual(len(data["declared"]), 2)
        self.assertEqual([(e["source"], e["target"]) for e in data["redundant"]], [("jan-ru/finance-tools", "jan-ru/businessglossary")])

    def test_a_deploy_is_checked_against_the_workflows_of_its_repository(self):
        self.config["deploy"] = [
            {"repo": "jan-ru/my-svelte-app", "target": "Vercel", "what": "the app", "workflow": ".github/workflows/r.yml"},
            {"repo": "jan-ru/finance-tools", "target": "Coolify", "what": "images", "workflow": ".github/workflows/gone.yml"},
            {"repo": "jan-ru/elsewhere", "target": "Cloudflare Pages", "what": "docs", "workflow": ".github/workflows/d.yml"}]
        data = self.build(fake_api(self.trees))
        self.assertEqual(data["repos"]["jan-ru/my-svelte-app"]["workflows"], [".github/workflows/r.yml"])
        self.assertEqual([(d["repo"], d["target"], d["found"]) for d in data["deploys"]],
                         [("jan-ru/elsewhere", "Cloudflare Pages", None), ("jan-ru/finance-tools", "Coolify", False),
                          ("jan-ru/my-svelte-app", "Vercel", True)])
        self.assertEqual(data["deploys"][2]["url"], "https://github.com/jan-ru/my-svelte-app/blob/HEAD/.github/workflows/r.yml")

    def test_a_file_that_does_not_parse_is_told_to_who_asks_and_costs_no_other(self):
        files = {"a/package.json": "{", "b/package.json": "[]", "c/pyproject.toml": "=", "requirements.txt": "git+https://github.com/jan-ru/b"}
        unparsed = []
        edges = dep.found_edges("jan-ru/a", files, KNOWN, OWNERS, unparsed=unparsed)
        self.assertEqual([e.target for e in edges], ["jan-ru/b"])
        self.assertEqual(unparsed, ["a/package.json", "b/package.json", "c/pyproject.toml"])

    def test_an_unreadable_repository_keeps_its_last_workflows_for_the_deploy_check(self):
        self.config["deploy"] = [{"repo": "jan-ru/my-svelte-app", "target": "Vercel", "what": "the app",
                                  "workflow": ".github/workflows/r.yml"}]
        (self.history / dep.OUTPUT).write_text(json.dumps(self.build(fake_api(self.trees))))
        data = self.build(fake_api(self.trees, {"jan-ru/my-svelte-app"}))
        self.assertIn("error", data["repos"]["jan-ru/my-svelte-app"])
        self.assertEqual(data["deploys"][0]["found"], True)

    def test_the_collector_as_a_source_gets_no_edge_to_itself(self):
        edges = dep.collected_edges("jan-ru/control-tower", ["jan-ru/a", "jan-ru/control-tower"], set())
        self.assertEqual([e.target for e in edges], ["jan-ru/a"])

    def test_an_unreadable_repository_keeps_its_last_edges_and_date(self):
        first = self.build(fake_api(self.trees))
        (self.history / dep.OUTPUT).write_text(json.dumps(first))
        later = datetime(2026, 12, 8, tzinfo=timezone.utc)
        data = dep.build(["jan-ru/my-svelte-app", "jan-ru/finance-tools"], self.config, self.history,
                         fake_api(self.trees, {"jan-ru/finance-tools"}), later)
        kept = data["repos"]["jan-ru/finance-tools"]
        self.assertIn("HTTP 404", kept["error"])
        self.assertEqual(kept["checked_at"], "2026-12-07T06:30:00Z")
        self.assertEqual([e["target"] for e in kept["edges"]], ["jan-ru/businessglossary"])
        self.assertEqual(data["repos"]["jan-ru/my-svelte-app"]["checked_at"], "2026-12-08T00:00:00Z")

    def test_a_truncated_tree_is_an_error_not_a_partial_answer(self):
        api = fake_api(self.trees)

        def truncated(*args):
            if "/git/trees/" in args[-1]:
                return json.dumps({"tree": [], "truncated": True}).encode()
            return api(*args)

        self.assertIn("too large", self.build(truncated)["repos"]["jan-ru/finance-tools"]["error"])


class Section(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.history = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_no_file_no_section(self):
        self.assertEqual(report_dependencies.dependencies_section(self.history), [])

    def test_solid_for_found_and_collected_dashed_for_declared_with_notes(self):
        config = {"collector": "jan-ru/control-tower",
                  "edge": [{"from": "jan-ru/my-svelte-app", "to": "jan-ru/finance-tools", "label": 'follows "LOGGING.md"',
                            "url": "https://example.test/logging"}]}
        trees = {"jan-ru/my-svelte-app": {".github/workflows/r.yml": "uses: jan-ru/.github/.github/workflows/release.yml@a\n"},
                 "jan-ru/control-tower": {}}
        data = dep.build(["jan-ru/my-svelte-app", "jan-ru/finance-tools"], config, self.history,
                         fake_api(trees, {"jan-ru/finance-tools"}), NOW)
        (self.history / dep.OUTPUT).write_text(json.dumps(data))
        text = "\n".join(report_dependencies.dependencies_section(self.history))
        self.assertIn('n0[".github"]', text)  # one owner: names only
        self.assertIn('-- "reusable workflow" -->', text)
        self.assertIn('-- "collects metrics.json" -->', text)
        self.assertIn('-. "follows #quot;LOGGING.md#quot;" .->', text)
        self.assertIn("**jan-ru/finance-tools** could not be read", text)
        self.assertIn("| jan-ru/my-svelte-app | jan-ru/finance-tools | declared: follows \"LOGGING.md\" | "
                      "`dependencies.toml` · [source](https://example.test/logging) |", text)
        self.assertIn("[`.github/workflows/r.yml`](https://github.com/jan-ru/my-svelte-app/blob/main/.github/workflows/r.yml)", text)

    def test_deploy_targets_are_a_subgraph_with_thick_arrows_a_table_and_a_note_when_the_workflow_is_gone(self):
        config = {"collector": "jan-ru/control-tower",
                  "deploy": [{"repo": "jan-ru/my-svelte-app", "target": "Cloudflare Pages", "what": "API docs",
                              "workflow": ".github/workflows/r.yml"},
                             {"repo": "jan-ru/my-svelte-app", "target": "Vercel", "what": "the app",
                              "workflow": ".github/workflows/gone.yml"},
                             {"repo": "jan-ru/cap-tools", "target": "Cloudflare Pages", "what": "docs",
                              "workflow": ".github/workflows/r.yml"}]}
        trees = {"jan-ru/my-svelte-app": {".github/workflows/r.yml": "on: push\n"}, "jan-ru/control-tower": {}}
        data = dep.build(["jan-ru/my-svelte-app"], config, self.history, fake_api(trees), NOW)
        (self.history / dep.OUTPUT).write_text(json.dumps(data))
        text = "\n".join(report_dependencies.dependencies_section(self.history))
        self.assertIn('n0["cap-tools"]', text)  # a repository named only by a deploy is a node
        self.assertIn('subgraph deploy_targets["Deploy targets"]', text)
        self.assertIn('t0(["Cloudflare Pages"])', text)
        self.assertIn('n0 == "docs" ==> t0', text)
        self.assertIn('== "the app" ==> t1', text)
        self.assertIn("my-svelte-app deploys to Vercel through `.github/workflows/gone.yml`, which it no longer has", text)
        self.assertIn("| jan-ru/my-svelte-app | Vercel | the app | [`.github/workflows/gone.yml`]"
                      "(https://github.com/jan-ru/my-svelte-app/blob/HEAD/.github/workflows/gone.yml) (missing) |", text)
        self.assertNotIn("cap-tools deploys", text)  # never read: not checked, no note

    def test_no_deploys_no_subgraph(self):
        data = dep.build([], {"collector": "jan-ru/control-tower"}, self.history, fake_api({"jan-ru/control-tower": {}}), NOW)
        (self.history / dep.OUTPUT).write_text(json.dumps(data))
        text = "\n".join(report_dependencies.dependencies_section(self.history))
        self.assertNotIn("Deploy targets", text)
        self.assertNotIn("thick", text)

    def test_the_real_config_parses(self):
        import tomllib
        config = tomllib.loads((dep.ROOT / "dependencies.toml").read_text(encoding="utf-8"))
        self.assertIn("/", config["collector"])
        for e in dep.declared_edges(config):
            self.assertTrue(e.source and e.target and e.detail, e)
        for d in config["deploy"]:
            self.assertTrue(d["repo"] and d["target"] and d["what"], d)
            self.assertTrue(dep.is_workflow(d["workflow"]), d)


if __name__ == "__main__":
    unittest.main()
