---
status: Accepted
date: 2026-12-22
decision-makers: Jan-Ru Muller (sole maintainer)
---
# ADR-0045: Every repository's AGENTS.md carries the shared rules, generated from one policy here

- **Proposed:** 2026-12-22, with #198 (epic #197)
- **Accepted:** 2026-12-22, by the owner's merge of #201.
- **Component:** `docs/policies/agents.md`, github-config's `Agents.ts`, `agents` command and `check-live`
- **Related:** [ADR-0012](0012-github-config-as-code.md) (generated shared files, `check-live`),
  [ADR-0020](0020-one-ruleset-on-every-default-branch.md) (`main.json`, generated the same way),
  [ADR-0016](0016-feature-registry.md)

## Context

The rules for working with agents lived in one machine's `~/.claude/CLAUDE.md`. Cloud sessions, other machines and
agents in GitHub Actions never see that file.

finance-tools' and my-svelte-app's `AGENTS.md` restate parts of the rules, each in different words.

Claude Code reads `CLAUDE.md` and pi reads `AGENTS.md`. One file under two names serves both.

## Decision

1. **The rules that hold in every repository are written once,** in `docs/policies/agents.md`.
2. **Every managed, unarchived repository's root `AGENTS.md` carries them** as a block between two markers, first
   after the title. A repository's own rules follow and may be stricter, never weaker.
3. **`CLAUDE.md` is a symlink to `AGENTS.md`.**
4. **`github-config agents <checkout>` writes the block.** A copy reaches a repository by a pull request there.
5. **`check-live` reports** a missing file, a missing or broken block, a block that differs, and a `CLAUDE.md` that is
   not a link to `AGENTS.md`.
6. **A repository may opt out with a reason** in `Repos.ts` (`agentsOptOut`). `check-live` names it as not checked.
7. **Three rules that so far held only in finance-tools are adopted account-wide,** and the policy cites this ADR for
   them: a new convention binds new code only (finance-tools ADR-083), a changed decision is a new ADR that
   supersedes the old one, and every suppression carries its reason.
8. **Nested `AGENTS.md` or `CLAUDE.md` files are the repository's own** and are not checked.

## Consequences

- Good: one edit here reaches every agent in every repository.
- Bad: each change to the policy needs one pull request per repository.
- Machine-only preferences stay in `~/.claude/CLAUDE.md`.

## Alternatives considered

- **A separate file imported with `@path`.** Other agents see only a link, not the rules.
- **Generating the whole `AGENTS.md` here.** A repository's guards would be edited away from the code they cite.
- **Symlinks only on the owner's machine.** Cloud and CI agents miss the rules.
