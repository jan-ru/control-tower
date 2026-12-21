# Service Continuity Policy

- **Status:** Draft, version 0.3, 2026-12-21
- **Owner:** the owner (see the [System Control Policy](system-control.md))
- **Approved:** not yet
- **ITIL 4 practice:** service continuity management ([ADR-0031](../adr/0031-itil-4-is-the-reference-for-the-practices.md))
- **Related:** [Vision](../vision.md), [System Control Policy](system-control.md),
  [Information Protection Policy](information-protection.md), [Approved third parties](third-parties.md),
  [Infrastructure not yet in code](infrastructure-not-in-code.md),
  [ADR-0029](../adr/0029-company-data-is-confidential-and-lives-in-a-store-per-company.md) (the data stores),
  procedures: [Weekly review](../procedures/weekly-review.md), [Incident](../procedures/incident.md)

## 1. Purpose

When something is lost, the system comes back within a known time, with no more data lost than this policy accepts.
The [Vision](../vision.md) asks that the system can be trusted with clients' and students' data, and the
[Information Protection Policy](information-protection.md) keeps some of that data for years (§8). Neither holds if
the only copy can be lost.

## 2. Scope

- **The system and its infrastructure**, as defined in the [System Control Policy](system-control.md) (§2).
- **The data stores**, as defined in the [Information Protection Policy](information-protection.md) (§2, §5).
- The owner's machines stay outside the scope, but losing one is a scenario this policy plans for (§6).

## 3. Principles

1. **Rebuild from code, restore only data.** Code, documentation and infrastructure are rebuilt from the
   repositories and the infrastructure code. Only data, which no code can recreate, needs a backup.
2. **Secrets are reissued, never backed up.** A lost secret is replaced at its issuer and put in its store, as the
   [incident procedure](../procedures/incident.md) does for an exposed one.
3. **A backup counts only once a restore has proved it.** An untested backup is a hope.
4. **A backup keeps the class of what it holds.** Every backup of Confidential information is encrypted, the local one
   included, and the off-site one before it leaves the machine, so its provider holds ciphertext only (ADR-0029).
5. **Three copies, on two kinds of media, one of them off-site.** The working copy, a local backup, and an encrypted
   backup off the machine.

## 4. What is protected

The longest data loss accepted (ITIL's recovery point objective) and the longest time to restore (recovery time
objective) for each kind of asset. Times count working days of the owner.

| Asset | Class | Kept in | Comes back by | Longest data loss | Longest time to restore |
|---|---|---|---|---|---|
| The repositories: code, docs, specs, decision records, and the `history` branch | Public | GitHub | Pushing any clone, or the backup, to a new home | The last push | 1 working day |
| The records: issues, pull requests and their reviews, the board | Public, or Internal in a private repository | GitHub | Read from the backup's export; not imported again | 1 day | 1 working day, read-only |
| Infrastructure in code | Public | The infrastructure code | Deploying from `main`; Alchemy's state is taken over again with `--adopt` | None | 2 working days |
| Infrastructure not yet in code | Public | The providers' dashboards | Rebuilt by hand, from its row in the [list](infrastructure-not-in-code.md) | None | Not promised: one more reason the list only shrinks |
| Secrets | Secret | The secret stores | Reissued at their issuer (principle 2) | Not applicable | 1 working day |
| `finance-data`: the companies' data | Confidential | The owner's machine | Restored from the backup | 1 day; a week when the machine and the local backup are lost together | 2 working days |
| `finance-courses`: students' data, a cache of Brightspace | Confidential | The owner's machine; the original is in the school's learning environment (Brightspace) | Downloaded again from Brightspace, not restored: the off-site backup leaves it out | None: the school holds the original | 2 working days |
| a-bos-effect's D1 database | Public: made-up data only | Cloudflare | Its migrations and seed, by deploying again | None | 1 working day |
| The applications in production | Public | Their hosts (Vercel, Cloudflare) | Deploying the last release from its tag | None | 1 working day, as the [Service Level Policy](service-level.md) sets (§5, Restored) |

