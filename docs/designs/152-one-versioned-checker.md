# Design: one versioned checker per rule, used by every repository (#152)

- **Issue:** [#152](https://github.com/jan-ru/control-tower/issues/152), class Architectural
  ([change procedure](../procedures/change.md), §2)
- **Status:** approved by the owner 2026-12-16; plan: [152-one-versioned-checker-plan.md](152-one-versioned-checker-plan.md)
- **Builds on:** [ADR-0016](../adr/0016-feature-registry.md) (the registry and the citation format),
  [ADR-0025](../adr/0025-python-for-ci-and-cli-typescript-for-browser-and-github.md) (Python for anything run in CI)

## Problem

Two rules, the feature registry and spec-to-test citations, are checked by four implementations, and the repositories
that use control-tower's copy pin three different commits of it, by hand:

| Repository | How it checks today | Pin |
|---|---|---|
| control-tower | `scripts/features.py` (409 lines), the reference | `HEAD` |
| my-svelte-app | checks out control-tower, runs `features.py` (`ci.yml`) | `50c1199` |
| cap-tools | same (`code-quality.yml`) | `4b911ea` |
| businessglossary | same (`main.yml`) | `4b911ea` |
| infra | same (`ci.yml`) | `c59217a` |
| finance-tools | its own `feature_registry` (278 lines) and `spec_citations` (259 lines) check modules | none |
| a-bos-effect | its own `test/SpecCitations.test.ts` (180 lines), citations written `file > describe > test`, no `features.toml` | none |

An `actions/checkout` of another repository at a commit is not something Dependabot updates, so each pin moves only
when someone edits it.

The implementations also disagree, so "the rule" differs by repository:

| | `features.py` | finance-tools | a-bos-effect |
|---|---|---|---|
| Which specs | those `features.toml` links | every tracked `*/spec/*.md` and `*/spec.md` | every `spec/*.md` |
| Statement without a citation | reported, never fails | `untested` count is a ratchet: fails if it rises, and if it falls until `--fix` writes it | fails unless marked `untested` |
| Test id | `path::name::name` | `path::Class::test_x`, last name must start `test_`, a `[case]` suffix ignored | `file > describe > test` |

## Goal

1. One implementation of each rule: `scripts/features.py`. The other three are deleted.
2. Every repository runs a **released** version of it, referenced by its release tag, and Dependabot proposes the upgrades.
3. Repositories differ only in their `features.toml`, never in code.

## Design

### 1. control-tower publishes the checker as a composite action

A new `action.yml` at the root of control-tower (the action is `jan-ru/control-tower@<ref>`):

```yaml
name: Feature registry
description: Every tracked file is owned by a feature, every spec statement cites a test that exists (ADR-0016)
inputs:
  root: { description: The repository to check, default: "." }
runs:
  using: composite
  steps:
    - uses: actions/setup-python@<sha> # v7.1.0
      with: { python-version: "3.14" }
    - shell: bash
      run: python3 "$GITHUB_ACTION_PATH/scripts/features.py" --root "${{ inputs.root }}"
```

A consumer replaces its checkout, setup-python and run steps with one step:

```yaml
- uses: jan-ru/control-tower@<sha> # 2026.12.DD
```

control-tower is public, so private repositories (cap-tools, infra, finance-tools) can use it with no settings change.

**Why a composite action and not a reusable workflow:** a step slots into each repository's existing job, so every
check keeps the name its ruleset already requires (`Features` in cap-tools, `features` in infra, in
`github-config/src/Repos.ts`). A called reusable workflow reports as `<job> / <called job>`, so those required checks
would be renamed in `github-config` and on each repository at the same moment.

### 2. Releases

- control-tower gets **CalVer tags `YYYY.0M.0D`** (`2026.12.16`), the scheme jan-ru/.github and finance-tools already
  use, at most one a day. A tag versions the checker only (the collector, report and browser run from `main` and are not released), and
  gets a GitHub release whose notes say what the rule change is.
- A change that can make a passing repository fail (a stricter rule, a new required key) starts its release notes with
  **Breaking:**. The date carries no such signal, so the notes do; the consumer's Dependabot pull request runs the new
  rule before anyone merges it, so a break shows there either way.
- Dependabot bumps CalVer tags: my-svelte-app#270 moved `jan-ru/.github`'s release workflow from `2026.11.22` to
  `2026.12.08`, pinned by SHA with the tag as a comment, which is how consumers pin this action.
- The first tag is cut once the unification in §3 is merged.
- Each consumer gets a `github-actions` Dependabot entry (infra has none today) so the bump arrives as a pull request,
  and that pull request runs the new rule against the repository before anyone merges it.

### 3. One rule, written once

`features.py` absorbs what the others do that it does not, so nothing is lost when they are deleted:

1. **A spec that no feature links is still checked**, if it matches the registry's new optional `specs` globs (for
   finance-tools `["*/spec/*.md", "*/spec.md"]`, excluding a `README.md`). Today such a spec is silently unread.
