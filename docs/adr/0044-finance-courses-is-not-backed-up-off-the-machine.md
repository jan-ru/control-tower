---
status: Proposed
date: 2026-12-21
decision-makers: Jan-Ru Muller (sole maintainer)
---
# ADR-0044: `finance-courses` is a cache of Brightspace and is not backed up off the machine

- **Proposed:** 2026-12-21, in control-tower#199.
- **Component:** the [Information Protection Policy](../policies/information-protection.md) (§4, Data stores)
- **Related:** [ADR-0029](0029-company-data-is-confidential-and-lives-in-a-store-per-company.md) (the data stores),
  [ADR-0032](0032-information-protection-policy-approved.md) (version 1.0),
  [ADR-0034](0034-the-offsite-backups-secrets-and-frequency.md) (the off-site backup),
  [ADR-0036](0036-history-kept-at-least-a-year.md) (version 1.2), control-tower#119 and its pull request #196

## Context

The Information Protection Policy (Approved, version 1.2), §4, says a data store "is encrypted on disk and backed up
off the machine, encrypted before it leaves". It names two data stores: `finance-data` and `finance-courses`.

`finance-courses` holds students' data that the school's learning environment (Brightspace) already holds. It is a
local cache. A lost copy is downloaded again, not restored, so the data has no loss to guard against, and the
off-site backup leaves it out (finance-tools#2120). The Service Continuity Policy says so since version 0.3
(control-tower#196), and Brightspace is on the approved third parties since version 0.7.

The two policies now disagree. The Information Protection Policy still promises an off-site backup of
`finance-courses`, which the system does not make. An approved policy changes only by an ADR.

The data does not become less sensitive. It sits on the owner's machine and stays Confidential.

## Decision

1. **A data store is encrypted on disk.** Unchanged.
2. **A data store is backed up off the machine, encrypted before it leaves, unless it is a cache of data that a third
   party holds.** `finance-courses` is the only such store. It is downloaded again from its source (Service
   Continuity Policy, §4), so it is not backed up off the machine.
3. **`finance-courses` stays Confidential.** The class does not depend on whether a copy is backed up.
4. The Information Protection Policy goes to **version 1.3**, and its "Approved" line names this ADR.

A new cache of a third party's data takes the exception only by being named in the Service Continuity Policy's §4
table, before it holds data, as that policy already requires for any new kind of asset.

## Consequences

- Good: the two policies agree, and the Information Protection Policy states what the backup does.
- Good: the off-site backup holds no copy of the students' data, which is one less place for it to leak from.
- Bad: if the school removes a course from Brightspace, the copy on the owner's machine is the only one left, and
  no backup holds it. The school decides about that data ([Engagement](../procedures/engagement.md)); the owner should
  confirm that this risk is acceptable.
- Bad: the exception is one more thing the policy must name correctly. The wording ties it to a named table row,
  not to a judgement made at backup time.

## Alternatives considered

- **Back `finance-courses` up anyway, and change the continuity policy back.** Keeps the Information Protection
  Policy as it is. It copies students' data to a second place for no recovery benefit, and #196 is already merged.
- **Define a "cache" as a third kind of store.** Clearer in principle, but with one cache it adds a term for a single
  case. It can be introduced when a second cache exists.
