# SBOM ingestion: how each release's SBOM reaches control-tower

- **Date:** 2026-12-08
- **Status:** implemented for finance-tools (both trains), my-svelte-app, businessglossary and cap-tools
- **Decision records:** [ADR-0008](../adr/0008-current-advisories.md) (an SBOM per release),
  [ADR-0013](../adr/0013-recorded-not-affected-analyses.md) (VEX inside it),
  [ADR-0037](../adr/0037-direct-dependencies-from-the-sboms-graph.md) (the dependency graph in it),
  [ADR-0049](../adr/0049-development-tools-apart.md) (the development tools in it), ADR-0001 of jan-ru/.github (releases
  from tags)
- **Code:** `sbom_asset`, `sbom_purls`, `sbom_tools`, `sbom_analyses` and `advisories_status` in
  [`scripts/advisories.py`](../../scripts/advisories.py); `development_tools` in
  [`scripts/components.py`](../../scripts/components.py); each repository's release workflow (below)
- **Related:** [advisory checks](advisory-checks.md) (what is done with it), [the collector](collector.md)

## Goal

Every release says what it contains, in a standard format, attached to the release itself, so the collector can keep
its advisories current without checking out code or deciding per repository which lockfile describes which artifact.

## Decisions

- **The repository writes it; control-tower only reads it.** The SBOM is a fact about the tag (ADR-0001: measure
  locally), so it is built from the tag's lockfile in the repository's own release workflow.
- **One asset name, one format.** `sbom.cdx.json`, CycloneDX JSON, spec 1.5 or later, attached to the release next to
  `metrics.json`. One per release; a repository with several artifacts writes it for that release's artifact.
- **Pulled, not pushed** (ADR-0002). The collector downloads the asset with its read-only token. Nothing is sent to
  control-tower, and nothing here needs to change when a repository starts publishing one.
- **Not stored here.** The release asset is the copy; `history/` keeps the component counts and what OSV said
  (`advisories.json`), and a list derived from it: the direct dependencies, their footprint and the versioned purls
  (`components.json`, ADR-0037).
- **Measured, not a gate.** In the repositories that say so, a failure to build the SBOM leaves the asset out and the
  release goes ahead; control-tower then flags the gap.
- **Judgments travel inside it.** VEX `not_affected` entries go into the same file (ADR-0013), so a judgment is fixed
  per release like the rest of it. A separate, re-uploadable VEX asset was ruled out for that reason.

## Per repository

| Repository | Where | How | What it covers |
|---|---|---|---|
| finance-tools (`finance`, `education`) | its own release workflow (not read for this spec) | CycloneDX with both PyPI and npm purls, per train. ADR-0013 plans `release_sbom.py` writing VEX from `docs/quality/audit-ignore.txt`; no release carries VEX yet (no `not_affected` on 2026.12.06) | that train's artifact; 331 and 88 components on 2026.12.06. No dependency graph: `release_sbom.py` drops `bom-ref` and the graph, so it is shown by its total |
| my-svelte-app | `release-assets.yml`, step `sbom.cdx.json` in `build` | `pnpm dlx pnpm@12.26.0 sbom --sbom-format cyclonedx --lockfile-only` from a checkout of the tag; `jq` checks `bomFormat` and at least one component; handed to jan-ru/.github's shared release workflow, which attaches it (`--clobber`) | every dependency, dev ones included (svelte, kit and vite are dev dependencies whose code ships), the set `pnpm audit` counts; 488 components on 2026.12.07. Carries the dependency graph. `continue-on-error`: a failure leaves it out |
| businessglossary | `release-assets.yml`, job `sbom`, on `release: published` or by hand for a tag | `uv export --frozen --format cyclonedx1.5 --no-dev --all-extras` from the tag's `uv.lock`, nothing installed; a Python check of `bomFormat`; `gh release upload --clobber` | runtime dependencies including the `pdf` extra; the project itself is `metadata.component`; 9 components on v0.1.3. Carries the dependency graph |
| cap-tools | its own `code-quality.yml`, step `sbom.cdx.json` in `metrics`, at a tag; jan-ru/.github's shared release workflow attaches it | `pnpm dlx pnpm@12.26.0 sbom --sbom-format cyclonedx --lockfile-only`; `jq` checks `bomFormat` and at least one component; `scripts/vex.mjs` adds its accepted advisories as VEX | every dependency of the workspace, one root for all its packages; the development tools are marked and counted apart (ADR-0049). Releases up to 2026.12.30 list the production dependencies only, and the report shows their development tools as not measured. Carries the dependency graph. `continue-on-error`: a failure leaves it out |
| infra | `release-assets.yml`, job `sbom`, on `release: published` or by hand for a tag | `pnpm dlx pnpm@12.26.0 sbom --sbom-format cyclonedx --lockfile-only` from the tag's `pnpm-lock.yaml`, as my-svelte-app; `jq` checks `bomFormat`; `gh release upload --clobber`. A tag without a lockfile gets a CycloneDX file with no components | every dependency, dev ones included (the Alchemy and Effect packages that run on deploy are devDependencies) |
| control-tower | — | does not release | — |