2. **Python ids:** a trailing parametrize suffix (`[case]`) is ignored, and the last name must be a test (a `test_`
   function or a unittest method), as finance-tools requires.
3. **The untested-statement policy** (decision 1 below): one policy for every repository, with the number, if any,
   held in `features.toml`, so no repository carries a baseline file of its own.
4. The rule's statements move into [`docs/specs/feature-registry.md`](../specs/feature-registry.md), each citing its
   test in `scripts/test_features.py`; the consumers link to it instead of restating it.

### 4. Consumers move, one pull request each, after the first tag

| Repository | Change |
|---|---|
| my-svelte-app, cap-tools, businessglossary, infra | Replace the three steps with `uses: jan-ru/control-tower@<sha> # 2026.12.DD`; add Dependabot `github-actions` where missing (infra) |
| finance-tools | Add the step to the `Repo guards` job; set `specs` in `features.toml`; delete `scripts/checks/feature_registry.py`, `spec_citations.py`, their baseline and tests; a finance-tools ADR superseding ADR-132's checker part and recording the exception to #1115 (decision 2) |
| a-bos-effect | Adopt ADR-0016: add `features.toml`, rewrite the citations in `spec/` from `file > describe > test` to `file::describe::test` (a script, run once), delete `test/SpecCitations.test.ts`, add the step to CI |

Order: control-tower (§1 to §3, then the first tag), then the four simple consumers, then finance-tools, then a-bos-effect.
Each consumer pull request is green before the next starts, and none needs the others.

## Decisions for the owner

1. **What a statement with no test does to the build.** Options:
   - *Report only* (today's `features.py`): nothing stops the number of untested statements growing.
   - *Ratchet* (today's finance-tools): `features.toml` holds `untested = N`; more than N fails, fewer fails until N is
     lowered. A repository at 0 stays at 0; one with old gaps can only close them.
   - *Fail on any*: every statement needs a test now; finance-tools (and any repository with gaps) must test or delete
     its untested statements before it can move.

   **Recommended: ratchet.** It is the only one that forbids new gaps without blocking the move.
2. **finance-tools' "a check is a module, not a CI step" (#1115).** The shared checker is a CI step there, and
   `python scripts/checks.py` would no longer run these two rules locally (they run with
   `python3 ../control-tower/scripts/features.py --root .`, as in my-svelte-app). **Recommended:** accept that, in a
   finance-tools ADR. The alternative, a check module that downloads the pinned checker, adds network and a pin
   Dependabot cannot see.
3. **Version scheme** (decided 2026-12-16: CalVer, as in jan-ru/.github). Considered: semver `vX.Y.Z`, whose major
   number signals a break, and a combination; neither is taken, because one scheme across the owner's releases matters
   more than the break signal, which the release notes and the consumer's Dependabot run already give.

## Out of scope

- The other things consumers take from control-tower by convention (the metrics schema, the gitleaks action, which
  lives in jan-ru/.github).
- Indexing (`scripts/index.py`) and the browser, which read the same registries and do not change.
