"""Tests for scripts/overview.py, the release overview (docs/adr/0040-one-release-overview.md). Standard library only:
python3 -m unittest discover -s scripts. Nothing here starts a browser: the print is tested with a stand-in."""

import os
import subprocess
import tempfile
import unittest
from pathlib import Path

import overview as ov

GOOD = """
[project]
name = "cap-tools"
summary = "Tools for the CAP course."

[[audiences]]
id = "platform"
title = "cap-tools release overview"
reader = "For the maintainer and the platform."

[[audiences]]
id = "education"
title = "cap-tools for teachers"
reader = "For teachers."
train = "edu-"
intro = "What changed for the course."

[[themes]]
title = "Releases"
adrs = ["0002", "ADR-0001"]
"""

TOWER_DEPS = """
collector = "jan-ru/control-tower"
repos = ["jan-ru/.github"]

[[edge]]
from = "jan-ru/cap-tools"
to = "jan-ru/finance-tools"
label = "follows its LOGGING.md"

[[edge]]
from = "jan-ru/my-svelte-app"
to = "jan-ru/cap-tools"
label = "reads its glossary"

[[deploy]]
repo = "jan-ru/cap-tools"
target = "Cloudflare Pages"
what = "docs"
workflow = ".github/workflows/release.yml"

[[deploy]]
repo = "jan-ru/finance-tools"
target = "Coolify"
what = "app images"
workflow = ".github/workflows/publish-images.yml"
"""

TOWER_SOURCES = """
[[source]]
repo = "jan-ru/cap-tools"
kind = "release"

[[source]]
repo = "jan-ru/finance-tools"
kind = "release"
"""

WORKFLOW = """
jobs:
  release:
    uses: jan-ru/.github/.github/workflows/release.yml@41584c3 # 2026.12.08
"""


def adr(status: str, title: str) -> str:
    return f"---\nstatus: {status}\ndate: 2026-12-01\n---\n# {title}\n\n## Context\n"


def tower(tmp: Path) -> Path:
    t = tmp / "tower"
    t.mkdir()
    (t / "dependencies.toml").write_text(TOWER_DEPS, encoding="utf-8")
    (t / "sources.toml").write_text(TOWER_SOURCES, encoding="utf-8")
    return t


def repo(tmp: Path, files: dict[str, str]) -> Path:
    r = tmp / "repo"
    for path, text in files.items():
        (r / path).parent.mkdir(parents=True, exist_ok=True)
        (r / path).write_text(text, encoding="utf-8")
    git = ["git", "-C", str(r), "-c", "user.name=t", "-c", "user.email=t@example.invalid"]
    subprocess.run(["git", "init", "-q", str(r)], check=True)
    subprocess.run([*git, "add", "-A"], check=True)
    subprocess.run([*git, "commit", "-q", "-m", "c", "--date", "2026-12-18T10:00:00Z"], check=True,
                   env={**os.environ, "GIT_COMMITTER_DATE": "2026-12-18T10:00:00Z"})
    return r


FULL = {
    "docs/overview.toml": GOOD,
    "docs/adr/0001-calver.md": adr("Accepted", "ADR-0001: CalVer tags"),
    "docs/adr/0002-changelog.md": adr("Accepted", "ADR-0002: A changelog"),
    "docs/adr/0003-python.md": adr("Accepted", "ADR-0003: Python"),
    "docs/adr/0004-pdf.md": adr("Proposed", "ADR-0004: A PDF"),
    "docs/adr/0005-old.md": adr("Superseded by ADR-0001", "ADR-0005: Old tags"),
    "docs/adr/README.md": "# Index\n",
    ".github/workflows/release.yml": WORKFLOW,
}


class Curation(unittest.TestCase):
    def test_a_curation_that_follows_the_schema_is_read(self):
        cur, errors = ov.curation(GOOD)
        self.assertEqual(errors, [])
        self.assertEqual(cur.name, "cap-tools")
        self.assertEqual([a.id for a in cur.audiences], ["platform", "education"])
        self.assertEqual(cur.audiences[1].train, "edu-")
        self.assertEqual(cur.themes[0].adrs, (2, 1))

    def test_every_way_a_curation_breaks_the_schema_is_named(self):
        text = """
[project]
name = "x"
sumary = "typo"

[[audiences]]
id = "Platform Team"
title = 3

[[themes]]
title = "T"
adrs = ["none"]

[later]
items = []
"""
        cur, errors = ov.curation(text)
        self.assertIsNone(cur)
        for expected in ("[project] has an unknown key `sumary`", "[project] needs `summary`",
                         "[[audiences]] 1: `title` must be text", "[[audiences]] 1 needs `reader`",
                         "[[audiences]] 1: `id` must be lowercase words joined by hyphens",
                         "[[themes]] 1: `adrs` must list record numbers", "has an unknown table `later`"):
            self.assertTrue(any(expected in error for error in errors), f"{expected!r} not in {errors}")

    def test_a_curation_needs_a_project_and_an_audience(self):
        cur, errors = ov.curation("")
        self.assertIsNone(cur)
        self.assertTrue(any("needs a [project] table" in x for x in errors))
        self.assertTrue(any("at least one [[audiences]]" in x for x in errors))

    def test_an_audience_id_used_twice_fails(self):
        text = GOOD.replace('id = "education"', 'id = "platform"')
        self.assertIn("[[audiences]] 2: `id` platform is used twice", ov.curation(text)[1])

    def test_text_that_is_not_toml_fails_with_its_error(self):
        cur, errors = ov.curation("[project\n")
        self.assertIsNone(cur)
        self.assertIn("is not valid TOML", errors[0])