A new kind of asset is added to this table before it holds data.

## 5. Backups

- **What.** The data stores, except `finance-courses`, which is downloaded again from Brightspace (§4); a copy of every repository with all its branches and history; and an export of every
  repository's issues and pull requests, which are the system's records. The loss of GitHub then takes neither the
  code nor the records with it.
- **How often.** Automatically, without the owner's action: the local backup daily, the off-site backup at least
  weekly, at the frequency set in the backup's configuration ([ADR-0034](../adr/0034-the-offsite-backups-secrets-and-frequency.md)).
- **Where.**
  - On a local disk, the second kind of media.
  - Off the machine, encrypted before it leaves, with a provider on the [approved list](third-parties.md), added
    before the first backup.
- **The key.** The off-site backup's key is a Secret. It is kept in the owner's password manager and in one copy
  offline, on paper, in a place apart from the machine; never in the backup, in a repository or in a photo. The
  scheduled backup reads it from the owner's macOS login Keychain, a secret store for that purpose
  ([Information Protection Policy](information-protection.md), §5). A lost key is a lost backup.
- **How long.** Every backup, local and off-site, is deleted within 30 days of being made: the off-site one at the
  fourth weekly backup after it, at the latest. Information deleted at the end of its
  retention period ([Information Protection Policy](information-protection.md), §8) has therefore left every backup
  within 30 days.
- **Proved once a year.** In the first weekly review of January, the latest off-site backup of each data store is
  restored into a scratch directory, with the key read from its offline copy, and compared with the live store; the
  scratch copy is then deleted. That proves the backup and the offline key together. The result is recorded in the
  review's issue. A failed restore is a fault and gets an issue.
- **Watched.** A backup that fails tells the owner at once. A check outside the owner's machine opens an issue when
  the last off-site backup is older than its frequency allows, so a machine that has stopped is noticed. The weekly
  review checks the date of the last successful backup: older than its frequency allows is a fault and gets an issue.

## 6. Scenarios

| What is lost | What happens |
|---|---|
| **The owner's machine**, broken, lost or stolen | Disk encryption protects the data stores at rest. A lost or stolen machine is still an incident to assess ([Information Protection Policy](information-protection.md), §9). On a new machine: restore `finance-data` from the backup, download `finance-courses` again from Brightspace, clone the repositories, and reissue every secret the old machine held (its tokens and sign-ins). |
| **The GitHub account, or a repository** | Push the repositories from a clone or the backup to a new home. Until the rulesets and checks run again, no change reaches the system: everything stops, and the applications keep running. |
| **A hosting provider** (Vercel, Cloudflare) | Deploy the applications to another host from their code; rebuild by hand what the [list of infrastructure not yet in code](infrastructure-not-in-code.md) names for that provider. |
| **The backup's provider** | The data stores and the local backup are intact. Choose another approved provider and take a full backup within one week. |
| **Data corrupted or deleted**, by a bug, an agent or a mistake | The owner decides to restore the last good version from the backup. The cause gets an issue, which stays open until the change that stops it from happening again is merged. |
| **The owner**, absent | Everything stops ([System Control Policy](system-control.md), §5): the applications and the scheduled backups keep running, and nothing is restored or changed. |

## 7. Roles

- **The owner** decides every restore into a data store or into production.
- **An agent** may run a restore test into a scratch directory on the owner's instruction, and never restores into a
  data store or into production.
- **The scheduled backups** run without approval each time. Their setup and every change to them are changes to the system
  ([Change](../procedures/change.md)).

## 8. Non-conformance and review

- A known shortfall, such as an asset not yet backed up, is recorded as the
  [System Control Policy](system-control.md) says (§7).
- The owner reviews this policy at least once a year, after every real restore, and whenever the scope changes.
