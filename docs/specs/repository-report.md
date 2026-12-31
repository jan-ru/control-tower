# The repository's own report: report.json and its page, made by the repository itself

- **Date:** 2026-12-30
- **Status:** the report and its page are made (#229), and the report is sent to the [receiver](report-app.md) (#230)
- **Decision records:** [ADR-0050](../adr/0050-each-repository-reports-for-itself.md) (each repository reports for
  itself), [ADR-0051](../adr/0051-the-report-format-version-1.md) (the format, and what stays out of it),
  [ADR-0052](../adr/0052-the-receiver-and-the-report-app.md) (the limit of 200 KB, and who receives it)
- **Code:** [`scripts/repository_report.py`](../../scripts/repository_report.py) (the program),
  [`scripts/report_document.py`](../../scripts/report_document.py) (`report.json` from what was read),
  [`schema/report.v1.schema.json`](../../schema/report.v1.schema.json) with [`examples/report/`](../../examples/report),
  [`repository-report.yml`](../../.github/workflows/repository-report.yml) (the shared workflow) and
  [`report.yml`](../../.github/workflows/report.yml) (control-tower's own call of it); tests in
  [`scripts/test_repository_report.py`](../../scripts/test_repository_report.py),
  [`scripts/test_repository_workflow.py`](../../scripts/test_repository_workflow.py) and
  [`scripts/test_validate.py`](../../scripts/test_validate.py)
- **Related:** [collector](collector.md) (the collection it runs for one repository), [report](report.md) (the page and
  the flags), [availability](availability.md), [index](index.md) (the counts), [dependency graph](dependency-graph.md)
  (the links), [metrics format](metrics-format.md)

## Goal

A repository makes a daily report about itself, with its own token: a page for the owner, and one file in one format
that an app can take. Only control-tower does so today; the others are to follow (#231, #232). No token that reads every
repository is needed for it, and what may leave a private repository can be read in one schema.

## Decisions

- **The daily collection's scripts, for one repository, from an empty directory.** The rules stay in one tested place
  while the daily collection still runs. No stored history is needed.
- **Commits come from git, not from the API.** The API takes a request per commit. In git, a release's packages are also
  looked up as they were at that release.
- **The document is built field by field.** Nothing that was read is copied whole, so a new field in a source never slips
  into a report.
- **What was not read is named, never shown as none.** A part that is only missing would read as "there is nothing".
- **The text of an error goes nowhere,** not to the log either: it could hold anything (Information Protection Policy,
  §5). Only its class is told.
- **The settings stay in `sources.toml`,** at the same commit as the program. The calling repository sets nothing.
- **Standard library only, Python 3.14+,** plus `check-jsonschema` for the schema.

## Usage

A repository in `sources.toml` adds one file, `.github/workflows/report.yml`:

```yaml
name: Report
on:
  schedule:
    - cron: "17 5 * * *" # daily, 05:17 UTC
  workflow_dispatch:
permissions:
  actions: read
  contents: read
  id-token: write # to send the report
  issues: read
jobs:
  report:
    uses: jan-ru/control-tower/.github/workflows/repository-report.yml@<commit> # <release>
```

`<commit>` is the full SHA of a control-tower release that has this workflow, and `<release>` its tag. The four
permissions are all it needs, and a called workflow gets no more than its caller grants. `id-token: write` lets the run
ask GitHub for a signed token about itself. It gives no right to change anything in the repository. control-tower calls the workflow
at the commit checked out, so that a pull request runs its own change.

By hand, over a checkout with its full history and tags, with your `gh` login:

```sh
python3 scripts/repository_report.py OWNER/NAME CHECKOUT OUT   # writes OUT/report.json and OUT/REPORT.md
```

### What the owner sees

- **The summary of the run is the page:** what the daily collection writes as `REPORT.md`, for this one repository.
- **`report.json` goes to the [receiver](report-app.md)** after a daily run, or one started by hand on the default branch.
  No artifact is uploaded. A pull request makes the report and never sends it.
- **The log of the step "Send" says how that went:** a state and one fixed word of the receiver, whose
  [spec](report-app.md) lists them. When it could not be sent, the run fails, and the app shows the report as missing once
  the last one is older than 36 hours.
- **A failed run means that something was not read,** or that `report.json` or the page could not be made. It fails only
  after a page is written, so there is one all the same:
  - when a part was not read, the page has the parts that were, and says under "Not read" at the top what is missing;
  - when `report.json` was refused or too large, the page is as always, and the log of the run names the reason;
  - when the page itself could not be made, a short page says so.

  There is no page only when the program cannot start: for a repository that is not in `sources.toml`, a checkout without
  its history, or a `sources.toml` with an error.
- **A failed daily run also shows in the next day's report,** as a scheduled job that is failing. A run cannot see how it
  ends itself.

### What `not_read` means

Each entry names a part and the class of the error: `HTTP 403` (the state GitHub or OSV answered), `invalid` (a file that
fails its check, or a part that the schema refuses) or `not readable` (any other error). The number of open issues is
named apart, as `open_issues`, though it is a figure in `counts`.

- **Named, and not in the document:** nothing is known about that part. It does not mean "none".
- **Named, and in the document:** the part is incomplete. What it holds was read, and something that belongs to it was not.
- **Neither named nor in the document:** there is none, it does not apply, or it was not measured.

A part that is missing is thus told from one that was not read by `not_read` alone, which names everything that was not
read.

### What is left out of the document

The names of features, statements and tests; source paths, and with them the figures per package, the packages that are no
path (only their number is given) and the directories of a Dependabot entry; the text of an error; the explanation beside a
"not affected" analysis; and any text in a measurement's `extra`. ADR-0051 gives the reasons. The page is not limited this
way, and shows for example the directories of a Dependabot entry: it stays in the repository's own Actions, for whoever may
read the repository.

## Behaviour

`Program` runs the whole program over a made-up repository, `Document` makes the document from a directory written by hand.
With `CHECK_REAL=1`, as in `validate.yml`, both check their documents against the real schema.

### The run

- A repository from which everything was read gives `report.json` with every part and an empty `not_read`, the page, and
  exit 0. Which commits a release has comes from the checkout, not from the API.
  `scripts/test_repository_report.py::Program::test_a_complete_repository_gives_every_part_and_exit_0`
- The releases are those of the delivery window (`dora_window_days`) and the older ones the [collector](collector.md)
  adds; the production results are those of the last 35 days, enough for the calendar month and the page's 30 days.
  `scripts/test_repository_report.py::Program::test_the_releases_are_those_of_the_delivery_window_and_the_production_results_those_of_35_days`
- In a workflow the document names the repository's id, the run, its attempt and its link, and the page is appended to the
  run's summary. Outside one the numbers are 0 and there is no link.
  `scripts/test_repository_report.py::Program::test_in_a_workflow_the_run_is_named_and_the_page_is_its_summary`
  `scripts/test_repository_report.py::Program::test_a_complete_repository_gives_every_part_and_exit_0`
- The document names the commit of the program that made it: `PROGRAM_SHA`, or else the commit of the program's own
  checkout.
  `scripts/test_repository_report.py::Program::test_a_complete_repository_gives_every_part_and_exit_0`
  `scripts/test_repository_report.py::Program::test_without_program_sha_the_program_is_its_own_checkout_s_head`
- A repository that is not in `sources.toml`, a shallow checkout (in which git counts too few commits without a word), a
  directory that is no checkout and a wrong number of arguments are refused with exit 2, before any request.
  `scripts/test_repository_report.py::Program::test_an_unknown_repository_or_a_shallow_checkout_is_refused_before_any_call`
  `scripts/test_repository_report.py::Program::test_the_wrong_number_of_arguments_is_a_usage_error`

### What could not be read

- A part that cannot be read costs no other, except those made from it. It is named in `not_read` and on the page, and
  the run exits 1. An error's text is in neither file, nor in what is printed.
  `scripts/test_repository_report.py::Program::test_a_part_that_is_refused_costs_no_other_and_no_error_text_gets_out`
  `scripts/test_repository_report.py::Document::test_why_is_the_state_or_not_readable`
- What needs a part that was not read is named too: without measurements the releases, delivery, advisories and
  dependencies, as only a measurement says which artifact a release is; without releases the last three; without
  advisories the dependencies.
  `scripts/test_repository_report.py::Program::test_a_part_that_is_refused_costs_no_other_and_no_error_text_gets_out`
  `scripts/test_repository_report.py::Program::test_an_osv_error_names_its_state_and_keeps_the_releases`
  `scripts/test_repository_report.py::Program::test_when_every_measurement_is_invalid_nothing_says_there_is_no_release`
- One `metrics.json` that cannot be downloaded or is invalid costs those four parts only when its release may be the
  latest: when no newer one of its kind of tag (the text before the first digit) was read. An older one leaves them, and
  names the delivery as incomplete.
  `scripts/test_repository_report.py::Program::test_a_metrics_json_that_cannot_be_downloaded_costs_the_releases_only_when_it_is_the_newest`
  `scripts/test_repository_report.py::Program::test_an_invalid_measurement_beside_a_valid_one_also_names_what_is_told_from_it`
  `scripts/test_collect.py::WindowCollection::test_a_lost_file_may_be_the_latest_when_no_newer_one_of_its_kind_of_tag_was_read`
  `scripts/test_collect.py::WindowCollection::test_an_invalid_file_is_lost_as_one_that_cannot_be_downloaded`
- A valid `metrics.json` about another ref than its release's tag is kept as a measurement. The four parts are named, and
  left out when that release may be the latest.
  `scripts/test_repository_report.py::Program::test_a_measurement_about_another_ref_than_its_release_is_not_no_release`
  `scripts/test_repository_report.py::Program::test_an_older_measurement_about_another_ref_leaves_the_latest_release_and_names_the_parts`
- For a source of kind `artifact`, whose measurements belong to no release, the releases do not depend on the measurements.
  `scripts/test_repository_report.py::Program::test_an_artifact_source_keeps_its_releases_which_no_measurement_names`
- When every artifact of such a source has expired, `measurements` is named: something was published and cannot be read any
  more. One that never published an artifact has an empty list, and the flag "nothing published yet".
  `scripts/test_repository_report.py::Program::test_an_artifact_source_whose_artifacts_have_all_expired_has_not_published_nothing`
- A collection that fails as a whole costs the measurements and the four parts, and nothing of it is used. What the other
  parts print meanwhile stays out of the log.
  `scripts/test_repository_report.py::Program::test_a_collection_that_raises_costs_what_it_makes_and_nothing_printed_meanwhile_gets_out`
- While any measurement could not be read, nothing says how long ago the repository was last measured: a newer one may be
  among what was not read.
  `scripts/test_repository_report.py::Program::test_an_older_measurement_has_no_age_when_the_newest_could_not_be_read`
- An SBOM that cannot be read is an entry with `sbom` `unreadable`, and the advisories and dependencies are named.
  `scripts/test_repository_report.py::Program::test_an_unreadable_sbom_is_named_without_its_error`
- A delivery history that git cannot read costs only itself.
  `scripts/test_repository_report.py::Program::test_a_delivery_history_git_cannot_read_costs_only_itself`
- A production result that cannot be downloaded costs only itself. When none could be read there is no `production`, as its
  day would read as a day without a run.
  `scripts/test_repository_report.py::Program::test_a_production_result_that_cannot_be_downloaded_costs_only_itself`
  `scripts/test_repository_report.py::Program::test_a_probe_result_that_cannot_be_read_is_not_a_day_without_a_run`
- Figures of a `features.toml` that does not parse, or that names no feature and has errors, are left out and `counts`
  is named as `invalid`; without the file they are left out, and that is no failure. Open issues that were not counted
  are left out too, and are never 0.
  `scripts/test_repository_report.py::Program::test_a_registry_that_does_not_parse_names_no_feature_or_is_not_there_gives_no_figures_of_it`
  `scripts/test_repository_report.py::Program::test_open_issues_that_were_not_counted_are_left_out_and_not_0`
- A `package.json` or `pyproject.toml` that does not parse names `links`, and the links of the other files stay. One
  under a directory for tests or fixtures may be broken on purpose, and is not named. A workflow is read line by line,
  so it never names `links`.
  `scripts/test_repository_report.py::Program::test_a_manifest_that_does_not_parse_leaves_the_links_that_were_read_and_is_named`
  `scripts/test_dependencies.py::Build::test_a_file_that_does_not_parse_is_told_to_who_asks_and_costs_no_other`
- `not_read` has an entry for each failure. When there are more than the format takes, each part and class is named once.
  `scripts/test_repository_report.py::Program::test_more_failures_than_the_format_takes_are_named_once_each`
- A list that was not read is left out and named. Of one that was read and holds nothing, `measurements`, `jobs`,
  `production`, `links`, `flags` and the lists of `releases` are empty, and so are an SBOM's `found` and `direct`; only
  `without_sbom` is left out when no release has an SBOM.
  `delivery`, `gates`, `several_versions`, `outside_stated_range` and `aliases` are left out.
  `scripts/test_repository_report.py::Document::test_nothing_published_is_an_empty_list_and_not_read_is_no_list`
  `scripts/test_repository_report.py::Document::test_which_lists_are_empty_when_there_is_none_and_which_are_left_out`

### What makes no document

- The document is checked against the schema before it is written. A part that the schema refuses is left out and named as
  `invalid`, without its value.
  `scripts/test_repository_report.py::Program::test_a_field_the_schema_refuses_costs_its_part_and_is_named_without_its_value`
- When the schema refuses something outside the parts, or the check does not run, there is no `report.json`, also none
  of an earlier run. The run names the field, never its value, exits 1, and the page is there.
  `scripts/test_repository_report.py::Program::test_a_document_the_schema_refuses_is_not_written_and_only_the_field_is_named`
- Nor is there one when it is over 200 KB, when the flags cannot be told, or when the repository itself (its branch, and
  whether it is private) cannot be read. The page is written each time.
  `scripts/test_repository_report.py::Program::test_a_document_over_the_limit_is_not_written`
  `scripts/test_repository_report.py::Limit::test_a_document_of_the_limit_is_written_and_one_byte_more_is_not`
  `scripts/test_repository_report.py::Limit::test_the_program_and_the_receiver_hold_the_same_limit`
  `scripts/test_repository_report.py::Program::test_when_the_flags_cannot_be_told_there_is_a_page_and_no_document`
  `scripts/test_repository_report.py::Program::test_without_the_repository_itself_there_is_no_document`
- A page that cannot be made does not cost the document: a short page says so, and the run exits 1.
  `scripts/test_repository_report.py::Program::test_a_page_that_cannot_be_made_does_not_cost_the_document`

### What the document holds

- No name of a feature, statement, test, package or module of the repository is in the document or in what is printed,
  except a word in a check's name (Known limits). The page has the directories of a Dependabot entry.
  `scripts/test_repository_report.py::Program::test_no_hidden_name_is_in_the_document_and_the_page_keeps_dependabot_s_directories`
- A Dependabot entry is named by its ecosystem, with a number from the second on. A schedule keeps only cron lines,
  Dependabot's intervals and the events GitHub documents, as another word may be a directory.
  `scripts/test_repository_report.py::Document::test_a_schedule_keeps_only_cron_lines_intervals_and_event_names`
  `scripts/test_repository_report.py::Document::test_the_closed_sets_fit_the_schema`
- In the name of a gate or a scanner, a word with a slash is taken for a path and becomes `…`, in the measurement and in
  the flag.
  `scripts/test_repository_report.py::Document::test_a_path_in_a_gate_s_name_is_left_out_of_the_gate_and_the_flag`
  `scripts/test_repository_report.py::Document::test_a_path_in_a_scanner_s_name_is_left_out_of_the_measurement_and_the_flag`
- `extra` keeps finite numbers and booleans, the first 50 by name.
  `scripts/test_repository_report.py::Document::test_extra_keeps_finite_numbers_and_booleans`
  `scripts/test_repository_report.py::Document::test_of_more_than_50_extra_numbers_the_first_50_by_name_stay`
- A flag's text is plain, on one line, and cut at 2,000 characters.
  `scripts/test_repository_report.py::Document::test_a_flag_is_one_plain_line_within_the_limit`
- An advisory keeps the standard justification of a "not affected" analysis, not its explanation.
  `scripts/test_repository_report.py::Document::test_an_analysis_keeps_its_justification_and_an_advisory_no_null`
- A dependency that is a place on the machine is left out, and an empty version is no version. An SBOM without a graph
  gives its total only.
  `scripts/test_repository_report.py::Document::test_a_local_dependency_and_an_empty_version_are_left_out`
  `scripts/test_repository_report.py::Document::test_an_sbom_without_a_graph_has_its_total_only`
- A Scorecard result whose version is no version is left out, as a score can only be compared with its version.
  `scripts/test_repository_report.py::Document::test_a_scorecard_with_an_odd_version_is_left_out`
- The lines of code of an artifact are given when each of its packages holds a module; otherwise only the repository's are.
  `scripts/test_repository_report.py::Document::test_lines_per_artifact_only_when_every_package_holds_a_module`
- `links` names only repositories of the system: those in `sources.toml`, the `repos` of `dependencies.toml`, and
  control-tower. Another one that a file mentions is left out without a word.
  `scripts/test_repository_report.py::Program::test_links_name_only_repositories_of_the_system_as_it_spells_them`
  `scripts/test_index.py::Build::test_the_repositories_are_those_the_dependency_graph_reads`
- Links are the distinct pairs of repository and kind, without the file that states them.
  `scripts/test_repository_report.py::Document::test_links_are_the_distinct_targets_and_kinds`
- A part that cannot be made of what was read is named, and the others stay.
  `scripts/test_repository_report.py::Document::test_a_part_that_cannot_be_made_is_named_and_the_others_stay`

### The format

- Every object is closed, and every list and text has a limit. `null` is allowed for `development` only.
  `scripts/test_validate.py::ReportSchema::test_every_object_is_closed_and_every_list_and_text_has_a_limit`
  `scripts/test_validate.py::ReportSchema::test_null_is_allowed_only_for_development`
- The levels and areas of a flag, the kinds and states of a job, and the severities and justifications of an advisory
  are the same in the schema and in the scripts.
  `scripts/test_validate.py::ReportSchema::test_the_values_of_a_flag_are_those_of_the_program`
  `scripts/test_validate.py::ReportSchema::test_the_values_of_a_job_are_those_of_the_program`
  `scripts/test_validate.py::ReportSchema::test_the_values_of_an_advisory_are_those_of_the_program`
- Every file in `examples/report/valid/` passes. Each file in `examples/report/invalid/` breaks one rule, and is refused
  for that reason and no other.
  `scripts/test_validate.py::ReportExamples::test_every_valid_example_passes`
  `scripts/test_validate.py::ReportExamples::test_each_invalid_example_is_refused_for_its_own_reason_and_no_other`
- An SBOM that was read needs its figures.
  `scripts/test_validate.py::ReportExamples::test_an_sbom_that_was_read_needs_its_figures`
- A text has no control characters and no marks that hide in it or turn its direction. A link is a run or a release on
  GitHub. A package is no reference to a place on the machine.
  `scripts/test_validate.py::ReportTexts::test_a_text_has_no_control_characters_or_marks_that_hide_or_turn_it`
  `scripts/test_validate.py::ReportTexts::test_a_link_is_a_run_or_a_release_on_github`
  `scripts/test_validate.py::ReportTexts::test_a_package_is_no_reference_to_a_place_on_the_machine`
- A schedule is a cron line or one lowercase word; a path with a slash is refused, and a lone word is not.
  `scripts/test_validate.py::ReportTexts::test_a_schedule_is_a_cron_line_an_interval_or_an_event`

### Sending

`Send` runs the program against a made-up GitHub and a made-up receiver on the same machine.

- The report goes as it was written to `https://intake.jrmuller.nl/report`, with GitHub's signed token for that address
  only and a sender name of its own. The address and the words are those of the receiver.
  `scripts/test_send_report.py::Send::test_the_report_goes_out_as_it_was_written_with_the_run_s_token_and_a_name_of_its_own`
  `scripts/test_send_report.py::Contract::test_the_address_and_the_words_are_those_of_the_receiver`
  `scripts/test_send_report.py::Contract::test_a_real_run_sends_to_the_receiver_and_waits_for_no_answer_for_ever`
- It is sent when the receiver answers 200 `stored`, and only then. After 409 `older-run` the program succeeds too: the
  receiver has the report of a newer run.
  `scripts/test_send_report.py::Send::test_only_the_receiver_s_own_stored_counts_as_sent`
  `scripts/test_send_report.py::Send::test_a_newer_report_at_the_receiver_is_no_failure`
- No answer, a broken connection, 429, 5xx, and a 403 that is not one of the receiver's words (Cloudflare's bot protection)
  are tried again, each time with a new token: five attempts over more than a minute. Then it fails.
  `scripts/test_send_report.py::Send::test_a_temporary_fault_is_tried_again_with_a_new_token`
  `scripts/test_send_report.py::Send::test_it_keeps_trying_for_more_than_a_minute_and_then_fails`
  `scripts/test_send_report.py::Send::test_an_answer_that_is_not_http_is_tried_again`
  `scripts/test_send_report.py::Send::test_a_token_github_does_not_give_now_is_asked_for_again_and_one_it_refuses_is_not`
- A refusal by the receiver fails at once and is named.
  `scripts/test_send_report.py::Send::test_a_refusal_by_the_receiver_fails_at_once_and_is_named`
- A redirect is not followed, so neither the token nor the key that asks for it goes anywhere else.
  `scripts/test_send_report.py::Send::test_the_key_for_the_token_does_not_follow_a_redirect_either`
  `scripts/test_send_report.py::Send::test_a_redirect_is_not_followed`
- No secret, and no text of an answer or an error, is printed.
  `scripts/test_send_report.py::Send::test_a_token_or_an_address_that_cannot_be_used_fails_without_its_text`
  `scripts/test_send_report.py::Send::test_nothing_that_was_received_and_no_secret_is_printed`
- Without the right to a token, or without a `report.json`, nothing is sent and it fails. The wrong number of arguments is
  a usage error.
  `scripts/test_send_report.py::Send::test_without_the_right_to_a_token_it_says_which_right_and_sends_nothing`
  `scripts/test_send_report.py::Send::test_without_a_report_nothing_is_sent_and_it_fails`
  `scripts/test_send_report.py::Send::test_the_wrong_number_of_arguments_is_a_usage_error`

### The workflows

- The step that makes the report does not get the settings that ask for a signed token. Sending is the last step, also when a part could not be read: that report says so itself. It runs
  on a schedule, or by hand on the default branch, and never for a pull request.
  `scripts/test_repository_workflow.py::Workflows::test_the_report_is_sent_last_also_when_a_part_was_not_read_and_never_by_a_pull_request`

- Both workflows may read `actions`, `contents` and `issues`, may ask for a signed token, and nothing else; no secret is
  passed, and the shared one takes no inputs.
  `scripts/test_repository_workflow.py::Workflows::test_both_may_only_read_and_ask_for_a_signed_token_and_no_secret_is_passed`
  `scripts/test_repository_workflow.py::Workflows::test_the_shared_workflow_takes_no_inputs_and_no_secrets`
- The program is checked out at the commit of the shared workflow, so the commit a caller pins decides both.
  `scripts/test_repository_workflow.py::Workflows::test_the_program_is_the_workflow_s_own_commit_and_says_so`
- The calling repository is checked out with its full history at its default branch, whatever started the run. A pull
  request's report is therefore about the default branch.
  `scripts/test_repository_workflow.py::Workflows::test_the_caller_is_checked_out_whole_at_its_default_branch_whatever_started_the_run`
- Every action is pinned to a commit with its release in a comment, no checkout keeps the token, and no expression is
  pasted into a script.
  `scripts/test_repository_workflow.py::Workflows::test_every_action_is_pinned_to_a_commit`
  `scripts/test_repository_workflow.py::Workflows::test_every_pin_names_its_release_in_a_comment`
  `scripts/test_repository_workflow.py::Workflows::test_no_checkout_keeps_the_token`
  `scripts/test_repository_workflow.py::Workflows::test_no_expression_is_pasted_into_a_script`
- The schema's checker, `check-jsonschema`, and every package it needs come from PyPI as ready-made files, each held to
  the hash in [`scripts/check-jsonschema.txt`](../../scripts/check-jsonschema.txt). Another file is not installed, and the
  run then fails without a report.
  `scripts/test_repository_workflow.py::Workflows::test_the_schema_checker_is_installed_by_hash_only`
  `scripts/test_repository_workflow.py::Workflows::test_every_package_of_the_schema_checker_has_one_version_and_a_hash`
- No artifact is uploaded.
  `scripts/test_repository_workflow.py::Workflows::test_nothing_is_uploaded`
- control-tower's own report runs daily, by hand, and on a pull request that changes what the report is made from.
  `scripts/test_repository_workflow.py::Workflows::test_control_tower_reports_on_itself_daily_and_by_hand`
  `scripts/test_repository_workflow.py::Workflows::test_a_pull_request_runs_when_what_the_report_is_made_from_changes`

## Known limits

- **Two artifacts that share a kind of tag cannot be told apart** from a release's list of files. When one of them was last
  released before the delivery window and is not among the ten newest releases, it can be missing from the report without a
  word. Tags with a prefix of their own, such as `edu-`, avoid it.
- **An unreadable `metrics.json` on an abandoned kind of tag costs four parts in every report:** releases, delivery,
  advisories and dependencies. No newer release of that kind shows that it is not the latest. It lasts until the file is
  repaired or removed.
- **A "last measured" flag is held back** while any measurement could not be read, also when it would be right.
  `measured_at` is still in the document.
- **A check's name may hold a subproject's or a file's name.** Without it the report cannot say which check failed. Only
  a word with a slash is taken out.
- **A `package.json` or `pyproject.toml` at the root that does not parse costs all the counts,** not only its own.
- **A repository must be in `sources.toml`.** A change there, a new repository or another setting, reaches a caller only
  with the next commit it pins.

- **The right to a signed token belongs to the whole job.** The step that makes the report runs packages from PyPI and
  does not get the two settings that ask for a token. That is no wall: code in one step can tamper with a later one. A
  token could be used wherever a run of the calling repository is trusted, not only at the receiver. What limits it is
  that only the listed files of those packages can run.
- **Nothing proposes a newer schema checker.** Its list is made again by hand, with the command at its top.
- **An early refusal can look like a broken connection,** when the receiver answers before it has read the whole report. It
  is then tried again, and the log may not name the refusal.
- **A token signed with a key that GitHub published less than a minute ago can be refused** as `token`, which is not tried
  again. The next run sends.

## Out of scope

- Receiving and showing the report: the receiver and the app have a [spec](report-app.md) of their own.
- What needs several repositories or several days: the totals, the graph, the trends and what got worse.
- The other repositories' own workflow files (#231, #232). Until the daily collection stops (#235), both run.
