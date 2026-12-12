---
status: Accepted
date: 2026-12-12
decision-makers: Jan-Ru Muller (sole maintainer)
---
# ADR-0031: ITIL 4 is the reference for the system's management practices, and service continuity is the first practice added

- **Proposed:** 2026-12-12, when the owner chose to follow ITIL for information security management and to base the
  system's processes on it.
- **Accepted:** 2026-12-12, by the owner.
- **Component:** the policies (`docs/policies/`) and the procedures (`docs/procedures/`)
- **Related:** [System Control Policy](../policies/system-control.md) §4 (principle 4: new work conforms, existing work
  when it is touched), [Service Continuity Policy](../policies/service-continuity.md)

## Context

The policies and procedures grew from the system's needs: control of change, protection of information, incidents
and a weekly review. Nothing said which management practices a system like this should have, so a missing one (such
as continuity) showed only when a decision exposed it: all company data lives in one data store on one machine, with
no backup, and some of it must be kept ten years (ADR-0029).

ITIL 4 describes 34 management practices. Mapped against them on 2026-12-12, the documents covered information
security, change enablement, release and deployment, incidents, monitoring, configuration (the feature registry and
the infrastructure code), knowledge, architecture and continual improvement; covered problem and supplier management
in part; and lacked service continuity, service level and service catalogue, availability, and risk management for
the system.

## Decision

1. **ITIL 4 is the reference.** A practice the system needs is named and scoped after its ITIL 4 practice. The system
   adopts what fits a one-owner system, not the whole framework: a practice is added when a need shows, and its
   documents stay as short as the others.
2. **Each policy and procedure names the ITIL 4 practice it carries out**, in an `ITIL 4 practice` line in its header.
   A new document has it from the start; an existing one gains it when it is next changed (principle 4).
3. **Service continuity is the first practice added**, as the
   [Service Continuity Policy](../policies/service-continuity.md): rebuild from code, restore only data, reissue
   secrets, and prove each backup by a restore.
4. **Service level and service catalogue management come next**, as a Service Level Policy for the three services the
   vision names (demonstration, education, operations). Not decided here.

## Consequences

- The Service Continuity Policy joins the two others as a draft; the weekly review gains its backup checks.
- The data stores' backups (finance-tools#2120) carry out §5 of the new policy; until they run, the data stores are a
  known shortfall.
- The headers of the existing policies and procedures gain their ITIL line one by one, as they change.
