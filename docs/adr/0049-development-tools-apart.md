---
status: Accepted
date: 2026-12-30
decision-makers: Jan-Ru Muller (sole maintainer)
---
# ADR-0049: Advisories against development tools are counted apart from the product's, where a source says so

- **Proposed:** 2026-12-30, for #222.
- **Accepted:** 2026-12-30, by the owner's merge of #223.
- **Component:** [`scripts/components.py`](../../scripts/components.py),
  [`scripts/advisories.py`](../../scripts/advisories.py),
  [`scripts/report_advisories.py`](../../scripts/report_advisories.py), the key `development_apart` in
  [`sources.toml`](../../sources.toml); specs: [advisory checks](../specs/advisory-checks.md),
  [SBOM ingestion](../specs/sbom-ingestion.md), [third-party dependencies](../specs/third-party-dependencies.md)
- **Amends:** [ADR-0008](0008-current-advisories.md), points 1 and 6, and
  [ADR-0037](0037-direct-dependencies-from-the-sboms-graph.md), point 4. Their other points stand.
- **Related:** [ADR-0003](0003-metrics-format-v1.md) (left out is not measured),
  [ADR-0013](0013-recorded-not-affected-analyses.md) (a recorded "not affected" analysis)

## Context

The collector looks up every component of a release's SBOM and gives one count per release (ADR-0008). What a repository
puts in its SBOM therefore decides what the count means, and the repositories differ:

- cap-tools lists its production dependencies only. The current count says nothing about its build and test tools. An
  advisory against one of them is a risk to the machine that builds, not to what is released, but it should be seen.
- my-svelte-app and infra list their development dependencies too, on purpose: these end up in what they ship, or run at
  a deploy.

If cap-tools listed its tools as well, their advisories would join the product's count and look like risk in the
product.

pnpm already tells the two apart. In a CycloneDX SBOM it marks a component with the property
`cdx:npm:package:development` = `true` when nothing in production needs it. The mark alone does not say whether the code
ships: my-svelte-app's framework carries it.

## Decision

1. **A component is a development tool when its SBOM marks it and its source says so.** The mark is the property
   `cdx:npm:package:development` = `true`. The source says so with `development_apart = true` in `sources.toml`.
2. **The key is optional, and without it everything counts as product.** It is set for cap-tools only. A repository that
   says nothing loses nothing from its product's count.
3. **In doubt, a component is product.** That holds for a version listed both with and without the mark, and for a
   component whose `properties` is not a list.
4. **`advisories.json` counts the tools apart.** For such a source, each release whose SBOM could be read gains
   `development`: the number of tools and their advisories per severity, or `null` when the SBOM has no development
   tool. Each advisory against a tool carries `"development": true`. `counts` is the product's. `components` and
   `not_checked` still cover the whole SBOM.
5. **The report shows the tools beside the product.** Their count stands behind the product's in the same cell, and the
   mark (✅, 🟠, 🔴) follows the product alone. Their advisories have a list of their own. `null` reads "not measured",
   never 0 (ADR-0003).
6. **Only a critical advisory in the tools is flagged** under Needs attention. A high one is not, however old it is. A
   recorded "not affected" analysis works for a tool as for the product: counted apart and not flagged (ADR-0013).
7. **`components.json` leaves the tools out** for such a source, so `DEPENDENCIES.md` describes the product.

## Consequences

- Good: advisories against the tools become visible, and the product's count and mark keep their meaning.
- Good: whatever reads `counts` still reads the product's number.
- Neutral: cap-tools' SBOM does not list its tools yet, so the report shows "not measured" for them. cap-tools adds them
  in a pull request of its own, after this one: the other order would count them as product until this is merged. The
  numbers appear with its next release after that.
- Neutral: the product stays the same set. Checked with pnpm on cap-tools' lockfile: the components without the mark are
  the same 307 that its production-only SBOM lists, and no version is listed both ways.
- Neutral: its dependency tree changes a little when the tools are added. 34 of the 307 count as direct dependencies
  instead of 30, because a workspace package names four of them as a development dependency while production needs them
  through another package. Two footprints change with it.
- Neutral: the number of components in cap-tools' release overview PDF will rise, because it counts the whole SBOM.
- Bad: only npm packages can carry the mark. finance-tools' Python development dependencies are not in its SBOM and stay
  unmeasured, and so do dependencies outside cap-tools' pnpm lockfile.
- Bad: the report tells everyone who can read it more about known weaknesses in the development tools.
- Bad: more purls go to OSV once the tools are listed. It is still the purls and nothing else (ADR-0008, point 7).

## Alternatives considered

- **Dependabot's alerts.** They describe the default branch, not a release, and need a permission that the collector's
  token does not have (ADR-0008).
- **A second SBOM file for the tools.** Two files per release to keep in step, for what one mark already says.
- **Counting apart wherever the mark appears.** No setting needed, but my-svelte-app's framework is a development
  dependency whose code ships. Its advisories would leave the product's count.
- **Adding the tools to the product's count.** The simplest, but it makes a weakness in a build tool look like risk in
  the product.
