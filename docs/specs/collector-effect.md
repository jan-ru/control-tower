# The Effect collector: `collect.py` ported to Effect-TS, beside it, for a measured choice

- **Date:** 2026-12-09
- **Status:** trial. Built beside [`scripts/collect.py`](../../scripts/collect.py), which stays the daily collector;
  the maintainer chooses one after the benchmark ([ADR-0025](../adr/0025-effect-collector-beside-python.md))
- **Decision records:** [ADR-0025](../adr/0025-effect-collector-beside-python.md); what it collects, as the Python
  collector: [ADR-0002](../adr/0002-pull-metrics-do-not-push.md), [ADR-0007](../adr/0007-release-status.md),
  [ADR-0008](../adr/0008-current-advisories.md), [ADR-0010](../adr/0010-delivery-performance.md),
  [ADR-0013](../adr/0013-recorded-not-affected-analyses.md), [ADR-0014](../adr/0014-github-stated-range.md)
- **Code:** [`collector-effect/src/`](../../collector-effect/src); parity in
  [`collector-effect/parity/`](../../collector-effect/parity); tests in
  [`collector-effect/test/`](../../collector-effect/test); CI in
  [`.github/workflows/collector-effect.yml`](../../.github/workflows/collector-effect.yml)
- **Related:** [collector](collector.md) (what both do), [advisory checks](advisory-checks.md),
  [SBOM ingestion](sbom-ingestion.md)

## Goal

The same collection as `collect.py`, written in Effect-TS, so the two can be compared on performance and quality
with everything else equal: the same inputs, the same files out, byte for byte.

## Decisions

- **A port, not a redesign.** Every decision of the [collector spec](collector.md) holds unchanged: stages, files,
  summary, exit codes (0, 1, 2), what fails a source and what keeps an old file.
- **Effect does the I/O, concurrency and errors.** GitHub, OSV and the schema check are services (`Services.ts`);
  the live ones (`Live.ts`) use Effect's HTTP client on one undici dispatcher (kept-alive, pooled per host, through
  `HTTPS_PROXY` when set) and `check-jsonschema` through Effect's child process. Fibers replace the two thread
  pools: one per source (per repository in stage 3), and a semaphore of 16 for leaf calls (downloads, OSV records).
  A repository's release listing is `Effect.cached`, shared by both stages; OSV records are fetched as soon as a
  querybatch names them, in the run's scope, and joined when asked for.
