# Advisory checks: each latest release's advisories, looked up in OSV on every run

- **Date:** 2026-12-08
- **Status:** implemented. Lookup and CVSS scoring in #17 (ADR-0008, accepted); VEX analyses in #33 (ADR-0013,
  accepted); GitHub's stated range in #31 (ADR-0014, accepted); development tools counted apart in #222 (ADR-0049,
  accepted)
- **Decision records:** [ADR-0008](../adr/0008-current-advisories.md),
  [ADR-0013](../adr/0013-recorded-not-affected-analyses.md), [ADR-0014](../adr/0014-github-stated-range.md),
  [ADR-0049](../adr/0049-development-tools-apart.md)
- **Code:** `advisories_status` and the functions above it in [`scripts/advisories.py`](../../scripts/advisories.py);
  `current_*` and `advisories_table` in [`scripts/report_advisories.py`](../../scripts/report_advisories.py); tests in
  [`scripts/test_collect.py`](../../scripts/test_collect.py) (`Cvss`, `Sbom`, `StatedRange`, `Advisories`) and
  [`scripts/test_report.py`](../../scripts/test_report.py)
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
- **Development tools do not count as risk in the product** (ADR-0049). For a source with `development_apart = true` in
  `sources.toml`, the advisories against the components its SBOM marks as development dependencies are counted, listed
  and flagged apart ([which components those are](sbom-ingestion.md#development-tools)). For every other source, every
  component counts as product.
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

For a source with `development_apart = true`, a release also has `development`, after `counts`:

```json
"development": {"components": 12,
                "counts": {"critical": 0, "high": 1, "medium": 0, "low": 0, "unscored": 0, "not_affected": 0}}
```

`components` is the number of development tools in the SBOM. `development` is `null` when there are none. Each advisory
against a tool has `"development": true`. The release's own `counts` then leaves the tools out, while its `components`,
`not_checked` and `ignored_analyses` still cover the whole SBOM. `outside_stated_range` does not say which entries are
against a tool.

`artifact` appears per release when the stored file names one. `analysis`, `unscored`, `outside_stated_range` and
`missing_sbom` appear only when they apply. Severity counts leave out advisories with an `analysis`. A release whose
SBOM could not be read has `{"tag", "error"}` instead, and is a run error for that release only. Advisories are sorted
by severity, then score (high first), id, purl. Rewritten every run; not a measurement (`write_latest` skips it).

## Report

- **Overview:** the Advisories cell shows the current count labelled `osv`, with "N not affected" beside it.
- **Development tools**, for a release that has `development`: the Overview and Exposure cells add
  `🔧 development tools: 1 high` behind the product's count, with the critical ones in front when there are any and the
  "not affected" ones behind. The mark (✅, 🟠, 🔴) is the product's only. When `development` is `null`, the cells say
  `🔧 development tools: _not measured_`.
- **Security section, Exposure** (#13): every advisory with id, package, severity, age and analysis, collapsed per
  artifact and named with it; those against development tools in a second collapsed list, "advisories in development
  tools"; the advisories outside GitHub's stated range named under the tables.
- **Repository section:** the current count, with the tag-time count from `metrics.json` beside it as history,
  and the development tools' count per severity on a line of its own. The release's number of components covers the
  whole SBOM, and says how many of them are development tools.
- **Needs attention:**
  - 🔴 a critical advisory without an analysis, with a line of its own for those in development tools;
  - 🟠 a high advisory without an analysis and not against a development tool, `published` in OSV more than
    `advisory_grace_days` ago (`sources.toml`, 14 by default; counted from publication, so a release cut with a known
    high gets no fresh grace period);
  - ❌ an SBOM that could not be read;
  - ⚪ a release in `missing_sbom`, and a release with `ignored_analyses`.

## Access and cost

GitHub through the collector's `METRICS_READ_TOKEN` (Contents: read); `api.osv.dev` needs no account. Per run: one
SBOM download per latest release, one querybatch per 1,000 purls per source, one record per distinct advisory.

## Behaviour

Each statement cites the tests that prove it (ADR-0016). They run with no network, over `FakeGh`, `GhWithSboms` and
`FakeOsv`.

### Scoring

- A CVSS v3.x base score is computed by FIRST's formula, matching the specification's examples; what is not a v3
  vector has no score.
  `scripts/test_collect.py::Cvss::test_base_scores_match_the_specification`
  `scripts/test_collect.py::Cvss::test_what_is_not_a_v3_vector_has_no_score`
- Scores fall in the standard bands: critical ≥ 9.0, high ≥ 7.0, medium ≥ 4.0, low > 0, none at 0.0.
  `scripts/test_collect.py::Cvss::test_the_bands`
- The highest v3 score wins, across `severity` and `affected[].severity`.
  `scripts/test_collect.py::Cvss::test_the_highest_v3_score_wins_and_affected_entries_count`
- An advisory without a v3 vector is `unscored`, with `cvss_v4_only` or `no_cvss` as the reason.
  `scripts/test_collect.py::Cvss::test_an_advisory_without_a_v3_vector_is_unscored_and_says_why`

### Stated range (ADR-0014)

- Versions compare by SemVer 2.0 precedence.
  `scripts/test_collect.py::StatedRange::test_semver_precedence`
- Only a version past an exclusive upper bound is outside the stated range; every other shape keeps OSV's answer.
  `scripts/test_collect.py::StatedRange::test_only_a_version_past_an_exclusive_upper_bound_is_outside`
  `scripts/test_collect.py::StatedRange::test_osvs_answer_stands_for_any_other_shape`
- The two xlsx records are outside their stated range at the CDN version 0.20.3.
  `scripts/test_collect.py::StatedRange::test_the_xlsx_records_are_outside_their_stated_range_at_the_cdn_version`
- A registry `versions` list that omits the version does not keep the advisory; a scoped package is matched by its
  decoded name.
  `scripts/test_collect.py::StatedRange::test_a_registry_version_list_that_omits_the_version_does_not_keep_it`
  `scripts/test_collect.py::StatedRange::test_a_scoped_package_is_matched_by_its_decoded_name`
- An advisory outside GitHub's stated range is listed in `outside_stated_range`, not counted.
  `scripts/test_collect.py::Advisories::test_an_advisory_outside_githubs_stated_range_is_listed_not_counted`

### Lookup

- `advisories.json` has the shape shown above.
  `scripts/test_collect.py::Advisories::test_the_latest_release_is_looked_up_and_stored_as_adr_0008_shows`
- An advisory published after the tag appears on the next run, with no change in the repository.
  `scripts/test_collect.py::Advisories::test_an_advisory_published_after_the_tag_appears_on_the_next_run_with_no_change_in_the_repository`
- Only purls are sent to OSV.
  `scripts/test_collect.py::Advisories::test_only_purls_are_sent_to_osv`
- Advisories whose ids and aliases overlap count once, with the highest score.
  `scripts/test_collect.py::Advisories::test_aliases_of_one_advisory_count_once_with_the_highest_score`
- Null aliases and a `published` date without a zone are read.
  `scripts/test_collect.py::Advisories::test_null_aliases_and_a_published_date_without_a_zone_are_read`
- Withdrawn advisories are dropped; unscored ones are counted.
  `scripts/test_collect.py::Advisories::test_withdrawn_advisories_are_ignored_and_unscored_ones_counted`
- OSV is queried in batches and paged per purl; each advisory record is fetched once per run across sources.
  `scripts/test_collect.py::Advisories::test_osv_is_paged_and_batched`
  `scripts/test_collect.py::Advisories::test_an_advisory_is_fetched_once_per_run_across_sources`
- When OSV fails, the old `advisories.json` stays and the run fails.
  `scripts/test_collect.py::Advisories::test_when_osv_fails_the_old_file_stays_and_the_run_fails`
- `advisories.json` is not a measurement.
  `scripts/test_collect.py::Advisories::test_advisories_json_is_not_a_measurement`
- The run summary lists the counts.
  `scripts/test_collect.py::Advisories::test_the_summary_lists_the_counts`

### Development tools (ADR-0049)

- For a source with `development_apart`, the advisories against development tools are counted in `development`, not in
  `counts`, and each carries `"development": true`; `components` still counts the whole SBOM.
  `scripts/test_collect.py::Advisories::test_development_tools_are_counted_apart_from_the_product`
- Without the setting they count as product, and nothing in the file mentions development.
  `scripts/test_collect.py::Advisories::test_without_the_setting_development_tools_count_as_product`
- When the SBOM marks no component, `development` is `null`.
  `scripts/test_collect.py::Advisories::test_an_sbom_that_marks_no_development_tool_says_so`
- A `not_affected` analysis applies to a development tool, and counts in the tools' `not_affected`.
  `scripts/test_collect.py::Advisories::test_a_not_affected_analysis_applies_to_a_development_tool`
- The run summary names the development tools' counts behind the product's.
  `scripts/test_collect.py::Advisories::test_the_summary_names_the_development_tools_counts`

### VEX (ADR-0013)

- A `not_affected` analysis is stored beside its advisory and counted apart from the severities.
  `scripts/test_collect.py::Advisories::test_a_not_affected_analysis_is_stored_beside_its_advisory_and_counted_apart`
- An analysis may name the advisory by its id, an alias or a reference.
  `scripts/test_collect.py::Advisories::test_an_analysis_may_name_the_advisory_by_an_alias_or_a_reference`
- An analysis covers only the components its `affects` names.
  `scripts/test_collect.py::Advisories::test_an_analysis_covers_only_the_components_it_affects`
- An analysis without a listed justification or a detail, or that applies to nothing found, changes nothing and counts
  in `ignored_analyses`.
  `scripts/test_collect.py::Advisories::test_an_analysis_without_a_listed_justification_or_a_detail_changes_nothing_and_is_counted`
  `scripts/test_collect.py::Advisories::test_an_analysis_naming_no_advisory_found_or_no_known_component_is_counted`
- Entries in another state change nothing and are not counted.
  `scripts/test_collect.py::Advisories::test_other_states_change_nothing_and_are_not_counted`
- Two analyses of one advisory are both used.
  `scripts/test_collect.py::Advisories::test_two_analyses_of_one_advisory_are_both_used`

### Report

- The Overview shows the current count labelled `osv`; a row without an SBOM keeps its scanner and a footnote.
  `scripts/test_report.py::Report::test_the_overview_shows_the_current_count_labelled_osv`
  `scripts/test_report.py::Report::test_a_row_without_an_sbom_keeps_its_scanner_and_the_footnote`
- The Security section lists the advisories; the repository section shows the count, with the count at measurement
  beside it.
  `scripts/test_report.py::Report::test_the_section_lists_the_advisories_and_the_count_at_measurement`
- A critical advisory is flagged 🔴 and replaces the tag-time flag.
  `scripts/test_report.py::Report::test_a_critical_is_flagged_and_replaces_the_tag_time_flag`
- A high advisory is flagged 🟠 only after `advisory_grace_days` (14 by default), counted from its publication.
  `scripts/test_report.py::Report::test_a_high_is_flagged_only_after_the_grace_period_counted_from_its_publication`
  `scripts/test_report.py::Report::test_the_grace_period_is_a_setting`
  `scripts/test_report.py::Report::test_main_reads_the_grace_setting_and_defaults_to_14`
- A release in `missing_sbom` is flagged ⚪; an unreadable SBOM is shown and flagged ❌ without hiding the count at
  measurement.
  `scripts/test_report.py::Report::test_a_release_without_an_sbom_is_flagged`
  `scripts/test_report.py::Report::test_an_unreadable_sbom_is_shown_and_flagged`
  `scripts/test_report.py::Report::test_an_unreadable_sbom_does_not_hide_the_count_at_measurement`
- Advisories outside GitHub's stated range are named under the table, not counted.
  `scripts/test_report.py::Report::test_advisories_outside_githubs_stated_range_are_named_not_counted`
- A `not_affected` high is not flagged and is counted apart; the section shows its justification and detail, and
  keeps four columns when no advisory has an analysis.
  `scripts/test_report.py::Report::test_a_not_affected_high_is_not_flagged_and_is_counted_apart`
  `scripts/test_report.py::Report::test_the_section_shows_the_justification_and_the_detail`
  `scripts/test_report.py::Report::test_without_analyses_the_table_keeps_its_four_columns`
- An analysis that applied to nothing is flagged ⚪.
  `scripts/test_report.py::Report::test_an_analysis_that_applied_to_nothing_is_flagged_white`
- Text from OSV or a VEX detail cannot break the table.
  `scripts/test_report.py::Report::test_values_from_osv_cannot_break_the_table`
  `scripts/test_report.py::Report::test_a_detail_cannot_break_the_table`
- A check older than a day says so.
  `scripts/test_report.py::Report::test_a_check_older_than_a_day_says_so`
- The development tools' count stands behind the product's in the Overview and Exposure and leaves its mark alone; the
  critical ones are named only when there are any.
  `scripts/test_report.py::Report::test_development_tools_stand_beside_the_product_and_leave_its_mark_alone`
- When `development` is `null`, the Overview and the repository section say the development tools are not measured.
  `scripts/test_report.py::Report::test_development_tools_that_the_sbom_does_not_mark_are_not_measured`
- A critical advisory in the development tools is flagged 🔴 on a line of its own; a high one is not flagged, also past
  the grace period.
  `scripts/test_report.py::Report::test_only_a_critical_in_the_development_tools_is_flagged`
- A `not_affected` critical in the development tools is not flagged and is counted apart.
  `scripts/test_report.py::Report::test_a_not_affected_critical_in_the_development_tools_is_not_flagged`
- The advisories against development tools have a list of their own, after the product's.
  `scripts/test_report.py::Report::test_the_development_tools_have_a_list_of_their_own`
- The repository section counts the development tools' advisories per severity.
  `scripts/test_report.py::Report::test_the_repository_section_counts_the_development_tools_per_severity`
- The repository section says how many of the release's components are development tools, when the SBOM marks any.
  `scripts/test_report.py::Report::test_the_repository_section_says_how_many_components_are_development_tools`

## Out of scope

- Releases other than the latest per artifact.
- CVSS v4 scoring (v4 is a lookup table, not a formula; ADR-0008 leaves it to a later ADR).
- Stated ranges outside npm (PEP 440, Maven ordering).
- Whether the issue a VEX `detail` names is still open (the token has no Issues permission).
- Dependabot alerts or any default-branch view.