class Audiences(unittest.TestCase):
    def test_a_tag_selects_the_audiences_of_its_train(self):
        cur, _ = ov.curation(GOOD)
        self.assertEqual([a.id for a in ov.audiences_for(cur, "2026.12.18")], ["platform"])
        self.assertEqual([a.id for a in ov.audiences_for(cur, "edu-2026.12.18")], ["education"])
        self.assertEqual(ov.audiences_for(cur, "v1.2.3"), [])
        self.assertEqual(ov.audiences_for(cur, "2026.12.18-rc1"), [])


class Decisions(unittest.TestCase):
    RECORDS = [
        {"path": "docs/adr/0001-calver.md", "title": "ADR-0001", "status": "Accepted", "date": ""},
        {"path": "docs/adr/0002-changelog.md", "title": "ADR-0002", "status": "Accepted", "date": ""},
        {"path": "docs/adr/0003-python.md", "title": "ADR-0003", "status": "Accepted", "date": ""},
        {"path": "docs/adr/0004-pdf.md", "title": "ADR-0004", "status": "Proposed", "date": ""},
        {"path": "docs/adr/0005-old.md", "title": "ADR-0005", "status": "Superseded by ADR-0001", "date": ""},
        {"path": "docs/adr/0006-no.md", "title": "ADR-0006", "status": "Rejected", "date": ""},
    ]

    def test_accepted_records_are_grouped_by_theme_then_the_rest(self):
        groups = ov.decisions(self.RECORDS, [ov.Theme("Releases", (2, 1))])
        self.assertEqual([(t, [r["title"] for r in rs]) for t, rs in groups], [
            ("Releases", ["ADR-0002", "ADR-0001"]),
            ("Other decisions in force", ["ADR-0003"]),
            ("Proposed", ["ADR-0004"]),
            ("No longer in force", ["ADR-0005", "ADR-0006"]),
        ])

    def test_a_theme_lists_only_accepted_records_and_an_empty_group_is_left_out(self):
        groups = ov.decisions(self.RECORDS, [ov.Theme("Old", (5, 99))])
        self.assertEqual([t for t, _ in groups], ["Other decisions in force", "Proposed", "No longer in force"])

    def test_without_themes_the_accepted_records_are_one_group(self):
        groups = ov.decisions(self.RECORDS[:3], [])
        self.assertEqual([t for t, _ in groups], ["Decisions in force"])

    def test_a_record_number_is_read_from_a_file_name_or_a_theme_entry(self):
        self.assertEqual(ov.record_number("docs/adr/0040-one-release-overview.md"), 40)
        self.assertEqual(ov.record_number("ADR-075"), 75)
        self.assertEqual(ov.record_number("adr-012-x.md"), 12)
        self.assertIsNone(ov.record_number("none"))


class InTheSystem(unittest.TestCase):
    def test_deploys_and_edges_come_from_control_tower_and_the_repository_s_own_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            s = ov.system("jan-ru/cap-tools", {".github/workflows/release.yml": WORKFLOW}, tower(Path(tmp)))
        self.assertEqual([(d.target, d.detail) for d in s.deploys], [("Cloudflare Pages", "docs")])
        self.assertEqual([(x.target, x.kind) for x in s.uses],
                         [("jan-ru/.github", "workflow"), ("jan-ru/finance-tools", "declared")])
        self.assertEqual([(x.source, x.kind) for x in s.used_by],
                         [("jan-ru/control-tower", "collects"), ("jan-ru/my-svelte-app", "declared")])

    def test_a_repository_that_deploys_nothing_says_so(self):
        page = ov.in_the_system(ov.System((), (), ()))
        self.assertIn("It deploys nothing.", page)
        self.assertIn("No other repository of the system.", page)
        self.assertNotIn("What uses it", page)


class Pages(unittest.TestCase):
    def test_the_document_has_the_pages_in_order_and_escapes_what_it_shows(self):
        cur, _ = ov.curation(GOOD.replace("Tools for the CAP course.", "Tools <for> & the course."))
        rel = ov.Release("jan-ru/cap-tools", "2026.12.18", "2026-12-18", "0123456789abcdef")
        doc = ov.document(cur, cur.audiences[0], rel, ov.System((), (), ()), [])
        positions = [doc.index(f"<h{n}>{t}") for n, t in ((1, "cap-tools release overview"), (2, "In the system"),
                                                          (2, "Design"), (2, "Decisions"))]
        self.assertEqual(positions, sorted(positions))
        self.assertIn("Tools &lt;for&gt; &amp; the course.", doc)
        self.assertIn("<code>0123456789ab</code>", doc)
        self.assertNotIn("<script", doc)
        self.assertNotIn("http", doc)  # nothing fetched from elsewhere: the PDF prints offline

    def test_a_record_title_s_code_spans_are_shown_as_code_and_the_rest_escaped(self):
        page = ov.decisions_page([("T", [{"path": "p", "title": "Lists `features.toml` & <more>", "status": "Accepted",
                                          "date": ""}])])
        self.assertIn("Lists <code>features.toml</code> &amp; &lt;more&gt;", page)

    def test_the_design_page_says_the_model_is_not_there_yet(self):
        self.assertIn("The C4 model is not there yet", ov.design())


