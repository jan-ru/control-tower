# Advisory checks: each latest release's advisories, looked up in OSV on every run

- **Date:** 2026-12-08
- **Status:** implemented. Lookup and CVSS scoring in #17 (ADR-0008, accepted); VEX analyses in #33 (ADR-0013,
  accepted); GitHub's stated range in #31 (ADR-0014, proposed, merged 2026-12-07)
- **Decision records:** [ADR-0008](../adr/0008-current-advisories.md),
  [ADR-0013](../adr/0013-recorded-not-affected-analyses.md), [ADR-0014](../adr/0014-github-stated-range.md)
- **Code:** `advisories_status` and the functions above it in [`scripts/collect.py`](../../scripts/collect.py);
  `current_*` and `advisories_table` in [`scripts/report.py`](../../scripts/report.py); tests in
  [`scripts/test_collect.py`](../../scripts/test_collect.py) (`Cvss`, `Sbom`, `StatedRange`, `Advisories`)
- **Related:** [SBOM ingestion](sbom-ingestion.md) (where the SBOMs come from), [the collector](collector.md)

## Goal

Show, for the latest release of every artifact, the advisories that affect it **today**, not only those its scanner
knew of at the tag. A release is never measured again, so the count in its `metrics.json` goes stale; the collector
keeps it current from outside, and shows what a repository has judged not to apply without hiding it.

## Decisions

- **The repository says what a release contains; the collector says what affects it.** The SBOM is the input
  ([SBOM ingestion](sbom-ingestion.md)); OSV answers, on every run.
- **Only purls leave the collector.** Ecosystem, name and version; no repository name, no other SBOM field.
- **Severity is computed, never taken from a word.** Highest CVSS v3.x base score, by FIRST's formula, in the standard
  bands. No v3 vector means `unscored`, never guessed.
- **OSV's matching is trusted, with one exception** (ADR-0014): an npm advisory whose OSV range is open while GitHub's
  own stated range ends before the version. It is listed, not counted, and not dropped.
- **A false positive is answered at its source, not suppressed here.** No suppression list in this repository. A
  repository records its judgment as VEX in the release's SBOM (ADR-0013); the advisory stays listed with the
  judgment beside it.
- **Failures keep the last answer.** GitHub or OSV failing for a source keeps its old `advisories.json` and fails the
  run.

## Which releases, which SBOM

For each entry of the source's `releases.json` (ADR-0007: the latest release per artifact, attributed by the stored
`metrics.json` at its tag), the SBOM is the asset `sbom.cdx.json` **of that same release**, so metrics and SBOM cannot
describe different releases. Older releases are not checked.

The split point is the oldest release that has both a stored `metrics.json` and an SBOM. A release after it with a
stored file but no SBOM goes into `missing_sbom`; releases before it are ignored. A source none of whose releases
carries an SBOM gets no `advisories.json` (an old one is deleted), and the report falls back to
`security.vulnerabilities` from `metrics.json`.

## Matching

1. **Purls.** `components[]` of the SBOM, nested ones included, deduplicated. Qualifiers (`?…`) and subpath (`#…`) are
   cut. A component without a purl, or whose purl has no version, counts as `not_checked`. The version is read after
   the last `/`, so an npm scope's `@` is not taken for one.
2. **Query.** `POST /v1/querybatch` with up to 1,000 purls per call, following `next_page_token` per purl until none.
   OSV must answer one result per query, else the source errors.
3. **Records.** `GET /v1/vulns/{id}` once per advisory per run, across all sources (`PrefetchingOsv` starts each fetch
   as soon as a batch names it, side by side). `withdrawn` advisories are dropped.
4. **Stated range** (ADR-0014), per npm purl and advisory. The advisory is left out of the count and listed in
   `outside_stated_range` (`id`, `purl`, `range`) only when **all** hold:
   - every `affected` entry for that package (ecosystem `npm`, same decoded name) has only `introduced` events, and
     its `versions` list does not name the version;
   - every such entry has `database_specific.last_known_affected_version_range`;
   - that range has an exclusive upper bound (`< X`, alone or with others), every part parses, and the version is
     outside it by SemVer 2.0 precedence.

   Anything else, including `<= X`, an unreadable range or a non-npm purl, keeps OSV's answer.
5. **Aliases.** Per purl, advisories whose `{id} ∪ aliases` overlap are one group and count once. The group's entry
   takes the id with the highest score (ties by id), the union of the other ids as `aliases`, and the earliest
   `published`. An advisory counts once per affected package version, so one id against two versions counts twice.
6. **Severity.** Every `CVSS_V3` entry in `severity` and in `affected[].severity` is scored; the highest wins.
   critical ≥ 9.0, high ≥ 7.0, medium ≥ 4.0, low > 0, `none` at 0.0 (listed, not counted). Without a valid v3 vector:
   `unscored`, with `unscored: "cvss_v4_only"` or `"no_cvss"`.

## False positives

Two mechanisms, for two different causes:

| Cause | Example | Mechanism | Effect |
|---|---|---|---|
| The advisory data is wrong for this version | `xlsx` 0.20.3 in my-svelte-app: SheetJS ships from its CDN, so GitHub's OSV records for GHSA-4r6h-8v6p-xvw6 (`< 0.19.3`) and GHSA-5pgg-2g8v-p4x9 (`< 0.20.2`) carry an open range | Stated range, automatic (ADR-0014) | Listed in `outside_stated_range`, not counted |
| The advisory is right but does not apply | finance-tools' `fsspec` GHSA-27vj-qcqg-25rc: pinned by nautilus-trader, no `reference://` filesystem opened | VEX `not_affected` in the release's SBOM (ADR-0013) | Listed with its `analysis`, counted as `not_affected`, not flagged |

