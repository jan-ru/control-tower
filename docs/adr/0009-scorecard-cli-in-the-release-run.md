---
status: Accepted
date: 2026-11-24
decision-makers: Jan-Ru Muller (sole maintainer)
---
# ADR-0009: Run Scorecard's command-line tool in each release run, against the repository as it is then

- **Accepted:** 2026-11-24, by the maintainer, in #20.
- **Component:** each repository's release run (the job that writes `metrics.json`), the `security.scorecard` object of
  [ADR-0005](0005-openssf-scorecard.md)
- **Replaces** one rule of ADR-0005, "Measured in the repository, in the metrics run". The rest of ADR-0005 (the
  object, the `-1` rule, repository level only, compared per check) stands.

## Context

ADR-0005 has each repository run Scorecard "in the same run that produces its `metrics.json`, on its `main` branch".
It has a public repository use `ossf/scorecard-action` and a private one the command-line tool. Two things have
changed since then:

- **`metrics.json` is written at the release tag**, in each repository's release run (ADR-0007; cap-tools and
  my-svelte-app through `jan-ru/.github`'s shared workflow, finance-tools in its `release-assets.yml`). It is no
  longer written on `main`.
- **The action runs only on the default branch.** Its options code refuses anything else ("only default branch is
  supported"), so it cannot run in a tag push, not even in the public my-svelte-app.

A throwaway workflow (system-health#13, step 4b, 2026-11-24) ran the Scorecard command-line tool v5.7.0 in
finance-tools (private) and my-svelte-app (public) with the job's `GITHUB_TOKEN`, read-only. It ran in three modes,
with the tag's commit checked out:

| Mode | finance-tools | my-svelte-app | What it describes |
|---|---|---|---|
| `--repo` (default) | 18 checks decided, overall 5.6 | 17 decided (`Packaging` -1), overall 5.8 | the default branch at the time of the run, and the repository's settings and history |
| `--repo --commit=<tag commit>` | 10 checks, overall 5.3 | 10 checks, overall 7.2 | the tag's commit, but without `Branch-Protection`, `CII-Best-Practices`, `Contributors`, `Dependency-Update-Tool`, `Fuzzing`, `Maintained`, `Packaging`, `SAST` and `Signed-Releases` |
| `--local=.` | 10 checks, overall 6.5 | 10 checks, overall 7.1 | the checked-out files only, no API checks |

Three things follow:

- **`GITHUB_TOKEN` is enough**, in the private repository too. `Branch-Protection` was decided because both
  repositories use rulesets, which the default token can read. ADR-0005 left this to be confirmed.
- **No single mode is both the tag and all the checks.** The commit mode describes the tag, but loses nine checks,
  SAST and Branch-Protection among them.
- **Combining two runs is ruled out.** The `--repo` checks plus the commit-mode file checks would give an overall score
  that Scorecard did not report, and ADR-0005's `score` is "the overall score as Scorecard reports it".

## Decision

1. **The command-line tool, in every repository.** Each repository runs the Scorecard command-line tool, a pinned
   release verified against its published checksums, in the job of its release run that writes `metrics.json`. The
   action is not used, in public repositories either.
2. **In default mode, against the repository as it is during the run:**
   `scorecard --repo=github.com/<owner>/<repo> --format=json`, with `GITHUB_AUTH_TOKEN` set to the job's read-only
   `GITHUB_TOKEN`. Neither `--commit` nor `--local` is used. A tag is cut from `main` (ADR-0001 of `jan-ru/.github`),
   so during the release run `main` is normally the tagged commit, and the file checks describe it. When `main` has
   moved on, they describe `main` at that time, which is the same kind of statement the API checks already make.
3. **Mapped as ADR-0005 says:** `version` from `scorecard.version`, `score` from the overall score, and each check
   that was decided into `checks`, with every `-1` left out. An overall `-1`, or a run that fails, leaves `scorecard`
   out and does not fail the release: Scorecard is measured, not a gate (ADR-0001).
4. **The job's permissions** for the step are read-only: `contents`, `actions`, `checks`, `issues`,
   `pull-requests`, `statuses` and `security-events`, all `read`. Nothing is published to the Scorecard API.

## Alternatives ruled out

- **`--commit=<tag commit>`.** It describes exactly the tag, but loses nine checks, among them the ones ADR-0005 cares
  about most (SAST, Branch-Protection, Dependency-Update-Tool), and its overall score is over a different set of checks
  than any default-mode score.
- **Two runs merged into one result.** An overall score Scorecard never reported, which ADR-0005 rules out.
- **The action in public repositories, on a schedule on `main`.** It would need a second workflow and a result file
  outside the release's `metrics.json`, which the collector does not read (ADR-0002, ADR-0007).
- **Running Scorecard in the collector.** Already ruled out by ADR-0005: the collector's token is read-only on fewer
  scopes, and measuring stays in the repositories (ADR-0001).

## Consequences

- **The file checks can be a little later than the tag** when `main` moved between the tag and the run, for example
  when a release is re-run by hand days later. The run's time is `measured_at`, and the page shows it.
- **One tool and one way for every repository**, so results from the same Scorecard version are comparable check by
  check. The version still changes only when a repository bumps its pin, and the page marks that (ADR-0005).
- **The shared workflow cannot run it for its callers.** `jan-ru/.github`'s release workflow only checks and attaches
  the `metrics.json` the caller built. So each repository adds the step to its own metrics job: finance-tools in
  `release-assets.yml`, cap-tools and my-svelte-app in theirs.
- **Known results at the spike** (v5.7.0, not yet in any `metrics.json`):
  - finance-tools: `Token-Permissions` 0, `Pinned-Dependencies` 6, `SAST` 0, `Signed-Releases` 0.
  - my-svelte-app: `Security-Policy` 0, `SAST` 0, `Signed-Releases` 0.
  - Both: `Code-Review` 0, expected with one maintainer and marked not actionable on the page.
