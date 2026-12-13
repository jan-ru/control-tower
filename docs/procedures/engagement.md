# Procedure: engagement (a client or a course)

- **Status:** Draft, version 0.3, 2026-12-12
- **ITIL 4 practice:** information security management and service level management ([ADR-0031](../adr/0031-itil-4-is-the-reference-for-the-practices.md))
- **Carries out:** [Information Protection Policy](../policies/information-protection.md), §3 (GDPR and contracts), §4,
  §5, §6, §7 and §8; [ADR-0029](../adr/0029-company-data-is-confidential-and-lives-in-a-store-per-company.md) (the data
  stores); [Service Level Policy](../policies/service-level.md), §3 and §6
- **Related:** [Incident](incident.md), [Weekly review](weekly-review.md), [Change](change.md) §8 (adding a third
  party)

An engagement is a period in which the system holds someone else's information: a client's, or a course's students'.
Both run the same course, from the terms at the start to the deletion at the end. The owner's own companies, the demo
company included, are not engagements: their data is kept ten years (Information Protection Policy, §8).

| | Client engagement | Course |
|---|---|---|
| **Whose data** | The client's: its company data, and any personal data in it | The students': names, e-mail addresses, submissions, results and feedback |
| **Who decides about it** (the GDPR controller) | The client. The owner processes it on the client's behalf | The school. The owner processes it as its teacher, or on its assignment |
| **What sets the terms** | The contract with the client, and a processing agreement when personal data is processed | The school's terms for its teachers, or the assignment contract |
| **Where it lives** | `finance-data/<client>/` | `finance-courses/<course>/` |
| **When it ends** | The end of the engagement, as the contract or the last invoice says | The end of the course: the final results are published |
| **When it is deleted** | Three months after the end | Three months after the end |

## The record

Each engagement's directory holds an `engagement.toml`. It is Confidential, as everything in the directory, and is
the one place its dates are kept:

```toml
kind = "client"                     # client | course
started = 2026-09-01
ended = 2027-01-31                  # left out while the engagement runs
delete_after = 2027-04-30           # ended plus three months
terms = "contract, signed 2026-08-20"
processing_agreement = "signed 2026-08-20"   # or: "not needed: no personal data"
sub_processors = ["Hetzner (off-site backup)", "Anthropic (AI agents)"]   # those the terms allow
access = ["the people given access, and where: an allow-list, a shared folder"]
```

When a directory is deleted, one line in the data store's `deletions.toml` records it: the directory's name, its
kind, its end and the day it was deleted. That file is the owner's own record and is kept as the owner's own
companies' data is.

## 1. Start

Nothing of the engagement's data arrives before these steps are done.

1. **Classify** what will arrive, and say whether it holds personal data
   ([Information Protection Policy](../policies/information-protection.md), §4).
2. **Terms.**
   - A client: the contract is signed. If its data holds personal data, a processing agreement is signed too (GDPR
     art. 28).
   - A course: the school's terms are known, and they allow the tools the course uses.
   - **Service levels.** The terms promise no more than the
     [Service Level Policy](../policies/service-level.md)'s targets (§3, principle 2). Agreed dates for deliverables
     or feedback are kept with the engagement's own records.
   - **Sub-processors.** When the owner processes the data on the controller's behalf, every outside party the data
     will reach is a sub-processor, and the terms must allow it (GDPR art. 28(2)): by name, or by a general
     authorisation under which the controller is told of each new one and may object. Record them in
     `sub_processors`. When the owner teaches as the school's employee, the owner acts as the school and the school's
     terms on tools apply instead.
3. **Third parties.** Every outside party the data will reach is on the
   [approved list](../policies/third-parties.md) for Confidential information, and in `sub_processors` where step 2
   asks for it. A party that is not on the list is added first ([Change](change.md), §8), or not used.
4. **Directory.** Create the engagement's directory in its data store, with its `engagement.toml`.
5. **Access.** Give access to the named people only, and record who and where in `access`.

## 2. While it runs

- **A new kind of information** is classified when it first arrives. If the terms do not cover it, it is not used
  until the owner has settled that with the client or the school.
- **A request from a person** to see, correct or erase their data goes to the controller, the client or the school,
  within five working days, and the owner helps it answer. The controller has one month to answer (GDPR art. 12).
- **An incident** that touches the engagement's data follows the [incident procedure](incident.md), and the owner
  also tells the controller without undue delay (GDPR art. 33(2)).
- **A new sub-processor** (a party added to the approved list, or a new use of one) reaches the engagement's data
  only once the terms allow it: under a general authorisation, after the controller was told and did not object
  within the time the terms give. Then it is added to `sub_processors`.
- **A change of people** (someone joins or leaves) changes their access the same day, and the `access` line with it.

## 3. End

1. **Dates.** Set `ended` and `delete_after` (the end plus three months) in `engagement.toml`.
2. **Return.** Hand back what the terms say must be returned, in the agreed form.
3. **Access.** Remove every person's access on the day of the end, and empty the `access` line.
4. **Feedback.** Ask the client or the school how the service was ([Service Level Policy](../policies/service-level.md),
   §6), and keep the answer with the engagement's own records.

## 4. Delete

On or after `delete_after`:

1. Delete the engagement's directory from its data store.
2. Ask every third party that holds a copy to delete it, where it keeps one.
3. Record the deletion in `deletions.toml`. The backups lose their copies within 30 days
   ([Service Continuity Policy](../policies/service-continuity.md), §5).
4. Confirm the deletion to the client or the school, where the terms ask for it.

The [weekly review](weekly-review.md) finds the engagements whose `delete_after` has passed. Its issue is Public, so
it records only how many were deleted, never whose.
