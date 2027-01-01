# The collector: pull every repository's measurements into the history branch, daily

- **Date:** 2026-12-08
- **Status:** implemented. One collector, `scripts/collect.py`. Its faster I/O (first written as `collect_fast.py`)
  replaced the old one in #38, merged 2026-12-08; the Rust port and the shadow run were removed in the same PR, so
  there is no cutover left to make
- **Decision records:** [ADR-0002](../adr/0002-pull-metrics-do-not-push.md) (pull, do not push),
  [ADR-0003](../adr/0003-metrics-format-v1.md) and [ADR-0004](../adr/0004-artifact-and-packages.md) (what a valid file
  is), [ADR-0006](../adr/0006-markdown-report.md) (the report), [ADR-0007](../adr/0007-release-status.md),
  [ADR-0008](../adr/0008-current-advisories.md), [ADR-0010](../adr/0010-delivery-performance.md)
- **Code:** [`scripts/collect.py`](../../scripts/collect.py) (the run), with [`scripts/github.py`](../../scripts/github.py)
  (the GitHub client) and [`scripts/releases.py`](../../scripts/releases.py) (release status and delivery performance)
  beside it (#185), [`scripts/git_commits.py`](../../scripts/git_commits.py) (a release's commits from a checkout, #229), [`scripts/schedules.py`](../../scripts/schedules.py) (the
  scheduled jobs, #157), [`sources.toml`](../../sources.toml),
  [`.github/workflows/collect.yml`](../../.github/workflows/collect.yml) with its step
  [`scripts/collect_and_commit.sh`](../../scripts/collect_and_commit.sh); tests in
  [`scripts/test_collect.py`](../../scripts/test_collect.py), [`scripts/test_collect_io.py`](../../scripts/test_collect_io.py) and
  [`scripts/test_collect_and_commit.py`](../../scripts/test_collect_and_commit.py), and
  [`scripts/test_schedules.py`](../../scripts/test_schedules.py) and
  [`scripts/test_git_commits.py`](../../scripts/test_git_commits.py)
- **Related:** [repository report](repository-report.md) (runs this collection for one repository), [advisory checks](advisory-checks.md), [SBOM ingestion](sbom-ingestion.md),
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

**`sources.toml`**: one `[[source]]` per repository, plus the settings `report.py` reads. Every script reads it through
`scripts/sources.py` (#182), which refuses the file when a source has a key not in the table below (or one of the other
kind), a required key is missing, a value has the wrong type, or a setting is not one of
`release_overdue_days`, `advisory_grace_days`, `dora_window_days`, `fix_release_days` (whole days above 0). A misspelt
key is an error, not a setting that silently does nothing.

| Field | Kind | Meaning |
|---|---|---|
| `repo` | both | `owner/name` |
| `kind` | both | `release` or `artifact`; anything else stops the run before it starts (exit 2) |
| `id` | both | GitHub's id, above 0; in every source, one per repository |
| `default_branch` | both | its default branch; in every source, one per repository |
| `releases` | `release` | how many of the newest releases (pre-releases included) to read `metrics.json` from; 10 by default |
| `name`, `branch` | `artifact` | the newest unexpired workflow artifact called `name` from a run on `branch` |
| `probe` | both | optional, `true`: the repository runs a scheduled production probe, whose results `scripts/availability.py` reads from its `probe-*` artifacts ([availability](availability.md), #91) |
| `development_apart` | both | optional, `true`: the components that its SBOM marks as development dependencies are development tools, counted apart from the product ([advisory checks](advisory-checks.md), ADR-0049); left out, every component counts as product |
| `watch` | both | optional: workflow files (a name, or a path under `.github/workflows/`) without a schedule to show under Scheduled jobs (#176) |
| `not_applicable` | both | optional: a table of the figures that do not apply to the repository, each with its reason, which the [report app](report-app.md) reads; the figures are `tests`, `coverage`, `type_errors`, `lint_errors`, `secrets` and `scorecard`; a reason is public, says what kind of code there is, and holds no figure or detail of a private repository |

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
  `clock`), so tests run without a network. Two more, `since` and `commits`, serve a
  [repository's own report](repository-report.md); the daily run gives neither (*A collection for one repository* below).

## Outputs: the `history` branch

```
history/
  latest.json                                  newest measurement per repository and artifact
  run.json                                     when this run ran, how long, per source
  <owner>/<name>/<artifact>/<commit>.json      each valid metrics.json, never replaced
  <owner>/<name>/releases.json                 rewritten every run
  <owner>/<name>/deliveries.json               rewritten every run
  <owner>/<name>/advisories.json               rewritten every run; absent without any SBOM
  <owner>/<name>/components.json               rewritten every run; absent without any SBOM
  schedules.json                               schedules.py: the scheduled jobs, rewritten every run
  dependencies.json                            dependencies.py
  REPORT.md                                    report.py
  DEPENDENCIES.md                              third_party.py
```

## The daily run (`collect.yml`)

06:30 UTC and by hand; one run at a time (`concurrency: collect`), 20-minute timeout. It checks out `history` as a
worktree (creating it orphaned the first time), then runs `scripts/collect_and_commit.sh history`: `collect.py`, `schedules.py`,
`dependencies.py`, `index.py`, `report.py` and `third_party.py` in that order, each one's failure remembered
(`|| status=$?`) rather than stopping the step, so the later scripts still run and a failure fails the run only after
the commit and push of what was written ([third-party dependencies](third-party-dependencies.md); #145, #150). It keeps
the index from before `index.py` and `schedules.json` from before `schedules.py`, appends `REPORT.md` to the step summary, and commits as `github-actions[bot]`
(`collect: N new measurement(s)` or `report: refreshed`) and pushes; the bullets under *The daily step* below say each
with its test. `untested`: the rest of `collect.yml` is not run by the tests. A
missing `METRICS_READ_TOKEN` fails at once. As its last step it reports
what got worse ([what got worse](what-got-worse.md), ADR-0028), with `issues: write`.

Last run recorded (2026-12-08 08:03 UTC): 19.4 s in all; finance-tools' status stage, mostly OSV, the longest at
13.4 s.

## Errors

| What fails | Effect |
|---|---|
| An unknown `kind`, an unknown or misspelt key or setting, a missing key or a wrong value in `sources.toml` | nothing runs, exit 2; every problem is named |
| A source cannot be fetched | listed under "Could not fetch"; the others are stored; exit 1 |
| A file is not JSON, fails the schema, names another repo or repeats a package name | listed under "Invalid", not stored; exit 1 |
| The schema check itself fails | every file of the run counts as invalid |
| Releases cannot be listed | that source's `releases.json`, `deliveries.json` and `advisories.json` keep their old contents, and so does that `components.json`; exit 1 |
| A compare fails | that `deliveries.json` stays; exit 1 |
| GitHub or OSV fails for advisories | that `advisories.json` and `components.json` stay; exit 1 |
| The tree of a release fails | an error `<repo>: components of <tag>: ...`; that release has no entry in `components.json`; exit 1 |
| The previous `components.json` cannot be read, or has a mistyped totals row | an error; its totals start again; exit 1 |
| One SBOM is unreadable | an `error` entry for that release only; exit 1 |

The [front door](front-door.md) reads `releases.json` too, so a change to its shape must keep that page working.

## Behaviour

Each statement cites the tests that prove it (ADR-0016). They run with no network:
`python3 -m unittest discover -s scripts` in `validate.yml`. Advisories are in [advisory checks](advisory-checks.md),
SBOMs in [SBOM ingestion](sbom-ingestion.md).

### Fetch, validate and store

- A valid file is stored under its repository, artifact and commit; one that names no artifact under `_repository`.
  `scripts/test_collect.py::Collect::test_stores_a_valid_file_by_repo_artifact_and_commit`
  `scripts/test_collect.py::Collect::test_a_named_artifact_gets_its_own_directory`
- A commit already stored is never replaced.
  `scripts/test_collect.py::Collect::test_a_commit_already_stored_is_not_replaced`
- A file that is not JSON, fails the schema, names another repository or repeats a package name is reported, not
  stored.
  `scripts/test_collect.py::Collect::test_not_json_is_reported`
  `scripts/test_collect.py::Collect::test_schema_failure_is_reported_not_stored`
  `scripts/test_collect.py::Collect::test_a_file_naming_another_repo_is_rejected`
  `scripts/test_collect.py::Collect::test_duplicate_package_names_are_rejected`
- All files of a run go to one schema process, which says which files fail; a check that fails without naming a file
  fails every file.
  `scripts/test_collect_io.py::SchemaBatch::test_one_process_says_which_files_fail`
  `scripts/test_collect_io.py::SchemaBatch::test_a_check_that_fails_without_naming_a_file_fails_every_file`
- The real schema accepts `examples/valid/` and rejects a file from `examples/invalid/`.
  `scripts/test_collect.py::RealSchema::test_valid_examples_pass_and_an_invalid_one_fails`
- A source that fails does not stop the others; one that has published nothing yet is not a failure.
  `scripts/test_collect.py::Collect::test_a_source_that_fails_does_not_stop_the_others`
  `scripts/test_collect.py::Collect::test_nothing_published_is_not_a_failure`
- `latest.json` holds one entry per repository and artifact, the newest by `measured_at` compared as instants.
  `scripts/test_collect.py::Collect::test_latest_compares_instants_not_strings`
  `scripts/test_collect.py::Collect::test_latest_has_one_entry_per_repo_and_artifact`
- An `artifact` source takes `metrics.json` from the newest unexpired artifact from its branch; none yet is empty, a
  zip without the file is an error. A `release` source takes only `metrics.json` assets.
  `scripts/test_collect.py::Fetchers::test_artifact_takes_the_newest_unexpired_one_from_the_branch`
  `scripts/test_collect.py::Fetchers::test_no_artifact_yet_is_empty`
  `scripts/test_collect.py::Fetchers::test_artifact_without_metrics_json_is_an_error`
  `scripts/test_collect.py::Fetchers::test_releases_take_only_metrics_json_assets`

### Release status (`releases.json`, ADR-0007)

- A release counts for the artifact of the stored file at its tag; for a moved tag the newest stored file decides, by
  instant; a file that names no artifact counts for the repository.
  `scripts/test_collect.py::Releases::test_a_release_counts_for_the_artifact_of_the_stored_file_at_its_tag`
  `scripts/test_collect.py::Releases::test_for_a_moved_tag_the_newest_stored_file_decides_by_instant`
  `scripts/test_collect.py::Releases::test_a_file_at_the_tag_that_names_no_artifact_counts_for_the_repository_by_its_commits`
- The newest release per artifact is taken by instant, and drafts are skipped; before any stored file, the newest
  release is the single repository entry.
  `scripts/test_collect.py::Releases::test_the_newest_release_per_key_by_instant_and_drafts_are_skipped`
  `scripts/test_collect.py::Releases::test_before_any_file_the_newest_release_is_the_single_repository_entry`
- The split point is the oldest release with a stored file, compared as instants, a tie counting as after; releases
  after it without a file are `missing_metrics`, newest first, and those before it are ignored.
  `scripts/test_collect.py::Releases::test_the_split_point_is_compared_as_instants_and_a_tie_counts_as_after`
  `scripts/test_collect.py::Releases::test_the_split_point_is_the_oldest_release_with_a_file_and_edu_before_or_after_finance`
  `scripts/test_collect.py::Releases::test_a_release_without_a_file_after_the_first_one_is_listed_as_missing_metrics_newest_first`
  `scripts/test_collect.py::Releases::test_a_release_without_a_file_before_the_first_one_with_a_file_is_ignored`
  `scripts/test_collect.py::Releases::test_missing_releases_are_sorted_newest_first_by_instant_whatever_order_and_offsets_the_api_gives`
- Releases are read across all pages; a missing release never costs a compare.
  `scripts/test_collect.py::Releases::test_the_releases_are_paged_so_an_artifact_is_not_lost_past_the_first_page`
  `scripts/test_collect.py::Releases::test_a_missing_release_never_costs_a_compare`
- Commits since a release count only those touching the artifact's package paths, once each; a package that is no
  path, or a compare that lists fewer commits than `ahead_by`, counts every commit and says so.
  `scripts/test_collect.py::Releases::test_only_commits_touching_a_package_path_count_and_a_commit_counts_once`
  `scripts/test_collect.py::Releases::test_a_package_that_is_no_path_falls_back_to_every_commit_and_says_which`
  `scripts/test_collect.py::Releases::test_a_compare_that_lists_fewer_commits_than_ahead_by_counts_every_commit`
  `scripts/test_collect.py::Releases::test_another_api_error_is_an_error_and_not_a_fallback`
- A repository count is one compare call; every unreleased commit is read across compare pages; a compare that never
  lists anything ends.
  `scripts/test_collect.py::Releases::test_a_repository_count_is_one_compare_call_however_many_commits`
  `scripts/test_collect.py::Releases::test_every_unreleased_commit_is_read_across_compare_pages`
  `scripts/test_collect.py::Releases::test_a_compare_that_never_lists_anything_ends`
- Tags, branches and package paths are quoted in URLs; a commit's files are fetched once per source.
  `scripts/test_collect.py::Releases::test_a_tag_and_branch_are_quoted_in_the_compare_url`
  `scripts/test_collect.py::Releases::test_a_package_path_and_the_branch_are_quoted_when_checked`
  `scripts/test_collect.py::Releases::test_a_commits_files_are_fetched_once_per_source_for_two_artifacts_at_one_tag`
- A source whose releases cannot be read keeps its old file, and the others are written.
  `scripts/test_collect.py::Releases::test_a_source_whose_releases_cannot_be_read_keeps_its_old_file_and_the_others_are_written`
- No release is an empty list with the branch and the time checked; `releases.json` is not a measurement.
  `scripts/test_collect.py::Releases::test_no_release_is_an_empty_list_with_the_branch_and_the_time_checked`
  `scripts/test_collect.py::Releases::test_releases_json_is_not_a_measurement`

### Deliveries (`deliveries.json`, ADR-0010)

- Lead time runs from each commit's committer date to the release; each artifact compares with its own previous
  release and counts its packages' commits.
  `scripts/test_collect.py::Deliveries::test_lead_time_runs_from_each_commits_committer_date_to_the_release`
  `scripts/test_collect.py::Deliveries::test_each_artifact_compares_with_its_own_previous_release_and_counts_its_packages`
  `scripts/test_collect.py::Deliveries::test_a_package_that_is_no_path_counts_every_commit`
- Releases before the first with a stored file, and those without one, are not counted.
  `scripts/test_collect.py::Deliveries::test_releases_before_the_first_with_a_file_and_without_one_are_not_counted`
- A stored entry with the same previous release is reused and costs no compare; one whose previous release changed is
  recomputed.
  `scripts/test_collect.py::Deliveries::test_a_stored_entry_is_reused_and_costs_no_compare`
  `scripts/test_collect.py::Deliveries::test_an_entry_is_recomputed_when_its_previous_release_changed`
- A compare is read to its last page, and one that lists fewer commits than `ahead_by` counts every commit.
  `scripts/test_collect.py::Deliveries::test_a_compare_over_several_pages_is_read_to_the_end`
  `scripts/test_collect.py::Deliveries::test_a_compare_that_lists_fewer_commits_than_ahead_by_counts_every_commit`
- A path lookup is shared with the release status.
  `scripts/test_collect.py::Deliveries::test_a_path_lookup_is_shared_with_the_release_status`
- When a compare fails, the old file stays and the run fails.
  `scripts/test_collect.py::Deliveries::test_when_a_compare_fails_the_old_file_stays_and_the_run_fails`

### A collection for one repository (`since` and `commits`, #229)

A repository's own report starts from an empty directory and has a checkout. `since` chooses its releases by time, and
`commits` reads their commits from git. Without them the collection is the daily one.

- With `since` the releases are chosen by publication, newest first: every one from then on; for each kind of tag (the text
  before its first digit, such as `edu-`) the newest one before that and the newest one before that with a `metrics.json`;
  and never fewer than the newest ten. So an artifact last released long ago is still found, unless it shares its
  kind of tag with another: a release's list of files does not name its artifact. Drafts are left out. The source's own
  `releases` is not used.
  `scripts/test_collect.py::Window::test_every_release_since_then_newest_first_by_instant_of_publication`
  `scripts/test_collect.py::Window::test_a_release_published_exactly_then_is_in_the_window`
  `scripts/test_collect.py::Window::test_each_kind_of_tag_keeps_its_newest_release_before_the_window`
  `scripts/test_collect.py::Window::test_a_kind_also_keeps_its_newest_release_before_the_window_that_has_a_metrics_json`
  `scripts/test_collect.py::Window::test_a_tag_without_a_digit_is_its_own_kind`
  `scripts/test_collect.py::Window::test_never_fewer_than_the_newest_floor`
  `scripts/test_collect.py::Window::test_a_draft_is_never_in_the_window`
  `scripts/test_collect.py::WindowCollection::test_all_the_releases_of_the_window_are_fetched`
  `scripts/test_collect.py::WindowCollection::test_an_artifact_released_long_ago_is_still_in_the_status`
  `scripts/test_collect.py::WindowCollection::test_an_artifact_whose_newest_release_published_no_file_is_still_in_the_status`
- With `since` a release's list of files says whether it published a `metrics.json` or an SBOM, as not every release was
  fetched. One with a `metrics.json` that was not fetched is neither missing one nor the repository's single entry.
  `scripts/test_collect.py::WindowCollection::test_a_release_with_the_file_that_was_not_fetched_is_not_flagged_and_one_without_it_is`
  `scripts/test_collect.py::WindowCollection::test_a_release_without_the_file_newer_than_one_with_it_that_was_not_fetched_is_flagged`
  `scripts/test_collect.py::WindowCollection::test_with_the_file_published_but_nothing_fetched_no_release_is_the_repository_entry`
  `scripts/test_collect.py::WindowCollection::test_where_no_release_has_the_file_the_newest_is_the_repository_entry`
  `scripts/test_collect.py::WindowCollection::test_an_unfetched_release_with_a_metrics_json_and_no_sbom_is_missing_one`
- For an `artifact` source, whose measurements belong to no release, the newest release is the repository's single entry
  whatever files it has.
  `scripts/test_collect.py::WindowCollection::test_an_artifact_source_s_newest_release_is_the_repository_entry_whatever_files_it_has`
- With `since` a `metrics.json` that cannot be downloaded costs no other; in the daily collection it costs its source. Such a
  release, one whose file is invalid and one whose file is about another ref are `lost`: their artifact is unknown. Each says
  whether it may be the latest, when no newer one of its kind of tag was told apart.
  `scripts/test_collect.py::WindowCollection::test_a_file_that_cannot_be_downloaded_costs_only_itself_and_the_daily_collection_all`
  `scripts/test_collect.py::WindowCollection::test_a_lost_file_may_be_the_latest_when_no_newer_one_of_its_kind_of_tag_was_read`
  `scripts/test_collect.py::WindowCollection::test_an_invalid_file_is_lost_as_one_that_cannot_be_downloaded`
  `scripts/test_collect.py::WindowCollection::test_a_file_about_another_ref_than_its_release_s_is_lost_for_the_release`
- With `since` an `artifact` source whose artifacts from its branch have all expired is an error, as nothing published
  would be untrue. Without it that is nothing published yet: the daily collection still has the measurement stored.
  `scripts/test_collect.py::Fetchers::test_with_since_only_expired_artifacts_from_the_branch_are_a_failure_and_without_it_nothing_published`
- Without `since` the first releases of the listing are read, as many as the source's `releases` says (ten when it says
  nothing), and judged by the files that were fetched.
  `scripts/test_collect.py::WindowCollection::test_without_since_the_fetched_files_are_those_of_the_first_ten_listed`
  `scripts/test_collect.py::WindowCollection::test_without_since_a_release_is_judged_by_the_fetched_files_as_before`
- `commits` is made once per branch and asked instead of the API; without it the API is asked.
  `scripts/test_collect.py::CommitsOfARepository::test_the_callers_is_made_once_per_branch_and_asked_instead_of_the_api`
  `scripts/test_collect.py::CommitsOfARepository::test_without_one_the_api_is_asked_as_before_in_the_same_order`
- `GitCommits` gives the same commits, dates and deliveries as the API does for the same history.
  `scripts/test_git_commits.py::Checkout::test_released_equals_what_the_api_gives_for_the_same_commits`
  `scripts/test_git_commits.py::Checkout::test_both_implementations_give_the_same_deliveries`
- It reads the remote default branch. A merge counts once, with the files that differ from its first parent, and a renamed
  file counts for its new path.
  `scripts/test_git_commits.py::Checkout::test_the_unreleased_commits_are_those_on_the_remote_branch_after_the_tag`
  `scripts/test_git_commits.py::Checkout::test_a_merge_commit_is_counted_once_with_the_files_that_differ_from_its_first_parent`
  `scripts/test_git_commits.py::Checkout::test_a_file_renamed_inside_a_package_counts_for_its_new_path`
- For deliveries it looks a package up at the release's own tag, so one that moved since still counts; the API looks on the
  default branch, as a lookup per release would cost more requests. The commits since the latest release always use the
  default branch.
  `scripts/test_git_commits.py::Checkout::test_a_package_that_moved_after_the_release_is_found_at_the_tag_and_not_on_the_branch`
  `scripts/test_collect.py::CommitsOfARepository::test_the_callers_is_made_once_per_branch_and_asked_instead_of_the_api`
  `scripts/test_collect.py::CommitsOfARepository::test_without_one_the_api_is_asked_as_before_in_the_same_order`
- A tag or branch that does not exist is an error, a tag that looks like an option is only a name, and file names are read as
  they are.
  `scripts/test_git_commits.py::Checkout::test_a_tag_or_branch_that_does_not_exist_raises`
  `scripts/test_git_commits.py::Checkout::test_a_tag_that_looks_like_an_option_is_only_a_name`
  `scripts/test_git_commits.py::Checkout::test_file_names_are_read_as_they_are`

### Scheduled jobs (`schedules.json`, `scripts/schedules.py`, #157, #163, #176)

Every scheduled GitHub Actions workflow and every Dependabot entry of each repository in `sources.toml`, read from what
the repository declares (ADR-0001), not from a list kept here; and the workflows without a schedule that its source
lists under `watch`, the one list kept here, as such a workflow declares no cadence to read. Per repository: `checked_at`, `jobs` and, when it could not be read, `error`.
Per job: `workflow` and `path`, `schedule` (its cron lines, or a Dependabot entry's interval), `cadence` (in words, or null), `interval_hours` (the
longest gap the schedule allows, or null), `last_run` (`at`, `conclusion`, `url`; null when it never ran),
`last_success` (`at`, `url`, or null), `state` and `kind` (#183: `schedule`, `dependabot` or `watched`). The repository's workflows are listed through the Actions API; each
file under `.github/workflows/` is read at the default branch for its `cron:` lines; for one that has them, the latest
completed scheduled run and the latest successful one are asked for. No YAML parser: `cron:` is a key only under
`on.schedule`.

- The cron lines are read quoted either way or not, with or without a comment; a workflow without a schedule has none.
  `scripts/test_schedules.py::Cron::test_cron_lines_are_read_from_the_workflow_text_quoted_or_not_with_or_without_a_comment`
  `scripts/test_schedules.py::Cron::test_a_workflow_without_a_schedule_has_no_cron_lines`
- The cadence reads in plain words for the schedules in use (every N minutes, hourly, daily, weekly or on named days,
  monthly), in UTC; another schedule has none.
  `scripts/test_schedules.py::Cron::test_the_cadence_reads_in_plain_words`
  `scripts/test_schedules.py::Cron::test_a_schedule_with_no_short_description_has_no_cadence`
- The interval is the longest gap between two consecutive runs over five years, all of a workflow's cron lines
  together, so a weekday job is not late on a Monday; with day of month and day of week both restricted, a day
  matching either fires, as in cron. A line that cannot be read (names, `@daily`, a value out of range) or that never
  fires has no interval and no cadence, and is kept as written.
  `scripts/test_schedules.py::Cron::test_the_interval_is_the_longest_gap_between_two_runs`
  `scripts/test_schedules.py::Cron::test_day_of_month_and_day_of_week_both_restricted_fire_on_either`
  `scripts/test_schedules.py::Cron::test_a_line_that_cannot_be_read_has_no_interval_or_cadence`
  `scripts/test_schedules.py::Fetch::test_a_schedule_that_cannot_be_read_is_kept_as_written_without_cadence_or_interval`
- The state is `disabled` when GitHub does not run the workflow; else `late` when the last scheduled run (or, if it
  never ran, the time the workflow was added) is more than twice the interval ago; else `failing` when the latest
  completed scheduled run failed, timed out or could not start (cancelled is not failing); else `ok`. Without an
  interval only the latest run counts.
  `scripts/test_schedules.py::State::test_a_run_within_twice_the_interval_that_succeeded_is_ok`
  `scripts/test_schedules.py::State::test_no_run_within_twice_the_interval_is_late`
  `scripts/test_schedules.py::State::test_a_workflow_that_never_ran_is_late_only_twice_the_interval_after_it_was_added`
  `scripts/test_schedules.py::State::test_the_latest_run_that_failed_is_failing`
  `scripts/test_schedules.py::State::test_late_comes_before_failing`
  `scripts/test_schedules.py::State::test_a_disabled_workflow_is_disabled`
  `scripts/test_schedules.py::State::test_without_an_interval_only_the_latest_run_counts`
- Only workflows with a schedule are listed, with their last completed run (one in progress is not it) and last
  success; workflows without a file (`dynamic/...`: Dependabot, CodeQL, Pages) have no file to read (Dependabot's
  entries are below), and one whose file is gone is left out. A repository without scheduled workflows has no jobs.
  `scripts/test_schedules.py::Fetch::test_only_workflows_with_a_schedule_are_listed_with_their_runs_and_state`
  `scripts/test_schedules.py::Fetch::test_a_repository_without_scheduled_workflows_has_no_jobs`
  `scripts/test_schedules.py::Fetch::test_a_workflow_whose_file_is_gone_is_left_out`
  `scripts/test_schedules.py::Fetch::test_a_job_that_never_ran_has_no_runs_and_is_measured_from_when_it_was_added`
- Each entry of `.github/dependabot.yml` (or `.yaml`) is a job after the workflows (#163), named `dependabot`, its
  ecosystem and first directory (`+N` for more), with the config as its `path`. No YAML parser: the entries'
  ecosystem, `directory` or `directories` (listed or in brackets) and schedule are read by indentation, quoted or not,
  with comments; the lists under `ignore:` and `groups:` are not directories. A repository without the file has none.
  `scripts/test_schedules.py::Dependabot::test_entries_are_read_with_their_directories_and_schedule_and_nothing_from_ignore_or_groups`
  `scripts/test_schedules.py::Dependabot::test_a_list_at_the_left_margin_and_a_directories_list_in_brackets_are_read`
  `scripts/test_schedules.py::Dependabot::test_a_repository_without_a_dependabot_config_has_no_dependabot_jobs_and_yaml_is_read_too`
- An entry's schedule is its `cronjob` (interval and cadence as for a workflow, in its `timezone`) or its interval:
  daily runs on weekdays, so its longest gap is 3 days; weekly 7 (on its `day` when one is set, else GitHub picks the
  day); monthly 31. Another interval has no interval or cadence, so only its latest run counts.
  `scripts/test_schedules.py::Dependabot::test_the_schedule_gives_the_interval_and_cadence`
- An entry's runs are the full update runs of the `dependabot-updates` workflow whose title names its ecosystem and
  the same directories (`/.` is `/`, in any order); a targeted run (`... for <dependencies> - Update`, a rebase,
  recreate or security update of one pull request) does not count. The state follows the rules above, with the
  workflow's own state for `disabled`, and an entry that never ran measured from the config's last commit.
  `scripts/test_schedules.py::Dependabot::test_a_full_run_title_names_its_ecosystem_and_directories_and_a_targeted_one_names_none`
  `scripts/test_schedules.py::Dependabot::test_each_entry_is_a_job_with_its_latest_full_run_and_targeted_runs_do_not_count`
  `scripts/test_schedules.py::Dependabot::test_an_entry_that_never_ran_is_measured_from_the_last_change_of_the_config`
  `scripts/test_schedules.py::Dependabot::test_a_disabled_dependabot_workflow_makes_its_entries_disabled`
- Dependabot's completed runs are read 100 at a time, newest first, until each entry has its latest run and its
  latest success, or after 10 pages; what is not found by then is null.
  `scripts/test_schedules.py::Dependabot::test_runs_are_read_a_page_at_a_time_until_each_entry_has_its_latest_run_and_success`
  `scripts/test_schedules.py::Dependabot::test_reading_runs_stops_at_the_cap_and_what_was_not_found_is_none`
- When not one of Dependabot's 5 newest runs has a title in the form a run is matched by (`<ecosystem> in
  <directories> - Update #N`, with or without `for`) for an ecosystem of the configuration, every Dependabot entry of
  the repository is `unrecognised` (#184), not never run and later late. The newest decide, so older runs with the
  old form do not hide a change; one recognised title among them is enough; no runs at all is not unrecognised. A
  change to the directories part alone is not caught.
  `scripts/test_schedules.py::Dependabot::test_runs_whose_titles_are_all_unrecognised_make_every_entry_unrecognised_not_never_run`
  `scripts/test_schedules.py::Dependabot::test_the_newest_runs_decide_so_old_titles_further_back_do_not_hide_a_change`
  `scripts/test_schedules.py::Dependabot::test_a_title_of_the_right_form_for_an_ecosystem_not_configured_is_unrecognised`
  `scripts/test_schedules.py::Dependabot::test_no_runs_at_all_is_not_unrecognised`
- Every job says its `kind` (#183): `schedule`, `dependabot` or `watched`, and all three have one shape, built by
  `Job` in `scripts/jobs.py`; the `watched` flag of #176 is gone. A job written before `kind` (its `watched` flag, or a
  `dependabot.yml` path) still reads as its kind.
  `scripts/test_schedules.py::Watch::test_every_job_names_its_kind_and_none_carries_the_old_watched_flag`
  `scripts/test_jobs.py::Kind::test_a_job_names_its_kind`
  `scripts/test_jobs.py::Kind::test_a_job_from_before_kind_reads_its_kind_from_what_it_had`
  `scripts/test_jobs.py::Kind::test_a_job_becomes_the_dict_schedules_json_holds`
- A workflow listed under its source's `watch` (#176) is a job after the scheduled workflows, of kind `watched`, with
  the events under its `on:` (a name, a list or a mapping, `"on"` or `true` as the key) as its schedule. Its last run
  is the newest of its latest failed, timed-out and successful runs, on any branch and for any event, so the skipped
  and cancelled runs that a pull-request workflow mostly has do not hide a failure; it has no interval, so it is never
  late. One GitHub does not list, or whose file is gone, is `missing`. One that also has a schedule is listed once, as
  scheduled. `main` reads the lists from `sources.toml`.
  `scripts/test_schedules.py::Watch::test_triggers_are_read_from_the_on_key_in_each_form`
  `scripts/test_schedules.py::Watch::test_a_watched_workflow_is_a_job_with_its_triggers_and_its_latest_run_skipped_ones_left_out`
  `scripts/test_schedules.py::Watch::test_a_watched_workflow_is_never_late_and_one_that_only_skipped_is_ok_without_a_run`
  `scripts/test_schedules.py::Watch::test_a_watched_workflow_that_is_not_there_is_missing`
  `scripts/test_schedules.py::Watch::test_a_watched_workflow_that_has_a_schedule_is_listed_once_as_scheduled`
  `scripts/test_schedules.py::Collect::test_the_watched_workflows_of_each_source_come_from_sources_toml`
- Each repository is checked once, in the order of `sources.toml`.
  `scripts/test_schedules.py::Collect::test_each_repository_is_checked_once_in_the_order_of_the_sources`
- A repository that cannot be read keeps its jobs and `checked_at` from the run before, with the error; one never read
  has no jobs. `main` writes `schedules.json` and then exits 1 when any repository could not be read, else 0.
  `scripts/test_schedules.py::Collect::test_a_repository_that_cannot_be_read_keeps_its_jobs_from_the_run_before_and_says_why`
  `scripts/test_schedules.py::Collect::test_a_repository_never_read_has_no_jobs_and_the_error`
  `scripts/test_schedules.py::Collect::test_main_writes_schedules_json_and_fails_when_a_repository_could_not_be_read`

### The run

- Each source is timed in both phases, even when it fails; its `metrics` time is its fetch and its share of the
  schema check and storing.
  `scripts/test_collect.py::RunTiming::test_each_source_is_timed_in_both_phases_even_when_it_fails`
  `scripts/test_collect.py::RunTiming::test_a_sources_metrics_time_is_its_fetch_and_its_share_of_the_schema_check_and_storing`
- `run.json` has the start, finish, duration, sources and, in Actions, the run's link; a local run has none.
  `scripts/test_collect.py::RunTiming::test_the_run_record_has_start_finish_duration_sources_and_the_run_link`
  `scripts/test_collect.py::RunTiming::test_a_local_run_has_no_link`
- The summary lists each release status, and a source without a release as such.
  `scripts/test_collect.py::Releases::test_the_summary_lists_each_release_status`
  `scripts/test_collect.py::Releases::test_a_source_without_a_release_is_summarised_as_such`
- A whole run over a fake GitHub on localhost, through the real client, stores, checks and times each source; a source
  that cannot be listed fails both stages and no other.
  `scripts/test_collect_io.py::Run::test_a_run_over_a_fake_github_stores_checks_and_times_each_source`
  `scripts/test_collect_io.py::Run::test_a_source_that_cannot_be_listed_fails_both_stages_and_not_the_others`

### The daily step (`scripts/collect_and_commit.sh`)

- `collect.yml`'s *Collect and commit* step runs `scripts/collect_and_commit.sh` on the history worktree.
  `scripts/test_collect.py::DailyRun::test_the_collect_step_runs_collect_and_commit_on_the_history_worktree`
- It runs `collect.py`, `schedules.py`, `dependencies.py`, `index.py`, `report.py` and `third_party.py` in that order, commits and
  pushes, and exits 0 when none failed.
  `scripts/test_collect_and_commit.py::CollectAndCommit::test_the_scripts_run_in_order_and_a_clean_run_exits_0`
- A failing script does not stop the later ones: the run is committed and pushed, and only then fails with that status.
  `scripts/test_collect_and_commit.py::CollectAndCommit::test_a_failing_script_still_has_the_run_committed_and_pushed_and_then_fails_it`
- When several fail, the run fails with the last failing status.
  `scripts/test_collect_and_commit.py::CollectAndCommit::test_the_last_failing_status_is_the_run_s`
- The index from before `index.py` is kept as `$RUNNER_TEMP/previous-index.json` for the what-got-worse step; without
  one there is nothing to keep.
  `scripts/test_collect_and_commit.py::CollectAndCommit::test_the_index_from_before_index_py_is_kept_for_the_comparison`
  `scripts/test_collect_and_commit.py::CollectAndCommit::test_without_an_index_before_there_is_nothing_to_keep`
- So is `schedules.json` from before `schedules.py`, as `$RUNNER_TEMP/previous-schedules.json` (#157).
  `scripts/test_collect_and_commit.py::CollectAndCommit::test_the_schedules_from_before_schedules_py_are_kept_for_the_comparison`
  `scripts/test_collect_and_commit.py::CollectAndCommit::test_without_schedules_before_there_are_none_to_keep`
- `REPORT.md` is appended to the step summary only when it was written.
  `scripts/test_collect_and_commit.py::CollectAndCommit::test_the_report_is_appended_to_the_step_summary_only_when_it_was_written`
- A run that added no measurement is committed as `report: refreshed`; one that changed nothing commits nothing.
  `scripts/test_collect_and_commit.py::CollectAndCommit::test_a_run_that_wrote_no_measurement_is_committed_as_report_refreshed`
  `scripts/test_collect_and_commit.py::CollectAndCommit::test_a_run_that_changed_nothing_commits_nothing`

### I/O

- The client reuses one connection and carries the token; a 404 reads as not found and names the endpoint; a download
  follows the redirect without the token.
  `scripts/test_collect_io.py::Client::test_answers_reuse_one_connection_and_carry_the_token`
  `scripts/test_collect_io.py::Client::test_a_404_reads_as_not_found_and_names_the_endpoint`
  `scripts/test_collect_io.py::Client::test_a_download_follows_the_redirect_without_the_token`
- An error from `gh` carries its stderr into the report and still reads as not found; the endpoint is named in the
  errors of the metrics fetch and the release step.
  `scripts/test_collect.py::Releases::test_an_error_from_gh_carries_its_stderr_into_the_report`
  `scripts/test_collect.py::Releases::test_gh_raises_an_error_that_shows_stderr_and_still_reads_as_not_found`
  `scripts/test_collect.py::Releases::test_the_endpoint_is_named_in_the_errors_of_the_metrics_fetch_and_of_the_release_step`
  `scripts/test_collect.py::Releases::test_the_release_step_error_names_its_own_endpoint`
- An unknown `kind` in `sources.toml` stops the run before it starts (exit 2).
  `scripts/test_collect.py::Main::test_an_unknown_kind_stops_the_run_before_it_starts`
- A misspelt key in `sources.toml` stops the run before it starts (exit 2), naming the key and its repository.
  `scripts/test_collect.py::Main::test_a_misspelt_key_stops_the_run_before_it_starts_and_names_it`
- `sources.toml` is read and checked in one place, `scripts/sources.py`: unknown keys and settings, keys of the other
  kind, missing keys and wrong types are refused, every problem named at once; one repository may still be several
  sources; the repository's own file passes.
  `scripts/test_sources.py::Check::test_an_unknown_key_of_a_source_is_named_with_its_repository`
  `scripts/test_sources.py::Check::test_a_key_of_the_other_kind_is_refused`
  `scripts/test_sources.py::Check::test_an_unknown_setting_is_named`
  `scripts/test_sources.py::Check::test_required_keys_must_be_there`
  `scripts/test_sources.py::Check::test_values_have_their_type`
  `scripts/test_sources.py::Check::test_one_repository_may_be_several_sources`
  `scripts/test_sources.py::Check::test_every_problem_is_reported_at_once_in_the_error_text`
  `scripts/test_sources.py::Load::test_the_repository_s_own_sources_toml_is_valid`
- Every source of the repository's own file has an `id` and a `default_branch`.
  `scripts/test_sources.py::Load::test_the_repository_s_own_sources_all_have_an_id_and_a_default_branch`
- An `id` is a whole number above 0 and a `default_branch` is text that is not empty.
  `scripts/test_sources.py::Check::test_an_id_is_a_whole_number_above_0_and_a_default_branch_is_text`
- Two sources of one repository give the same `id` and `default_branch`, and two repositories never share an `id`.
  `scripts/test_sources.py::Check::test_two_sources_of_one_repository_agree_and_two_repositories_never_share_an_id`
  `scripts/test_sources.py::Check::test_sources_are_compared_when_something_else_is_wrong_too`
- `not_applicable` is a table that is not empty; a figure it does not know, and a reason that is not text or is blank,
  are refused.
  `scripts/test_sources.py::Check::test_not_applicable_names_known_figures_each_with_a_reason`
- Two sources of one repository give the same `not_applicable`; one that has it and one that does not differ.
  `scripts/test_sources.py::Check::test_two_sources_of_one_repository_agree_on_what_does_not_apply`
- A source may say `development_apart = true`; a value that is not true or false is refused.
  `scripts/test_sources.py::Check::test_a_source_may_count_its_development_tools_apart`
  `scripts/test_sources.py::Check::test_values_have_their_type`
- Timestamps are read by one `instant()` (`scripts/timestamps.py`): `Z` or an offset becomes UTC; one without an
  offset is taken as UTC.
  `scripts/test_sources.py::Instant::test_a_timestamp_reads_in_utc_whatever_its_offset`
  `scripts/test_sources.py::Instant::test_a_timestamp_without_an_offset_is_taken_as_utc`

## Out of scope

- Scheduled jobs outside GitHub Actions (the Hetzner backup, Coolify, Cloudflare cron triggers): infra would declare
  them for the collector to read, a contract that needs its own issue and ADR (#164). A workflow started by an event
  that is not listed under `watch`, and Dependabot's targeted runs, are not covered; nor is a lateness rule for a
  watched workflow.

- Pushing from the repositories, or webhooks (ADR-0002).
- Storing SBOMs or release assets other than `metrics.json`.
- Retries beyond reopening a closed connection once; the next daily run is the retry.
- Any second implementation. The Rust port and its parity harness are in #38's history if wanted again.
