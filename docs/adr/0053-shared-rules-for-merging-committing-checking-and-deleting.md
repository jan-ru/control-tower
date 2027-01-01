---
status: Accepted
date: 2027-01-01
decision-makers: Jan-Ru Muller (sole maintainer)
---
# ADR-0053: Four shared rules for agents: on merging, committing, checking and deleting

- **Proposed:** 2027-01-01, for #251 (epic #250)
- **Accepted:** 2027-01-01, by the owner's merge of #252.
- **Component:** rules 12 to 15 of [`docs/policies/agents.md`](../policies/agents.md)
- **Related:** [ADR-0045](0045-every-agents-md-carries-the-shared-rules.md) (the shared block, and how it reaches every
  repository; this ADR adds rules to it and changes nothing else)

## Context

A review of five weeks of agent sessions showed the same kinds of slip in several repositories:

- A script deleted a branch after its merge had been refused, which closed the pull request.
- A plan was committed while two checks failed.
- A system was reported as never deployed, after looking at GitHub only. It was running.
- A clean-up setting was changed, and data was deleted before the owner had seen what would go.

The shared rules say who may merge (rule 3). They said nothing about these.

## Decision

Four rules are added to the shared block, so they hold for every agent in every repository:

1. **Rule 12:** merge only what is green and up to date, and clean up only after GitHub reports the merge. A branch that
   another open pull request is based on is kept.
2. **Rule 13:** never commit over a failing check, and never with `--no-verify`.
3. **Rule 14:** check the system that knows before stating what state it is in, and say what was not checked.
4. **Rule 15:** before deleting what git cannot bring back, list it and wait for the owner's confirmation.

They are added at the end: other documents cite rules 1 to 11 by number.

## Consequences

- Good: an agent in the cloud or on another machine follows them too, not only one that reads the owner's own settings.
- Bad: an agent stops and asks more often, above all under rule 15.
- Bad: ten repositories need a pull request each. Until it is merged, `check-live` reports that repository's block.
- These are instructions, not checks. A repository may enforce one itself: finance-tools' commit hook does so for rule 13.

## Alternatives considered

- **Only in the owner's `~/.claude/CLAUDE.md`.** Cloud sessions and other agents never read it (ADR-0045).
- **Only in the skill that merges.** It covers merging alone, and only when that skill is used.
- **A commit hook in every repository instead of rule 13.** Each repository has its own checks, and a hook can be skipped.
  A repository can still add one.
