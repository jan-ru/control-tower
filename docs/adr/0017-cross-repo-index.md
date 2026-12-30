---
status: Superseded by ADR-0019
date: 2026-12-08
decision-makers: Jan-Ru Muller (sole maintainer)
---
# ADR-0017: Index every repository's workspaces, packages, modules, features, specs and tests in one JSON file

- **Proposed:** 2026-12-08, as the first layer of #42.
- **Accepted:** 2026-12-08, by the maintainer, after the index merged in #46.
- **Superseded by:** [ADR-0019](0019-index-lists-only-uncited-tests.md) on 2026-12-09: the index lists only the tests no
  spec cites, by file; the rest of this decision stands there.
- **Component:** [`scripts/index.py`](../../scripts/index.py), `index.json` on the `history` branch; spec:
  [index](../specs/index.md)
- **Related:** [ADR-0015](0015-dependency-graph.md) (the repositories read, and `dependencies.json` beside it),
  [ADR-0016](0016-feature-registry.md) (`features.toml`, statements and test ids)

## Context

Issue #42 plans a browser in three layers: an index, a CLI with `--json`, and a static GUI. The CLI and the GUI read
the same data, so the index comes first. Every repository now has a `features.toml` (ADR-0016) and specs whose
statements cite tests from the repository root, but each repository's check sees only itself: nothing counts features
without a spec, or tests no spec cites, across all of them.

## Decision

1. **One file, `index.json`, next to `dependencies.json` on `history`**, written by `scripts/index.py` in the daily
   collection, after `dependencies.py`. Everything else (CLI, GUI, report) reads it and nothing else.
2. **The same repositories as the dependency graph** (ADR-0015), each read at its default branch's head commit as one
   tarball: one request per repository, instead of a request per spec and test file.
3. **The hierarchy is repository, workspace, package, module.** A workspace is a root `[tool.uv.workspace]`,
   `pnpm-workspace.yaml` or package.json `workspaces`; a package is a workspace member, or the root when it names
   itself or there is no workspace; a module is a source file (tests are listed as tests). Features stay outside the
   hierarchy; each carries the smallest unit that holds all its files (`home`), where the browser hangs its spec.
4. **Specs and tests are joined both ways.** Each spec's statements, with the test ids they cite; every test id in the
   repository (pytest/unittest by AST, Vitest/Jest titles by scan, as `features.py` resolves them), each marked cited
   or not. Spec contents beyond the statements are not copied: the browser fetches them.
5. **Metrics per repository and in total**: features with and without a spec, statements, statements citing tests,
   tests, tests no spec cites. Each repository's own `features.py` errors are recorded, not re-failed here.
6. **A repository that cannot be read keeps its last entry** with the error, and the run exits 1 after writing the
   rest, as `dependencies.py` does.

## Considered options

- **A request per file through the contents API** (as `dependencies.py` reads manifests). Rejected: finance-tools
  alone has some 1,500 test files.
- **Running each repository's own `features.py --json`** in its CI and collecting the result as an artifact. Not now:
  it needs a change and a release in every repository, and the joins (tests no spec cites, homes) would still be done
  here. It can replace the tarball later without changing the index format.
- **The package as ADR-0004's `metrics.json` `packages` entry.** Not taken: that is what a release measures, not what
  the tree holds; the browser can join the two by path.

## Consequences

- Good: one file answers "which features have no spec" and "which tests does no spec cite" for every repository.
- Good: no new token scope; the collector already reads these repositories.
- Bad: about 3.5 MB a day when anything changes, most of it finance-tools' 14,000 test ids.
- Bad: the root-level workspace manifests only; a nested workspace (its own lockfile) is not seen.
- Neutral: a test is found by file name (`test_*.py`, `*_test.py`, `*.test.*`, `*.spec.*`); a test elsewhere is not
  listed, as pytest's and Vitest's defaults would not collect it either.

## Amended, 2026-12-30: the index is no longer published ([ADR-0050](0050-each-repository-reports-for-itself.md))

Point 1: `index.json` is built on the machine of whoever needs it, and no longer stored on the `history` branch. The
reports carry its counts only. This takes effect when #226 removes the branch. The rest of this ADR is unchanged.
