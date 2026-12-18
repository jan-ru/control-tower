"""Tests for scripts/overview.py, the release overview (docs/adr/0040-one-release-overview.md). Standard library only:
python3 -m unittest discover -s scripts. Nothing here starts a browser: the print is tested with a stand-in."""

import json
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

[roadmap]
items = []
"""
        cur, errors = ov.curation(text)
        self.assertIsNone(cur)
        for expected in ("[project] has an unknown key `sumary`", "[project] needs `summary`",
                         "[[audiences]] 1: `title` must be text", "[[audiences]] 1 needs `reader`",
                         "[[audiences]] 1: `id` must be lowercase words joined by hyphens",
                         "[[themes]] 1: `adrs` must list record numbers", "has an unknown table `roadmap`"):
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

    def test_a_theme_names_a_record_by_path_where_two_series_share_its_number(self):
        records = [*self.RECORDS, {"path": "a-bos/docs/adr/ADR-0002-events.md", "title": "a-bos ADR-0002",
                                   "status": "Proposed", "date": ""}]
        groups = ov.decisions(records, [ov.Theme("Releases", ("docs/adr/0002-changelog", 1))])
        self.assertEqual(groups[0], ("Releases", [records[1], records[0]]))
        self.assertEqual(ov.theme_errors(records, [ov.Theme("Releases", ("docs/adr/0002-changelog", 1))]), [])

    def test_a_shared_number_or_a_path_of_no_record_in_a_theme_is_named(self):
        records = [*self.RECORDS, {"path": "a-bos/docs/adr/ADR-0002-events.md", "title": "a-bos ADR-0002",
                                   "status": "Proposed", "date": ""}]
        themes = [ov.Theme("Releases", (2, "docs/adr/0009-none"))]
        self.assertEqual(ov.theme_errors(records, themes), [
            "theme Releases: number 2 is shared by docs/adr/0002-changelog.md, a-bos/docs/adr/ADR-0002-events.md; "
            "name the record by its path",
            "theme Releases: docs/adr/0009-none is no record",
        ])
        self.assertEqual(ov.decisions(records, themes)[0][0], "Other decisions in force")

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


CHANGELOG = """# Changelog

## [Unreleased]

- Not yet.

## [2026.12.18] — 2026-12-18

### Added

- A **new** page, see [the spec](docs/spec.md) and `overview.py`
  across two lines.
  - a nested item

### Fixed

- A bug.

## [2026.12.01] — 2026-12-01

- The first one.

## [2026.11.20] - 2026-11-20

Before that.

[2026.12.18]: https://github.com/jan-ru/cap-tools/releases/tag/2026.12.18
"""

ROADMAP = GOOD + """
[[lanes]]
title = "Now"
labels = ["lane:now"]

[[lanes]]
title = "Next"
labels = ["lane:next", "enhancement"]

[[later]]
title = "A web version"
text = "Once the PDF settles."

