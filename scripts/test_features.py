"""Tests for scripts/features.py: the feature registry check (docs/adr/0016-feature-registry.md). No network, no git."""

from __future__ import annotations

import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

import features  # noqa: E402

REGISTRY = """
ignore = ["docs/**", "features.toml"]
untested = 1

[[feature]]
id = "alpha"
name = "Alpha"
spec = "docs/alpha.md"
code = ["src/alpha.py", "tests/test_alpha.py"]

[[feature]]
id = "beta"
name = "Beta"
code = ["web/**"]
"""

ALPHA_ADR = "docs/adr/0001-alpha.md"
#: REGISTRY with alpha naming one decision record (ADR-0022).
NAMED = REGISTRY.replace('spec = "docs/alpha.md"\n', f'spec = "docs/alpha.md"\nadrs = ["{ALPHA_ADR}"]\n')

PY_TEST = """
import unittest

class Parsing(unittest.TestCase):
    def test_reads_a_line(self):
        self.assertTrue(True)

    def helper(self):
        pass

def test_free_function():
    assert True
"""

TS_TEST = """
import { describe, it } from "vitest";

describe("render", () => {
  it("aligns the columns", () => {
    expect(render(")")).toBe("(");  // a paren in a string or comment: )
  });
  it.effect("reads from GitHub's API", () => Effect.void);
  describe(`nested`, () => {
    test('keeps "quotes"', () => {});
  });
});

describe("other", () => {
  it("has its own test", () => {});
});
"""

SPEC = """# Alpha

## Goal

- Not a statement: this section is prose.

## Behaviour

- Reads a line.
  `tests/test_alpha.py::Parsing::test_reads_a_line`
- A free function test, cited with a parametrize case.
  `tests/test_alpha.py::test_free_function[case-1]`
- Not proved yet. `untested`
  - a nested bullet belongs to the statement above

### A subsection is still Behaviour

- Renders. `web/render.test.ts::render::aligns the columns`

## Out of scope

- Not a statement either.
"""


class Repo:
    """A repository on disk with the given files, and its file list as git would track it."""

    def __init__(self, files: dict[str, str]) -> None:
        self.dir = tempfile.TemporaryDirectory()
        self.root = Path(self.dir.name)
        for name, text in files.items():
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
        self.files = sorted(files)

    def check(self) -> features.Result:
        return features.check(self.root, self.files)

    def __enter__(self) -> Repo:
        return self

    def __exit__(self, *exc: object) -> None:
        self.dir.cleanup()


def good_repo(**overrides: str) -> Repo:
    files = {
        "features.toml": REGISTRY,
        "docs/alpha.md": SPEC,
        "src/alpha.py": "",
        "tests/test_alpha.py": PY_TEST,
        "web/render.test.ts": TS_TEST,
    }
    files.update(overrides)
    return Repo({k: v for k, v in files.items() if v is not None})


class Ownership(unittest.TestCase):
    def test_a_registry_that_owns_every_file_and_cites_real_tests_passes(self):
        with good_repo() as repo:
            result = repo.check()
        self.assertEqual(result.errors, [])

    def test_a_file_no_feature_owns_fails(self):
        with good_repo(**{"src/orphan.py": ""}) as repo:
            result = repo.check()
        self.assertEqual(len(result.errors), 1)
        self.assertIn("src/orphan.py: owned by no feature", result.errors[0])

    def test_an_ignored_file_needs_no_owner(self):
        with good_repo(**{"docs/notes.md": "notes"}) as repo:
            self.assertEqual(repo.check().errors, [])

    def test_double_star_spans_directories(self):
        self.assertTrue(features.matches("web/a/b/c.ts", "web/**"))
        self.assertTrue(features.matches("web/c.ts", "web/**"))
        self.assertFalse(features.matches("webby/c.ts", "web/**"))
        self.assertFalse(features.matches("src/sub/alpha.py", "src/*.py"))

    def test_a_glob_that_matches_nothing_fails(self):
        registry = REGISTRY.replace('"web/**"', '"web/**", "gone/*.py"')
        with good_repo(**{"features.toml": registry}) as repo:
            result = repo.check()
        self.assertEqual(result.errors, ["features.toml: beta: 'gone/*.py' matches no tracked file"])

    def test_a_file_may_belong_to_two_features(self):
        registry = REGISTRY.replace('"web/**"', '"web/**", "src/alpha.py"')
        with good_repo(**{"features.toml": registry}) as repo:
            result = repo.check()
        self.assertEqual(result.errors, [])
        self.assertIn("src/alpha.py", result.features[1]["files"])


