"""The workflow every repository calls to report on itself, and control-tower's own call of it
(docs/adr/0050-each-repository-reports-for-itself.md, #229), read as text: the tests are standard library only."""

from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SHARED = ".github/workflows/repository-report.yml"
CALLER = ".github/workflows/report.yml"
RIGHTS = {"actions": "read", "contents": "read", "id-token": "write", "issues": "read"}


def raw(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


def without_comments(text: str) -> str:
    """So that what a comment says never passes or fails a test."""
    return re.sub(r"(?m)(^|[ \t])#.*$", "", text)


def read(path: str) -> str:
    return without_comments(raw(path))


def permissions(text: str) -> list[dict[str, str]]:
    """Every permissions block, the workflow's own and any job's."""
    text = re.sub(r"(?m)^[ \t]*\n", "", text)  # a blank line, or what was a comment, ends no block
    blocks = re.findall(r"(?m)^ *permissions:(.*)\n((?: +[a-z-]+: *\S+ *\n)*)", text)
    return [dict(re.findall(r"([a-z-]+): *(\S+)", inline + block)) for inline, block in blocks]


def steps(text: str) -> list[str]:
    return re.split(r"(?m)^      - ", text.split("\n    steps:\n", 1)[1])[1:]


def run_scripts(text: str) -> list[str]:
    """What each `run:` hands to the shell: the rest of its line, and the lines indented further than it."""
    keys = re.sub(r"(?m)^( *)- ", r"\1  ", text)  # a step's first key in the column of the others
    return [first + rest for _, first, rest in re.findall(r"(?m)^( *)run:(.*)((?:\n(?:\1 .*| *$))*)", keys)]


class Workflows(unittest.TestCase):
    def test_both_may_only_read_and_ask_for_a_signed_token_and_no_secret_is_passed(self):
        for path in (SHARED, CALLER):
            with self.subTest(path):
                self.assertEqual(permissions(read(path)), [RIGHTS])
                self.assertNotIn("secrets", read(path))

    def test_a_permission_after_a_comment_or_a_blank_line_is_seen(self):
        for gap in ("  # why\n", "\n", "   \n"):
            with self.subTest(gap):
                text = f"permissions:\n  contents: read\n{gap}  id-token: write\n\njobs:\n"
                self.assertEqual(permissions(without_comments(text)), [{"contents": "read", "id-token": "write"}])

    def test_the_shared_workflow_takes_no_inputs_and_no_secrets(self):
        called = re.search(r"(?m)^  workflow_call:(.*(?:\n(?:    .*| *$))*)", read(SHARED))
        self.assertEqual(called[1].strip(), "")

    def test_every_action_is_pinned_to_a_commit(self):
        uses = re.findall(r"uses: *(\S+)", read(SHARED) + read(CALLER))
        self.assertIn(f"./{SHARED}", uses)
        for used in uses:
            if not used.startswith("./"):
                with self.subTest(used):
                    self.assertRegex(used, r"@[0-9a-f]{40}$")

    def test_every_pin_names_its_release_in_a_comment(self):
        pinned = [line for line in (raw(SHARED) + raw(CALLER)).splitlines() if re.search(r"uses: *(?!\./)\S", line)]
        self.assertTrue(pinned)
        for line in pinned:
            with self.subTest(line.strip()):
                self.assertRegex(line, r"@[0-9a-f]{40} # v?[0-9]+\.[0-9]+")

    def test_the_program_is_the_workflow_s_own_commit_and_says_so(self):
        _, program = [s for s in steps(read(SHARED)) if s.startswith("uses: actions/checkout@")]
        self.assertIn("repository: ${{ job.workflow_repository }}\n", program)
        self.assertIn("ref: ${{ job.workflow_sha }}\n", program)
        self.assertIn("PROGRAM_SHA: ${{ job.workflow_sha }}\n", read(SHARED))

    def test_the_caller_is_checked_out_whole_at_its_default_branch_whatever_started_the_run(self):
        caller, _ = [s for s in steps(read(SHARED)) if s.startswith("uses: actions/checkout@")]
        self.assertIn("fetch-depth: 0\n", caller)
        self.assertIn("ref: ${{ github.event.repository.default_branch }}\n", caller)

    def test_control_tower_reports_on_itself_daily_and_by_hand(self):
        self.assertRegex(read(CALLER), r'(?m)^  schedule:\n    - cron: "\d+ \d+ \* \* \*" *$')
        self.assertRegex(read(CALLER), r"(?m)^  workflow_dispatch:$")
        self.assertIn(f"uses: ./{SHARED}", read(CALLER))

    def test_a_pull_request_runs_when_what_the_report_is_made_from_changes(self):
        paths = re.search(r"(?m)^    paths:\n((?:      - .*\n)+)", read(CALLER))[1].split()[1::2]
        self.assertEqual(paths, [CALLER, SHARED, "scripts/*.py", "scripts/check-jsonschema.txt", "schema/report.v1.schema.json", "sources.toml",
                                 "dependencies.toml"])

    def test_no_checkout_keeps_the_token(self):
        self.assertEqual(read(SHARED).count("persist-credentials: false"), 2)

    def test_no_expression_is_pasted_into_a_script(self):
        scripts = run_scripts(read(SHARED))
        self.assertIn("repository_report.py", "".join(scripts))
        for script in scripts:
            self.assertNotIn("${{", script)

    def test_the_report_is_sent_last_also_when_a_part_was_not_read_and_never_by_a_pull_request(self):
        report, send = steps(read(SHARED))[-2:]
        self.assertIn("        id: report\n", report)
        self.assertRegex(report, r"run: >-\n +env -u ACTIONS_ID_TOKEN_REQUEST_URL -u ACTIONS_ID_TOKEN_REQUEST_TOKEN\n +python3\.14 ")
        self.assertIn('send_report.py "$RUNNER_TEMP/report/report.json"', send)
        self.assertEqual(" ".join(re.search(r"if: >-\n((?: {10}.*\n)+)", send)[1].split()),
                         "!cancelled() && steps.report.outcome != 'skipped' && (github.event_name == 'schedule' || "
                         "(github.event_name == 'workflow_dispatch' && github.ref_name == github.event.repository.default_branch))")

    def test_the_schema_checker_is_installed_by_hash_only(self):
        text = read(SHARED)
        installs = [s for s in run_scripts(text) if re.search(r"\bpipx?\b|\buvx?\b|\bnpx?\b", s)]
        self.assertEqual(len(installs), 1)
        self.assertIn(" --require-hashes --only-binary :all: ", installs[0])
        self.assertIn("--requirement control-tower/scripts/check-jsonschema.txt", installs[0])
        self.assertIn("CHECKER: ${{ runner.temp }}/checker\n", text)
        self.assertIn("CHECK: ${{ runner.temp }}/checker/bin/check-jsonschema\n", text)
        self.assertNotIn("pipx", text)

    def test_every_package_of_the_schema_checker_has_one_version_and_a_hash(self):
        packages = re.split(r"(?m)^(?=[a-z])", without_comments(raw("scripts/check-jsonschema.txt")))[1:]
        self.assertIn("check-jsonschema==0.40.0", [p.split()[0] for p in packages])
        for package in packages:
            with self.subTest(package.split()[0]):
                self.assertRegex(package, r"\A[a-z0-9-]+==\S+( ;[^\\\n]+)? \\\n(    --hash=sha256:[0-9a-f]{64}( \\)?\n)+\s*\Z")

    def test_a_script_is_read_to_its_last_line(self):
        step = "      - run: |\n          one\n\n          two\n        env:\n          A: b\n      - name: n\n        run: three\n"
        self.assertEqual([s.split() for s in run_scripts(step)], [["|", "one", "two"], ["three"]])

    def test_nothing_is_uploaded(self):
        self.assertNotIn("upload-artifact", read(SHARED) + read(CALLER))
