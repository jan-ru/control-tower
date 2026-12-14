---
status: Superseded by ADR-0035
date: 2026-12-08
decision-makers: Jan-Ru Muller (sole maintainer)
---
# ADR-0019: The index lists only the tests no spec cites, grouped by file

- **Proposed:** 2026-12-08, after the CLI (#48, ADR-0018), for #42.
- **Accepted:** 2026-12-09, by the maintainer, after the change merged in #49.
- **Component:** [`scripts/index.py`](../../scripts/index.py), `index.json` on `history`; spec: [index](../specs/index.md)
- **Supersedes:** [ADR-0017](0017-cross-repo-index.md); everything in it stands except point 4's test list.
- **Superseded by:** [ADR-0035](0035-size-is-lines-of-code-without-tests.md) on 2026-12-14: a module is a source file that is code, not test support and not generated or vendored; the rest of this decision stands there.

## Context

ADR-0017 lists every test id in every repository, each marked cited or not: 18,275 tests, about 2.75 of the index's
3.56 MB. A cited test is already named by the statement that cites it, so listing it again says nothing new, and each
id repeats its file's path. `ct` (ADR-0018) already takes cited tests from the statements.

The uncited tests are the worklist that matters: each is to be cited by a spec, marked internal to its feature, or
deleted.

## Decision

1. **`tests` becomes `uncited_tests`**: the tests no statement cites, as `{"<file>": ["<names after ::>", ...]}`. A
   cited test is not listed. Test discovery is unchanged.
2. **The metrics are unchanged**: `tests`, `tests_cited` and `tests_uncited` still count every test found, so the
   totals keep their meaning across the change.
3. **`version` becomes 2.** An unreadable repository keeps its last entry, which may still be in the version 1 shape
   until it is read again; `ct` reads both.

## Considered options

- **A flat list of uncited ids** (`["file::name", ...]`). Saves 0.8 MB rather than 1.6 MB: each id still repeats its
  path.
- **Compact JSON (no indentation).** Would take another 0.25 MB, but `history` is a git branch and one line per item keeps
  each day's diff small and readable.
- **Keeping every test.** What ADR-0017 chose; it is what makes the file large.

## Consequences

- Good: `index.json` goes from 3.56 MB to about 2.0 MB on today's repositories.
- Good: the uncited tests read as a worklist per file.
- Bad: the index no longer proves a cited test exists. Each repository's own `features.py` fails a broken citation in
  its CI, and those errors are in `check_errors`.
- Neutral: a later "internal" marking per feature (not decided here) would shrink the worklist further.