class Registry(unittest.TestCase):
    def test_a_malformed_registry_names_each_problem(self):
        _, _, errors = features.load(
            'colour = 1\n[[feature]]\nid = "Bad Id"\n[[feature]]\nid = "ok"\ncode = []\nextra = 1\n'
            '[[feature]]\nid = "ok"\nname = "Ok"\ncode = ["x"]\n'
        )
        self.assertEqual(errors, [
            "features.toml: unknown key 'colour'",
            "features.toml: feature 1: id must be lowercase words joined by hyphens",
            "features.toml: feature 2: unknown key 'extra'",
            "features.toml: ok: name is missing",
            "features.toml: ok: code must be a non-empty list of globs",
            "features.toml: ok: id used twice",
        ])

    def test_a_registry_that_does_not_parse_fails(self):
        with good_repo(**{"features.toml": "ignore = ["}) as repo:
            errors = repo.check().errors
        self.assertEqual(len(errors), 1)
        self.assertIn("does not parse", errors[0])

    def test_a_missing_spec_fails(self):
        with good_repo(**{"docs/alpha.md": None, "docs/other.md": ""}) as repo:
            errors = repo.check().errors
        self.assertEqual(errors[0], "features.toml: alpha: spec docs/alpha.md does not exist")

    def test_a_feature_without_a_spec_is_reported_not_failed(self):
        with good_repo() as repo:
            result = repo.check()
        self.assertEqual(result.errors, [])
        self.assertEqual(result.without_spec, ["beta"])

    def test_a_first_cut_is_reported_apart_from_the_features_without_a_spec(self):
        with good_repo(**{"features.toml": REGISTRY + "first_cut = true\n"}) as repo:
            result = repo.check()
        self.assertEqual(result.errors, [])
        self.assertEqual((result.without_spec, result.first_cuts), ([], ["beta"]))
        self.assertEqual([f["first_cut"] for f in result.features], [False, True])
        self.assertIn("beta: 1 file, first cut", features.render(result))
        self.assertIn("note: first cuts, specced as parts are split out: beta", features.render(result))

    def test_a_first_cut_with_a_spec_or_a_first_cut_that_is_not_a_boolean_fails(self):
        _, _, errors = features.load('[[feature]]\nid = "a"\nname = "A"\ncode = ["a/**"]\nspec = "a.md"\n'
                                     'first_cut = true\n[[feature]]\nid = "b"\nname = "B"\ncode = ["b/**"]\n'
                                     'first_cut = "yes"\n')
        self.assertEqual(errors, [
            "features.toml: a: a first cut has no spec; split the specced part into its own feature",
            "features.toml: b: first_cut must be true or false"])


class Decisions(unittest.TestCase):
    def test_a_feature_names_its_decision_records_by_path(self):
        with good_repo(**{"features.toml": NAMED, ALPHA_ADR: "# ADR-0001: Alpha\n"}) as repo:
            result = repo.check()
        self.assertEqual(result.errors, [])
        self.assertEqual([f["adrs"] for f in result.features], [[ALPHA_ADR], []])
        registry, _, _ = features.load(NAMED)
        self.assertEqual([f.adrs for f in registry], [(ALPHA_ADR,), ()])

    def test_a_decision_record_that_is_not_a_file_fails(self):
        with good_repo(**{"features.toml": NAMED}) as repo:
            errors = repo.check().errors
        self.assertEqual(errors, [f"features.toml: alpha: adr {ALPHA_ADR} is not a file"])

    def test_adrs_that_is_not_a_list_of_paths_fails(self):
        _, _, errors = features.load(NAMED.replace(f'adrs = ["{ALPHA_ADR}"]', f'adrs = "{ALPHA_ADR}"'))
        self.assertEqual(errors, ["features.toml: alpha: adrs must be a list of paths"])


