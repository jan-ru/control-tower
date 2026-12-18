---
status: Accepted
date: 2026-12-10
decision-makers: Jan-Ru Muller (sole maintainer)
---
# ADR-0027: Business processes are a hierarchy, drawn in BPMN, automated by features and observed in an event log

- **Proposed:** 2026-12-10, with [ADR-0026](0026-views-over-features.md), whose "Not decided here" names processes.
- **Accepted:** 2026-12-10, by the maintainer.
- **Component:** the feature registry, the index, the browser and the ArchiMate export of ADR-0026; specs to follow
  with the implementation
- **Related:** [ADR-0026](0026-views-over-features.md) (views over features; this adds the `process` viewpoint),
  APQC Process Classification Framework (PCF), BPMN 2.0 (ISO/IEC 19510), IEEE 1849 (XES), OCEL 2.0;
  finance-tools ADR-088 (where client data may live), its `event_names` check, a-bos's business events;
  cap-tools' `archi_bpmn` (ArchiMate ↔ BPMN)

## Context

ADR-0026 groups features by architecture, domain, value and planning. A business process is not only a grouping. It
has a start and an end, activities in an order, and choices between them; it is carried out many times, and each run
leaves a trace. Three things are needed, and each has its own standard:

- **The process hierarchy**: what processes exist and how they nest. The APQC Process Classification Framework is the
  common reference: *category* (1.0) ▸ *process group* (1.1) ▸ *process* (1.1.1) ▸ *activity* (1.1.1.1) ▸ *task*.
- **The flow** of one process: start and end events, activities, gateways, sequence. BPMN 2.0 is the standard
  notation, an XML file that bpmn.io and Camunda Modeler edit.
- **The execution**: what happened, run by run. Process mining tools (PM4Py, ProM, Disco, Celonis) read an event log
  in XES (IEEE 1849, one case notion) or OCEL 2.0 (object-centric: one event may concern several objects).

A capability (ADR-0026) is *what* the business can do; a process is *how* it is done. "Produce the annual report" is a
capability; "close the books ▸ prepare the statements ▸ review ▸ approve ▸ file" is the process that realizes it.

The pieces exist in part: a-bos records approvals as business events; finance-tools names its structlog events and
checks the names (`event_names`); cap-tools' `archi_bpmn` maps ArchiMate business processes to BPMN processes and tasks.

## Decision

1. **`process` is a fifth viewpoint** of ADR-0026, which that ADR's closed list gains by this one.
2. **The process hierarchy is a view, shaped like the capability map.** Its top levels (categories, process groups)
   live in control-tower's `processes.toml`; each repository declares the processes and activities it carries out,
   linked upward with `part_of = "<repo>#<process>"`, at most one parent, checked across repositories by the index
   (ADR-0026 points 4 and 5). Where a process is taken from the APQC PCF, its id is the PCF element id (stable across
   PCF versions, unlike the hierarchy number), and its name and number are kept as written; APQC's terms of use are
   checked before its text is reused.
3. **The flow is drawn in BPMN, and BPMN is a source.** Unlike ArchiMate (ADR-0026 point 7), a BPMN file is plain XML,
   reviewed line by line in a pull request, edited in common tools, and checkable in CI. Each lowest-level process has
   one `.bpmn` file in the repository that owns it, under `processes/`. A process carried out by several repositories
   is drawn once, in the repository that owns it, and names the others' features by `<repo>#<feature>`.
4. **A task is an activity, and names the features that automate it.** A BPMN task's `id` is the id of its activity in
   the hierarchy. A namespaced attribute on the task lists the features that automate it (`ct:features="fintran
   caseware#engagements"`; a bare id is a feature of the same repository); a manual task names none. The members of a
   process in the view are therefore **derived from its BPMN**, not declared a second time.
