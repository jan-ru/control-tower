"""Tests for scripts/third_party.py. Standard library only:  python3 -m unittest discover -s scripts"""

import json
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

import report_dependencies
import third_party

NOW = datetime(2026, 12, 15, 6, 30, tzinfo=timezone.utc)
SOURCES = [{"repo": "jan-ru/my-svelte-app"}, {"repo": "jan-ru/finance-tools"}, {"repo": "jan-ru/businessglossary"}]


def dep(name, version, footprint, ecosystem="npm", scope="runtime") -> dict:
    return {"name": name, "version": version, "ecosystem": ecosystem, "scope": scope, "footprint": footprint}


class Page(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.history = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def store(self, repo, releases, totals):
        (self.history / repo).mkdir(parents=True, exist_ok=True)
        (self.history / repo / "components.json").write_text(json.dumps(
            {"repo": repo, "checked_at": "2026-12-15T06:30:00Z", "releases": releases, "totals": totals}))

    def page(self) -> str:
        return third_party.render(self.history, SOURCES, NOW)

    def fill(self):
        self.store("jan-ru/my-svelte-app", [{
            "tag": "2026.12.09", "graph": True, "totals": {"direct": 2, "transitive": 3, "all": 5},
            "direct": [dep("effect", "4.1.5", 3), dep("@sveltejs/kit", "3.5.0", 2, scope="dev")],
            "components": ["pkg:npm/%40sveltejs/kit@3.5.0", "pkg:npm/effect@4.1.5", "pkg:npm/semver@6.3.1",
                           "pkg:npm/semver@7.7.0", "pkg:npm/tslib@2.8.1"]}],
            [{"tag": "2026.12.09", "published_at": "2026-12-09T00:00:00Z", "direct": 2, "transitive": 3, "all": 5},
             {"tag": "2026.12.08", "published_at": "2026-12-08T00:00:00Z", "all": 4}])
        self.store("jan-ru/finance-tools", [
            {"artifact": "finance", "tag": "2026.12.14", "graph": False, "totals": {"all": 336},
             "components": ["pkg:npm/effect@4.1.5"]},
            {"artifact": "education", "tag": "2026.12.06", "graph": True, "totals": {"direct": 2, "transitive": 0, "all": 2},
             "direct": [dep("effect", "4.0.0", 1), dep("pydantic", "2.0", 1, ecosystem="pypi")],
             "components": ["pkg:npm/effect@4.0.0", "pkg:pypi/pydantic@2.0"]}],
            [{"artifact": "finance", "tag": "2026.12.14", "published_at": "2026-12-14T00:00:00Z", "all": 336},
             {"artifact": "education", "tag": "2026.12.06", "published_at": "2026-12-06T00:00:00Z",
              "direct": 2, "transitive": 0, "all": 2}])
        self.store("jan-ru/businessglossary", [{
            "tag": "v0.1.3", "graph": True, "totals": {"direct": 1, "transitive": 0, "all": 1},
            "direct": [dep("pydantic", "2.0", 1, ecosystem="pypi")], "components": ["pkg:pypi/pydantic@2.0"]}],
            [{"tag": "v0.1.3", "published_at": "2026-12-01T00:00:00Z", "direct": 1, "transitive": 0, "all": 1}])

    def test_direct_dependencies_per_artifact_in_footprint_order(self):
        self.fill()
        text = self.page()
        self.assertIn("### my-svelte-app @ 2026.12.09", text)
        self.assertIn("| Package | Version | Ecosystem | Scope | Footprint |", text)
        self.assertLess(text.index("| effect | 4.1.5 | npm | runtime | 3 |"), text.index("| @sveltejs/kit | 3.5.0 | npm | dev | 2 |"))
        self.assertIn("2 direct, 3 transitive, 5 in all.", text)

    def test_an_sbom_without_a_graph_shows_its_total(self):
        self.fill()
        self.assertIn("### finance-tools · finance @ 2026.12.14", self.page())
        self.assertIn("No dependency graph in its SBOM: 336 components in all.", self.page())

    def test_drift_marks_only_differing_versions_and_lists_them_first(self):
        self.fill()
        text = self.page()
        self.assertIn("| | Package | my-svelte-app | finance-tools · education | businessglossary |", text)
        effect = "| ⚠ | effect (npm) | 4.1.5 | 4.0.0 | |"
        pydantic = "| | pydantic (pypi) | | 2.0 | 2.0 |"
        self.assertIn(effect, text)
        self.assertIn(pydantic, text)
        self.assertLess(text.index(effect), text.index(pydantic))
        self.assertNotIn("@sveltejs/kit (npm) |", text)  # direct in one artifact only

    def test_several_versions_inside_one_artifact(self):
        self.fill()
        self.assertIn("- **my-svelte-app**: semver (npm) 6.3.1, 7.7.0", self.page())

    def test_totals_newest_first_with_not_measured(self):
        self.fill()
        text = self.page()
        self.assertIn("| 2026.12.09 | 2026-12-09 | 2 | 3 | 5 |", text)
        self.assertIn("| 2026.12.08 | 2026-12-08 | _not measured_ | _not measured_ | 4 |", text)
        self.assertLess(text.index("| 2026.12.09 | 2026-12-09"), text.index("| 2026.12.08 | 2026-12-08"))

    def test_repositories_follow_sources_toml(self):
        self.fill()
        text = self.page()
        self.assertLess(text.index("### my-svelte-app @"), text.index("### finance-tools · finance @"))
        self.assertLess(text.index("### finance-tools · education @"), text.index("### businessglossary @"))

    def test_nothing_stored_says_so(self):
        self.assertIn("Nothing stored yet", self.page())

    def test_shown_never_flagged(self):
        self.fill()
        self.assertIn("shown, never flagged", self.page())
        self.assertIn("A footprint of 0 means another direct dependency also brings it in.", self.page())

    def test_the_page_names_the_repositories_whose_development_tools_are_left_out(self):
        self.fill()
        self.assertNotIn("left out", self.page())
        apart = [{**s, "development_apart": s["repo"] != "jan-ru/businessglossary"} for s in SOURCES]
        self.assertIn("Development tools are left out for my-svelte-app, finance-tools (docs/adr/0049-development-tools-apart.md).",
                      third_party.render(self.history, apart, NOW))

    def test_a_repository_with_nothing_stored_is_not_named_as_leaving_tools_out(self):
        self.fill()
        apart = [*SOURCES, {"repo": "jan-ru/cap-tools", "development_apart": True}]
        self.assertNotIn("left out", third_party.render(self.history, apart, NOW))


class ReportLink(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.history = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_report_links_the_page_only_when_a_components_file_exists(self):
        self.assertEqual(report_dependencies.third_party_line(self.history), [])
        (self.history / "jan-ru/x").mkdir(parents=True)
        (self.history / "jan-ru/x/components.json").write_text("{}")
        self.assertIn("[DEPENDENCIES.md](DEPENDENCIES.md)", "\n".join(report_dependencies.third_party_line(self.history)))


if __name__ == "__main__":
    unittest.main()