class Statements(unittest.TestCase):
    def test_only_top_level_bullets_under_behaviour_are_statements(self):
        found = features.statements("docs/alpha.md", SPEC)
        self.assertEqual([s.line for s in found], [9, 11, 13, 18])
        self.assertIn("a nested bullet belongs to the statement above", found[2].text)

    def test_citations_are_backticked_test_ids_and_other_code_spans_are_not(self):
        found = features.statements("s.md", "## Behaviour\n\n- Uses `std::vector` and `a.b`.\n  `x/t.py::C::test_y`\n")
        self.assertEqual(found[0].citations, ("x/t.py::C::test_y",))

    def test_a_path_with_route_groups_and_parameters_is_a_citation(self):
        found = features.statements("s.md", "## Behaviour\n\n- Loads.\n  `src/routes/(app)/[id]/+page.test.ts::load::works`\n")
        self.assertEqual(found[0].citations, ("src/routes/(app)/[id]/+page.test.ts::load::works",))

    def test_a_statement_marked_untested_is_reported_not_failed(self):
        with good_repo() as repo:
            result = repo.check()
        self.assertEqual(result.errors, [])
        self.assertEqual([(u["spec"], u["line"]) for u in result.uncited], [("docs/alpha.md", 13)])
        self.assertEqual(result.untested, {"count": 1, "permitted": 1})
        self.assertEqual(result.features[0]["statements"], 4)
        self.assertEqual(result.features[0]["cited"], 3)

    def test_a_statement_that_neither_cites_a_test_nor_says_untested_fails(self):
        with good_repo(**{"docs/alpha.md": SPEC.replace("Not proved yet. `untested`", "Not proved yet.")}) as repo:
            errors = repo.check().errors
        self.assertEqual(errors[0], "docs/alpha.md:13: cites no test (add one, or mark it `untested`)")


    def test_a_spec_without_a_behaviour_section_is_all_statements(self):
        spec = "# Alpha\n\n## Input\n\n- Reads a line. `tests/test_alpha.py::Parsing::test_reads_a_line`\n\n## Output\n\n- Prose.\n"
        found = features.statements("docs/alpha.md", spec)
        self.assertEqual([(s.line, s.citations) for s in found],
                         [(5, ("tests/test_alpha.py::Parsing::test_reads_a_line",)), (9, ())])

    def test_a_spec_with_no_statements_fails(self):
        with good_repo(**{"docs/alpha.md": "# Alpha\n\nOnly prose.\n"}) as repo:
            errors = repo.check().errors
        self.assertIn("no statements", errors[0])

    def test_a_citation_that_does_not_resolve_fails_with_its_line(self):
        spec = SPEC.replace("test_reads_a_line`", "test_reads_two_lines`")
        with good_repo(**{"docs/alpha.md": spec}) as repo:
            errors = repo.check().errors
        self.assertEqual(errors, [
            "docs/alpha.md:9: tests/test_alpha.py::Parsing::test_reads_two_lines: test_reads_two_lines not found",
        ])