- **Errors are typed**: `GitHubError` (worded as `collect.py`'s `GhError`, so a 404 reads as not found),
  `OsvError`, `DataError` (data of an unexpected shape, with Python's message) and `SchemaCheckError` (the check
  could not run: the run fails, as Python's crashes). The decision logic is pure functions that throw a
  `PyException` where Python would raise; `History.py()` turns that into a `DataError` at each call.
- **Python's formats, reproduced.** `PyJson.ts` reads JSON as CPython does (integers and floats kept apart, key order
  and repeated keys as `dict`, CPython's error messages) and writes `json.dumps`'s layout (`24.0`, `1e-05`,
  `é`). `Py.ts` has `round()` to even, string order by code point, `quote`, `fromisoformat`, `str.strip()`.
- **Same schema check.** The `check-jsonschema` named by `CHECK`, once for all files, as in Python, so both judge a
  file alike.
- **Node 22 runs the `.ts` files directly**; no build. Set up as github-config: Effect 4.2.0, TypeScript 7,
  `@effect/tsgo` in the type check.

## Running

```sh
cd collector-effect && pnpm install && cd ..
node collector-effect/src/bin.ts [HISTORY]        # as python3 scripts/collect.py [HISTORY]; GH_TOKEN or gh signed in
pnpm --dir collector-effect check                 # type check (with Effect's diagnostics) and unit tests
python3 collector-effect/parity/test_scenarios.py # the parity scenarios; CHECK as in CI
python3 collector-effect/parity/parity.py record FIX --history H --osv-from H   # record the real services
python3 collector-effect/parity/parity.py compare FIX --history H                # both replay them
python3 collector-effect/parity/parity.py live --history H                       # both against the real services
```

## Parity

Python is the reference. `parity.py` runs both collectors on copies of one history with the same clock and compares
every file, the summary and the exit code. Replayed (scenarios, `compare`), everything must be identical, error
wording included. Live, `checked_at` is not compared (the runs are seconds apart) and the summaries' error lines are
compared up to their kind, since an error from the network is worded by each HTTP library. `run.json` holds timings,
so only its shape is compared.

Recorded from the real sources on 2026-12-09 (106 GitHub answers, 11 advisories; OSV's records from its public
bucket): identical in every file, the summary and the exit code.

### Known differences

- **Inputs no real source sends:** JSON in UTF-32, an integer past 2^53 used in a computation (an asset id, a count;
  a stored file keeps it exactly), SemVer versions with non-ASCII digits, timestamps without a zone compared with
  ones that have one (Python raises, this takes UTC).
- **Error wording from libraries:** an HTTP or network failure, and a bad zip, are worded by undici and this code,
  not urllib and `zipfile`.

## Benchmark

The `benchmark` job of `collector-effect.yml` (by hand, or on a pull request from this repository) runs the live
comparison and then hyperfine, one warm-up and five runs of each, on a fresh copy of the history branch before every
run, with `METRICS_READ_TOKEN`. Its table goes to the step summary. Node's start-up with Effect loaded is about
0.55 s, Python's about 0.1 s; both are in the measured time.

## Behaviour

Each statement cites the tests that prove it (ADR-0016). The unit tests run with `pnpm test`; the scenarios with
`python3 collector-effect/parity/test_scenarios.py`; both in `collector-effect.yml`.

### Parity with `collect.py`

- Commits since a release are counted by package paths, with unmatched packages reported and drafts skipped, as
  `collect.py` counts them.
  `collector-effect/parity/test_scenarios.py::Scenarios::test_paths_and_unmatched_packages`
  `collector-effect/parity/test_scenarios.py::Scenarios::test_a_compare_that_lists_fewer_commits_than_ahead_by`
- The split point, `missing_metrics`, a moved tag and a repository-level file beside artifacts give the same
  `releases.json`.
  `collector-effect/parity/test_scenarios.py::Scenarios::test_missing_metrics_and_the_split_point`
  `collector-effect/parity/test_scenarios.py::Scenarios::test_a_moved_tag_and_a_repository_file_beside_artifacts`
- `deliveries.json` has the same lead times, rounding ties included, and a stored entry is reused without a compare.
  `collector-effect/parity/test_scenarios.py::Scenarios::test_deliveries_with_lead_times_and_packages`
  `collector-effect/parity/test_scenarios.py::Scenarios::test_a_stored_delivery_is_reused_without_a_compare`
- `advisories.json` has the same alias groups, scores, withdrawn and v4-only advisories, stated ranges, VEX analyses
  and unreadable SBOMs.
  `collector-effect/parity/test_scenarios.py::Scenarios::test_advisories_aliases_scores_and_stated_ranges`
  `collector-effect/parity/test_scenarios.py::Scenarios::test_not_affected_analyses`
- Invalid files are reported alike, and a stored file is written as Python writes it (non-ASCII text, floats).
  `collector-effect/parity/test_scenarios.py::Scenarios::test_invalid_files_and_python_json_layout`
- A file already stored is not replaced, and `latest.json` picks the newest by instant.
  `collector-effect/parity/test_scenarios.py::Scenarios::test_an_already_stored_file_and_latest_by_instant`
- Workflow artifacts are read from their zip, and a failing source fails alike without stopping the others.
  `collector-effect/parity/test_scenarios.py::Scenarios::test_workflow_artifacts_and_failing_sources`
- Every scenario has its test.
  `collector-effect/parity/test_scenarios.py::Scenarios::test_every_scenario_has_a_test`

### Python's formats

- JSON is read with CPython's values and error messages, and written as `json.dumps` writes it, compact and indented.
  `collector-effect/test/PyJson.test.ts::PyJson::fails with CPython's message, line, column and character for every malformed document`
  `collector-effect/test/PyJson.test.ts::PyJson::writes what json.dumps writes, compact and indented, for every readable document`
  `collector-effect/test/PyJson.test.ts::PyJson::keeps a repeated key in its first place with its last value, and integer-like keys in order`
- A float is written as `float.__repr__` writes it, never as an integer by mistake, and rounds as `round()` does.
  `collector-effect/test/PyJson.test.ts::PyJson::refuses a plain non-integer number, so a float is never written as an int by mistake`
  `collector-effect/test/PyJson.test.ts::floats::are written as float.__repr__ writes them`
  `collector-effect/test/PyJson.test.ts::floats::round as Python's round(), an exact tie to the even digit`
- Every CVSS v3.1 base vector scores as in `collect.py`; malformed vectors and other versions score nothing.
  `collector-effect/test/Cvss.test.ts::cvss3Score::gives collect.py's score for every one of the 2592 CVSS v3.1 base vectors`
  `collector-effect/test/Cvss.test.ts::cvss3Score::reads v3.0 alike and refuses a repeated metric, a part that is no metric and another version`
  `collector-effect/test/Cvss.test.ts::severityOf::takes the highest v3 score, and says why an advisory is unscored`

### Concurrency

- A repository's releases are listed once for both stages, however many sources name it.
  `collector-effect/test/Collect.test.ts::collect::lists a repository's releases once, for the metrics and the release status, however many sources name it`
- At most 16 downloads run at a time.
  `collector-effect/test/Collect.test.ts::collect::downloads at most IO_WORKERS (16) assets at a time`
- Each advisory is fetched once per run, across sources.
  `collector-effect/test/Collect.test.ts::collect::fetches each advisory once per run, across the sources that name it`

## Out of scope

- Replacing `collect.py` or changing `collect.yml`: that is the decision this trial informs.
- Porting `dependencies.py`, `index.py` or `report.py`.
- Changing the files' format; the port writes Python's.
