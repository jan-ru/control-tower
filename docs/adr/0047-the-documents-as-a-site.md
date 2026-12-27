---
status: Accepted
date: 2026-12-27
decision-makers: Jan-Ru Muller (sole maintainer)
---
# ADR-0047: The documents are published as a site, built with Great Docs for each release and deployed by infra

- **Proposed:** 2026-12-27
- **Accepted:** 2026-12-27, by the owner's merge of #215.
- **Component:** `great-docs.yml`, `scripts/docs_site.py`, `docs-site/action.yml`, `validate.yml` and `metrics.yml`
- **Related:** [ADR-0030](0030-several-views-of-one-model.md) (several views),
  [ADR-0039](0039-deploy-targets.md) (deploy targets), jan-ru/infra's ADR-0001 (infra owns the infrastructure)

## Context

The policies, procedures, decisions and specs are about 80 Markdown files, readable on GitHub only: there is no
navigation between them and no search over just these documents. cap-tools and finance-tools already publish theirs with
Great Docs, from a file on their release that jan-ru/infra deploys behind a login.

control-tower also produces figures: the report, the dependency overview and the index. They change daily.

## Decision

1. **Great Docs builds the site** from the README, the vision, the maps, the policies, the procedures, the decisions, the
   specs and the research notes.
2. **The documents stay written for GitHub.** A script stages copies with what the site needs; nobody edits a document to
   suit the site.
3. **A release carries the site** as `docs-site.tar.gz`. infra publishes it at `control-docs.jrmuller.nl`; nothing here
   deploys, and no secret is needed. A site that cannot be built leaves the tag without a release.
4. **It is behind a login,** the one infra gives the other docs sites. This repository is public, so the login hides
   nothing: it keeps a description of the system's security and services from being an easy find. Opening the site is
   infra's change to make.
5. **The figures are not on the site.** A site that changes with a release would show them out of date. The home page links
   to the report on GitHub; a page of their own is a later decision.

## Consequences

- Good: one place to read and search the documents, the same way as the other two sites.
- Good: a link between documents that leads nowhere fails the pull request that makes it.
- Bad: the site shows the last release, not `main`. GitHub shows `main`.
- Bad: a release depends on Great Docs, Quarto and PyPI, and takes over a minute longer.
- The company's controls are not here: they are a-bos's ([vision](../vision.md)).

## Alternatives considered

- **SvelteKit.** It would mean building the navigation and the search that Great Docs has. It suits the figures.
- **a-bos-effect's document reader.** It can read these documents on the owner's machine, but its published site is a
  demonstration with made-up policies, and these would stand among them.
- **GitHub Pages.** Open to everyone, and outside infra.
