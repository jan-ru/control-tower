"""Tests for the metrics schema and its examples (docs/specs/metrics-format.md), for the report schema and its examples
(docs/adr/0051-the-report-format-version-1.md), and for scripts/validate.sh.

The schema checks run check-jsonschema, as validate.sh and the collector do: set CHECK_REAL=1 (and CHECK to the
command, default `uvx check-jsonschema@0.40.0`). The validate.sh test needs bash and nothing else.
python3 -m unittest discover -s scripts
"""

import json
import os
import shlex
import shutil
import subprocess
import sys
import tempfile
import unittest
from collections.abc import Iterator
from pathlib import Path

import advisories
import collect
import components
import flags
import jobs
import report_schedules
import schedules

ROOT = Path(__file__).resolve().parent.parent
SCHEMA = ROOT / "schema" / "metrics.v1.schema.json"
INVALID = ROOT / "examples" / "invalid"
REPORT_SCHEMA = ROOT / "schema" / "report.v1.schema.json"
REPORT_EXAMPLES = ROOT / "examples" / "report"

#: The invalid examples each decision record's rules are pinned by, by file name.
ADR_0003 = ("missing-commit", "short-commit-sha", "timestamp-without-offset", "schema-version-2", "unknown-field",
            "extra-nested-object", "null-for-not-measured", "coverage-over-100", "negative-count",
            "lighthouse-score-in-percent", "vulnerabilities-without-scanner")
ADR_0004 = ("artifact-not-lowercase", "packages-empty", "package-without-name", "package-empty-category",
            "package-with-gates")
ADR_0005 = ("scorecard-without-version", "scorecard-score-over-10", "scorecard-check-not-decided",
            "package-with-scorecard")

