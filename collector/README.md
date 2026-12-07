# collector: a Rust port of `scripts/collect.py`

It does the same run and writes the same files to `history/`: the metrics (ADR-0002, ADR-0004), `latest.json`,
`releases.json` (ADR-0007), `deliveries.json` (ADR-0010), `advisories.json` (ADR-0008, ADR-0013, ADR-0014) and
`run.json`, the run's timing per source. The summary and the exit codes are the same too. `scripts/report.py` is not ported: it reads `history/` and does not
depend on which collector wrote it.

It lives beside the Python collector until the cutover, together with `scripts/collect_fast.py`. That script is
`collect.py` with the same decisions and faster I/O, so the benchmark can show how much of the gain comes from Rust
and how much from the design.

```sh
cargo build --release                                  # in collector/
collector/target/release/collector [HISTORY]           # from the repository root; GH_TOKEN, or gh signed in
collector/target/release/collector --help              # --jobs, --now, --fixtures, --root
```

## What it replaces, module by module

| `collect.py` | here | what changes |
|---|---|---|
| `gh()`, `osv_api()` | `api.rs` (traits), `http.rs` | One HTTP agent shared by all calls and threads, instead of a `gh` process per call. Downloads follow GitHub's redirect without the token. |
| `fetch_*`, `check_schema`, `problems`, `target`, `write_latest` | `metrics.rs`, `history.rs` | The schema is compiled once and checked in process (`jsonschema` crate, formats on), instead of one `check-jsonschema` process per file. |
| `release_status`, `Lookups` | `releases.rs` | A commit's files are fetched side by side once counting by paths needs them. |
| `deliveries_status` | `deliveries.rs` | |
| SBOM, OSV, CVSS, stated ranges | `advisories.rs`, `cvss.rs`, `semver.rs` | The advisories a querybatch names are fetched side by side. |
| `collect`, `summary`, `main` | `collect.rs`, `report.rs`, `main.rs` | Sources of different repositories run side by side (`par.rs`, scoped threads, no async runtime). |
| `json.dumps(indent=2)`, `round`, `fromisoformat`, `quote` | `pyjson.rs`, `time.rs`, `py.rs` | Python's formats are reproduced exactly: `\uXXXX` escapes, float `repr` (`1e-05`, `24.0`), rounding half to even, and paths sorted part by part. |

## Parity

Python is the reference. Three checks compare it with both candidates (Rust and `collect_fast.py`). Each runs the
three collectors on copies of one history with the same clock and diffs every file, the summary and the exit code.

```sh
python3 collector/parity/scenarios.py                  # edge cases from test_collect.py, recorded from its fakes
python3 collector/parity/parity.py record FIX --history H   # answers from the real GitHub and OSV
python3 collector/parity/parity.py compare FIX --history H  # all three replay them: no network
python3 collector/parity/parity.py live --history H         # all three against the real services
```

The scenarios cover counting commits by paths, short and paged compares, the split point, moved tags, lead times
(including rounding ties), reused deliveries, alias groups, withdrawn, v4-only and zero-score advisories, stated
ranges, VEX analyses, unreadable SBOMs, invalid metrics files, non-ASCII text and float formats, workflow artifacts
and failing sources. A call that one collector makes and `collect.py` did not make has no recorded answer, so it
shows up as a difference too. On the real history (three repositories, recorded here) all three wrote identical
files. CI (`collector.yml`) runs the scenarios on every change, and runs the live comparison and the benchmark
against all sources with `METRICS_READ_TOKEN`.

### Known differences

- **run.json.** Its timings differ by nature, so the parity checks compare its shape: the keys, and one entry per
  repository with `metrics` and `status`. Sources run side by side here, so a source's time is its own work, and
  the times add up to more than `seconds`.
- **Error wording.** Messages come from other libraries: ureq instead of `gh`, the `jsonschema` crate instead of
  check-jsonschema. Only the summary's error lines differ, and `parity.py` compares those up to the error's kind.
  The one exception is a file: an SBOM that is not JSON at all is stored in `advisories.json` with the parser's
  message, and that message differs.
- **Inputs no real source sends.** Integers past 64 bits are stored as floats, and versions with non-ASCII digits
  are not read as SemVer. Upstream JSON of an unexpected shape fails the source in both collectors, with different
  messages.

## Benchmark and decision

`collector.yml`'s `benchmark` job (2026-12-07, live GitHub and OSV, 5 runs each): `collect.py` 61.1 s,
`collect_fast.py` 17.7 s, the Rust port 15.0 s, all with identical files. The roughly 15 s left is waiting on the
network. The gap between the two candidates does not pay for a second language and a build step in the daily job, so
**`collect_fast.py` replaces `collect.py`**. The Rust port stays here as a learning project, checked by the same
parity scenarios.

## Cutover

1. Shadow week: `collect.yml` runs `collect_fast.py` on a copy of the history after `collect.py`, diffs the two
   (ignoring `checked_at` and `run.json`) and warns on any difference, with the diff in the step summary.
2. After a week of identical days, one pull request makes `collect.yml` run `collect_fast.py`. It folds it into
   `collect.py` or keeps it beside it, and removes the shadow step.
