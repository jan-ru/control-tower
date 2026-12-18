---
status: Accepted
date: 2026-12-18
decision-makers: Jan-Ru Muller (sole maintainer)
---
# ADR-0041: The business is modelled in ArchiMate by a-bos, as a source; control-tower's ArchiMate export draws the software and names the business by id

- **Proposed:** 2026-12-18, after ADR-0040 part 7 gave the C4 model of the software to control-tower and the
  ArchiMate model of the business to a-bos, which ADR-0026 point 7 and ADR-0027 points 2 and 8 had placed here.
- **Accepted:** 2026-12-18, by the owner's merge of #172.
- **Component:** the ArchiMate export of ADR-0026 point 7 and the process hierarchy of ADR-0027 point 2, neither built
  yet; a-bos's model in finance-tools' `a-bos/`
- **Related:** amends [ADR-0026](0026-views-over-features.md) (point 7 and its rejected option "an ArchiMate model as
  the single source") and [ADR-0027](0027-processes-bpmn-and-event-logs.md) (points 2 and 8);
  [ADR-0040](0040-one-release-overview.md) part 7 (two models, each with one owner); [ADR-0030](0030-several-views-of-one-model.md)
  (one model, several views, linked by id); cap-tools' `archi_bpmn` (reads Archi models, reports BPMN drift)

## Context

ADR-0026 point 7 has control-tower generate one ArchiMate model from the views over features, and rejects an ArchiMate
file as a source: it is edited in a desktop tool, is not reviewed line by line, and has no check in CI. ADR-0027 adds
the business processes to that export (point 8) and keeps the top of the process hierarchy in control-tower's
`processes.toml` (point 2).

ADR-0040 part 7 then split the models by what they describe: the **C4 model of the software system** is
control-tower's, and the **ArchiMate model of the business** (actors, business processes and services, the application
services that serve them) is a-bos's, in finance-tools' `a-bos/` for now and likely in a-bos-effect later. That is a
different owner for the business than ADR-0026 and ADR-0027 name, and a hand-kept ArchiMate model where ADR-0026 wanted
only a generated one.

The two are reconciled by layer, not by choosing one. The software has files to generate a model from: `features.toml`,
the packages, the views of ADR-0026. The business has none: its actors, roles and services exist only in the model,
and its views are drawn for people, where the layout is the point. Neither of ADR-0026's objections is a reason to have
no business model at all; they are costs to keep low. None of the parts changed here is built: there is no
`processes.toml`, no `capabilities.toml` and no ArchiMate export yet.

## Decision

1. **Two ArchiMate models, split by layer, each with one owner.**
   - **The software**, control-tower's generated export (ADR-0026 point 7, otherwise unchanged): repositories,
     packages, C4 containers and systems, features, bounded contexts, capabilities, and, where asked, spec statements.
     Application and technology layer, and the value view's capabilities as ADR-0026 maps them.
   - **The business**, a-bos's model: business actors and roles, business processes and their activities, business
     events, services and objects. It lives in finance-tools' `a-bos/`, and moves with a-bos when a-bos-effect takes
     over.
2. **a-bos's model is a source, for the business layer only.** This narrows ADR-0026's rejected option: an ArchiMate
   file is still not the source of anything a repository's own files can state (packages, features, views), but it is
   the source of the business, which no other file states. a-bos keeps it reviewable and checked: it is readable as the
   Open Group Model Exchange File Format, which is what control-tower and the release overview (ADR-0040 part 5) read,
   and a check in a-bos's CI fails a model that does not parse, an element whose identifier changed, and a business
   process with no BPMN diagram or a BPMN process with no business process (the drift `archi_bpmn` already reports).
   Which file format a-bos edits, and how its check is run, is a-bos's own decision, recorded in finance-tools.
3. **Linked by id, never copied (ADR-0026 point 3, ADR-0030).** Where a-bos's model shows the software serving the
   business, it uses control-tower's stable identifiers (`id-<repo>.<feature>`, `id-<repo>.pkg.<path>`) and draws no
   element of its own for a feature or a package. Where control-tower's export relates a feature to the business, it
   names a-bos's identifier and does not generate the business element. The two models are therefore merged by
   identifier into one picture, and each fact has one owner.
4. **Processes (ADR-0027 points 2 and 8):**
   - The top of the process hierarchy (categories, process groups) lives in a-bos, not in control-tower's
     `processes.toml`, which is not created. A repository's processes and activities still link upward with
     `part_of = "<repo>#<process>"`, checked by the index (ADR-0027 point 2); the parents they name are a-bos's.
   - A business process and its activities are elements of a-bos's model, with ADR-0027's activity ids as their
     identifiers. control-tower's export no longer generates them: it generates the Application Function of each
     feature that automates a task, and its serving relationship to the activity, by the activity's id.
   - BPMN stays as ADR-0027 points 3 to 6 decide: one file per lowest-level process, in the repository that owns the
     process; the business's own processes are a-bos's.

## Consequences

- Good: each layer has one owner and one source; the business is modelled where it is run, the software where it is
  observed.
- Good: the business views keep their hand layout, which a generated export cannot give.
- Bad: two models to merge for a picture of both, and an identifier that changes on one side breaks a link on the
  other; a-bos's check (point 2) and the index's report of an unknown parent are what catch it.
- Bad: a business model edited in a desktop tool is harder to review than a text file; a-bos's check limits what can
  go wrong, not how readable a diff is.
- Bad: when a-bos moves to a-bos-effect, every `part_of` that names a business parent changes its repository; the
  index reports each that is left dangling.
- Neutral: nothing built changes, as neither the export nor the process hierarchy exists yet.

## Considered options

- **Keep ADR-0026 point 7 as it is: one export from control-tower, business included.** Rejected: the business has
  no file in any repository to generate it from, so control-tower would need a business source of its own, a second
  owner beside a-bos.
- **a-bos's model as the only ArchiMate model, the software drawn in it too.** Rejected: features, packages and views
  change with every pull request and are already stated in files; drawing them by hand is the drift ADR-0026 avoids.
- **The business in a text format of control-tower's own** (TOML, as the views). Rejected: ArchiMate is the standard
  for the business layer and the tools read it; a private format would need its own diagrams.

## Not decided here

- Whether the top of the capability map (ADR-0026 point 4, `capabilities.toml`) moves to a-bos too: capabilities
  classify features, which are control-tower's, but describe what the business can do.
- The format a-bos edits (Archi's `.archimate` or the Exchange Format) and its check: finance-tools' decision.
- When a-bos-effect takes the model over.

## Amended, 2026-12-18: the top of the capability map is a-bos's too ([ADR-0043](0043-the-top-of-the-capability-map-is-a-bos.md))

The first point under "Not decided here" is decided: the top of the capability map moves to a-bos, as Capability
elements of its model, as point 4 does for the top of the process hierarchy. A repository's own capabilities stay in
its value view and link up to a-bos's by id. The rest of this ADR is unchanged.
