"""Tests for scripts/schedules.py (docs/specs/collector.md, "Scheduled jobs"). Standard library only, no network:
python3 -m unittest discover -s scripts
"""

import contextlib
import io
import json
import tempfile
import unittest
import urllib.parse
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

import collect
import schedules

NOW = datetime(2026, 12, 17, 12, 0, tzinfo=timezone.utc)
DAY = timedelta(days=1)


class Cron(unittest.TestCase):
    def test_cron_lines_are_read_from_the_workflow_text_quoted_or_not_with_or_without_a_comment(self):
        text = (
            "name: x\non:\n  schedule:\n"
            "    - cron: \"30 6 * * *\" # daily\n"
            "    - cron: '0 9 * * 6'\n"
            "    - cron: 0 18 * * 1-5\n"
            "  workflow_dispatch:\n"
            "jobs:\n  a:\n    run: echo cron: not this\n"
        )
        self.assertEqual(schedules.cron_lines(text), ["30 6 * * *", "0 9 * * 6", "0 18 * * 1-5"])

    def test_a_workflow_without_a_schedule_has_no_cron_lines(self):
        self.assertEqual(schedules.cron_lines("on:\n  push:\n    branches: [main]\n"), [])

    def test_the_cadence_reads_in_plain_words(self):
        for line, words in [
            ("30 6 * * *", "daily at 06:30 UTC"),
            ("0 6,18 * * *", "daily at 06:00 and 18:00 UTC"),
            ("0 9 * * 6", "weekly on Saturday at 09:00 UTC"),
            ("0 8 * * 1-5", "on Monday, Tuesday, Wednesday, Thursday and Friday at 08:00 UTC"),
            ("0 6 1 * *", "monthly on day 1 at 06:00 UTC"),
            ("15 * * * *", "hourly at :15"),
            ("*/10 * * * *", "every 10 minutes"),
            ("* * * * *", "every minute"),
            ("0 7 * * 0", "weekly on Sunday at 07:00 UTC"),
            ("0 7 * * 7", "weekly on Sunday at 07:00 UTC"),
        ]:
            with self.subTest(line=line):
                self.assertEqual(schedules.cadence(line), words)

    def test_a_schedule_with_no_short_description_has_no_cadence(self):
        self.assertIsNone(schedules.cadence("0 6 1-7 2 1"))

    def test_the_interval_is_the_longest_gap_between_two_runs(self):
        for lines, gap in [
            (["30 6 * * *"], DAY),
            (["0 9 * * 6"], 7 * DAY),
            (["0 8 * * 1-5"], 3 * DAY),  # Friday to Monday, not the one day between weekdays
            (["0 6,18 * * *"], timedelta(hours=12)),
            (["0 6 * * *", "0 7 * * *"], timedelta(hours=23)),  # two lines of one workflow run together
            (["*/10 * * * *"], timedelta(minutes=10)),
            (["0 6 1 * *"], 31 * DAY),
        ]:
            with self.subTest(lines=lines):
                self.assertEqual(schedules.longest_gap(lines), gap)

    def test_day_of_month_and_day_of_week_both_restricted_fire_on_either(self):
        # On the 1st, and on every Monday: never more than a week apart.
        self.assertLessEqual(schedules.longest_gap(["0 6 1 * 1"]), 7 * DAY)

    def test_a_line_that_cannot_be_read_has_no_interval_or_cadence(self):
        for line in ["0 6 * *", "61 6 * * *", "0 6 * * MON", "@daily", "0 6 30 2 *"]:  # the last never fires
            with self.subTest(line=line):
                self.assertIsNone(schedules.longest_gap([line]))
                self.assertIsNone(schedules.cadence(line))


def run(at, conclusion="success", number=1):
    return {"at": at, "conclusion": conclusion, "url": f"https://github.com/jan-ru/a/actions/runs/{number}"}


class State(unittest.TestCase):
    CREATED = "2026-11-01T10:00:00+01:00"

    def test_a_run_within_twice_the_interval_that_succeeded_is_ok(self):
        self.assertEqual(schedules.state("active", run("2026-12-16T06:30:00Z"), self.CREATED, DAY, NOW), "ok")

    def test_no_run_within_twice_the_interval_is_late(self):
        self.assertEqual(schedules.state("active", run("2026-12-15T12:00:00Z"), self.CREATED, DAY, NOW), "ok")  # exactly twice
        self.assertEqual(schedules.state("active", run("2026-12-15T11:59:00Z"), self.CREATED, DAY, NOW), "late")

    def test_a_workflow_that_never_ran_is_late_only_twice_the_interval_after_it_was_added(self):
        self.assertEqual(schedules.state("active", None, "2026-12-11T00:00:00Z", 7 * DAY, NOW), "ok")
        self.assertEqual(schedules.state("active", None, "2026-11-01T00:00:00Z", 7 * DAY, NOW), "late")

    def test_the_latest_run_that_failed_is_failing(self):
        for conclusion in ("failure", "timed_out", "startup_failure"):
            with self.subTest(conclusion=conclusion):
                self.assertEqual(schedules.state("active", run("2026-12-17T06:30:00Z", conclusion), self.CREATED, DAY, NOW),
                                 "failing")
        self.assertEqual(schedules.state("active", run("2026-12-17T06:30:00Z", "cancelled"), self.CREATED, DAY, NOW), "ok")

    def test_late_comes_before_failing(self):
        self.assertEqual(schedules.state("active", run("2026-12-01T06:30:00Z", "failure"), self.CREATED, DAY, NOW), "late")

    def test_a_disabled_workflow_is_disabled(self):
        for state in ("disabled_manually", "disabled_inactivity"):
            with self.subTest(state=state):
                self.assertEqual(schedules.state(state, run("2026-12-17T06:30:00Z"), self.CREATED, DAY, NOW), "disabled")

    def test_without_an_interval_only_the_latest_run_counts(self):
        self.assertEqual(schedules.state("active", run("2020-01-01T00:00:00Z"), self.CREATED, None, NOW), "ok")
        self.assertEqual(schedules.state("active", run("2020-01-01T00:00:00Z", "failure"), self.CREATED, None, NOW), "failing")


