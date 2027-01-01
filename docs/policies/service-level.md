# Service Level Policy

- **Status:** Draft, version 0.2, 2027-01-01
- **Owner:** the owner (see the [System Control Policy](system-control.md))
- **Approved:** not yet
- **ITIL 4 practice:** service level management and service catalogue management
  ([ADR-0031](../adr/0031-itil-4-is-the-reference-for-the-practices.md),
  [ADR-0033](../adr/0033-a-service-level-policy-with-a-catalogue-of-three-services.md))
- **Related:** [Vision](../vision.md), [System Control Policy](system-control.md),
  [Service Continuity Policy](service-continuity.md), procedures: [Weekly review](../procedures/weekly-review.md),
  [Incident](../procedures/incident.md), [Engagement](../procedures/engagement.md)

## 1. Purpose

The people the system serves know what they can count on, and the owner can show that it was delivered. The
[Vision](../vision.md) names three services: demonstration, education and operations. This policy lists them, sets
their targets, and says how the targets are measured.

## 2. Scope

- **The three services** of the catalogue (§4), and the parts of the system they run on.
- **Their users:** prospective clients, clients, and the students of a course, through their school.
- The owner's own companies use the system too. Their work follows the same targets, but no one outside is promised
  anything for it.

## 3. Principles

1. **Promise only what one owner can keep.** Service hours are the owner's working days. There is no on-call. When the
   owner is away for more than a working day, the users of Education and Operations are told beforehand, with the
   day of return. The applications keep running, but a failure waits for the owner
   ([System Control Policy](system-control.md), §5).
2. **A contract never promises more than this policy.** A client's contract or a school's terms may promise the same
   targets or less. A higher target is set in this policy first.
3. **A target counts only if it is measured.** Each target names what measures it. A target that is not yet measured
   is a known shortfall (§6).
4. **Only the owner promises.** An agent never promises a client, a school or a student a service level or a date.

## 4. The service catalogue

| Service | For whom | What it is | Runs on |
|---|---|---|---|
| **Demonstration** | Prospective clients | The demo company, run by agents on the system itself | my-svelte-app's public pages; a-bos-effect (paused since 2027-01-01) |
| **Education** | Students, through their school | Learning the financial and governance functions with the system: course material, feedback and results | finance-tools' education tools; `finance-courses`; the documentation sites |
| **Operations** | Clients | Support in running these functions in the client's own company | finance-tools; `finance-data`; my-svelte-app's `/financials` pages |

A new service, or a new part a service runs on, is added to this table before it is offered.

A part marked *paused* is not shown or offered to the service's users, and the targets (§5) do not apply to it. Only
the owner removes the mark, in this table.

## 5. Targets

Working days are the owner's.

| Target | Applies to | Measured by |
|---|---|---|
| **Available.** A web application passes its daily check on every day of a calendar month but two at most. | The web applications of all three services | The production probe, collected into the weekly view (control-tower#91) |
| **Restored.** A web application that fails works again within 1 working day. Not promised when the cause is infrastructure not yet in code ([Service Continuity Policy](service-continuity.md), §4). | The web applications of all three services | The probe, and the incident's issue |
| **Answered.** A question from a client or a student is answered within 2 working days. The answer may be that it will take longer, and until when. | Education, Operations | The weekly review |
| **Acknowledged.** An incident that affects a client's work is told to the client on the same working day. | Operations | The incident's issue, which records when the client was told, without naming the client |
| **On time.** Deliverables and course feedback arrive on the dates the engagement agrees. This policy sets no dates of its own. | Education, Operations | The engagement's dates, in the weekly review |

The [Service Continuity Policy](service-continuity.md) sets how much data may be lost and how long a restore from a
backup may take (§4). The targets here are for the service as its users see it.

## 6. Measuring and reporting

- **Weekly.** The [weekly review](../procedures/weekly-review.md) counts the week's misses of each target. Its record
  is Public, so it names no client, school or student.
- **Yearly.** In the first weekly review of January, the owner reviews the year: each target's misses, and whether the
  catalogue and the targets still fit.
- **Per engagement.** At the end of an engagement, the client or the school is asked how the service was
  ([Engagement](../procedures/engagement.md), §3).
- **Known shortfalls.** Until the weekly view shows availability (control-tower#91), only my-svelte-app is checked
  daily, by its own probe. The other web applications are a known shortfall, recorded as the
  [System Control Policy](system-control.md) says (§7).
- **Answered** has no record yet: the weekly review counts the misses from the owner's mailbox and the school's
  learning environment. Until a record exists, that count is the owner's own.

## 7. Missed targets

- Every miss is counted in the weekly review's record.
- A web application that misses **Available** in a month, and every missed **On time**, gets an issue.
- The same target missed in two weeks running gets an issue.
- An issue for a miss stays open until the change that prevents it is merged, or the owner records why no change is
  needed.
- An application harmed by its running release is also an incident ([Incident](../procedures/incident.md)). A failure
  with another cause, such as its host, is a miss of Restored and is counted, not an incident.

## 8. Review

The owner reviews this policy at least once a year, whenever a service is added or ended, and when a target is missed
in three months of a year.
