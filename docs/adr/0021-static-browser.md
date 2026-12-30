---
status: Proposed
date: 2026-12-09
decision-makers: Jan-Ru Muller (sole maintainer)
---
# ADR-0021: Browse the index in a static page that ports `ct`'s views to JavaScript and reads `index.json` as it is

- **Proposed:** 2026-12-09, as the third layer of #42.
- **Component:** [`browser/`](../../browser/index.html); spec: [browser](../specs/browser.md)
- **Related:** [ADR-0017](0017-cross-repo-index.md) and [ADR-0019](0019-index-lists-only-uncited-tests.md)
  (`index.json`), [ADR-0018](0018-ct-cli.md) (`ct`, whose views the page shows)

## Context

#42's third layer is a page for the maintainer to click through what `ct` answers on the command line: the
repositories, a repository's packages and directories, its features and their specs, the tests the specs cite and
those they do not, the gaps, and search. `index.json` stays the committed format; a SQLite or WASM copy of it was
ruled out earlier, and Pyodide (running `ct.py` itself in the page) is WASM.

## Decision

1. **Plain JavaScript, no build and no dependencies**, in `browser/`: `ct.js` (the views), `render.js` (the views as
   HTML) and `app.js` (loading, the location hash, the search box), each a classic script so the page also works when
   opened from disk, where browsers refuse modules.
2. **`ct.js` is a port of `ct.py`'s views, function for function**, so the page and `ct … --json` give the same
   answer. `scripts/test_browser.py` runs both over `test_ct.py`'s indexes (version 1 and 2), for every kind of
   reference and every flag, and compares their JSON; the port is the price of one language less in the page.
3. **`index.json` is read as it is**, from the `history` branch through `raw.githubusercontent.com` (which allows any
   origin), or from `?index=<url>`, or a local file chosen in the page. Nothing is precomputed for the page.
4. **The location hash is the route**, in `ct`'s grammar: `#/show/<ref>`, `#/features/<repo>`, `#/gaps/<repo>`,
   `#/find/<text>`, with the CLI's flags as query parameters, so every view has a link.
5. **Spec contents are not fetched**: the statements are in the index, and each spec, statement, module and test links
   to its file on GitHub at the indexed commit.
6. **Every text from the index is escaped**: statements, names and paths are written in other repositories.

## Considered options

- **Rendering HTML in Python at collection time** (one page per unit, or one page with the index embedded): no port,
  but no search without JavaScript anyway, and a page per unit is thousands of files on `history`.
- **Pyodide running `ct.py`**: no port, but a 10 MB WASM runtime, which the earlier decision rules out.
- **TypeScript or a framework** (as `github-config/`): types and components, at the cost of a build step and a
  lockfile for three small files.

## Consequences

- Good: every `ct` answer has a link, red marks what is missing, and the page needs only a static host or a disk.
- Bad: two copies of the views. The parity test fails when one changes without the other.
- Neutral: hosting is open. The page works opened from a checkout; GitHub Pages from `main` would need a workflow and
  the repository's Pages setting, decided separately.

## Amended, 2026-12-30: the page reads a local index ([ADR-0050](0050-each-repository-reports-for-itself.md))

Point 3: the page works on an index file chosen in it, or given by `?index=`, as there is none on the `history` branch
any more. This takes effect when #226 removes the branch. The rest of this ADR is unchanged.
