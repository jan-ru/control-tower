# What got worse: the daily issue

- **Date:** 2026-12-10
- **Status:** implemented. `scripts/worse.py` and `scripts/worse_issue.sh`, run daily by `collect.yml` after the index
- **Decision records:** [ADR-0028](../adr/0028-the-quality-loop.md) (the quality loop; points 3 and 4 are this)
- **Code:** [`scripts/worse.py`](../../scripts/worse.py), [`scripts/worse_issue.sh`](../../scripts/worse_issue.sh), the
  last step of [`collect.yml`](../../.github/workflows/collect.yml); tests in
  [`scripts/test_worse.py`](../../scripts/test_worse.py)
- **Related:** [index](index.md) (what is compared), [collector](collector.md) (the run it is part of), the changes
  between two indexes (ADR-0023), which shows everything that changed, where this shows only what got worse

## Goal

Close the measurement circuit of the quality loop without anyone opening the browser: the day after a number gets
worse, one issue in control-tower says which, by how much, and where to look.

## Decisions

- **Worse, not bad.** Only a number that went up since the index before this run counts; a gap that was already
  there is on the Gaps page and raises nothing (ADR-0028 point 4).
- **One issue, labelled `what-got-worse`.** Opened when something got worse and none is open; updated while it stays
  worse; closed by the first run where nothing is. A signal to look, not a work list.
- **Reports, never refuses.** Nothing here fails a repository or the run; refusing belongs to each repository's gate
  (ADR-0028 point 5).
- **`GITHUB_TOKEN`, `issues: write`.** No new secret; `METRICS_READ_TOKEN` stays read-only.
- **Standard library only, Python 3.14+,** and bash with `gh` for the issue.

## Usage

```sh
python3 scripts/worse.py OLD_INDEX NEW_INDEX [--date YYYY-MM-DD] [--schedules OLD_SCHEDULES NEW_SCHEDULES]
scripts/worse_issue.sh OLD_INDEX NEW_INDEX DATE [OLD_SCHEDULES NEW_SCHEDULES]   # open, update or close the issue
```

## Behaviour

- A count of features without a spec, of untested statements or of registry check errors that went up is worse; one
  that went down is better; other counts are not compared.
  `scripts/test_worse.py::Compare::test_a_count_that_went_up_is_worse_and_one_that_went_down_is_better`
  `scripts/test_worse.py::Compare::test_counts_other_than_the_gaps_are_not_compared`
- A gap that was there in the earlier index as well raises nothing, and a repository new in the later index is not
  compared.
  `scripts/test_worse.py::Compare::test_a_gap_that_was_there_before_raises_nothing`
  `scripts/test_worse.py::Compare::test_a_repository_new_in_the_later_index_is_not_compared`
- A repository the later index could not read is worse only when the earlier one read it.
  `scripts/test_worse.py::Compare::test_a_repository_not_read_is_worse_only_when_it_was_read_before`
- The body lists each worse number with its old and new value and where to look (the browser's Gaps page, `ct gaps`),
  then what got better; when nothing got worse there is no body, even if something got better.
  `scripts/test_worse.py::Body::test_the_body_lists_each_worse_number_with_its_old_and_new_value_and_where_to_look_then_what_got_better`
  `scripts/test_worse.py::Body::test_nothing_worse_is_no_body_even_when_something_got_better`
- A scheduled job (`schedules.json`, #157) that was `ok` and is now `failing`, `late`, `disabled` or `missing` is
  worse (a watched workflow, #176, is named as one; each row carries the job's `kind`, #183); one that is `ok` again is better. A job that stays in its state,
  moves between two states other than `ok`, or is new raises nothing, like a gap that was there before; a job that is
  only better is no body.
  `scripts/test_worse.py::Jobs::test_a_job_that_was_ok_and_is_not_is_worse_and_one_that_is_ok_again_is_better`
  `scripts/test_worse.py::Jobs::test_a_job_that_stays_failing_or_is_new_raises_nothing`
  `scripts/test_worse.py::Jobs::test_a_change_between_two_states_that_are_not_ok_is_not_compared`
  `scripts/test_worse.py::Jobs::test_a_job_that_got_worse_is_in_the_body_even_when_no_number_did`
  `scripts/test_worse.py::Jobs::test_a_job_that_is_only_better_is_no_body`
  `scripts/test_worse.py::Jobs::test_a_watched_workflow_is_named_as_such`
- A `schedules.json` written before `kind` (#183) compares with a new one without false changes, and its `watched`
  flag still names a watched workflow.
  `scripts/test_worse.py::Jobs::test_a_file_from_before_kind_compares_without_false_changes_and_its_watched_flag_still_counts`
- `worse.py --schedules` compares the jobs only when both files exist; `worse_issue.sh` passes them as its fourth and
  fifth arguments, and `collect.yml` gives it the schedules from before the run and the new ones.
  `scripts/test_worse.py::Jobs::test_main_compares_the_jobs_when_given_both_files_and_skips_them_when_one_is_missing`
  `scripts/test_worse.py::Issue::test_a_job_that_got_worse_opens_the_issue_when_the_schedules_are_passed`
  `scripts/test_worse.py::Workflow::test_collect_yml_keeps_the_previous_index_and_reports_what_got_worse_after_any_collection`
- `worse.py` prints the body or nothing and exits 0; an index it cannot read is exit 2.
  `scripts/test_worse.py::Main::test_prints_the_body_or_nothing_and_exits_0_and_2_on_an_unreadable_index`
- Something worse with no open issue opens one, titled with the date and labelled `what-got-worse` (the label created
  if missing).
  `scripts/test_worse.py::Issue::test_something_worse_and_no_issue_open_opens_one_titled_with_the_date`
- An open issue is retitled and its body replaced; it gets a comment, which notifies, only when its list of worse
  numbers changed.
  `scripts/test_worse.py::Issue::test_an_open_issue_is_updated_and_commented_only_when_its_worse_lines_change`
- Nothing worse closes the open issue with a comment, and does nothing when none is open; without an earlier index
  nothing is compared or asked.
  `scripts/test_worse.py::Issue::test_nothing_worse_closes_the_open_issue_and_does_nothing_without_one`
  `scripts/test_worse.py::Issue::test_without_a_previous_index_nothing_is_compared_or_asked`
- `collect.yml` keeps the index from before the run, may write issues, and reports after any collection that was not
  cancelled, failed ones included.
  `scripts/test_worse.py::Workflow::test_collect_yml_keeps_the_previous_index_and_reports_what_got_worse_after_any_collection`
  `scripts/test_collect_and_commit.py::CollectAndCommit::test_the_index_from_before_index_py_is_kept_for_the_comparison`

## Known gaps (as found on 2026-12-10)

- **A new spec reads as worse.** A feature that gains a spec moves from "no spec" to its statements, which start
  untested: features without a spec go down, untested statements go up, and the issue opens. On 2026-12-09 to 12-10
  that was the whole of the change in three repositories (cap-tools 8 → 87 untested while 16 features gained specs).
- The `Issue` tests need a POSIX bash; on Windows they are skipped outside CI.
- Nothing links the issue to the pull requests that made a number worse (ADR-0028, not decided).

- **A job that stays failing closes the issue.** Only the change from `ok` is worse (ADR-0028 point 4), so the run
  after it closes the issue while the job may still fail; REPORT.md's Needs attention keeps flagging it every day.
  Keeping the issue open while a job fails would change ADR-0028 (#157).

## Out of scope

- Failing a repository on a worse number: that is each repository's own gate (ADR-0028 point 5).
- Messages outside GitHub; an issue notifies by mail already.
