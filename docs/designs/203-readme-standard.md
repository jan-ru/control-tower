# Design: a shared standard for root READMEs

- **Issue:** #203 (Architectural)
- **Status:** design approved by the owner on 2026-12-24; removed from the branch before the merge
- **Decision record:** ADR-0046, written in the build with status `Proposed`

## Goal

A reader who opens any jan-ru repository finds the same things in the same place: what it is, whether it is healthy,
what is in it, how to start and where the documentation is. A README that drifts from that is reported.

## 1. The policy: `docs/policies/readme.md`

It covers the root `README.md` of every repository in github-config's `managed` list. READMEs elsewhere in a
repository, such as those of packages in a monorepo, are the repository's own.

1. **Title.** The first line is `# <name>`, the repository's name on GitHub without the owner.
2. **Badges.** Directly under the title, three at most:
   - **CI on `main`**, only where CI runs on pushes to `main`: GitHub's workflow badge with `?branch=main`.
   - **The latest release**, where the repository makes releases. A public repository uses shields.io's
     `github/v/release` badge. shields.io cannot read a private repository, so a private one uses GitHub's badge of the
     workflow that runs on the release tag, with `?event=push`; it shows whether that run passed, not the version.
   - **One more** that is useful there, such as the API docs.

   No badge holds a value typed by hand that can go stale, such as a version or a count. A repository with neither CI
   nor releases needs no badge.
3. **Mission.** A few sentences after the badges and before the first section (the
   [joining procedure](../procedures/repository.md), step 1, already asks for it).
4. **Sections.** Four second-level headings have a fixed name and order:

   | Heading | Holds | Required |
   |---|---|---|
   | `## Contents` | what is in the repository, and where | always |
   | `## Quick start` | the fewest steps to a working state | where there is something to run |
   | `## Documentation` | where the rest is written | always |
   | `## License and security` | the license, and how to report a vulnerability | where it applies |

   A repository adds its own sections wherever they fit; only the order of these four is fixed.

**When it binds.** A new repository conforms when it joins. An existing README conforms when it is next changed for
another reason. No pull request is opened only to conform (change procedure §7, ADR-0045).

## 2. The check: `github-config/src/Readme.ts`

A pure module, like `Agents.ts`:

- `shortfalls(text, { name, hasCi })` returns the README's shortfalls, from this fixed list:
  - `is missing` (no `README.md`; nothing else is then reported)
  - `title is not the repository's name`
  - `has no badge` (only when `hasCi`)
  - `has more than 3 badges`
  - `has no mission before its first section`
  - `has no Contents section`
  - `has no Documentation section`
  - `sections are out of order`
- `compare(found, accepted)` returns the findings: each shortfall that is not accepted, and each accepted one that no
  longer holds (`remove "<shortfall>" from readmeShortfalls: it no longer holds`).

Details:

- **Fenced code is skipped,** so a `## ` or an image inside a code block does not count.
- **A badge** is an image, linked or not, on a line above the first section that holds nothing but images. Several on
  one line are counted separately.
- **The mission** is any other non-blank line above the first section.
- **`hasCi`** is `requiredChecks.length > 0` in `Repos.ts`. It is known offline and needs no extra request.
- **Shortfalls carry no numbers,** so going from 5 badges to 4 does not change the baseline.

**Not checked,** and said so in the policy: whether a badge's value can go stale, whether its link works, and a section
that exists under another name, such as `License` instead of `License and security`.

### In `check-live`

`Cli.ts` gains `readmeDrift` beside `agentsDrift`: it reads `README.md` through the existing `github.file` and skips a
repository that does not exist. New findings count towards exit 3 like the others. Accepted shortfalls are printed apart
from the findings, as `notChecked` is today, and do not count. The command stays read-only and blocks no pull request.

### The baseline

`Settings` in `Repos.ts` gains `readmeShortfalls?: ReadonlyArray<Shortfall>`, typed to the list above, so a
misspelled entry fails the type check. An entry is removed in a control-tower pull request once the README conforms; the
list only shrinks. Measured on 2026-12-24:

| Repository | Accepted shortfalls |
|---|---|
| a-bos-effect, businessglossary, infra, design-tokens | no badge, no Contents, no Documentation |
| phd-research | no Contents, no Documentation |
| my-svelte-app, cap-tools | no Contents |
| .github | title, no Documentation |
| finance-tools, syncdb | title, more than 3 badges, no Contents |
| control-tower | none: it conforms in this pull request |

## 3. This pull request

- ADR-0046, and its row in `docs/adr/README.md`; `docs/policies/readme.md`, linked from `docs/governance.md` and the README.
- `Readme.ts`, `readmeDrift` and the baseline, test first; `docs/specs/github-config.md` states the behaviour and cites
  the tests; `features.toml` lists the ADR.
- The joining procedure's step 1 asks for a README that follows the policy.
- control-tower's own README conforms:
  - badges: Validate and the latest release; the hand-typed ADR count and metrics format go;
  - `Layout` becomes `Contents`;
  - `Documentation` is new and takes the rows about documents out of the layout table;
  - an offline test checks that it has no shortfalls, as one does for `AGENTS.md`.
- CHANGELOG.

No other repository changes, and nothing is deployed: `check-live` runs by hand and changes no setting.

## Alternatives

- **A written rule only.** Nothing would notice drift, which is how the differences arose.
- **A check in each repository's CI.** It would hold every pull request to the standard, but costs ten pull requests and
  ten baselines for a document whose drift does no immediate harm. It can still be added: `shortfalls` is pure.
- **Free section names.** Only the title and the badges could then be checked.
- **Running CI on `main` in finance-tools and cap-tools** for the sake of a badge: extra Actions minutes to repeat checks the
  pull request already passed.

The change procedure (§7) says each repository enforces a shared standard in its own checks. ADR-0046 records that this
one is reported centrally instead, as ADR-0045 did for `AGENTS.md`.

## Testing

- `test/Readme.test.ts`: each shortfall on its own; a conforming README; images and headings in fenced code; several badges
  on one line; no badge with and without CI; own sections in between; `compare` with a new, an accepted and a fixed one.
- `test/Cli.test.ts`: `check-live` reports a new shortfall, prints an accepted one without counting it, reports a fixed one,
  and does not read the README of a repository that does not exist.
