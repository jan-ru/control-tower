---
status: Accepted
date: 2026-12-15
decision-makers: Jan-Ru Muller (sole maintainer)
---
# ADR-0037: The direct dependencies and their footprint come from each release SBOM's dependency graph, and a list of its components is stored

- **Proposed:** 2026-12-15, for #141.
- **Accepted:** 2026-12-15, by the owner's merge of #144.
- **Component:** `scripts/components.py`, [`scripts/collect.py`](../../scripts/collect.py), `scripts/third_party.py`,
  `<owner>/<repo>/components.json` and `DEPENDENCIES.md` on the `history` branch; specs:
  [SBOM ingestion](../specs/sbom-ingestion.md), third-party dependencies
- **Supersedes:** [ADR-0008](0008-current-advisories.md), for its point 2 "It is not stored" only. The SBOM itself is
  still not stored; a list derived from it now is. Everything else in ADR-0008 stands.
- **Related:** [ADR-0001](0001-observe-centrally-gate-locally.md) and [ADR-0006](0006-markdown-report.md) (repositories
  publish, the collector stores and renders), [ADR-0003](0003-metrics-format-v1.md) (left out is not measured),
  [ADR-0013](0013-recorded-not-affected-analyses.md) (VEX in the same SBOM)

## Context

The third-party dependencies across the repositories are to be reduced and their versions harmonized (#141). Every
release already carries `sbom.cdx.json` (ADR-0008), but the collector keeps only counts and advisories from it, and
nothing lists what is in it. A flat list of components does not help reduce them: most are transitive, and only a
direct dependency can be removed. What is needed per direct dependency is how many components it alone brings in.

That needs the dependency tree. It can come from the SBOM's CycloneDX `dependencies` graph, or from the lock files
(`uv.lock`, `pnpm-lock.yaml`) read by the collector at the release tag. On 2026-12-15 the SBOMs of my-svelte-app and
cap-tools (`pnpm sbom`) and businessglossary (`uv export`) carry the graph; finance-tools' `release_sbom.py` drops it.

control-tower's `history` branch is public, and cap-tools and finance-tools are private.

## Decision

1. **The tree comes from the SBOM's `dependencies` graph.** The root is `metadata.component`; its `dependsOn` lists the
   direct dependencies. Every repository's release SBOM is expected to carry the graph; one that does not is shown by
   its total component count only, as having no graph, and is not an error.
2. **The footprint of a direct dependency** is the number of components reachable from it, itself included, that no
   other direct dependency reaches: what leaves the artifact when it is dropped.
3. **A dev dependency** is one with the CycloneDX property `cdx:npm:package:development` = `true`; every other is
   runtime.
4. **Stored per repository** in `history/<owner>/<repo>/components.json`, rewritten every run for the latest release
   per artifact: its totals (direct, transitive, all), its direct dependencies with version, ecosystem, scope and
   footprint, and every versioned purl. A `totals` row per artifact and tag is carried from run to run, so the trend
   outlives the release.
5. **Rendered as `DEPENDENCIES.md`** on the `history` branch, next to `REPORT.md`: the direct dependencies per
   artifact, the version drift of direct dependencies across artifacts and the packages at several versions inside
   one artifact, and the totals. It is shown, never flagged.
6. **Per artifact, not per workspace package.** A monorepo's SBOM is per artifact; attribution to its packages is left
   to a later decision.
7. **Private repositories are included.** Their dependency lists are Public information under the Information
   Protection Policy §4 (code and release assets) and may stand on the public `history` branch.

## Considered options

- **Lock files read by the collector at the tag.** Works for finance-tools without a change there, but control-tower
  would parse two lock formats and decide per repository which lock file and which workspace members make an
  artifact: what ADR-0008 left to each repository.
- **A flat list of every component.** Shows what is there, but not what can be removed.
- **Storing the SBOM itself on the `history` branch.** Ruled out by ADR-0008 for size and because the release asset
  is the copy; still ruled out. The derived list is a fraction of it.
- **Only counts for private repositories.** Would hide most of the drift (cap-tools and finance-tools hold most of the
  components) to protect what the policy already classes as Public.

## Consequences

- `history` grows by one `components.json` per repository, about 25 KB per artifact, and its git history keeps every
  version.
- finance-tools shows no footprint until `release_sbom.py` keeps the graph (a follow-up issue there).
- A repository that joins publishes a graph-carrying SBOM to appear in full; one without shows its total only.
- No new token scope and no new download: the collector already fetches each latest SBOM for its advisories.

## Amended, 2026-12-30: the stored list leaves development tools out ([ADR-0049](0049-development-tools-apart.md))

Point 4: for a source with `development_apart = true`, the totals, the direct dependencies and the versioned purls in
`components.json` leave out the components that ADR-0049 counts as development tools, so the list describes the product.
For every other source it still holds every component. The rest of this ADR is unchanged.
