# Index: every repository's structure, features, specs and tests in one file

- **Date:** 2026-12-08
- **Status:** first layer of #42; the CLI and the GUI that read it come later
- **Decision records:** [ADR-0017](../adr/0017-cross-repo-index.md), and
  [ADR-0019](../adr/0019-index-lists-only-uncited-tests.md) (proposed: only uncited tests, by file)
- **Code:** [`scripts/index.py`](../../scripts/index.py), tests in [`scripts/test_index.py`](../../scripts/test_index.py);
  run in [`collect.yml`](../../.github/workflows/collect.yml) after `dependencies.py`

## Goal

One file that the CLI, the GUI and the report can read to walk every repository from the top (repository, workspace,
package, module) and across (features, their specs, the tests those cite), and to count what is missing: features
without a spec, statements without a test, tests no spec cites.

## The file: `index.json` on `history`

```json
{"version": 2, "generated_at": "…", "metrics": {…totals…},
 "repos": {"jan-ru/finance-tools": {
   "checked_at": "…", "branch": "main", "commit": "<sha>",
   "registry": true, "check_errors": [],
   "workspaces": [{"kind": "uv", "manifest": "pyproject.toml", "members": ["fintran", …]}],
   "packages": [{"path": "fintran", "name": "fintran", "manifest": "pyproject.toml", "workspace": "uv"}],
   "modules": [{"path": "fintran/src/fintran/readers/camt053.py", "package": "fintran", "features": ["camt053-reader", "fintran"]}],
   "features": [{"id": "camt053-reader", "name": "…", "spec": "fintran/spec/camt053.md", "files": 4,
                 "home": {"kind": "package", "path": "fintran"}}],
   "specs": [{"path": "fintran/spec/camt053.md", "features": ["camt053-reader"],
              "statements": [{"line": 12, "text": "…", "tests": ["fintran/tests/…::test_x"], "untested": false}]}],
   "uncited_tests": {"fintran/tests/readers/test_mt940.py": ["TestHeader::test_y", "test_z"]},
   "metrics": {"features": 49, "features_with_spec": 5, "features_without_spec": 44, "specs": 5, "statements": 98,
               "statements_citing_tests": 98, "statements_untested": 0, "tests": 14572, "tests_cited": 322,
               "tests_uncited": 14250}}}}
```

## Behaviour

- Each repository is read at its default branch's head commit, as one tarball, and the index records the branch, the
  commit and when; the totals add up every repository's metrics.
  `scripts/test_index.py::Build::test_each_repository_is_indexed_at_its_default_branch_head_with_totals`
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
- A module is a source file that is not a test, with its package and the features that own it.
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
- The metrics count features with and without a spec, specs, statements with and without a test, and tests cited and
  not cited.
  `scripts/test_index.py::Repo::test_the_metrics_count_features_statements_and_tests`
- A repository without `features.toml` is indexed with no features, and all its tests uncited.
  `scripts/test_index.py::Repo::test_a_repository_without_a_registry_is_indexed_without_features`

## Out of scope

- The CLI (`ct … --json`) and the GUI (#42's next layers), and a section in `REPORT.md`.
- Spec contents beyond their statements: the browser fetches a spec from GitHub when it is opened.
- Workspaces declared below the root (a package with its own lockfile), Cargo and Go workspaces.
- Package-level dependency edges within a repository.
