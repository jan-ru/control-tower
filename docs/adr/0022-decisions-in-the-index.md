---
status: Accepted
date: 2026-12-09
decision-makers: Jan-Ru Muller (sole maintainer)
---
# ADR-0022: The index lists each repository's decision records, and a feature names the ones that shaped it

- **Proposed:** 2026-12-09, after the browser (ADR-0021) showed every feature's spec and tests but none of the reasons
  behind them.
- **Accepted:** 2026-12-09, by the maintainer.
- **Component:** [`scripts/index.py`](../../scripts/index.py), [`scripts/features.py`](../../scripts/features.py),
  `ct` ([`scripts/ct.py`](../../scripts/ct.py)), [`browser/`](../../browser/index.html); specs:
  [index](../specs/index.md), [feature registry](../specs/feature-registry.md), [ct](../specs/ct.md),
  [browser](../specs/browser.md)
- **Related:** [ADR-0016](0016-feature-registry.md) (`features.toml`), [ADR-0019](0019-index-lists-only-uncited-tests.md)
  (the index), [ADR-0018](0018-ct-cli.md) and [ADR-0021](0021-static-browser.md) (its readers). This ADR adds to
  them and changes nothing they decide.

## Context

The index (ADR-0019) holds what each repository does and what proves it: features, specs, statements and tests. It
holds nothing about why. In these repositories the why has one durable home: a design spec or plan is deleted once its
work ships (finance-tools' AGENTS.md says so), and a spec says only what the code does now (finance-tools ADR-131,
control-tower ADR-0016). What remains of a design is its decision records.

Five repositories keep them, about 200 files: finance-tools (`docs/adr/<element>/`, and `a-bos/docs/adr/` with its own
numbering), my-svelte-app, control-tower, cap-tools (`docs/adr/<element>/`) and jan-ru/.github, all under a
`docs/adr` directory. All but a-bos's write MADR front matter with `status` and `date` and a heading
`# ADR-N: title`; a-bos's write `**Status:**` and `**Date:**` lines under the heading. Numbers are not unique within
a repository (a-bos's ADR-0008 and finance-tools' ADR-008 are different decisions), so a path is the only identity.

## Decision

1. **The index lists every decision record of each repository**, read like the rest of the index, without running
   anything: a Markdown file under a directory `docs/adr` (at any depth, so `a-bos/docs/adr` counts), other than a
   `README.md`. Each entry holds its `path`, its `title` (the first `#` heading, as written), its `status` and `date`
   (from the front matter, else from a `**Status:**` / `**Date:**` line in the first lines, else empty), and the paths
   of the records it supersedes and is superseded by, from its links. A record whose fields cannot be read is listed
   with them empty, not dropped and not failed: the index reports, the repository's own check gates.
2. **A feature may name its decision records**: `features.toml` gains an optional `adrs`, a list of paths from the
   repository root, beside `spec`. `features.py` fails on a path that is not a file, as it fails on a citation that
   does not resolve.
3. **A record no feature names is not a gap.** Many decisions are about the whole repository (no `--auto`, one
   ruleset); they stay on the repository's list. The metrics count records, records by status, and records no
   feature names, so the number is visible without being a failure.
4. **`ct` and the browser show them**: a repository's records with their status, a feature's records beside its spec
   and tests, and from a record, the features that name it. The browser ports `ct`'s new views and is tested against
   it, as ADR-0021 requires. Each record links to its file on GitHub at the indexed commit; its text is not copied
   into the index.
5. **The index's `version` stays 2.** The new keys are additions; a reader treats their absence (an entry from before
   this change, or a repository not read again yet) as "not read", not as "none".

## Considered options

- **Infer a record's features from the files its `Component:` line names**, matched against the features' globs. It
  needs nothing in the repositories, but `Component:` is free text written differently in each, and a wrong match
  would look as certain as a right one. Rejected for now; it can be offered later as a suggestion beside the declared
  list.
- **Copy each record's text into the index.** It would let the browser show a decision without leaving the page, at
  the cost of the index's size, which ADR-0019 just cut by three quarters. Rejected: a link at the indexed commit
  shows the same text.
- **Name records by their number** (`adrs = ["ADR-051"]`). Shorter, but numbers repeat within finance-tools and
  differ in width between repositories. Rejected for paths, the same choice `spec` made.

## Consequences

- Good: from a feature, its spec, its tests and the decisions behind it are one click apart, in every repository.
- Good: a superseded decision is shown as such, with the one that replaced it, so the history reads in order.
- Bad: `adrs` lists are written by hand in each repository's `features.toml`, in its own pull request; until then a
  feature shows no decisions, which reads like "none".
- Bad: a renamed or moved record breaks every `adrs` that names it; `features.py` catches that in the repository's CI.
