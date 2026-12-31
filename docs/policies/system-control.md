# System Control Policy

- **Status:** Draft, version 0.7, 2026-12-30
- **Owner:** the maintainer of the repositories in scope (the owner)
- **Approved:** not yet
- **Related:**
  - [Vision](../vision.md), which this policy serves
  - [Information Protection Policy](information-protection.md)
  - [Delegation schedule](delegations.md)
  - [Infrastructure not yet in code](infrastructure-not-in-code.md)
  - Procedures: [Change](../procedures/change.md), [Weekly review](../procedures/weekly-review.md),
    [Incident](../procedures/incident.md)
  - [ADR-0001](../adr/0001-observe-centrally-gate-locally.md) (observe centrally, gate in each repository),
    [ADR-0050](../adr/0050-each-repository-reports-for-itself.md) (each repository reports for itself)

## 1. Purpose

The system is a closed, controllable problem space. The owner can see its state every week, from one place
(control-tower), and trust what that view shows. That is what the [Vision](../vision.md) needs: a business operating
system that one person keeps under control in a weekly rhythm.

This policy covers the system controls. The controls of the company the system runs (its financial and governance
functions) are company controls; they live in a-bos and are outside this policy.

## 2. Scope

- **The system** is the set of repositories listed in control-tower's `sources.toml`, together with the
  infrastructure they run on and the applications they deploy. A repository joins or leaves the system only by a
  reviewed change to that file.
- **The infrastructure** is managed as code with Alchemy. That includes every setting outside the repositories that
  changes what the system does: hosting projects, environment variables (Vercel's included), domains, repository
  settings and rulesets. Alchemy's state is kept in a remote store, not on one machine.
- Within the scope, the system's state is known, complete and bounded: nothing that belongs to it exists outside its
  repositories and their infrastructure code, and nothing is reported about what is outside the scope.
- The owner's machines are outside the scope.

## 3. Objectives

- **Complete.**
  - Every tracked file of a repository in scope belongs to a feature in that repository's `features.toml`.
  - Every infrastructure resource is declared in infrastructure code, or is on the list of
    [infrastructure not yet in code](infrastructure-not-in-code.md). That list only shrinks.
- **Described.** Every feature has an as-built specification (`docs/specs/<feature>.md`): what the code does now.
- **Evidenced.** Every statement in a specification cites the tests that prove it, or is marked `untested`. The number
  of `untested` statements only goes down.
- **Observable.**
  - Each repository publishes its state in the shared metrics format.
  - Each repository reports its state every day to the report app, which keeps a record of every week for 53 weeks. The
    owner reviews it every week.
  - Until every repository does (control-tower#226), control-tower collects it every day and commits the result to its
    `history` branch, and that is what the owner reviews.
  - The weekly view shows, per repository:
    - completeness, evidence, quality and security;
    - delivery;
    - production availability, for a repository that deploys an application;
    - the number of open issues;
    - the date of the last change.
- **Traceable.**
  - Every change to the system, to code and to infrastructure, reaches it through a pull request that the owner
    approved.
  - A change that alters the system's behaviour is linked to an issue. A small change needs no issue: one that alters
    no behaviour, such as a dependency update, a documentation fix or a release.
  - Every significant decision is recorded, with its reasons, in a decision record (ADR).

## 4. Principles

1. **One source of truth per kind of knowledge.**
   - *Why*: decision records. One decision each, never rewritten; a changed decision is a new record that supersedes
     the old one.
   - *What*: the as-built specifications, rewritten in place by the change that alters the behaviour.
   - *How*: the code, including the infrastructure code.
   - *What is planned*: issues. An epic is a parent issue with sub-issues.
   - *Working documents* (designs and plans) are temporary and are removed once their work has shipped.
2. **Measured, not asserted.** A statement about the system's state counts only if a check produced it. A value that
   was not measured is left out, never reported as zero.
3. **Observe centrally, gate locally.** control-tower sets the standards that every repository shares and observes
   them. Each repository enforces them in its own checks. A repository may add a stricter rule, never a weaker one.
4. **New work conforms; existing work conforms when it is touched.** A new rule takes effect with a ratchet at the
   current baseline, not by a sweep of existing work.
5. **Least exposure.** The system's state is reported without personal data, secrets or client data
   ([Information Protection Policy](information-protection.md)).

## 5. Roles and responsibilities

- **The owner** sets this policy. The owner approves:
  - every change to the system;
  - every new feature, epic and decision record;
  - every delegation;
  - every accepted non-conformance.
- **When the owner is absent, everything stops.** Nothing is merged, released or deployed, and no infrastructure is
  changed. The applications keep running as they are.
- **Agents** (AI assistants acting for the owner):
  - act only on the owner's instruction, within this policy and the instructions of the repository they work in;
  - never approve their own work;
  - never act outside the scope the owner gave them.
- **A delegated approval is explicit.** It is listed in the [Delegation schedule](delegations.md), names what it
  covers and what it does not, and covers nothing else. An approval not in the schedule has not been given.
- **control-tower** is the point of observation. It holds this policy, the shared standards and the delegation
  schedule, and produces the weekly view.

## 6. Exceptions

Two kinds of change reach the system without a pull request that the owner approved:

1. **The collection.** control-tower's collector commits what it collected, and the report made from it, to its
   `history` branch. It writes to no other branch and changes nothing else. This ends when control-tower#235 removes
   the collector and the branch.
2. **Incident containment.** It is allowed while the owner is reachable but not at work, only as the
   [Delegation schedule](delegations.md) names it (D-2). It contains an incident, changes nothing else, and is
   reported to the owner at once. When the owner cannot be reached, everything stops (§5).

## 7. Non-conformance

- Conformance is checked automatically wherever a check can decide it: in each repository's CI and in control-tower.
- A known non-conformance that the owner accepts is recorded where the check that finds it can read it, with its
  reason. Examples:
  - an `untested` statement;
  - a ratchet baseline;
  - an entry on the list of infrastructure not yet in code;
  - a recorded "not affected" analysis of an advisory;
  - a listed known test failure.
- The weekly view counts accepted non-conformances. One that is not recorded is a fault.

## 8. Visibility

A repository may be public, and then its own report is too. A private repository's report has the readers of that
repository. The report app's view over all repositories is Internal: only the people the owner lists can open it. Until
control-tower#235 removes it, the view on the `history` branch is public. None of them holds Confidential or Secret
information ([Information Protection Policy](information-protection.md)).

## 9. Review and change

- The owner reviews this policy at least once a year, and whenever the scope changes.
- A change to this policy is a pull request in control-tower that the owner approves. It raises the version at the top
  of the policy and records why, in a decision record.
