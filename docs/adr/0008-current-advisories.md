---
status: Superseded by ADR-0037
date: 2026-11-23
decision-makers: Jan-Ru Muller (sole maintainer)
---
# ADR-0008: Keep each release's advisories current: the collector looks up the release's SBOM in OSV on every run

- **Accepted:** 2026-11-23, in #17.
- **Superseded by:** [ADR-0037](0037-direct-dependencies-from-the-sboms-graph.md) on 2026-12-15: a list derived from the SBOM (its direct dependencies, their footprint and its versioned purls) is now stored; the SBOM itself still is not, and the rest of this decision stands.
- **Component:** [`scripts/collect.py`](../../scripts/collect.py), [`scripts/report.py`](../../scripts/report.py),
  [`sources.toml`](../../sources.toml), `<owner>/<repo>/advisories.json` on the `history` branch, each repository's
  release workflow

## Context

Every figure in a `metrics.json` describes its commit and stays true of it: coverage, tests and gates at a tag do not
change afterwards (ADR-0003). Advisories are the exception. `security.vulnerabilities` counts the advisories that the
repository's scanner knew of **when it measured**. An advisory published a day later applies to the same release just
as much, but nothing records it until the repository measures again, and a release is never measured again. So the
page understates the risk of every release that is older than the newest advisory against its dependencies, and it
does so silently.

Two more problems sit in the same field:

- **The counts are not comparable.** cap-tools and my-svelte-app count with npm-audit, the Python repositories with
  nothing yet. The page has to say that advisory counts are comparable only between files from the same scanner.
- **Severity is the scanner's own word.** npm-audit has `moderate` where others have `medium`, and some advisories in
  some databases carry no severity at all.