def not_found(endpoint):
    return collect.GhError(1, ["gh", "api", endpoint], b"", b"gh: Not Found (HTTP 404)")


class FakeActions:
    """A stand-in for `gh api`: per repository its workflows, their files and their scheduled runs."""

    def __init__(self, repos: dict):
        self.repos = repos  # repo -> {"workflows": [...], "files": {path: text}, "runs": {id: [run, ...]}} or an exception
        self.calls = []

    def __call__(self, *args):
        endpoint = args[-1]
        self.calls.append(args)
        path, _, query = endpoint.partition("?")
        parts = path.split("/")
        repo = "/".join(parts[1:3])
        found = self.repos[repo]
        if isinstance(found, Exception):
            raise found
        rest = "/".join(parts[3:])
        params = urllib.parse.parse_qs(query)
        if rest == "actions/workflows":
            return json.dumps({"total_count": len(found["workflows"]), "workflows": found["workflows"]}).encode()
        if rest.startswith("contents/"):
            assert "Accept: application/vnd.github.raw+json" in args, args
            name = urllib.parse.unquote(rest.removeprefix("contents/"))
            if name not in found["files"]:
                raise not_found(endpoint)
            return found["files"][name].encode()
        if rest.startswith("actions/workflows/") and rest.endswith("/runs") and "event" not in params \
                and params["status"] != ["completed"]:
            # a watched workflow's runs: its latest of one conclusion, whatever the event
            assert params["per_page"] == ["1"], params
            runs = [r for r in found["runs"].get(int(parts[5]), []) if r.get("conclusion") == params["status"][0]]
            return json.dumps({"workflow_runs": runs[:1]}).encode()
        if rest.startswith("actions/workflows/") and rest.endswith("/runs") and "event" not in params:
            # Dependabot's runs: event `dynamic`, listed newest first a page at a time and matched by their title
            assert params["status"] == ["completed"] and params["per_page"] == ["100"], params
            runs = [r for r in found["runs"].get(int(parts[5]), []) if r["status"] == "completed"]
            page = int(params["page"][0])
            return json.dumps({"workflow_runs": runs[(page - 1) * 100:page * 100]}).encode()
        if rest.startswith("actions/workflows/") and rest.endswith("/runs"):
            assert params["event"] == ["schedule"] and params["per_page"] == ["1"], params
            runs = found["runs"].get(int(parts[5]), [])
            status = params["status"][0]
            listed = [r for r in runs if r["status"] == "completed"] if status == "completed" else \
                [r for r in runs if r.get("conclusion") == status]
            return json.dumps({"workflow_runs": listed[:1]}).encode()
        if rest == "commits":
            assert params["path"] == [".github/dependabot.yml"] and params["per_page"] == ["1"], params
            return json.dumps([{"commit": {"committer": {"date": d}}} for d in found.get("commits", [])][:1]).encode()
        raise AssertionError(f"unexpected call {endpoint}")


def workflow(id_, path, state="active", created_at="2026-11-01T10:00:00.000+01:00"):
    return {"id": id_, "name": Path(path).stem, "path": path, "state": state, "created_at": created_at}


def api_run(created_at, conclusion="success", status="completed", number=1, title="w"):
    return {"created_at": created_at, "status": status, "conclusion": conclusion, "display_title": title,
            "html_url": f"https://github.com/jan-ru/a/actions/runs/{number}"}


WEEKLY = "on:\n  schedule:\n    - cron: '0 9 * * 6' # Saturday 09:00 UTC\n  workflow_dispatch:\n"
CI = "on:\n  push:\n"


