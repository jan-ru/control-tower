"""Tests for sources.py: sources.toml, read and checked in one place (#182)."""

from __future__ import annotations

import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

import sources
from timestamps import instant

RELEASE = '[[source]]\nrepo = "jan-ru/a"\nkind = "release"\n'
ARTIFACT = '[[source]]\nrepo = "jan-ru/b"\nkind = "artifact"\nname = "metrics"\nbranch = "main"\n'


def problems(text: str) -> list[str]:
    try:
        sources.parse(text)
    except sources.SourcesError as error:
        return error.problems
    return []


class Load(unittest.TestCase):
    def test_the_repository_s_own_sources_toml_is_valid(self):
        config = sources.load(Path(__file__).resolve().parent.parent)
        self.assertIn("jan-ru/control-tower", [s["repo"] for s in config["source"]])

    def test_load_reads_sources_toml_under_the_root_and_repos_lists_them_in_order(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "sources.toml").write_text("release_overdue_days = 7\n" + RELEASE + ARTIFACT, encoding="utf-8")
            config = sources.load(Path(tmp))
        self.assertEqual(config["release_overdue_days"], 7)
        self.assertEqual(sources.repos(config), ["jan-ru/a", "jan-ru/b"])

    def test_a_valid_file_reads_as_tomllib_reads_it(self):
        text = "advisory_grace_days = 3\n" + RELEASE + 'releases = 5\nwatch = ["docs.yml"]\n' + ARTIFACT
        config = sources.parse(text)
        self.assertEqual(config["source"][0], {"repo": "jan-ru/a", "kind": "release", "releases": 5, "watch": ["docs.yml"]})
        self.assertEqual(config["advisory_grace_days"], 3)


    def test_the_repository_s_own_sources_all_have_an_id_and_a_default_branch(self):
        listed = sources.load(Path(__file__).resolve().parent.parent)["source"]
        self.assertEqual([s["repo"] for s in listed if "id" not in s or "default_branch" not in s], [])


