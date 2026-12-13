---
status: Accepted
date: 2026-12-12
decision-makers: Jan-Ru Muller (sole maintainer)
---
# ADR-0032: A Service Level Policy sets measured targets for a catalogue of three services, within what one owner can keep

- **Proposed:** 2026-12-12, when the owner started the Service Level Policy that ADR-0031 named as the next practice.
- **Accepted:** 2026-12-13, by the owner.
- **Component:** the policies (`docs/policies/`) and the procedures that carry them out (`docs/procedures/`)
- **Related:** [ADR-0031](0031-itil-4-is-the-reference-for-the-practices.md) (point 4),
  [Service Level Policy](../policies/service-level.md), [Service Continuity Policy](../policies/service-continuity.md),
  control-tower#91 (availability in the weekly view)

## Context

The [Vision](../vision.md) says the system serves clients in three ways: demonstration, education and operations.
Nothing said what those users may count on. The System Control Policy asks the weekly view to show production
availability (§3, Observable), with no target to measure it against. The Service Continuity Policy gave the
applications a time to restore "until the Service Level Policy sets a target per service" (§4).

ADR-0031 named service level and service catalogue management as the next ITIL 4 practices, but did not decide them
(point 4). The system has one owner, who works on working days and has no stand-in: when the owner is absent,
everything stops (System Control Policy, §5). A target beyond that cannot be kept.

## Decision

1. **A Service Level Policy**, carrying out ITIL 4's service level and service catalogue management, joins the three
   policies.
2. **Its catalogue holds the vision's three services:**
   - Demonstration: a-bos-effect and my-svelte-app's public pages, for prospective clients;
   - Education: finance-tools' education tools, `finance-courses` and the documentation sites, for students through
     their school;
   - Operations: finance-tools, `finance-data` and my-svelte-app's `/financials` pages, for clients.
3. **Its principles:**
   - promise only what one owner can keep: working days, no on-call, users told before an absence;
   - a contract never promises more than the policy;
   - a target counts only if it is measured;
   - only the owner promises.
4. **Its targets:**
   - a web application fails its daily check on two days a month at most;
   - a failed web application works again within 1 working day;
   - a client's or student's question is answered within 2 working days;
   - an incident that affects a client's work is told to the client the same working day;
   - deliverables and course feedback arrive on the dates the engagement agrees.
5. **The procedures carry it out:**
   - the weekly review counts misses, and holds a yearly service review;
   - the incident procedure acknowledges an incident to the affected client;
   - the engagement procedure keeps contracts within the policy and asks for feedback at the end.

## Consequences

- The Service Continuity Policy's applications row points to the new policy's restore target.
- Availability is measured for my-svelte-app only, by its own probe. The other web applications are a known shortfall
  until the weekly view shows availability (control-tower#91), which this policy now gives its targets.
- A contract that already promises more than the policy is found in the engagements' check (finance-tools#2121), and
  either the contract or the policy changes.
