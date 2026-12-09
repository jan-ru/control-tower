# Feature registry: every file owned by a feature, every spec statement citing a test

- **Date:** 2026-12-08
- **Status:** pilot in control-tower (#42); the other repositories adopt it separately
- **Decision records:** [ADR-0016](../adr/0016-feature-registry.md), [ADR-0022](../adr/0022-decisions-in-the-index.md)
  (`adrs`), [ADR-0024](../adr/0024-first-cut-features.md) (`first_cut`)
- **Code:** [`features.toml`](../../features.toml), [`scripts/features.py`](../../scripts/features.py), tests in
  [`scripts/test_features.py`](../../scripts/test_features.py); run in [`validate.yml`](../../.github/workflows/validate.yml)

## Goal

Close the problem space of a repository: every file it tracks belongs to a named feature, and what a feature does is
written down as statements that each point at the test proving them. The same registry, in every repository and every
language, is what the browser of issue #42 will index.

## The registry: `features.toml`

```toml
ignore = ["README.md", "docs/**"]   # globs that are not code and need no owner

[[feature]]
id = "dependency-graph"                    # lowercase words joined by hyphens, unique in the repository
name = "How the repositories depend on each other"
spec = "docs/specs/dependency-graph.md"    # optional
adrs = ["docs/adr/0015-dependency-graph.md"]   # optional: the decision records that shaped it
code = ["scripts/dependencies.py", "scripts/test_dependencies.py", "dependencies.toml"]
# first_cut = true                         # optional: a whole package or tree, specced only as parts are split out
```

Globs are relative to the repository root, and `**` spans directories. A file may belong to several features.

## Specs and citations

A spec's statements are the top-level bullets of its `## Behaviour` section (its `###` subsections included). The
other sections (Goal, Decisions, Out of scope) are prose. A spec with no `## Behaviour` section is all statements, as
finance-tools' ADR-131 specs are: every top-level bullet in it counts. A statement ends in one or more test ids, each in backticks:

| Runner | Test id |
|---|---|
| pytest, unittest | `path/to/test_x.py::Class::test_name`, pytest's node id; a `[case]` suffix is allowed |
| Vitest, Jest | `path/to/x.test.ts::describe title::test title`, the titles as written, outermost first |

The path is from the repository root.

## Behaviour

- A registry that owns every tracked file, and whose specs cite tests that exist, passes.
  `scripts/test_features.py::Ownership::test_a_registry_that_owns_every_file_and_cites_real_tests_passes`
  `scripts/test_features.py::Main::test_the_real_registry_passes`
- A tracked file that no feature owns and no `ignore` glob matches fails the check.
  `scripts/test_features.py::Ownership::test_a_file_no_feature_owns_fails`
  `scripts/test_features.py::Ownership::test_an_ignored_file_needs_no_owner`
- `**` spans directories, and `*` stays within one.
  `scripts/test_features.py::Ownership::test_double_star_spans_directories`
- A glob that matches no tracked file fails, so a registry cannot go stale silently.
  `scripts/test_features.py::Ownership::test_a_glob_that_matches_nothing_fails`
- A file may belong to two features.
  `scripts/test_features.py::Ownership::test_a_file_may_belong_to_two_features`
- A malformed registry fails, naming each problem: unknown keys, a bad or repeated id, a missing name, empty code; one
  that does not parse fails alone, without reporting every file as an orphan.
  `scripts/test_features.py::Registry::test_a_malformed_registry_names_each_problem`
  `scripts/test_features.py::Registry::test_a_registry_that_does_not_parse_fails`
- A spec path that does not exist fails; a feature without a spec is reported, not failed.
  `scripts/test_features.py::Registry::test_a_missing_spec_fails`
  `scripts/test_features.py::Registry::test_a_feature_without_a_spec_is_reported_not_failed`
- A feature marked `first_cut = true` owns a whole package or tree and is specced only as parts are split out: it is
  noted apart from the features without a spec. A first cut with a spec fails, as does a `first_cut` that is not a
  boolean.
  `scripts/test_features.py::Registry::test_a_first_cut_is_reported_apart_from_the_features_without_a_spec`
  `scripts/test_features.py::Registry::test_a_first_cut_with_a_spec_or_a_first_cut_that_is_not_a_boolean_fails`
- A feature may name the decision records that shaped it in `adrs`, paths from the repository root; a path that is
  not a file fails, as does an `adrs` that is not a list of paths. A record no feature names is not a gap.
  `scripts/test_features.py::Decisions::test_a_feature_names_its_decision_records_by_path`
  `scripts/test_features.py::Decisions::test_a_decision_record_that_is_not_a_file_fails`
  `scripts/test_features.py::Decisions::test_adrs_that_is_not_a_list_of_paths_fails`
- control-tower's own features name the decision records that shaped them; ADR-0001, about the whole repository, is
  named by none.
  `scripts/test_features.py::Main::test_control_tower_s_features_name_the_decisions_that_shaped_them`
- Only top-level bullets under `## Behaviour` are statements; a nested bullet belongs to the one above it. A spec
  without that section is all statements.
  `scripts/test_features.py::Statements::test_only_top_level_bullets_under_behaviour_are_statements`
  `scripts/test_features.py::Statements::test_a_spec_without_a_behaviour_section_is_all_statements`
- A citation is a backticked path with an extension followed by `::`, the path any characters but spaces (so SvelteKit's
  `(group)` and `[param]` work); other code spans are not citations.
  `scripts/test_features.py::Statements::test_citations_are_backticked_test_ids_and_other_code_spans_are_not`
  `scripts/test_features.py::Statements::test_a_path_with_route_groups_and_parameters_is_a_citation`
- A statement without a citation is reported with its line, not failed; a spec with no statements fails.
  `scripts/test_features.py::Statements::test_a_statement_without_a_citation_is_reported_not_failed`
  `scripts/test_features.py::Statements::test_a_spec_with_no_statements_fails`
- A citation that does not resolve fails, naming the spec, its line and why.
  `scripts/test_features.py::Statements::test_a_citation_that_does_not_resolve_fails_with_its_line`
- A Python test id resolves, by the file's AST, to a `test` function in a class or at module level; anything else,
  a file that does not parse or exist, or an extension without a resolver, does not.
  `scripts/test_features.py::Python::test_a_method_in_a_class_and_a_module_function_resolve`
  `scripts/test_features.py::Python::test_what_is_not_a_test_function_does_not_resolve`
  `scripts/test_features.py::Python::test_a_file_that_does_not_parse_or_exist_does_not_resolve`
- A JavaScript or TypeScript test id resolves when each title is a `describe` called inside the one before it and the
  last is an `it` or `test`, with modifiers (`.skip`, `.effect`) and any quote; parentheses in strings and
  comments are skipped.
  `scripts/test_features.py::JavaScript::test_a_test_inside_its_describe_resolves_with_modifiers_and_any_quote`
  `scripts/test_features.py::JavaScript::test_a_test_under_the_wrong_describe_does_not_resolve`
  `scripts/test_features.py::JavaScript::test_a_describe_is_not_a_test_and_a_test_is_not_a_describe`
  `scripts/test_features.py::JavaScript::test_a_top_level_test_resolves_by_its_title_alone`
- The text output lists errors, a line per feature with its file count and cited statements, then notes, and ends
  in `OK` or `FAIL`; `--json` prints the same as JSON.
  `scripts/test_features.py::Main::test_errors_render_as_text_and_end_in_fail`
  `scripts/test_features.py::Main::test_the_real_registry_passes`

## Out of scope

- Whether a cited test can fail for the stated reason: a review question, as in finance-tools' ADR-131.
- Titles built at run time (`it.each`'s `%s`, templates with `${}`), and regular-expression literals with
  unbalanced parentheses in JavaScript tests.
- Other runners (Go, Rust, Playwright's `test.describe`): add a resolver and a row to the table above.
- A ratchet on uncited statements; they are reported only.
- The cross-repository index and browser (#42).
