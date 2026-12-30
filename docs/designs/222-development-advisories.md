# Design: development-tool advisories apart from the product's

- **Issue:** #222 (Architectural)
- **Status:** proposed, waits for the owner's approval; removed from the branch before the merge
- **Decision record:** ADR-0049, written in the build with status `Proposed`

## Goal

The daily report shows the advisories against a repository's build and test tools, without making them look like risk
in what it ships.

## 1. What the owner sees

The numbers are made up.

| Place | Today | After |
|---|---|---|
| Overview and Exposure, Advisories | `✅ 0 critical, 0 high` | `✅ 0 critical, 0 high · 🔧 development tools: 5 high` |
| The same, with a critical one in the tools | not shown | `✅ 0 critical, 0 high · 🔧 development tools: 1 critical, 5 high` |
| Needs attention, critical in the tools | not shown | `🔴 **cap-tools**: 1 critical advisory in development tools against 2026.01.01 (osv)` |
| Needs attention, high in the tools | not shown | nothing, however old it is |
| Security, the list of advisories | one list | the product's list, then a list of its own, "development tools", collapsed too |
| Repository section | the product's counts | the same, then the development tools' counts per severity |

- The mark (✅, 🟠, 🔴) in front of the count is the product's only.
- An advisory that the repository has judged "not affected" is counted apart and not flagged, for tools as for the product.
- Until a release's SBOM marks its development tools, the cell says `development tools: _not measured_`, never 0 (ADR-0003).

## 2. What counts as a development tool

A component is a development tool when both hold:

1. its SBOM marks it with the CycloneDX property `cdx:npm:package:development` = `true` (ADR-0037, point 3);
2. its source in `sources.toml` says `development_apart = true`.

A new optional key, false when left out, and set for cap-tools only. The default is the careful one: a repository that
says nothing has everything counted as product, so nothing disappears from the product's count by accident.
my-svelte-app and infra stay that way on purpose: their development dependencies end up in what they ship or run at a
deploy.

pnpm marks a package only when nothing in production needs it. If the same package version still appears both with and
without the mark, it counts as product.

## 3. The parts that change

**control-tower**

| Part | Change |
|---|---|
| `scripts/sources.py`, `sources.toml` | the key `development_apart`, true or false; set for cap-tools |
| `scripts/components.py` | one function says which components are development tools; `tree` leaves them out for such a source, so `DEPENDENCIES.md` and its trend keep describing the product |
| `scripts/advisories.py` | looks up every component as now, and splits the result |
| `scripts/report_advisories.py`, `scripts/report_security.py` | the cells, the second list and the critical flag |
| specs and ADRs | advisory checks, SBOM ingestion, third-party dependencies, the collector's settings; ADR-0049 |

`advisories.json` gains one field per release, only for a source with `development_apart`:

```json
"development": {"components": 120, "counts": {"critical": 0, "high": 5, "medium": 2, "low": 0, "unscored": 0, "not_affected": 0}}
```

It is `null` when the SBOM marks no component. Each advisory against a tool carries `"development": true` in
`advisories`. The existing `counts` keeps its meaning, the product's, so whatever reads it stays right.
`components` and `not_checked` still cover the whole SBOM.

**cap-tools**, in a pull request of its own after this one is merged: its release step drops `--prod` from `pnpm sbom`,
with the test and the documents that describe it. The other order would count the tools as product until this is merged.
It shows in the report from cap-tools' next release.

## 4. Checked beforehand

pnpm's SBOM of cap-tools' current lockfile, with and without `--prod`:

- The components without the mark are exactly the ones `--prod` lists: the same 307. No package version has both.
- The dependency tree differs a little. Four of those 307 count as direct dependencies that did not before (34 instead of
  30), because a workspace package names them as a development dependency while production needs them through another
  package. Two footprints change with it. The total stays 307.

## 5. Errors and limits

- An SBOM that cannot be read is an error for the whole release, as now.
- When OSV fails, the previous file stays, as now. More components are sent to OSV: the package names and versions, and
  nothing else (ADR-0008, point 7).
- cap-tools' release overview PDF shows the number of components in the SBOM. That number rises, because it then
  includes the tools.
- Only npm packages can be marked. Python development dependencies, as in finance-tools, are not in the SBOM and stay
  unmeasured. So do dependencies outside cap-tools' pnpm lockfile.
- The report shows more about known weaknesses in development tools than it does today, to everyone who can read it.

## 6. Tests

Test first, in the existing files, without a network:

- a marked component counts apart with the setting and as product without it;
- the same version with and without the mark counts as product;
- an SBOM without marks gives `null` and "not measured";
- a critical in the tools is flagged and leaves the product's mark alone; a high older than the grace period is not
  flagged;
- a "not affected" analysis works for a tool;
- `tree` leaves the tools out with the setting, also as direct dependencies;
- a report from an `advisories.json` without the new field is the same as today;
- `sources.toml` refuses a value that is not true or false.

Before the pull request is ready, the collector runs once against cap-tools' full SBOM, made locally, and the product's
counts are compared with today's.

## 7. Alternatives ruled out

- **Dependabot's alerts.** They describe the default branch, not a release, and need a permission that the collector's
  token does not have (ADR-0008).
- **A second SBOM file for the tools.** Two files per release to keep in step, for what one mark already says.
- **Counting apart wherever the mark appears.** my-svelte-app's framework is a development dependency whose code ships; its
  advisories would leave the product's count.
- **Adding the tools to the product's count.** What the issue rules out: it looks like risk in the product.
