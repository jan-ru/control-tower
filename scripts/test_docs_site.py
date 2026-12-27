"""Tests for the documentation site's script (docs/specs/docs-site.md). The build itself runs in validate.yml.

python3 -m unittest discover -s scripts
"""

import contextlib
import io
import tempfile
import unittest
from pathlib import Path

import docs_site

ROOT = Path(__file__).resolve().parent.parent
PLACES = {"README.md": "README.md", "docs/vision.md": "overview/vision.qmd", "docs/adr/README.md": "adr/index.qmd",
          "docs/adr/0001-a.md": "adr/adr-0001-a.qmd", "docs/policies/x.md": "policies/x.qmd"}
GITHUB = "https://github.com/jan-ru/control-tower/blob"


def staged(text: str, source: str = "docs/policies/x.md", ref: str = "main") -> str:
    return docs_site.staged(text, source, PLACES, ref)


class Repository(unittest.TestCase):
    """The repository's own documents."""

    def setUp(self):
        self.places = docs_site.published(ROOT)

    def test_every_document_has_a_place_on_the_site(self):
        documents = {path.relative_to(ROOT).as_posix() for path in (ROOT / "docs").rglob("*.md")} | {"README.md"}
        # A design or plan is only ever on a branch: it is removed before the merge (docs/procedures/change.md, §3).
        working = {document for document in documents if document.startswith("docs/designs/")}
        self.assertEqual(documents - working - set(self.places), set())
        self.assertEqual(working & set(self.places), set())

    def test_no_document_takes_anothers_place_or_a_generated_index_pages(self):
        places = list(self.places.values())
        self.assertEqual(len(places), len(set(places)))
        indexes = {source for source, place in self.places.items() if Path(place).stem == "index"}
        self.assertEqual(indexes, {"docs/adr/README.md", "docs/research/README.md"})

    def test_no_copys_name_starts_with_a_number(self):
        self.assertEqual([place for place in self.places.values() if Path(place).name[0].isdigit()], [])


class Staged(unittest.TestCase):
    def test_a_link_to_a_published_document_goes_to_its_copy(self):
        text = staged("# T\n[a](../adr/0001-a.md#why) [b](../vision.md) [c](../adr/) [d](../policies) [e](../../README.md)")
        self.assertIn("[a](../adr/adr-0001-a.qmd#why) [b](../overview/vision.qmd) [c](../adr/index.qmd) [d](index.qmd) "
                      "[e](../index.qmd)", text)
        self.assertIn("[a](adr/adr-0001-a.qmd)", staged("# T\n[a](docs/adr/0001-a.md)", "README.md"))

    def test_a_link_to_another_file_goes_to_github_at_the_ref(self):
        text = staged("# T\n[`a`](../../scripts/a.py#L3) [b](../../examples)", ref="2026.12.31")
        self.assertIn(f"[`a`]({GITHUB}/2026.12.31/scripts/a.py#L3) [b]({GITHUB}/2026.12.31/examples)", text)
        self.assertIn(f"[r]({GITHUB}/history/REPORT.md)", staged("# T\n[r](../../blob/history/REPORT.md)", "README.md"))

    def test_other_links_and_code_stay_as_they_are(self):
        body = "[a](https://example.com/x.md) [b](#why) `[c](../vision.md)`\n```\n[d](../vision.md)\n```\n"
        self.assertTrue(staged("# T\n" + body).endswith(body))

    def test_the_title_moves_to_the_front_matter(self):
        self.assertEqual(staged('---\nstatus: Accepted\n---\n# ADR-0001: `ct` says "no"\n\nText\n'),
                         '---\ntitle: "ADR-0001: ct says \\"no\\""\nstatus: Accepted\n---\n\nText\n')
        self.assertEqual(staged("# T\nText\n"), '---\ntitle: "T"\n---\nText\n')

    def test_a_document_without_a_title_is_refused(self):
        with self.assertRaisesRegex(ValueError, "docs/policies/x.md has no title"):
            staged("Text\n")

    def test_a_diagram_gets_quartos_form(self):
        self.assertIn("\n```{mermaid}\nflowchart LR\n```\n", staged("# T\n```mermaid\nflowchart LR\n```\n"))

    def test_the_readme_keeps_its_heading_and_loses_its_badges(self):
        self.assertEqual(staged("# T\n\n[![B](https://example.com/b.svg)](https://example.com)\n\nText\n", "README.md"),
                         "# T\n\n\nText\n")


class Finish(unittest.TestCase):
    def finish(self, pages: dict[str, str]) -> tuple[int, str, str]:
        with tempfile.TemporaryDirectory() as folder:
            site = Path(folder)
            for name, text in pages.items():
                (site / name).parent.mkdir(exist_ok=True)
                (site / name).write_text(text, encoding="utf-8")
            with contextlib.redirect_stderr(io.StringIO()) as err:
                status = docs_site.main(["finish", folder])
            home = site / "index.html"
            return status, err.getvalue(), home.read_text(encoding="utf-8") if home.exists() else ""

    def test_a_link_that_leads_nowhere_fails_and_is_named(self):
        status, err, _ = self.finish({"index.html": '<a href="a/b.html#gone">x</a><a href="c.html">y</a>',
                                      "a/b.html": '<h2 id="here">B</h2><a href="#nor-here">z</a>'})
        self.assertEqual(status, 1)
        self.assertEqual(err.splitlines(), ["leads nowhere: a/b.html: #nor-here", "leads nowhere: index.html: a/b.html#gone",
                                            "leads nowhere: index.html: c.html"])

    def test_a_whole_site_passes_without_the_box(self):
        box = '<section id="ai--agents" class="level3"><a href="llms.txt">llms.txt</a></section>'
        status, err, home = self.finish({
            "index.html": f'{box}<a href="a/">x</a><a href="./a/b.html#here">y</a><a href="https://example.com/no">z</a>',
            "a/index.html": '<a href="../index.html">home</a><a href="/a/b.html">b</a><a href="#">top</a>',
            "a/b.html": '<h2 id="here">B</h2>'})
        self.assertEqual((status, err), (0, ""))
        self.assertNotIn("llms", home)

    def test_a_folder_without_a_home_page_fails(self):
        status, err, _ = self.finish({"a.html": "x"})
        self.assertEqual(status, 1)
        self.assertIn("has no index.html", err)


class Workflow(unittest.TestCase):
    def test_a_pull_request_builds_the_site_as_a_release_does(self):
        validate, metrics = ((ROOT / ".github" / "workflows" / name).read_text(encoding="utf-8")
                             for name in ("validate.yml", "metrics.yml"))
        job = validate.split("\n  docs-site:\n", 1)[1].split("\n\n  #", 1)[0]
        self.assertIn("if: github.event_name == 'pull_request'", job)
        self.assertIn("uses: ./docs-site\n", job)
        self.assertIn("uses: ./docs-site\n", metrics)
        action = (ROOT / "docs-site" / "action.yml").read_text(encoding="utf-8")
        order = [action.index(step) for step in ("docs_site.py stage", "great-docs build", "docs_site.py finish", "tar -czf")]
        self.assertEqual(order, sorted(order))


if __name__ == "__main__":
    unittest.main()
