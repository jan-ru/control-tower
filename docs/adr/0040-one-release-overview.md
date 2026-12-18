---
status: Accepted
date: 2026-12-18
decision-makers: Jan-Ru Muller (sole maintainer)
---
# ADR-0040: Every release carries an overview PDF from one released generator here, fed by the repository's own files and one curated file, printed from HTML by Chromium

- **Proposed:** 2026-12-18.
- **Accepted:** 2026-12-18, by the owner's merge of #169. The C4 model's format (part 7) is left to a later ADR.
- **Component:** a second composite action, `overview/action.yml` (`jan-ru/control-tower/overview`), and the generator
  it runs; each repository's release job and its `docs/overview.toml`
- **Related:** [ADR-0001](0001-observe-centrally-gate-locally.md) (one implementation, pinned by each repository);
  [ADR-0038](0038-one-released-checker.md), the pattern this follows; [ADR-0025](0025-python-for-ci-and-cli-typescript-for-browser-and-github.md)
  (Python in CI); [ADR-0003](0003-metrics-format-v1.md) ("not measured" is left out);
  [ADR-0039](0039-deploy-targets.md) (where each repository deploys); jan-ru/.github ADR-0001 (the release and its
  `release-assets` artifact); finance-tools ADR-073 and ADR-075 (trains, one overview per audience); my-svelte-app's
  spec `docs/specs/release-overview.md`; [ADR-0041](0041-the-business-is-modelled-by-a-bos.md) (ADR-0026 and ADR-0027
  amended for part 7's business model)

## Context

Two repositories already attach an overview PDF to every release, written twice:

| | finance-tools `ft-overview` | my-svelte-app `build-overview.ts` |
|---|---|---|
| Code | Python, 34 modules; reportlab draws every page | TypeScript; HTML printed by Playwright's Chromium, Mermaid drawn in the page |
| Curated text | `overview/curated.toml` | `docs/overview.md`, found by heading |
| Pages | cover, design, decisions, releases, quality, roadmap, a fiche per system, example output | cover, design, decisions, releases, quality, roadmap |
| Audiences | finance, platform, education; one train each (ADR-073, ADR-075) | one |

Both do the same thing: parse the ADRs and the changelog, read `metrics.json` and the open issues, add curated prose,
render. They already differ in how an ADR's status is parsed, how a roadmap lane is found and what "not measured" looks
like. cap-tools has asked for the same overview; a third copy would be a third way.

What the overviews read is already common to every source: ADRs, a Keep a Changelog `CHANGELOG.md` whose sections the
shared release workflow reads, `metrics.json` in ADR-0003's format, `sbom.cdx.json`, `features.toml` and its specs,
issues, and the services each repository uses. control-tower already reads most of it for every repository:
`index.json` parses ADRs, features and specs (ADR-0022), the report reads the metrics and SBOMs, and `dependencies.toml`
declares the edges and deploy targets (ADR-0039). Only the C4 model is not common: finance-tools has a Structurizr
`docs/architecture/workspace.dsl`, cap-tools describes its C4 in prose, and my-svelte-app draws Mermaid flowcharts in
`docs/overview.md`. The business those systems serve is a different model: finance-tools' a-bos and a-bos-effect keep
its processes in BPMN, and one ArchiMate model exists (ft-connector-mssql's `architecture.archimate`).

## Decision

1. **One generator, released here.** `overview/action.yml` makes the composite action `jan-ru/control-tower/overview`,
   released with control-tower's CalVer tags and pinned by commit like the feature checker (ADR-0038). It runs on the
   repository checked out at the tag and writes `<repo>-overview[-<audience>]-<tag>.pdf`. The release job puts the file
   in the `release-assets` artifact, which jan-ru/.github's shared workflow attaches. On a pull request it builds a
   `-preview.pdf` of `HEAD`, as my-svelte-app does now, so a release PR shows its overview before the tag.
2. **Python, with HTML templates printed by Chromium.** The generator is Python, as CI code here is (ADR-0025). It
   writes HTML from templates and prints A4 with Playwright's Chromium, pinned. Diagrams are SVG drawn in the page, with
   no CDN. The same HTML can later be published as a page; this ADR asks only for the PDF.
3. **One page contract.** Every overview has these pages, each from one input:

   | Page | Input |
   |---|---|
   | Cover | tag, tag date, commit, the audience's `reader` line |
   | In the system | control-tower's `dependencies.toml` at the action's pinned commit: where it deploys (ADR-0039), the repositories and shared services it uses (infra's host, businessglossary, design-tokens, Sentry) |
   | Design | the C4 model (part 7) |
   | Decisions | the ADRs, accepted ones grouped by the curated themes; proposed and superseded ones listed |
   | Releases | `CHANGELOG.md`'s release sections, and the curated history before the first release |
   | Quality and security | `metrics.json` and `sbom.cdx.json` of the release run: tests, coverage, type and lint errors, advisories, secrets found, Scorecard; a figure that is absent reads "not measured" (ADR-0003) |
   | Roadmap | open issues by `lane:` label, the pull requests merged since the previous tag, and the curated *Later* items |
   | Fiches | one page per system the model names and the curation lists: purpose, its containers, status, the decisions that matter |

4. **One curated file per repository, `docs/overview.toml`,** with a schema the generator checks: the audiences, their
   intros, the ADR themes, the roadmap lanes and *Later* items, the fiches' prose, and the history before the first
   release. A missing required part fails the build and names itself. A repository differs only in this file and its
   model, never in code (as ADR-0038 part 6).
5. **Audiences are a list.** `[[audiences]]` names each, its train's tag pattern (`YYYY.0M.0D`, or `edu-YYYY.0M.0D`)
   and the systems in its focus; the build refuses an audience whose train is not the tag's (finance-tools ADR-075 part
   3). cap-tools and my-svelte-app have one audience, finance-tools three.
6. **A repository may add its own pages.** A page that only one repository has (finance-tools' example filing,
   my-svelte-app's Lighthouse table) is HTML the release job writes into a directory the action is given, placed after
   the common pages. The common pages are not changed per repository.
7. **Two models, each with one owner.** The design page and the fiches need a model (elements and relationships), not
   only a picture, and the software and the business it serves are modelled apart:

   - **The C4 model of the software system is control-tower's.** One model holds every repository's software systems
     and containers, next to `dependencies.toml`, which already declares their edges (ADR-0039). A repository does not
     keep its own model: its design page and fiches are the views of its systems in control-tower's model at the
     action's pinned commit. finance-tools' `docs/architecture/workspace.dsl` moves here; cap-tools and my-svelte-app
     get their systems added here, not in their own repository.
   - **The ArchiMate model of the business is a-bos's**, in finance-tools' `a-bos/` for now; it is likely to move to
     a-bos-effect later, as a-bos does: actors, business processes and services, and the application services that serve
     them, with the BPMN process models beside it. It is not a page of every overview, since it describes the business,
     not one repository's software. An audience may name ArchiMate views to include (part 5), read from the Open Group
     exchange format or Archi's `.archimate` XML; the finance audience is the first to.

   **The C4 model's format is left to a later ADR.** The generator reads the model through its own internal form
   (elements, relationships and views as plain data); that ADR adds the one adapter that fills it from the chosen
   format, and nothing else in the generator changes. Until then every design page says the model is not there yet,
   and there are no fiches. The candidates that ADR chooses from:

   | Format | Source of truth | Read by the generator | Cost |
   |---|---|---|---|
   | **Structurizr DSL** (`workspace.dsl`) | model and views; the C4 notation's own tool | a subset parser in Python (finance-tools' `collect/architecture.py` already reads it), or the Structurizr CLI's `export -format json` (Java) | the layout is drawn by the generator |
   | **LikeC4** (`*.c4`) | model and views, a DSL like Structurizr's | `likec4 export json` (Node); it can also export PNG through Playwright | a Node tool in CI; finance-tools' model is converted |
   | **Mermaid C4** (`C4Context`, `C4Container`) | diagrams only, no model | none: drawn as written | no fiches from a model; its C4 renderer has no legend or tags |
   | **TOML in control-tower** | model only | the generator's own schema | no standard tooling or preview |

   Structurizr DSL and LikeC4 are the two in contention. Structurizr is the C4 notation's own tool, and finance-tools
   has a model and a parser for it already, but it has one maintainer. LikeC4 has a larger community and a ready JSON
   export, but adds a Node step and is looser than C4. Whichever is chosen, a check compares the model's relationships
   between systems with `dependencies.toml`'s edges, so the two cannot drift. A repository whose systems are not in the
   model yet gets a design page that says so, and no fiches, instead of a failed build.
8. **Adoption, one repository at a time.** cap-tools first, as it has no overview to migrate: it writes
   `docs/overview.toml`, and its systems join control-tower's model. my-svelte-app second: `build-overview.ts` and
   `src/lib/overview/` go, and `docs/overview.md`'s curated parts move to `docs/overview.toml`. finance-tools last, as
   it has the most: `ft-overview`'s three audiences, its fiches, its example page (part 6) and its `workspace.dsl`,
   which moves into control-tower's model. `ft-overview` and `build-overview.ts` are deleted when their repository
   moves.

## Alternatives ruled out

- **A third generator in cap-tools.** It is the copy that ADR-0001 and jan-ru/.github ADR-0001 rule out.
- **finance-tools' `ft-overview` as it is, for everyone.** Its systems, audiences, lanes and its `caseware` and
  `financial-types` dependencies are finance-tools'; making it generic is the same work as this, inside the wrong
  repository.
- **reportlab.** Every page is drawing code; templates are easier to share and to style, and give an HTML version too.
- **A reusable workflow in jan-ru/.github.** The parsers it needs (ADRs, metrics, SBOMs, `dependencies.toml`) are here;
  a step also keeps each repository's release job, its permissions and its artifact as they are.
- **Markdown instead of a PDF.** finance-tools and my-svelte-app hand the PDF to readers who do not open GitHub.

## Consequences

- A change to the overview reaches each repository as a Dependabot pull request that moves its pin, which builds the
  preview PDF before it is merged.
- control-tower gains Playwright's Chromium in the action's run (installed by the action, not in the collector), and a
  spec for the generator with tests citing every statement (ADR-0016).
- finance-tools records in its own ADR that `ft-overview` is replaced and how ADR-075's audiences map to part 5;
  my-svelte-app's `release-overview.md` spec shrinks to its Lighthouse page.
- control-tower holds the C4 model of every repository's software (part 7) and a check against `dependencies.toml`;
  adding cap-tools' and my-svelte-app's systems to it is new work. finance-tools loses `workspace.dsl` to it.
- The business is modelled once, in ArchiMate, in finance-tools' `a-bos/` (later likely a-bos-effect), not in each
  overview. A move changes only where the finance audience's views are read from.

## Amended, 2026-12-18: an own overview may stay ([ADR-0042](0042-an-own-overview-may-stay-beside-the-shared-one.md))

Part 8 no longer deletes a repository's own generator when it adopts the shared one. The shared overview is the
baseline each release carries, and an own generator that shows more may stay beside it as a second PDF.
my-svelte-app keeps `build-overview.ts` and `src/lib/overview/`, and its `release-overview.md` spec does not shrink.
finance-tools decides about `ft-overview` in its own ADR. The rest of this ADR is unchanged.
