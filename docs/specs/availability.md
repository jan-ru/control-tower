# Production availability: the probe's daily results in the weekly view

- **Date:** 2026-12-21
- **Status:** implemented (#91)
- **Decision records:** none of its own. The target it measures is the Service Level Policy's **Available** (§5); the
  probe is my-svelte-app's ADR-018; the pull model is [ADR-0002](../adr/0002-pull-metrics-do-not-push.md)
- **Code:** [`scripts/availability.py`](../../scripts/availability.py) (the collection),
  [`scripts/report_availability.py`](../../scripts/report_availability.py) (the section and its flag); tests in
  [`scripts/test_availability.py`](../../scripts/test_availability.py) and
  [`scripts/test_report.py`](../../scripts/test_report.py)
- **Related:** [collector](collector.md) (the run it is part of, and `sources.toml`), [report](report.md),
  [repository report](repository-report.md) (reads the results of the last 35 days, from an empty directory)

## Goal

Show, in the weekly view, whether each web application that probes its production was up: the last result, the days
that failed this calendar month against the two the policy allows, and how much of the last 30 days passed.

## Decisions

- **Read the probe's artifacts, not the release summary.** A release sums the probe over the release interval, which
  varies and cannot count days. The probe uploads one `probe-<run>-<attempt>` artifact per run, kept 90 days; the
  collector reads those, with the token it already has (Actions: read).
- **A source opts in** with `probe = true` in `sources.toml`. A repository joins by saying so; today only
  my-svelte-app (its `probe.yml`). The other web applications run no probe: a known shortfall, recorded in the Service
  Level Policy (§6), not a zero here.
- **Keep what was read.** GitHub drops artifacts at 90 days and a month can be older than that by the review, so every
  run is kept in `<owner>/<name>/probe.json` on the history branch, added to and never rewritten.
- **A day's result is its newest run (UTC date).** A re-run after a fix restores the day. A day without a run, as when
  GitHub drops a scheduled run, has no result: neither passed nor failed, and the section says how many days have one.
- **A failed day is a run whose outcome is `incident`:** a page that ended down or slow after the probe's retries.
- **A flag only when the allowance is exceeded** (more than 2 failed days in the calendar month): below that the
  section shows the days and nothing is raised.
- **Standard library only, Python 3.14+.**

## Usage

```sh
python3 scripts/availability.py [HISTORY]   # reads sources.toml; writes HISTORY/<owner>/<name>/probe.json
```

The [front door](front-door.md) reads `probe.json` too, so a change to its shape must keep that page working.

## Behaviour

- A probe artifact becomes a run with its artifact name, start time, outcome and each page's outcome and time; a file
  that is not a result this reads (another schema, an unknown outcome, no pages, a bad time) is none.
  `scripts/test_availability.py::Parse::test_a_result_is_reduced_to_when_it_started_its_outcome_and_each_page`
  `scripts/test_availability.py::Parse::test_a_file_this_does_not_read_is_none`
- Each unexpired `probe-*` artifact not stored yet is downloaded and added, in time order; other artifacts are ignored,
  and listing stops at the first page whose probe artifacts are all stored.
  `scripts/test_availability.py::Collect::test_each_probe_artifact_becomes_a_run_in_time_order_and_other_artifacts_are_ignored`
  `scripts/test_availability.py::Collect::test_listing_pages_until_a_page_holds_only_artifacts_already_stored`
- With `since`, an artifact created before then is not downloaded, and listing stops at the first page that holds one, of
  any name. A repository's own report uses it; the daily collection does not, and reads what it has not stored yet.
  `scripts/test_availability.py::Collect::test_an_artifact_created_before_since_is_not_downloaded`
  `scripts/test_availability.py::Collect::test_listing_stops_at_a_page_that_holds_any_artifact_created_before_since`
- A stored run is kept as it was and not downloaded again.
  `scripts/test_availability.py::Collect::test_a_stored_run_is_kept_and_not_downloaded_again`
- An artifact that is not a result is skipped, counted on stderr and never stored.
  `scripts/test_availability.py::Collect::test_an_artifact_that_is_not_a_result_is_skipped_and_counted_never_stored`
- A repository that cannot be read keeps its runs and records why; the others are still read, and the run exits 1.
  `scripts/test_availability.py::Collect::test_a_repository_that_cannot_be_read_keeps_its_runs_and_says_why`
- The repositories read are those whose source says `probe = true`, once each; my-svelte-app is one.
  `scripts/test_availability.py::Collect::test_the_repositories_are_those_whose_source_says_probe_true_once_each`
  `scripts/test_availability.py::Collect::test_the_repository_s_own_sources_toml_lists_my_svelte_app_as_probed`
  `scripts/test_sources.py::Check::test_a_source_may_say_it_probes`
  `scripts/test_sources.py::Check::test_values_have_their_type`
- The Production availability section shows, per repository, the last result (a failed one names its pages), the failed
  days of the calendar month against the allowance, the days passed of those with a result in the last 30 days, and the
  share of page checks that were up. A probe with no result yet is _not measured_, and without a probe there is no
  section.
  `scripts/test_report.py::Report::test_the_availability_shows_the_last_result_the_month_s_failed_days_and_the_window`
  `scripts/test_report.py::Report::test_a_probe_without_results_is_not_measured_and_without_a_probe_there_is_no_section`
- A day's result is its newest run.
  `scripts/test_report.py::Report::test_a_day_s_result_is_its_newest_run_so_a_rerun_after_a_fix_restores_the_day`
- More than 2 failed days in the calendar month is a line under Needs attention, naming the days; two or fewer, and
  failed days of other months, raise nothing.
  `scripts/test_report.py::Report::test_more_failed_days_this_month_than_the_policy_allows_is_flagged_and_other_months_do_not_count`
- The daily run runs `availability.py` after `schedules.py`.
  `scripts/test_collect_and_commit.py::CollectAndCommit::test_the_scripts_run_in_order_and_a_clean_run_exits_0`

## Out of scope

- Web applications that run no probe (finance-tools, a-bos-effect, the documentation sites): they need a probe first.
- The probe itself, which stays in my-svelte-app (its ADR-018).
- Response times: the probe records them, and the section does not show them yet.
