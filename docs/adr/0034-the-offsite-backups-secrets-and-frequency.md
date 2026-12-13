---
status: Accepted
date: 2026-12-13
decision-makers: Jan-Ru Muller (sole maintainer)
---
# ADR-0034: The off-site backup reads its secrets from the owner's macOS login Keychain, and runs weekly or daily as its config sets

- **Proposed:** 2026-12-13, while designing the off-site backup (finance-tools#2120).
- **Accepted:** 2026-12-13, by the owner.
- **Component:** the [Information Protection Policy](../policies/information-protection.md) (§5), the
  [Service Continuity Policy](../policies/service-continuity.md) (§4, §5) and the
  [weekly review](../procedures/weekly-review.md)
- **Related:** [ADR-0029](0029-company-data-is-confidential-and-lives-in-a-store-per-company.md) (the data stores),
  [ADR-0032](0032-information-protection-policy-approved.md) (version 1.0), control-tower#120,
  finance-tools#2120 and its decision record (finance-tools ADR-135)

## Context

The Service Continuity Policy asks for an encrypted off-site backup of the data stores, daily, without the owner's
action, with at most a day's loss. The backup chosen runs restic from the owner's Mac to a Hetzner Storage Box
(control-tower#103), started by a scheduled job.

Two things in the policies stand in its way:

- **A scheduled job needs its secrets on the machine.** The job needs the restic repository key and the SSH key's
  passphrase while nobody is present. The Information Protection Policy names the only secret stores (§5): the
  hosting provider's environment variables, GitHub's repository secrets and the infrastructure code's remote state.
  None of them is on the owner's machine. Bitwarden would need its own access token stored on the machine, which
  moves the question without answering it. Running the backup in GitHub Actions would need the data in GitHub, or a
  runner on the machine that holds every client's data.
- **A daily off-site upload is more than the owner wants to start with.** The owner asked for a frequency that can
  be changed, starting low. Monthly was weighed and dropped: restic's 30-day retention counts back from the newest
  snapshot, so with monthly backups deleted information could stay in the off-site backup for about two months,
  against the Information Protection Policy's promise that backups of deleted information go within 30 days (§8).

## Decision

1. **The owner's macOS login Keychain becomes a secret store, only for the secrets a scheduled job on the owner's
   machine needs.** The Information Protection Policy goes to version 1.1 with that line in §5. The job reads the
   restic key through restic's password command, so the key is never in a file, an environment variable or a log.
   The Service Continuity Policy's "The key" (§5) names the Keychain as the job's working copy, beside the password
   manager and the paper copy.
2. **The off-site backup runs weekly or daily, as the backup's config sets, starting weekly.** A calendar week (ISO)
   or day: the backup is due when the current one has none yet. Changing the frequency is a one-line change in a
   pull request. The local backup stays daily.
3. **The off-site retention keeps the 30-day promise at a weekly frequency.** restic keeps 27 days back from the
   newest snapshot, so with weekly backups a snapshot goes at the fourth backup after it, within 28 days. Deleted
   information has then left every backup within 30 days (Information Protection Policy §8).
4. **The owner accepts up to a week's loss of `finance-data` when the machine and the local backup are lost
   together.** While the local backup survives, the longest loss stays one day. The Service Continuity Policy goes
   to version 0.2 with this in §4.
5. **A backup is watched against its frequency.** A check outside the owner's machine opens an issue when the last
   off-site backup is older than its frequency allows (9 days for weekly, 26 hours for daily), so a machine that has
   stopped is noticed. The weekly review reads that check instead of looking for "more than a day old".

## Consequences

- Good: the backup runs without the owner and without a secret in a file, a repository or a third party.
- Good: the 30-day promise on deleted information holds for both backups.
- Bad: a third copy of the restic key exists, on the machine it protects. Someone who controls the signed-in Mac can
  read it, but they can read the data stores themselves too.
- Bad: a week's data can be lost if the machine and the local backup are lost together (a fire, or a theft of both).
- Bad: the check outside the machine trusts the machine's report of each success. Whether the stored data is really
  there is proved by restic's read-back after every backup and by the yearly restore test.
