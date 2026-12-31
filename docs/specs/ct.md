# ct: the index from the command line

- **Date:** 2026-12-08
- **Status:** second layer of #42; the [browser](browser.md) shows the same views
- **Decision records:** [ADR-0018](../adr/0018-ct-cli.md), [ADR-0022](../adr/0022-decisions-in-the-index.md)
  (decision records), [ADR-0023](../adr/0023-changes-between-two-indexes.md) (changes between two indexes),
  [ADR-0024](../adr/0024-first-cut-features.md) (first cuts),
  [ADR-0050](../adr/0050-each-repository-reports-for-itself.md) (the local index)
- **Code:** [`scripts/ct.py`](../../scripts/ct.py), tests in [`scripts/test_ct.py`](../../scripts/test_ct.py)

## Goal

Answer questions about every repository's structure, features, specs, tests and decision records with one command each, as text for a
person or JSON for an agent, from the index alone ([index](index.md)): the one built on this machine, or `index.json`.

## Usage

```sh
alias ct='python3 scripts/ct.py'
ct index                                       # build the local index of every repository, with your own GitHub login
ct repos                                       # every repository, its metrics and any read error
ct show finance-tools                          # branch, commit, metrics, workspaces, packages, features
ct show finance-tools/fintran --specs          # a package (by path or name), with its features' specs
ct show finance-tools/fintran --uncited        # its tests that no spec cites (--tests for all, --limit 0 for all)
ct show finance-tools#camt053-reader --tests   # a feature, its modules and the tests its spec cites
ct show control-tower/scripts/test_ct.py::Show # the tests under a file, class or describe, each cited or not
ct show my-svelte-app/src/lib/at.ts            # a module, its package and the features that own it
ct features cap-tools --without-spec
ct gaps                                        # features without a spec, statements without a test
ct find camt053                                # features, statements, modules and tests holding a text
ct adrs finance-tools --unnamed                # decision records, their status and the features naming each
ct adrs --status superseded                    # the records whose status starts with a text, case ignored
ct show control-tower/docs/adr/0022-decisions-in-the-index.md   # one record, its supersessions, its features
ct changes yesterday.json                      # what changed since a saved index, by meaning, not by text
ct changes yesterday.json --repo cap-tools     # in one repository; --index names the later index
ct ... --json                                  # the same answer as JSON
```

## Behaviour

- A repository is named in full or by its short name when only one repository has it.
  `scripts/test_ct.py::Resolve::test_a_repository_is_named_in_full_or_by_its_short_name_when_that_is_unique`
- A path after the repository names a package (by its path or its name), a module, a spec or a directory.
  `scripts/test_ct.py::Resolve::test_a_path_names_a_package_by_path_or_name_a_module_a_spec_or_a_directory`
- `<repo>#<id>` names a feature.
  `scripts/test_ct.py::Resolve::test_a_hash_names_a_feature`
- A test id names one test; a test file, class or `describe` names the tests under it.
  `scripts/test_ct.py::Resolve::test_a_test_id_names_one_test_and_a_file_or_class_the_tests_under_it`
- A reference that matches nothing exits 1, with near matches, as text on stderr or as JSON with `--json`.
  `scripts/test_ct.py::Resolve::test_a_reference_that_matches_nothing_raises_with_near_matches`
  `scripts/test_ct.py::Cli::test_a_reference_that_matches_nothing_exits_1_with_the_error_as_text_or_json`
- A repository, package or directory lists the features at home in it, and apart from them the features homed higher
  up that own some of its modules, with its counts of modules and tests.
  `scripts/test_ct.py::Show::test_a_unit_lists_the_features_at_home_in_it_and_those_homed_higher_that_own_its_files`
- `--specs` adds the specs of those features, statement by statement; on a module, the specs of its features.
  `scripts/test_ct.py::Show::test_specs_adds_the_specs_of_the_features_at_home_there`
- `--tests` and `--modules` add lists as `{"total", "items"}`, cut to `--limit` (100; 0 for all), and `--uncited` keeps
  the tests no spec cites.
  `scripts/test_ct.py::Show::test_tests_and_modules_are_paged_with_their_total_and_uncited_keeps_the_tests_no_spec_cites`
- A feature shows its home, its modules and the tests its spec cites, a parametrized case counting as its test.
  `scripts/test_ct.py::Show::test_a_feature_shows_its_modules_and_the_tests_its_spec_cites_a_parametrized_case_as_its_test`
- A test shows whether it is cited and the statements that cite it.
  `scripts/test_ct.py::Show::test_a_test_shows_the_statements_that_cite_it`