#: Each invalid example of the report format: where its one error is, and what the check says of it.
REPORT_ERRORS = {
    "detail-in-an-analysis": ("$.advisories.releases[0].found[0].analysis", "'detail' was unexpected"),
    "dependabot-directory-in-a-job-name": ("$.jobs[0].name", "does not match"),
    "error-text-in-an-advisories-entry": ("$.advisories.releases[0]", "'error' was unexpected"),
    "format-2": ("$.format", "1 was expected"),
    "free-text-in-why": ("$.not_read[0].why", "does not match"),
    "javascript-url": ("$.run.url", "does not match"),
    "line-break-in-a-flag": ("$.flags[0].text", "does not match"),
    "null-for-commits-since": ("$.releases.latest[0].commits_since", "None is not of type 'integer'"),
    "packages-in-a-measurement": ("$.measurements[0]", "'packages' was unexpected"),
    "page-path-without-a-slash": ("$.production[0].failed_pages[0]", "does not match"),
    "unknown-field": ("$", "'repo' was unexpected"),
    "unreadable-sbom-with-components": ("$.advisories.releases[0]", "'components' is not one of"),
}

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
        command = shlex.split(os.environ.get("CHECK", "uvx check-jsonschema@0.40.0"))
        for path in (SCHEMA, REPORT_SCHEMA):
            with self.subTest(path.name):
                schema = json.loads(path.read_text(encoding="utf-8"))
                self.assertEqual(schema["$schema"], "https://json-schema.org/draft/2020-12/schema")
                done = subprocess.run([*command, "--check-metaschema", str(path)], capture_output=True, text=True,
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


def subschemas(schema: dict, where: str = "$") -> Iterator[tuple[str, dict]]:
    """The schema of the document and of everything it can hold, each with its place."""
    yield where, schema
    for group in ("$defs", "properties"):
        for name, child in schema.get(group, {}).items():
            yield from subschemas(child, f"{where}.{name}")
    for key in ("items", "additionalProperties", "propertyNames"):
        if isinstance(schema.get(key), dict):
            yield from subschemas(schema[key], f"{where}.{key}")


def unlimited(schema: dict, defs: dict) -> str | None:
    """Why this part of the schema would let through what does not belong in a report; None when it would not.

    What stands beside a `$ref` holds as well as what it names, so the two are read as one."""
    while "$ref" in schema:
        schema = {**defs[schema["$ref"].removeprefix("#/$defs/")], **{k: v for k, v in schema.items() if k != "$ref"}}
    if schema.keys() & {"const", "enum"}:
        return None
    kind = schema.get("type")
    kinds = {kind} if isinstance(kind, str) else set(kind or ())
    if not kinds:
        return "takes any value"
    if "object" in kinds and schema.get("additionalProperties") is not False:
        if not (isinstance(schema.get("additionalProperties"), dict) and "maxProperties" in schema
                and "propertyNames" in schema):
            return "takes unknown fields"
    if "array" in kinds and not {"items", "maxItems"} <= schema.keys():
        return "is a list without a limit"
    if "string" in kinds and "maxLength" not in schema:
        return "is a text without a limit"
    if "string" in kinds and "pattern" not in schema:
        return "is a text without a pattern"
    return None


class ReportSchema(unittest.TestCase):
    """What the report format's schema says, read as JSON (docs/adr/0051-the-report-format-version-1.md)."""

    @classmethod
    def setUpClass(cls):
        cls.schema = json.loads(REPORT_SCHEMA.read_text(encoding="utf-8"))

    def enum(self, *path: str) -> list[str]:
        found = self.schema["properties"]
        for step in path:
            found = found[step]
        return found["enum"]

    def test_every_object_is_closed_and_every_list_and_text_has_a_limit(self):
        found = {where: why for where, part in subschemas(self.schema) if (why := unlimited(part, self.schema["$defs"]))}
        self.assertEqual(found, {})

    def test_null_is_allowed_only_for_development(self):
        found = [where for where, part in subschemas(self.schema) if "null" in part.get("type", ())]
        self.assertEqual(found, ["$.advisories.releases.items.development"])

    def test_the_values_of_a_flag_are_those_of_the_program(self):
        self.assertCountEqual(self.enum("flags", "items", "properties", "level"), flags.LEVELS.values())
        self.assertCountEqual(self.enum("flags", "items", "properties", "area"), flags.AREAS)

    def test_the_values_of_a_job_are_those_of_the_program(self):
        self.assertCountEqual(self.enum("jobs", "items", "properties", "kind"), jobs.KINDS)
        self.assertCountEqual(self.enum("jobs", "items", "properties", "state"), report_schedules.STATE_TEXT)

    def test_the_values_of_an_advisory_are_those_of_the_program(self):
        entry = self.schema["$defs"]["advisory"]["properties"]
        self.assertCountEqual(entry["severity"]["enum"], advisories.RANK)
        self.assertCountEqual(entry["analysis"]["properties"]["justification"]["enum"], advisories.JUSTIFICATIONS)
        counted = self.schema["$defs"]["severity_counts"]
        self.assertCountEqual(counted["properties"], advisories.severity_counts([]))
        self.assertCountEqual(counted["required"], advisories.severity_counts([]))


@REAL
class ReportExamples(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.valid = {p.stem: json.loads(p.read_text(encoding="utf-8"))
                     for p in sorted((REPORT_EXAMPLES / "valid").glob("*.json"))}

    def test_every_valid_example_passes(self):
        self.assertIn("full", self.valid)
        found = collect.check_schemas(list(self.valid.values()), schema=REPORT_SCHEMA)
        self.assertEqual({name: errors for name, errors in zip(self.valid, found, strict=True) if errors}, {})

    def test_each_invalid_example_is_refused_for_its_own_reason_and_no_other(self):
        files = sorted((REPORT_EXAMPLES / "invalid").glob("*.json"))
        self.assertEqual([p.stem for p in files], sorted(REPORT_ERRORS))
        datas = [json.loads(p.read_text(encoding="utf-8")) for p in files]
        for i, (file, errors) in enumerate(zip(files, collect.check_schemas(datas, schema=REPORT_SCHEMA), strict=True)):
            with self.subTest(file.stem):
                where, message = REPORT_ERRORS[file.stem]
                self.assertIsNotNone(errors)
                self.assertEqual(len(errors.splitlines()), 1, errors)
                self.assertTrue(errors.startswith(f"<file {i}>::{where}: "), errors)
                self.assertIn(message, errors)

    def test_an_sbom_that_was_read_needs_its_figures(self):
        data = {**self.valid["nothing-read"],
                "advisories": {"source": "osv", "releases": [{"tag": "1.0.0", "sbom": "read"}]}}
        [errors] = collect.check_schemas([data], schema=REPORT_SCHEMA)
        for field in ("components", "not_checked", "ignored_analyses", "counts", "found"):
            self.assertIn(f"'{field}' is a required property", errors or "")


GITHUB = "https://github.com/jan-ru/example"
SPLIT = [f"a{mark}b" for mark in ("\n", "\x1b", "\x85", "\u200b", "\u200e", "\u200f", "\u061c", "\u2028", "\u202e", "\u2066")]
LOCAL = ["file:../made-up", "link:made-up", "workspace:made-up", "portal:made-up", "./made-up", "/made-up"]


def advisory(purl: str) -> dict:
    counts = advisories.severity_counts([])
    return {"advisories": {"source": "osv", "releases": [
        {"tag": "1.0.0", "sbom": "read", "components": 1, "not_checked": 0, "ignored_analyses": 0, "counts": counts,
         "found": [{"id": "GHSA-aaaa-bbbb-cccc", "purl": purl, "severity": "high"}]}]}}


def job(**fields: object) -> dict:
    return {"jobs": [{"name": "a", "kind": "schedule", "state": "ok", "schedule": [], **fields}]}


def direct(name: str = "a", version: str = "1.0.0") -> dict:
    row = {"name": name, "version": version, "ecosystem": "npm", "scope": "runtime", "footprint": 1}
    return {"dependencies": [{"tag": "1.0.0", "totals": {"all": 1}, "direct": [row]}]}


def several(name: str) -> dict:
    row = {"name": name, "versions": ["1.0.0", "2.0.0"]}
    return {"dependencies": [{"tag": "1.0.0", "totals": {"all": 2}, "several_versions": [row]}]}


def measured(**fields: object) -> dict:
    return {"measurements": [{"commit": "0" * 40, "ref": "refs/tags/a", "measured_at": "2027-01-03T10:00:00Z", **fields}]}


def flag(**fields: str) -> dict:
    return {"flags": [{"level": "note", "area": "jobs", "text": "a", **fields}]}


def latest(tag: str, url: str) -> dict:
    return {"releases": {"last_change": "2027-01-03T09:00:00Z", "without_metrics": [], "latest": [
        {"tag": tag, "published_at": "2027-01-01T10:05:00Z", "url": url, "commits_since": 0, "counted": "repository"}]}}


@REAL
class ReportTexts(unittest.TestCase):
    """What the patterns of the report's texts take and refuse."""

    def check(self, accepted: list[dict], refused: list[dict]) -> None:
        """Each part in a document that is valid without it."""
        base = json.loads((REPORT_EXAMPLES / "valid" / "nothing-read.json").read_text(encoding="utf-8"))
        found = collect.check_schemas([{**base, **part} for part in accepted + refused], schema=REPORT_SCHEMA)
        self.assertEqual([(p, e) for p, e in zip(accepted, found) if e], [])
        self.assertEqual([p for p, e in zip(refused, found[len(accepted):], strict=True) if not e], [])

    def test_a_text_has_no_control_characters_or_marks_that_hide_or_turn_it(self):
        self.check([flag(text="naïve ✓ 日本 | * `x` [y]"), job(name="dependabot npm 2"),
                    measured(gates=[{"name": "a", "passed": True}])],
                   [part for text in SPLIT for part in (
                       flag(text=text), job(name=text), direct(name=text), direct(version=text), several(f"npm/{text}"),
                       latest(text, f"{GITHUB}/releases/tag/a"), advisory(f"pkg:npm/{text}@1.0.0"),
                       {"production": [{"day": "2027-01-03", "passed": False, "failed_pages": [f"/{text}"], "pages": 1}]},
                       measured(ref=f"refs/tags/{text}"), measured(gates=[{"name": text, "passed": True}]))])

    def test_a_schedule_is_a_cron_line_an_interval_or_an_event(self):
        made = schedules.cron_lines("on:\n  schedule:\n" + "".join(f"    - cron: '{line}'\n" for line in (
            "17 5 * * *", "*/15 * * * *", "0 9,17 * * 1-5", "30 6 1,15 */2 *", "0 0-12/3 * JAN-MAR MON,FRI", "0  9 * * 6")))
        self.assertEqual(len(made), 6)
        for interval in ("daily", "weekly", "monthly", "quarterly", "semiannually", "yearly"):
            made += schedules.dependabot_schedule({"interval": interval, "day": "monday", "time": "06:00"})[0]
        made += schedules.dependabot_schedule({"interval": "cron", "cronjob": "0 5 1,15 * *"})[0]
        for on in ("on: push\n", "on: [push, pull_request]\n", "on:\n  workflow_dispatch:\n  pull_request_target:\n"):
            made += schedules.triggers(on)
        flow = schedules.triggers("on: {push: {paths: [src/made-up/**]}}\n")
        self.assertIn("src/made-up/**", "".join(flow))
        self.check([job(schedule=[line]) for line in made],
                   [job(schedule=flow), *(job(schedule=[text]) for text in (
                       "src/made-up", "src/a src/b src/c src/d src/e", "0 9 * *", "0 9 * * * *", "0 9 * * 6\n", ""))])

    def test_a_link_is_a_run_or_a_release_on_github(self):
        run = f"{GITHUB}/actions/runs/10"
        last = {"at": "2027-01-02T09:00:00Z", "conclusion": "success"}
        not_a_run = [run.replace("https", "http"), run.replace("github.com", "example.com"),
                     run.replace("github.com", "made@github.com"), f"{run}?made=up", f"{run}#made-up", f"{run}/job/1",
                     f"{GITHUB}/blob/main/made/up.py", f"{GITHUB}/../x/actions/runs/1/../../blob", f"{run}\n"]
        release = f"{GITHUB}/releases/tag/"
        self.check([flag(url=run), job(last_run={**last, "url": run}), latest("v1.0.0", f"{release}v1.0.0"),
                    # as GitHub writes them: the slash of a tag as it is, the rest encoded
                    latest("@made/up@1.1.1", f"{release}%40made/up%401.1.1"), latest("v1+k1", f"{release}v1%2Bk1")],
                   [part for url in not_a_run for part in (flag(url=url), job(last_run={**last, "url": url}))]
                   + [latest("a", url) for url in (run, release, f"{release}a?b=c", f"{release}a#b", f"{release}a%zz",
                                                   f"{release}../../blob/main/a.py", f"{release}%2e%2e/a",
                                                   f"{GITHUB}/blob/main/a.py", release.replace("//", "//made@") + "a")])

    def test_a_package_is_no_reference_to_a_place_on_the_machine(self):
        ordinary = [("npm", "example", "1.0.0-rc.1"), ("npm", "@made/up", "2.0.0"), ("pypi", "made-up.example", "1!2.0.post1+cu118"),
                    ("golang", "github.com/made/up/v2", "v2.0.0-20270101000000-0123456789ab+incompatible"),
                    ("github", "made/.github", "0123456789abcdef0123456789abcdef01234567"),
                    ("githubactions", "made/up-action", "release/v1")]
        purls = [f"pkg:{kind}/{name.replace('@', '%40')}@{version.replace('/', '%2F')}" for kind, name, version in ordinary]
        self.assertEqual([components.versioned(p) for p in purls], purls)
        self.check([part for (kind, name, version), purl in zip(ordinary, purls) for part in (
                        direct(name, version), several(f"{kind}/{name}"), advisory(purl))] + [advisory("pkg:npm/@made/up@1.0.0")],
                   [part for local in LOCAL for part in (
                        direct(name=local), direct(version=local), several(f"npm/{local}"), advisory(f"pkg:npm/{local}@1.0.0"),
                        advisory(f"pkg:npm/a@{local}"))]
                   + [advisory(f"pkg:npm/a@{local}") for local in ("file%3A..%2Fa", "%2E%2E%2Fa", "%2Fa")]
                   + [advisory("pkg:npm/a"), advisory("pkg:npm/a@1.0.0?made=up"), several("example")])


@unittest.skipUnless(shutil.which("bash"), "needs bash")
class ValidateScript(unittest.TestCase):
    # Stands in for check-jsonschema: it rejects a file under invalid/ unless the file is named `accepted`.
    FAKE_CHECK = """
import sys
sys.exit(any("/invalid/" in a and not a.endswith("accepted.json") for a in sys.argv[1:]))
"""
    DIRECTORIES = ("examples/valid", "examples/invalid", "examples/report/valid", "examples/report/invalid")

    def run_validate(self, *, empty: str | None = None, accepted: str | None = None) -> subprocess.CompletedProcess:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "scripts").mkdir()
            shutil.copy(ROOT / "scripts" / "validate.sh", root / "scripts" / "validate.sh")
            (root / "check.py").write_text(self.FAKE_CHECK, encoding="utf-8")
            for name in self.DIRECTORIES:
                (root / name).mkdir(parents=True)
                if name != empty:
                    (root / name / "example.json").write_text("{}", encoding="utf-8")
                if name == accepted:
                    (root / name / "accepted.json").write_text("{}", encoding="utf-8")
            env = {**os.environ, "CHECK": f"{sys.executable} check.py"}
            return subprocess.run(["bash", "scripts/validate.sh"], cwd=root, env=env, capture_output=True,
                                  text=True, check=False)

    def test_validate_passes_when_the_examples_of_both_formats_do_as_their_directory_says(self):
        done = self.run_validate()
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        for name in self.DIRECTORIES:
            self.assertIn(name, done.stdout)

    def test_validate_refuses_to_pass_when_either_examples_directory_is_empty(self):
        for name in self.DIRECTORIES:
            with self.subTest(name):
                done = self.run_validate(empty=name)
                self.assertEqual(done.returncode, 1, done.stdout + done.stderr)
                self.assertIn("refusing to pass on nothing", done.stderr)

    def test_validate_fails_and_names_an_invalid_example_that_is_accepted(self):
        for name in ("examples/invalid", "examples/report/invalid"):
            with self.subTest(name):
                done = self.run_validate(accepted=name)
                self.assertEqual(done.returncode, 1, done.stdout + done.stderr)
                self.assertIn(f"ACCEPTED, should be rejected: {name}/accepted.json", done.stdout)


if __name__ == "__main__":
    unittest.main()