[[history]]
date = "2026-05"
text = "Started as `cap9`."
"""

METRICS = {
    "schema_version": 1, "repo": "jan-ru/cap-tools", "commit": "c0ffee" * 6 + "abcd", "ref": "refs/tags/2026.12.18",
    "measured_at": "2026-12-18T10:00:00Z",
    "quality": {"coverage_pct": 81.25, "type_errors": 0, "tests": {"passed": 120, "failed": 0, "skipped": 2}},
    "security": {"vulnerabilities": {"scanner": "osv-scanner", "critical": 0, "high": 1}, "secrets_found": 0,
                 "scorecard": {"version": "v5.3.0", "score": 7.4, "checks": {}}},
    "gates": [{"name": "check", "passed": True}, {"name": "e2e", "passed": False}],
    "packages": [{"name": "cap_aas", "quality": {"coverage_pct": 70}}, {"name": "duck_ui5"}],
}

SBOM = {"bomFormat": "CycloneDX", "components": [
    {"name": "a", "licenses": [{"license": {"id": "MIT"}}]},
    {"name": "b", "licenses": [{"license": {"name": "Custom"}}, {"license": {"id": "MIT"}}]},
    {"name": "c", "licenses": [{"expression": "Apache-2.0 OR MIT"}]},
    {"name": "d"},
]}


def issue(number, *labels, pr=False):
    found = {"number": number, "title": f"Issue {number}", "labels": [{"name": n} for n in labels]}
    if pr:
        found["pull_request"] = {}
    return found


def tagged(tmp: Path) -> Path:
    """A repository with two releases on the main train, one on edu-, and squash merges between."""
    r = repo(tmp, FULL)
    git = ["git", "-C", str(r), "-c", "user.name=t", "-c", "user.email=t@example.invalid"]
    subprocess.run([*git, "tag", "2026.12.01"], check=True)
    subprocess.run([*git, "tag", "edu-2026.12.10"], check=True)
    for subject in ("Add the roadmap (#12)", "chore: tidy", "Fix `x` (#13)"):
        subprocess.run([*git, "commit", "-q", "--allow-empty", "-m", subject], check=True)
    return r


class CurationMore(unittest.TestCase):
    def test_the_roadmap_history_and_changelog_keys_are_read(self):
        cur, errors = ov.curation(ROADMAP.replace('name = "cap-tools"', 'name = "cap-tools"\nreleases_shown = 2')
                                  .replace('train = "edu-"', 'train = "edu-"\nchangelog = "docs/edu/CHANGELOG.md"'))
        self.assertEqual(errors, [])
        self.assertEqual(cur.lanes, (ov.Lane("Now", ("lane:now",)), ov.Lane("Next", ("lane:next", "enhancement"))))
        self.assertEqual(cur.later, (("A web version", "Once the PDF settles.", ""),))
        self.assertEqual(cur.history, (("2026-05", "Started as `cap9`."),))
        self.assertEqual(cur.releases_shown, 2)
        self.assertEqual([a.changelog for a in cur.audiences], ["CHANGELOG.md", "docs/edu/CHANGELOG.md"])

    def test_lanes_later_and_history_that_break_the_schema_are_named(self):
        text = GOOD.replace('name = "cap-tools"', 'name = "cap-tools"\nreleases_shown = 0') + """
[[lanes]]
title = "Now"
labels = []