- The answers are the same from an index that lists every test (version 1) or only the uncited ones by file
  (version 2, ADR-0019).
  `scripts/test_ct.py::Show::test_the_answers_are_the_same_from_an_index_listing_every_test_or_only_the_uncited_ones_by_file`
- `repos` lists every repository with its metrics and any read error.
  `scripts/test_ct.py::Lists::test_repos_lists_every_repository_with_its_metrics_and_any_read_error`
- The metrics line ends with `N lines of code` when the index counts them, and says nothing about lines otherwise.
  `scripts/test_ct.py::Lists::test_the_metrics_line_adds_the_lines_of_code_when_the_index_counts_them`
- `features` filters by repository and by whether a feature has a spec.
  `scripts/test_ct.py::Lists::test_features_filters_by_repository_and_by_whether_a_spec_exists`
- `gaps` lists the features without a spec, the statements without a test, and the uncited tests per repository.
  `scripts/test_ct.py::Lists::test_gaps_lists_features_without_a_spec_and_statements_without_a_test`
- A first cut is not a gap: `gaps` leaves it out, and where a feature is listed it reads `[first cut]`, not
  `[NO SPEC]`.
  `scripts/test_ct.py::Lists::test_a_first_cut_is_not_a_gap_and_is_labelled_where_a_feature_is_listed`
- `find` matches feature ids and names, statements, module paths and test ids, case ignored.
  `scripts/test_ct.py::Lists::test_find_matches_feature_names_statements_modules_and_tests_ignoring_case`
- `adrs` lists each repository's decision records with their status and the features naming each, and apart from
  them the repositories whose records the index has not read; `--status` keeps the records whose status starts with
  the text, case ignored, and `--unnamed` those no feature names.
  `scripts/test_ct.py::Decisions::test_adrs_lists_the_records_of_each_repository_with_their_status_and_the_features_naming_them`
  `scripts/test_ct.py::Decisions::test_adrs_keeps_the_records_whose_status_starts_with_a_text_or_that_no_feature_names`
- A record's path names it: its title, status, date, the records it supersedes and is superseded by, and the
  features that name it.
  `scripts/test_ct.py::Decisions::test_a_record_path_names_the_record_with_its_supersessions_and_the_features_naming_it`
- A feature shows the records it names beside its spec, a record the index does not list by its path alone; a feature
  the index has not read for records shows `null` ("not read"), not an empty list ("none").
  `scripts/test_ct.py::Decisions::test_a_feature_shows_its_records_none_as_an_empty_list_and_unread_as_null`
- As text, a record reads as its path, `[status]` and title, a record no feature names is marked so, `repos` counts
  each repository's records and those no feature names, and a feature says when its records were not read.
  `scripts/test_ct.py::Decisions::test_adrs_a_record_and_a_feature_print_their_decisions_as_text_or_json`
- `changes <old index>` compares a saved index (a path or URL) with the one `ct` reads, by identity: a repository by
  its name, a feature by its id, a statement by its spec and its text without its citations, a decision record by its
  path. `generated_at`, `checked_at` and a statement's line are not changes, and two indexes alike list no repository.
  What one of the two has not read (an older index without decision records, a repository that could not be read)
  is not compared, so it never shows as removed or added; a metric only one of them has is not compared either.
  `scripts/test_ct.py::Changes::test_nothing_changed_and_what_one_index_did_not_read_is_no_change`
  `scripts/test_ct.py::Changes::test_a_repository_unread_on_one_side_reports_its_commit_and_compares_nothing_inside`
- Per repository, `changes` lists the features added or removed and those that gained or lost their spec.
  `scripts/test_ct.py::Changes::test_features_are_added_removed_and_gain_or_lose_their_spec`
- It lists the statements added or removed and those whose cited tests went from none to some or back; citing one
  more test is no change, and a reworded statement is one removed and one added.
  `scripts/test_ct.py::Changes::test_a_statement_is_its_spec_and_its_text_without_citations_and_reports_gaining_or_losing_tests`
- It lists the decision records added or removed and those whose status changed.
  `scripts/test_ct.py::Changes::test_decision_records_are_added_removed_and_change_status`
- A repository added or removed is reported as that, its contents not compared; a changed one with its commit moved
  and each metric both indexes have that changed, old and new; then the index's own metrics. The count is one per
  repository added or removed and per item and metric changed; a moved commit alone does not count.
  `scripts/test_ct.py::Changes::test_repositories_are_added_removed_or_changed_with_their_commit_and_metrics_old_and_new`
- `--repo` keeps one repository, named in either index; a name in neither exits 1 with near matches.
  `scripts/test_ct.py::Changes::test_repo_narrows_to_one_repository_named_in_either_index`
