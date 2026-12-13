# Procedure: incident

- **Status:** Draft, version 0.3, 2026-12-12
- **ITIL 4 practice:** incident management, information security management and service level management
  ([ADR-0031](../adr/0031-itil-4-is-the-reference-for-the-practices.md))
- **Carries out:** [Information Protection Policy](../policies/information-protection.md), §9;
  [System Control Policy](../policies/system-control.md), §6; delegation D-2 in the
  [Delegation schedule](../policies/delegations.md); [Service Level Policy](../policies/service-level.md), §5
  (Restored, Acknowledged)

An incident is one of these:
- **a Secret has left its store**: a key or token in a commit, a log line, a conversation or any other place it may
  not be;
- **Confidential information has reached a place it may not be**: client or students' data in a repository, a log, a
  public page or a party not approved for it;
- **production is harmed by the running release**: an application is down or wrong for its users.

## 1. Contain

Contain the incident at once. While the owner is at work, the owner does it or instructs it. While the owner is
reachable but not at work, an agent may do only what D-2 names. When the owner cannot be reached, nothing is done
(System Control Policy, §5).

| Incident | Contain by |
|---|---|
| Secret left its store | Revoke the secret at its issuer, create a new one, and put it in its store (GitHub secrets, the hosting provider's environment variables, the infrastructure code's state). Removing it from history is not enough. |
| Confidential information misplaced | Remove it from the place it reached (the owner's decision, not D-2). |
| Production harmed | Roll production back to the previous release. |

Containment changes nothing else: no code, no merge, no new release.

## 2. Report

- Tell the owner at once what happened and what was done.
- Open an issue in the affected repository, titled `Incident: <what, in general terms>`, labelled `incident`. It says
  what happened, when, what was contained and how. It **never repeats the Secret or the Confidential content**.
- When the incident affects a client's work, tell the client on the same working day, and record on the issue when
  that was done, without naming the client ([Service Level Policy](../policies/service-level.md), §5).

## 3. Assess (the owner)

For Confidential information, the owner assesses the harm and decides whether a report is due:
- under the GDPR, a personal data breach is reported to the supervisory authority within 72 hours of becoming aware of
  it, unless it is unlikely to result in a risk to the people concerned, and to those people when the risk is high;
- under a client contract, as the contract requires.

When the information belongs to an engagement, the client or the school decides about it (the GDPR controller). The
owner then tells the controller without undue delay, and the controller decides about the reports above
([Engagement](engagement.md), §2).

## 4. Prevent

The issue stays open until the change that stops it from happening again is merged (a check, a test, a rule), or the
owner records why no such change is needed. The next [weekly review](weekly-review.md) looks at every incident of the
week. After an incident that touched information, the owner also reviews the
[Information Protection Policy](../policies/information-protection.md) (§10).
