---
status: Superseded by ADR-0050
date: 2026-11-19
decision-makers: Jan-Ru Muller (sole maintainer)
---
# ADR-0002: Collect the metrics by pulling them; repositories do not push

- **Accepted:** 2026-11-19, in #1.
- **Superseded by:** [ADR-0050](0050-each-repository-reports-for-itself.md) on 2026-12-30: each repository makes its
  own report and sends it, and nothing reads all of them with one token. Until that is built, the collection works as
  decided here.
- **Component:** the collector (not yet built), each repository's metrics step

## Context

Each repository produces a `metrics.json` (ADR-0003). It has to reach this repository's history. All the
repositories involved are private (finance-tools, cap-tools, my-svelte-app-dev); the public my-svelte-app receives
snapshots and produces no metrics of its own.

## Decision

Each repository **publishes** its `metrics.json`, as a workflow artifact of the run that measured it or as an asset of
a release, the way finance-tools already publishes its coverage at a release. A scheduled workflow here **collects**
the latest one from each repository with a single read-only token, validates it against the schema and commits it to
the history.

This repository is private, so its history and its page are not public. Its reusable workflows are made available to
the owner's other private repositories (Settings → Actions → General → Access).

## Alternatives ruled out

- **Each repository pushes its file here.** Every repository would need a write token for this one, and runs that
  finish together would race on `git push`.
- **A public system repository.** Needed only if a public repository had to call the reusable workflows; none does,
  and a public history would publish details of private code, such as unpatched advisories.

## Consequences

- One token to hold, read-only, in one place.
- A repository joins by publishing its file; nothing here has to change but the list of repositories to collect from.
- The history lags a measurement by up to one collection interval.
- A file that fails validation is reported, not committed.
