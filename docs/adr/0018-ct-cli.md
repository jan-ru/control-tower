---
status: Accepted
date: 2026-12-08
decision-makers: Jan-Ru Muller (sole maintainer)
---
# ADR-0018: Read the index with `ct`, a Python command line with `--json` on every command

- **Proposed:** 2026-12-08, as the second layer of #42.
- **Accepted:** 2026-12-09, by the maintainer, after the CLI merged in #48.
- **Component:** [`scripts/ct.py`](../../scripts/ct.py); spec: [ct](../specs/ct.md)
- **Related:** [ADR-0017](0017-cross-repo-index.md) (`index.json`, the only thing `ct` reads)

## Context

#42's second layer is a command line over `index.json` for agents and scripts, which may later be wrapped as an MCP
server. The issue named it a candidate for a first Rust project. Since then the collector stayed Python: the Rust port
was measured (15.0 s against 17.7 s), then removed in #38, because a second language for a small gain was not worth
its upkeep.

## Decision

1. **Python, standard library only**, one file beside `index.py`, run as `python3 scripts/ct.py` (an alias makes it
   `ct`). The same reasons that removed the Rust collector hold here: one language, one test runner (`unittest`), no
   build or release step, and CI that already runs it. Loading the 3.5 MB index and answering takes about 0.1 s, so
   speed gives Rust nothing to win.
2. **Read-only, and `index.json` is its only input**: a path, a URL, `CT_INDEX`, or by default the file on `history`,
   cached for an hour.
3. **One reference grammar for the whole hierarchy**: `<repo>[/<path>]`, where the path is a package (by path or
   name), a directory, a module, a spec, a test file or a test id with `::`; and `<repo>#<feature>`. The repository is
   its full name or its short name when that is unique.
4. **Every command prints text, or with `--json` the same view as JSON**; long lists come as `{"total", "items"}`,
   cut by `--limit`. A reference that matches nothing exits 1 with near matches (as JSON with `--json`).
5. **Views are pure functions from the index to a dict**; loading is the only I/O. An MCP server would call the same
   functions.

## Considered options

- **Rust**, as the issue suggested. Not taken: the reasons of #38, and nothing here is slow. It stays a fine learning
  project later: the views and their JSON are the contract a port would have to match, and `test_ct.py` already
  pins them.
- **A package with a console script** (`uv tool install`). Not now: control-tower has no Python package, and one file
  needs none.

## Consequences

- Good: an agent can walk the hierarchy and the spec-to-test joins with one command per question.
- Good: the answers do not depend on whether the index lists every test or only the uncited ones (#42's open size
  question): `ct` takes the cited tests from the spec statements.
- Bad: a second copy of `index.normalize` (four lines), to keep `ct.py` free of the collector's imports.

## Amended, 2026-12-30: `ct` reads a local index ([ADR-0050](0050-each-repository-reports-for-itself.md))

Point 2: by default `ct` reads an index built on the owner's machine, as there is none on the `history` branch any
more. This takes effect when #226 removes the branch. The rest of this ADR is unchanged.
