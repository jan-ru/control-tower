---
status: Accepted
date: 2026-12-08
decision-makers: Jan-Ru Muller (sole maintainer)
---
# ADR-0016: Each repository lists its features in `features.toml`, owning every file, and each spec statement cites its test by a language-agnostic id

- **Proposed:** 2026-12-08, with the pilot in control-tower (#42).
- **Accepted:** 2026-12-09, by the owner.
- **Component:** [`features.toml`](../../features.toml), [`scripts/features.py`](../../scripts/features.py),
  [`docs/specs/`](../specs/); spec: [feature registry](../specs/feature-registry.md)
- **Related:** finance-tools' ADR-131 (a spec describes what the code does now, each statement citing its test), which
  this generalizes; finance-tools' ADR-103 (StrictDoc as its requirements site), which stays

## Context

Issue #42 asks for a browser over the repositories: repository, workspace, package, module, with features cutting
across them, and a "closed problem space": no code that belongs to no feature, no feature whose behaviour is not
written down, no written behaviour that no test proves.

finance-tools already has the second half for Python: ADR-131 specs, whose bullets end in pytest node ids, checked by
`spec_citations`. Nothing says which feature a file belongs to, and three of the five repositories are TypeScript with
Vitest, which have no node ids.

StrictDoc and OpenFastTrace were considered as the cross-repository backbone and not taken: they model documents and
requirements, not repositories and packages; StrictDoc's code-to-requirement links are experimental (which is why
finance-tools' ADR-103 avoids them), and both add a second format beside the Markdown specs.

## Decision

1. **`features.toml` at the root of each repository** lists its features: `id` (lowercase words joined by hyphens,
   unique in the repository), `name`, `code` (globs of the files it owns, `**` spanning directories) and an optional
   `spec` (a Markdown path). A top-level `ignore` lists the globs that are not code.
2. **Every tracked file is owned.** A file that no feature's `code` and no `ignore` glob matches fails the check. A
   file may belong to several features, since features cut across files. A glob that matches nothing fails too, so
   the registry cannot drift from the tree.
3. **A spec's statements are the top-level bullets of its `## Behaviour` section.** The other sections stay prose. A
   spec without that section is all statements, which is finance-tools' ADR-131 layout. Each statement ends in one or
   more test ids in backticks.
4. **A test id is the test file's path from the repository root, then each enclosing name, joined by `::`.** For
   pytest and unittest that is the node id (`scripts/test_x.py::Class::test_y`, a `[case]` suffix allowed); for
   Vitest and Jest it is the `describe` titles and the `it`/`test` title as written
   (`src/x.test.ts::render::aligns the columns`). One syntax for every runner; a resolver per language.
5. **Citations are resolved without running anything**: Python by its AST, JavaScript and TypeScript by the titles of
   `describe`/`it`/`test` calls and the parentheses that enclose them. A citation that does not resolve fails.
6. **Gaps are reported, not failed**, for now: a feature without a spec, and a statement without a citation. A
   statement may be marked `untested`, as ADR-131 writes it. A ratchet can follow once the gaps are known in every
   repository.
7. **One stdlib script per repository**, `scripts/features.py` here, with `--json` for the index #42 will build. It
   runs in the repository's required CI job (`validate.yml` here).
8. **Adoption is per repository**, in its own pull request, starting here. A repository with its own check (finance-
   tools' `spec_citations`) may keep it, provided it accepts the same `features.toml` and test-id syntax.

## Considered options

- **StrictDoc or OpenFastTrace as the backbone.** Rejected, see Context. StrictDoc stays finance-tools' requirements
  site and may later be an export target (ReqIF).
- **Ownership by directory convention** (a feature is a directory). Rejected: features cut across directories here
  (`collect.py` serves three) and in finance-tools.
- **Ownership declared in each file** (a header comment). Rejected: it needs a comment syntax per language, cannot
  cover JSON or lockfiles, and the list of features would exist only as the union of headers.
- **Vitest's own full names** (titles joined by a space). Rejected: a space cannot be told from a space inside a title;
  `::` is pytest's separator and does not occur in titles here.
- **Fail on uncited statements now.** Rejected for the pilot: it would make every other repository's adoption a
  rewrite of its specs in one go.

## Consequences

- Good: a new file without a feature fails CI, so the map of features stays complete without anyone maintaining it
  by hand.
- Good: one citation syntax across Python and TypeScript, so the #42 index can join specs to tests in every repository.
- Good: finance-tools' existing specs already fit the statement and citation rules, apart from where ids start (below).
- Bad: finance-tools' citations are relative to the package, not the repository root; adopting this there needs a
  per-feature base path or rewritten ids, decided in that repository.
- Bad: the JavaScript resolver reads source text, not an AST: a title built at run time (`it.each`, `${}`), or a
  regular-expression literal with an unbalanced parenthesis, does not resolve.
- Neutral: four of control-tower's nine features have no spec yet (metrics-format, report, self-metrics,
  github-config); they are reported until one is written.
