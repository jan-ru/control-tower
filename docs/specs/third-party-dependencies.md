# Third-party dependencies: DEPENDENCIES.md

- **Date:** 2026-12-15
- **Status:** implemented in #141; development tools left out in #222
- **Decision records:** [ADR-0037](../adr/0037-direct-dependencies-from-the-sboms-graph.md),
  [ADR-0049](../adr/0049-development-tools-apart.md)
- **Code:** [`scripts/components.py`](../../scripts/components.py), [`scripts/third_party.py`](../../scripts/third_party.py),
  `advisories_status` (the trees) in [`scripts/advisories.py`](../../scripts/advisories.py) and `check_source` (writes
  `components.json`) in [`scripts/collect.py`](../../scripts/collect.py), `third_party_line` in
  [`scripts/report_dependencies.py`](../../scripts/report_dependencies.py), the step in [`collect.yml`](../../.github/workflows/collect.yml); tests in
  [`scripts/test_components.py`](../../scripts/test_components.py), [`scripts/test_third_party.py`](../../scripts/test_third_party.py)
  and [`scripts/test_collect.py`](../../scripts/test_collect.py)
- **Related:** [SBOM ingestion](sbom-ingestion.md) (where the SBOM comes from), [report](report.md) (the link to the page),
  [dependency graph](dependency-graph.md) (a different graph: between the maintainer's own repositories)

## Goal

Help reduce and harmonize the third-party dependencies across the repositories. A flat list of every component does
not help: most are transitive, and only a direct dependency can be removed. So the page is built around the direct
dependencies, each with the number of components it alone brings in, and around the versions that differ between
repositories.

## Decisions

- **The tree comes from the SBOM's `dependencies` graph**, not from lock files read by the collector. Repositories
  publish, the collector stores (ADR-0001, ADR-0006).
- **Artifact level only.** An SBOM describes an artifact; a workspace's packages are not told apart (cap-tools has one
  root for the whole workspace).
- **Private repositories are included.** The Information Protection Policy §4 classes code and release assets as Public,
  so the dependency lists may stand on the public `history` branch (ADR-0037).
