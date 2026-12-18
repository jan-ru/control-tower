---
status: Accepted
date: 2026-12-10
decision-makers: Jan-Ru Muller (sole maintainer)
---
# ADR-0026: Architecture, domain, value and planning are views over the same features, each kept where it is maintained, and drawn together in ArchiMate

- **Proposed:** 2026-12-10, after the question "what is the unit of work above a feature?" had four answers, one per
  way of looking at the system.
- **Accepted:** 2026-12-10, by the maintainer.
- **Component:** the feature registry ([`scripts/features.py`](../../scripts/features.py)), the index
  ([`scripts/index.py`](../../scripts/index.py)), `ct` and the browser; specs to follow with the implementation
- **Related:** [ADR-0016](0016-feature-registry.md) (features own files; this adds views over them),
  [ADR-0024](0024-first-cut-features.md) (first cuts), ISO/IEC/IEEE 42010 (views, viewpoints and correspondences),
  ArchiMate 3 and the Open Group ArchiMate Model Exchange File Format; finance-tools ADR-127 (bounded contexts),
  ADR-109 (workspace layers); cap-tools' `archi_bpmn` (reads Archi models)

## Context

`features.toml` is a flat list per repository. The only grouping above a feature is the one the index derives: its
*home*, the smallest unit of repository ▸ workspace ▸ package ▸ directory ▸ module that holds its files. That says
where code sits, not what it is for.

Four disciplines each have their own unit above a feature, and each answers a different question:

| View | Question | Unit above a feature |
|---|---|---|
| **Architecture** (C4) | what is it made of, where does it run? | component ▸ container ▸ software system |
| **Domain** (DDD) | whose language and rules? | bounded context |
| **Value** (capability, SAFe) | what outcome does it deliver? | capability ▸ value stream / epic |
| **Planning** (product management) | when, in what order? | theme / roadmap item / milestone |

They are not rival hierarchies but dimensions of one system. ISO/IEC/IEEE 42010 describes an architecture as several
*views*, each from a *viewpoint*, related by *correspondences*; ArchiMate's strategy, business, application and
technology layers are the same idea. Forcing them into one tree (context ▸ capability ▸ component ▸ feature) fails as
soon as a feature serves two capabilities or a context spans several containers, which is the normal case.

Some of these views already exist, in other forms. finance-tools keeps its C4 model in `docs/architecture/workspace.dsl`
(packages grouped into containers and software systems), its technical layers in `docs/architecture/layers.toml`
(one layer per workspace member, ADR-109), and its bounded contexts in ADR-127, which defines a context as one or more
software systems of `workspace.dsl`. All three group **packages**, not features. No repository records capabilities.
Planning lives in GitHub issues and milestones.

## Decision

1. **The feature is the element every view classifies.** It already owns files (ADR-0016), so it is where structure,
   behaviour (specs) and tests meet. A view never replaces it, and a view never owns files.
2. **A view is a named grouping of packages or of features, many-to-many.** A group may hold several members, and a
   member may be in several groups of one view. A view over packages reaches a feature through the files it owns: a
   feature is in a group when any of its files is in one of the group's packages. A file in no package belongs to the
   repository itself, written `.` as a member, so repository-wide features (CI, workspace) can be placed too.