class Untested(unittest.TestCase):
    def test_more_untested_statements_than_permitted_fails(self):
        with good_repo(**{"features.toml": REGISTRY.replace("untested = 1", "untested = 0")}) as repo:
            errors = repo.check().errors
        self.assertEqual(errors, ["1 statements marked `untested`, features.toml permits 0: cite a test for the new ones"])

    def test_fewer_untested_statements_than_permitted_fails_until_the_number_is_lowered(self):
        with good_repo(**{"features.toml": REGISTRY.replace("untested = 1", "untested = 2")}) as repo:
            errors = repo.check().errors
        self.assertEqual(errors, ["1 statements marked `untested`, down from 2: set untested = 1 in features.toml"])

    def test_no_untested_key_permits_none(self):
        with good_repo(**{"features.toml": REGISTRY.replace("untested = 1\n", "")}) as repo:
            result = repo.check()
        self.assertEqual(result.untested, {"count": 1, "permitted": 0})
        self.assertEqual(len(result.errors), 1)

    def test_an_untested_that_is_not_a_whole_number_of_0_or_more_fails(self):
        for value in ("-1", "1.5", '"1"', "true"):
            with self.subTest(value=value):
                registry = REGISTRY.replace("untested = 1", f"untested = {value}")
                errors = features.policy(registry)[1]
                self.assertEqual(errors, ["features.toml: untested must be a whole number, 0 or more"])


class UnlinkedSpecs(unittest.TestCase):
    UNLINKED = "# Pkg\n\n- Reads. `tests/test_alpha.py::Parsing::test_reads_a_line`\n- Later. `untested`\n"

    def registry(self, specs: str) -> str:
        registry = REGISTRY.replace('ignore = ["docs/**"', 'ignore = ["docs/**", "pkg/**"')
        return registry.replace("untested = 1", f"untested = 2\nspecs = {specs}")

    def test_a_spec_no_feature_links_is_checked_when_specs_selects_it(self):
        with good_repo(**{"features.toml": self.registry('["pkg/spec/*.md"]'), "pkg/spec/area.md": self.UNLINKED,
                          "pkg/spec/README.md": "- an index, not a spec\n"}) as repo:
            result = repo.check()
        self.assertEqual(result.errors, [])
        self.assertEqual(result.unlinked_specs, ["pkg/spec/area.md"])
        self.assertEqual(result.untested, {"count": 2, "permitted": 2})

    def test_a_linked_spec_selected_by_specs_is_checked_once(self):
        with good_repo(**{"features.toml": REGISTRY.replace("untested = 1", 'untested = 1\nspecs = ["docs/*.md"]')}) as repo:
            result = repo.check()
        self.assertEqual(result.errors, [])
        self.assertEqual(result.unlinked_specs, [])
        self.assertEqual(result.untested["count"], 1)

    def test_a_broken_citation_in_an_unlinked_spec_fails(self):
        spec = self.UNLINKED.replace("test_reads_a_line", "test_gone")
        with good_repo(**{"features.toml": self.registry('["pkg/**/*.md"]'), "pkg/spec/area.md": spec}) as repo:
            errors = repo.check().errors
        self.assertEqual(errors[0], "pkg/spec/area.md:3: tests/test_alpha.py::Parsing::test_gone: test_gone not found")

    def test_a_bang_glob_excludes_and_a_specs_glob_that_matches_nothing_fails(self):
        files = {"features.toml": self.registry('["pkg/**/*.md", "!pkg/old/**", "lib/spec/*.md"]'),
                 "pkg/spec/area.md": self.UNLINKED, "pkg/old/notes.md": "- free-form notes\n"}
        with good_repo(**files) as repo:
            result = repo.check()
        self.assertEqual(result.unlinked_specs, ["pkg/spec/area.md"])
        self.assertEqual(result.errors, ["features.toml: specs 'lib/spec/*.md' matches no tracked file"])

    def test_specs_that_is_not_a_list_of_globs_fails(self):
        errors = features.policy(REGISTRY.replace("untested = 1", 'untested = 1\nspecs = "pkg/spec/*.md"'))[1]
        self.assertEqual(errors, ["features.toml: specs must be a list of globs"])