class Fetch(unittest.TestCase):
    def test_only_workflows_with_a_schedule_are_listed_with_their_runs_and_state(self):
        api = FakeActions({"jan-ru/a": {
            "workflows": [workflow(1, ".github/workflows/weekly-builds.yml"), workflow(2, ".github/workflows/ci.yml"),
                          workflow(3, "dynamic/dependabot/dependabot-updates")],
            "files": {".github/workflows/weekly-builds.yml": WEEKLY, ".github/workflows/ci.yml": CI},
            "runs": {1: [api_run("2026-12-17T09:00:00Z", status="in_progress", conclusion=None, number=3),
                         api_run("2026-12-12T09:04:02Z", "failure", number=2),
                         api_run("2026-12-05T09:03:00Z", number=1)]},
        }})
        jobs = schedules.repo_jobs(api, "jan-ru/a", NOW)
        self.assertEqual(jobs, [{
            "workflow": "weekly-builds", "path": ".github/workflows/weekly-builds.yml", "schedule": ["0 9 * * 6"],
            "cadence": "weekly on Saturday at 09:00 UTC", "interval_hours": 168.0,
            "last_run": {"at": "2026-12-12T09:04:02Z", "conclusion": "failure", "url": "https://github.com/jan-ru/a/actions/runs/2"},
            "last_success": {"at": "2026-12-05T09:03:00Z", "url": "https://github.com/jan-ru/a/actions/runs/1"},
            "state": "failing", "kind": "schedule",
        }])
        self.assertFalse(any("contents/dynamic" in a[-1] for a in api.calls))  # Dependabot and the like have no workflow file

    def test_a_repository_without_scheduled_workflows_has_no_jobs(self):
        api = FakeActions({"jan-ru/a": {"workflows": [workflow(2, ".github/workflows/ci.yml")],
                                        "files": {".github/workflows/ci.yml": CI}, "runs": {}}})
        self.assertEqual(schedules.repo_jobs(api, "jan-ru/a", NOW), [])
        api = FakeActions({"jan-ru/a": {"workflows": [], "files": {}, "runs": {}}})
        self.assertEqual(schedules.repo_jobs(api, "jan-ru/a", NOW), [])

    def test_a_workflow_whose_file_is_gone_is_left_out(self):
        api = FakeActions({"jan-ru/a": {"workflows": [workflow(1, ".github/workflows/collector.yml")], "files": {}, "runs": {}}})
        self.assertEqual(schedules.repo_jobs(api, "jan-ru/a", NOW), [])

    def test_a_job_that_never_ran_has_no_runs_and_is_measured_from_when_it_was_added(self):
        api = FakeActions({"jan-ru/a": {"workflows": [workflow(1, ".github/workflows/w.yml", created_at="2026-12-16T10:00:00Z")],
                                        "files": {".github/workflows/w.yml": WEEKLY}, "runs": {}}})
        [job] = schedules.repo_jobs(api, "jan-ru/a", NOW)
        self.assertEqual((job["last_run"], job["last_success"], job["state"]), (None, None, "ok"))

    def test_a_schedule_that_cannot_be_read_is_kept_as_written_without_cadence_or_interval(self):
        api = FakeActions({"jan-ru/a": {"workflows": [workflow(1, ".github/workflows/w.yml")],
                                        "files": {".github/workflows/w.yml": "on:\n  schedule:\n    - cron: '@daily'\n"},
                                        "runs": {1: [api_run("2026-01-01T00:00:00Z")]}}})
        [job] = schedules.repo_jobs(api, "jan-ru/a", NOW)
        self.assertEqual((job["schedule"], job["cadence"], job["interval_hours"], job["state"]), (["@daily"], None, None, "ok"))


# The hard parts of the real configurations (finance-tools, cap-tools, .github): comments, quoted and unquoted values,
# a `directories:` list, and `ignore:` and `groups:` blocks whose own lists are not directories.
CONFIG = """\
# Version updates run twice a month.
version: 2
updates:
  # uv.lock is the single source of truth.
  - package-ecosystem: "uv"
    directory: "/"
    schedule:
      interval: "cron"
      cronjob: "0 5 1,15 * *" # the 1st and the 15th
    ignore:
      - dependency-name: "abos"
      - dependency-name: "great-tables"
        versions: [">=0.22"]
    groups:
      python-deps:
        patterns: ["*"]
        update-types: ["minor", "patch"]
  - package-ecosystem: "docker"
    directories:
      - "/B2T/engine"
      - "/fpa_xaf"
      - "/FPA_Arquero"
      - '/apps/connectors/brightspace/'
    schedule:
      interval: "cron"
      cronjob: "0 5 1,15 * *"
    groups:
      base-images:
        patterns:
          - "*"
  - package-ecosystem: github-actions
    directory: /
    schedule:
      interval: weekly
  - package-ecosystem: pip
    directory: /tests
    schedule:
      interval: daily
      time: "06:00"
      timezone: Europe/Amsterdam
registries:
  npm-github:
    type: npm-registry
    url: https://npm.pkg.github.com
"""

DEPENDABOT = "dynamic/dependabot/dependabot-updates"


