# Index: every repository's structure, features, specs and tests in one file

- **Date:** 2026-12-08
- **Status:** first layer of #42; the CLI and the GUI that read it come later
- **Decision records:** [ADR-0017](../adr/0017-cross-repo-index.md), superseded by
  [ADR-0019](../adr/0019-index-lists-only-uncited-tests.md) (only uncited tests, by file), itself superseded by
  [ADR-0035](../adr/0035-size-is-lines-of-code-without-tests.md) (size: lines of code without tests);
  [ADR-0022](../adr/0022-decisions-in-the-index.md) (decision records); [ADR-0024](../adr/0024-first-cut-features.md) (first cuts)
- **Code:** [`scripts/index.py`](../../scripts/index.py), tests in [`scripts/test_index.py`](../../scripts/test_index.py);
  run in [`collect.yml`](../../.github/workflows/collect.yml) after `dependencies.py`

## Goal

One file that the CLI, the GUI and the report can read to walk every repository from the top (repository, workspace,
package, module) and across (features, their specs, the tests those cite), and to count what is missing: features
without a spec, statements without a test, tests no spec cites.

## The file: `index.json` on `history`

```json
{"version": 3, "generated_at": "…", "metrics": {…totals…},
 "repos": {"jan-ru/finance-tools": {
   "checked_at": "…", "branch": "main", "commit": "<sha>",
   "registry": true, "check_errors": [],
   "workspaces": [{"kind": "uv", "manifest": "pyproject.toml", "members": ["fintran", …]}],
   "packages": [{"path": "fintran", "name": "fintran", "manifest": "pyproject.toml", "workspace": "uv", "lines": 5210}],
   "modules": [{"path": "fintran/src/fintran/readers/camt053.py", "package": "fintran", "features": ["camt053-reader", "fintran"], "lines": 212}],
   "features": [{"id": "camt053-reader", "name": "…", "spec": "fintran/spec/camt053.md",
                 "adrs": ["docs/adr/fintran/0108-fintran-declared-public-surface.md"], "files": 4,
                 "home": {"kind": "package", "path": "fintran"}}],
   "specs": [{"path": "fintran/spec/camt053.md", "features": ["camt053-reader"],
              "statements": [{"line": 12, "text": "…", "tests": ["fintran/tests/…::test_x"], "untested": false}]}],
   "uncited_tests": {"fintran/tests/readers/test_mt940.py": ["TestHeader::test_y", "test_z"]},
   "adrs": [{"path": "docs/adr/workspace/0007-openbb-connector-backing.md", "title": "ADR-007: …",
             "status": "Superseded by ADR-069, ADR-070", "date": "2026-06-21", "supersedes": [],
             "superseded_by": ["docs/adr/workspace/0069-openbb5-core-economy-ecb-only.md", "…"]}],
   "metrics": {"features": 49, "features_with_spec": 5, "features_without_spec": 44, "specs": 5, "statements": 98,
               "statements_citing_tests": 98, "statements_untested": 0, "tests": 14572, "tests_cited": 322,
               "tests_uncited": 14250, "adrs": 145, "adrs_by_status": {"Accepted": 120, "Superseded": 20, "…": 5},
               "adrs_unnamed": 140, "loc": 38120, "loc_files": 410}}}}
```

`lines` on a module is its non-blank lines and on a package the sum of its modules'; `loc` and `loc_files` in a
repository's `metrics` are the lines and files of all its modules, and in the totals the sum over the repositories.
The `version` is 3 since `lines`, `loc` and `loc_files` were added.

## Behaviour

- Each repository is read at its default branch's head commit, as one tarball, and the index records the branch, the
  commit and when; the totals add up every repository's metrics.
  `scripts/test_index.py::Build::test_each_repository_is_indexed_at_its_default_branch_head_with_totals`
- The index records whether each repository is private, as GitHub's repository record says.
  `scripts/test_index.py::Build::test_the_index_records_whether_each_repository_is_private`
- The repositories are the dependency graph's: the sources, `dependencies.toml`'s `repos` and the collector.
  `scripts/test_index.py::Build::test_the_repositories_are_those_the_dependency_graph_reads`
- A repository that cannot be read keeps its last entry with the error (none, with `checked_at` null, if it was never
  read), and its old metrics still count in the totals.
  `scripts/test_index.py::Build::test_an_unreadable_repository_keeps_its_last_entry_and_says_why`
- A tarball's paths are relative to its top directory, symlinks are listed but not written, and a path that would
  climb out of the target is skipped.
  `scripts/test_index.py::Unpack::test_paths_are_relative_to_the_top_directory_and_symlinks_are_listed_not_written`
  `scripts/test_index.py::Unpack::test_a_path_that_climbs_out_is_skipped`
