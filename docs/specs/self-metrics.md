# Self-metrics: control-tower's own metrics.json

- **Date:** 2026-12-09, repository coverage 2026-12-14 (#122), secrets found 2026-12-18
- **Status:** implemented. `metrics.yml` builds the file on every pull request and push to `main`; the collector
  pulls it from the `metrics` artifact on `main` (`sources.toml`, kind `artifact`)
- **Decision records:** [ADR-0003](../adr/0003-metrics-format-v1.md) (the format it follows; the packages are
  ADR-0004's), [ADR-0011](../adr/0011-secret-scanning.md) (the secrets found, and the pull request check)
- **Code:** [`scripts/self_metrics.py`](../../scripts/self_metrics.py),
  [`scripts/unittest_json.py`](../../scripts/unittest_json.py),
  [`.github/workflows/metrics.yml`](../../.github/workflows/metrics.yml); tests in
  [`scripts/test_self_metrics.py`](../../scripts/test_self_metrics.py)
- **Related:** [metrics format](metrics-format.md), [collector](collector.md) (pulls it like any source),
  [report](report.md), [github-config](github-config.md) (the second package)

## Goal

Measure control-tower by the rules it applies to the others: one `metrics.json` per commit on `main`, valid against
the schema, published where the collector already looks.

## Decisions

- **Measured, not a gate.** Each measuring step may fail; its outcome becomes a gate and the file is still written.
  `metrics.yml` says the required checks stay in `validate.yml` and `github-config.yml`; the ruleset requires
  `validate` and `Secrets (gitleaks)` (see [github-config](github-config.md)'s gaps).
- **A missing report leaves its figure out** (ADR-0003), never 0.
- **Secrets found are the repository's** (ADR-0011, ADR-0005): gitleaks over the files tracked at the measured
  commit, in the top-level `security` only. A failed scan leaves the field out; 0 is a measurement and is written.
  The gate is `validate.yml`'s `Secrets (gitleaks)` job on each pull request's own commits, as in every other
  repository; the count is measured, not a gate.
- **Repository coverage over every measured line.** Covered lines of both packages over all their lines, never an
  average of the two percentages (ADR-0004). It is written only when both packages measured coverage: a figure over
  one package would claim more than was measured.
- **Standard library only, Python 3.14+.**

## What is measured

| Figure | From | Where in the file |
|---|---|---|
| tests | `unittest.json` (`unittest_json.py`) | `packages[scripts].quality.tests`, and summed into `quality.tests` |
| line coverage | `coverage.json` (coverage.py, test files omitted), rounded to 0.1 | `packages[scripts].quality.coverage_pct` |
| tests | `vitest.json` (Vitest's JSON reporter; skipped = pending + todo) | `packages[github-config].quality.tests`, and summed into `quality.tests` |
| line coverage | `vitest-coverage/coverage-summary.json` (@vitest/coverage-v8's `json-summary`, every file under `src/`), covered over total lines, rounded to 0.1 | `packages[github-config].quality.coverage_pct` |
| line coverage | both coverage reports: coverage.py's `covered_lines` and `num_statements` with Vitest's `lines.covered` and `lines.total`, rounded to 0.1 | `quality.coverage_pct` |
| advisories | `pnpm-audit.json` (`pnpm audit --json`; `moderate` as `medium`), scanner `pnpm-audit` | `security.vulnerabilities` and `packages[github-config].security` |
| secrets found | `--secrets-found N`: the count jan-ru/.github's gitleaks action (`scan: tree`, `.gitleaks.toml`) found; empty is not measured | `security.secrets_found` |
| gates | `--gate NAME=OUTCOME`; passed only on `success` | `gates` |

Identity comes from Actions' environment: `GITHUB_REPOSITORY`, `GITHUB_SHA`, `GITHUB_REF` (on a pull request, whose
ref is `refs/pull/N/merge`, `refs/heads/<GITHUB_HEAD_REF>` instead, so the file has the schema's shape) and
`measured_at` in UTC. `source.run_url` is written when `GITHUB_RUN_ID` is set. Both packages are always listed, by
name only when nothing was measured for them.

`unittest_json.py OUT.json` runs `unittest discover` over `scripts/` and writes `{passed, failed, skipped}`: a failure,
an error or an unexpected success is failed, an expected failure is none of them. It exits 1 when the suite fails,
after writing the file, and 2 on bad usage.

## The run (`metrics.yml`)

On every pull request and push to `main`, 10-minute timeout, Python 3.14 and Node 26:

1. `secrets`: jan-ru/.github's gitleaks action with `scan: tree`, straight after the checkout, before any step writes
   into the tree (continue on error).
2. `schema`: `scripts/validate.sh` (continue on error).
3. `tests`: `unittest_json.py` under coverage.py 7.18.0 (`--source=scripts`, `scripts/test_*.py` omitted), with
   `CHECK_REAL=1`; then `coverage json` (continue on error).
4. `github-config`: `pnpm typecheck` and Vitest with the JSON reporter and coverage on (`json-summary` into
   `reports/vitest-coverage/`; the provider and `src/**/*.ts` are set in `github-config/vitest.config.ts`) (continue
   on error).
5. `pnpm audit --json > pnpm-audit.json || true`.
6. `self_metrics.py reports --gate "schema examples=…" --gate "tests=…" --gate "github-config=…" --secrets-found …`,
   then `check-jsonschema` over the result.
7. On a push to `main` only, upload `metrics.json` as the artifact `metrics`, kept 90 days.

At a pushed release tag (`YYYY.0M.0D`) the same job, with the history checked out (`fetch-depth: 0`), then writes
`sbom.cdx.json` from github-config's `pnpm-lock.yaml` (pnpm 12.26.0 through `pnpm dlx`), prints control-tower's own
release overview with `./overview`, builds the [documentation site](docs-site.md) with `./docs-site`, packs the
[front door](front-door.md)'s page as `front-door.tar.gz`, and uploads the five as the artifact `release-assets`. The
job `release` calls jan-ru/.github's shared release workflow, pinned by commit, which attaches them to a full release
(the README's *Releasing*). None of these steps may fail without failing the job, so a tag whose assets are not all
written gets no release.

## Behaviour

Each statement cites the tests that prove it (ADR-0016): `python3 -m unittest discover -s scripts` in `validate.yml`.

- With every report present, the file has its identity from the environment, the run's link, the two packages'
  tests summed at the top, pnpm's advisories at the top and on `github-config` (`moderate` as `medium`), the gates,
  and Vitest's pending and todo counted as skipped.
  `scripts/test_self_metrics.py::Compose::test_every_report_present`
- Each package has its own coverage, rounded to one decimal; the repository's is covered lines over all lines of both
  packages, not the average of their percentages.
  `scripts/test_self_metrics.py::Compose::test_every_report_present`
  `scripts/test_self_metrics.py::Compose::test_the_repository_coverage_is_over_every_measured_line_not_an_average`
- Without both coverage reports the repository has no coverage figure; a package keeps its own. A coverage report
  with no lines measures nothing.
  `scripts/test_self_metrics.py::Compose::test_without_both_coverage_reports_the_repository_has_no_coverage_figure`
  `scripts/test_self_metrics.py::Compose::test_a_coverage_report_with_no_lines_measures_nothing`
- A missing report leaves its figure out: its package is listed by name only, and without an audit or gates there is
  no `security` or `gates`.
  `scripts/test_self_metrics.py::Compose::test_a_missing_report_leaves_its_figure_out`
- With nothing measured the file still lists both packages, with no `quality`, and no `source` outside Actions.
  `scripts/test_self_metrics.py::Compose::test_nothing_measured_is_still_a_valid_shape`
- A pull request names its head branch as the ref and keeps the measured commit.
  `scripts/test_self_metrics.py::Compose::test_a_pull_request_names_its_head_branch_as_the_ref`
- A gate passes only on `success`, and `--gate` must be `NAME=OUTCOME` with a name.
  `scripts/test_self_metrics.py::Compose::test_a_gate_passes_only_on_success`
  `scripts/test_self_metrics.py::Compose::test_a_gate_argument_must_be_name_equals_outcome`
- The command reads the reports directory and prints the file; with `CHECK_REAL=1` and `CHECK` set it passes the
  real schema.
  `scripts/test_self_metrics.py::Main::test_reads_the_reports_directory_and_validates_against_the_schema`
- `unittest_json` counts a failure, an error and an unexpected success as failed, a skip as skipped, and an expected
  failure as none of them.
  `scripts/test_self_metrics.py::UnittestJson::test_counts`
- `unittest_json` exits 1 when the suite fails, after writing its file, and 2 on bad usage.
  `scripts/test_self_metrics.py::UnittestJson::test_exits_1_when_the_suite_fails_after_writing_its_file_and_2_on_bad_usage`
- `metrics.yml` runs Vitest with coverage on, writes the file whatever the outcomes of its three steps marked
  continue-on-error, checks it against the schema, and uploads it only on a push.
  `scripts/test_self_metrics.py::Workflow::test_metrics_yml_writes_the_file_whatever_its_steps_did_checks_it_and_uploads_it_only_on_a_push`
- The secrets found are written in the top-level `security` only, never a package's, beside the advisories or alone;
  0 is written, and no count leaves the field out.
  `scripts/test_self_metrics.py::Compose::test_the_secrets_found_are_the_repositorys_and_none_is_not_measured`
- `--secrets-found` takes a count of 0 or more; an empty value, what a failed scan leaves, is not measured and leaves
  the field out.
  `scripts/test_self_metrics.py::Compose::test_a_secrets_found_argument_is_a_count_and_empty_is_not_measured`
  `scripts/test_self_metrics.py::Main::test_an_empty_secrets_found_from_a_failed_scan_leaves_the_field_out`
- At a release tag, `metrics.yml` writes the SBOM, the release overview, the documentation site and the artifact
  `release-assets`, which holds `front-door.tar.gz` too, after `metrics.json`, none of them allowed to fail, and only
  then does `release` call the shared release workflow, pinned by commit, with the changelog and that artifact;
  `metrics` is uploaded only from `main`.
  `scripts/test_self_metrics.py::Workflow::test_metrics_yml_releases_a_tag_with_its_metrics_sbom_overview_and_docs_through_the_shared_workflow`
- `metrics.yml` counts the secrets in the tree with the shared gitleaks action straight after the checkout, as a
  step that may fail, and passes the count to `self_metrics.py`.
  `scripts/test_self_metrics.py::Workflow::test_metrics_yml_counts_the_secrets_in_the_tree_right_after_the_checkout_and_passes_the_count_on`
- `validate.yml`'s `Secrets (gitleaks)` job scans a pull request's own commits, base to head, with the shared action,
  and github-config requires it on `main`.
  `scripts/test_self_metrics.py::Workflow::test_validate_yml_checks_a_pull_requests_commits_for_secrets_under_the_required_name`

## Known gaps (as found on 2026-12-09)

- **The top-level tests are whatever reports exist.** Without `vitest.json`, `quality.tests` is `scripts`' alone, and
  reads as the repository's; coverage, by contrast, is left out unless both packages measured it. The test asserts it
  as intended.
- **The two coverage tools count lines differently.** coverage.py counts executable statements, V8 source lines; the
  repository figure adds them as they are.
- **A bad audit report stops the file.** `read()` handles only a missing file, but `pnpm audit --json > … || true`
  always creates one. An empty or non-JSON report, or JSON without `metadata.vulnerabilities`, makes
  `self_metrics.py` raise; that step has no `continue-on-error`, so no `metrics.json` is built or uploaded.
- **`scripts` is every script's tests,** not only "the collector and the report" as `self_metrics.py` and
  `metrics.yml` say: `unittest discover` and `--source=scripts` take in `features.py`, `index.py`, `ct.py`, the
  browser's tests and the rest.
- control-tower measures neither Scorecard (ADR-0009) nor lint or type errors for itself. Its secrets are counted on
  every push to `main`, not at a release, because it does not release.
- The schema check is skipped in `test_self_metrics.py` unless both `CHECK_REAL` and `CHECK` are set.

## Out of scope

- Collecting the file: the [collector](collector.md) does it, as for any `artifact` source.
- Gating anything on the figures: that is the required checks' job.
