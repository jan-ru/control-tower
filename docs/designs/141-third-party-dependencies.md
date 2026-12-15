# Design: DEPENDENCIES.md, the third-party dependencies across the repositories (#141)

- **Date:** 2026-12-15
- **Issue:** [#141](https://github.com/jan-ru/control-tower/issues/141), class Architectural
- **Decision record:** [ADR-0037](../adr/0037-direct-dependencies-from-the-sboms-graph.md) (Proposed)
- **Status:** approved in conversation 2026-12-15; this file is removed before the build is merged

## Goal

Help reduce and harmonize the third-party dependencies across the repositories. A flat list of every component does
not help: most are transitive, and only a direct dependency can be removed. So the page is built around the direct
dependencies, each with the number of components it alone brings in, and around the versions that differ between
repositories.

## What the SBOMs hold today

Read from each repository's latest releases on 2026-12-15:

| Repository | Writer | `dependencies` graph | Root's direct dependencies | Dev marked |
|---|---|---|---|---|
| my-svelte-app (2026.12.09) | `pnpm sbom`, CycloneDX 1.7 | yes, 494 entries | 33 | yes: property `cdx:npm:package:development` = `true`, `scope: excluded` |
| cap-tools (2026.12.08) | `pnpm sbom`, CycloneDX 1.7 | yes, 492 entries | 33, one root (`sap-tools`) for the whole workspace | yes, same property |
| businessglossary (v0.1.3) | `uv export --no-dev`, CycloneDX 1.5 | yes, 10 entries | 3 | no dev dependencies in it |
| finance-tools (2026.12.14, both trains) | `scripts/release_sbom.py`, CycloneDX 1.5 | **no**: it keeps only `type, group, name, version, purl, licenses` and drops `bom-ref` with the graph | — | runtime only (its ADR-113) |

The root is `metadata.component`; its `bom-ref` is the `ref` whose `dependsOn` lists the direct dependencies.

## Decisions made in the conversation

1. **The tree comes from the SBOM's `dependencies` graph** (the issue's option 1), not from lock files read by the
   collector. Repositories publish, the collector stores (ADR-0001, ADR-0006). finance-tools gets a sub-issue to keep
   the graph in `release_sbom.py`; until its next release it is shown by total only.
2. **Artifact level only.** cap-tools' and finance-tools' SBOMs are per artifact; attributing a direct dependency to a
   workspace package is deferred to a follow-up issue.
3. **Private repositories are included.** The Information Protection Policy §4 classes code and release assets as
   Public, and repositories hold Public information only, so the dependency lists of cap-tools and finance-tools may
   stand on control-tower's public `history` branch. ADR-0037 records the check.
4. **Drift covers direct dependencies across artifacts**; the several-versions-in-one-artifact list covers every
   component.

## Architecture

```
collect.py ── advisories_status ── downloads sbom.cdx.json (already) ──┬─ sbom_purls / OSV  → advisories.json (as now)
                                                                       └─ components.tree() → components.json (new)
third_party.py ── reads components.json + sources.toml ── writes DEPENDENCIES.md (new)
report.py ── one line linking DEPENDENCIES.md (new)
```

### `scripts/components.py` (new, pure, standard library)

- `tree(content: bytes) -> dict`: from one SBOM, the entry stored for its release (below). Raises `ValueError` for
  what `sbom_purls` already refuses, so an unreadable SBOM stays one error.
- **Root:** `metadata.component["bom-ref"]`. A graph is present when `dependencies` is a non-empty list and has an entry
  whose `ref` is the root. Otherwise `graph: false`, and only `all` is counted.
- **Direct:** the root's `dependsOn`, resolved to components by `bom-ref`. A `ref` with no component is skipped.
- **Reach:** for each component, the set reachable through `dependsOn` (iterative, cycle-safe).
- **Footprint of a direct dependency `d`:** `|reach(d) ∪ {d}  −  ⋃ reach(d′) ∪ {d′} for every other direct d′|`, the
  components that would leave the artifact with `d`. A direct dependency that another direct one also pulls in has
  footprint 0.
- **Scope:** `dev` when the component has property `cdx:npm:package:development` = `true`, else `runtime`.
- **Ecosystem:** the purl type (`npm`, `pypi`, …); `unknown` without a purl.
- **Name:** `group/name` when there is a group (npm scopes: `@sveltejs/kit`), else `name`.
- **Totals:** `direct` = the direct count; `all` = every component, nested ones included (as `sbom_purls` counts);
  `transitive` = `all − direct`.

### Stored: `history/<owner>/<repo>/components.json`

Written by `collect.py` next to `advisories.json`, from the same downloaded bytes, for the same releases (the latest
per artifact in `releases.json`). Rewritten every run.

