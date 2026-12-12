---
status: Accepted
date: 2026-12-12
decision-makers: Jan-Ru Muller (sole maintainer)
---
# ADR-0030: The owner governs through several views of one model, each for one concern; information flows into a view only from its own class or a lower one

- **Proposed:** 2026-12-12, when the vision's "one view" met two facts: the system serves several companies, and all
  company data is Confidential (ADR-0029) while the weekly view is Public.
- **Accepted:** 2026-12-12, by the owner.
- **Component:** the [Vision](../vision.md) ("The point on the horizon")
- **Related:** [ADR-0026](0026-views-over-features.md) (views over the same features, drawn in ArchiMate),
  [ADR-0029](0029-company-data-is-confidential-and-lives-in-a-store-per-company.md) (company data),
  [System Control Policy](../policies/system-control.md) §4 (one source of truth per kind of knowledge)

## Context

The vision said the owner governs the company "from one view". ADR-0026 had already settled that the system is seen
through several views of one model, ArchiMate's way: each view is drawn from a viewpoint for one concern, and none owns
anything. The vision's phrase mixed up two things: one place where each fact is kept, which holds, and one picture of
everything, which cannot. The system serves several companies, each with its own managing director, and a company's
data is Confidential while control-tower and its weekly view are Public.

## Decision

1. **One model, several views.** Each fact is kept in one place: the system's in its repositories (ADR-0026), a
   company's in its directory of the data store (ADR-0029). A view draws from those sources and keeps no facts of its
   own.
2. **Each view serves one concern and one audience.** Today:

   | View | For | Concern | Class | Kept in |
   |---|---|---|---|---|
   | System | The owner, as owner of the system | Is the system under control? | Public | control-tower's weekly report |
   | Company | That company's managing director | Do its controls run, and are its risks within appetite? | Confidential | a-bos, per company |
   | Structure | The owner, when designing | ADR-0026's architecture, domain, value and planning viewpoints | Public | control-tower's index, `ct`, the browser |
   | Work | The owner, every week | What is next? | Internal | the board |

3. **Information flows into a view only from its own class or a lower one.** A Confidential view may show Public facts,
   so a company's view may show the health of the system it relies on. A Public view never shows company facts, not
   even as counts.
4. **A company control that the system performs names the feature that performs it**, by id
   (`<repository>#<feature>`), in the company's register: linked by id, never copied (ADR-0026, point 3). The company
   view can then show, beside the control, the state of the feature it relies on. Building that link is later work.

## Consequences

- The vision says the owner governs "from one model, through several views, each for one concern".
- The System Control Policy's "from one place (control-tower)" (§1) stays true: it is the system view.
- A new view needs a new ADR. ADR-0026's closed list of structural viewpoints is unchanged.
