---
status: Accepted
date: 2026-11-19
decision-makers: Jan-Ru Muller (sole maintainer)
---
# ADR-0003: One metrics format, version 1: what is omitted was not measured

- **Accepted:** 2026-11-19, in #1.
- **Component:** [`schema/metrics.v1.schema.json`](../../schema/metrics.v1.schema.json), `examples/`

## Context

The repositories measure different things with different tools. To compare them on one page, one file per
measurement must say which repository and commit it describes, when, and the numbers, in a form where a missing
number cannot be mistaken for a good one.

## Decision

A measurement is one JSON file that validates against `schema/metrics.v1.schema.json`:

- **Identity:** `schema_version` (1), `repo` (`owner/name`), `commit` (the full 40-character SHA), `ref` (the branch
  or tag that was measured) and `measured_at` (an RFC 3339 timestamp with its offset).
- **Categories:** `quality`, `security`, `performance` and `gates`, each optional, each with a small fixed set of
  fields that mean the same in every repository.
- **Omitted means not measured.** A field is left out when the repository does not measure it; `0` means measured
  and zero. `null` is not allowed, so "unknown" has exactly one spelling.
- **Counts name their tool.** Vulnerability counts carry the `scanner` that produced them, so counts from different
  tools are not compared as if they were the same.
- **Closed, except `extra`.** Unknown fields are errors, so a typo fails validation instead of disappearing. What only
  one repository measures (finance-tools' maintainability rank, say) goes under `extra` and is shown but never
  compared across repositories.
- **Versioned.** A change that would make an existing valid file invalid, or change what a field means, is version 2
  in a new schema file; version 1 files stay readable.

## Alternatives ruled out

- **Zero or `null` for "not measured".** A zero reads as a perfect score on a dashboard; `null` and omission would be
  two spellings of one fact.
- **An open schema** (unknown fields allowed). Typos and renamed fields would pass silently.
- **One format per repository, translated by the collector.** Moves every repository's quirks into one place that
  then breaks whenever any of them changes.

## Consequences

- A repository emits only what it measures; the page shows the gaps as gaps.
- `examples/valid/` and `examples/invalid/` pin the rules: `scripts/validate.sh` fails if a valid example is rejected
  or an invalid one is accepted.
- Adding a field that only some repositories fill is a version 1 change (it is optional); renaming one is not.
