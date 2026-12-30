"""The workflow every repository calls to report on itself, and control-tower's own call of it
(docs/adr/0050-each-repository-reports-for-itself.md, #229), read as text: the tests are standard library only."""

from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SHARED = ".github/workflows/repository-report.yml"
CALLER = ".github/workflows/report.yml"
READ_ONLY = {"actions": "read", "contents": "read", "issues": "read"}


def read(path: str) -> str:
    """Without its comments, so that what a comment says never passes or fails a test."""
    return re.sub(r"(?m)(^|[ \t])#.*$", "", (ROOT / path).read_text(encoding="utf-8"))


def permissions(text: str) -> list[dict[str, str]]:
    """Every permissions block, the workflow's own and any job's."""
    blocks = re.findall(r"(?m)^ *permissions:(.*)\n((?: +[a-z-]+: *\S+ *\n)*)", text)
    return [dict(re.findall(r"([a-z-]+): *(\S+)", inline + block)) for inline, block in blocks]


def steps(text: str) -> list[str]:
    return re.split(r"(?m)^      - ", text.split("\n    steps:\n", 1)[1])[1:]


def run_scripts(text: str) -> list[str]:
    """What each `run:` hands to the shell: the rest of its line, and the lines indented further than it."""
    keys = re.sub(r"(?m)^( *)- ", r"\1  ", text)  # a step's first key in the column of the others
    return [first + rest for _, first, rest in re.findall(r"(?m)^( *)run:(.*)((?:\n(?:\1 .*| *$))*)", keys)]


class Workflows(unittest.TestCase):
    def test_both_may_only_read_and_no_secret_is_passed(self):
        for path in (SHARED, CALLER):
            with self.subTest(path):
                self.assertEqual(permissions(read(path)), [READ_ONLY])
                self.assertNotIn("secrets", read(path))

    def test_every_action_is_pinned_to_a_commit(self):
        uses = re.findall(r"uses: *(\S+)", read(SHARED) + read(CALLER))
        self.assertIn(f"./{SHARED}", uses)
        for used in uses:
            if not used.startswith("./"):
                with self.subTest(used):
                    self.assertRegex(used, r"@[0-9a-f]{40}$")

    def test_the_program_is_the_workflow_s_own_commit_and_says_so(self):
        _, program = [s for s in steps(read(SHARED)) if s.startswith("uses: actions/checkout@")]
        self.assertIn("repository: ${{ job.workflow_repository }}\n", program)
        self.assertIn("ref: ${{ job.workflow_sha }}\n", program)
        self.assertIn("PROGRAM_SHA: ${{ job.workflow_sha }}\n", read(SHARED))

    def test_the_caller_is_checked_out_whole_at_its_default_branch_and_on_a_pull_request_at_the_change(self):
        caller, _ = [s for s in steps(read(SHARED)) if s.startswith("uses: actions/checkout@")]
        self.assertIn("fetch-depth: 0\n", caller)
        self.assertIn("ref: ${{ github.event_name == 'pull_request' && github.sha || github.event.repository.default_branch }}\n",
                      caller)

    def test_no_checkout_keeps_the_token(self):
        self.assertEqual(read(SHARED).count("persist-credentials: false"), 2)

    def test_no_expression_is_pasted_into_a_script(self):
        scripts = run_scripts(read(SHARED))
        self.assertIn("repository_report.py", "".join(scripts))
        for script in scripts:
            self.assertNotIn("${{", script)

    def test_a_script_is_read_to_its_last_line(self):
        step = "      - run: |\n          one\n\n          two\n        env:\n          A: b\n      - name: n\n        run: three\n"
        self.assertEqual([s.split() for s in run_scripts(step)], [["|", "one", "two"], ["three"]])

    def test_nothing_is_uploaded(self):
        self.assertNotIn("upload-artifact", read(SHARED) + read(CALLER))
