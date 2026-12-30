"""Tests for scripts/flags.py. Standard library only:  python3 -m unittest discover -s scripts"""

import unittest

from flags import AREAS, LEVELS, Code, Flag, Link, Name, Value
from report_text import cell


def flag(*parts, mark="❌", area="quality", artifact=None) -> Flag:
    return Flag(mark, area, "jan-ru/example", artifact, parts)


class Flags(unittest.TestCase):
    def test_plain_text_is_the_parts_without_mark_subject_or_markdown(self):
        f = flag("gate ", Value("a|<b"), " failed in ", Code("sources.toml"), Link("run", "https://example.com/1"), ", once")
        self.assertEqual(f.plain(), "gate a|<b failed in sources.toml, once")  # the link is the flag's url
        for character in ("*", "`", "[", "\\"):
            self.assertNotIn(character, f.plain())

    def test_markdown_escapes_data_and_keeps_code_and_links(self):
        f = flag("gate ", Value("a|<b"), " failed in ", Code("sources.toml"), Link("run", "https://example.com/1"))
        self.assertEqual(f.markdown(), f"❌ **example**: gate {cell('a|<b')} failed in `sources.toml` "
                                       "([run](https://example.com/1))")

    def test_a_name_is_a_value_that_can_be_changed_in_the_plain_text(self):
        f = flag("gates failed: ", Name("src/a|b"), " at ", Value("edu/v1"))
        self.assertEqual(f.plain(names=str.upper), "gates failed: SRC/A|B at edu/v1")
        self.assertEqual(f.markdown(), "❌ **example**: gates failed: src/a\\|b at edu/v1")

    def test_the_subject_names_the_artifact_when_there_is_one(self):
        self.assertEqual(flag("x", artifact="edu").markdown(), "❌ **example · edu**: x")

    def test_the_url_is_the_first_link_s_and_none_without_one(self):
        self.assertIsNone(flag("x").url)
        self.assertEqual(flag(Link("a", "https://example.com/a"), Link("b", "https://example.com/b")).url,
                         "https://example.com/a")

    def test_the_level_follows_the_mark(self):
        self.assertEqual([flag(mark=m).level for m in LEVELS], list(LEVELS.values()))

    def test_an_unknown_mark_or_area_is_refused(self):
        with self.assertRaises(ValueError):
            flag(mark="✅", area=AREAS[0])
        with self.assertRaises(ValueError):
            flag(area="weather")


if __name__ == "__main__":
    unittest.main()