class FakePage:
    def __init__(self, log):
        self.log = log

    def goto(self, url, **kwargs):
        self.log.append(("goto", url, kwargs))

    def pdf(self, **kwargs):
        self.log.append(("pdf", kwargs))
        Path(kwargs["path"]).write_bytes(b"%PDF-")


class FakePlaywright:
    def __init__(self):
        self.log = []
        self.chromium = self

    def __call__(self):
        return self

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def launch(self):
        self.log.append(("launch",))
        return self

    def new_page(self):
        return FakePage(self.log)

    def close(self):
        self.log.append(("close",))


class Printing(unittest.TestCase):
    def test_the_html_is_printed_to_an_a4_pdf_by_chromium(self):
        with tempfile.TemporaryDirectory() as tmp:
            page = Path(tmp) / "o.html"
            page.write_text("<p>x</p>", encoding="utf-8")
            fake = FakePlaywright()
            ov.print_pdf(page, Path(tmp) / "o.pdf", fake)
        self.assertEqual(fake.log[0], ("launch",))
        self.assertEqual(fake.log[1][1], page.resolve().as_uri())
        self.assertEqual(fake.log[2][1]["format"], "A4")
        self.assertTrue(fake.log[2][1]["print_background"])
        self.assertEqual(fake.log[-1], ("close",))


class Build(unittest.TestCase):
    def test_a_release_writes_one_overview_per_audience_of_its_train(self):
        with tempfile.TemporaryDirectory() as tmp:
            r, t, out = repo(Path(tmp), FULL), tower(Path(tmp)), Path(tmp) / "out"
            fake = FakePlaywright()
            written, errors = ov.build(r, "jan-ru/cap-tools", "2026.12.18", out, playwright=fake, tower=t)
            self.assertEqual(errors, [])
            self.assertEqual([p.name for p in written], ["overview-platform.html", "overview-platform.pdf"])
            doc = (out / "overview-platform.html").read_text(encoding="utf-8")
        self.assertIn("2026-12-18", doc)
        self.assertIn("Cloudflare Pages", doc)
        self.assertIn("jan-ru/.github", doc)
        self.assertLess(doc.index("ADR-0002: A changelog"), doc.index("ADR-0001: CalVer tags"))
        self.assertIn("ADR-0005: Old tags", doc)
        self.assertNotIn("Index", doc)  # a README is not a record

    def test_the_html_alone_is_written_without_printing(self):
        with tempfile.TemporaryDirectory() as tmp:
            r, t, out = repo(Path(tmp), FULL), tower(Path(tmp)), Path(tmp) / "out"
            written, errors = ov.build(r, "jan-ru/cap-tools", "edu-2026.12.18", out, pdf=False, tower=t)
        self.assertEqual([p.name for p in written], ["overview-education.html"])

    def test_a_missing_curation_fails_and_names_itself(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = repo(Path(tmp), {"README.md": "x"})
            written, errors = ov.build(r, "jan-ru/cap-tools", "2026.12.18", Path(tmp) / "out", pdf=False)
            self.assertFalse((Path(tmp) / "out").exists())
        self.assertEqual(written, [])
        self.assertIn("docs/overview.toml is missing", errors[0])

    def test_a_broken_curation_or_a_tag_of_no_train_writes_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = repo(Path(tmp), {**FULL, "docs/overview.toml": GOOD.replace('reader = "For teachers."', "")})
            written, errors = ov.build(r, "jan-ru/cap-tools", "2026.12.18", Path(tmp) / "a", pdf=False)
            self.assertEqual((written, errors), ([], ["[[audiences]] 2 needs `reader`"]))
        with tempfile.TemporaryDirectory() as tmp:
            r = repo(Path(tmp), FULL)
            written, errors = ov.build(r, "jan-ru/cap-tools", "v1.0.0", Path(tmp) / "b", pdf=False)
            self.assertFalse((Path(tmp) / "b").exists())
        self.assertEqual(written, [])
        self.assertIn("no audience's train matches the tag v1.0.0", errors[0])

    def test_the_command_line_needs_a_repository_and_a_tag(self):
        self.assertEqual(ov.main(["--repo", "", "--tag", ""]), 2)

    def test_control_tower_s_own_curation_follows_the_schema(self):
        cur, errors = ov.curation((ov.ROOT / ov.CURATION).read_text(encoding="utf-8"))
        self.assertEqual(errors, [])
        self.assertTrue(ov.audiences_for(cur, "2026.12.18"))


if __name__ == "__main__":
    unittest.main()