class Check(unittest.TestCase):
    def test_an_unknown_key_of_a_source_is_named_with_its_repository(self):
        self.assertEqual(problems(RELEASE + 'wacth = ["docs.yml"]\n'), ["jan-ru/a: unknown key 'wacth'"])

    def test_a_key_of_the_other_kind_is_refused(self):
        self.assertEqual(problems(RELEASE + 'branch = "main"\n'), ["jan-ru/a: 'branch' is not a key of a release source"])
        self.assertEqual(problems(ARTIFACT + "releases = 3\n"), ["jan-ru/b: 'releases' is not a key of an artifact source"])

    def test_an_unknown_setting_is_named(self):
        self.assertEqual(problems("release_overdue_dyas = 7\n" + RELEASE), ["unknown setting 'release_overdue_dyas'"])

    def test_an_unknown_kind_is_named_as_before(self):
        self.assertEqual(problems(RELEASE + '[[source]]\nrepo = "jan-ru/b"\nkind = "nightly"\n'),
                         ["jan-ru/b: unknown kind 'nightly'"])

    def test_required_keys_must_be_there(self):
        self.assertEqual(problems('[[source]]\nkind = "release"\n'), ["source 1: no repo"])
        self.assertEqual(problems('[[source]]\nrepo = "jan-ru/a"\n'), ["jan-ru/a: unknown kind None"])
        self.assertEqual(problems('[[source]]\nrepo = "jan-ru/b"\nkind = "artifact"\nname = "metrics"\n'),
                         ["jan-ru/b: no branch"])
        self.assertEqual(problems("release_overdue_days = 7\n"), ["no [[source]]"])

    def test_values_have_their_type(self):
        cases = {
            '[[source]]\nrepo = "a"\nkind = "release"\n': "a: repo is not owner/name",
            RELEASE + "releases = 0\n": "jan-ru/a: releases is not a whole number above 0",
            RELEASE + "releases = true\n": "jan-ru/a: releases is not a whole number above 0",
            RELEASE + 'watch = "docs.yml"\n': "jan-ru/a: watch is not a list of workflow files",
            RELEASE + 'watch = [""]\n': "jan-ru/a: watch is not a list of workflow files",
            ARTIFACT.replace('"main"', "1"): "jan-ru/b: branch is not text",
            RELEASE + 'probe = "yes"\n': "jan-ru/a: probe is not true or false",
            RELEASE + 'development_apart = "yes"\n': "jan-ru/a: development_apart is not true or false",
            'dora_window_days = "90"\n' + RELEASE: "dora_window_days is not a whole number above 0",
        }
        for text, problem in cases.items():
            with self.subTest(problem=problem):
                self.assertEqual(problems(text), [problem])

    def test_a_source_may_say_it_probes(self):
        self.assertEqual(problems(RELEASE + "probe = true\n"), [])

    def test_a_source_may_count_its_development_tools_apart(self):
        self.assertEqual(problems(RELEASE + "development_apart = true\n"), [])

    def test_one_repository_may_be_several_sources(self):
        self.assertEqual(problems(RELEASE + ARTIFACT.replace("jan-ru/b", "jan-ru/a")), [])

    def test_an_id_is_a_whole_number_above_0_and_a_default_branch_is_text(self):
        self.assertEqual(problems(RELEASE + 'id = 5\ndefault_branch = "main"\n'), [])
        for bad in ('"5"', "0", "true", "1.5", "[5]"):
            self.assertEqual(problems(RELEASE + f"id = {bad}\n"), ["jan-ru/a: id is not a whole number above 0"])
        for bad in ("5", '""'):
            self.assertEqual(problems(RELEASE + f"default_branch = {bad}\n"), ["jan-ru/a: default_branch is not text"])

    def test_two_sources_of_one_repository_agree_and_two_repositories_never_share_an_id(self):
        again = RELEASE + "id = 5\n" + RELEASE + "id = 6\n"
        self.assertEqual(problems(again), ["jan-ru/a: its sources differ in id"])
        self.assertEqual(problems(RELEASE + "id = 5\n" + ARTIFACT + "id = 5\n"), ["jan-ru/b: id 5 is jan-ru/a's"])
        branches = RELEASE + 'default_branch = "main"\n' + RELEASE + 'default_branch = "trunk"\n'
        self.assertEqual(problems(branches), ["jan-ru/a: its sources differ in default_branch"])

    def test_not_applicable_names_known_figures_each_with_a_reason(self):
        self.assertEqual(problems(RELEASE + 'not_applicable = { type_errors = "No typed code" }\n'), [])
        cases = {
            'not_applicable = "tests"\n': "jan-ru/a: not_applicable is not a table of figures with reasons",
            "not_applicable = {}\n": "jan-ru/a: not_applicable is not a table of figures with reasons",
            'not_applicable = { types = "No typed code" }\n': "jan-ru/a: not_applicable: unknown figure 'types'",
            'not_applicable = { tests = " " }\n': "jan-ru/a: not_applicable: no reason for tests",
            "not_applicable = { tests = true }\n": "jan-ru/a: not_applicable: no reason for tests",
        }
        for text, problem in cases.items():
            with self.subTest(text):
                self.assertEqual(problems(RELEASE + text), [problem])

    def test_two_sources_of_one_repository_agree_on_what_does_not_apply(self):
        one, other = ('not_applicable = { tests = "None" }\n', 'not_applicable = { coverage = "None" }\n')
        self.assertEqual(problems(RELEASE + one + RELEASE + one), [])
        reason = 'not_applicable = { tests = "Another reason" }\n'
        # The last is two sources more, which both differ: still one problem.
        for rest in (other, "", reason, other + RELEASE + reason):
            with self.subTest(rest):
                self.assertEqual(problems(RELEASE + one + RELEASE + rest),
                                 ["jan-ru/a: its sources differ in not_applicable"])

    def test_sources_are_compared_when_something_else_is_wrong_too(self):
        text = "fix_release_dayz = 2\n" + RELEASE + "id = 5\n" + RELEASE + "id = 6\n" + ARTIFACT + "id = [5]\n"
        self.assertEqual(problems(text), ["unknown setting 'fix_release_dayz'",
                                          "jan-ru/b: id is not a whole number above 0",
                                          "jan-ru/a: its sources differ in id"])

    def test_every_problem_is_reported_at_once_in_the_error_text(self):
        with self.assertRaises(sources.SourcesError) as raised:
            sources.parse("fix_release_dayz = 2\n" + RELEASE + "wacth = []\n")
        self.assertEqual(str(raised.exception),
                         "sources.toml: unknown setting 'fix_release_dayz'\nsources.toml: jan-ru/a: unknown key 'wacth'")

    def test_a_file_that_is_not_toml_is_a_sources_error(self):
        with self.assertRaises(sources.SourcesError) as raised:
            sources.parse("[[source]\n")
        self.assertTrue(str(raised.exception).startswith("sources.toml: not TOML: "))


class Instant(unittest.TestCase):
    def test_a_timestamp_reads_in_utc_whatever_its_offset(self):
        self.assertEqual(instant("2026-12-08T05:00:00Z"), datetime(2026, 12, 8, 5, tzinfo=timezone.utc))
        self.assertEqual(instant("2026-12-08T06:00:00+01:00"), datetime(2026, 12, 8, 5, tzinfo=timezone.utc))
        self.assertEqual(instant("2026-12-08T06:00:00+01:00").utcoffset(), timedelta(0))

    def test_a_timestamp_without_an_offset_is_taken_as_utc(self):
        self.assertEqual(instant("2026-12-08T05:00:00"), datetime(2026, 12, 8, 5, tzinfo=timezone.utc))


if __name__ == "__main__":
    unittest.main()
