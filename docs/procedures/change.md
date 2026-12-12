# Procedure: change

- **Status:** Draft, version 0.2, 2026-12-12
- **Carries out:** [System Control Policy](../policies/system-control.md), §2 (infrastructure as code), §3 (Complete,
  Traceable, Described, Evidenced), §4 (Principles), §5 and §9
- **Related:** [Weekly review](weekly-review.md), [Incident](incident.md),
  [A repository joins or leaves the system](repository.md)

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

   A decision that changes an earlier one is a new ADR that names the one it replaces. In the same pull request the
   earlier ADR's status becomes `Superseded by ADR-N`, in its front matter and in the index, and it gains a
   **Superseded by** line; nothing else in it is rewritten. A bounded issue whose work turns out to make such a
   decision moves up to architectural.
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
- No secrets, client data or personal data are included (Information Protection Policy, §5).

The owner merges. An agent never merges unless a delegation covers it ([Delegation schedule](../policies/delegations.md)).
The merge closes the issue, which moves to Done.

## 5. Release

Releases are part of the weekly rhythm: in each [weekly review](weekly-review.md) the owner decides which repositories
release their merged changes. That decision is the owner's request for a release under delegation D-1. The release
itself follows jan-ru/.github's shared release workflow (its ADR-0001). A fix that cannot wait for the next review is
released on the owner's request at any time.

## 6. Infrastructure

Infrastructure changes the same way code does: the change is a pull request to the infrastructure code
(control-tower's `github-config`, or a repository's own `alchemy.run.ts`), worked and approved as above.

- **Show what it will change.** The pull request says what the deploy will change, from the stack's plan (for
  `github-config`: `pnpm check-live` or `pnpm plan`).
- **Apply it after the merge, from `main`.** The owner deploys, or instructs an agent to, from an up-to-date `main`,
  never from an unmerged branch. A deploy that changes something the pull request did not name is stopped and becomes
  an issue.
- **Never by hand.** A setting is not changed in a provider's dashboard, except to contain an incident under D-2
  ([Incident](incident.md)). A resource on the [list of infrastructure not yet in code](../policies/infrastructure-not-in-code.md)
  is changed by hand only with the owner's approval, and moving it into code removes its row in the same pull request.
- **A resource found set by hand** that is not on the list is a non-conformance: it gets an issue. If it existed
  before and was missed, the owner may add it to the list in a pull request that says so; a new resource is never added
  to the list, it is created in code.

## 7. A shared standard

A shared standard is one that control-tower sets for every repository: the metrics format, the feature registry and
its checks, the Definition of Done, the ruleset in `github-config`.

- **Adding or tightening one** is an architectural issue in control-tower, and an epic when several repositories must
  change, with a sub-issue in each.
- **It takes effect with a ratchet at the current baseline** (System Control Policy, §4): what falls short today is
  recorded as the baseline where the check can read it, new work conforms, and existing work conforms when it is
  touched. There is no sweep.
- **Each repository enforces it in its own checks.** A repository may add a stricter rule. A pull request that loosens a
  repository's check says so in its description and names the shared standard it still meets; one that would fall
  below the standard is a change to the standard, made in control-tower first.

## 8. Governance documents

The vision, the policies, their lists and the procedures change through a pull request in control-tower that the
owner approves, like any other change. A wording fix that changes no requirement is a small change. A change to what a
document requires is linked to an issue, and raises the document's version where it has one.

| Document | Also needs |
|---|---|
| [Vision](../vision.md) | Nothing more: it is reviewed each January ([Weekly review](weekly-review.md)) |
| A policy | A decision record that says why (System Control Policy, §9). Approving a draft as version 1.0 is such a change |
| A list kept by a policy: [delegations](../policies/delegations.md), [third parties](../policies/third-parties.md), [infrastructure not yet in code](../policies/infrastructure-not-in-code.md) | Only the owner adds, changes or removes a delegation. A new third party also means a review of the Information Protection Policy (§10) |
| A procedure | The pull request says why. A procedure never asks less than the policy it carries out |
