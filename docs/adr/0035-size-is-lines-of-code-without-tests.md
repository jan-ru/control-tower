---
status: Accepted
date: 2026-12-14
decision-makers: Jan-Ru Muller (sole maintainer)
---
# ADR-0035: The index counts each repository's size as non-blank lines of code without tests

- **Proposed:** 2026-12-14, for #126.
- **Accepted:** 2026-12-14, by the owner's merge of #127.
- **Component:** [`scripts/index.py`](../../scripts/index.py), [`scripts/report.py`](../../scripts/report.py),
  `browser/render.js`, `scripts/ct.py`; specs: [index](../specs/index.md), [report](../specs/report.md),
  [browser](../specs/browser.md), [ct](../specs/ct.md)
- **Supersedes:** [ADR-0019](0019-index-lists-only-uncited-tests.md). Its definition of a module changes; everything
  else in it stands.
- **Related:** [ADR-0006](0006-markdown-report.md) (the report fetches nothing), [ADR-0017](0017-cross-repo-index.md)
  (the index), [ADR-0028](0028-the-quality-loop.md) (size is not added to what got worse)

## Context

The report has no size figure. The index already downloads each repository's default branch as one tarball and lists
its source files as modules, so it can count lines with no new request and no new token scope.

## Decision

1. **A line is a line with at least one non-whitespace character, comments included.** The rule is the same for every
   language and needs no parser. A file that is not valid UTF-8 is read with replacement characters, never skipped.
2. **A file counts when it has a source extension, is not test support, and is not generated or vendored.**
   - Source extensions are the index's own (`SOURCE`). Markup, styles, config and data files don't count.
   - Test support is a test-named file, any file under a directory named `test`, `tests`, `__tests__`, `e2e` or
     `fixtures`, and `conftest.py`.
   - Generated or vendored is any file under a directory named `dist`, `build` or `vendor`, a `*.min.js` file, and a
     path that the root `.gitattributes` marks `linguist-generated` or `linguist-vendored`.
3. **The modules list follows the same rule**, so the lines and the modules always agree. This is what changes in
   ADR-0019. Test discovery doesn't change: test ids still come from the test-named files only.
4. **The basis is the default branch,** the tree the index already reads, not the release the other report columns
   describe.
5. **It is shown, never flagged or ranked.**
   - `index.json` goes to version 3: `lines` on each module and package, and `loc` and `loc_files` on each
     repository's metrics and in the totals. An entry kept from an unreadable repository that predates version 3 has no
     `loc`, adds nothing to the totals and is shown as not measured, never 0.
   - The report's Overview gets a Size column. For an artifact of a repository with several, the cell is the sum over
     the lines of the modules in the paths that artifact lists, marked "in its packages". A note under the Overview gives the rule.
   - The browser's and `ct`'s metrics line ends with `N lines of code`.
   - Size is not in "Needs attention", not in the trends and not in what got worse.

## Considered options

- **A separate `sizes.py` and `sizes.json`.** A second download of every repository, and the browser and `ct` would
  need a second file.
- **A field in each repository's `metrics.json`.** It changes the shared format, so every repository would need a
  release, and each would apply its own rules.
- **Non-comment lines.** Needs a parser for each language.
- **Physical lines.** Depends on how the code is formatted.
- **Counting markup and styles.** Left out for now; each module's `lines` makes a later breakdown possible.

## Consequences

- Good: one rule for every repository, and no new requests.
- Bad: the size is of the default branch, not of the release.
- Bad: a source directory named `build`, `dist` or `vendor` is left out.
- Bad: only the root `.gitattributes` is read, and only its plain patterns.
- Neutral: the modules list shrinks by the test helpers and the generated files.