- `changes` prints text, one line per change (`+` added, `-` removed, `~` changed), or the view with `--json`; an
  earlier index that cannot be read or is not an index exits 2 with the reason.
  `scripts/test_ct.py::Changes::test_changes_prints_text_or_json_and_an_earlier_index_that_cannot_be_read_exits_2`
- `--json`, `--index` and `--refresh` work before the command and after it. After `index` only `--json` does: it builds an
  index and reads none.
  `scripts/test_ct.py::Local::test_a_shared_flag_works_before_the_subcommand_and_after_it`
- Every command prints text, or with `--json` the same view as JSON; text drops a statement's citations.
  `scripts/test_ct.py::Cli::test_json_prints_the_view_and_text_drops_the_citations_from_statements`
- The index is read from `--index` or `CT_INDEX` (a path or URL), else from the local index when it is there, else
  from the `history` branch through a cache in `$XDG_CACHE_HOME/ct` (`~/.cache/ct`) younger than an hour.
  `scripts/test_ct.py::Local::test_the_index_is_the_one_named_else_ct_index_s_else_the_local_else_the_downloaded_one`
  `scripts/test_ct.py::Load::test_the_index_comes_from_a_path_a_url_or_github_through_a_cache_younger_than_an_hour`
  `scripts/test_ct.py::Load::test_settings_read_ct_index_and_the_xdg_cache`
- Without `--index` and `CT_INDEX` (an empty one counts as not set), `--refresh` fetches the `history` branch's index
  anyway, past the local one, which it leaves alone. With either of them it does nothing.
  `scripts/test_ct.py::Local::test_an_empty_ct_index_counts_as_not_set`
  `scripts/test_ct.py::Local::test_refresh_fetches_the_public_index_past_the_local_one`
  `scripts/test_ct.py::Load::test_the_index_comes_from_a_path_a_url_or_github_through_a_cache_younger_than_an_hour`
- `index` builds the index of every repository `index.py` reads, through `gh` with the owner's login, and writes
  `local-index.json` in the cache directory, never the downloaded copy. The file is readable by its owner only, and a
  cache directory `index` creates is too: it names private repositories' features and tests.
  `scripts/test_ct.py::Local::test_index_writes_the_local_index_for_its_owner_only_and_leaves_the_downloaded_copy`
- `index` writes beside the local index and renames over it, so a build that fails leaves the one before, and it
  replaces one that cannot be read, saying on stderr that its `changes` are lost.
  `scripts/test_ct.py::Local::test_a_write_that_fails_leaves_the_local_index_as_it_was`
  `scripts/test_ct.py::Local::test_index_replaces_a_local_index_that_cannot_be_read_and_says_its_changes_are_lost`
- `index` gives each repository's `changes`, where its non-conformance counts last moved, from the local index before.
  `scripts/test_ct.py::Local::test_a_count_that_moved_since_the_local_index_before_is_carried_over`
- A run that reads no repository writes nothing, so an earlier local index keeps its content and its age, and without
  one `ct` goes on reading the `history` branch's; it says so and exits 1, with `--json` as `"written": false`.
  `scripts/test_ct.py::Local::test_a_first_run_that_reads_no_repository_writes_nothing_and_ct_reads_the_public_index`
  `scripts/test_ct.py::Local::test_a_later_run_that_reads_no_repository_leaves_the_local_index_untouched`
- `index` builds in a directory named `local-index-build-*` in the cache directory, and first removes those an
  interrupted run left there more than a day ago.
  `scripts/test_ct.py::Local::test_a_build_works_in_a_directory_with_that_prefix`
  `scripts/test_ct.py::Local::test_temporary_directories_an_interrupted_run_left_are_removed_after_a_day`
- A repository `index` cannot read is named with its error, keeps its entry of the local index before, and the exit
  code is 1; with `--json`, `index` prints the file, whether it was written, the number of repositories and those not
  read.
  `scripts/test_ct.py::Local::test_a_repository_that_cannot_be_read_is_named_keeps_its_earlier_entry_and_exits_1`
- A local index older than a day is used, and its age in days is said on stderr, so `--json` output stays JSON.
  `scripts/test_ct.py::Local::test_a_local_index_older_than_a_day_says_its_age_on_stderr_and_json_stays_json`
- A local index that cannot be read or is not an index exits 2, saying so on stderr with the advice to run `ct index`;
  the `history` branch's is not read in its place.
  `scripts/test_ct.py::Local::test_an_unreadable_local_index_exits_2_and_says_to_build_it_again`

## Out of scope

- Writing outside `ct`'s cache directory, where only `index` (the local index) and a fetch of the `history` branch's
  (the downloaded copy) write.
- Spec contents beyond the statements, which the index does not copy (ADR-0017); read the file in the repository.
- An MCP server: the views are the functions it would call.