- A workspace is a root `[tool.uv.workspace]` (members less `exclude`), `pnpm-workspace.yaml` (`packages`, block or
  flow list, `!` excluding) or package.json `workspaces` (a list, or under `packages`); its members are the matching
  directories that hold the manifest.
  `scripts/test_index.py::Workspaces::test_a_uv_workspace_lists_its_members_less_the_excluded`
  `scripts/test_index.py::Workspaces::test_pnpm_globs_read_block_and_flow_lists_with_negation`
  `scripts/test_index.py::Workspaces::test_npm_workspaces_as_a_list_or_under_packages`
- A package is a workspace member, named from its manifest, plus the root when its manifest names it or when there is
  no workspace; a file belongs to the innermost package that holds it.
  `scripts/test_index.py::Workspaces::test_pnpm_globs_read_block_and_flow_lists_with_negation`
  `scripts/test_index.py::Workspaces::test_a_repository_without_a_workspace_is_one_package_at_the_root`
- A module is a source file that is code (see below), with its package and the features that own it.
  `scripts/test_index.py::Repo::test_modules_are_source_files_with_their_package_and_features_and_tests_are_not_modules`
- A feature's `home` is the smallest unit holding all its files: the module when it owns one file, else the package,
  else the workspace, else the repository.
  `scripts/test_index.py::Repo::test_a_feature_lives_in_the_smallest_unit_that_holds_its_files`
- Test files are found by name: `test_*.py`, `*_test.py`, `*.test.*` and `*.spec.*` for JavaScript and TypeScript.
  `scripts/test_index.py::Tests::test_test_files_are_found_by_name`
- A Python test is a `test` function at module level or in a class, nested classes included; a file that does not
  parse has none.
  `scripts/test_index.py::Tests::test_python_tests_are_test_functions_at_module_level_and_in_nested_classes`
- A JavaScript or TypeScript test is an `it` or `test` title under the `describe` titles that enclose it, as
  `features.py` resolves a citation; `test.describe` is a group, and a `.todo` is not a test.
  `scripts/test_index.py::Tests::test_javascript_tests_are_titles_under_their_describes_and_todos_are_left_out`
- Each spec's statements are listed with the test ids they cite, and marked `untested` when they say so; a test is
  cited when a statement names it, a pytest `[case]` suffix naming the same test. Only the tests no statement cites
  are listed, by file, each by its names after the path; a cited test is known from the statement that cites it.
  `scripts/test_index.py::Repo::test_only_uncited_tests_are_listed_by_file_and_a_parametrized_citation_cites_its_test`
- The metrics count features with and without a spec, specs, statements with and without a test, tests cited and
  not cited, and decision records: all of them, by status, and those no feature names (not a gap).
  `scripts/test_index.py::Repo::test_the_metrics_count_features_statements_and_tests`
  `scripts/test_index.py::Decisions::test_a_feature_carries_the_records_it_names_and_the_metrics_count_them_by_status_and_unnamed`
- A feature carries `first_cut`; a first cut is counted as `features_first_cut`, not among the features without a
  spec.
  `scripts/test_index.py::Repo::test_a_first_cut_is_marked_and_counted_apart_from_the_features_without_a_spec`
- A repository without `features.toml` is indexed with no features, and all its tests uncited.
  `scripts/test_index.py::Repo::test_a_repository_without_a_registry_is_indexed_without_features`
- A decision record is a Markdown file under a `docs/adr` directory at any depth, other than a `README.md`; the
  records are listed by path, the only identity, since numbers repeat within a repository.
  `scripts/test_index.py::Decisions::test_every_markdown_file_under_a_docs_adr_directory_but_a_readme_is_a_record`
- A record's title is its first `# ` heading as written; its status and date come from its front matter, else from a
  `**Status:**` / `**Date:**` line (bulleted or not) above the first `## ` heading.
  `scripts/test_index.py::Decisions::test_status_and_date_come_from_the_front_matter_else_from_a_line_above_the_first_section`
- The records it supersedes and is superseded by are the links on a `**Supersedes:**` / `**Superseded by:**` line
  (a `**Superseded:** <date> by [ADR](path)` line counts as `**Superseded by:**`), resolved from the record's own
  directory, an anchor dropped, and kept only when they name a record of the same repository.
  `scripts/test_index.py::Decisions::test_supersession_links_resolve_from_the_record_s_directory_to_records_of_the_repository`
  `scripts/test_index.py::Decisions::test_a_superseded_line_with_a_date_counts_like_superseded_by`
- The relation is closed both ways: when one record states it, the other lists it too, so a record that only the
  newer one names as superseded still shows its successor.
  `scripts/test_index.py::Decisions::test_supersession_is_closed_both_ways_when_only_one_record_states_it`
- A record whose fields cannot be read is listed with them empty, not dropped and not failed.
  `scripts/test_index.py::Decisions::test_a_record_that_cannot_be_read_is_listed_with_empty_fields`
