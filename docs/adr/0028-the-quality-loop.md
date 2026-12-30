---
status: Accepted
date: 2026-12-10
decision-makers: Jan-Ru Muller (sole maintainer)
---
# ADR-0028: control-tower is one part of a quality loop with three circuits, and the measurement circuit reports what got worse

- **Proposed:** 2026-12-10, after a day in which every circuit below turned at least once.
- **Accepted:** 2026-12-10, by the maintainer.
- **Component:** the collector ([`scripts/collect.py`](../../scripts/collect.py)), the index
  ([`scripts/index.py`](../../scripts/index.py)), the changes between two indexes (ADR-0023), the browser's About page
- **Related:** [ADR-0016](0016-feature-registry.md) (the registry the gate checks),
  [ADR-0020](0020-one-ruleset-on-every-default-branch.md) (the rulesets that make the gate binding),
  [ADR-0023](0023-changes-between-two-indexes.md) (what changed between two indexes),
  [ADR-0024](0024-first-cut-features.md) (an example of the rules circuit); PDCA; Argyris and Schön's single- and
  double-loop learning

## Context

control-tower was built as a set of parts: a registry format and its check, a collector, an index, a browser. Used
together they form a loop, and it was never written down as one. On 2026-12-10 each circuit turned:

- **The gate** stopped changes whose citations named a missing test, and gained a check that a cited test runs in CI:
  in .github, a test the gate's job never ran was cited as proof, so the job now checks out control-tower and fails
  without it; in cap-tools, `Tests (duck_ui5)` became a required check.
- **The measurement** showed 17, 19 and 16 untested statements in control-tower, businessglossary and .github; they
  were picked from the index, fixed in pull requests and are now 0.
- **The rules** changed twice where the measurement was wrong rather than the code: 44 finance-tools features showed
  "no spec" by design (ADR-0024, first cuts), and "a statement cites a test" became "a statement cites a test that CI
  runs".

One part is missing. The measurement circuit closes only when someone opens the browser or runs `ct`. Nothing says
that a number got worse, so a regression between two looks goes unseen until the next look.

## Decision

1. **The loop has three circuits, named as follows**, and the About page draws it:

   | Circuit | Turns | Who acts | Changes | Learning |
   |---|---|---|---|---|
   | **Gate** | every pull request, minutes | CI, binding through the ruleset | refuses a change that breaks a rule | prevents (single loop) |
   | **Measurement** | daily, all repositories | the maintainer, from the index | picks a gap, fixes it through the gate | corrects (single loop) |
   | **Rules** | when a measurement is wrong or the gate too weak | the maintainer, by ADR or ruleset | what counts as a gap, what the gate checks | changes the rules (double loop) |

   In PDCA terms: *plan* is the specs and ADRs, *do* the pull request, *check* the gate and the index, *act* picking
   the next gap or changing a rule.

2. **What each circuit owns.** The gate lives in each repository (its tests, its registry check, its ruleset); a
   repository never depends on control-tower to refuse a change. The measurement lives in control-tower and never
   refuses anything; it shows. The rules live in ADRs, in this repository for what spans repositories and in each
   repository for its own.

3. **The measurement reports what got worse.** After each collection, the changes between the new index and the
   previous one (ADR-0023) are reduced to the numbers that got worse, per repository: features without a spec,
   untested statements, check errors, a repository that stopped publishing. If any did, the collector opens or
   updates **one issue in control-tower**, titled with the date, listing each worse number with its old and new
   value and a link to the browser's page for it; if none did, it closes that issue. One issue, not one per gap: it
   is a signal to look, not a work list.

4. **Worse, not merely bad.** A gap that has been there since the previous index does not raise the issue again; the
   Gaps page lists it. A number that improved is shown in the issue only when another got worse, so the issue is
   never noise.

5. **No threshold fails a repository from here.** A rule that a number may not get worse belongs in that repository's
   own gate (point 2), where it refuses the change that makes it worse. control-tower may propose such a rule; a
   repository adopts it by its own ADR.

## Consequences

- Good: the loop has a name and a drawing, so a gap can be placed: fix it (circuit 2), or change a rule (circuit 3).
- Good: a regression is seen the day after it merges, without opening the browser.
- Good: refusal stays where the change is made; control-tower stays an observer.
- Bad: the issue is one more thing to read; it is worth it only while it is rare, which point 4 protects.
- Bad: the collector needs permission to write issues in control-tower (`issues: write` in `collect.yml`).
- Neutral: the measurement still turns daily; a regression in a repository without its own gate rule merges and is
  only reported.

## Considered options

- **A failing threshold in control-tower** (a red check when a number gets worse). Rejected: control-tower runs after
  the merge, so it can only report; refusing belongs to the repository's gate.
- **One issue per gap.** Rejected: dozens of issues for gaps that already sit on the Gaps page; the signal drowns.
- **A message outside GitHub** (mail, chat). Not now: an issue needs no new credential, keeps its history, and a
  notification from it reaches mail anyway.
- **No notification; the browser is enough.** Rejected: a loop that closes only when someone looks is not a loop.

## Not decided here

- Whether each repository's gate adopts a "may not get worse" rule, and for which numbers.
- Whether the issue also names the pull requests that made the numbers worse.

## Amended, 2026-12-30: the weekly summary reports what got worse ([ADR-0050](0050-each-repository-reports-for-itself.md))

Point 3: the app's weekly summary lists what got worse, instead of a daily issue in control-tower. Point 4 stands,
with the previous summary in the place of the previous index. This takes effect when #226 removes the branch. The rest
of this ADR is unchanged.
