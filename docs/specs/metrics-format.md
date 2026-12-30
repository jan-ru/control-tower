# The metrics format, version 1, and its examples

- **Date:** 2026-12-09
- **Status:** implemented. One schema, `schema/metrics.v1.schema.json`; no version 2 exists. Every change so far
  (artifact and packages, Scorecard) was a version 1 change
- **Decision records:** [ADR-0003](../adr/0003-metrics-format-v1.md) (one format, omitted means not measured),
  [ADR-0004](../adr/0004-artifact-and-packages.md) (artifact and packages),
  [ADR-0005](../adr/0005-openssf-scorecard.md) and [ADR-0009](../adr/0009-scorecard-cli-in-the-release-run.md)
  (`security.scorecard`), [ADR-0011](../adr/0011-secret-scanning.md) (`security.secrets_found`)
- **Code:** [`schema/metrics.v1.schema.json`](../../schema/metrics.v1.schema.json), [`examples/`](../../examples),
  [`scripts/validate.sh`](../../scripts/validate.sh), run in [`validate.yml`](../../.github/workflows/validate.yml)
- **Related:** [collector](collector.md) (validates every fetched file), [report](report.md) (renders it),
  [self-metrics](self-metrics.md) (control-tower's own file),
  [repository report](repository-report.md) (the other format that `validate.sh` checks)

## Goal

One JSON file per measurement of one repository, or one artifact it ships, at one commit, in a shape every
repository can fill and the collector can check, so that a missing number is never read as a good one.

## Decisions

- **Omitted means not measured** (ADR-0003). `0` is measured and zero; `null` is never allowed.
- **Closed, except `extra`.** Every object rejects unknown fields; `extra` takes flat numbers, strings and booleans,
  shown and never compared.
- **Counts name their tool.** `vulnerabilities` needs its `scanner`; `scorecard` needs its `version`.
- **Repository-level only:** `gates` and `scorecard` exist at the top level and not in a package (ADR-0004, 0005).
- **Versioned.** A change that makes a valid file invalid, or changes a meaning, is version 2 in a new file.
- **Examples pin the rules.** Each file in `examples/invalid/` breaks one rule, named by its file name.

## The file

| Field | Required | Shape |
|---|---|---|
| `schema_version` | yes | `1` |
| `repo` | yes | `owner/name` |
| `commit` | yes | 40 lowercase hex characters |
| `ref` | yes | fully qualified: `refs/heads/…` or `refs/tags/…` |
| `measured_at` | yes | RFC 3339 date-time ending in `Z` or `±hh:mm` |
| `artifact` | no | lowercase words joined by hyphens; left out, the file covers the repository |
| `source` | no | `run_url`, a URI; not empty |
| `quality` | no | `coverage_pct` (0–100), `lint_errors`, `type_errors`, `tests` (`passed` and `failed` required, `skipped`) |
| `security` | no | `vulnerabilities` (`scanner`, `critical`, `high` required; `medium`, `low`), `secrets_found`, `scorecard` (`version`, `score` 0–10, `checks`: Scorecard's own names to integers 0–10) |
| `performance` | no | `lighthouse`: `performance`, `accessibility`, `best_practices`, `seo`, each 0–1 |
| `gates` | no | at least one `{name, passed}` |
| `packages` | no | at least one; each a `name` (path-like) with its own `quality`, `security` (no `scorecard`), `performance`, `extra` |
| `extra` | no | flat scalars |

Counts are integers from 0. Every category object, and `source`, needs at least one field. Package names must be
unique within a file; JSON Schema cannot say so, so the collector checks it.

## How it is checked

`scripts/validate.sh` (with `CHECK`, default `uvx check-jsonschema@0.40.0`; in CI `pipx run check-jsonschema==0.40.0`)
checks that the schema is a valid draft 2020-12 schema, that `examples/valid/` validates as one batch, and that each
file in `examples/invalid/` is rejected on its own. It refuses to pass when either directory is empty. It then checks the
report format the same way, `schema/report.v1.schema.json` with `examples/report/`
([repository report](repository-report.md)), and fails when either format does. `validate.yml`
runs it on every pull request and push to `main`, before `features.py` and the unittest suite (with `CHECK_REAL=1`).

| Rule | Pinned by `examples/invalid/` |
|---|---|
| version 1 only | `schema-version-2.json` |
| identity | `missing-commit.json`, `short-commit-sha.json`, `timestamp-without-offset.json` |
| closed, no `null` | `unknown-field.json`, `null-for-not-measured.json`, `empty-category.json`, `extra-nested-object.json` |
| ranges | `negative-count.json`, `coverage-over-100.json`, `lighthouse-score-in-percent.json` |
| counts name their tool | `vulnerabilities-without-scanner.json` |
| artifact and packages (ADR-0004) | `artifact-not-lowercase.json`, `packages-empty.json`, `package-without-name.json`, `package-empty-category.json`, `package-with-gates.json` |
| Scorecard (ADR-0005) | `scorecard-without-version.json`, `scorecard-score-over-10.json`, `scorecard-check-not-decided.json`, `package-with-scorecard.json` |

`examples/valid/` holds a repository-wide release (`finance-tools-release.json`), a named artifact with packages, one
of them listed by name only (`finance-tools-edu-release.json`), a branch measurement with Lighthouse
(`my-svelte-app-dev.json`), one with Scorecard (`with-scorecard.json`) and the identity alone (`nothing-measured.json`).

## Behaviour

The schema's own rules are pinned by `validate.sh`, which is a CI step and no test id; the statements below cite the
Python tests that touch the schema and examples, and those of the script itself, which run it over made-up examples.
`RealSchema` and `Schema` run only with `CHECK_REAL=1`, as `validate.yml` sets it.

- Every file in `examples/valid/` passes the real schema and the collector's own checks; the file that writes `null`
  for a figure not measured fails.
  `scripts/test_collect.py::RealSchema::test_valid_examples_pass_and_an_invalid_one_fails`
- Package names are unique within a file: the collector rejects a file that repeats one, which the schema cannot.
  `scripts/test_collect.py::Collect::test_duplicate_package_names_are_rejected`
- Every file in `examples/valid/` renders in the report under its own section.
  `scripts/test_report.py::Report::test_the_real_examples_render`
- The schema is a valid draft 2020-12 JSON Schema.
  `scripts/test_validate.py::Schema::test_the_schema_is_a_valid_draft_2020_12_json_schema`
- Each file in `examples/invalid/` is rejected on its own: the identity rules, closedness, no `null`, the ranges and
  the scanner (ADR-0003).
  `scripts/test_validate.py::Schema::test_each_invalid_example_is_rejected_on_its_own`
- A lowercase `artifact`, a non-empty `packages`, a `name` on every package, no empty category in a package and no
  `gates` in one (ADR-0004).
  `scripts/test_validate.py::Schema::test_the_artifact_and_package_rules_reject_their_examples`
- `scorecard` needs `version` and a `score` from 0 to 10, a check scored `-1` is rejected, and a package cannot carry
  one (ADR-0005).
  `scripts/test_validate.py::Schema::test_the_scorecard_rules_reject_their_examples`
- `validate.sh` passes when the valid examples of both formats validate and their invalid ones are rejected, and fails,
  naming the file, when an invalid one of either format is accepted.
  `scripts/test_validate.py::ValidateScript::test_validate_passes_when_the_examples_of_both_formats_do_as_their_directory_says`
  `scripts/test_validate.py::ValidateScript::test_validate_fails_and_names_an_invalid_example_that_is_accepted`
- `validate.sh` refuses to pass when the directory of valid or of invalid examples of either format is empty.
  `scripts/test_validate.py::ValidateScript::test_validate_refuses_to_pass_when_either_examples_directory_is_empty`

## Known gaps (as found on 2026-12-09)

- **A package may carry `secrets_found`.** `$defs/security`, which packages use, allows it; ADR-0011 (decision 5)
  says it is written at the top level and never in a package's. A probe file with
  `packages: [{"name": "x", "security": {"secrets_found": 2}}]` validates. No invalid example pins it.
- **`validate.sh` checks that an invalid file is rejected, not why.** An example that broke a second rule by accident
  would still be rejected after its named rule stopped being enforced.
- **Rules without an invalid example:** the `repo` and `ref` patterns, an empty `source` or `gates`, a gate without a
  `name`, `tests` without `passed` or `failed`, the Scorecard check-name pattern and the package-name pattern.
- Only one invalid example (`null-for-not-measured.json`) is exercised by a Python test; the rest by `validate.sh`
  alone.
- ADR-0003 says `ref` is "the branch or tag"; the schema requires it fully qualified (`refs/heads/…`, `refs/tags/…`).

## Out of scope

- How each repository produces its file: its CI, Scorecard (ADR-0009) and gitleaks (ADR-0011) runs. Nothing here
  checks a producer, only what it publishes.
- Version 2 and any reader for it.
- Checks a schema cannot express (the file's `repo` matches its source, unique package names): the
  [collector](collector.md) does them.