3. **Each view is kept where it is maintained, and linked by id, never copied.** The registry gains no key per view.
   A repository declares its views in an optional `[[view]]` table of `features.toml`, each naming the file that holds
   it:

   ```toml
   [[view]]
   id = "context"                                # lowercase words joined by hyphens, unique in the repository
   name = "Bounded contexts"
   viewpoint = "domain"                          # architecture | domain | value | planning
   of = "package"                                # package | feature: what its groups hold
   file = "docs/architecture/contexts.toml"
   complete = false                              # optional; true: a package or feature in no group fails
   ```

   and the file lists the groups:

   ```toml
   [[group]]
   id = "governance"
   name = "Governance"
   members = ["a-bos"]                           # package paths (of = "package") or feature ids (of = "feature")
   ```

   A repository whose view already lives in another form (finance-tools' `workspace.dsl`, `layers.toml`, ADR-127) may
   generate this file from it, with its own check that the two agree, as it keeps its own registry check (its
   ADR-133). control-tower reads only this one format. A repository that declares no architecture view gets one from
   its package structure, which the index already derives: nothing is read from a C4 model unless a view file holds it.
4. **Where each view comes from:**
   - **Architecture**: the C4 model, by package. Declared as a view where a model exists (generated from it); else the
     package structure (point 3).
   - **Domain**: the bounded contexts, by package (finance-tools: ADR-127's map over `workspace.dsl`'s systems).
   - **Value**: capabilities, by feature, forming a capability map: a hierarchy inside this one view (level 1
     "Manage the business" ▸ level 2 "Annual reporting" ▸ level 3 "Produce the annual report"). Each repository
     declares the capabilities its own features realize, in a value view of its own, and links each to its parent
     with `part_of = "<repo>#<capability>"`; a parent may live in another repository. **The top of the map lives in
     control-tower** (`capabilities.toml`), maintained by the maintainer; a capability there may have no members of
     its own and be realized only through its parts. A capability has **at most one parent**, so the map stays a
     tree; a feature may still realize several capabilities. Coverage rolls up the tree: a capability counts every
     feature of its descendants, across repositories.
   - **Planning**: not stored in repositories. An issue or milestone names the features it changes by id (a
     `feature:<id>` label or a line in its body); reading them into the index is a later decision.
5. **Checked like the registry.** A view whose file is missing, a group member that is no package or feature, and a
   repeated group id fail. A package or feature that no group of a view holds is **reported, not failed**: coverage of
   a view is a number to watch, as uncited tests are, until a view says `complete = true`, after which it fails. A
   repository checks only what it can see: its own views and members. A reference to another repository (`part_of`)
   is resolved by the index, which reports a parent that does not exist or a cycle as it reports check errors. The
   four viewpoints are a closed list; another needs an ADR.
6. **Shown per view.** The index carries each repository's views and their groups; `ct` and the browser can then
   list features by any view's group, with that group's coverage (features without a spec, untested statements), and
   answer questions across views (which capabilities depend on features in a context that lack a spec?).
7. **Drawn together in ArchiMate, as an output.** ArchiMate is a modelling language whose diagrams are themselves
   *views* of one model, each from a *viewpoint*, which is what this ADR describes. The views are exported as one
   ArchiMate model in the Open Group Model Exchange File Format, which Archi and other tools import. It is generated
   from the views, never edited as their source (see Considered options). The mapping:

   | Here | ArchiMate element | Relationship |
   |---|---|---|
   | repository, package | Application Component (a package nested in its repository's) | composition |
   | C4 container, software system (an architecture view's groups) | Application Component | aggregation of its packages |
   | feature | Application Function | assigned from each Application Component that holds its files |
   | bounded context (a domain view's groups) | Grouping (ArchiMate has no context element) | aggregation of its members |
   | capability (a value view's groups) | Capability | realized by its features |
   | spec statement | Requirement | realized by its feature |
   | work package (planning, when it is read) | Work Package | associated with the features it changes |

   The model carries every element and relationship. It also carries a few diagrams with a plain grid layout: one
   per repository with its components and features, and one per view (a capability map, a context map). Placing
   them well is left to the tool; the export is regenerated, so hand layout in a copy is not carried back.

   - **Stable ids.** Every element's identifier is derived from what it stands for (`id-<repo>.<feature>`,
     `id-<repo>.pkg.<path>`, `id-<repo>.cap.<capability>`), so two exports can be compared and merged, and only a
     renamed feature gets a new element.
   - **Where.** Generated with the index, as `archimate.xml` on the `history` branch, and linked from the browser.
     The Exchange Format version is pinned when it is implemented.
   - **Statements are optional.** Spec statements as Requirements number in the hundreds; they are left out unless
     an export asks for them.

## Consequences

- Good: one model answers architecture, domain, value and planning questions without a fifth hierarchy to maintain.
  Each view stays with the people and files that already maintain it.
- Good: many-to-many is allowed from the start, so the views can describe the system as it is.
- Good: finance-tools' existing models become visible across repositories without being rewritten.
- Bad: a generated view file (point 3) is a second form of a model; the repository's own check must keep the two
  equal, or the view drifts.
- Bad: one more format for every repository's registry check to accept (`features.py` here, `feature_registry` in
  finance-tools).
- Neutral: a repository with no views loses nothing; the derived *home* stays.
- Good: one ArchiMate model shows all the views together, in a standard notation tools can read.
- Bad: the ArchiMate export is one-way; a change made in Archi does not reach the views, and generated diagrams
  need hand layout to read well.

## Considered options

- **One hierarchy above features** (context ▸ capability ▸ feature). Rejected: the views do not nest, and the first
  feature serving two capabilities breaks it.
- **All capabilities in one central file.** Rejected: a repository could not describe what it contributes, and every
  new feature would need an edit in control-tower. The top of the map is central; the parts are not.
- **A key per view on each feature** (`context = …`, `capability = …`). Rejected: it copies package-level facts
  (C4, contexts) onto every feature that touches a package, where they drift; and it allows one group per feature.
- **An ArchiMate model as the single source** (an `.archimate` file, as cap-tools' `archi_bpmn` reads). Rejected:
  it is edited in a desktop tool, is not reviewed line by line in a pull request, and has no check in CI. ArchiMate
  is the output instead (point 7).
- **Planning in `features.toml`.** Rejected: plans change weekly and belong to issues and milestones; the repository
  records what is, not what is intended.

## Not decided here

- The implementation order. A first step that proves the format: finance-tools' contexts as a view over packages,
  generated from ADR-127, shown in the browser; then control-tower's `capabilities.toml` with one repository's parts.
- Whether `layers.toml` becomes a second architecture view, or stays finance-tools' own check.
- The planning link's exact form (label or body line), and whether the index reads GitHub issues at all.
- Business processes (a process hierarchy, BPMN, event logs): [ADR-0027](0027-processes-bpmn-and-event-logs.md),
  which adds a fifth viewpoint, `process`.

## Amended, 2026-12-18: the business is a-bos's model ([ADR-0041](0041-the-business-is-modelled-by-a-bos.md))

Point 7 now draws the software only: repositories, packages, C4 groups, features, contexts, capabilities and spec
statements, generated here as before. The business layer (actors, roles, business processes, events, services) is
a-bos's ArchiMate model, kept by hand as its source in finance-tools' `a-bos/`, and linked to this export by
identifier in both directions. The rejected option "an ArchiMate model as the single source" stands for everything a
repository's files state, and no longer for the business, which no file states. The rest of this ADR is unchanged.

## Amended, 2026-12-18: the top of the capability map is a-bos's ([ADR-0043](0043-the-top-of-the-capability-map-is-a-bos.md))

Point 4: the top of the capability map, the capabilities above any one repository, are Capability elements of a-bos's
ArchiMate model, not control-tower's `capabilities.toml`, which is not created. A repository still declares its own
capabilities in its value view and links each upward with `part_of`; the index reads a-bos's capabilities by id to
roll coverage up the tree, and reports a parent it cannot find. Point 7: the export generates a repository's
capabilities and names a parent in a-bos by its identifier, without drawing it. The first step under "Not decided
here" becomes a value view with one repository's capabilities, linked to a-bos's model. The rest of this ADR is
unchanged.
