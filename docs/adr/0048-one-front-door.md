---
status: Accepted
date: 2026-12-27
decision-makers: Jan-Ru Muller (sole maintainer)
---
# ADR-0048: One public front door at jrmuller.nl links to every app and shows its latest release and last daily check

- **Proposed:** 2026-12-27, for #218.
- **Accepted:** 2026-12-27, by the owner's merge of #219.
- **Component:** [`front-door/`](../../front-door/index.html); spec: [front door](../specs/front-door.md)
- **Related:** [ADR-0002](0002-pull-metrics-do-not-push.md) (the collected history),
  [ADR-0021](0021-static-browser.md) (the index in a static page),
  [ADR-0025](0025-python-for-ci-and-cli-typescript-for-browser-and-github.md) (plain JavaScript in the browser),
  [ADR-0047](0047-the-documents-as-a-site.md) (the documents as a site), jan-ru/infra's ADR-0001 (infra owns the
  infrastructure)

## Context

The system's apps and sites each have their own address, and no page lists them: a visitor has to know each one. Some are
open to everyone and some are behind a login. `jrmuller.nl`, the parent of most of these addresses, shows the registrar's
"reserved domain" page.

What a page could say about each app is already collected here every day, and is public on the `history` branch:

- `releases.json`: the latest release of each repository, or of each artifact where a repository releases several.
- `probe.json`: the results of the daily production check. Only my-svelte-app has one
  ([availability](../specs/availability.md)).

`raw.githubusercontent.com` lets a page on any address read these files, and caches them for five minutes.

Two things the data does not say. A release is not always what is online, because deploys are started by hand. And a check
is not live: the collector runs just before the day's check, so the newest result can be about two days old.

## Decision

1. **One public page at `jrmuller.nl` is the entry point to every app and site.** `www.jrmuller.nl` redirects to it. The
   business glossary comes first.
2. **Each entry shows six things and no more:** the name, what it is for, its link, whether it is open or needs a login,
   the latest release with its date, and the last daily check with its date. Tests, coverage, advisories and failed jobs
   stay in the report.
3. **Sites behind a login are listed, and labelled as such.** Their addresses are already in this repository's public
   documents, and the login is what protects them.
4. **The page claims only what was measured.** It says "Latest release", not "version online", and "Up on 26 December",
   not "up now". A result more than three days old is shown as out of date, and an app without a daily check reads "not
   measured".
5. **It is a plain page: HTML and JavaScript, without a build or dependencies** (ADR-0021, ADR-0025). The entries are
   written in the HTML, so the links work when the script or the data does not. The script only fills in the release and
   the check.
6. **The visitor's browser reads the figures from the `history` branch,** so they change without a deploy. Every text from
   there is escaped.
7. **A release carries the page as `front-door.tar.gz`, and infra publishes it,** as it does the documents. Nothing here
   deploys, and no secret is needed.

## Consequences

- Good: one address to remember and to give to others.
- Good: no new repository, no new toolchain, and no second copy of the figures.
- Good: the status is up to date without a deploy.
- Bad: a new or moved app needs a change here, a release and a deploy before it is listed.
- Bad: most entries read "not measured" until their app has a daily check. That is the shortfall the
  [Service Level Policy](../policies/service-level.md) already records (§6), now visible to visitors.
- Bad: the figures depend on GitHub, which sees the visitor's IP address when their browser fetches them. When GitHub does
  not answer, the page shows the links without figures.
- Bad: `probe.json` and `releases.json` get a second reader, so a change to their shape must keep the page working.
- Neutral: infra must replace the DNS records that `jrmuller.nl` and `www` have today. Cloudflare refuses a Worker's
  address on a name that has a CNAME record. How infra replaces them, and whether its deploy token may set the redirect,
  is part of infra's own change.
- Neutral: a-bos-effect is not listed at first. It is behind a login on a `workers.dev` address, and has none on
  `jrmuller.nl`.

## Alternatives considered

- **SvelteKit in a repository of its own.** The glossary's stack, with room for dashboards and search. For a list of links
  with two figures each, it costs a repository with its own CI, releases, specs and dependency updates. If the front door
  grows into an application, a new ADR can move it; the address stays.
- **SvelteKit in this repository.** ADR-0025 allows only plain JavaScript here, and asks for a measured reason to change
  that. There is none.
- **The figures built into the page at each release.** No request to GitHub, but they would be out of date the next day,
  which is why ADR-0047 keeps figures off the documents' site.
- **A Worker that fetches the figures.** Visitors would not contact GitHub, but it is code to run and watch, where infra's
  sites are files only.
- **All of the report's figures.** They are public in this repository, but a front page would put the system's weak spots
  before every visitor.
- **`apps.jrmuller.nl`.** Nothing to replace, but a longer address, and `jrmuller.nl` would keep showing the registrar's
  page.

## Not decided here

- Whether SvelteKit becomes the standard for web interfaces in every repository. That is a shared standard, with an ADR of
  its own.
- One searchable library of every repository's documents, and a page for the report's figures.
- Daily checks for the other sites.

## Amended, 2026-12-30: the figures come from the app ([ADR-0050](0050-each-repository-reports-for-itself.md))

Point 6: the page reads one small public file that the app's receiver publishes, instead of `releases.json` and
`probe.json` on the `history` branch. It shows the same figures. This takes effect when #226 removes the branch. The
rest of this ADR is unchanged.
