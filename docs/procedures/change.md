# Procedure: change

- **Status:** Draft, version 0.1, 2026-12-09
- **Carries out:** [System Control Policy](../policies/system-control.md), §3 (Traceable, Described, Evidenced) and §5
- **Related:** [Weekly review](weekly-review.md), [Incident](incident.md)

How a change to the system goes from an idea to done. It covers changes to the system only: the operational work of
the company the system runs (booking, closing, reporting) is governed by the company controls in a-bos.

## 1. The flow

The work flows continuously through one board. There are no sprints: the week is the rhythm in which the board is
reviewed and refilled ([Weekly review](weekly-review.md)), not a deadline.

**The board** is one GitHub Project for the whole system, with these columns:

| Column | Holds | Limit |
|---|---|---|
| Inbox | New issues, not yet looked at | none |
| Ready | Issues that are understood, classified and worth doing next | none |
| In progress | Issues being worked on | **3 across the system** |
| In review | Pull requests waiting for the owner | none |
| Done | Closed issues | none |

When In progress is full, finish something before starting something new. In review is cleared first in every weekly
review.

**A small change needs no issue** and does not go on the board (System Control Policy, §3): one that alters no
behaviour, such as a dependency update, a documentation fix or a release. It still goes through a pull request that the
owner approves.

## 2. Classify

An issue moves from Inbox to Ready only with a class, set in the board's **Class** field. The class decides how much
process the work gets:

| Class | When | What the work produces |
|---|---|---|
| **Spike** | A question to answer: "can we…", "is it possible…" | An answer, as a comment on the issue. Code written for it is thrown away. |
| **Bounded** | A change to a flow that already exists in one repository | A pull request that changes the code and updates the as-built spec |
| **Architectural** | A new feature or subsystem, or a change to how parts fit together or to an interface others depend on | A design, a plan and, where a decision is made, an ADR; then the pull request |

When in doubt, take the heavier class. Work that turns out larger than its class moves up a class, and says so on the
issue. A class never moves down.

## 3. Work it

### Spike
1. Move the issue to In progress.
2. Find the answer as cheaply as correctness allows.
3. Write the answer and a recommendation on the issue and close it. Work that should follow is a new issue.

### Bounded
1. Move the issue to In progress, and work on a branch.
2. Change the code test first. Update the feature's as-built spec (`docs/specs/<feature>.md`) in the same pull
   request, each changed statement citing its tests.
3. Open the pull request with `Closes #<issue>` and move the issue to In review.

### Architectural
1. Move the issue to In progress, and work on a branch.
2. **Design.** Write the design in `docs/designs/<issue>-<slug>.md` on the branch. The owner approves it before the
   build starts.
3. **Decision.** If the work chooses between real alternatives in a way that is hard to reverse, or that crosses
   features or repositories (adopting a dependency or a service, changing a boundary), write an ADR with status
   `Proposed`. It is merged together with the build: the pull request's last commit before the merge sets its status
   to `Accepted`, in the ADR's front matter and in the ADR index, and the owner's merge is the approval. Only when the
   decision must be settled before the work can be planned is it merged on its own first, the same way.
4. **Plan.** Write the plan in `docs/designs/<issue>-<slug>-plan.md` on the branch.
5. **Build** the plan task by task, test first.
6. **Document.** Write or rewrite the feature's as-built spec, citing its tests, and register the files in
   `features.toml`.
7. **Remove the design and the plan** from the branch before the pull request is merged, so they never stay on `main`.
   The pull request's commits keep them.
8. Open the pull request with `Closes #<issue>` and move the issue to In review.

When the work is too large for one pull request, it is an **epic**: a parent issue with sub-issues. The design then
lives in the epic's issue description instead of a file, and each sub-issue is worked as a bounded or architectural
issue of its own. A system-wide epic lives in control-tower; any other epic lives in the repository with most of the
work, with sub-issues in the other repositories.

With Claude Code, the superpowers skills carry these steps: brainstorming (classify and design), writing-plans (plan)
and subagent-driven-development (build). Their working documents go in `docs/designs/`, not in their default
`docs/superpowers/`.

## 4. Done

A pull request is merged only when all of these hold. The same list stands in every repository's pull request
template.

- The tests pass, and the repository's checks are green.
- The as-built spec says what the code now does, each statement citing its tests or marked `untested`; `features.toml`
  owns every file.
- The docs and the CHANGELOG are updated where behaviour changed.
- The issue is linked with `Closes #<issue>`.
- The design and the plan are removed.
- No new non-conformance is left unrecorded (System Control Policy, §7).

The owner merges. An agent never merges unless a delegation covers it ([Delegation schedule](../policies/delegations.md)).
The merge closes the issue, which moves to Done.

## 5. Release

Releases are part of the weekly rhythm: in each [weekly review](weekly-review.md) the owner decides which repositories
release their merged changes. That decision is the owner's request for a release under delegation D-1. The release
itself follows jan-ru/.github's shared release workflow (its ADR-0001). A fix that cannot wait for the next review is
released on the owner's request at any time.
