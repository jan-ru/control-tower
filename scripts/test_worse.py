"""Tests for scripts/worse.py and scripts/worse_issue.sh. Standard library only:  python3 -m unittest discover -s scripts"""

import contextlib
import io
import json
import os
import re
import shutil
import stat
import subprocess
import tempfile
import unittest
from pathlib import Path

import worse

ROOT = Path(__file__).resolve().parent.parent
A, B, C = "jan-ru/a", "jan-ru/b", "jan-ru/c"


def repo(without_spec=0, untested=0, errors=0, **extra) -> dict:
    return {"metrics": {"features_without_spec": without_spec, "statements_untested": untested, "features": 9},
            "check_errors": [f"error {i}" for i in range(errors)], **extra}


def index(when="2026-12-09T06:51:00Z", **repos) -> dict:
    return {"generated_at": when, "repos": {k.replace("_", "/"): v for k, v in repos.items()}}


OLD = index(**{"jan-ru_a": repo(without_spec=1, untested=5), "jan-ru_b": repo(untested=2)})


class Compare(unittest.TestCase):
    def test_a_count_that_went_up_is_worse_and_one_that_went_down_is_better(self):
        new = index(**{"jan-ru_a": repo(without_spec=2, untested=3, errors=1), "jan-ru_b": repo(untested=2)})
        self.assertEqual(worse.compare(OLD, new), [{"repo": A, "unread": None,
                                                    "worse": {"features_without_spec": [1, 2], "check_errors": [0, 1]},
                                                    "better": {"statements_untested": [5, 3]}}])

    def test_a_gap_that_was_there_before_raises_nothing(self):
        self.assertEqual(worse.compare(OLD, OLD), [])
        self.assertFalse(worse.got_worse(worse.compare(OLD, OLD)))

    def test_a_repository_new_in_the_later_index_is_not_compared(self):
        new = {**OLD, "repos": {**OLD["repos"], C: repo(without_spec=40, untested=90)}}
        self.assertEqual(worse.compare(OLD, new), [])

    def test_a_repository_not_read_is_worse_only_when_it_was_read_before(self):
        unread = index(**{"jan-ru_a": repo(without_spec=1, untested=5, error="HTTP 404"), "jan-ru_b": repo(untested=2)})
        self.assertEqual([r["unread"] for r in worse.compare(OLD, unread)], ["HTTP 404"])
        self.assertEqual(worse.compare(unread, unread), [])

    def test_counts_other_than_the_gaps_are_not_compared(self):
        new = json.loads(json.dumps(OLD))
        new["repos"][A]["metrics"]["features"] = 1
        self.assertEqual(worse.compare(OLD, new), [])


class Body(unittest.TestCase):
    def test_nothing_worse_is_no_body_even_when_something_got_better(self):
        better = index(**{"jan-ru_a": repo(untested=0), "jan-ru_b": repo(untested=0)})
        self.assertEqual(worse.body(worse.compare(OLD, better), OLD, better, "2026-12-10"), "")

    def test_the_body_lists_each_worse_number_with_its_old_and_new_value_and_where_to_look_then_what_got_better(self):
        new = index("2026-12-10T06:51:00Z", **{"jan-ru_a": repo(without_spec=1, untested=7),
                                                "jan-ru_b": repo(untested=0, error="HTTP 500")})
        text = worse.body(worse.compare(OLD, new), OLD, new, "2026-12-10")
        self.assertIn("The collection of 2026-12-10", text)
        self.assertIn("- **jan-ru/a**: untested statements 5 → **7** (browser `#/gaps/jan-ru%2Fa`, or `ct gaps a`)",
                      text)
        self.assertIn("- **jan-ru/b**: not read in this run, kept from the run before: HTTP 500", text)
        self.assertIn("## Better\n\n- jan-ru/b: untested statements 2 → 0", text)
        self.assertLess(text.index("## Worse"), text.index("## Better"))


