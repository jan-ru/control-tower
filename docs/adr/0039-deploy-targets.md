---
status: Proposed
date: 2026-12-18
decision-makers: Jan-Ru Muller (sole maintainer)
---
# ADR-0039: Where each repository deploys is declared in dependencies.toml with the workflow that does it, and drawn in the report's dependency graph

- **Proposed:** 2026-12-18.
- **Component:** [`dependencies.toml`](../../dependencies.toml), [`scripts/dependencies.py`](../../scripts/dependencies.py),
  `dependencies_section` in [`scripts/report.py`](../../scripts/report.py); spec:
  [dependency graph](../specs/dependency-graph.md)
- **Related:** [ADR-0015](0015-dependency-graph.md), the graph this extends

## Context

A hand-drawn system map of how the repositories work together was made on 2026-12-18. Most of it is the graph
`REPORT.md` already generates (ADR-0015). What it adds is where each repository deploys: finance-tools' images to
Coolify and its docs to Cloudflare Pages, my-svelte-app to Vercel and its API docs to Cloudflare Pages, cap-tools' docs to
Cloudflare Pages, a-bos-effect to Cloudflare Workers and D1, infra's shared host to Hetzner. A drawing of that goes
stale like any other (Coolify is to be replaced by the Hetzner host), so the owner chose to record it where the graph is
generated instead.

A deploy target is not a repository: it has no files to read and no `metrics.json`, so it is not an ADR-0015 edge.

## Decision

1. **A deploy is declared** in `dependencies.toml` as `[[deploy]]` with `repo`, `target` (a platform or host, named in
   prose), `what` is deployed, and `workflow`, the path of the workflow in `repo` that deploys it. A repository with no
   `[[deploy]]` deploys nothing.
2. **The workflow keeps the declaration honest.** Each run records the top-level workflows of every repository it reads,
   and marks a deploy `found: false` when its workflow is not among them; the report says to fix or drop it. A
   repository that cannot be read keeps the workflows of its last run, as it keeps its edges.
3. **The report draws deploy targets** in the Dependencies graph as rounded nodes in a "Deploy targets" box, with a
   thick arrow from each repository, one per repository and target, labelled with what is deployed; and lists them in a
   second table with a link to the workflow. Nothing there is flagged in Needs attention.

## Alternatives ruled out

- **A hand-drawn map** in `docs/architecture/`. It shows what was true when drawn.
- **Finding deploys in workflows** (`wrangler-action`, `alchemy deploy`, a Vercel or Coolify call). Each platform is
  called differently (an action, a CLI, a webhook in a shell step), and naming the target from that would be a guess per
  platform; checking that the named workflow still exists catches the common drift at no such cost.
- **Deploy targets as `[[edge]]`s to pseudo-repositories.** They would be counted as repositories read, and their
  owner rule (ADR-0015, 1) would not apply.

## Consequences

- `dependencies.json` gains `deploys` and, per repository read, `workflows`. No new API calls: the workflows are
  already read for edges.
- Moving a deploy (Coolify to the Hetzner host) is a one-line change in `dependencies.toml`; deleting a deploy workflow
  without it shows as a note in the report.
- A deploy that changes target inside the same workflow is not caught.
