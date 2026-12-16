---
status: Accepted
date: 2026-12-16
decision-makers: Jan-Ru Muller (sole maintainer)
---
# ADR-0038: Every repository runs one released checker for the feature registry, a composite action tagged by date, with a ratchet on untested statements

- **Proposed:** 2026-12-16, for #152.
- **Accepted:** 2026-12-16, by the owner's merge of #153.
- **Component:** [`action.yml`](../../action.yml), [`scripts/features.py`](../../scripts/features.py); spec:
  [feature registry](../specs/feature-registry.md)
- **Related:** [ADR-0001](0001-observe-centrally-gate-locally.md), whose "a repository's own gate may read a pinned
  version of it from here" this is; [ADR-0016](0016-feature-registry.md), the rule;
  [ADR-0025](0025-python-for-ci-and-cli-typescript-for-browser-and-github.md), why the checker stays Python;
  finance-tools' ADR-131 and ADR-132, whose `untested` marker and ratchet this adopts

## Context

The feature registry and spec-to-test citations were checked by four implementations: `scripts/features.py`,
finance-tools' `feature_registry` and `spec_citations` check modules, and a-bos-effect's `SpecCitations.test.ts`. They
disagreed on which specs they read, on what a statement without a test does, and on the test id. The repositories that
ran `features.py` checked out control-tower at a commit by hand (three different commits on 2026-12-16), which no bot
updates.

A hosted checker (a Cloudflare Worker, a service on the Hetzner host) was considered for cost and not taken: Actions
minutes are free in the public repositories and a few seconds a run in the private ones, while a hosted check would be
one place blocking every repository's merges, against ADR-0001, and would need a GitHub App with access to the private
repositories.

## Decision

1. **One implementation.** `scripts/features.py` is the only checker of the two rules. The others are deleted as each
   repository moves to it.
2. **A composite action.** `action.yml` at the root makes control-tower the action `jan-ru/control-tower`, which sets up
   Python and runs `features.py` on the checked-out repository. A step, not a reusable workflow, so the check keeps the
   job name each ruleset already requires.
3. **Released by date.** Tags are CalVer, `YYYY.0M.0D`, as jan-ru/.github and finance-tools release, at most one a day,
   and version the checker only. A release that can make a passing repository fail says **Breaking:** first in its
   notes. Consumers pin the commit with the tag as a comment, and Dependabot's `github-actions` updater proposes each
   new tag as a pull request that runs the new rule before it is merged.
4. **One policy for untested statements, a ratchet.** A statement that cites no test fails unless it says
   `` `untested` ``. `features.toml`'s `untested` is the number of such statements the repository permits (default 0):
   more fails, fewer fails until the number is lowered to match. A repository at 0 stays at 0; one with gaps can only
   close them.
5. **Specs no feature links can be checked.** `features.toml`'s `specs` lists globs of spec files checked whether or not
   a feature links them (`!` excludes, a `README.md` is never a spec), for finance-tools' per-package specs.
6. **Repositories differ only in `features.toml`**, never in code.

## Consequences

- A rule change reaches each repository as its own Dependabot pull request, on its own schedule, as ADR-0001 asks.
- my-svelte-app (1 untested statement) and cap-tools (2) set `untested` when they move; a statement with neither a
  citation nor `untested` now fails where it was only reported.
- finance-tools runs these two rules as a CI step, an exception to its "a check is a module" rule (#1115), recorded in
  a finance-tools ADR when it moves. a-bos-effect rewrites its citations from `file > describe > test` to
  `file::describe::test` and adds a `features.toml`.
- control-tower's tags version the checker, not the collector, report or browser, which run from `main`.
