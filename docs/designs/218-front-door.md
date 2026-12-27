# Design: the front door at jrmuller.nl

- **Issue:** #218 · **Decision:** [ADR-0048](../adr/0048-one-front-door.md) (proposed)
- **Status:** for the owner's approval. Removed from the branch before the merge.

## The page

One page, one column of cards, readable on a phone, in light and dark. No menu, no search, no cookies.

```text
Jan-Ru Muller: apps and documentation

APPS
  Business glossary                                        open
  Terms for an enterprise software project, and how they relate.
  Latest release v0.1.11, 26 December 2026 · Daily check: not measured

  Valuation multiples                                      open
  Compares valuation multiples between industries.
  Latest release 2026.12.18, 18 December 2026 · Up on 26 December 2026

DOCUMENTATION
  Valuation multiples: API reference                       open
  finance-tools                                            login
  cap-tools                                                login
  control-tower                                            login

Figures collected on 27 December 2026.
```

| Entry | Address | Access | Release of | Daily check |
|---|---|---|---|---|
| Business glossary | `glossary.jrmuller.nl` | open | businessglossary | none |
| Valuation multiples | `my-svelte-app-alpha.vercel.app` | open | my-svelte-app | its `probe.json` |
| Valuation multiples: API reference | `my-svelte-app-docs.pages.dev` | open | my-svelte-app | none |
| finance-tools documentation | `finance-docs.jrmuller.nl` | login | finance-tools | none |
| cap-tools documentation | `cap-docs.jrmuller.nl` | login | cap-tools | none |
| control-tower documentation | `control-docs.jrmuller.nl` | login | control-tower | none |

The two my-svelte-app addresses change with its rename (#134), which then also changes this page.

## The files

`front-door/`, served as it is, without a build:

- `index.html`: every entry, complete without JavaScript. An entry names its repository in `data-repo`, and has `data-probe`
  when it has a daily check. A Content-Security-Policy allows only the page's own files and requests to
  `raw.githubusercontent.com`.
- `front-door.css`: the style, with the system's fonts.
- `figures.js`: plain functions from the data and the current time to text. No DOM, no network, so Node can test them.
- `app.js`: fetches each repository's `releases.json` once, and `probe.json` where asked for, and puts the text in the page
  as text, never as HTML.

## The rules for the figures

| Case | The page says |
|---|---|
| Several releases (finance-tools) | the one published last |
| No release | "No release yet" |
| The newest check passed | "Up on 26 December 2026" |
| The newest check is an incident | "Problem found on 26 December 2026" |
| The newest check is more than 3 days old | "Last checked on ..., out of date", never up or down |
| No daily check | "Daily check: not measured" |
| A file does not load, or is not what the page expects | "Figures not available" for that entry; the others are unaffected |

The release is text, not a link: finance-tools and cap-tools are private, so a link would show visitors a 404.
"Figures collected on" is the oldest `checked_at` among the files read.

## Tests

`scripts/test_front_door.py`, which runs the scripts in Node as `test_browser.py` does. Written first:

- each rule in the table above, with made-up data;
- text from the data is never read as HTML;
- every entry has a name, a purpose, an `https` address and "open" or "login" without JavaScript;
- every `data-repo` is a source in `sources.toml`, and `data-probe` is set exactly where `sources.toml` has `probe = true`;
- the policy in the page allows the address the script fetches from, and nothing else outside;
- the archive holds the page's four files and nothing more.

One look in a real browser, light, dark and at phone width, before the pull request leaves draft.

## The release

`metrics.yml` packs `front-door/` as `front-door.tar.gz` into the release's files, next to `docs-site.tar.gz`.

## infra, a pull request of its own

1. A public Worker for `jrmuller.nl`, like the glossary's. `www` goes in the domain's `redirects`: Alchemy then makes the
   redirect rule.
2. Deploy sites fetches `front-door.tar.gz` from the same control-tower release as the docs.
3. **For the owner, before the deploy:**
   - Give infra's Cloudflare token permission to edit the redirect rules of the zone `jrmuller.nl`. It has only account
     permissions today.
   - Delete the DNS records of `jrmuller.nl` and `www` that lead to the registrar's page. Alchemy does not replace records it
     did not make. The domain's TXT record stays, and the domain has no mail records.

**Order:** merge and release control-tower first, then infra. Deploy sites publishes nothing when a release lacks a file it
expects.

## To check while building

- That deleting the two records shortly before the deploy is enough. If it fails, `jrmuller.nl` shows nothing until it is
  fixed; the other sites have their own records and are not affected.
- What a visitor sees when GitHub limits their requests: the page must then show "Figures not available".