class Dependabot(unittest.TestCase):
    def test_entries_are_read_with_their_directories_and_schedule_and_nothing_from_ignore_or_groups(self):
        self.assertEqual(schedules.dependabot_entries(CONFIG), [
            {"ecosystem": "uv", "directories": ["/"], "schedule": {"interval": "cron", "cronjob": "0 5 1,15 * *"}},
            {"ecosystem": "docker", "directories": ["/B2T/engine", "/fpa_xaf", "/FPA_Arquero", "/apps/connectors/brightspace/"],
             "schedule": {"interval": "cron", "cronjob": "0 5 1,15 * *"}},
            {"ecosystem": "github-actions", "directories": ["/"], "schedule": {"interval": "weekly"}},
            {"ecosystem": "pip", "directories": ["/tests"],
             "schedule": {"interval": "daily", "time": "06:00", "timezone": "Europe/Amsterdam"}},
        ])

    def test_a_list_at_the_left_margin_and_a_directories_list_in_brackets_are_read(self):
        text = "version: 2\nupdates:\n- package-ecosystem: npm\n  directories: ['/a', \"/b\"]\n  schedule:\n    interval: monthly\n"
        self.assertEqual(schedules.dependabot_entries(text), [
            {"ecosystem": "npm", "directories": ["/a", "/b"], "schedule": {"interval": "monthly"}}])

    def test_the_schedule_gives_the_interval_and_cadence(self):
        for schedule, interval, words in [
            ({"interval": "cron", "cronjob": "0 5 1,15 * *"}, timedelta(days=17), None),
            ({"interval": "cron", "cronjob": "0 5 * * 1"}, 7 * DAY, "weekly on Monday at 05:00 UTC"),
            ({"interval": "cron", "cronjob": "0 5 * * 1", "timezone": "Europe/Amsterdam"}, 7 * DAY,
             "weekly on Monday at 05:00 Europe/Amsterdam"),
            ({"interval": "daily"}, 3 * DAY, "daily on weekdays"),  # Dependabot's daily skips the weekend
            ({"interval": "daily", "time": "06:00", "timezone": "Europe/Amsterdam"}, 3 * DAY,
             "daily on weekdays at 06:00 Europe/Amsterdam"),
            ({"interval": "weekly"}, 7 * DAY, "weekly"),  # GitHub picks the day
            ({"interval": "weekly", "day": "monday"}, 7 * DAY, "weekly on Monday"),
            ({"interval": "weekly", "day": "friday", "time": "09:30"}, 7 * DAY, "weekly on Friday at 09:30 UTC"),
            ({"interval": "monthly"}, 31 * DAY, "monthly"),
            ({"interval": "quarterly"}, None, None),
            ({}, None, None),
        ]:
            with self.subTest(schedule=schedule):
                self.assertEqual(schedules.dependabot_schedule(schedule)[1:], (interval, words))
        self.assertEqual(schedules.dependabot_schedule({"interval": "cron", "cronjob": "0 5 1,15 * *"})[0], ["0 5 1,15 * *"])
        self.assertEqual(schedules.dependabot_schedule({"interval": "weekly"})[0], ["weekly"])

    def test_a_full_run_title_names_its_ecosystem_and_directories_and_a_targeted_one_names_none(self):
        self.assertEqual(schedules.run_key("uv in /. - Update #1793529926"), ("uv", frozenset({"/"})))
        self.assertEqual(schedules.run_key("pip in /duck_ui5 - Update #1791470029"), ("pip", frozenset({"/duck_ui5"})))
        self.assertEqual(schedules.run_key("docker in /B2T/engine, /FPA_Arquero, /apps/x - Update #1"),
                         ("docker", frozenset({"/B2T/engine", "/FPA_Arquero", "/apps/x"})))
        for title in ("npm_and_yarn in / for vite - Update #1798571521",  # a rebase or security update of one PR
                      "npm_and_yarn in /. for @sigstore/core, tar, tar - Update #1776851558", "CI", ""):
            with self.subTest(title=title):
                self.assertIsNone(schedules.run_key(title))

    def test_each_entry_is_a_job_with_its_latest_full_run_and_targeted_runs_do_not_count(self):
        api = FakeActions({"jan-ru/a": {
            "workflows": [workflow(9, DEPENDABOT)],
            "files": {".github/dependabot.yml": CONFIG},
            "runs": {9: [
                api_run("2026-12-17T15:03:18Z", "failure", number=8, title="uv in /. for vite - Update #8"),
                api_run("2026-12-16T13:51:20Z", "cancelled", number=7, title="uv in /. - Update #7"),
                api_run("2026-12-15T05:11:28Z", "failure", number=6, title="github_actions in /. - Update #6"),
                api_run("2026-12-15T05:10:41Z", number=5,
                        title="docker in /B2T/engine, /FPA_Arquero, /apps/connectors/brightspace, /fpa_xaf - Update #5"),
                api_run("2026-12-15T05:10:00Z", number=4, title="uv in /. - Update #4"),
                api_run("2026-12-14T05:00:00Z", number=3, title="pip in /tests - Update #3"),
                api_run("2026-12-08T05:00:00Z", number=2, title="github_actions in /. - Update #2"),
            ]},
        }})
        jobs = {j["workflow"]: j for j in schedules.repo_jobs(api, "jan-ru/a", NOW)}
        self.assertEqual(list(jobs), ["dependabot uv /", "dependabot docker /B2T/engine +3", "dependabot github-actions /",
                                      "dependabot pip /tests"])
        url = "https://github.com/jan-ru/a/actions/runs/"
        self.assertEqual(jobs["dependabot uv /"], {
            "workflow": "dependabot uv /", "path": ".github/dependabot.yml", "schedule": ["0 5 1,15 * *"],
            "cadence": None, "interval_hours": 408.0,
            "last_run": {"at": "2026-12-16T13:51:20Z", "conclusion": "cancelled", "url": url + "7"},
            "last_success": {"at": "2026-12-15T05:10:00Z", "url": url + "4"},
            "state": "ok", "kind": "dependabot",
        })
        self.assertEqual(jobs["dependabot docker /B2T/engine +3"]["last_run"]["url"], url + "5")
        self.assertEqual((jobs["dependabot github-actions /"]["state"], jobs["dependabot github-actions /"]["last_success"]["url"]),
                         ("failing", url + "2"))
        self.assertEqual((jobs["dependabot pip /tests"]["state"], jobs["dependabot pip /tests"]["cadence"]),
                         ("ok", "daily on weekdays at 06:00 Europe/Amsterdam"))  # Monday 14th; a weekend is no gap

    def test_runs_are_read_a_page_at_a_time_until_each_entry_has_its_latest_run_and_success(self):
        config = "updates:\n  - package-ecosystem: uv\n    directory: /\n    schedule:\n      interval: weekly\n"
        targeted = [api_run("2026-12-17T00:00:00Z", number=100 + i, title="uv in / for x - Update #1") for i in range(150)]
        api = FakeActions({"jan-ru/a": {"workflows": [workflow(9, DEPENDABOT)], "files": {".github/dependabot.yml": config},
                                        "runs": {9: [*targeted, api_run("2026-12-14T05:00:00Z", "failure", number=2, title="uv in /. - Update #2"),
                                                     *targeted, api_run("2026-12-07T05:00:00Z", number=1, title="uv in /. - Update #1"),
                                                     *targeted]}}})
        [job] = schedules.repo_jobs(api, "jan-ru/a", NOW)
        self.assertEqual((job["last_run"]["url"][-1], job["last_success"]["url"][-1], job["state"]), ("2", "1", "failing"))
        self.assertEqual(sum("/runs?" in a[-1] for a in api.calls), 4)  # the success is on page 4: no page 5

    def test_reading_runs_stops_at_the_cap_and_what_was_not_found_is_none(self):
        config = "updates:\n  - package-ecosystem: uv\n    directory: /\n    schedule:\n      interval: weekly\n"
        targeted = [api_run("2026-12-17T00:00:00Z", title="uv in / for x - Update #1")] * (100 * schedules.RUN_PAGES + 50)
        api = FakeActions({"jan-ru/a": {"workflows": [workflow(9, DEPENDABOT)], "files": {".github/dependabot.yml": config},
                                        "runs": {9: [*targeted, api_run("2026-12-14T05:00:00Z", title="uv in /. - Update #2")]},
                                        "commits": ["2026-12-01T00:00:00Z"]}})
        [job] = schedules.repo_jobs(api, "jan-ru/a", NOW)
        self.assertEqual((job["last_run"], job["last_success"], job["state"]), (None, None, "late"))
        self.assertEqual(sum("/runs?" in a[-1] for a in api.calls), schedules.RUN_PAGES)

    def test_an_entry_that_never_ran_is_measured_from_the_last_change_of_the_config(self):
        config = "updates:\n  - package-ecosystem: uv\n    directory: /\n    schedule:\n      interval: weekly\n"
        for changed, expected in [("2026-12-10T00:00:00Z", "ok"), ("2026-12-01T00:00:00Z", "late")]:
            with self.subTest(changed=changed):
                api = FakeActions({"jan-ru/a": {"workflows": [workflow(9, DEPENDABOT)], "files": {".github/dependabot.yml": config},
                                                "runs": {}, "commits": [changed]}})
                [job] = schedules.repo_jobs(api, "jan-ru/a", NOW)
                self.assertEqual((job["last_run"], job["state"]), (None, expected))

    def test_runs_whose_titles_are_all_unrecognised_make_every_entry_unrecognised_not_never_run(self):
        api = FakeActions({"jan-ru/a": {
            "workflows": [workflow(9, DEPENDABOT)], "files": {".github/dependabot.yml": CONFIG},
            "runs": {9: [api_run("2026-12-15T05:10:00Z", number=2, title="Dependabot: uv updates (/)"),
                         api_run("2026-12-14T05:00:00Z", number=1, title="Dependabot: pip updates (/tests)")]},
            "commits": ["2026-11-01T00:00:00Z"]}})
        jobs = schedules.repo_jobs(api, "jan-ru/a", NOW)
        self.assertEqual({j["state"] for j in jobs}, {"unrecognised"})
        self.assertEqual(len(jobs), 4)
        self.assertEqual({(j["last_run"], j["last_success"]) for j in jobs}, {(None, None)})

    def test_the_newest_runs_decide_so_old_titles_further_back_do_not_hide_a_change(self):
        config = "updates:\n  - package-ecosystem: uv\n    directory: /\n    schedule:\n      interval: weekly\n"
        new_form = [api_run(f"2026-12-17T0{i}:00:00Z", number=10 + i, title="Dependabot: uv updates (/)")
                    for i in range(schedules.RECENT)]
        old_form = [api_run("2026-12-10T05:00:00Z", number=1, title="uv in /. - Update #1")]
        for listed, expected in [(new_form + old_form, "unrecognised"), (new_form[:-1] + old_form, "ok")]:
            with self.subTest(newest_new_form=len(listed) - 1):
                api = FakeActions({"jan-ru/a": {"workflows": [workflow(9, DEPENDABOT)], "files": {".github/dependabot.yml": config},
                                                "runs": {9: listed}, "commits": ["2026-12-12T00:00:00Z"]}})
                [job] = schedules.repo_jobs(api, "jan-ru/a", NOW)
                self.assertEqual(job["state"], expected)

    def test_a_title_of_the_right_form_for_an_ecosystem_not_configured_is_unrecognised(self):
        config = "updates:\n  - package-ecosystem: npm\n    directory: /\n    schedule:\n      interval: weekly\n"
        for title, expected in [("npm in / - Update #1", "unrecognised"),  # renamed from npm_and_yarn in titles
                                ("npm_and_yarn in / for vite - Update #2", "ok")]:  # a targeted run counts as recognised
            with self.subTest(title=title):
                api = FakeActions({"jan-ru/a": {"workflows": [workflow(9, DEPENDABOT)], "files": {".github/dependabot.yml": config},
                                                "runs": {9: [api_run("2026-12-16T05:00:00Z", title=title)]},
                                                "commits": ["2026-12-12T00:00:00Z"]}})
                [job] = schedules.repo_jobs(api, "jan-ru/a", NOW)
                self.assertEqual(job["state"], expected)

    def test_no_runs_at_all_is_not_unrecognised(self):
        config = "updates:\n  - package-ecosystem: uv\n    directory: /\n    schedule:\n      interval: weekly\n"
        api = FakeActions({"jan-ru/a": {"workflows": [workflow(9, DEPENDABOT)], "files": {".github/dependabot.yml": config},
                                        "runs": {9: []}, "commits": ["2026-12-12T00:00:00Z"]}})
        [job] = schedules.repo_jobs(api, "jan-ru/a", NOW)
        self.assertEqual(job["state"], "ok")

    def test_a_disabled_dependabot_workflow_makes_its_entries_disabled(self):
        config = "updates:\n  - package-ecosystem: uv\n    directory: /\n    schedule:\n      interval: weekly\n"
        api = FakeActions({"jan-ru/a": {"workflows": [workflow(9, DEPENDABOT, state="disabled_manually")],
                                        "files": {".github/dependabot.yml": config},
                                        "runs": {9: [api_run("2026-12-14T05:00:00Z", title="uv in /. - Update #2")]}}})
        [job] = schedules.repo_jobs(api, "jan-ru/a", NOW)
        self.assertEqual(job["state"], "disabled")

    def test_a_repository_without_a_dependabot_config_has_no_dependabot_jobs_and_yaml_is_read_too(self):
        api = FakeActions({"jan-ru/a": {"workflows": [workflow(9, DEPENDABOT)], "files": {}, "runs": {}}})
        self.assertEqual(schedules.repo_jobs(api, "jan-ru/a", NOW), [])
        self.assertTrue(any(a[-1].endswith("contents/.github/dependabot.yaml") for a in api.calls))
        config = "updates:\n  - package-ecosystem: uv\n    directory: /\n    schedule:\n      interval: weekly\n"
        api = FakeActions({"jan-ru/a": {"workflows": [workflow(9, DEPENDABOT)], "files": {".github/dependabot.yaml": config},
                                        "runs": {9: [api_run("2026-12-14T05:00:00Z", title="uv in /. - Update #2")]}}})
        [job] = schedules.repo_jobs(api, "jan-ru/a", NOW)
        self.assertEqual((job["path"], job["state"]), (".github/dependabot.yaml", "ok"))


