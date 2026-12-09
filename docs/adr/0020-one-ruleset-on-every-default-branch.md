---
status: Accepted
date: 2026-12-09
decision-makers: Jan-Ru Muller (sole maintainer)
---
# ADR-0020: One ruleset, declared in github-config, protects every repository's default branch

- **Proposed:** 2026-12-09, after the `ruleset` column in `pnpm matrix` (#55) showed four default branches without
  one.
- **Accepted:** 2026-12-09, by the maintainer, in #57.
- **Component:** [`github-config/`](../../github-config/README.md): `Repos.ts`, a new `Rulesets.ts`, `alchemy.run.ts`,
  `check-live`, `matrix` and `generate`
- **Extends:** [ADR-0012](0012-github-config-as-code.md), whose consequences left rulesets "not adopted yet".

## Context

On 2026-12-09 the nine managed repositories protect their default branch in five different ways, and four not at
all:

| Repository | Rulesets on the default branch | Merge methods | Bypass |
|---|---|---|---|
| finance-tools | `main`: deletion, force push, PR, 3 checks | merge, squash, rebase | none |
| cap-tools | `Basic_Rules`: deletion, force push; `main`: the same, PR, 14 checks | merge, squash, rebase | `Basic_Rules`: one repository role, always |
| my-svelte-app | `Basic_Rules`: deletion, force push; `Protect_main`: PR, 1 check | merge, squash, rebase | `Basic_Rules`: one, always |
| businessglossary | `Protect main`: deletion, force push, PR, 4 checks | merge only | none |
| control-tower | `Protect_main`: deletion, force push, PR, 1 check | squash only | none |
| a-bos-effect, .github, phd-research, syncdb | none | (any) | — |

Every check list is strict (the branch must be up to date) and no ruleset requires an approval: there is one
maintainer. Each ruleset was set by hand in GitHub's settings page. Two repositories also keep theirs as a file,
`.github/rulesets/main.json`: finance-tools, where ADR-051 makes it the floor and its `required_gates` check reads
it, and cap-tools, where it was restored by hand after a wrong file replaced it (cap-tools#260, #261, #264). Nothing
compares a file with the live ruleset, and nothing compares the repositories with each other.

`jan-ru` is a personal account. GitHub offers rulesets that span repositories only to an organization, so a ruleset
shared by every repository has to be one definition applied to each.

## Decision

1. **One ruleset per managed repository, named `main`,** targeting the default branch (`~DEFAULT_BRANCH`), enforced
   (`active`), defined once in `github-config/src/Rulesets.ts`. Its rules, the same everywhere:
   - the default branch cannot be deleted, and cannot be force-pushed;
   - every change arrives through a pull request, with no approval required (one maintainer), merged by **squash
     only**;
   - where the repository declares required checks, they must pass on a branch that is up to date with the default
     branch (strict);
   - **no bypass**, the maintainer and admins included: a broken check is fixed or re-run, never bypassed
     (finance-tools' ADR-051 already holds this).
2. **What differs per repository is only its required checks,** declared with the repository in `Repos.ts`, by the
   check's name as CI reports it. A repository with no CI (phd-research and syncdb today) declares none, and its
   ruleset has no required-checks rule.
3. **Squash only, in the repository settings too.** `Repos.ts` manages the merge buttons (`allowSquashMerge` on,
   `allowMergeCommit` and `allowRebaseMerge` off), so GitHub offers only the method the ruleset allows.
4. **github-config is the source.** `alchemy.run.ts` declares one `GitHub.Ruleset` per repository from (1) and (2),
   next to its `GitHub.Repository`. A repository that keeps a `.github/rulesets/main.json` gets it from `pnpm
   generate`, as jan-ru/.github gets its `SECURITY.md` (ADR-0012), and takes it through a pull request there; nobody
   edits it by hand. Any other ruleset on a default branch is deleted, so one ruleset decides.
5. **`check-live` compares the live ruleset with the declared one:** its presence, name, enforcement, every rule,
   the merge methods, the check names, strictness and bypass actors; and each generated `main.json` with what
   `generate` writes. `matrix`'s `ruleset` column becomes managed: a missing or extra ruleset is marked, like any
   setting a deploy would change.

## Consequences

- Good: every default branch carries the same protection, written once, and a difference shows in `check-live`
  before it matters. The four unprotected branches get it.
- Good: a change to the rules is one pull request here, and the `main.json` files cannot drift from it.
- Bad: no bypass means a broken required check blocks every merge in that repository until it is fixed; the
  `Basic_Rules` bypass in cap-tools and my-svelte-app goes away.
- Bad: businessglossary gives up merge commits, its history's style until now, and the repositories that allowed
  rebase merges give that up too.
- Bad: renaming a required CI job now needs a change here as well. The renaming pull request reports only the new
  name, so it cannot merge while the ruleset requires the old one: the `Repos.ts` change is deployed first, and the
  rename merged right after it, before any other pull request.
- Neutral: finance-tools' ADR-051 keeps its decision (the ruleset is the floor, `pr-status` the merge rule), but its
  file becomes generated here. finance-tools records that in an ADR of its own; its `required_gates` check keeps
  reading the file.
- Neutral: the first `pnpm deploy` adopts all nine repositories into Alchemy's state, not only their rulesets.
  ADR-0012's dry run applies: `check-live` must report nothing first, apart from the rulesets this ADR changes.
- Neutral: rulesets on a private repository need a paid plan, which the account already has (finance-tools,
  cap-tools and syncdb are private; the first two are enforced today).

## Considered options

- **Move the repositories to an organization,** for one ruleset that spans them. It would also change their URLs,
  the tokens, GitHub Pages and the Actions billing; far more than this needs.
- **Keep a `main.json` per repository as the source,** and only check them here. Nine files that each still have to be
  applied by hand, and two places to change one rule.
- **Apply the rulesets with a script against the REST API,** as was done for delete-merged-branches on 2026-12-09.
  Quicker for a one-off, but it is what ADR-0012 chose Alchemy to avoid: no plan, no state, no adoption.
- **Keep each repository's merge methods.** Smaller change, but "the same ruleset" would then differ in one rule per
  repository; squash keeps `main`'s history one commit per pull request everywhere.