```json
{
  "repo": "jan-ru/my-svelte-app",
  "checked_at": "2026-12-15T06:30:00Z",
  "releases": [
    {"tag": "2026.12.09", "graph": true,
     "totals": {"direct": 33, "transitive": 460, "all": 493},
     "direct": [{"name": "@sveltejs/kit", "version": "3.5.0", "ecosystem": "npm", "scope": "dev", "footprint": 41}],
     "components": ["pkg:npm/%40sveltejs/kit@3.5.0", "…"]}
  ],
  "totals": [{"tag": "2026.12.09", "published_at": "…", "direct": 33, "transitive": 460, "all": 493}]
}
```

- `artifact` is added to a release entry where `releases.json` has one (finance-tools' trains).
- `components`: every versioned purl, qualifiers cut, deduplicated, sorted (about 25 KB for 500 components). Needed for
  the several-versions list; the SBOM itself is still not stored.
- `totals`: one row per artifact and tag ever read, carried over from the previous file and extended, newest first, so
  the trend survives the next release. A graph-less release has `direct` and `transitive` absent, not 0 (ADR-0003's
  rule: left out is not measured).
- An SBOM that could not be read writes no entry here; `advisories.json` already carries the error and fails the run.
- No release with an SBOM: no file, and an old one is deleted, as for `advisories.json`.

### `scripts/third_party.py` (new) → `history/DEPENDENCIES.md`

Run in `collect.yml` after `report.py`, `python3 scripts/third_party.py history`. Reads only `components.json` files
and `sources.toml` (for the order of the repositories). Fetches nothing.

1. **Direct dependencies.** Per repository, per artifact (heading `repo · artifact @ tag`): a table Package, Version,
   Ecosystem, Scope, Footprint, sorted by footprint descending then name. A release with `graph: false` shows one line:
   "No dependency graph in its SBOM: N components in all."
2. **Version drift.**
   - A table of each package (ecosystem + name) that is a direct dependency in two or more artifacts: one column per
     artifact holding the version, blank where absent, and ⚠ in the first column when the versions differ. Sorted with
     ⚠ first, then by name.
   - Per artifact, the packages present at several versions among all its components, with those versions.
3. **Totals.** A table per artifact of Tag, Direct, Transitive, All for every row in `totals`, newest first;
   _not measured_ where absent.

A footer says the page is shown, never flagged, and where the data comes from. Nothing goes into Needs attention.

`REPORT.md` gains one line after the Dependencies section, linking `DEPENDENCIES.md`, when any `components.json`
exists.

## Error handling

- SBOM unreadable: already an `error` in `advisories.json` and a failed run; no `components.json` entry for it.
- Graph absent or root missing from it: `graph: false`, page says so, not an error.
- A `dependsOn` ref that names no component: skipped (counted nowhere), not an error.
- Cycles in the graph: reach is computed with a visited set.

## Testing

All without network, in `python3 -m unittest discover -s scripts`.

- `scripts/test_components.py`: root and direct; exclusive footprint with a shared subtree; a direct dependency also
  pulled in by another (footprint 0); a cycle; dev from the pnpm property; group in the name; graph absent; root not in
  the graph; a dangling ref; totals. Fixtures are small inline SBOMs shaped like the real pnpm and uv output above.
- `scripts/test_collect.py`: `components.json` written for the latest release per artifact from the same download (one
  download per asset); `totals` carried over and extended; no SBOM, no file and an old one deleted; artifact kept.
- `scripts/test_third_party.py`: the three sections; footprint order; drift ⚠ only when versions differ; several
  versions in one artifact; graph-less line; not measured in totals; no files, a page that says nothing is stored.
- `scripts/test_report.py`: the link line only when a `components.json` exists.

## Documentation

- New spec `docs/specs/third-party-dependencies.md`, each statement citing its tests; a feature in `features.toml`
  owning `scripts/components.py`, `scripts/third_party.py` and their tests (and `collect.py`, `collect.yml`).
- `docs/specs/sbom-ingestion.md`: "Not stored here" and "What the collector reads" updated (the graph and `bom-ref` are
  now read); the per-repository table notes the graph.
- `docs/specs/report.md`: the link line. `collect.yml`'s header comment: the new step and file; no new token scope.
- ADR-0037, Proposed in this branch, Accepted in the build's last commit; it supersedes ADR-0008 for its "It is not
  stored" point only, following ADR-0035's precedent.

## Follow-up issues (opened with the build, not part of it)

- jan-ru/finance-tools: `release_sbom.py` keeps `bom-ref` and the `dependencies` graph of each train, with the
  repository's own packages collapsed into `metadata.component`.
- jan-ru/control-tower: direct dependencies per workspace package in cap-tools and finance-tools.

## Done when (from the issue)

- `DEPENDENCIES.md` is rewritten on each collection with sections 1 to 3, with tests and a spec citing them.
- Section 1 shows a footprint for my-svelte-app, businessglossary and cap-tools (artifact level); finance-tools shows
  its total until its SBOM carries a graph.

## Out of scope

- Generating SBOMs or reading lock files here.
- Flagging drift or size; any ranking beyond sorting by footprint.
- Unused dependencies: found from the code, in each repository (#142 and the linked issues).
- Licences.
