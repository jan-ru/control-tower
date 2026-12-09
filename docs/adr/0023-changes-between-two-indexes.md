---
status: Accepted
date: 2026-12-09
decision-makers: Jan-Ru Muller (sole maintainer)
---
# ADR-0023: `ct` and the browser show what changed between two versions of the index, by meaning

- **Proposed:** 2026-12-09, after the decisions page (ADR-0022) went live and the question became what had changed
  since the last look.
- **Accepted:** 2026-12-09, by the maintainer.
- **Component:** `ct` ([`scripts/ct.py`](../../scripts/ct.py)), [`browser/`](../../browser/index.html); specs:
  [ct](../specs/ct.md), [browser](../specs/browser.md)
- **Related:** [ADR-0019](0019-index-lists-only-uncited-tests.md) (the index), [ADR-0018](0018-ct-cli.md) and
  [ADR-0021](0021-static-browser.md) (its readers), [ADR-0022](0022-decisions-in-the-index.md) (decision records).
  This ADR adds a view to them and changes nothing they decide.

## Context

Every collect run commits a new `index.json` to the `history` branch, so every earlier version of the index is in git
and can be fetched by its commit from `raw.githubusercontent.com`, which the browser already reads (ADR-0021). The
commits that changed the file are listed by GitHub's API
(`/repos/jan-ru/control-tower/commits?sha=history&path=index.json`), which also answers a page from any origin.

What the reader wants is what changed: a feature gained a spec, a statement became tested, a decision was accepted.
A text diff of two indexes does not show that. The file is over 2 MB, and every run changes `generated_at`, each
repository's `checked_at` and `commit`, and the line numbers of statements below an edit, so most of a text diff is
noise.

## Decision

1. **A `changes` view compares two indexes by identity, not by text**, in `ct.py` and ported to `ct.js` as
   ADR-0021 requires, with the same answer for the same two indexes. Identities: a repository by its name, a feature
   by its `id`, a spec and a module by their path, a statement by its spec and its text, a decision record by its
   path. It reports, per repository:
   - the repository added or removed, and its indexed commit moved (old and new);
   - features added or removed, and a feature that gained or lost its spec;
   - statements added or removed, and a statement whose cited tests went from none to some or back;
   - decision records added or removed, and a record whose status changed;
   - each metric that changed, old and new.

   What moves on every run without meaning anything (`generated_at`, `checked_at`, a statement's line) is not a
   change. An edited statement is one removed and one added: a statement has no identity but its text.
2. **`ct changes <old index>`** compares a saved index file with the current one, in text or `--format json`, and
   `--repo` narrows it to one repository.
3. **The browser's `#/changes` compares the index it shows with an earlier one**, fetched from the `history` branch
   at a commit and read as it is (ADR-0021 point 3); nothing is precomputed. The earlier one is, in this order:
   `?since=<commit or date>` when given (a date takes the last version committed on or before it); else the version
   this browser last showed, remembered in the browser's local storage; else the newest earlier version whose
   comparison is not empty. The page names both versions and links to the one compared with.
4. **The repositories page says how much changed** since the version last shown ("12 changes since your last visit",
   a link to `#/changes`) and then remembers the current version as shown. Nothing is sent anywhere: the memory is
   this browser's own.

## Considered options

- **Precompute a `changes.json` at collect time.** Simplest for the page, but it compares only consecutive runs, so
  "since my last visit" and "since last week" are out of reach, and ADR-0021 point 3 keeps the page reading the index
  as it is.
- **Link to GitHub's compare view of the `history` branch.** No code, but it is the text diff the context rejects.
- **Give each statement a stable id**, so an edited statement reads as edited. Better reporting, but every spec in
  every repository would need ids written by hand; a statement's text is its identity until a reason to pay that
  appears.

## Consequences

- Good: one link answers "what is new since I last looked", across every repository, in the terms the index uses.
- Good: `ct changes` gives the same answer in a terminal or a script, from any two saved indexes.
- Bad: the browser fetches a second index of over 2 MB to compare; that is a second download on every visit to
  `#/changes` or the repositories page while their versions differ.
- Bad: the GitHub API answers 60 requests an hour without a token; past that, the page falls back to `?since` or says
  it cannot find an earlier version.
- Bad: rewording a statement shows as one removed and one added, and moving a decision record as one removed and one
  added.
