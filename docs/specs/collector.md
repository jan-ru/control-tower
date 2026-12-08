# The collector: pull every repository's measurements into the history branch, daily

- **Date:** 2026-12-08
- **Status:** implemented. One collector, `scripts/collect.py`. Its faster I/O (first written as `collect_fast.py`)
  replaced the old one in #38, merged 2026-12-08; the Rust port and the shadow run were removed in the same PR, so
  there is no cutover left to make
- **Decision records:** [ADR-0002](../adr/0002-pull-metrics-do-not-push.md) (pull, do not push),
  [ADR-0003](../adr/0003-metrics-format-v1.md) and [ADR-0004](../adr/0004-artifact-and-packages.md) (what a valid file
  is), [ADR-0006](../adr/0006-markdown-report.md) (the report), [ADR-0007](../adr/0007-release-status.md),
  [ADR-0008](../adr/0008-current-advisories.md), [ADR-0010](../adr/0010-delivery-performance.md)
- **Code:** [`scripts/collect.py`](../../scripts/collect.py), [`sources.toml`](../../sources.toml),
  [`.github/workflows/collect.yml`](../../.github/workflows/collect.yml); tests in
  [`scripts/test_collect.py`](../../scripts/test_collect.py) and [`scripts/test_collect_io.py`](../../scripts/test_collect_io.py)
- **Related:** [advisory checks](advisory-checks.md), [SBOM ingestion](sbom-ingestion.md),
  [dependency graph](dependency-graph.md)

## Goal

Once a day, fetch what each repository published about itself, keep what is valid, and derive what only an outside
view can keep current: release status, delivery history and advisories. Everything lands on the `history` branch,
from which `report.py` writes `REPORT.md`.

## Decisions

- **Pull, read-only** (ADR-0002). One fine-grained token, `METRICS_READ_TOKEN`, held here. A repository joins by
  being added to `sources.toml`.
- **Validate before storing.** An invalid file is reported, never committed.
- **Append-only measurements.** One file per repository, artifact and commit; one already stored is never replaced.
- **Derived files are rewritten every run**, and kept as they were when their source cannot be read.
- **One broken source does not hold back the others.** Everything else is stored first, then the run fails (exit 1),
  and GitHub's failure email is the alert.
- **Standard library only, Python 3.14**, plus `check-jsonschema` 0.40.0 for the schema. No package to install.
- **One collector, in Python.** Measured live on 2026-12-07 (5 runs, hyperfine): old `collect.py` 61.1 s,
  `collect_fast.py` 17.7 s, Rust port 15.0 s, all writing identical files. The remaining time is network wait, so the
  2.7 s a Rust port saved did not pay for a second language and a build step. The maintainer chose `collect_fast.py`
  on 2026-12-07 and, on 2026-12-08, folded it into `collect.py` and deleted the port (#38).

## Inputs

**`sources.toml`**: one `[[source]]` per repository, plus the settings `report.py` reads.

| Field | Kind | Meaning |
|---|---|---|
| `repo` | both | `owner/name` |
| `kind` | both | `release` or `artifact`; anything else stops the run before it starts (exit 2) |
| `releases` | `release` | how many of the newest releases (pre-releases included) to read `metrics.json` from; 10 by default |
| `name`, `branch` | `artifact` | the newest unexpired workflow artifact called `name` from a run on `branch` |

Today: cap-tools, finance-tools, my-svelte-app and businessglossary by release, control-tower itself by artifact
(`metrics` on `main`, written by `metrics.yml` with `scripts/self_metrics.py`).

**GitHub**, through `GH_TOKEN` (or `GITHUB_TOKEN`, or `gh auth token`): release listings, release assets
(`metrics.json`, `sbom.cdx.json`), workflow artifacts, compares, commits and paths. **OSV** (`api.osv.dev`), no
account, for advisories. **`schema/metrics.v1.schema.json`**, through `CHECK` (in CI `pipx run check-jsonschema==0.40.0`,
locally `uvx check-jsonschema@0.40.0` by default).

## Stages

1. **Fetch** every source side by side. A `release` source takes the `metrics.json` asset of each of its newest
   `releases` releases; an `artifact` source takes `metrics.json` from the newest matching artifact's zip (none yet
   is "nothing published", not an error; a zip without the file is an error). Each repository's releases are listed
   **once**, all pages, and shared with stage 3.
2. **Validate and store.** All fetched files go to **one** `check-jsonschema` process; then the checks a schema cannot
   express: `repo` equals the repository fetched from, package names are unique (ADR-0004). A valid file is written
   to `history/<owner>/<name>/<artifact>/<commit>.json` (`_repository` when it names no artifact) unless that path
   exists. `latest.json` is then rebuilt: the newest file per repository and artifact by `measured_at`, compared as
   instants.
