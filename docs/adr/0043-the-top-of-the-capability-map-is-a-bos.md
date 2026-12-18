---
status: Accepted
date: 2026-12-18
decision-makers: Jan-Ru Muller (sole maintainer)
---
# ADR-0043: The top of the capability map is a-bos's, as Capability elements of its ArchiMate model; repositories still declare their own capabilities and link up to it by id

- **Proposed:** 2026-12-18, deciding what ADR-0041 left open: whether the top of the capability map moves to a-bos too.
- **Accepted:** 2026-12-18, by the owner's merge of #177.
- **Component:** the value view and capability map of ADR-0026 point 4 and its ArchiMate export (point 7), neither
  built yet; a-bos's model in finance-tools' `a-bos/`
- **Related:** amends [ADR-0026](0026-views-over-features.md) (point 4, the top of the map in `capabilities.toml`;
  point 7, the export's capabilities) and settles an open point of
  [ADR-0041](0041-the-business-is-modelled-by-a-bos.md); follows ADR-0041 point 4, which did the same for the top of
  the process hierarchy; [ADR-0027](0027-processes-bpmn-and-event-logs.md) (a capability is *what*, a process *how*)

## Context

ADR-0026 point 4 makes the value view a capability map: a tree from "Manage the business" down to the capabilities a
repository's features realize. Each repository declares its own capabilities in a value view and links each to a
parent with `part_of = "<repo>#<capability>"`. The top of the tree, the capabilities no one repository owns, was to
live in control-tower's `capabilities.toml`, kept by the maintainer.

ADR-0041 then gave the business to a-bos: its actors, processes, services and objects are elements of a-bos's
ArchiMate model, the source of the business layer, linked to control-tower's export by identifier. It moved the top of
the process hierarchy there for that reason (point 4), and `processes.toml` is not created. It left capabilities open:
they classify features, which are control-tower's, but they describe what the business can do.

The two halves of that question have different owners:

- **What the business can do**, and how it breaks down ("Annual reporting" ▸ "Produce the annual report"), is a
  statement about the business. No repository's files state it; it changes when the business does, not when code
  does. ArchiMate has an element for it, Capability, in its strategy layer, beside the processes a-bos already models,
  and a-bos's views can show which process realizes which capability.
- **Which features realize a capability** is a statement about the software. It is in each repository's value view,
  changes with pull requests, and is checked and counted by the index.

The top of the map is the first half. Nothing here is built: there is no `capabilities.toml`, no value view and no
ArchiMate export yet.

## Decision

1. **The top of the capability map is a-bos's.** The capabilities above any one repository, those that group the
   capabilities of several repositories or have no features of their own, are Capability elements in a-bos's model,
   in finance-tools' `a-bos/` for now, and move with a-bos when a-bos-effect takes it over. Their tree is drawn there
   with ArchiMate's composition between capabilities. `capabilities.toml` is not created.
2. **Repositories still declare their own capabilities.** A capability realized by one repository's features stays
   in that repository's value view, as ADR-0026 point 4 says, with its features as members. It links upward with
   `part_of`, as a process does under ADR-0041 point 4: where the parent is a-bos's, `part_of` names a-bos's
   identifier for it, in the repository that holds a-bos's model. A repository's capability may also be the parent of
   another repository's, as before.
3. **One tree across both, at most one parent.** ADR-0026's rule stands: a capability has at most one parent, whether
   that parent is in a repository's view or in a-bos's model. a-bos's check (ADR-0041 point 2) adds that a Capability
   is the part of at most one other, and that an identifier, once used, does not change.
4. **The index joins them by id.** To roll coverage up the tree, the index reads the Capability elements and their
   compositions from a-bos's model, in the Open Group Model Exchange File Format that ADR-0041 point 2 requires. It
   reads nothing else from the model. A `part_of` that names no capability in a repository or in a-bos's model is
   **reported, not failed**, as an unknown process parent is; a-bos's model may lag a repository's view, or lead it.
5. **The export names the top, it does not draw it.** control-tower's ArchiMate export (ADR-0026 point 7) still
   generates a repository's capabilities (`id-<repo>.cap.<capability>`) and their realization by features. For a
   parent in a-bos it writes the composition to a-bos's identifier and no Capability element of its own, as ADR-0041
   point 3 does for the business. Merged by identifier, the two models give the whole map.

## Consequences

- Good: the business's own breakdown has one owner and one source, beside the processes that realize it, so a-bos
  can show capability ▸ process ▸ activity in one model.
- Good: what is counted stays where it is maintained: features, value views and coverage are control-tower's and the
  repositories', as before.
- Good: ADR-0041's split by layer holds without an exception for capabilities.
- Bad: coverage across repositories needs a-bos's model to be read; until it can be (its format is finance-tools'
  decision), the map can be checked and counted inside each repository only, and its top is a list of reported,
  unknown parents.
- Bad: renaming a top capability in Archi breaks every `part_of` that names it; a-bos's check (point 3) and the
  index's report are what catch it.
- Bad: when a-bos moves to a-bos-effect, every `part_of` naming an a-bos capability changes its repository, as for
  processes.
- Neutral: nothing built changes.

## Considered options

- **Keep the top in control-tower's `capabilities.toml`, as ADR-0026 says.** Rejected: it would be the one part of
  the business kept outside a-bos's model, so a-bos could not relate its processes to the capabilities they realize
  without copying them, and the maintainer would keep the same breakdown in two places.
- **Move the whole capability map to a-bos, repository capabilities included.** Rejected: which features realize a
  capability changes with pull requests and is already stated in the repositories' files; drawing it by hand is the
  drift ADR-0026 and ADR-0041 avoid.
- **Split by level** (levels 1 and 2 in a-bos, level 3 and below in the repositories). Rejected as a fixed rule: the
  depth of a capability says less about its owner than whether one repository realizes it. Point 1's rule, above any
  one repository, gives the same split where the levels happen to match, and the right one where they do not.

## Not decided here

- The form of a-bos's identifier in `part_of`, and the repository it names while a-bos lives in finance-tools: the
  same as for processes, decided with a-bos's format.
- Whether the index reads a-bos's model from finance-tools' default branch or from a released file.
- The format a-bos edits and its check: finance-tools' decision, as ADR-0041 says.
