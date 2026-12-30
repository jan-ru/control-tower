# The report: REPORT.md, rendered from what is stored

- **Date:** 2026-12-09
- **Status:** implemented. `scripts/report.py`, run daily by `collect.yml` after the collector and `dependencies.py`
- **Decision records:** [ADR-0006](../adr/0006-markdown-report.md) (the report),
  [ADR-0007](../adr/0007-release-status.md) (Releases, overdue and missing metrics),
  [ADR-0010](../adr/0010-delivery-performance.md) (Performance), [ADR-0005](../adr/0005-openssf-scorecard.md),
  [ADR-0008](../adr/0008-current-advisories.md) and [ADR-0011](../adr/0011-secret-scanning.md) (Security), [ADR-0035](../adr/0035-size-is-lines-of-code-without-tests.md) (Size),
  [ADR-0051](../adr/0051-the-report-format-version-1.md) (the flags as plain text)
- **Code:** [`scripts/report.py`](../../scripts/report.py), which assembles the page from one module per section
  (#186): `report_repos.py` (overview sizes, the section per repository), `report_security.py`, `report_advisories.py`,
  `report_releases.py`, `report_schedules.py`, `report_performance.py`, `report_trends.py` (trends, run timings) and
  `report_dependencies.py`, with the shared cells in `report_text.py` and the flags as data in `flags.py`; tests in
  [`scripts/test_report.py`](../../scripts/test_report.py) and [`scripts/test_flags.py`](../../scripts/test_flags.py)
- **Related:** [collector](collector.md) (writes what this reads), [metrics format](metrics-format.md),
  [advisory checks](advisory-checks.md) (the advisory cells and flags), [dependency graph](dependency-graph.md) (the
  Dependencies section), [repository report](repository-report.md) (the same page and flags, for one repository)

## Goal

One Markdown page on the `history` branch that says what needs attention across every repository, and shows each
one's latest figures, releases, delivery and trends, from nothing but what the collector stored.

## Decisions

- **Reads, never fetches** (ADR-0006). Inputs: `latest.json` and the stored measurements, `releases.json`,
  `deliveries.json`, `advisories.json`, `components.json`, `dependencies.json`, `schedules.json`, `run.json`, and `sources.toml` for the
  sources and the settings. It cannot show what the collector did not validate.
- **Not measured is written out** as _not measured_; `0` stays `0` (ADR-0003).
- **Rewritten every run**, so day-dependent flags (stale, overdue, frozen) stay true.
- **Shown, never ranked:** Scorecard's overall scores (ADR-0005) and the delivery figures (ADR-0010) are not compared
  as scores; nothing in Performance or Dependencies is flagged.
- **A flag is data** (`Flag` in `flags.py`): a level, an area, a subject and its text in parts. The page adds the escaping
  and the Markdown, and a repository's own report takes the plain text, so both follow one set of rules.
- **Standard library only, Python 3.14+.**

## Usage

`python3 scripts/report.py [HISTORY]` reads `HISTORY` (default `history/`) and `sources.toml` from the repository
root, and writes `HISTORY/REPORT.md`. Settings from `sources.toml`:

| Setting | Default | Used for |
|---|---|---|
| `release_overdue_days` | 28 | ⏰ a latest release older than this many whole days |
| `advisory_grace_days` | 14 | 🟠 a high advisory published longer ago ([advisory checks](advisory-checks.md)) |
| `dora_window_days` | 90 | the Performance window |
| `fix_release_days` | 2 | a next release this soon is a fix release |

## The page, in order

1. `# System health`; generated time, "N of M sources reporting" (a repository counts once, whatever its
   artifacts), a link to the schema; from `run.json`, when the collection ran and how long, per source in a collapsed
   table.
2. **Needs attention**, one line per flag, or "Nothing.":

   | Flag | When |
   |---|---|
   | 🔴 / 🟠 / ❌ / ⚪ | current advisories, unreadable SBOMs, missing SBOMs, unused VEX analyses ([advisory checks](advisory-checks.md)) |
   | 🔴 secrets | once per repository, its newest measurement with `secrets_found` above 0 (ADR-0011) |
   | 🔴 advisories | critical or high in `security.vulnerabilities`, with its scanner, where no current count replaces it |
   | ❌ | a failed gate; failed tests |
   | ⏳ | the newest measurement more than 7 whole days old |
   | ⏰ | a latest release more than `release_overdue_days` old, with its commits since |
   | ⚪ | a release in `missing_metrics`; a source in `sources.toml` that has published nothing |

3. **Overview**: one row per repository and artifact (date linked to its CI run, short commit, gates, coverage,
   tests, size, advisories, Scorecard, Lighthouse performance), and a row per silent source. Size (ADR-0035) is the
   non-blank lines of code without tests from `index.json`, on the default branch at the commit shown (not at the
   release), with the branch and short commit beside it; for an artifact of a repository with several, the lines of the
   modules in the paths its `metrics.json` lists. The note under the table explains this. Size is shown, never flagged or ranked.
   A **Total** row ends the table (#138): coverage, tests, size and Scorecard, each repository counted once, each
   column over the repositories that measure it, with a note that explains each total and names what was left out.
   The Overview keeps separate Advisories, Scorecard and Lighthouse columns rather than one Security and one Performance
   cell (#13): a column per figure shows more at a glance, and the detail is in the Security and Performance sections.
4. **Non-conformances** (#90): per repository, the accepted non-conformances of System Control Policy §7 that its
   files record: `untested` statements, ratchet baselines (the entries of its `*_baseline.txt` files, with the
   number of files) and listed known test failures (`docs/known-test-failures.tsv`), each with where it last moved
   (▲ rise, ▼ fall, the earlier value and the date), and the size of the list of infrastructure not yet in code.
   A repository without the file is _not measured_ for that count, never 0. Nothing here is flagged: the weekly review
   (step 5) reads it. Recorded "not affected" analyses stay under Advisories.
5. **Production availability** (#91), only when a repository has probe results ([availability](availability.md)): per
   repository the last result, the failed days of the calendar month against the 2 the Service Level Policy allows, the
   days passed of the last 30 days with a result, and the share of page checks up. More than 2 failed days this month
   is a line under "Needs attention".
6. **Dependencies**, only when `dependencies.json` exists ([dependency graph](dependency-graph.md)); after it, a line
   linking `DEPENDENCIES.md` when any `components.json` is stored ([third-party dependencies](third-party-dependencies.md)).
7. **Releases** (ADR-0007): per entry the tag, date, age and commits since with their basis (`in its packages` or
   `whole repository`, plus the package names with no path); one row per source with `missing_metrics`; `_no
   release_` and `_not collected yet_` rows; "checked N days ago" on a status over a day old.
8. **Scheduled jobs** (#157, #163), only when `schedules.json` exists: per job (a scheduled workflow or a Dependabot
   entry) its repository, workflow, cron lines or Dependabot interval with their cadence, last run with its conclusion, last success, and state; a row for a repository without scheduled
   workflows; under the table, why a repository was not read and since when its jobs are kept, and when the jobs were
   checked, with its age when over a day.
9. **Performance** (ADR-0010): per artifact, releases in the window, median lead time (hours under 48, else days)
   with its commit count, fix releases as "f of s settled" with a percentage, the window ("last N days", or "since"
   the first counted release), Lighthouse.
10. **Security** (#13): a note separating exposure from practices, then
   - **Exposure** (ADR-0008, ADR-0011): one row per repository and artifact with its advisories (the current OSV count,
     or the count at measurement with its scanner) and secrets found (🔴 above 0); under it, per artifact with a current
     count, its advisories collapsed (id, package, severity, age and analysis) and those outside GitHub's stated range,
     each named with the artifact ([advisory checks](advisory-checks.md)).
   - **Practices: OpenSSF Scorecard** (ADR-0005): checks as rows and repositories as columns, "—" for a check not
     decided, the overall score in italics, `Code-Review`, `Contributors` and `CII-Best-Practices` marked not
     actionable, and a note when a repository's last two results came from different Scorecard versions.
11. **One section per repository and artifact**: ref, commit and time; a table of coverage, tests, type and lint
   errors, advisories (counts only; the list is under Security), secrets found, Scorecard and Lighthouse; the gates, collapsed, when there are more than one;
   the packages, with an advisories column only when a package has some; `extra` in small print.
12. **Trends**: a Mermaid `xychart-beta` line of coverage per repository and artifact, over its newest 30 stored
   measurements that have coverage.

## Behaviour

Each statement cites the tests that prove it (ADR-0016): `python3 -m unittest discover -s scripts` in `validate.yml`.
The advisory cells and flags are in [advisory checks](advisory-checks.md), the Dependencies section in
[dependency graph](dependency-graph.md).

### The page

- The header says when the collection ran, how long it took and links the run; the time per source is listed by
  phase; a local run has no link, and without `run.json` there is no such line.
  `scripts/test_report.py::Report::test_the_header_says_when_the_collection_ran_and_how_long_it_took`
  `scripts/test_report.py::Report::test_the_time_per_source_is_listed_by_phase`
  `scripts/test_report.py::Report::test_a_local_run_has_no_link`
  `scripts/test_report.py::Report::test_without_a_run_record_there_is_no_collection_line`
- Durations read in seconds under a minute, then minutes and seconds, then hours and minutes.
  `scripts/test_report.py::Report::test_durations_read_in_seconds_minutes_and_hours`
- An empty history renders, with 0 sources reporting.
  `scripts/test_report.py::Report::test_an_empty_history_renders`
- A field left out reads _not measured_, and 0 stays 0.
  `scripts/test_report.py::Report::test_an_omitted_field_is_not_measured_and_zero_is_zero`
- Each artifact of a repository gets its own Overview row and section, and the repository counts once as reporting.
  `scripts/test_report.py::Report::test_artifacts_are_shown_separately`
- A package listed by name only is not measured; the packages table has an advisories column only when a package has
  advisories.
  `scripts/test_report.py::Report::test_a_package_with_only_its_name_is_not_measured`
  `scripts/test_report.py::Report::test_package_advisories_get_a_column_when_any_package_has_them`
- Text from a file cannot break a table: `|` is escaped in `extra` and in gate names, and several gates are listed
  one per line.
  `scripts/test_report.py::Report::test_text_from_a_file_cannot_break_a_table`
- Every valid example renders under its own section.
  `scripts/test_report.py::Report::test_the_real_examples_render`
- The Releases section comes after the Overview and before the repository sections.
  `scripts/test_report.py::Report::test_the_releases_section_comes_after_the_overview_and_before_the_sections`
- The Overview's date links to the measurement's CI run when it names one.
  `scripts/test_report.py::Report::test_the_overview_date_links_to_the_run_that_measured_it_when_it_names_one`
- The Size cell is the whole repository's lines on its default branch, with branch and short commit, and the note
  explains it.
  `scripts/test_report.py::Report::test_the_size_is_the_whole_repository_s_lines_on_its_default_branch`
- The Non-conformances section shows each count with the earlier value and date of its last move, a count a repository
  does not record as _not measured_, and the infrastructure list's size; without an index it says so.
  `scripts/test_report.py::Report::test_the_non_conformances_show_each_count_with_where_it_last_moved`
  `scripts/test_report.py::Report::test_without_an_index_the_non_conformances_say_so`
- For a repository with several artifacts, each artifact's cell sums the lines of the index's modules that lie in
  the paths its metrics.json lists (a path need not be an index package), each module once.
  `scripts/test_report.py::Report::test_an_artifact_of_a_repository_with_several_counts_the_lines_of_the_modules_in_its_paths`
  `scripts/test_report.py::Report::test_a_module_counts_once_when_the_listed_paths_overlap_or_nest`
- A listed path that holds no module is named and the rest is still summed; when none holds a module the whole
  repository is shown, marked, with the names. An artifact that lists no paths shows the whole repository, marked.
  `scripts/test_report.py::Report::test_a_listed_path_with_no_module_is_named_and_the_rest_is_still_summed`
  `scripts/test_report.py::Report::test_when_no_listed_path_holds_a_module_the_whole_repository_is_shown_and_they_are_named`
  `scripts/test_report.py::Report::test_an_artifact_that_lists_no_packages_in_a_repository_with_several_shows_the_whole_repository`
- A repository that published nothing still has its size.
  `scripts/test_report.py::Report::test_a_repository_that_published_nothing_still_has_its_size`
- Without an index or a count it is _not measured_, and Size raises nothing in "Needs attention".
  `scripts/test_report.py::Report::test_without_an_index_or_a_count_the_size_is_not_measured_and_raises_nothing`
- The Open issues cell is the number of open issues (pull requests not counted) that the index read for the repository
  (#75), _not measured_ when it could not be read, never 0. The Total row sums it, "over k of n", and the note names who
  is left out.
  `scripts/test_report.py::Report::test_the_overview_shows_each_repository_s_open_issues_and_their_sum`

### The Total row (#138)

- Coverage is each repository's coverage weighted by its Size, labelled size-weighted, since `metrics.json` carries
  no covered and total line counts and an average of percentages is not coverage (ADR-0004).
  `scripts/test_report.py::Report::test_the_total_coverage_is_weighted_by_each_repository_s_size_and_labelled`
- An artifact standing in for its repository weighs its coverage by the lines in its packages, as its Size cell
  shows; the Size total still counts the whole repository once.
  `scripts/test_report.py::Report::test_an_artifact_standing_in_for_its_repository_weighs_its_coverage_by_the_lines_in_its_packages`
- A repository with several artifacts counts once: the artifact whose packages include every other's stands for it
  (finance-tools: finance, whose packages include education's), and the note says which. When none does, the
  repository is left out of tests and coverage and named.
  `scripts/test_report.py::Report::test_the_total_counts_a_repository_with_several_artifacts_once`
  `scripts/test_report.py::Report::test_a_repository_whose_artifacts_do_not_nest_is_left_out_of_tests_and_coverage_and_named`
- A repository that does not measure a column is left out of that column's total, not counted as 0: each total says
  "over k of n", and the note names who is left out. Coverage needs a Size to weigh by.
  `scripts/test_report.py::Report::test_an_unmeasured_column_leaves_the_repository_out_not_zero_and_names_it`
  `scripts/test_report.py::Report::test_a_repository_with_coverage_but_no_size_is_left_out_of_the_coverage_total`
- Scorecard is the mean of each repository's newest overall score, once per repository, labelled "mean, not a
  ranking", and the note says each score is computed over a different set of checks.
  `scripts/test_report.py::Report::test_the_total_scorecard_is_the_mean_once_per_repository_and_labelled`
- With nothing measured, each total reads _not measured_.
  `scripts/test_report.py::Report::test_with_nothing_measured_the_total_reads_not_measured`

### Needs attention

- A source in `sources.toml` that has published nothing is flagged and gets an Overview row saying so.
  `scripts/test_report.py::Report::test_sources_that_published_nothing_are_flagged_and_listed`
- Critical or high advisories at measurement are flagged with their scanner; none is not flagged.
  `scripts/test_report.py::Report::test_critical_or_high_advisories_are_flagged_with_their_scanner`
  `scripts/test_report.py::Report::test_no_advisories_is_not_flagged`
- A failed gate and failed tests are flagged.
  `scripts/test_report.py::Report::test_failed_gates_and_tests_are_flagged`
- A newest measurement more than 7 days old is flagged.
  `scripts/test_report.py::Report::test_a_measurement_older_than_a_week_is_flagged`
- Secrets found are flagged once per repository with the tag, from its newest measurement that counted them; 0 or
  not counted is not flagged.
  `scripts/test_report.py::Report::test_secrets_found_are_flagged_once_per_repository_with_the_tag`
  `scripts/test_report.py::Report::test_one_secret_is_singular`
  `scripts/test_report.py::Report::test_no_secrets_or_none_counted_is_not_flagged`
  `scripts/test_report.py::Report::test_the_newest_count_stands_for_the_repository`
- With nothing to flag the section says "Nothing.".
  `scripts/test_report.py::Report::test_nothing_to_flag_says_so`
- `all_flags` gives every flag as data, in the page's order, each with one of the seven areas of `flags.py`.
  `scripts/test_report.py::NeedsAttention::test_the_page_lists_every_kind_of_flag_in_order`
  `scripts/test_report.py::NeedsAttention::test_all_flags_are_the_lines_of_the_page_each_with_its_area`
- A flag's mark gives its level, and an unknown mark or area is refused. Its link is the first one in it.
  `scripts/test_flags.py::Flags::test_the_level_follows_the_mark`
  `scripts/test_flags.py::Flags::test_an_unknown_mark_or_area_is_refused`
  `scripts/test_flags.py::Flags::test_the_url_is_the_first_link_s_and_none_without_one`
- In Markdown a flag names its repository and artifact, and escapes what was read. Its plain text has no mark, subject,
  Markdown or link, and a name the repository chose (a gate's, a scanner's) can be changed in it.
  `scripts/test_flags.py::Flags::test_the_subject_names_the_artifact_when_there_is_one`
  `scripts/test_flags.py::Flags::test_markdown_escapes_data_and_keeps_code_and_links`
  `scripts/test_flags.py::Flags::test_plain_text_is_the_parts_without_mark_subject_or_markdown`
  `scripts/test_flags.py::Flags::test_a_name_is_a_value_that_can_be_changed_in_the_plain_text`
  `scripts/test_report.py::NeedsAttention::test_no_flag_s_plain_text_holds_markdown`

### One repository's page

`render` makes the page of a [repository's own report](repository-report.md) with `single` and `not_read`. The daily page
uses neither.

- With `single` the page has no collection time, Total row, dependency graph, link to `DEPENDENCIES.md` or trends: those
  need several repositories or several days.
  `scripts/test_report.py::Report::test_a_single_repository_s_page_has_no_run_lines_total_graph_or_trends`
- The parts in `not_read` are listed at the top, each with its class of error, once. A section that would show such a part as
  empty is left out, and without flags the page says "Nothing in what was read.".
  `scripts/test_report.py::Report::test_what_was_not_read_is_named_and_not_shown_as_empty`
- When the measurements were not all read, no source is said to have published nothing and no measurement to be the last.
  `scripts/test_report.py::NeedsAttention::test_without_the_measurements_no_source_is_said_to_have_published_none`

### Releases (ADR-0007)

- Each entry shows its tag, date, age and commits since with their basis; an age of one day is singular; package
  names with no path are shown beside the count.
  `scripts/test_report.py::Report::test_the_releases_table_shows_tag_date_age_and_the_commits_with_their_basis`
  `scripts/test_report.py::Report::test_an_age_of_one_day_is_singular`
  `scripts/test_report.py::Report::test_a_package_with_no_path_is_shown_beside_the_repository_count`
- "No release" and "not collected yet" are different rows, and neither is flagged.
  `scripts/test_report.py::Report::test_no_release_and_not_collected_yet_are_different_rows`
  `scripts/test_report.py::Report::test_no_release_and_not_collected_are_never_flagged`
- A latest release more than `release_overdue_days` whole days old is flagged (at 29 days with the default 28, not at
  28 days 23 hours), per artifact or for the repository; `main` reads the setting from `sources.toml`.
  `scripts/test_report.py::Report::test_a_release_older_than_the_setting_is_flagged_at_29_days_and_not_at_28`
  `scripts/test_report.py::Report::test_the_overdue_setting_is_a_parameter`
  `scripts/test_report.py::Report::test_a_repository_with_only_repository_level_releases_is_still_flagged`
  `scripts/test_report.py::Report::test_a_pre_split_release_adds_nothing_and_finance_is_flagged_by_its_own_age_only`
  `scripts/test_report.py::Report::test_main_reads_the_overdue_setting_and_defaults_to_28`
- Each release in `missing_metrics` is flagged and all are listed in one row; a source with only those is not also
  "no release".
  `scripts/test_report.py::Report::test_a_release_without_metrics_json_is_flagged_and_listed_in_one_row`
  `scripts/test_report.py::Report::test_a_source_with_only_missing_releases_is_not_also_no_release`
- A status checked more than a day ago says so in every row of its source, the missing row included.
  `scripts/test_report.py::Report::test_a_status_checked_more_than_a_day_ago_says_so_in_every_row_of_its_source`
  `scripts/test_report.py::Report::test_the_missing_row_says_when_the_status_is_frozen`
- `releases.json` is not a measurement for the trends.
  `scripts/test_report.py::Report::test_releases_json_is_not_a_measurement_for_the_trends`

### Scheduled jobs (#157)

- Each job is a row with its cron lines and cadence, its last run (linked, with its conclusion), its last success and
  its state; a job that never ran reads "never", and cron lines without a cadence stand alone.
  `scripts/test_report.py::ScheduledJobs::test_each_job_is_a_row_with_its_schedule_last_run_last_success_and_state`
  `scripts/test_report.py::ScheduledJobs::test_a_job_that_never_ran_and_a_schedule_without_words_read_as_such`
- A repository without scheduled workflows has a row saying so; one not read says why and from when its jobs are.
  `scripts/test_report.py::ScheduledJobs::test_a_repository_without_scheduled_workflows_says_so`
  `scripts/test_report.py::ScheduledJobs::test_a_repository_not_read_says_why_and_since_when_its_jobs_are_kept`
- When the jobs were checked is said under the table, with its age when over a day.
  `scripts/test_report.py::ScheduledJobs::test_a_check_older_than_a_day_says_so`
- A failing job (with the run and its last success, or "never succeeded"), a late one (since when, or "has never
  run", with its cadence) and a disabled one are flagged under Needs attention; an ok one is not.
  `scripts/test_report.py::ScheduledJobs::test_failing_late_and_disabled_jobs_need_attention_and_ok_ones_do_not`
- A watched workflow (#176, `kind` `watched`, or the old `watched` flag) shows its events as its schedule and is
  flagged as a "watched workflow"; a missing one
  reads "❓ missing" and is flagged as not in GitHub Actions, pointing at `watch` in `sources.toml`.
  `scripts/test_report.py::ScheduledJobs::test_a_watched_workflow_reads_as_such_and_a_missing_one_needs_attention`
  `scripts/test_jobs.py::Kind::test_each_kind_has_its_text`
- A Dependabot entry whose run titles are not recognised reads "❓ unrecognised"; the repository gets one line under
  Needs attention, counting its entries and naming `RUN_TITLE` in `scripts/schedules.py` as the cause (#184).
  `scripts/test_report.py::ScheduledJobs::test_unrecognised_dependabot_run_titles_are_one_flag_per_repository_naming_the_cause`
- Without `schedules.json` there is no section and no such flag; the section comes after Releases and before
  Performance.
  `scripts/test_report.py::ScheduledJobs::test_without_schedules_json_there_is_no_section_and_nothing_to_flag`
  `scripts/test_report.py::ScheduledJobs::test_the_section_comes_after_the_releases_and_before_the_performance`

### Performance (ADR-0010)

- Over the window: the releases, the median lead time over all their commits, and fix releases among the settled
  ones; a window that started before the first counted release reads "since" that date.
  `scripts/test_report.py::Performance::test_figures_over_the_window_with_a_median_lead_time_and_fix_releases`
- Releases before the window are left out, a full window is named "last N days", and a lead time of 48 hours or more
  reads in days.
  `scripts/test_report.py::Performance::test_releases_before_the_window_are_left_out_and_a_full_window_is_named`
- A release younger than the fix window without a next one is not settled; one release has no lead time.
  `scripts/test_report.py::Performance::test_a_release_younger_than_the_fix_window_without_a_next_one_is_not_settled`
- `dora_window_days` and `fix_release_days` change the window and the fix releases.
  `scripts/test_report.py::Performance::test_the_settings_change_the_window_and_the_fix_releases`
- Each artifact has its own row with its Lighthouse score, _not measured_ without one.
  `scripts/test_report.py::Performance::test_each_artifact_has_its_own_row_with_its_lighthouse_score`
- A `deliveries.json` checked more than a day ago is marked.
  `scripts/test_report.py::Performance::test_a_file_the_collector_has_not_refreshed_is_marked`
- Without any history the section says so, and nothing in it is flagged.
  `scripts/test_report.py::Performance::test_without_any_history_the_section_says_so_and_nothing_is_flagged`
- `main` reads `dora_window_days` and `fix_release_days` from `sources.toml`.
  `scripts/test_report.py::Report::test_main_reads_the_delivery_window_and_the_fix_release_days_from_sources_toml`

### Security (#13)

- The Security section comes after Performance and before the repository sections, with Exposure before Practices;
  its note says a high Scorecard is not the absence of exposure; each artifact's row shows its advisories and secrets
  found.
  `scripts/test_report.py::Report::test_the_security_section_separates_exposure_from_practices`
- Secrets found above 0 are marked 🔴 in the Exposure table; not counted is _not measured_.
  `scripts/test_report.py::Report::test_secrets_found_above_zero_are_marked_in_the_exposure_table`
  `scripts/test_report.py::Report::test_the_security_section_separates_exposure_from_practices`
- The list of advisories is under Security, named with its artifact, and the repository section keeps only the counts.
  `scripts/test_report.py::Report::test_the_advisory_list_is_in_the_security_section_not_the_repository_section`
- Advisories outside GitHub's stated range name their artifact.
  `scripts/test_report.py::Report::test_advisories_outside_the_stated_range_name_their_repository_in_the_security_section`
- The "only a CVSS v4 one" note counts only advisories without an analysis, as the unscored count does.
  `scripts/test_report.py::Report::test_the_unscored_note_counts_only_advisories_without_an_analysis`

### Practices: OpenSSF Scorecard (ADR-0005)

- Without any result the section says so, and the cell is _not measured_.
  `scripts/test_report.py::Report::test_without_results_the_section_says_so_and_the_cell_is_not_measured`
- Checks are compared side by side, an undecided one is "—", and the overall scores are said not to be a ranking.
  `scripts/test_report.py::Report::test_checks_are_compared_side_by_side_and_an_undecided_one_is_a_dash`
- Checks that reward a second reviewer are marked not actionable.
  `scripts/test_report.py::Report::test_checks_that_need_a_second_reviewer_are_marked_not_actionable`
- The Overview and the section show the overall score with its version, and the section how many checks were decided.
  `scripts/test_report.py::Report::test_the_overview_and_the_section_show_the_overall_score_and_version`
- A Scorecard version change between a repository's last two results is noted; the same version is not.
  `scripts/test_report.py::Report::test_a_version_change_between_the_last_two_results_is_noted`
  `scripts/test_report.py::Report::test_the_same_version_is_not_noted`

### Third-party dependencies

- After the Dependencies section, a line links `DEPENDENCIES.md` when any `components.json` is stored.
  `scripts/test_third_party.py::ReportLink::test_report_links_the_page_only_when_a_components_file_exists`

### Trends

- A chart needs two measurements with coverage; with one the repository is named, with none the section says so.
  `scripts/test_report.py::Report::test_a_trend_needs_two_measurements_with_coverage`
  `scripts/test_report.py::Report::test_artifacts_are_shown_separately`
- Coverage is drawn in time order, on an axis from 2 below the lowest to 1 above the highest value, rounded outwards.
  `scripts/test_report.py::Report::test_a_trend_shows_coverage_in_time_order`
- Two measurements on one day are labelled with their UTC time.
  `scripts/test_report.py::Report::test_two_measurements_on_one_day_get_their_time`
- A chart shows only the newest 30 measurements with coverage.
  `scripts/test_report.py::Report::test_a_chart_shows_only_the_newest_30_measurements_with_coverage`

## Known gaps (as found on 2026-12-09)

- **The title is still `# System health`**, the repository's name before it became control-tower.
- **A single gate is shown nowhere but the Overview count.** A section lists the gates only when there are more than
  one; ADR-0006 says they are collapsed when there is more than one, not that one is hidden.
- Untested: the Overview's run link, the trend's 30-point cap, and `main` reading the two delivery settings.

## Out of scope

- Fetching or validating anything: the [collector](collector.md) does both.
- An HTML page or hosting: GitHub renders `REPORT.md` on the `history` branch (ADR-0006).
- Rating delivery figures against DORA's bands, or ranking repositories by Scorecard's overall score.
- Trends of anything but coverage.