A repository joins by attaching the asset; the first release that carries one with a stored `metrics.json` becomes
its split point.

## What the collector reads

1. **Which release.** For each latest release per artifact in `releases.json` (ADR-0007), the asset named exactly
   `sbom.cdx.json` of that same release. It is downloaded as `application/octet-stream`; GitHub's redirect to storage is
   followed without the token.
2. **Accepted** when it is JSON and `bomFormat` is `CycloneDX`. The spec version is not checked. A component that is
   not a JSON object, or `vulnerabilities` that is not a list, makes it unreadable.
3. **Used:** `components[].purl`, nested `components` included, deduplicated, with qualifiers and subpath cut;
   `components[].bom-ref` to resolve VEX `affects`; `vulnerabilities[]` entries in state `not_affected`; and, for a
   source with `development_apart`, `components[].properties` ([development tools](#development-tools)). Nothing else in
   the file is read for the advisories, and only the purls are sent on, to OSV. For `components.json`:
   `metadata.component["bom-ref"]`, `dependencies[].ref` and `dependsOn`, and each component's `group`, `name`,
   `version` and `properties` (`cdx:npm:package:development`)
   ([third-party dependencies](third-party-dependencies.md)).
4. **Counted:** `components` (every component, nested ones included) and `not_checked` (no purl, or a purl without a
   version), both stored per release in `advisories.json`.

### Development tools

The CycloneDX property `cdx:npm:package:development` = `true` marks a component as a development dependency. pnpm writes
it when nothing in production needs the package. What it decides depends on the source (ADR-0049):

- **With `development_apart = true`** in `sources.toml` (cap-tools), a marked component is a development tool. Its
  advisories are counted apart ([advisory checks](advisory-checks.md)), and `components.json` leaves it out
  ([third-party dependencies](third-party-dependencies.md)).
- **Without it**, a marked component counts as product. That is right for my-svelte-app and infra, whose development
  dependencies ship or run on a deploy. The mark then only gives the `dev` scope in `DEPENDENCIES.md`.

A version listed both with and without the mark counts as product, and so does a component whose `properties` is not a
list.

## Gaps the report shows

| Situation | Stored | Report |
|---|---|---|
| No release of the repository has ever carried an SBOM | no `advisories.json` (an old one is deleted) | the tag-time `security.vulnerabilities` from `metrics.json`, with its scanner |
| A release after the split point has a stored `metrics.json` but no SBOM | `missing_sbom` (tag, published_at, url), newest first | ⚪ under Needs attention |
| A release before the split point has none | nothing | nothing |
| The SBOM is not JSON or not CycloneDX | an `error` entry for that release; run exit 1 | ❌ under Needs attention; the other releases are still checked |
| Components without a versioned purl | `not_checked` | shown beside the component count |

## Correctness of the purls

The SBOM must name what ships. A wrong purl is fixed at its source; a right purl that OSV misjudges is handled in
the [advisory checks](advisory-checks.md), never by dropping it. my-svelte-app's `xlsx` comes from SheetJS's CDN, not
the npm registry; its purl was dropped in my-svelte-app#248 and restored in #250, because without it no later advisory
against xlsx would be seen. ADR-0014 now handles the two advisories that flagged it.

## Behaviour

Each statement cites the tests that prove it (ADR-0016). They run with no network, over `GhWithSboms` and `FakeOsv`.
The producing side is tested in each repository, not here.

- The SBOM read is the `sbom.cdx.json` asset of the latest release per artifact, and its component counts are stored
  per release in `advisories.json`.
  `scripts/test_collect.py::Advisories::test_the_latest_release_is_looked_up_and_stored_as_adr_0008_shows`
- The asset is downloaded by following GitHub's redirect without the token.
  `scripts/test_collect_io.py::Client::test_a_download_follows_the_redirect_without_the_token`
- Nested components are counted, and their purls deduplicated.
  `scripts/test_collect.py::Sbom::test_nested_components_count_and_purls_are_deduplicated`
- A component without a purl, or whose purl has no version, is counted as `not_checked`.
  `scripts/test_collect.py::Sbom::test_a_component_without_a_versioned_purl_is_not_checked_and_counted`
- An npm scope's `@` is not read as a version.
  `scripts/test_collect.py::Sbom::test_an_npm_scope_is_no_version`
- Qualifiers and subpath are cut before a purl is sent.
  `scripts/test_collect.py::Sbom::test_qualifiers_and_subpath_are_not_sent`
- A file that is not JSON or whose `bomFormat` is not `CycloneDX` is refused.
  `scripts/test_collect.py::Sbom::test_what_is_not_a_cyclonedx_sbom_is_refused`
- `vulnerabilities` that is not a list makes the SBOM unreadable.
  `scripts/test_collect.py::Advisories::test_vulnerabilities_that_are_not_a_list_make_the_sbom_unreadable`
- An unreadable SBOM is an `error` entry for its release only; the other releases are still checked.
  `scripts/test_collect.py::Advisories::test_a_malformed_sbom_is_an_error_for_its_release_and_the_others_are_still_checked`
- A release after the split point without an SBOM goes into `missing_sbom`; one before it is ignored.
  `scripts/test_collect.py::Advisories::test_a_release_without_an_sbom_after_the_first_one_is_listed_and_before_it_ignored`
- When no release carries an SBOM, no `advisories.json` is written and an old one is deleted.
  `scripts/test_collect.py::Advisories::test_without_any_sbom_no_file_is_written_and_an_old_one_goes`
- A repository's releases are listed once, for both `releases.json` and `advisories.json`.
  `scripts/test_collect.py::Advisories::test_the_releases_are_listed_once_for_both_files`
- A component marked with `cdx:npm:package:development` is a development tool for a source with `development_apart`, and
  product for any other.
  `scripts/test_collect.py::Advisories::test_development_tools_are_counted_apart_from_the_product`
  `scripts/test_collect.py::Advisories::test_without_the_setting_development_tools_count_as_product`
- A version listed both with and without the mark is not a development tool.
  `scripts/test_components.py::Tree::test_a_version_listed_with_and_without_the_mark_is_part_of_the_product`
- A component whose `properties` is not a list counts as product.
  `scripts/test_collect.py::Advisories::test_properties_that_are_no_list_count_as_product`

## Out of scope

- Generating SBOMs here, or from lockfiles at a tag.
- Checking the CycloneDX spec version, signatures or provenance of the SBOM.
- SBOMs of releases other than the latest per artifact, of branches, or of workflow artifacts (control-tower's own
  `metrics` artifact has none).
- Storing the SBOM itself on the `history` branch (a derived list is stored, ADR-0037).
