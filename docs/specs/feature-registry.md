# Feature registry: every file owned by a feature, every spec statement citing a test

- **Date:** 2026-12-08
- **Status:** every repository runs it as the released action `jan-ru/control-tower` (ADR-0038, #152)
- **Decision records:** [ADR-0016](../adr/0016-feature-registry.md), [ADR-0022](../adr/0022-decisions-in-the-index.md)
  (`adrs`), [ADR-0024](../adr/0024-first-cut-features.md) (`first_cut`), [ADR-0038](../adr/0038-one-released-checker.md)
  (one released checker, `untested`, `specs`)
- **Code:** [`features.toml`](../../features.toml), [`scripts/features.py`](../../scripts/features.py), tests in
  [`scripts/test_features.py`](../../scripts/test_features.py); run in [`validate.yml`](../../.github/workflows/validate.yml),
  and in every other repository through [`action.yml`](../../action.yml)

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

Two optional top-level keys set the repository's policy:

```toml
untested = 2                                # statements marked `untested` it permits; a ratchet, default 0
specs = ["**/spec/*.md", "!apps/old/**"]    # specs checked even when no feature links them; `!` excludes
```

## Running it in another repository

```yaml
- uses: actions/checkout@<sha> # v7.0.1
  with:
    persist-credentials: false
- uses: jan-ru/control-tower@<sha> # 2026.12.DD
```

The action sets up Python 3.14 and runs `scripts/features.py --root .` (input `root` to change it) on the checkout.
Releases are tagged `YYYY.0M.0D`; one that can fail a repository that passed starts its notes with **Breaking:**.
Locally: `python3 ../control-tower/scripts/features.py --root .` with a control-tower checkout beside the repository.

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
- A statement marked `` `untested` `` is reported with its line, not failed; a statement that neither cites a test
  nor says `untested` fails; a spec with no statements fails.
  `scripts/test_features.py::Statements::test_a_statement_marked_untested_is_reported_not_failed`
  `scripts/test_features.py::Statements::test_a_statement_that_neither_cites_a_test_nor_says_untested_fails`
  `scripts/test_features.py::Statements::test_a_spec_with_no_statements_fails`
- The statements marked `untested`, across every spec checked, are a ratchet against `untested` in `features.toml`
  (0 when absent): more fails, and fewer fails until the number is lowered to match. A value that is not a whole
  number of 0 or more fails.
  `scripts/test_features.py::Untested::test_more_untested_statements_than_permitted_fails`
  `scripts/test_features.py::Untested::test_fewer_untested_statements_than_permitted_fails_until_the_number_is_lowered`
  `scripts/test_features.py::Untested::test_no_untested_key_permits_none`
  `scripts/test_features.py::Untested::test_an_untested_that_is_not_a_whole_number_of_0_or_more_fails`
- A spec that no feature links is checked like a linked one when a `specs` glob selects it, and is noted as unlinked;
  a spec is checked once however it is reached. A `README.md` is never a spec, a `!` glob excludes, a `specs` glob
  that matches nothing fails, and a `specs` that is not a list of globs fails.
  `scripts/test_features.py::UnlinkedSpecs::test_a_spec_no_feature_links_is_checked_when_specs_selects_it`
  `scripts/test_features.py::UnlinkedSpecs::test_a_linked_spec_selected_by_specs_is_checked_once`
  `scripts/test_features.py::UnlinkedSpecs::test_a_broken_citation_in_an_unlinked_spec_fails`
  `scripts/test_features.py::UnlinkedSpecs::test_a_bang_glob_excludes_and_a_specs_glob_that_matches_nothing_fails`
  `scripts/test_features.py::UnlinkedSpecs::test_specs_that_is_not_a_list_of_globs_fails`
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
- The text output lists errors, a line per feature with its file count and cited statements, then notes, the
  untested count against the permitted one, and ends in `OK` or `FAIL`; `--json` prints the same as JSON.
  `scripts/test_features.py::Main::test_errors_render_as_text_and_end_in_fail`
  `scripts/test_features.py::Main::test_the_real_registry_passes`

## Out of scope

- Whether a cited test can fail for the stated reason: a review question, as in finance-tools' ADR-131.
- Titles built at run time (`it.each`'s `%s`, templates with `${}`), and regular-expression literals with
  unbalanced parentheses in JavaScript tests.
- Other runners (Go, Rust, Playwright's `test.describe`): add a resolver and a row to the table above.
- The consuming repositories' own move to the action: one pull request each, in that repository.
- The cross-repository index and browser (#42).