DOCS = """\
name: Dependabot quality docs
"on":
  pull_request:
    branches: [main]
  workflow_dispatch:
jobs:
  docs:
    if: github.actor == 'dependabot[bot]'
"""


class Watch(unittest.TestCase):
    def test_triggers_are_read_from_the_on_key_in_each_form(self):
        for text, expected in [
            (DOCS, ["pull_request", "workflow_dispatch"]),
            ("on: push\njobs:\n", ["push"]),
            ("on: [push, 'pull_request']  # both\njobs:\n", ["push", "pull_request"]),
            ("true:\n  - push\n  - release\njobs:\n", ["push", "release"]),
            ("on:\n  schedule:\n    - cron: '0 5 * * *'\n  push:\n", ["schedule", "push"]),
            ("jobs:\n  a:\n    on: not this\n", []),
        ]:
            with self.subTest(text=text):
                self.assertEqual(schedules.triggers(text), expected)

    def test_a_watched_workflow_is_a_job_with_its_triggers_and_its_latest_run_skipped_ones_left_out(self):
        # cap-tools, 2026-12-18: skipped on every pull request since its last failures on Dependabot's of 12-15
        runs = [api_run(f"2026-12-18T{h:02d}:00:00Z", "skipped", number=100 + h) for h in range(10, 20)]
        runs += [api_run("2026-12-15T05:17:37Z", "failure", number=3), api_run("2026-12-15T05:13:43Z", "failure", number=2),
                 api_run("2026-12-01T05:10:00Z", number=1)]
        api = FakeActions({"jan-ru/a": {"workflows": [workflow(5, ".github/workflows/dependabot-quality-docs.yml")],
                                        "files": {".github/workflows/dependabot-quality-docs.yml": DOCS}, "runs": {5: runs}}})
        [job] = schedules.repo_jobs(api, "jan-ru/a", NOW, watch=["dependabot-quality-docs.yml"])
        self.assertEqual(job, {
            "workflow": "dependabot-quality-docs", "path": ".github/workflows/dependabot-quality-docs.yml",
            "schedule": ["pull_request", "workflow_dispatch"], "cadence": None, "interval_hours": None,
            "last_run": {"at": "2026-12-15T05:17:37Z", "conclusion": "failure", "url": "https://github.com/jan-ru/a/actions/runs/3"},
            "last_success": {"at": "2026-12-01T05:10:00Z", "url": "https://github.com/jan-ru/a/actions/runs/1"},
            "state": "failing", "kind": "watched",
        })

    def test_a_watched_workflow_is_never_late_and_one_that_only_skipped_is_ok_without_a_run(self):
        for runs, last in [([api_run("2025-01-01T00:00:00Z")], "2025-01-01T00:00:00Z"),
                           ([api_run("2026-12-17T00:00:00Z", "skipped"), api_run("2026-12-16T00:00:00Z", "cancelled")], None)]:
            with self.subTest(last=last):
                api = FakeActions({"jan-ru/a": {"workflows": [workflow(5, ".github/workflows/docs.yml")],
                                                "files": {".github/workflows/docs.yml": DOCS}, "runs": {5: runs}}})
                [job] = schedules.repo_jobs(api, "jan-ru/a", NOW, watch=[".github/workflows/docs.yml"])
                self.assertEqual(((job["last_run"] or {}).get("at"), job["state"]), (last, "ok"))

    def test_a_watched_workflow_that_is_not_there_is_missing(self):
        gone = {"workflows": [workflow(5, ".github/workflows/docs.yml")], "files": {}, "runs": {}}  # GitHub still lists it
        never = {"workflows": [], "files": {}, "runs": {}}
        for repo in (gone, never):
            with self.subTest(listed=bool(repo["workflows"])):
                [job] = schedules.repo_jobs(FakeActions({"jan-ru/a": repo}), "jan-ru/a", NOW, watch=["docs.yml"])
                self.assertEqual(job, {"workflow": "docs", "path": ".github/workflows/docs.yml", "schedule": [], "cadence": None,
                                       "interval_hours": None, "last_run": None, "last_success": None, "state": "missing",
                                       "kind": "watched"})

    def test_a_watched_workflow_that_has_a_schedule_is_listed_once_as_scheduled(self):
        api = FakeActions({"jan-ru/a": {"workflows": [workflow(1, ".github/workflows/w.yml")],
                                        "files": {".github/workflows/w.yml": WEEKLY}, "runs": {1: [api_run("2026-12-12T09:04:02Z")]}}})
        jobs = schedules.repo_jobs(api, "jan-ru/a", NOW, watch=["w.yml"])
        self.assertEqual([(j["workflow"], j["kind"]) for j in jobs], [("w", "schedule")])

    def test_every_job_names_its_kind_and_none_carries_the_old_watched_flag(self):
        config = "updates:\n  - package-ecosystem: uv\n    directory: /\n    schedule:\n      interval: weekly\n"
        api = FakeActions({"jan-ru/a": {
            "workflows": [workflow(1, ".github/workflows/w.yml"), workflow(5, ".github/workflows/docs.yml"), workflow(9, DEPENDABOT)],
            "files": {".github/workflows/w.yml": WEEKLY, ".github/workflows/docs.yml": DOCS, ".github/dependabot.yml": config},
            "runs": {1: [api_run("2026-12-12T09:04:02Z")], 9: [api_run("2026-12-14T05:00:00Z", title="uv in /. - Update #2")]}}})
        jobs = schedules.repo_jobs(api, "jan-ru/a", NOW, watch=["docs.yml"])
        self.assertEqual([(j["workflow"], j["kind"]) for j in jobs],
                         [("w", "schedule"), ("docs", "watched"), ("dependabot uv /", "dependabot")])
        self.assertTrue(all("watched" not in j for j in jobs))
        self.assertEqual(len({tuple(j) for j in jobs}), 1)  # one shape for all three kinds


