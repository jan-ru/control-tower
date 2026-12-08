# SBOM ingestion: how each release's SBOM reaches control-tower

- **Date:** 2026-12-08
- **Status:** implemented for finance-tools (both trains), my-svelte-app and businessglossary; cap-tools has no
  release with an SBOM yet (no `advisories.json` after the 2026-12-08 run)
- **Decision records:** [ADR-0008](../adr/0008-current-advisories.md) (an SBOM per release),
  [ADR-0013](../adr/0013-recorded-not-affected-analyses.md) (VEX inside it), ADR-0001 of jan-ru/.github (releases
  from tags)
- **Code:** `sbom_asset`, `sbom_purls`, `sbom_analyses` and `advisories_status` in
  [`scripts/collect.py`](../../scripts/collect.py); each repository's release workflow (below)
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
- **Not stored here.** The release asset is the copy; `history/` keeps only the component counts and what OSV said.
- **Measured, not a gate.** In the repositories that say so, a failure to build the SBOM leaves the asset out and the
  release goes ahead; control-tower then flags the gap.
- **Judgments travel inside it.** VEX `not_affected` entries go into the same file (ADR-0013), so a judgment is fixed
  per release like the rest of it. A separate, re-uploadable VEX asset was ruled out for that reason.

## Per repository

| Repository | Where | How | What it covers |
|---|---|---|---|
| finance-tools (`finance`, `education`) | its own release workflow (not read for this spec) | CycloneDX with both PyPI and npm purls, per train. ADR-0013 plans `release_sbom.py` writing VEX from `docs/quality/audit-ignore.txt`; no release carries VEX yet (no `not_affected` on 2026.12.06) | that train's artifact; 331 and 88 components on 2026.12.06 |
| my-svelte-app | `release-assets.yml`, step `sbom.cdx.json` in `build` | `pnpm dlx pnpm@12.26.0 sbom --sbom-format cyclonedx --lockfile-only` from a checkout of the tag; `jq` checks `bomFormat` and at least one component; handed to jan-ru/.github's shared release workflow, which attaches it (`--clobber`) | every dependency, dev ones included (svelte, kit and vite are dev dependencies whose code ships), the set `pnpm audit` counts; 488 components on 2026.12.07. `continue-on-error`: a failure leaves it out |
| businessglossary | `release-assets.yml`, job `sbom`, on `release: published` or by hand for a tag | `uv export --frozen --format cyclonedx1.5 --no-dev --all-extras` from the tag's `uv.lock`, nothing installed; a Python check of `bomFormat`; `gh release upload --clobber` | runtime dependencies including the `pdf` extra; the project itself is `metadata.component`; 9 components on v0.1.3 |
| cap-tools | jan-ru/.github's shared release workflow (ADR-0008: "follows") | not yet in a release | — |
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
   `components[].bom-ref` to resolve VEX `affects`; and `vulnerabilities[]` entries in state `not_affected`. Nothing
   else in the file is read, and only the purls are sent on, to OSV.
4. **Counted:** `components` (every component, nested ones included) and `not_checked` (no purl, or a purl without a
   version), both stored per release in `advisories.json`.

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

## Tests (no network)

`scripts/test_collect.py`:

- `Sbom`: nested components counted and purls deduplicated; components without a versioned purl counted as
  `not_checked`; an npm scope's `@` is no version; qualifiers and subpath not sent; what is not CycloneDX refused;
- `Advisories` (with `GhWithSboms`): the SBOM is read from the latest release per artifact; a malformed SBOM is an
  error for its release only; `missing_sbom` after the split point and nothing before it; no SBOM anywhere means no
  file and an old one deleted; releases are listed once for both `releases.json` and `advisories.json`;
  `vulnerabilities` that is not a list makes the SBOM unreadable.

The producing side is tested in each repository, not here.

## Out of scope

- Generating SBOMs here, or from lockfiles at a tag.
- Checking the CycloneDX spec version, signatures or provenance of the SBOM.
- SBOMs of releases other than the latest per artifact, of branches, or of workflow artifacts (control-tower's own
  `metrics` artifact has none).
- Storing the SBOM on the `history` branch.
