---
status: Accepted
date: 2026-12-24
decision-makers: Jan-Ru Muller (sole maintainer)
---
# ADR-0046: Every repository's README follows one standard, reported centrally

- **Proposed:** 2026-12-24, with #203
- **Accepted:** 2026-12-24, by the owner's merge of #206.
- **Component:** `docs/policies/readme.md`, github-config's `Readme.ts` and `check-live`
- **Related:** [ADR-0001](0001-observe-centrally-gate-locally.md) (observe centrally, gate locally),
  [ADR-0012](0012-github-config-as-code.md) (`check-live`),
  [ADR-0045](0045-every-agents-md-carries-the-shared-rules.md) (reported the same way)

## Context

The repositories' READMEs differ in title, sections and badges. Some have no badge and some have four or five, among them
versions and counts typed by hand. The only rule was that a README states the repository's mission.

The change procedure (§7) and the System Control Policy (§4, principle 3) say that each repository enforces a shared
standard in its own checks. For a README that means the same check and its own baseline in every repository, for a
document whose drift does no immediate harm.

## Decision

1. **One standard, `docs/policies/readme.md`,** covers the root README of every managed repository: the title, three
   badges at most, the mission, and four section names in a fixed order, of which `Contents` and `Documentation` are
   always required.
2. **control-tower reports it; no repository gates on it.** `check-live` reads each README and lists what falls short.
   This departs from both rules on purpose, for this standard only. `AGENTS.md` is already reported this way
   (ADR-0045).
3. **The baseline is in `Repos.ts`** (`readmeShortfalls`), per repository, and only shrinks. `check-live` reports an
   accepted shortfall that no longer holds.
4. **There is no sweep.** An existing README conforms when it is next changed for another reason.

## Consequences

- Good: a reader finds the same things in the same place, and drift is seen without a check in every repository.
- Bad: a drifted README is noticed only when someone runs `check-live`, not in the pull request that causes it.
- Bad: bringing a README up to standard takes a second, small pull request here to remove its accepted shortfalls.
- Bad: the accepted shortfalls show only in `check-live`. The report's count of accepted non-conformances (System Control
  Policy, §7) does not include them.
- A private repository's release badge shows whether the release run passed, not the version: shields.io cannot read it.

## Alternatives considered

- **A written rule without a check.** Nothing would notice drift, which is how the differences arose.
- **A check in each repository's CI.** It costs a pull request and a baseline in every repository. It can still be added:
  the check is a pure function.
- **Free section names.** Only the title and the badges could then be checked.