- Each feature lists the records its `features.toml` entry names; the totals count every repository's records by
  the first word of their status (`Superseded by ADR-N` as `Superseded`); a kept entry from before has no records and
  adds none.
  `scripts/test_index.py::Decisions::test_a_feature_carries_the_records_it_names_and_the_metrics_count_them_by_status_and_unnamed`
  `scripts/test_index.py::Build::test_the_totals_count_the_records_of_every_repository_by_status`
- A line counts when it has a non-whitespace character; comments count; a file that isn't UTF-8 is counted with
  replacements, and a module that isn't a regular file has no `lines`.
  `scripts/test_index.py::Size::test_a_line_counts_when_it_has_a_non_whitespace_character_comments_included`
- Test support is a test-named file, a file under `test`, `tests`, `__tests__`, `e2e` or `fixtures`, or a `conftest.py`.
  `scripts/test_index.py::Size::test_test_support_is_a_test_name_a_test_directory_or_conftest`
- Generated or vendored code is under `dist`, `build` or `vendor`, a `*.min.js`, or a path the root `.gitattributes`
  marks `linguist-generated` or `linguist-vendored`, matched as git matches patterns. As in git, the last line that
  names an attribute and matches the path decides it: set or `=true` is on; `-attr`, `!attr` and any other value are
  off.
  `scripts/test_index.py::Size::test_generated_or_vendored_is_a_build_directory_a_minified_file_or_a_linguist_attribute`
  `scripts/test_index.py::Size::test_the_last_line_that_matches_a_path_decides_each_linguist_attribute`
  `scripts/test_index.py::Size::test_a_pattern_without_a_slash_matches_the_name_at_any_depth_one_with_a_slash_from_the_root`
- Neither is a module, and test discovery is unchanged.
  `scripts/test_index.py::Repo::test_test_support_and_generated_code_are_not_modules_and_no_test_id_is_lost`
- Lines are summed per package and per repository; lines in no package count for the repository only.
  `scripts/test_index.py::Repo::test_lines_are_counted_per_module_summed_per_package_and_per_repository`
- The totals sum `loc` and `loc_files`; a kept entry from before v3 adds nothing.
  `scripts/test_index.py::Build::test_each_repository_is_indexed_at_its_default_branch_head_with_totals`
  `scripts/test_index.py::Build::test_a_kept_entry_from_before_the_size_adds_nothing_to_the_totals`
- A repository's `open_issues` is the open issues in it, pull requests not counted. When GitHub cannot give the count,
  or answers incompletely, it is left out with a warning on stderr, never 0, and the rest of the entry is unaffected.
  `scripts/test_index.py::Build::test_each_repository_records_its_open_issues_and_one_that_cannot_be_counted_leaves_it_out`
  `scripts/test_index.py::Build::test_an_incomplete_search_answer_is_not_a_count`
- A repository that cannot be read keeps its last entry without `open_issues`, so no old count stands beside a new date.
  `scripts/test_index.py::Build::test_a_kept_entry_drops_its_open_issues`
- The accepted non-conformances a repository records in files are counted by their entries (lines that are neither blank
  nor `#` comments; the data rows of the infrastructure table): `baseline_entries` over its `*_baseline.txt` files,
  `known_test_failures` from `docs/known-test-failures.tsv`, `infrastructure_not_in_code`. A repository without the
  file is not measured, never 0; a file with no entries is 0.
  `scripts/test_index.py::Recorded::test_baselines_known_failures_and_infrastructure_are_counted_by_their_entries`
  `scripts/test_index.py::Recorded::test_a_repository_without_the_file_is_not_measured_rather_than_0`
  `scripts/test_index.py::Recorded::test_a_list_file_with_no_entries_counts_0`
- `changes` holds, for each of those counts and `statements_untested`, the earlier value and the date of its last move,
  kept while the count stays; a count the earlier index did not measure has none.
  `scripts/test_index.py::Recorded::test_a_count_records_where_it_last_moved_and_keeps_it_while_it_stays`
  `scripts/test_index.py::Recorded::test_a_count_that_is_no_longer_measured_has_no_move`
  `scripts/test_index.py::Recorded::test_the_index_entry_carries_the_counts_and_their_changes`

## Known gaps

- Only the root `.gitattributes` and its two `linguist-*` attributes are read; a directory named `build`, `dist` or
  `vendor` is excluded at any depth, even if it holds source.

## Out of scope

- A decision record's text: the browser links to the file at the indexed commit (ADR-0022).
- The CLI (`ct … --json`) and the GUI (#42's next layers), and a section in `REPORT.md`.
- Spec contents beyond their statements: the browser fetches a spec from GitHub when it is opened.
- Workspaces declared below the root (a package with its own lockfile), Cargo and Go workspaces.
- Package-level dependency edges within a repository.
