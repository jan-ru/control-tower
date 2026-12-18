---
status: Accepted
date: 2026-12-18
decision-makers: Jan-Ru Muller (sole maintainer)
---
# ADR-0042: A repository's own overview may stay beside the shared one

- **Proposed:** 2026-12-18, when my-svelte-app was about to delete `build-overview.ts` under ADR-0040 part 8.
- **Accepted:** 2026-12-18, by the owner's merge of #173.
- **Component:** `overview/action.yml`; my-svelte-app's `release-assets.yml`
- **Related:** amends [ADR-0040](0040-one-release-overview.md) (part 8 and its consequences)

## Context

ADR-0040 part 8 has each repository delete its own overview generator when it adopts the shared one. my-svelte-app's
`build-overview.ts` shows more than the shared overview will:
- Mermaid diagrams of the design;
- the pull requests merged since the last release, sorted into the roadmap's lanes;
- quality figures judged against their floors;
- Lighthouse per page against the previous release;
- the production probe and the health table.

Some of this is for every repository, and #173 moved that into the shared generator: an intro per page, a preview for
pull requests, page numbers, and *Later* items in their lane. The rest belongs to one repository, and moving it here
would make the shared generator carry one repository's pages. Rewriting it as that repository's own pages (ADR-0040
part 6) would also lose the parts of it that sit on the common pages.

## Decision

1. **The shared overview is the baseline.** Every repository that adopts ADR-0040 attaches the shared overview to each
   release, and a pull request can show its preview.
2. **An own generator may stay beside it.** A repository whose own overview shows more may keep it. Its release then
   carries two PDFs: the shared one, the same in every repository, and its own. Nothing requires the own generator
   to be removed. Whatever every repository can use moves into the shared one, as #173 did.
3. **my-svelte-app keeps `build-overview.ts`** and `my-svelte-app-overview-<tag>.pdf`, and adds the shared overview as
   `my-svelte-app-release-overview-<tag>.pdf`, curated in `docs/overview.toml`. Its `docs/overview.md` stays the
   curation of its own PDF.
4. **finance-tools decides the same in its own ADR** when it adopts ADR-0040: whether `ft-overview` stays beside the
   shared overview or is replaced by it.

## Alternatives ruled out

- **Delete the own generator, as ADR-0040 part 8 said.** The readers of my-svelte-app's PDF would lose the diagrams,
  the lanes of merged work and the judged figures, or the shared generator would grow one repository's pages.
- **Move all of it into the shared generator.** Lighthouse per page, a coverage floor and a production probe are
  my-svelte-app's own. The shared generator would carry code that one repository uses.

## Consequences

- A release of my-svelte-app carries two overview PDFs. Some content is in both (the decisions, the releases and the
  roadmap), curated in two files: `docs/overview.md` and `docs/overview.toml`.
- my-svelte-app's `release-overview.md` spec keeps its own PDF and gains the shared one's step; it does not shrink.
