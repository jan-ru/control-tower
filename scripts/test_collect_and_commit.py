"""Tests for scripts/collect_and_commit.sh, the daily run's collect-and-commit step (docs/specs/collector.md).

The script runs beside stub collection scripts in a temporary scripts/ directory, on a history worktree whose origin is
a local bare repository: nothing reaches the network. Standard library only:  python3 -m unittest discover -s scripts
"""

import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent / "collect_and_commit.sh"
STEPS = ["collect.py", "schedules.py", "availability.py", "dependencies.py", "index.py", "report.py", "third_party.py"]
BOT = ["-c", "user.name=test", "-c", "user.email=test@example.invalid"]


def git(cwd: Path, *args: str) -> str:
    return subprocess.run(
        ["git", *BOT, *args], cwd=cwd, check=True, capture_output=True, text=True
    ).stdout


class Run:
    """A temporary checkout: scripts/ with the step and its stubs, history/ tracking a bare origin."""

    def __init__(self, root: Path):
        self.root = root
        self.scripts = root / "scripts"
        self.scripts.mkdir()
        shutil.copy(SCRIPT, self.scripts / SCRIPT.name)
        self.ran = root / "ran.txt"
        for name in STEPS:
            self.stub(name)
        self.origin = root / "origin.git"
        git(root, "init", "-q", "--bare", "-b", "history", str(self.origin))
        self.history = root / "history"
        git(root, "clone", "-q", str(self.origin), str(self.history))
        git(self.history, "checkout", "-q", "-b", "history")
        (self.history / "README.md").write_text("history\n", encoding="utf-8")
        git(self.history, "add", "-A")
        git(self.history, "commit", "-q", "-m", "start")
        git(self.history, "push", "-q", "origin", "history")
        self.temp = root / "runner-temp"
        self.temp.mkdir()
        self.summary = root / "summary.md"

    def stub(self, name: str, *, body: str = "", status: int = 0) -> None:
        """A collection script that records that it ran, runs *body* (Python, with `history` a Path), exits *status*."""
        (self.scripts / name).write_text(
            "import sys\nfrom pathlib import Path\nhistory = Path(sys.argv[1])\n"
            f"with open({str(self.ran)!r}, 'a') as f: f.write({name!r} + '\\n')\n"
            f"{body}\nsys.exit({status})\n",
            encoding="utf-8",
        )

    def run(self) -> subprocess.CompletedProcess:
        env = {
            **os.environ,
            "RUNNER_TEMP": str(self.temp),
            "GITHUB_STEP_SUMMARY": str(self.summary),
        }
        return subprocess.run(
            ["bash", "-e", str(self.scripts / SCRIPT.name), "history"],
            cwd=self.root,
            env=env,
            capture_output=True,
            text=True,
        )

    def pushed(self) -> list[str]:
        """The commit subjects on origin's history branch, newest first."""
        return git(self.origin, "log", "--format=%s", "history").splitlines()

    def steps_run(self) -> list[str]:
        return self.ran.read_text(encoding="utf-8").split() if self.ran.exists() else []


NEW_MEASUREMENT = (
    "(history / 'jan-ru/a/_repository').mkdir(parents=True); "
    "(history / 'jan-ru/a/_repository/abc.json').write_text('{}')"
)


class CollectAndCommit(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.run_ = Run(Path(self.tmp.name))

    def test_a_failing_script_still_has_the_run_committed_and_pushed_and_then_fails_it(self):
        for failing in STEPS:
            with self.subTest(failing=failing):
                self.tmp.cleanup()
                self.tmp = tempfile.TemporaryDirectory()
                run = Run(Path(self.tmp.name))
                run.stub(
                    "collect.py", body=NEW_MEASUREMENT, status=3 if failing == "collect.py" else 0
                )
                if failing != "collect.py":
                    run.stub(failing, status=3)
                done = run.run()
                self.assertEqual(done.returncode, 3, done.stderr)
                self.assertEqual(run.steps_run(), STEPS)
                self.assertEqual(run.pushed()[0], "collect: 1 new measurement(s)")

    def test_the_last_failing_status_is_the_run_s(self):
        self.run_.stub("dependencies.py", status=2)
        self.run_.stub("report.py", status=5)
        self.assertEqual(self.run_.run().returncode, 5)

    def test_the_scripts_run_in_order_and_a_clean_run_exits_0(self):
        self.run_.stub("collect.py", body=NEW_MEASUREMENT)
        done = self.run_.run()
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(self.run_.steps_run(), STEPS)
        self.assertEqual(self.run_.pushed(), ["collect: 1 new measurement(s)", "start"])

    def test_a_run_that_wrote_no_measurement_is_committed_as_report_refreshed(self):
        self.run_.stub("report.py", body="(history / 'REPORT.md').write_text('# System health\\n')")
        self.assertEqual(self.run_.run().returncode, 0)
        self.assertEqual(self.run_.pushed()[0], "report: refreshed")

    def test_a_run_that_changed_nothing_commits_nothing(self):
        done = self.run_.run()
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("Nothing new to commit.", done.stdout)
        self.assertEqual(self.run_.pushed(), ["start"])

    def test_the_index_from_before_index_py_is_kept_for_the_comparison(self):
        (self.run_.history / "index.json").write_text("before", encoding="utf-8")
        self.run_.stub("index.py", body="(history / 'index.json').write_text('after')")
        self.run_.run()
        self.assertEqual(
            (self.run_.temp / "previous-index.json").read_text(encoding="utf-8"), "before"
        )

    def test_without_an_index_before_there_is_nothing_to_keep(self):
        self.run_.stub("index.py", body="(history / 'index.json').write_text('after')")
        self.run_.run()
        self.assertFalse((self.run_.temp / "previous-index.json").exists())

    def test_the_schedules_from_before_schedules_py_are_kept_for_the_comparison(self):
        (self.run_.history / "schedules.json").write_text("before", encoding="utf-8")
        self.run_.stub("schedules.py", body="(history / 'schedules.json').write_text('after')")
        self.run_.run()
        self.assertEqual((self.run_.temp / "previous-schedules.json").read_text(encoding="utf-8"), "before")

    def test_without_schedules_before_there_are_none_to_keep(self):
        self.run_.stub("schedules.py", body="(history / 'schedules.json').write_text('after')")
        self.run_.run()
        self.assertFalse((self.run_.temp / "previous-schedules.json").exists())

    def test_the_report_is_appended_to_the_step_summary_only_when_it_was_written(self):
        self.run_.run()
        self.assertFalse(
            self.run_.summary.exists() and self.run_.summary.read_text(encoding="utf-8")
        )
        self.run_.stub("report.py", body="(history / 'REPORT.md').write_text('# System health\\n')")
        self.run_.run()
        self.assertEqual(self.run_.summary.read_text(encoding="utf-8"), "# System health\n")


if __name__ == "__main__":
    unittest.main()