class Python(unittest.TestCase):
    def test_a_method_in_a_class_and_a_module_function_resolve(self):
        self.assertIsNone(features.resolve_python(PY_TEST, ["Parsing", "test_reads_a_line"]))
        self.assertIsNone(features.resolve_python(PY_TEST, ["test_free_function"]))

    def test_what_is_not_a_test_function_does_not_resolve(self):
        self.assertEqual(features.resolve_python(PY_TEST, ["Parsing", "helper"]), "helper is not a test function")
        self.assertEqual(features.resolve_python(PY_TEST, ["Parsing"]), "Parsing is not a test function")
        self.assertEqual(features.resolve_python(PY_TEST, ["Other", "test_x"]), "Other not found")
        self.assertEqual(features.resolve_python(PY_TEST, ["test_reads_a_line"]), "test_reads_a_line not found")

    def test_a_file_that_does_not_parse_or_exist_does_not_resolve(self):
        self.assertIn("does not parse", features.resolve_python("def (", ["test_x"]))
        with good_repo() as repo:
            self.assertEqual(features.resolve(repo.root, "tests/gone.py::test_x"), "tests/gone.py does not exist")
            self.assertEqual(features.resolve(repo.root, "src/alpha.py::test_x"), "test_x not found")
            self.assertEqual(features.resolve(repo.root, "docs/alpha.md::x"), "no resolver for .md files")


class JavaScript(unittest.TestCase):
    def test_a_test_inside_its_describe_resolves_with_modifiers_and_any_quote(self):
        for names in (["render", "aligns the columns"], ["render", "reads from GitHub's API"],
                      ["render", "nested", 'keeps "quotes"'], ["other", "has its own test"]):
            with self.subTest(names=names):
                self.assertIsNone(features.resolve_javascript(TS_TEST, names))

    def test_a_test_under_the_wrong_describe_does_not_resolve(self):
        self.assertEqual(features.resolve_javascript(TS_TEST, ["other", "aligns the columns"]),
                         "no test titled 'aligns the columns' inside 'other'")
        self.assertEqual(features.resolve_javascript(TS_TEST, ["render", "has its own test"]),
                         "no test titled 'has its own test' inside 'render'")

    def test_a_describe_is_not_a_test_and_a_test_is_not_a_describe(self):
        self.assertEqual(features.resolve_javascript(TS_TEST, ["render"]), "no test titled 'render'")
        self.assertEqual(features.resolve_javascript(TS_TEST, ["aligns the columns", "x"]),
                         "no describe block titled 'aligns the columns'")

    def test_a_top_level_test_resolves_by_its_title_alone(self):
        self.assertIsNone(features.resolve_javascript('test("works", () => {});', ["works"]))


class Main(unittest.TestCase):
    def test_the_real_registry_passes(self):
        root = Path(__file__).resolve().parent.parent
        out = io.StringIO()
        with redirect_stdout(out):
            status = features.main(["--json", "--root", str(root)])
        report = json.loads(out.getvalue())
        self.assertEqual(report["errors"], [])
        self.assertEqual(status, 0)
        self.assertIn("feature-registry", [f["id"] for f in report["features"]])

    def test_control_tower_s_features_name_the_decisions_that_shaped_them(self):
        root = Path(__file__).resolve().parent.parent
        registry, _, errors = features.load((root / features.REGISTRY).read_text(encoding="utf-8"))
        adrs = {f.id: f.adrs for f in registry}
        self.assertEqual(errors, [])
        self.assertIn("docs/adr/0022-decisions-in-the-index.md", adrs["index"])
        self.assertIn("docs/adr/0016-feature-registry.md", adrs["feature-registry"])
        self.assertIn("docs/adr/0021-static-browser.md", adrs["browser"])

    def test_errors_render_as_text_and_end_in_fail(self):
        with good_repo(**{"src/orphan.py": ""}) as repo:
            text = features.render(repo.check())
        self.assertTrue(text.endswith("FAIL"))
        self.assertIn("error: src/orphan.py: owned by no feature", text)
        self.assertIn("note: features without a spec: beta", text)
        self.assertIn("beta: 1 file, no spec", text)
        self.assertIn("alpha: 2 files, 3/4 statements cited", text)
        self.assertIn("untested: 1 of 1 permitted", text)


if __name__ == "__main__":
    unittest.main()