[OSV](https://osv.dev) is one open database over PyPI, npm and the other ecosystems, fed by the GitHub advisory
database, PyPA's and others. Its API answers, for a package at a version, which advisories affect it
(`/v1/querybatch`), and gives each advisory's details, including CVSS vectors (`/v1/vulns/{id}`). It needs no
account. [CycloneDX](https://cyclonedx.org) is a standard format for a bill of materials (SBOM): the list of every
component an artifact contains, each with a [package URL](https://github.com/package-url/purl-spec) (`purl`) such as
`pkg:pypi/polars@1.35.2`. `cyclonedx-py` writes one for a uv project and `@cyclonedx/cyclonedx-npm` for an npm one.

Which components a release contains **is** a fact about its commit. Which advisories affect them is not. The first
belongs to the repository, at the tag (ADR-0001); the second can only be kept current from outside.

## Decision

The repository records what a release contains; the collector looks up, on every run, what affects it.

1. **An SBOM per release.** Each repository's release workflow writes a CycloneDX JSON SBOM (spec 1.5 or later) of the
   artifact it releases and attaches it to the release as the asset `sbom.cdx.json`, next to `metrics.json`. A
   repository that releases several artifacts (finance-tools' two trains) writes one per release, for that release's
   artifact.
2. **The collector reads the latest release's SBOM per artifact**, for the releases that ADR-0007 already finds.
   - It is read from the release whose `metrics.json` names that artifact, so the two cannot disagree.
   - It is accepted when it is JSON with `bomFormat` equal to `CycloneDX`. Only `components[].purl` is used, nested
     components included, deduplicated. A component without a `purl`, or with one that has no version, is counted as
     `not_checked` and shown, never silently dropped.
   - **It is not stored.** Only the purls go into the query and the count of components into `advisories.json`.
3. **The lookup, on every run.** The collector sends every purl in one or more `querybatch` calls, then fetches each
   advisory it has not already fetched in this run. A `withdrawn` advisory is ignored.
4. **Severity from CVSS, computed.** An advisory's severity is the highest CVSS v3.x base score among its `severity`
   entries, computed from the vector with the formula in the FIRST specification, and mapped to the standard bands:
   - **critical** ≥ 9.0, **high** ≥ 7.0, **medium** ≥ 4.0, **low** > 0;
   - an advisory with no CVSS v3.x vector is **`unscored`**, counted and shown as such, never guessed from a word or
     from another database's label.
   - CVSS v4 vectors are not scored by this ADR: v4's base score comes from a lookup table, not a formula, and an
     advisory with only a v4 vector is `unscored` until a later ADR adds it. The page says how many these are.
5. **Stored per repository** in `history/<owner>/<repo>/advisories.json`, rewritten every run:

   ```json
   {"repo": "jan-ru/finance-tools", "checked_at": "<UTC ISO, the run's time>", "source": "osv",
    "releases": [{"artifact": "finance", "tag": "2026.11.22", "components": 194, "not_checked": 0,
                  "counts": {"critical": 0, "high": 1, "medium": 3, "low": 0, "unscored": 2},
                  "advisories": [{"id": "GHSA-…", "aliases": ["CVE-…"], "purl": "pkg:pypi/…@…",
                                  "severity": "high", "score": 7.5, "published": "2026-11-20T…Z"}]}]}
   ```

   `artifact` is left out for the repository as a whole, as in `releases.json`. The file sits beside
   `releases.json` and, like it, is not read as a measurement by `write_latest` or the trends.
6. **The page** (ADR-0006):
   - The Overview's Advisories cell shows the collector's current count for the latest release, labelled `osv`. A
     row with no SBOM shows `security.vulnerabilities` from its `metrics.json`, with its scanner, as today.
   - The repository's section lists the advisories by severity, with id, package and age, and shows the tag-time
     count from `metrics.json` beside it, as history.
   - **Needs attention** gains:
     - 🔴 a critical advisory against a latest release;
     - 🟠 a high advisory published more than `advisory_grace_days` ago, a setting in `sources.toml` (default 14).
       The age is counted from the advisory's `published` date in OSV, not from when the collector first saw it,
       so a release cut with a known high advisory is not given a fresh grace period;
     - ⚪ a release without `sbom.cdx.json` after the repository's first release that carried one, by the same split
       point rule as a missing `metrics.json` (ADR-0007).
7. **What is sent to OSV:** each component's purl, which is its ecosystem, name and version, and nothing else: no
   repository name, no code, no other SBOM field. This is the same information `osv-scanner`, `pip-audit` and
   `npm audit` already send to their databases from the private repositories.
8. **Failures.** If OSV cannot be reached or answers with an error, the run records it in its errors (exit 1, as a
   fetch error does), keeps the previous `advisories.json`, and the page shows the row as "checked N days ago", as
   it does for release status. A malformed SBOM is an error for that release, naming it; the other releases are
   still checked.

`security.vulnerabilities` in `metrics.json` is unchanged. Schema v1 needs no change.

## Alternatives ruled out

- **Each repository rescans its releases on a schedule.** It keeps the rule that repositories measure (ADR-0001), but
  needs a scheduled workflow and a re-upload of an asset per repository and release, and the count is still frozen
  between runs. It also cannot work for a repository that has stopped releasing, which is exactly the one most at
  risk.
- **GitHub's Dependabot alerts API.** It is current and needs no SBOM, but it describes the default branch, not a
  release, and reading it needs the "Dependabot alerts: read" permission on every repository, which ADR-0002's read-only token
  does not have.
- **`osv-scanner` in the collector over each repository's lockfiles at the tag.** It would need no SBOM asset, but the
  collector would have to check out every repository at every tag, and would decide for each repository which lockfile
  describes which artifact. The SBOM leaves that decision with the repository, which knows it.
- **Trusting a severity word** (`database_specific.severity`, npm's `moderate`). It is not defined the same way
  between databases, which is the comparability problem this ADR removes.
- **Storing the SBOM on the `history` branch.** It would let a later run recheck without the release, but the release
  asset already is that copy, and the branch would grow by a file of hundreds of components per release.

## Consequences

- **This widens ADR-0006.** The collector now computes a figure, an advisory count, rather than only validating and
  storing what a repository published. The page still fetches nothing; the computation happens in the collector, and
  its inputs (the SBOM) and its result (`advisories.json`) are both on record.
- **The collector reaches a second service**, `api.osv.dev`, besides GitHub. A run takes as many calls as there are
  distinct advisories found, plus one batch per 1,000 purls.
- **Advisory counts become comparable** between rows that publish an SBOM, and the page's footnote applies only to
  rows that still show a tag-time count.
- **finance-tools first.** Its release workflow gains the SBOM step (step 2 of #13); the shared release workflow of
  ADR-0001 in `jan-ru/.github` follows, so cap-tools and my-svelte-app gain it from their next release.
- **Known limits:**
  - only the latest release per artifact is checked; an older release that is still in use is not;
  - an advisory with only a CVSS v4 vector, or none, is `unscored`, so a real critical can sit in that count;
  - OSV's version matching is trusted as it is: a component whose ecosystem OSV does not know is reported by OSV as
    unaffected.

## Amended, 2026-12-30: development tools are counted apart ([ADR-0049](0049-development-tools-apart.md))

Point 1: an SBOM may also list the development tools that are not part of the artifact, each marked as a development
dependency. Point 6: for a source with `development_apart = true`, the page shows the advisories against those tools
beside the product's count and in a list of their own, and flags only a critical one. The file of point 5 gains a field
`development` for them, and its `counts` are the product's. The rest of this ADR is unchanged.
