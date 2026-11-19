---
status: Accepted
date: 2026-11-19
decision-makers: Jan-Ru Muller (sole maintainer)
---
# ADR-0001: Observe centrally, gate in each repository

- **Accepted:** 2026-11-19, in #1.
- **Component:** this repository as a whole

## Context

Quality, security and performance are measured in each repository separately, with tools and gates that fit each
one:

- **finance-tools:** `scripts/gates.sh` (ruff, a blocking `ty`, the rank-A maintainability floor, the repo checks,
  shrink-only baselines), `pip-audit`, dated snapshots in `docs/quality/`, and a ruleset with three required gates.
- **cap-tools:** its own `scripts/gates.sh`, `code-quality.yml` and `docs/quality/`.
- **my-svelte-app-dev:** svelte-check, ESLint, vitest coverage, Playwright, `npm audit` and Lighthouse CI asserting
  0.9.

What is missing is one place to see all of it, in one format, with a history. It is not more tools or more gates.

## Decision

This repository **observes**: it defines a common metrics format (ADR-0003), collects what the repositories publish
(ADR-0002), keeps the history and shows it on one page. It **never blocks a merge** in another repository.

Every gate stays in the repository it protects, defined and changed there. Where a limit should be shared, a
repository's own gate may read a pinned version of it from here, so each repository adopts a change in its own pull
request. Checks that really are the same everywhere (secret scanning, a dependency scan over `uv.lock` and
`package-lock.json`, CodeQL) may live here as reusable workflows, which each repository calls and gates on itself.

## Alternatives ruled out

- **Central thresholds that drive required checks in every repository.** One edit here would become a merge block
  everywhere at once. That is the coupling the repositories avoid by staying separate, and it contradicts "a new
  convention binds new code, ratcheted at the current baseline" (finance-tools ADR-083).
- **Generic per-language CI workflows** (one `python.yml` for every Python repository). A step back for finance-tools,
  whose CI selects affected packages, resolves the venv per worktree and feeds three gate jobs.
- **Merging the repositories into a monorepo** to get one view. Considered and advised against separately; one view
  does not need one repository.
- **Prometheus, Grafana and a Pushgateway.** CI metrics are one value per commit or release, not a time series to
  scrape, and the Pushgateway is not a history store. Runtime monitoring is a separate question.

## Consequences

- A red number on the page is information, not a blocked merge; acting on it happens in the repository concerned.
- A gate that should exist is proposed in its own repository, with that repository's baseline.
- The reusable workflows here run on a schedule or on `main`, not on every pull request: Actions minutes on private
  repositories count against the account's allowance.
