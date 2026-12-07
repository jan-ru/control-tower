---
status: Accepted
date: 2026-12-07
decision-makers: Jan-Ru Muller (sole maintainer)
---
# ADR-0013: Show a repository's recorded "not affected" analysis beside the advisory, from VEX in the release's SBOM

- **Accepted:** 2026-12-07, by the maintainer, in #33.
- **Component:** [`scripts/collect.py`](../../scripts/collect.py), [`scripts/report.py`](../../scripts/report.py),
  `<owner>/<repo>/advisories.json` on the `history` branch, each repository's release workflow (the step that writes
  `sbom.cdx.json`)
- **Related:** [ADR-0008](0008-current-advisories.md), which this extends; [ADR-0001](0001-observe-centrally-gate-locally.md)

## Context

ADR-0008 looks up every component of each latest release's SBOM in OSV on every run, and flags a high advisory older
than `advisory_grace_days` under **Needs attention**. It trusts OSV's version matching as it is. That rule is right,
but it means the page flags advisories the repository has already examined and judged not to apply, and it cannot tell
those from advisories nobody has looked at. On 2026-12-07 finance-tools' 🟠 under Needs attention was entirely of the
first kind (my-svelte-app's was a false purl, fixed at its source in jan-ru/my-svelte-app#248):

- **finance-tools · finance, fsspec 2026.2.0, GHSA-27vj-qcqg-25rc (high 8.8).** `nautilus-trader` 1.231.0 pins
  `fsspec==2026.2.0` and upstream declined to relax it (nautechsystems/nautilus_trader#5528). finance-tools accepted
  the advisory in jan-ru/finance-tools#1470: nothing there opens a `reference://` filesystem. The acceptance is a
  line in its `docs/quality/audit-ignore.txt`, which its own `pip-audit` gate reads.
- **finance-tools · finance, uuid 8.3.2, GHSA-w5hq-g745-h8pq (high 7.5).** It arrives through `exceljs` 4.4.0, the
  latest release, which calls only `v4()` without a buffer; the bug is in `v3`, `v5` and `v6` with one. The browser
  apps run the copy bundled inside `exceljs`'s own build, so an override would change the SBOM and not the code.
  Examined, but not yet recorded anywhere.
- **finance-tools · finance, diskcache 5.6.3, PYSEC-2026-2447 (unscored).** Accepted in finance-tools #1397, also in
  `audit-ignore.txt`.

A flag that is always explained by a decision already on record teaches the reader to skip the section, and an
advisory nobody has looked at then hides among them. The judgment belongs to the repository (ADR-0001: gates and
decisions stay local); what is missing is a way for the page to see it.

[CycloneDX](https://cyclonedx.org/capabilities/vex/) has a standard place for it: VEX, a `vulnerabilities[]` array in
the same BOM, in which each entry names an advisory, the components it `affects` (by `bom-ref`) and an `analysis` with
a `state` (`not_affected`, `exploitable`, `in_triage`, ...), a `justification` from a fixed list
(`code_not_reachable`, `requires_configuration`, `protected_at_runtime`, ...) and a free-text `detail`.

## Decision

A repository records its analysis in the release's own SBOM; the collector shows it and stops flagging what it covers.

1. **Where the analysis lives.** In `sbom.cdx.json` itself, as CycloneDX VEX: entries of `vulnerabilities[]`, each with
   an `id` (any of the advisory's ids: GHSA, CVE, PYSEC), `affects[].ref` naming the component's `bom-ref`, and an
   `analysis`. A release's analysis is part of the release, as immutable as its tag. How a repository arrives at it is
   its own: finance-tools would generate it from `audit-ignore.txt`.
2. **What the collector honours.** An entry applies to an advisory found against a component when its `id` equals the
   advisory's id or one of its OSV aliases, and its `affects` names that component. Only `analysis.state` equal to
   `not_affected` changes anything, and only when it has a `justification` from CycloneDX's list and a non-empty
   `detail`. An entry that names no found advisory, or lacks either field, is ignored and counted as `ignored_analyses`
   for that release, so a typo is visible rather than silent.
3. **Stored in `advisories.json`.** The advisory keeps its place in `advisories[]` with an added
   `"analysis": {"state": "not_affected", "justification": "...", "detail": "..."}`; `counts` gain `not_affected`, the
   number of advisories it covers, and the severity counts no longer include them.
4. **The page:**
   - The Overview's Advisories cell counts only the advisories not covered, and adds "N not affected" beside them.
   - The repository's section lists every advisory as today, with a column giving the justification and the detail,
     where the repository names its issue.
   - **Needs attention** no longer raises a 🔴 or 🟠 for an advisory a `not_affected` analysis covers. It raises a
     ⚪ for each release with `ignored_analyses`.
5. **Nothing else changes.** OSV is still asked about every component, the severity is still computed from CVSS
   (ADR-0008), and an advisory with no analysis is flagged exactly as before. Schema v1 of `metrics.json` is untouched.

## Alternatives ruled out

- **A list of accepted advisories in this repository** (`sources.toml`). Simpler to build, but the decision would be
  made here, away from the code it is about, and outlive the release it was made for. It splits ADR-0001's rule that
  each repository judges its own code.
- **A separate `vex.cdx.json` asset.** It could be re-uploaded after the tag, so an analysis could change without a
  release. That is the reason against it: what the page says about a release would then no longer be fixed by the
  release. A changed judgment comes with the next release.
- **Removing the component's purl, as my-svelte-app did for `xlsx`** (jan-ru/my-svelte-app#248). Right when the purl
  is false (that version is not on npm); wrong here, where the purl is true and only the judgment differs. Dropping it
  would also stop every future advisory against the component from being seen.
- **Overriding the dependency.** For `fsspec`, the override breaks finance-tools' environment check (`uv pip check`
  ignores uv's overrides) and runs nautilus on a version its maintainers call unvalidated; for `uuid` it changes the
  SBOM and not the shipped code. Where a real fix exists, it is still the better answer, and this ADR does not stand in
  its way.

## Consequences

- **An analysis is trusted as written.** The collector checks its shape, not its truth; a repository can silence a
  real advisory by declaring it `not_affected`. The detail and its issue are on the page for anyone to read, and the
  advisory stays listed, so the claim is visible.
- **It is fixed per release.** An analysis cannot expire on its own; the next release either repeats it or drops it.
  A repository that stops releasing keeps its analyses, as it keeps its other figures.
- **finance-tools first**, with `release_sbom.py` writing VEX from `audit-ignore.txt` (and a line added there for
  `uuid`). cap-tools and my-svelte-app need nothing until they have an analysis to record.
- **Known limit:** whether the named issue is still open is not checked; the collector's token has no Issues
  permission (ADR-0002). The repository's own checks keep that honest.
