---
status: Accepted
date: 2026-12-05
decision-makers: Jan-Ru Muller (sole maintainer)
---
# ADR-0012: Keep the repositories' settings and shared files as code here, with Alchemy for the settings

- **Proposed:** 2026-12-05, with the code in [`github-config/`](../../github-config/README.md).
- **Accepted:** 2026-12-09, by the owner.
- **Component:** `github-config/` (TypeScript, its own pnpm package), its CI job
  [`github-config.yml`](../../.github/workflows/github-config.yml), and jan-ru/.github's `SECURITY.md`

## Context

The maintainer's repositories share conventions that are written down in no single place. The security policy is
the clearest case: a public repository takes reports through GitHub's **Report a vulnerability** button, a private
one cannot have that button and points to the maintainer instead, and no policy gives an email address. Each of
nine repositories has its own `SECURITY.md`, jan-ru/.github has the account default, and nothing checks them. A check
on 2026-12-05 found that finance-tools, which is private, still offers the button, and that this repository has no
policy, so it shows the account default's button too (#27 adds one).

Repository settings are the same: nine repositories, each set by hand in GitHub's settings page.

This repository already observes the others (ADR-0001); it is the natural home for what describes them. The
maintainer is also learning Effect and Alchemy (jan-ru/a-bos-effect), and Alchemy v2 has a GitHub provider whose
`Repository` resource manages exactly these settings.

## Decision

1. **One config, `github-config/src/Repos.ts`,** names every managed repository and the settings managed for it:
   visibility, description, homepage, default branch, and whether a merged branch is deleted. The archived
   repositories (exact, analytics-dashboard) are listed only so that nobody manages them.
2. **Alchemy manages those settings.** `alchemy.run.ts` declares one `GitHub.Repository` per entry. A setting left
   out is not managed: Alchemy sends only what is declared. A repository is never deleted by the stack
   (`retain`, the resource's default).
3. **The shared files are generated from the same config.** `pnpm generate` writes jan-ru/.github's `SECURITY.md`;
   the convention itself lives in `Security.ts`. Each repository keeps its own `SECURITY.md`, with its own scope and
   details; the convention constrains only how a vulnerability is reported.
4. **`pnpm check-live` compares the live repositories with the config,** read-only: each setting a deploy would
   change, each policy that breaks the convention, private reporting turned off on a public repository, and
   jan-ru/.github's files that differ from what `generate` writes. It is the dry run: Alchemy's own plan, with an
   empty state, lists every repository as a "create" and only finds and adopts them during the deploy.
5. **Nothing applies itself.** CI only type-checks and tests `github-config/`, offline. The maintainer runs
   `check-live`, then `pnpm deploy`, on their own machine with their own token, and copies generated files into
   jan-ru/.github through a pull request there. Alchemy's state stays on that machine (`.alchemy/`, ignored by git).
6. **Versions are pinned exactly,** because Alchemy v2 is a beta: `alchemy` and `@alchemy.run/github`
   2.0.0-beta.88, `effect` 4.2.0, as in jan-ru/a-bos-effect.

## Consequences

- A change to a repository's settings becomes a pull request here, reviewed like code, and `check-live` shows what
  a deploy would do before it does it.
- Settings Alchemy does not cover are not managed here: private vulnerability reporting (no resource; `check-live`
  reports it), rulesets and branch protection (resources exist; not adopted yet).
- Alchemy is a beta. A breaking change means a pinned upgrade in one pull request; the settings in `Repos.ts` do not
  depend on it, and `check-live` does not use it.
- State lives on one machine. Losing it costs nothing: the next deploy with `--adopt` takes the repositories over
  again.

## Alternatives considered

- **Terraform or OpenTofu's GitHub provider.** Mature, but a second language and toolchain, and the point of this
  repository's TypeScript is to learn Effect and Alchemy.
- **A script that calls the REST API directly.** Smaller, but it would reimplement what the `Repository` resource
  already does (diffing, renames, adoption) without the plan/deploy split.
- **Generate every repository's whole `SECURITY.md`.** The repositories' policies differ for good reasons (releases,
  scope, data); a full template would flatten them. Checking the one rule they share keeps both.
