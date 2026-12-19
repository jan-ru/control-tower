"""Tests for jobs.py: one shape and an explicit kind for every scheduled job (#183)."""

from __future__ import annotations

import unittest

import jobs


class Kind(unittest.TestCase):
    def test_a_job_names_its_kind(self):
        for kind in jobs.KINDS:
            with self.subTest(kind=kind):
                self.assertEqual(jobs.kind_of({"kind": kind, "path": ".github/workflows/w.yml"}), kind)

    def test_a_job_from_before_kind_reads_its_kind_from_what_it_had(self):
        self.assertEqual(jobs.kind_of({"path": ".github/workflows/docs.yml", "watched": True}), "watched")
        self.assertEqual(jobs.kind_of({"path": ".github/dependabot.yml"}), "dependabot")
        self.assertEqual(jobs.kind_of({"path": ".github/dependabot.yaml"}), "dependabot")
        self.assertEqual(jobs.kind_of({"path": ".github/workflows/weekly.yml"}), "schedule")
        self.assertEqual(jobs.kind_of({}), "schedule")

    def test_each_kind_has_its_text(self):
        self.assertEqual([jobs.kind_text({"kind": k}) for k in jobs.KINDS],
                         ["scheduled job", "scheduled job", "watched workflow"])

    def test_a_job_becomes_the_dict_schedules_json_holds(self):
        job = jobs.Job("schedule", "w", ".github/workflows/w.yml", ["0 9 * * 6"], "weekly", 168.0, None, None, "ok")
        self.assertEqual(job.as_json(), {"workflow": "w", "path": ".github/workflows/w.yml", "schedule": ["0 9 * * 6"],
                                         "cadence": "weekly", "interval_hours": 168.0, "last_run": None,
                                         "last_success": None, "state": "ok", "kind": "schedule"})


if __name__ == "__main__":
    unittest.main()