3. **Derive**, per source (sources of one repository in their order; repositories side by side):
   - `releases.json` (ADR-0007): the latest release per artifact, attributed by the stored file at its tag, and the
     commits since on the default branch (only those touching the artifact's `packages` paths when it lists them;
     every commit when a package is no path or the compare lists fewer than `ahead_by`, never an undercount);
     `missing_metrics` for releases after the split point without a stored file;
   - `deliveries.json` (ADR-0010): per artifact, each release's commits since its previous one, with lead times; an
     entry with the same previous release is reused, so only new releases cost a compare;
   - `advisories.json` (ADR-0008, 0013, 0014): see [advisory checks](advisory-checks.md).
4. **Record** `run.json`: start, finish, seconds, and per source the seconds spent on `metrics` (its own fetch plus its
   share of the schema check) and on `status` (stage 3); in Actions, the run's URL. It is deleted at the start, so a
   crashed run leaves none behind. A Markdown summary goes to stdout and `$GITHUB_STEP_SUMMARY`.

## I/O

- `GitHub`: `gh api`'s arguments and errors (`GhError`, whose message names the endpoint and carries HTTP 404 so
  `is_not_found` works), over one kept-alive HTTPS connection per thread, reopened once if the server closed it,
  through `HTTPS_PROXY` when set. A download follows GitHub's redirect **without** the token.
- Two thread pools: one task per source (or per repository in stage 3), and 16 workers for leaf calls (asset
  downloads, OSV records) so no task waits on another in the same pool.
- `gh()` (a `gh api` subprocess) remains for `dependencies.py`.
- Everything that does I/O is a parameter of `collect()` (`fetchers`, `schema`/`schemas`, `api`, `osv`, `now`,
  `clock`), so tests run without a network.

## Outputs: the `history` branch

```
history/
  latest.json                                  newest measurement per repository and artifact
  run.json                                     when this run ran, how long, per source
  <owner>/<name>/<artifact>/<commit>.json      each valid metrics.json, never replaced
  <owner>/<name>/releases.json                 rewritten every run
  <owner>/<name>/deliveries.json               rewritten every run
  <owner>/<name>/advisories.json               rewritten every run; absent without any SBOM
  dependencies.json                            dependencies.py
  REPORT.md                                    report.py
```

## The daily run (`collect.yml`)

06:30 UTC and by hand; one run at a time (`concurrency: collect`), 20-minute timeout. It checks out `history` as a
worktree (creating it orphaned the first time), then runs `collect.py`, `dependencies.py` and `report.py` in that
order, keeping the first failing exit status so the report is written either way. It appends `REPORT.md` to the step
summary, commits as `github-actions[bot]` (`collect: N new measurement(s)` or `report: refreshed`) and pushes. A
missing `METRICS_READ_TOKEN` fails at once.

Last run recorded (2026-12-08 08:03 UTC): 19.4 s in all; finance-tools' status stage, mostly OSV, the longest at
13.4 s.

## Errors

| What fails | Effect |
|---|---|
| An unknown `kind` in `sources.toml` | nothing runs, exit 2 |
| A source cannot be fetched | listed under "Could not fetch"; the others are stored; exit 1 |
| A file is not JSON, fails the schema, names another repo or repeats a package name | listed under "Invalid", not stored; exit 1 |
| The schema check itself fails | every file of the run counts as invalid |
| Releases cannot be listed | that source's `releases.json`, `deliveries.json` and `advisories.json` keep their old contents; exit 1 |
| A compare fails | that `deliveries.json` stays; exit 1 |
| GitHub or OSV fails for advisories | that `advisories.json` stays; exit 1 |
| One SBOM is unreadable | an `error` entry for that release only; exit 1 |

## Tests (no network)

`python3 -m unittest discover -s scripts` in `validate.yml`; 110 tests in the two files.

- `test_collect.py`: storing by repo, artifact and commit; no replacement; schema, repo and package-name rejections;
  one failing source not stopping the others; `latest.json` by instant; timings per phase and `run.json`; the release
  status, split point, paging, compares and package paths (`Releases`); deliveries; advisories; the fetchers; the real
  schema against `examples/`.
- `test_collect_io.py`: a whole run over a fake GitHub served on localhost through the real client; a source that
  cannot be listed failing both stages and no other; one schema process naming which files fail; the client reusing
  one connection with the token, reading a 404 as not found and following a download redirect without the token.

## Out of scope

- Pushing from the repositories, or webhooks (ADR-0002).
- Storing SBOMs or release assets other than `metrics.json`.
- Retries beyond reopening a closed connection once; the next daily run is the retry.
- Any second implementation. The Rust port and its parity harness are in #38's history if wanted again.