- **The page describes the product** (ADR-0049). For a source with `development_apart = true` in `sources.toml`, the
  development tools ([which components those are](sbom-ingestion.md#development-tools)) are left out of everything
  below: the direct dependencies, the footprints, the totals and the stored purls. For every other source, development
  dependencies stay in, with the scope `dev`.
- **Drift covers direct dependencies across artifacts**; the several-versions list covers every component of one
  artifact.
- **Shown, never flagged.** Nothing goes into Needs attention; drift and size are input for decisions, not failures.
- **Derived from the download the advisories already make**, in the same run, for the same releases. Nothing more is
  fetched.

## What is read

The `sbom.cdx.json` of each latest release per artifact ([SBOM ingestion](sbom-ingestion.md)): `metadata.component`'s
`bom-ref` is the root; `dependencies[].ref` and `dependsOn` are the edges; each component's `group`, `name`, `version`,
`purl` and `properties` give the row.

- **Root and direct.** The root's `dependsOn`, resolved to components by `bom-ref`; a ref that names no component is
  skipped.
- **Footprint** of a direct dependency: the components reachable from it, itself included, that no other direct
  dependency reaches, so what leaves the artifact with it. Reach is computed with a visited set, so a cycle ends.
- **Scope** is `dev` when the component has the property `cdx:npm:package:development` = `true`, else `runtime`.
- **Ecosystem** is the purl type (`npm`, `pypi`, ...), `unknown` without a purl.
- **Name** is `group/name` when there is a group (`@sveltejs/kit`), else `name`.
- **Totals:** `direct` is the direct count, `all` every component (nested ones included, development tools left out as
  above), `transitive` is `all - direct`.
- **No graph** when `dependencies` is not a list, has no entry for the root, or the root is not readable. Then only
  `all` is counted. A malformed graph is treated the same, or its bad entry skipped; it is never an error.

## Stored: `history/<owner>/<repo>/components.json`

Written by `collect.py` next to `advisories.json`, from the same downloaded bytes, for the same releases. Rewritten
every run, except that a source whose releases cannot be listed, or whose GitHub or OSV calls fail, keeps its old file.

```json
{
  "repo": "jan-ru/my-svelte-app",
  "checked_at": "2026-12-15T06:30:00Z",
  "releases": [
    {"tag": "2026.12.09", "graph": true,
     "totals": {"direct": 33, "transitive": 460, "all": 493},
     "direct": [{"name": "mermaid", "version": "12.3.0", "ecosystem": "npm", "scope": "dev", "footprint": 114}],
     "components": ["pkg:npm/mermaid@12.3.0", "..."]}
  ],
  "totals": [{"tag": "2026.12.09", "published_at": "...", "direct": 33, "transitive": 460, "all": 493}]
}
```

- `artifact` is added to a release entry and a totals row where the release has one (finance-tools' trains).
- `direct` is sorted by footprint, largest first, then by name; it is absent when `graph` is false.
- `components` holds every versioned purl, qualifiers and subpath cut, deduplicated and sorted, without those of the
  development tools for a source with `development_apart`. The SBOM itself is not
  stored.
- `totals` has one row per artifact and tag ever read, carried over from the previous file and extended, newest first,
  so the trend survives the next release. A release without a graph has `direct` and `transitive` absent, not 0
  (ADR-0003: left out is not measured).
- An SBOM that could not be read has no entry here; `advisories.json` carries the error.
- A failure in reading the graph of a release is an error of the run, `<repo>: components of <tag>: <error>`; that
  release has no entry, and its advisories are unaffected.
- A previous `components.json` that cannot be read, or has a totals row without a string tag or date (or an `artifact` that is not a string), is treated as absent: its
  totals start again, and the run records `<repo>: components.json could not be read, its totals start again: ...`.
- No release with an SBOM: no file, and an old one is deleted.

## The page: `DEPENDENCIES.md`

Written by `scripts/third_party.py` on the `history` branch, in `collect.yml` after `report.py`. It reads only the
`components.json` files and `sources.toml` (for the order of the repositories, and for which repositories are shown: only those it lists) and fetches nothing. A note at the top says
what footprint is (a footprint of 0 means another direct dependency also brings it in) and that the page is shown, never flagged. It also
names the shown repositories with `development_apart`, whose development tools are left out.

1. **Direct dependencies.** Per repository and artifact, a heading `repo · artifact @ tag` and a table of Package,
   Version, Ecosystem, Scope and Footprint, in the order `tree` stored them (largest footprint first, then name). A release without a graph has one line: "No dependency
   graph in its SBOM: N components in all."
2. **Version drift.** A table of each package that is a direct dependency in two or more artifacts, with one column per
   artifact holding its version, blank where absent, and a warning mark in the first column when the versions differ,
   those rows first. Then, per artifact, the packages present at several versions among all its components.
3. **Totals.** A table per artifact of Tag, Published, Direct, Transitive and All for every row in `totals`, newest
   first; _not measured_ where absent.

`collect.yml`'s step `scripts/collect_and_commit.sh` runs `third_party.py` after `report.py` with `|| status=$?`: a
failure of the page fails the run, but does not stop the commit and push of what was collected.

`REPORT.md` links the page, after its Dependencies section, when any `components.json` is stored.

## Behaviour

Each statement cites the tests that prove it (ADR-0016). They run with no network, over small inline SBOMs shaped like
the real `pnpm sbom` and `uv export` output.

### Reading an SBOM

- The root's `dependsOn` are the direct dependencies, each with the footprint of the components only it brings in.
  `scripts/test_components.py::Tree::test_the_roots_dependson_are_the_direct_dependencies_with_exclusive_footprints`
- A direct dependency that another direct one also pulls in has footprint 0.
  `scripts/test_components.py::Tree::test_a_direct_dependency_another_pulls_in_has_footprint_0`
- A graph node that is not a component (a workspace member the root depends on) is walked through: what it needs is not
  counted in any direct dependency's footprint.
  `scripts/test_components.py::Tree::test_a_graph_node_that_is_no_component_still_keeps_what_it_needs`
- A cycle in the graph ends.
  `scripts/test_components.py::Tree::test_a_cycle_ends`
- Direct dependencies are sorted by footprint, then by name.
  `scripts/test_components.py::Tree::test_sorted_by_footprint_then_name`
- A component with the pnpm development property is `dev`, its ecosystem is its purl type, and a group is part of its
  name.
  `scripts/test_components.py::Tree::test_dev_scope_ecosystem_and_group_in_the_name`
- With `development_apart`, the development tools are left out of the direct dependencies, the footprints, the totals
  and the purls; without it they stay in.
  `scripts/test_components.py::Tree::test_development_tools_are_left_out_when_they_count_apart`
- A `dependsOn` ref that names no component is skipped and counted nowhere.
  `scripts/test_components.py::Tree::test_a_dangling_ref_is_skipped`
- An SBOM without a graph keeps its total only.
  `scripts/test_components.py::Tree::test_without_a_graph_only_the_total_is_kept`
- A graph with no entry for the root is no graph.
  `scripts/test_components.py::Tree::test_a_graph_without_the_root_is_no_graph`
- The components kept are the versioned purls, qualifiers and subpath cut, deduplicated and sorted; nested and unversioned
  components still count in the total.
  `scripts/test_components.py::Tree::test_components_are_versioned_purls_cut_deduplicated_and_sorted`
- A malformed graph is no graph, or its bad entry is skipped; it is never an error.
  `scripts/test_components.py::Tree::test_a_malformed_graph_is_no_graph_and_never_an_error`
- What is not JSON, not CycloneDX, or has a component that is not an object is refused.
  `scripts/test_components.py::Tree::test_what_is_not_a_cyclonedx_sbom_is_refused`
- A purl's name is percent-decoded, its qualifiers are cut and an npm scope is kept.
  `scripts/test_components.py::Tree::test_split_purl_decodes_the_name_and_cuts_qualifiers`

### The stored file

- The totals of earlier releases are carried over and extended, newest first.
  `scripts/test_components.py::Document::test_totals_are_carried_over_and_extended_newest_first`
- A tag read again is one row, rewritten.
  `scripts/test_components.py::Document::test_the_same_tag_is_one_row_rewritten`
- Each artifact keeps its own rows.
  `scripts/test_components.py::Document::test_artifacts_keep_their_own_rows`
- `components.json` is written for the latest release of each artifact from the download the advisories already make,
  one download per asset.
  `scripts/test_collect.py::Advisories::test_components_json_is_written_from_the_same_download`
- For a source with `development_apart`, `components.json` leaves out the development tools.
  `scripts/test_collect.py::Advisories::test_components_json_leaves_out_development_tools_counted_apart`
- The totals of a release stay in the file when a later release is collected.
  `scripts/test_collect.py::Advisories::test_components_totals_are_carried_to_the_next_release`
- When no release carries an SBOM, no `components.json` is written and an old one is deleted.
  `scripts/test_collect.py::Advisories::test_without_any_sbom_no_components_file_and_an_old_one_goes`
- An unreadable SBOM has no entry in `components.json`.
  `scripts/test_collect.py::Advisories::test_an_unreadable_sbom_has_no_components_entry`
- A previous `components.json` that cannot be read is treated as absent: its totals start again and the run records an
  error.
  `scripts/test_collect.py::Advisories::test_an_unreadable_components_file_restarts_its_totals_and_is_an_error`
- So is one with a totals row whose tag or date is not a string (a `null` date, for one), instead of failing the run.
  `scripts/test_collect.py::Advisories::test_a_mistyped_components_file_restarts_its_totals_and_is_an_error`
- So is one with a totals row without a whole `all` count, or with a `direct` or `transitive` that is not one, which the
  page could not show.
  `scripts/test_collect.py::Advisories::test_a_totals_row_without_a_count_restarts_its_totals_and_is_an_error`
- A failure in reading the graph of a release is an error of the run and leaves that release out; its advisories stand.
  `scripts/test_collect.py::Advisories::test_a_components_failure_is_an_error_and_the_advisories_stand`

### The page

- Each artifact's direct dependencies are listed with version, ecosystem, scope and footprint, in the order `tree` stored
  them: largest footprint first, then name.
  `scripts/test_third_party.py::Page::test_direct_dependencies_per_artifact_in_footprint_order`
- A release whose SBOM has no graph shows its total of components.
  `scripts/test_third_party.py::Page::test_an_sbom_without_a_graph_shows_its_total`
- A package that is a direct dependency in two or more artifacts is marked only when its versions differ, and those rows
  come first.
  `scripts/test_third_party.py::Page::test_drift_marks_only_differing_versions_and_lists_them_first`
- The packages present at several versions inside one artifact are listed with those versions.
  `scripts/test_third_party.py::Page::test_several_versions_inside_one_artifact`
- The totals are listed newest first, with _not measured_ where a release has no graph.
  `scripts/test_third_party.py::Page::test_totals_newest_first_with_not_measured`
- The repositories follow the order of `sources.toml`.
  `scripts/test_third_party.py::Page::test_repositories_follow_sources_toml`
- With nothing stored, the page says so.
  `scripts/test_third_party.py::Page::test_nothing_stored_says_so`
- The page says it is shown, never flagged, and that a footprint of 0 means another direct dependency also brings it in.
  `scripts/test_third_party.py::Page::test_shown_never_flagged`
- The page names the repositories whose development tools are left out, and only those it shows.
  `scripts/test_third_party.py::Page::test_the_page_names_the_repositories_whose_development_tools_are_left_out`,
  `scripts/test_third_party.py::Page::test_a_repository_with_nothing_stored_is_not_named_as_leaving_tools_out`
- `REPORT.md` links the page only when a `components.json` exists.
  `scripts/test_third_party.py::ReportLink::test_report_links_the_page_only_when_a_components_file_exists`

### The run

- A failure of `third_party.py` fails the run after the commit and push of what was collected, not before.
  `scripts/test_collect_and_commit.py::CollectAndCommit::test_a_failing_script_still_has_the_run_committed_and_pushed_and_then_fails_it`

## Out of scope

- Direct dependencies per workspace package (cap-tools and finance-tools): #143.
- finance-tools' SBOM keeping its graph (`release_sbom.py` drops `bom-ref` and `dependencies`): jan-ru/finance-tools#2163. Until
  its next release carries one, it is shown by its total.
- Generating SBOMs, or reading lock files here.
- Flagging drift or size, or any ranking beyond sorting by footprint.
- Unused dependencies: found from the code, in each repository (#142 and the linked issues).
- Licences.