def schedules(**states) -> dict:
    """schedules.json with one job per keyword, `<repo>__<workflow>=state`, the repository under jan-ru."""
    doc = {"checked_at": "2026-12-10T06:40:00Z", "repos": {}}
    for key, state in states.items():
        r, workflow = key.split("__")
        doc["repos"].setdefault(f"jan-ru/{r}", {"checked_at": "2026-12-10T06:40:00Z", "jobs": []})["jobs"].append(
            {"workflow": workflow, "state": state, "last_run": {"at": "2026-12-09T18:10:00Z", "conclusion": "failure",
                                                                "url": "https://github.com/x/actions/runs/1"}})
    return doc


class Jobs(unittest.TestCase):
    """Scheduled jobs (schedules.json, scripts/schedules.py): a change of state between two runs."""

    def test_a_job_that_was_ok_and_is_not_is_worse_and_one_that_is_ok_again_is_better(self):
        old = schedules(a__backup="ok", a__docs="ok", b__probe="failing", b__weekly="ok")
        new = schedules(a__backup="failing", a__docs="late", b__probe="ok", b__weekly="disabled")
        self.assertEqual(worse.compare_jobs(old, new), [
            {"repo": "jan-ru/a", "workflow": "backup", "before": "ok", "after": "failing", "kind": "schedule"},
            {"repo": "jan-ru/a", "workflow": "docs", "before": "ok", "after": "late", "kind": "schedule"},
            {"repo": "jan-ru/b", "workflow": "probe", "before": "failing", "after": "ok", "kind": "schedule"},
            {"repo": "jan-ru/b", "workflow": "weekly", "before": "ok", "after": "disabled", "kind": "schedule"},
        ])

    def test_a_watched_workflow_is_named_as_such(self):
        old, new = schedules(a__docs="ok"), schedules(a__docs="missing")
        new["repos"]["jan-ru/a"]["jobs"][0]["kind"] = "watched"
        rows = worse.compare_jobs(old, new)
        self.assertEqual(rows, [{"repo": "jan-ru/a", "workflow": "docs", "before": "ok", "after": "missing", "kind": "watched"}])
        self.assertIn("- **jan-ru/a**: watched workflow docs ok → **missing** (REPORT.md, Scheduled jobs)",
                      worse.body([], {}, {}, "2026-12-10", rows))

    def test_a_file_from_before_kind_compares_without_false_changes_and_its_watched_flag_still_counts(self):
        old, new = schedules(a__docs="ok", a__backup="ok"), schedules(a__docs="missing", a__backup="ok")
        old["repos"]["jan-ru/a"]["jobs"][0]["watched"] = True  # schedules.json as #176 wrote it
        new["repos"]["jan-ru/a"]["jobs"][0]["kind"] = "watched"
        new["repos"]["jan-ru/a"]["jobs"][1]["kind"] = "schedule"
        self.assertEqual(worse.compare_jobs(old, new),
                         [{"repo": "jan-ru/a", "workflow": "docs", "before": "ok", "after": "missing", "kind": "watched"}])
        legacy = schedules(a__docs="missing")
        legacy["repos"]["jan-ru/a"]["jobs"][0]["watched"] = True
        [row] = worse.compare_jobs(old, legacy)
        self.assertEqual(row["kind"], "watched")

    def test_a_job_that_stays_failing_or_is_new_raises_nothing(self):
        old = schedules(a__backup="failing")
        new = schedules(a__backup="failing", a__new="failing", c__probe="late")
        self.assertEqual(worse.compare_jobs(old, new), [])
        self.assertFalse(worse.got_worse([], worse.compare_jobs(old, new)))

    def test_a_change_between_two_states_that_are_not_ok_is_not_compared(self):
        self.assertEqual(worse.compare_jobs(schedules(a__x="late"), schedules(a__x="failing")), [])

    def test_a_job_that_got_worse_is_in_the_body_even_when_no_number_did(self):
        jobs = worse.compare_jobs(schedules(a__backup="ok", b__probe="failing"),
                                  schedules(a__backup="failing", b__probe="ok"))
        text = worse.body([], OLD, OLD, "2026-12-10", jobs)
        self.assertIn("- **jan-ru/a**: scheduled job backup ok → **failing** (REPORT.md, Scheduled jobs)", text)
        self.assertIn("## Better\n\n- jan-ru/b: scheduled job probe failing → ok", text)

    def test_a_job_that_is_only_better_is_no_body(self):
        jobs = worse.compare_jobs(schedules(b__probe="failing"), schedules(b__probe="ok"))
        self.assertEqual(worse.body([], OLD, OLD, "2026-12-10", jobs), "")

    def test_main_compares_the_jobs_when_given_both_files_and_skips_them_when_one_is_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            old, sched_old, sched_new = Path(tmp, "old.json"), Path(tmp, "s-old.json"), Path(tmp, "s-new.json")
            old.write_text(json.dumps(OLD), encoding="utf-8")
            sched_old.write_text(json.dumps(schedules(a__backup="ok")), encoding="utf-8")
            sched_new.write_text(json.dumps(schedules(a__backup="failing")), encoding="utf-8")
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                self.assertEqual(worse.main([str(old), str(old), "--schedules", str(sched_old), str(sched_new)]), 0)
            self.assertIn("scheduled job backup ok → **failing**", out.getvalue())
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                self.assertEqual(worse.main([str(old), str(old), "--schedules", str(Path(tmp, "none.json")), str(sched_new)]), 0)
            self.assertEqual(out.getvalue(), "")