5. **Checked like the registry.** A repository's own check fails a `.bpmn` that does not parse, a process without a
   start or an end event, a task whose id is no activity of the hierarchy, and a local feature that does not exist;
   the index resolves the references to other repositories. A lowest-level process without a diagram, and an activity
   no task draws, are reported, not failed (ADR-0026 point 5's coverage).
6. **The event log uses the same activity ids.** A feature that carries out an activity emits an event whose activity
   is that id, with a timestamp, a case and the objects it concerns. Each repository maps its event names to activity
   ids in one table, checked in CI: a mapped activity must exist, and an activity of an automated task with no event
   mapped is reported. The recorded form is **OCEL 2.0**, because finance events concern several objects at once (an
   approval: an engagement, a ledger, a policy); an **XES** log per case notion is exported from it when a tool needs
   one. Equal ids in model and log are what make conformance checking (does the run follow the drawing?) possible
   without a hand-made mapping.
7. **Logs stay where the data lives.** An event log of real runs holds client data. It is kept in the runtime
   environment under the repository's own rules (finance-tools ADR-088), never in git and never collected by
   control-tower. control-tower reads only the model side: the hierarchy, the BPMN files, the event-name table.
8. **In the ArchiMate export** (ADR-0026 point 7): a process is a Business Process, an activity a Business Process
   composed into it, realizing the capability it serves; a feature that automates a task is an Application Function
   serving that activity. The BPMN flow itself is not copied into the ArchiMate model; `archi_bpmn` translates between
   the two where a diagram is wanted in both.

## Consequences

- Good: one chain from the business to the code and back: capability ▸ process ▸ activity ▸ BPMN task ▸ feature ▸
  event ▸ log ▸ process mining. Each link is an id, checked where both ends are visible.
- Good: "which code runs this step?", "which steps does this feature serve?" and "does reality follow the drawing?"
  get answers from files that already exist or are drawn anyway.
- Good: APQC ids make the hierarchy comparable with other organisations' and with benchmark data.
- Bad: every automated task needs its features named in BPMN, and every relevant event its activity mapped: a
  discipline that has to be kept, which the coverage numbers make visible but do not enforce.
- Bad: a namespaced attribute is an extension of BPMN; a tool that drops unknown attributes would lose the links.
  Whether bpmn.io and Camunda Modeler keep it is checked before the first diagram is committed.
- Neutral: control-tower stays free of client data; conformance is measured where the logs are.

## Considered options

- **Processes as another grouping view only** (a process = a group of features). Rejected: it loses order, start and
  end, and choices, which are what makes a process.
- **The flow in ArchiMate** (Business Processes with triggering and flow relationships). Rejected: ArchiMate's process
  flow is coarse, and the model is not a reviewable source (ADR-0026).
- **XES as the recorded form.** Not chosen: one case notion per log flattens an event that concerns several objects,
  and duplicates or drops it depending on the case notion; XES stays available as an export.
- **A process mining tool inside control-tower.** Rejected: it would need the logs, which hold client data (point 7).

## Not decided here

- Which processes come first, and which APQC PCF edition (cross-industry or an industry one) is the reference.
- The exact namespace and attribute for task-to-feature links, after checking which tools keep it.
- Where OCEL logs are written in each runtime, and which process mining tool reads them.
- Whether conformance results (fitness, deviations) come back to the browser as numbers, without the log.

## Amended, 2026-12-18: the process hierarchy and the business processes are a-bos's ([ADR-0041](0041-the-business-is-modelled-by-a-bos.md))

Point 2: the top of the process hierarchy lives in a-bos (finance-tools' `a-bos/`, later likely a-bos-effect), not in
control-tower's `processes.toml`, which is not created; `part_of` still links upward and the index still checks it.
Point 8: business processes and activities are elements of a-bos's ArchiMate model, with this ADR's activity ids as
their identifiers; control-tower's export generates only the features that automate them, serving each activity by
its id. Points 1 and 3 to 7 are unchanged: BPMN is a source, kept in the repository that owns the process.
