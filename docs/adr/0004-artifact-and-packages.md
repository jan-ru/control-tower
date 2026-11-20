---
status: Accepted
date: 2026-11-20
decision-makers: Jan-Ru Muller (sole maintainer)
---
# ADR-0004: A measurement names what it covers: the repository, one artifact, and its packages

- **Accepted:** 2026-11-20, in #3.
- **Component:** [`schema/metrics.v1.schema.json`](../../schema/metrics.v1.schema.json), `examples/`

## Context

ADR-0003 defines one measurement of one repository at one commit. A monorepo ships more than one thing from that
repository. finance-tools cuts two release trains from one workspace, a finance release (`YYYY.0M.0D`) and an education
release (`edu-YYYY.0M.0D`), and each one tests a different set of packages. The quality, security and performance of
each artifact, and of the packages in it, need to be followed alongside the figures for the repository as a whole.

Version 1 can already carry an education release as a second file with its own `ref`. But only the tag prefix tells
the two files apart, so the collector would need each repository's naming scheme. There is also nowhere to put a
per-package figure: `extra` takes flat scalars that are never compared, and per-package numbers are exactly what
should be compared from one release to the next.

## Decision

Two optional top-level fields, both version 1 changes under ADR-0003 (no valid file becomes invalid):

- **`artifact`**: a short, stable name for what the file measures, such as `finance` or `education`. It is lowercase
  letters, digits and hyphens. **Leaving it out means the repository as a whole**, so every existing file keeps its
  meaning. A repository that publishes for several artifacts uses the same name for an artifact in every file.
- **`packages`**: one entry per package in the measurement. Each entry has a required `name` and the same `quality`,
  `security` and `performance` objects as the top level, with the same meanings, plus its own `extra`. `gates` stays
  at the top level only, because a gate decides about a commit, not about a package.

Three rules govern how the two levels relate:

- **The top level is the whole of what the file covers**: the artifact if one is named, otherwise the repository. The
  repository computes it from its own measurement, such as coverage over every measured line. The collector never
  derives a top-level figure from the packages, because an average of package percentages is not the coverage of
  their union.
- **A listed package with no figures was in scope and not measured.** For example, a package whose tests failed at
  the tag gets its `name` and nothing else. That entry is the gap made visible, not an omission. It is never filled
  with `0`, because `0` means measured and zero (ADR-0003). Its failure should also appear where it belongs: in the
  top-level `quality.tests.failed` and in a gate that failed.
- **A package that is not listed was not part of the measurement.** For example, an education release does not test
  the finance-only packages, so it does not list them.

Package names are the repository's own, such as `fintran` or `shared/pipeline`. They must stay stable across
measurements so the history lines up, and they must be unique within a file. The collector checks uniqueness,
because JSON Schema cannot check it on one field of an array item.

## Alternatives ruled out

- **One file per package.** Every package would repeat the identity, gates and scanner, and the artifact's own
  figure would have no home.
- **Per-package figures in `extra`** (`"coverage.fintran": 82.0`). `extra` is shown but never compared, and its keys
  are free text, so a typo would slip through, which ADR-0003's closed schema is meant to stop.
- **Telling artifacts apart by `ref`.** That moves each repository's tag naming into the collector, the
  per-repository translation that ADR-0003 rules out.
- **`0` for a package that could not be measured.** It would turn a failure into a figure: a 0 % package drags the
  artifact's history down by an invented amount, and a `0` vulnerability count reads as a clean result.
- **A version 2 schema.** Nothing existing changes meaning, so a new version would only make every producer migrate.

## Consequences

- The collector keys "the latest measurement" (ADR-0002) on repository **and** artifact, so a finance release and an
  education release do not replace each other.
- The page shows each repository, each artifact under it, and each package under that. A listed package without
  figures renders as **not measured**, never as blank or zero.
- The repository-wide view of a monorepo is whichever file leaves `artifact` out. A repository that publishes only
  per-artifact files has no repository-wide figure until it publishes one.
- `examples/` gains a valid file for each kind (a named artifact with packages, including one that was not measured)
  and an invalid file for each new rule.
