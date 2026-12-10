"""Tests for the metrics schema and its examples (docs/specs/metrics-format.md), and for scripts/validate.sh.

The schema checks run check-jsonschema, as validate.sh and the collector do: set CHECK_REAL=1 (and CHECK to the
command, default `uvx check-jsonschema@0.40.0`). The validate.sh test needs bash and nothing else.
python3 -m unittest discover -s scripts
"""

import json
import os
import shlex
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

import collect

ROOT = Path(__file__).resolve().parent.parent
SCHEMA = ROOT / "schema" / "metrics.v1.schema.json"
INVALID = ROOT / "examples" / "invalid"

#: The invalid examples each decision record's rules are pinned by, by file name.
ADR_0003 = ("missing-commit", "short-commit-sha", "timestamp-without-offset", "schema-version-2", "unknown-field",
            "extra-nested-object", "null-for-not-measured", "coverage-over-100", "negative-count",
            "lighthouse-score-in-percent", "vulnerabilities-without-scanner")
ADR_0004 = ("artifact-not-lowercase", "packages-empty", "package-without-name", "package-empty-category",
            "package-with-gates")
ADR_0005 = ("scorecard-without-version", "scorecard-score-over-10", "scorecard-check-not-decided",
            "package-with-scorecard")

REAL = unittest.skipUnless(os.environ.get("CHECK_REAL"), "set CHECK_REAL=1 to run check-jsonschema")


def rejections(names: tuple[str, ...]) -> dict[str, str | None]:
    """Each named invalid example's schema errors, None when the schema accepts it.

    A valid example is checked in the same process and must pass: a check that fails as a whole gives every file
    the same error, which would read as every file rejected.
    """
    valid = json.loads((ROOT / "examples" / "valid" / "with-scorecard.json").read_text(encoding="utf-8"))
    datas = [json.loads((INVALID / f"{name}.json").read_text(encoding="utf-8")) for name in names]
    *found, control = collect.check_schemas([*datas, valid])
    if control is not None:
        raise AssertionError(f"the check rejected a valid example, so it says nothing: {control}")
    return dict(zip(names, found, strict=True))


@REAL
class Schema(unittest.TestCase):
    def test_the_schema_is_a_valid_draft_2020_12_json_schema(self):
        schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
        self.assertEqual(schema["$schema"], "https://json-schema.org/draft/2020-12/schema")
        command = shlex.split(os.environ.get("CHECK", "uvx check-jsonschema@0.40.0"))
        done = subprocess.run([*command, "--check-metaschema", str(SCHEMA)], capture_output=True, text=True,
                              check=False)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)

    def test_each_invalid_example_is_rejected_on_its_own(self):
        names = tuple(sorted(p.stem for p in INVALID.glob("*.json")))
        self.assertTrue(set(ADR_0003 + ADR_0004 + ADR_0005) <= set(names))
        found = rejections(names)  # one process for all of them; each file gets its own errors
        self.assertEqual([n for n, errors in found.items() if not errors], [])

    def test_the_artifact_and_package_rules_reject_their_examples(self):
        found = rejections(ADR_0004)
        self.assertEqual([n for n, errors in found.items() if not errors], [])

    def test_the_scorecard_rules_reject_their_examples(self):
        found = rejections(ADR_0005)
        self.assertEqual([n for n, errors in found.items() if not errors], [])


@unittest.skipUnless(shutil.which("bash"), "needs bash")
class ValidateScript(unittest.TestCase):
    def run_validate(self, valid: bool, invalid: bool) -> subprocess.CompletedProcess:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "scripts").mkdir()
            shutil.copy(ROOT / "scripts" / "validate.sh", root / "scripts" / "validate.sh")
            for kind, keep in (("valid", valid), ("invalid", invalid)):
                (root / "examples" / kind).mkdir(parents=True)
                if keep:
                    shutil.copy(next((ROOT / "examples" / kind).glob("*.json")), root / "examples" / kind)
            # The examples are never checked when one directory is empty: the script refuses first.
            env = {**os.environ, "CHECK": "true"}
            return subprocess.run(["bash", "scripts/validate.sh"], cwd=root, env=env, capture_output=True,
                                  text=True, check=False)

    def test_validate_refuses_to_pass_when_either_examples_directory_is_empty(self):
        for valid, invalid in ((False, True), (True, False)):
            done = self.run_validate(valid, invalid)
            self.assertEqual(done.returncode, 1, (valid, invalid, done.stdout, done.stderr))
            self.assertIn("refusing to pass on nothing", done.stderr)


if __name__ == "__main__":
    unittest.main()