class Collect(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.history = Path(self.tmp.name)

    def good(self):
        return {"workflows": [workflow(1, ".github/workflows/w.yml")], "files": {".github/workflows/w.yml": WEEKLY},
                "runs": {1: [api_run("2026-12-12T09:04:02Z")]}}

    def test_each_repository_is_checked_once_in_the_order_of_the_sources(self):
        api = FakeActions({"jan-ru/b": self.good(), "jan-ru/a": {"workflows": [], "files": {}, "runs": {}}})
        doc, errors = schedules.collect(["jan-ru/b", "jan-ru/a", "jan-ru/b"], self.history, api, NOW)
        self.assertEqual(errors, [])
        self.assertEqual(list(doc["repos"]), ["jan-ru/b", "jan-ru/a"])
        self.assertEqual(doc["checked_at"], "2026-12-17T12:00:00Z")
        self.assertEqual(doc["repos"]["jan-ru/b"]["checked_at"], "2026-12-17T12:00:00Z")
        self.assertEqual([j["workflow"] for j in doc["repos"]["jan-ru/b"]["jobs"]], ["w"])
        self.assertEqual(doc["repos"]["jan-ru/a"]["jobs"], [])
        self.assertEqual(sum(1 for a in api.calls if a[-1].startswith("repos/jan-ru/b/actions/workflows?")), 1)

    def test_a_repository_that_cannot_be_read_keeps_its_jobs_from_the_run_before_and_says_why(self):
        before, _ = schedules.collect(["jan-ru/a"], self.history, FakeActions({"jan-ru/a": self.good()}), NOW - DAY)
        (self.history / "schedules.json").write_text(json.dumps(before), encoding="utf-8")
        doc, errors = schedules.collect(["jan-ru/a"], self.history, FakeActions({"jan-ru/a": not_found("x")}), NOW)
        entry = doc["repos"]["jan-ru/a"]
        self.assertEqual(entry["checked_at"], "2026-12-16T12:00:00Z")
        self.assertEqual([j["workflow"] for j in entry["jobs"]], ["w"])
        self.assertIn("HTTP 404", entry["error"])
        self.assertEqual(len(errors), 1)
        self.assertTrue(errors[0].startswith("jan-ru/a: "))

    def test_a_repository_never_read_has_no_jobs_and_the_error(self):
        doc, errors = schedules.collect(["jan-ru/a"], self.history, FakeActions({"jan-ru/a": not_found("x")}), NOW)
        self.assertEqual(doc["repos"]["jan-ru/a"]["jobs"], [])
        self.assertIsNone(doc["repos"]["jan-ru/a"]["checked_at"])
        self.assertEqual(len(errors), 1)

    def test_the_watched_workflows_of_each_source_come_from_sources_toml(self):
        sources = ("[[source]]\nrepo = 'jan-ru/a'\nkind = 'release'\nwatch = ['docs.yml']\n"
                   "[[source]]\nrepo = 'jan-ru/b'\nkind = 'release'\n")
        root = self.history / "root"
        root.mkdir()
        (root / "sources.toml").write_text(sources, encoding="utf-8")
        repos = {"jan-ru/a": {"workflows": [], "files": {}, "runs": {}}, "jan-ru/b": {"workflows": [], "files": {}, "runs": {}}}
        with mock.patch.object(schedules, "ROOT", root), mock.patch.object(schedules, "GitHub", lambda: FakeActions(repos)), \
                contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(schedules.main([str(self.history / "h")]), 0)
        written = json.loads((self.history / "h" / "schedules.json").read_text(encoding="utf-8"))
        self.assertEqual([j["state"] for j in written["repos"]["jan-ru/a"]["jobs"]], ["missing"])
        self.assertEqual(written["repos"]["jan-ru/b"]["jobs"], [])

    def test_main_writes_schedules_json_and_fails_when_a_repository_could_not_be_read(self):
        sources = "[[source]]\nrepo = 'jan-ru/a'\nkind = 'release'\n[[source]]\nrepo = 'jan-ru/b'\nkind = 'release'\n"
        root = self.history / "root"
        root.mkdir()
        (root / "sources.toml").write_text(sources, encoding="utf-8")
        for repos, code in [({"jan-ru/a": self.good(), "jan-ru/b": self.good()}, 0),
                            ({"jan-ru/a": self.good(), "jan-ru/b": not_found("x")}, 1)]:
            with self.subTest(code=code), mock.patch.object(schedules, "ROOT", root), \
                    mock.patch.object(schedules, "GitHub", lambda: FakeActions(repos)), \
                    contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(schedules.main([str(self.history / "h")]), code)
                written = json.loads((self.history / "h" / "schedules.json").read_text(encoding="utf-8"))
                self.assertEqual(list(written["repos"]), ["jan-ru/a", "jan-ru/b"])


if __name__ == "__main__":
    unittest.main()