class Main(unittest.TestCase):
    def run_main(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = worse.main(list(args))
        return code, out.getvalue(), err.getvalue()

    def test_prints_the_body_or_nothing_and_exits_0_and_2_on_an_unreadable_index(self):
        with tempfile.TemporaryDirectory() as tmp:
            old, new = Path(tmp, "old.json"), Path(tmp, "new.json")
            old.write_text(json.dumps(OLD), encoding="utf-8")
            new.write_text(json.dumps(index(**{"jan-ru_a": repo(without_spec=3, untested=5)})), encoding="utf-8")
            code, out, _ = self.run_main(str(old), str(new), "--date", "2026-12-10")
            self.assertEqual((code, out.startswith("The collection of 2026-12-10")), (0, True))
            self.assertEqual(self.run_main(str(old), str(old))[:2], (0, ""))
            code, out, err = self.run_main(str(old), str(Path(tmp, "missing.json")))
            self.assertEqual((code, out), (2, ""))
            self.assertIn("cannot read an index", err)


FAKE_GH = """#!/usr/bin/env bash
printf '%s\\n' "$*" >> "$FAKE_GH_LOG"
case "$1 $2" in
  "issue list") printf '%s' "${FAKE_OPEN:-}" ;;
  "issue view") printf '%s' "${FAKE_BODY:-}" ;;
esac
"""


@unittest.skipIf(os.name == "nt" and not os.environ.get("CI"), "needs a POSIX bash; CI runs it")
class Issue(unittest.TestCase):
    """scripts/worse_issue.sh with a stand-in `gh` that logs its arguments and answers `issue list` and `issue view`."""

    def setUp(self):
        if shutil.which("bash") is None:
            self.fail("bash is needed to test worse_issue.sh")
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        fake = self.tmp / "bin" / "gh"
        fake.parent.mkdir()
        fake.write_text(FAKE_GH, encoding="utf-8", newline="\n")
        fake.chmod(fake.stat().st_mode | stat.S_IEXEC)
        self.old, self.new = self.tmp / "old.json", self.tmp / "new.json"
        self.old.write_text(json.dumps(OLD), encoding="utf-8")

    def run_script(self, new: dict | None, open_issue: str = "", body: str = "", jobs: tuple[dict, dict] | None = None) -> list[str]:
        if new is not None:
            self.new.write_text(json.dumps(new), encoding="utf-8")
        extra = []
        if jobs is not None:
            extra = [str(self.tmp / "s-old.json"), str(self.tmp / "s-new.json")]
            for path, doc in zip(extra, jobs):
                Path(path).write_text(json.dumps(doc), encoding="utf-8")
        log = self.tmp / "gh.log"
        env = {**os.environ, "PATH": f"{self.tmp / 'bin'}{os.pathsep}{os.environ['PATH']}", "FAKE_GH_LOG": str(log),
               "FAKE_OPEN": open_issue, "FAKE_BODY": body}
        subprocess.run(["bash", str(ROOT / "scripts" / "worse_issue.sh"), str(self.old), str(self.new), "2026-12-10", *extra],
                       env=env, check=True, capture_output=True, text=True)
        return log.read_text(encoding="utf-8").splitlines() if log.exists() else []

    WORSE = index(**{"jan-ru_a": repo(without_spec=1, untested=6), "jan-ru_b": repo(untested=2)})

    def test_a_job_that_got_worse_opens_the_issue_when_the_schedules_are_passed(self):
        calls = self.run_script(OLD, jobs=(schedules(a__backup="ok"), schedules(a__backup="failing")))
        self.assertTrue(calls[-1].startswith("issue create --title What got worse: 2026-12-10"))
        later = self.run_script(OLD, jobs=(schedules(a__backup="ok"), schedules(a__backup="ok")))[len(calls):]
        self.assertEqual([c.split(" --")[0] for c in later], ["issue list"])  # nothing worse, nothing open: only the lookup

    def test_something_worse_and_no_issue_open_opens_one_titled_with_the_date(self):
        calls = self.run_script(self.WORSE)
        self.assertTrue(calls[0].startswith("issue list --label what-got-worse --state open"))
        self.assertTrue(calls[1].startswith("label create what-got-worse"))
        self.assertTrue(calls[2].startswith("issue create --title What got worse: 2026-12-10 --label what-got-worse"))
        self.assertEqual(len(calls), 3)

    def test_an_open_issue_is_updated_and_commented_only_when_its_worse_lines_change(self):
        same = worse.body(worse.compare(OLD, self.WORSE), OLD, self.WORSE, "2026-12-09")
        calls = self.run_script(self.WORSE, open_issue="7", body=same)
        self.assertEqual([c.split(" --")[0] for c in calls], ["issue list", "issue view 7", "issue edit 7"])
        calls = self.run_script(None, open_issue="7", body="- **jan-ru/a**: something else")
        self.assertEqual([c.split(" --")[0] for c in calls[3:]], ["issue list", "issue view 7", "issue edit 7",
                                                                   "issue comment 7"])

    def test_nothing_worse_closes_the_open_issue_and_does_nothing_without_one(self):
        self.assertEqual(self.run_script(OLD, open_issue="7")[1:],
                         ["issue close 7 --comment Nothing got worse in the collection of 2026-12-10."])
        (self.tmp / "gh.log").unlink()
        self.assertEqual(len(self.run_script(OLD)), 1)                  # only the lookup

    def test_without_a_previous_index_nothing_is_compared_or_asked(self):
        self.old.unlink()
        self.assertEqual(self.run_script(self.WORSE), [])


class Workflow(unittest.TestCase):
    """.github/workflows/collect.yml, read as text: the runner has no YAML parser in the standard library."""

    def test_collect_yml_keeps_the_previous_index_and_reports_what_got_worse_after_any_collection(self):
        text = (ROOT / ".github" / "workflows" / "collect.yml").read_text(encoding="utf-8")
        self.assertRegex(text, r"(?m)^permissions:\n  contents: write\n  issues: write")
        # The step keeps the index from before index.py (scripts/test_collect_and_commit.py), before this one runs.
        self.assertLess(text.index("scripts/collect_and_commit.sh history"), text.index("- name: Report what got worse"))
        step = text[text.index("- name: Report what got worse"):]
        self.assertIn("if: ${{ !cancelled() }}", step)
        self.assertIn("GH_TOKEN: ${{ github.token }}", step)
        self.assertRegex(step, r'scripts/worse_issue\.sh "\$RUNNER_TEMP/previous-index\.json" history/index\.json '
                               r'"\$\(date -u \+%F\)"\s+"\$RUNNER_TEMP/previous-schedules\.json" history/schedules\.json')
        self.assertTrue(os.access(ROOT / "scripts" / "worse_issue.sh", os.X_OK) or os.name == "nt")


if __name__ == "__main__":
    unittest.main()