[[history]]
text = "no date"
"""
        errors = ov.curation(text)[1]
        for expected in ("[[lanes]] 1: `labels` must list at least one label", "[[history]] 1 needs `date`",
                         "[project]: `releases_shown` must be 1 or more"):
            self.assertIn(expected, errors)
        self.assertIn("[project]: `releases_shown` must be a whole number",
                      ov.curation(GOOD.replace('name = "cap-tools"', 'name = "cap-tools"\nreleases_shown = "5"'))[1])
        self.assertIn("docs/overview.toml: `later` must be [[later]] tables",
                      ov.curation('later = "soon"\n' + GOOD)[1])


class Releases(unittest.TestCase):
    def test_a_changelog_s_released_sections_are_read_newest_first(self):
        sections = ov.changelog(CHANGELOG)
        self.assertEqual([(s.version, s.date) for s in sections],
                         [("2026.12.18", "2026-12-18"), ("2026.12.01", "2026-12-01"), ("2026.11.20", "2026-11-20")])
        self.assertNotIn("Not yet.", "".join(sections[0].body))
        self.assertFalse(any("releases/tag" in line for s in sections for line in s.body))

    def test_the_tag_s_section_and_those_before_it_are_shown_up_to_the_curated_number(self):
        sections = ov.changelog(CHANGELOG)
        self.assertEqual([s.version for s in ov.releases(sections, "2026.12.18", 2)], ["2026.12.18", "2026.12.01"])
        self.assertEqual([s.version for s in ov.releases(sections, "2026.12.01", 5)], ["2026.12.01", "2026.11.20"])

    def test_a_tag_with_no_section_or_no_changelog_says_so(self):
        self.assertIsNone(ov.releases(ov.changelog(CHANGELOG), "2027.01.01", 5))
        self.assertIn("CHANGELOG.md has no section for 2027.01.01", ov.releases_page(None, "2027.01.01", "CHANGELOG.md", ()))
        self.assertIn("There is no CHANGELOG.md.", ov.releases_page(None, "2027.01.01", "CHANGELOG.md", (), exists=False))

    def test_a_section_s_headings_items_and_paragraphs_are_rendered(self):
        page = ov.markdown(ov.changelog(CHANGELOG)[0].body)
        self.assertIn("<h4>Added</h4>", page)
        self.assertIn("<li>A <strong>new</strong> page, see the spec and <code>overview.py</code> across two lines. "
                      "- a nested item</li>", page)
        self.assertIn("<h4>Fixed</h4><ul><li>A bug.</li></ul>", page)
        self.assertEqual(ov.markdown(["Before that.", "", "More."]), "<p>Before that.</p><p>More.</p>")

    def test_the_history_before_the_first_release_follows_the_releases(self):
        page = ov.releases_page(ov.releases(ov.changelog(CHANGELOG), "2026.12.18", 1), "2026.12.18", "CHANGELOG.md",
                                (("2026-05", "Started as `cap9`."),))
        self.assertLess(page.index("2026.12.18"), page.index("Before the first release"))
        self.assertIn("Started as <code>cap9</code>.", page)


class Quality(unittest.TestCase):
    def test_every_figure_measured_is_shown_and_the_rest_reads_not_measured(self):
        rows = dict(ov.quality(METRICS))
        self.assertEqual(rows["Tests"], "120 passed, 0 failed, 2 skipped")
        self.assertEqual(rows["Line coverage"], "81.25 %")
        self.assertEqual(rows["Type errors"], "0")
        self.assertIsNone(rows["Lint errors"])
        self.assertEqual(rows["Known vulnerabilities"], "0 critical, 1 high (osv-scanner)")
        self.assertEqual(rows["Secrets found"], "0")
        self.assertEqual(rows["OpenSSF Scorecard"], "7.4 of 10 (v5.3.0)")
        self.assertNotIn("Lighthouse", rows)
        page = ov.quality_page(METRICS, None, METRICS["commit"])
        self.assertIn("<td>Lint errors</td><td><span class='absent'>not measured</span>", page)
        self.assertIn("<td>Components in the SBOM</td><td><span class='absent'>not measured</span>", page)

    def test_lighthouse_is_shown_only_when_measured(self):
        rows = dict(ov.quality({"performance": {"lighthouse": {"performance": 0.9, "best_practices": 1}}}))
        self.assertEqual(rows["Lighthouse"], "performance 0.9, best practices 1")

    def test_without_a_metrics_json_the_page_says_nothing_was_measured(self):
        page = ov.quality_page(None, None, "abc")
        self.assertIn("No metrics.json was given", page)
        self.assertNotIn("<td>0</td>", page)

    def test_a_metrics_json_of_another_commit_is_flagged(self):
        page = ov.quality_page(METRICS, None, "0" * 40)
        self.assertIn("This metrics.json measures commit <code>c0ffeec0ffee</code>", page)
        self.assertNotIn("measures commit", ov.quality_page(METRICS, None, METRICS["commit"]))

    def test_gates_and_packages_are_listed(self):
        page = ov.quality_page(METRICS, None, METRICS["commit"])
        self.assertIn("<td>e2e</td><td>failed</td>", page)
        self.assertIn("<td>cap_aas</td><td><span class='absent'>not measured</span></td><td>70 %</td>", page)
        self.assertIn("<td>duck_ui5</td>", page)

    def test_an_sbom_s_components_and_distinct_licences_are_counted(self):
        self.assertEqual(ov.sbom(SBOM), (4, 3, 1))
        self.assertIsNone(ov.sbom(None))
        self.assertIn("4, under 3 licences; 1 record none", ov.quality_page(None, (4, 3, 1), "abc"))
        self.assertIn("<td>2, under 1 licence</td>", ov.quality_page(None, (2, 1, 0), "abc"))

    def test_an_sbom_that_records_no_licences_says_so_instead_of_counting_none(self):
        bom = {"bomFormat": "CycloneDX", "components": [{"name": "a"}, {"name": "b", "licenses": []}]}
        self.assertEqual(ov.sbom(bom), (2, 0, 2))
        page = ov.quality_page(None, ov.sbom(bom), "abc")
        self.assertIn("<td>2; the SBOM records no licences</td>", page)
        self.assertNotIn("under 0 licences", page)


class Roadmap(unittest.TestCase):
    def test_open_issues_are_read_a_hundred_at_a_time_without_pull_requests(self):
        calls = []

        def api(path):
            calls.append(path)
            page = int(path.rsplit("=", 1)[1])
            batch = [issue(n) for n in range(100)] if page == 1 else [issue(100), issue(101, pr=True)]
            return json.dumps(batch).encode()
        found = ov.open_issues("jan-ru/cap-tools", api)
        self.assertEqual(len(found), 101)
        self.assertEqual(calls, ["repos/jan-ru/cap-tools/issues?state=open&per_page=100&page=1",
                                 "repos/jan-ru/cap-tools/issues?state=open&per_page=100&page=2"])

    def test_an_issue_is_in_the_first_lane_whose_labels_it_has(self):
        lanes = (ov.Lane("Now", ("lane:now",)), ov.Lane("Next", ("lane:next", "enhancement")))
        placed, outside = ov.in_lanes([issue(3, "enhancement", "lane:now"), issue(1, "enhancement"), issue(2, "bug")],
                                      lanes)
        self.assertEqual([(t, [i["number"] for i in rs]) for t, rs in placed], [("Now", [3]), ("Next", [1])])
        self.assertEqual(outside, 1)
        page = ov.roadmap_page((placed, outside), (None, []), ())
        self.assertIn("<h3>Now</h3><ul><li>#3 Issue 3</li></ul>", page)
        self.assertIn("1 other open issue, in no lane.", page)
        self.assertIn("5 open issues.", ov.roadmap_page(([], 5), (None, []), ()))

    def test_what_was_merged_since_the_train_s_previous_tag_is_listed(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = tagged(Path(tmp))
            self.assertEqual(ov.merged_since(r, "2026.12.18", ""), ("2026.12.01", [(13, "Fix `x`"), (12, "Add the roadmap")]))
            self.assertEqual(ov.merged_since(r, "edu-2026.12.18", "edu-")[0], "edu-2026.12.10")
            self.assertEqual(ov.merged_since(r, "2026.12.01", ""), (None, []))
        page = ov.roadmap_page(([], 0), ("2026.12.01", [(13, "Fix `x`")]), ())
        self.assertIn("<h3>Merged since 2026.12.01</h3><ul><li>#13 Fix <code>x</code></li></ul>", page)
        self.assertIn("This is the train's first release.", ov.roadmap_page(([], 0), (None, []), ()))

    def test_a_shallow_checkout_says_why_nothing_merged_is_listed(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = tagged(Path(tmp))
            shallow = Path(tmp) / "shallow"
            subprocess.run(["git", "clone", "-q", "--depth", "1", r.resolve().as_uri(), str(shallow)], check=True)
            reason = ov.merged_since(shallow, "2026.12.18", "")
        self.assertIn("the checkout is shallow", reason)
        self.assertIn("Not read: the checkout is shallow", ov.roadmap_page(([], 0), reason, ()))

    def test_issues_that_cannot_be_read_are_said_so_and_later_items_close_the_page(self):
        page = ov.roadmap_page("no GitHub API was given", (None, []), (("A web version", "Once the PDF settles.", ""),))
        self.assertIn("Not read: no GitHub API was given.", page)
        self.assertLess(page.index("Not read"), page.index("<h3>Later</h3>"))
        self.assertIn("Once the PDF settles.", page)


class OwnPages(unittest.TestCase):
    def test_a_repository_s_own_pages_follow_the_common_ones_by_name(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            (d / "b.html").write_text("<html><body><h2>Lighthouse</h2></body></html>", encoding="utf-8")
            (d / "a.html").write_text("<h2>Example filing</h2>", encoding="utf-8")
            (d / "notes.txt").write_text("not a page", encoding="utf-8")
            pages = ov.extra_pages(d)
        self.assertEqual(pages, ["<section class='extra'><h2>Example filing</h2></section>",
                                 "<section class='extra'><h2>Lighthouse</h2></section>"])
        self.assertEqual(ov.extra_pages(None), [])
        cur, _ = ov.curation(GOOD)
        rel = ov.Release("jan-ru/cap-tools", "2026.12.18", "2026-12-18", "abc")
        doc = ov.document(cur, cur.audiences[0], rel, ov.System((), (), ()), [], ["<section>R</section>", *pages])
        self.assertLess(doc.index("<h2>Decisions"), doc.index("<section>R</section>"))
        self.assertLess(doc.index("<section>R</section>"), doc.index("Example filing"))


class BuildMore(unittest.TestCase):
    def test_a_release_with_everything_given_has_every_page(self):
        with tempfile.TemporaryDirectory() as tmp:
            files = {**FULL, "docs/overview.toml": ROADMAP, "CHANGELOG.md": CHANGELOG}
            r, t, out = tagged_with(Path(tmp), files), tower(Path(tmp)), Path(tmp) / "out"
            (Path(tmp) / "m.json").write_text(json.dumps(METRICS), encoding="utf-8")
            (Path(tmp) / "s.json").write_text(json.dumps(SBOM), encoding="utf-8")
            (Path(tmp) / "own").mkdir()
            (Path(tmp) / "own" / "x.html").write_text("<h2>Own page</h2>", encoding="utf-8")
            api = lambda path: json.dumps([issue(7, "lane:now")]).encode()
            given = ov.Given(Path(tmp) / "m.json", Path(tmp) / "s.json", Path(tmp) / "own", api)
            written, errors = ov.build(r, "jan-ru/cap-tools", "2026.12.18", out, pdf=False, tower=t, given=given)
            doc = (out / "overview-platform.html").read_text(encoding="utf-8")
        self.assertEqual(errors, [])
        headings = ["In the system", "Design", "Decisions", "Releases", "Quality and security", "Roadmap", "Own page"]
        positions = [doc.index(f"<h2>{h}") for h in headings]
        self.assertEqual(positions, sorted(positions))
        for shown in ("A bug.", "120 passed", "4, under 3 licences", "#7 Issue 7", "Merged since 2026.12.01",
                      "A web version", "Started as <code>cap9</code>."):
            self.assertIn(shown, doc)

    def test_issues_that_cannot_be_read_do_not_refuse_the_release(self):
        def api(path):
            raise RuntimeError("HTTP 403")
        with tempfile.TemporaryDirectory() as tmp:
            r, t, out = repo(Path(tmp), FULL), tower(Path(tmp)), Path(tmp) / "out"
            written, errors = ov.build(r, "jan-ru/cap-tools", "2026.12.18", out, pdf=False, tower=t,
                                       given=ov.Given(api=api))
            doc = (out / "overview-platform.html").read_text(encoding="utf-8")
        self.assertEqual(errors, [])
        self.assertIn("Not read: the open issues could not be read (RuntimeError).", doc)

    def test_a_given_file_that_cannot_be_read_fails_and_writes_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = repo(Path(tmp), FULL)
            (Path(tmp) / "bad.json").write_text("{", encoding="utf-8")
            given = ov.Given(metrics=Path(tmp) / "bad.json", sbom=Path(tmp) / "none.json", pages=Path(tmp) / "bad.json")
            written, errors = ov.build(r, "jan-ru/cap-tools", "2026.12.18", Path(tmp) / "out", pdf=False, given=given)
            self.assertFalse((Path(tmp) / "out").exists())
        self.assertEqual(written, [])
        self.assertEqual(len(errors), 3)
        self.assertTrue(errors[0].startswith("the metrics.json given"))
        self.assertTrue(errors[1].startswith("the SBOM given"))
        self.assertIn("is not a directory", errors[2])


class Intros(unittest.TestCase):
    def test_a_page_s_intro_is_read_and_opens_the_page(self):
        cur, errors = ov.curation(GOOD + '\n[intros]\ndecisions = "Four ideas recur."\nroadmap = "Ideas, not `promises`."\n')
        self.assertEqual(errors, [])
        self.assertEqual(cur.intros, {"decisions": "Four ideas recur.", "roadmap": "Ideas, not `promises`."})
        rel = ov.Release("jan-ru/cap-tools", "2026.12.18", "2026-12-18", "abc")
        doc = ov.document(cur, cur.audiences[0], rel, ov.System((), (), ()), [])
        self.assertIn("<h2>Decisions</h2><p class='intro'>Four ideas recur.</p>", doc)
        page = ov.roadmap_page(([], 0), (None, []), (), cur.intros["roadmap"])
        self.assertIn("<h2>Roadmap</h2><p class='intro'>Ideas, not <code>promises</code>.</p>", page)
        self.assertNotIn("class='intro'", ov.design())

    def test_an_intro_for_a_page_that_does_not_exist_is_named(self):
        errors = ov.curation(GOOD + '\n[intros]\nlandscape = "x"\n')[1]
        self.assertIn("[intros] has an unknown key `landscape`", errors)


class LaterLanes(unittest.TestCase):
    def test_a_later_item_with_a_lane_is_shown_in_that_lane_and_the_rest_at_the_end(self):
        cur, errors = ov.curation(ROADMAP + '\n[[later]]\ntitle = "DCF valuation"\nlane = "Next"\n')
        self.assertEqual(errors, [])
        self.assertEqual(cur.later[1], ("DCF valuation", "", "Next"))
        page = ov.roadmap_page(([("Now", []), ("Next", [issue(4)])], 0), (None, []), cur.later)
        self.assertIn("<h3>Next</h3><ul><li>#4 Issue 4</li></ul><h4>Later</h4><ul class='records'>"
                      "<li><span class='title'>DCF valuation</span></li></ul>", page)
        self.assertLess(page.index("DCF valuation"), page.index("<h3>Later</h3>"))
        self.assertIn("A web version", page[page.index("<h3>Later</h3>"):])

    def test_a_later_item_whose_issues_were_not_read_is_still_shown(self):
        later = (("DCF valuation", "", "Next"),)
        self.assertIn("DCF valuation", ov.roadmap_page("no GitHub API was given", (None, []), later))

    def test_a_later_item_in_a_lane_that_does_not_exist_is_named(self):
        errors = ov.curation(ROADMAP + '\n[[later]]\ntitle = "x"\nlane = "Someday"\n')[1]
        self.assertIn("[[later]] 2: `lane` Someday is no [[lanes]] title", errors)


class Preview(unittest.TestCase):
    def test_a_preview_is_of_the_commit_for_every_audience(self):
        with tempfile.TemporaryDirectory() as tmp:
            files = {**FULL, "CHANGELOG.md": CHANGELOG}
            r, t, out = tagged_with(Path(tmp), files), tower(Path(tmp)), Path(tmp) / "out"
            written, errors = ov.build(r, "jan-ru/cap-tools", None, out, pdf=False, tower=t)
            doc = (out / "overview-platform.html").read_text(encoding="utf-8")
        self.assertEqual(errors, [])
        self.assertEqual([p.name for p in written], ["overview-platform.html", "overview-education.html"])
        self.assertIn("<dd>Preview, not a release</dd>", doc)
        self.assertIn("<h3>2026.12.18", doc)  # the newest released sections
        self.assertIn("Merged since 2026.12.01", doc)
        self.assertIn("#20 Add a page", doc)

    def test_a_preview_reads_what_was_merged_since_the_train_s_newest_tag(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = tagged(Path(tmp))
            self.assertEqual(ov.merged_since(r, None, ""), ("2026.12.01", [(13, "Fix `x`"), (12, "Add the roadmap")]))
        self.assertEqual(ov.releases(ov.changelog(CHANGELOG), None, 2)[0].version, "2026.12.18")

    def test_a_tag_the_commit_does_not_contain_is_not_the_previous_release(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = tagged(Path(tmp))
            git = ["git", "-C", str(r), "-c", "user.name=t", "-c", "user.email=t@example.invalid"]
            subprocess.run([*git, "checkout", "-q", "-b", "side", "2026.12.01"], check=True)
            subprocess.run([*git, "commit", "-q", "--allow-empty", "-m", "side (#99)"], check=True)
            subprocess.run([*git, "tag", "2026.12.15"], check=True)
            subprocess.run([*git, "checkout", "-q", "-"], check=True)
            self.assertEqual(ov.merged_since(r, "2026.12.18", "")[0], "2026.12.01")

    def test_the_command_line_takes_preview_instead_of_a_tag(self):
        self.assertEqual(ov.main(["--repo", "jan-ru/cap-tools", "--tag", ""]), 2)


class Footer(unittest.TestCase):
    def test_every_page_has_a_footer_with_the_release_and_the_page_number(self):
        with tempfile.TemporaryDirectory() as tmp:
            page = Path(tmp) / "o.html"
            page.write_text("<p>x</p>", encoding="utf-8")
            fake = FakePlaywright()
            ov.print_pdf(page, Path(tmp) / "o.pdf", fake, "cap-tools · 2026.12.18 · <platform>")
        options = fake.log[2][1]
        self.assertTrue(options["display_header_footer"])
        self.assertIn("cap-tools · 2026.12.18 · &lt;platform&gt;", options["footer_template"])
        self.assertIn("class='pageNumber'", options["footer_template"])
        self.assertIn("class='totalPages'", options["footer_template"])


def tagged_with(tmp: Path, files: dict[str, str]) -> Path:
    r = repo(tmp, files)
    git = ["git", "-C", str(r), "-c", "user.name=t", "-c", "user.email=t@example.invalid"]
    subprocess.run([*git, "tag", "2026.12.01"], check=True)
    subprocess.run([*git, "commit", "-q", "--allow-empty", "-m", "Add a page (#20)"], check=True)
    return r


if __name__ == "__main__":
    unittest.main()
