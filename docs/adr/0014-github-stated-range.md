---
status: Accepted
date: 2026-12-07
decision-makers: Jan-Ru Muller (sole maintainer)
---
# ADR-0014: Where OSV's range for a GitHub advisory is open, the range GitHub states decides for an npm version

- **Proposed:** 2026-12-07.
- **Accepted:** 2026-12-09, by the owner.
- **Component:** [`scripts/collect.py`](../../scripts/collect.py), [`scripts/report.py`](../../scripts/report.py),
  `<owner>/<repo>/advisories.json` on the `history` branch
- **Refines:** ADR-0008's known limit "OSV's version matching is trusted as it is".
- **Related:** [ADR-0013](0013-recorded-not-affected-analyses.md): a VEX analysis that names an advisory left out
  here applies to nothing and counts as `ignored_analyses`.

## Context

my-svelte-app 2026.12.07 was flagged with two high advisories against `pkg:npm/xlsx@0.20.3`:
GHSA-4r6h-8v6p-xvw6 (fixed in 0.19.3) and GHSA-5pgg-2g8v-p4x9 (fixed in 0.20.2). Both are fixed in the version it
uses. The SBOM is right and the query is right; the cause is the advisory data.

SheetJS stopped publishing `xlsx` to the npm registry at 0.18.5 and ships later versions from its own CDN. GitHub
therefore has no patched version on the registry to record, and writes such an advisory to OSV with an open range
plus the advisory's own range in a GitHub-specific field:

```json
"ranges": [{"type": "ECOSYSTEM", "events": [{"introduced": "0"}]}],
"database_specific": {"last_known_affected_version_range": "< 0.19.3"}
```

OSV evaluates only `ranges` and `versions`, so it answers that every version of `xlsx` is affected, and will keep doing
so for any later CDN version. `osv-scanner` reports the same. The GitHub advisory page itself says `< 0.19.3`.

my-svelte-app has since dropped xlsx's purl from its SBOM (jan-ru/my-svelte-app#248), since the CDN version is not on
the npm registry. That clears the flag, but OSV would answer the same for a purl carrying a `repository_url` qualifier,
and without one no later advisory against xlsx is seen at all (ADR-0013 makes the same point). This ADR makes the
collector right about such records whatever a repository's SBOM does.

## Decision

The collector does not count an advisory for an npm purl when all of these hold, and lists it in the release's
`outside_stated_range` (id, purl, range) instead; the page names those under the advisory list:

1. every `affected` entry of the advisory for that package has only `introduced` events (an open range), and its
   `versions` list, if any, does not name the version;
2. every such entry carries `database_specific.last_known_affected_version_range`;
3. that range has an **exclusive** upper bound (`< X`, alone or with a lower bound), and the version lies outside it,
   compared by SemVer 2.0 precedence.

In every other case OSV's answer stands: a bounded range, an inclusive bound `<= X` (GitHub's "last known affected",
past which nothing is known), a range or version that cannot be read, an ecosystem other than npm.

## Alternatives ruled out

- **A suppression list in `sources.toml`.** It hides the advisory for every later version too, needs a person to
  notice each case, and goes stale silently. The data to decide is in the advisory.
- **Change the SBOM's purl** (a `download_url` or `repository_url` qualifier for the CDN tarball). It would describe
  the component more exactly, but OSV ignores qualifiers, so the answer would not change.
- **Query GitHub's advisory API instead of OSV.** It needs a token with more rights than ADR-0002's, and covers fewer
  ecosystems.
- **Treat `<= X` the same way.** A version past the last known affected one is not known to be fixed.

## Consequences

- The two xlsx advisories stop counting for 0.20.3; they would still count for 0.19.2, and an advisory GitHub later
  bounds properly is evaluated by OSV again with no change here.
- What was left out is on record in `advisories.json` and on the page, not dropped silently.
- An alias of an excluded advisory from another database (a CVE record, say) is judged on its own and still counts if
  OSV lists it.
- Other ecosystems are not covered; PEP 440 or Maven ordering would need its own comparison.