**VEX rules.** An entry of the SBOM's `vulnerabilities[]` applies to a found advisory when:

- `analysis.state` is `not_affected`;
- `analysis.justification` is one of CycloneDX's nine values (`code_not_present`, `code_not_reachable`,
  `requires_configuration`, `requires_dependency`, `requires_environment`, `protected_by_compiler`,
  `protected_at_runtime`, `protected_at_perimeter`, `protected_by_mitigating_control`) and `analysis.detail` is
  non-empty;
- its `id` or a `references[].id` equals the advisory's id or one of its aliases;
- its `affects[].ref` names, by `bom-ref`, a component whose purl is the advisory's purl.

The first matching entry is stored as the advisory's `analysis`. Entries in another state are skipped and not counted.
An entry that is malformed, or applies to nothing found, counts in `ignored_analyses`. `vulnerabilities` that is not a
list makes the SBOM unreadable.

Removing the purl from the SBOM (tried in my-svelte-app#248, reverted by #250) is not a fix: no later advisory
against the component would be seen.

## Stored: `history/<owner>/<repo>/advisories.json`

```json
{
  "repo": "jan-ru/my-svelte-app",
  "checked_at": "2026-12-08T08:03:07Z",
  "source": "osv",
  "releases": [{
    "tag": "2026.12.07", "components": 488, "not_checked": 0,
    "counts": {"critical": 0, "high": 0, "medium": 1, "low": 0, "unscored": 1, "not_affected": 0},
    "ignored_analyses": 0,
    "advisories": [{"id": "GHSA-…", "aliases": ["CVE-…"], "purl": "pkg:npm/…@…", "severity": "medium",
                    "score": 5.3, "published": "2026-…Z"},
                   {"id": "GHSA-…", "aliases": [], "purl": "pkg:npm/…@…", "severity": "unscored", "score": null,
                    "published": "2026-…Z", "unscored": "no_cvss"}],
    "outside_stated_range": [{"id": "GHSA-4r6h-8v6p-xvw6", "purl": "pkg:npm/xlsx@0.20.3", "range": "< 0.19.3"}]
  }],
  "missing_sbom": [{"tag": "…", "published_at": "…", "url": "…"}]
}
```

An advisory a VEX entry covers gains `"analysis": {"state": "not_affected", "justification": "…", "detail": "…"}`.
`artifact` appears per release when the stored file names one. `analysis`, `unscored`, `outside_stated_range` and
`missing_sbom` appear only when they apply. Severity counts leave out advisories with an `analysis`. A release whose
SBOM could not be read has `{"tag", "error"}` instead, and is a run error for that release only. Advisories are sorted
by severity, then score (high first), id, purl. Rewritten every run; not a measurement (`write_latest` skips it).

## Report

- **Overview:** the Advisories cell shows the current count labelled `osv`, with "N not affected" beside it.
- **Repository section:** every advisory with id, package, severity, age and analysis; the advisories outside
  GitHub's stated range named under the table; the tag-time count from `metrics.json` beside it as history.
- **Needs attention:**
  - 🔴 a critical advisory without an analysis;
  - 🟠 a high advisory without an analysis, `published` in OSV more than `advisory_grace_days` ago (`sources.toml`,
    14 by default; counted from publication, so a release cut with a known high gets no fresh grace period);
  - ❌ an SBOM that could not be read;
  - ⚪ a release in `missing_sbom`, and a release with `ignored_analyses`.

## Access and cost

GitHub through the collector's `METRICS_READ_TOKEN` (Contents: read); `api.osv.dev` needs no account. Per run: one
SBOM download per latest release, one querybatch per 1,000 purls per source, one record per distinct advisory.

## Tests (no network)

`scripts/test_collect.py`, with `FakeGh`, `GhWithSboms` and `FakeOsv`:

- `Cvss`: base scores against FIRST's examples; invalid vectors; bands; highest v3 wins across `affected`; unscored
  and why;
- `Sbom`: nested and deduplicated purls; `not_checked`; npm scopes; qualifiers and subpath cut; non-CycloneDX refused;
- `StatedRange`: SemVer precedence; only an exclusive upper bound excludes; the two xlsx records at 0.20.3; every other
  shape keeps OSV's answer; a registry `versions` list that omits the version; scoped names;
- `Advisories`: the stored shape; a new advisory appears with no change in the repository; only purls sent; aliases
  count once; withdrawn ignored; stated range listed not counted; paging and batching; one fetch per advisory per
  run; OSV failure keeps the old file and fails the run; a malformed SBOM fails only its release; `missing_sbom` and
  the split point; no SBOM, no file; VEX by id, alias or reference, per component, invalid or unmatched counted, other
  states ignored, `vulnerabilities` not a list.

## Out of scope

- Releases other than the latest per artifact.
- CVSS v4 scoring (v4 is a lookup table, not a formula; ADR-0008 leaves it to a later ADR).
- Stated ranges outside npm (PEP 440, Maven ordering).
- Whether the issue a VEX `detail` names is still open (the token has no Issues permission).
- Dependabot alerts or any default-branch view.
