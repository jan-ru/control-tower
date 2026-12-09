---
status: Accepted
date: 2026-12-09
decision-makers: Jan-Ru Muller (sole maintainer)
---
# ADR-0024: A feature may be marked a first cut, which has no spec by design and is not a gap

- **Proposed:** 2026-12-09, after the browser showed 44 of finance-tools' features in red as "no spec".
- **Accepted:** 2026-12-09, by the maintainer.
- **Component:** [`scripts/features.py`](../../scripts/features.py), [`scripts/index.py`](../../scripts/index.py),
  `ct` ([`scripts/ct.py`](../../scripts/ct.py)), [`browser/`](../../browser/index.html); specs:
  [feature registry](../specs/feature-registry.md), [index](../specs/index.md), [ct](../specs/ct.md),
  [browser](../specs/browser.md)
- **Related:** [ADR-0016](0016-feature-registry.md) (the registry; this adds one optional key to it),
  [ADR-0021](0021-static-browser.md) (the browser), finance-tools ADR-133 (its registry) and ADR-131 (its specs)

## Context

A repository adopting the registry has to give every tracked file an owner on day one. finance-tools did it with one
feature per package or tree (`fintran/**`, `shared/rgs/**`, `.github/**` …), the "first cut" of its ADR-133, and
carves a specced feature out of a package when that part's behaviour next changes (its ADR-131 and ADR-083: no
sweeps). A package-wide feature is never meant to get a spec of its own; its parts are.

The index cannot tell that apart from a feature that should have a spec and does not, so the browser marks all 44
red, the Gaps page lists them, and `features_without_spec` counts them. The red stops meaning "missing".

## Decision

1. **A feature may say `first_cut = true`.** It owns a whole package or tree and is specced only as parts are split
   out into features of their own. The key is optional and defaults to `false`.
2. **A first cut has no spec.** `first_cut = true` with a `spec` is an error: the specced part is its own feature.
   A `first_cut` that is not a boolean is an error.
3. **A first cut is not a gap.** `features.py` notes it apart from the features without a spec; the index carries
   `first_cut` on each feature and counts it as `features_first_cut`, not in `features_without_spec`; `ct gaps` and
   the browser's Gaps page leave it out; the browser shows "first cut" in muted text where it shows a red "no spec",
   and does not mark the row.
4. **Nothing else changes.** `ct features --spec without` and the Features page still list a first cut, labelled, since
   it has no spec; `changes` compares features as before.

## Consequences

- Good: red means missing again. A feature that should have a spec and lacks one still shows.
- Good: the mark is explicit and reviewed in the registry, not guessed from the shape of the globs.
- Bad: a feature can be marked a first cut to hide a gap. The mark is in `features.toml`, so a review sees it.
- Bad: a key every repository's own registry check must accept; finance-tools' `feature_registry` check is changed
  with its first use.
