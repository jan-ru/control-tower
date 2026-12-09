# ADR-0020: one ruleset on every default branch — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** github-config declares, applies, generates and checks one ruleset named `main` on every managed repository's default branch, with squash-only merge buttons, as ADR-0020 decides.

**Architecture:** A new pure module `src/Rulesets.ts` holds the one ruleset definition and renders it two ways: as GitHub's REST JSON (for generated `main.json` files and for comparing with the live ruleset) and as Alchemy `RulesetProps` (for `alchemy.run.ts`). `Repos.ts` gains each repository's required checks and which repositories keep a `main.json`. `GitHub.ts` reads the merge buttons and the live ruleset. `Settings.ts` makes the merge buttons and the ruleset column managed. `Cli.ts` generates the `main.json` files and `check-live` compares rulesets and generated files.

**Tech Stack:** TypeScript (Node 22 type stripping, `node src/bin.ts`), Effect 4.2.0, Alchemy 2.0.0-beta.88 with `@alchemy.run/github`, Vitest with `@effect/vitest`, pnpm 12.26.0.

**Spec:** [`docs/adr/0020-one-ruleset-on-every-default-branch.md`](../../adr/0020-one-ruleset-on-every-default-branch.md) (Accepted). Background: [ADR-0012](../../adr/0012-github-config-as-code.md).

## Global Constraints

- Run every command from `github-config/` on **Node 22**, the version its CI pins (`.github/workflows/github-config.yml`), and the pinned pnpm, through npx: `npx -y -p node@22 -p pnpm@12.26.0 -c '<command>'`. Never use the machine's default Node.
- The gate is `pnpm -s check` (type-check, then every test). One file: `pnpm -s exec vitest run test/<File>.test.ts`.
- **No new dependencies.** Versions stay pinned exactly: `alchemy` and `@alchemy.run/github` 2.0.0-beta.88, `effect` 4.2.0.
- Tests are **offline**: GitHub is a fake `Reader` layer. Nothing in a test reads the network.
- Every new assertion is proven by mutation: change the line it is about, see the test fail, restore.
- **Nothing in Tasks 1–4 writes to GitHub.** `pnpm deploy`, deleting a ruleset, and pull requests in other repositories are Tasks 5–7, run by the orchestrator, each after the maintainer's go-ahead.
- The ruleset, verbatim from ADR-0020 decision 1: named `main`, target `branch`, `~DEFAULT_BRANCH`, `active`; rules `deletion`, `non_fast_forward`, `pull_request` (0 approvals, **squash only**), and, where the repository declares checks, `required_status_checks` (strict); **no bypass actors**.
- Required checks are pinned to the GitHub Actions app, integration id `15368` (finance-tools' `main.json` already does this).
- Commit messages end with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`. Never commit to local `main`; the branch is `feat/adr-0020-rulesets`.

## File structure

| File | Change | Responsibility |
|---|---|---|
| `github-config/src/Rulesets.ts` | create | The one ruleset: `declared`, `alchemyProps`, `differences`, `render`. Pure. |
| `github-config/src/Repos.ts` | modify | `requiredChecks` and `rulesetFile` per repository; `MERGE_BUTTONS`. |
| `github-config/src/GitHub.ts` | modify | `LiveSettings` gains the three merge buttons; `Reader.ruleset(repo, name)`. |
| `github-config/src/Settings.ts` | modify | Three merge-button columns; the ruleset column becomes managed. |
| `github-config/src/Cli.ts` | modify | `generatedFiles` (SECURITY.md and each `main.json`); `check-live` compares rulesets and generated files. |
| `github-config/alchemy.run.ts` | modify | Merge buttons on each `GitHub.Repository`; one `GitHub.Ruleset` per repository. |
| `github-config/README.md` | modify | The ruleset, `generate`'s new output, the layout row. |
| `github-config/test/Rulesets.test.ts` | create | `declared`, `alchemyProps`, `differences`, `render`. |
| `github-config/test/{Settings,Matrix,Cli}.test.ts` | modify | Fixtures gain the new fields; tests for the new columns and findings. |

---

### Task 1: The ruleset, written once (`Rulesets.ts`, `Repos.ts`)

**Files:**
- Create: `github-config/src/Rulesets.ts`
- Modify: `github-config/src/Repos.ts` (the `Settings` interface and every `managed` entry)
- Test: `github-config/test/Rulesets.test.ts`

**Interfaces:**
- Consumes: `Settings`, `managed`, `OWNER` from `Repos.ts`; `type RulesetProps` from `@alchemy.run/github`.
- Produces:
  - `Repos.ts`: `Settings.requiredChecks: ReadonlyArray<string>`, `Settings.rulesetFile?: true`, `export const MERGE_BUTTONS = { allowSquashMerge: true, allowMergeCommit: false, allowRebaseMerge: false } as const`.
  - `Rulesets.ts`: `RULESET = "main"`, `ACTIONS_APP_ID = 15368`, `RULESET_FILE = ".github/rulesets/main.json"`, `interface Rule`, `interface RulesetJson`, `declared(repo: Settings): RulesetJson`, `alchemyProps(repo: Settings): RulesetProps`, `differences(want: RulesetJson, live: unknown): ReadonlyArray<string>`, `render(ruleset: RulesetJson): string`.

- [ ] **Step 1: Add the fields to `Repos.ts`**

In the `Settings` interface, after `deleteBranchOnMerge`, add:

```ts
  /**
   * The checks the default branch's ruleset requires, by the name CI reports (ADR-0020).
   * Empty for a repository without CI: its ruleset then has no required-checks rule.
   */
  readonly requiredChecks: ReadonlyArray<string>
  /** The repository keeps its ruleset as `.github/rulesets/main.json`, which `generate` writes. */
  readonly rulesetFile?: true
```

After the `Settings` interface, add:

```ts
/** Squash only, as the ruleset allows (ADR-0020 decision 3): GitHub then offers no other button. */
export const MERGE_BUTTONS = { allowSquashMerge: true, allowMergeCommit: false, allowRebaseMerge: false } as const
```

Add `requiredChecks` to every entry of `managed`, and `rulesetFile: true` to two. These are the check names CI reports today (read from the live rulesets and the latest merged pull requests on 2026-12-09):

| Entry | Add |
|---|---|
| `a-bos-effect` | `requiredChecks: ["check"]` |
| `my-svelte-app` | `requiredChecks: ["test"]` |
| `.github` | `requiredChecks: ["test", "actionlint"]` |
| `businessglossary` | `requiredChecks: ["test (3.13)", "test (3.14)", "test (3.15)", "secrets"]` |
| `phd-research` | `requiredChecks: []` |
| `finance-tools` | `requiredChecks: ["QA gate", "Repo guards gate", "Quality checks gate"], rulesetFile: true` |
| `cap-tools` | `requiredChecks: ["Maintainability Index", "ESLint", "TypeScript build (duck_ui5)", "TypeScript build (archi_bpmn)", "TypeScript build (cap_aas)", "TypeScript build (cap_oclif_keycloack)", "Tests (cap_aas)", "Data checks (cap_cds_fiori)", "Features", "Quality docs", "Tests (confluence_structure)", "Tests (analytics-core)", "wdi5 UI tests (cap_cds_fiori)", "Secrets (gitleaks)"], rulesetFile: true` |
| `control-tower` | `requiredChecks: ["validate"]` |
| `syncdb` | `requiredChecks: []` |

Also add `requiredChecks: []` to the `demo` fixtures in `test/Matrix.test.ts` (`const demo: Settings = { ... }`) and `test/Settings.test.ts` (`const declared`), so the type-check passes. If the type-check names any other `Settings` literal, give it `requiredChecks: []` too.

- [ ] **Step 2: Write the failing tests** — create `github-config/test/Rulesets.test.ts`:

```ts
/** The one ruleset of ADR-0020: as GitHub's JSON, as Alchemy props, and compared with a live one. */
import { describe, expect, it } from "vitest"
import { managed, type Settings } from "../src/Repos.ts"
import * as Rulesets from "../src/Rulesets.ts"

const withChecks: Settings = {
  name: "demo",
  visibility: "public",
  defaultBranch: "main",
  deleteBranchOnMerge: true,
  requiredChecks: ["test", "lint"]
}
const withoutChecks: Settings = { ...withChecks, requiredChecks: [] }

/** A live ruleset as GitHub returns it: the declared one plus fields and parameters ADR-0020 does not decide. */
const asGitHubReturns = (repo: Settings) => {
  const json = Rulesets.declared(repo)
  return {
    id: 7,
    source: "jan-ru/demo",
    source_type: "Repository",
    node_id: "RRS_x",
    created_at: "2026-12-09T00:00:00Z",
    ...json,
    rules: json.rules.map((rule) =>
      rule.type === "required_status_checks"
        ? { ...rule, parameters: { ...rule.parameters, do_not_enforce_on_create: false } }
        : rule
    )
  }
}

describe("declared", () => {
  it("is the ruleset ADR-0020 decides, with the repository's checks pinned to GitHub Actions", () => {
    expect(Rulesets.declared(withChecks)).toEqual({
      name: "main",
      target: "branch",
      enforcement: "active",
      conditions: { ref_name: { include: ["~DEFAULT_BRANCH"], exclude: [] } },
      bypass_actors: [],
      rules: [
        { type: "deletion" },
        { type: "non_fast_forward" },
        {
          type: "pull_request",
          parameters: {
            required_approving_review_count: 0,
            dismiss_stale_reviews_on_push: false,
            require_code_owner_review: false,
            require_last_push_approval: false,
            required_review_thread_resolution: false,
            require_extra_approval_for_unattributed_changes: false,
            allowed_merge_methods: ["squash"]
          }
        },
        {
          type: "required_status_checks",
          parameters: {
            strict_required_status_checks_policy: true,
            required_status_checks: [
              { context: "test", integration_id: 15368 },
              { context: "lint", integration_id: 15368 }
            ]
          }
        }
      ]
    })
  })

  it("has no required-checks rule for a repository without checks", () => {
    expect(Rulesets.declared(withoutChecks).rules.map((r) => r.type)).toEqual([
      "deletion",
      "non_fast_forward",
      "pull_request"
    ])
  })
})

describe("alchemyProps", () => {
  it("says what declared says, in Alchemy's names", () => {
    expect(Rulesets.alchemyProps(withChecks)).toEqual({
      owner: "jan-ru",
      repository: "demo",
      name: "main",
      target: "branch",
      enforcement: "active",
      conditions: { include: ["~DEFAULT_BRANCH"], exclude: [] },
      bypassActors: [],
      deletion: true,
      nonFastForward: true,
      pullRequest: {
        requiredApprovingReviewCount: 0,
        dismissStaleReviewsOnPush: false,
        requireCodeOwnerReview: false,
        requireLastPushApproval: false,
        requiredReviewThreadResolution: false,
        requireExtraApprovalForUnattributedChanges: false,
        allowedMergeMethods: ["squash"]
      },
      requiredStatusChecks: {
        checks: [{ context: "test", integrationId: 15368 }, { context: "lint", integrationId: 15368 }],
        strictRequiredStatusChecksPolicy: true
      }
    })
  })

  it("leaves out the required checks for a repository without them", () => {
    expect(Rulesets.alchemyProps(withoutChecks)).not.toHaveProperty("requiredStatusChecks")
  })
})

describe("differences", () => {
  it("is empty for the declared ruleset as GitHub returns it", () => {
    expect(Rulesets.differences(Rulesets.declared(withChecks), asGitHubReturns(withChecks))).toEqual([])
  })

  it("ignores the order of the required checks", () => {
    const live = asGitHubReturns({ ...withChecks, requiredChecks: ["lint", "test"] })
    expect(Rulesets.differences(Rulesets.declared(withChecks), live)).toEqual([])
  })

  it("reports a missing ruleset", () => {
    expect(Rulesets.differences(Rulesets.declared(withChecks), undefined)).toEqual([
      "no ruleset \"main\" on the default branch"
    ])
  })

  it("names each setting that differs, with the live and the wanted value", () => {
    const live = {
      ...asGitHubReturns(withChecks),
      enforcement: "evaluate",
      bypass_actors: [{ actor_id: 5, actor_type: "RepositoryRole", bypass_mode: "always" }]
    }
    expect(Rulesets.differences(Rulesets.declared(withChecks), live)).toEqual([
      "enforcement: \"evaluate\" → \"active\"",
      "bypass actors: [{\"actor_id\":5,\"actor_type\":\"RepositoryRole\",\"bypass_mode\":\"always\"}] → []"
    ])
  })

  it("names a rule parameter that differs, a missing rule and an undeclared one", () => {
    const want = Rulesets.declared(withChecks)
    const live = {
      ...asGitHubReturns(withChecks),
      rules: [
        { type: "non_fast_forward" },
        {
          type: "pull_request",
          parameters: { ...want.rules[2]!.parameters, allowed_merge_methods: ["merge", "squash", "rebase"] }
        },
        want.rules[3]!,
        { type: "required_linear_history" }
      ]
    }
    expect(Rulesets.differences(want, live)).toEqual([
      "rule deletion: missing",
      "rule pull_request allowed_merge_methods: [\"merge\",\"squash\",\"rebase\"] → [\"squash\"]",
      "rule required_linear_history: not declared"
    ])
  })

  it("reports a required check that is not declared", () => {
    const live = asGitHubReturns({ ...withChecks, requiredChecks: ["test", "lint", "old"] })
    expect(Rulesets.differences(Rulesets.declared(withChecks), live)).toEqual([
      "rule required_status_checks required_status_checks: " +
      "[{\"context\":\"test\",\"integration_id\":15368},{\"context\":\"lint\",\"integration_id\":15368}," +
      "{\"context\":\"old\",\"integration_id\":15368}] → " +
      "[{\"context\":\"test\",\"integration_id\":15368},{\"context\":\"lint\",\"integration_id\":15368}]"
    ])
  })
})

describe("render", () => {
  it("is the JSON GitHub imports, indented, with a final newline", () => {
    const text = Rulesets.render(Rulesets.declared(withoutChecks))
    expect(JSON.parse(text)).toEqual(Rulesets.declared(withoutChecks))
    expect(text.endsWith("}\n")).toBe(true)
    expect(text.split("\n")[1]).toBe("  \"name\": \"main\",")
  })
})

describe("the managed repositories", () => {
  it("each declare their checks, and only finance-tools and cap-tools keep a main.json", () => {
    expect(managed.every((r) => Array.isArray(r.requiredChecks))).toBe(true)
    expect(managed.filter((r) => r.rulesetFile).map((r) => r.name)).toEqual(["finance-tools", "cap-tools"])
  })
})
```

- [ ] **Step 3: Run the tests to see them fail**

Run: `npx -y -p node@22 -p pnpm@12.26.0 -c 'pnpm -s exec vitest run test/Rulesets.test.ts'`
Expected: FAIL, `Cannot find module '../src/Rulesets.ts'` (or every test failing on the missing exports).

- [ ] **Step 4: Write `github-config/src/Rulesets.ts`**

```ts
/**
 * The one ruleset on every managed repository's default branch (ADR-0020), written once.
 *
 * `declared` is the ruleset in GitHub's REST shape: what `generate` writes as a repository's
 * `.github/rulesets/main.json`, and what `check-live` compares the live ruleset with.
 * `alchemyProps` is the same ruleset in `@alchemy.run/github`'s names, for `alchemy.run.ts`.
 * Pure: nothing here reads or writes GitHub.
 */
import type { RulesetProps } from "@alchemy.run/github"
import { OWNER, type Settings } from "./Repos.ts"

/** The ruleset's name. Alchemy adopts a live ruleset by name, so the existing `main` ones are updated in place. */
export const RULESET = "main"

/** The GitHub Actions app: a required check pinned to it cannot be met by another app's status. */
export const ACTIONS_APP_ID = 15368

/** Where a repository that keeps its ruleset as a file has it. */
export const RULESET_FILE = ".github/rulesets/main.json"

export interface Rule {
  readonly type: string
  readonly parameters?: Readonly<Record<string, unknown>>
}

/** A ruleset in GitHub's REST shape, with the fields ADR-0020 decides, in a fixed order. */
export interface RulesetJson {
  readonly name: string
  readonly target: "branch"
  readonly enforcement: "active"
  readonly conditions: {
    readonly ref_name: { readonly include: ReadonlyArray<string>; readonly exclude: ReadonlyArray<string> }
  }
  readonly bypass_actors: ReadonlyArray<unknown>
  readonly rules: ReadonlyArray<Rule>
}

const PULL_REQUEST = {
  required_approving_review_count: 0,
  dismiss_stale_reviews_on_push: false,
  require_code_owner_review: false,
  require_last_push_approval: false,
  required_review_thread_resolution: false,
  require_extra_approval_for_unattributed_changes: false,
  allowed_merge_methods: ["squash"]
} as const

/** The ruleset for `repo`: the same everywhere but for its required checks (ADR-0020 decisions 1 and 2). */
export const declared = (repo: Settings): RulesetJson => ({
  name: RULESET,
  target: "branch",
  enforcement: "active",
  conditions: { ref_name: { include: ["~DEFAULT_BRANCH"], exclude: [] } },
  bypass_actors: [],
  rules: [
    { type: "deletion" },
    { type: "non_fast_forward" },
    { type: "pull_request", parameters: PULL_REQUEST },
    ...(repo.requiredChecks.length === 0 ? [] : [{
      type: "required_status_checks",
      parameters: {
        strict_required_status_checks_policy: true,
        required_status_checks: repo.requiredChecks.map((context) => ({ context, integration_id: ACTIONS_APP_ID }))
      }
    }])
  ]
})

/** The same ruleset as `GitHub.Ruleset` props. Alchemy defaults the extra-approval flag to true, so it is set. */
export const alchemyProps = (repo: Settings): RulesetProps => ({
  owner: OWNER,
  repository: repo.name,
  name: RULESET,
  target: "branch",
  enforcement: "active",
  conditions: { include: ["~DEFAULT_BRANCH"], exclude: [] },
  bypassActors: [],
  deletion: true,
  nonFastForward: true,
  pullRequest: {
    requiredApprovingReviewCount: PULL_REQUEST.required_approving_review_count,
    dismissStaleReviewsOnPush: PULL_REQUEST.dismiss_stale_reviews_on_push,
    requireCodeOwnerReview: PULL_REQUEST.require_code_owner_review,
    requireLastPushApproval: PULL_REQUEST.require_last_push_approval,
    requiredReviewThreadResolution: PULL_REQUEST.required_review_thread_resolution,
    requireExtraApprovalForUnattributedChanges: PULL_REQUEST.require_extra_approval_for_unattributed_changes,
    allowedMergeMethods: [...PULL_REQUEST.allowed_merge_methods]
  },
  ...(repo.requiredChecks.length === 0 ? {} : {
    requiredStatusChecks: {
      checks: repo.requiredChecks.map((context) => ({ context, integrationId: ACTIONS_APP_ID })),
      strictRequiredStatusChecksPolicy: true
    }
  })
})

const record = (value: unknown): Readonly<Record<string, unknown>> =>
  typeof value === "object" && value !== null && !Array.isArray(value) ? value as Record<string, unknown> : {}

const json = (value: unknown): string => JSON.stringify(value) ?? "undefined"

/** Required checks as one comparable string, whatever their order. */
const checksKey = (value: unknown): string =>
  json(
    (Array.isArray(value) ? value : [])
      .map((check) => `${String(record(check)["context"])}@${String(record(check)["integration_id"] ?? "")}`)
      .sort()
  )

/**
 * Each way the live ruleset (as `GET /repos/{owner}/{repo}/rulesets/{id}` returns it) differs from
 * `want`, as `what: live → wanted`. Only what ADR-0020 decides is compared: a rule's parameter that
 * `want` does not name, and fields such as `id` or `created_at`, are not.
 */
export const differences = (want: RulesetJson, live: unknown): ReadonlyArray<string> => {
  if (live === undefined) return [`no ruleset ${json(want.name)} on the default branch`]
  const found: Array<string> = []
  const compare = (what: string, now: unknown, wanted: unknown, same = json(now) === json(wanted)) => {
    if (!same) found.push(`${what}: ${json(now)} → ${json(wanted)}`)
  }
  const ruleset = record(live)
  compare("target", ruleset["target"], want.target)
  compare("enforcement", ruleset["enforcement"], want.enforcement)
  const refName = record(record(ruleset["conditions"])["ref_name"])
  compare("branches", { include: refName["include"] ?? [], exclude: refName["exclude"] ?? [] }, want.conditions.ref_name)
  compare("bypass actors", ruleset["bypass_actors"] ?? [], want.bypass_actors)

  const liveRules = new Map(
    (Array.isArray(ruleset["rules"]) ? ruleset["rules"] : []).map((rule) => [
      String(record(rule)["type"]),
      record(record(rule)["parameters"])
    ])
  )
  for (const rule of want.rules) {
    const now = liveRules.get(rule.type)
    if (now === undefined) {
      found.push(`rule ${rule.type}: missing`)
      continue
    }
    for (const [key, wanted] of Object.entries(rule.parameters ?? {})) {
      const same = key === "required_status_checks" ? checksKey(now[key]) === checksKey(wanted) : undefined
      compare(`rule ${rule.type} ${key}`, now[key], wanted, same)
    }
  }
  for (const type of liveRules.keys()) {
    if (!want.rules.some((rule) => rule.type === type)) found.push(`rule ${type}: not declared`)
  }
  return found
}

/** The ruleset as the file `generate` writes: GitHub's import format, two-space indented. */
export const render = (ruleset: RulesetJson): string => `${JSON.stringify(ruleset, null, 2)}\n`
```

Note on `compare`'s fourth parameter: when it is `undefined` the default (`json(now) === json(wanted)`) applies; for the check list it is the order-blind comparison.

- [ ] **Step 5: Run the tests to see them pass**

Run: `npx -y -p node@22 -p pnpm@12.26.0 -c 'pnpm -s exec vitest run test/Rulesets.test.ts'`
Expected: PASS, 13 tests.

Then the gate: `npx -y -p node@22 -p pnpm@12.26.0 -c 'pnpm -s check'`. Expected: type-check clean, all tests pass.

- [ ] **Step 6: Prove the tests by mutation** (restore each change after)

| Mutation in `Rulesets.ts` | Must fail |
|---|---|
| `allowed_merge_methods: ["squash"]` → `["squash", "merge"]` | `declared … ADR-0020 decides` |
| drop `.sort()` in `checksKey` | `ignores the order of the required checks` |
| `require_extra_approval_for_unattributed_changes: false` → `true` | `declared …` and `alchemyProps …` |
| delete the `not declared` loop | `names a rule parameter that differs, a missing rule and an undeclared one` |
| `compare("bypass actors", …)` line deleted | `names each setting that differs …` |

- [ ] **Step 7: Commit**

```bash
git add github-config/src/Rulesets.ts github-config/src/Repos.ts github-config/test/Rulesets.test.ts github-config/test/Matrix.test.ts github-config/test/Settings.test.ts
git commit -m "github-config: the one ruleset of ADR-0020, as GitHub JSON and Alchemy props

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 2: Read and show the merge buttons and the ruleset (`GitHub.ts`, `Settings.ts`)

**Files:**
- Modify: `github-config/src/GitHub.ts` (`LiveSettings`, `Reader`, the live reader)
- Modify: `github-config/src/Settings.ts` (`columns`)
- Test: `github-config/test/Settings.test.ts`, `github-config/test/Matrix.test.ts`, `github-config/test/Cli.test.ts` (fixtures only in this task)

**Interfaces:**
- Consumes: `RULESET` from `Rulesets.ts`; `MERGE_BUTTONS` from `Repos.ts`.
- Produces:
  - `LiveSettings.allowSquashMerge: boolean`, `LiveSettings.allowMergeCommit: boolean`, `LiveSettings.allowRebaseMerge: boolean`.
  - `Reader.ruleset: (repo: string, name: string) => Effect.Effect<unknown | undefined, GitHubError>`: the full ruleset named `name` on `repo` as `GET /repos/{owner}/{repo}/rulesets/{id}` returns it, or `undefined` if there is none.
  - Columns, in this order: visibility, branch, delete merged, **squash**, **merge**, **rebase**, description, homepage, archived, ruleset. The ruleset column (`name: "default branch rulesets"`) now declares `RULESET` and is marked when the live names differ.

- [ ] **Step 1: Update the test fixtures and write the failing tests**

In `test/Settings.test.ts`, `test/Matrix.test.ts` and `test/Cli.test.ts`, every `LiveSettings` literal (`const live` in the first two, `liveOf` in `Cli.test.ts`) gains:

```ts
    allowSquashMerge: true,
    allowMergeCommit: false,
    allowRebaseMerge: false,
```

and its `defaultBranchRulesets: []` becomes `defaultBranchRulesets: ["main"]`, so a conforming repository is one with the ruleset.

Every fake `Reader` (the `conforming` reader in `Cli.test.ts`, the reader in `Matrix.test.ts`'s `liveMatrix` test) gains `ruleset: () => Effect.succeed(undefined),` for now; Task 3 gives `Cli.test.ts` a real one.

In `test/Settings.test.ts`, replace the test `never reports the default branch's rulesets, which are shown and not managed` with:

```ts
  it("reports a default branch protected by anything but the one ruleset", () => {
    expect(differences(declared, { ...live, defaultBranchRulesets: ["Basic_Rules", "main"] })).toEqual([
      "default branch rulesets: \"Basic_Rules, main\" → \"main\""
    ])
  })

  it("reports a merge button the config turns off", () => {
    expect(differences(declared, { ...live, allowMergeCommit: true })).toEqual(["merge commit: true → false"])
  })
```

In `test/Matrix.test.ts`, replace the test `shows the default branch's rulesets by name, unmarked: they are not managed` with:

```ts
  it("marks a default branch protected by anything but the one ruleset", () => {
    const m = Matrix.fromLive([[demo, { ...live, defaultBranchRulesets: ["Basic_Rules", "Protect_main"] }]])
    const i = m.columns.findIndex((c) => c.name === "default branch rulesets")
    expect(m.columns[i]!.header).toBe("ruleset")
    expect(m.rows[0]!.cells[i]).toEqual({ shown: "Basic_Rules, Protect_main", declared: "main", differs: true })
    expect(Matrix.changes(m)).toBe(1)
  })
```

and in the `render` test, replace the expected table (the `expect(text).toBe([...].join("\n"))` array) with exactly:

```ts
    expect(text).toBe([
      "repository  visibility  branch  delete merged  squash  merge  rebase  description  homepage  archived  ruleset",
      "----------  ----------  ------  -------------  ------  -----  ------  -----------  --------  --------  -------",
      "demo        public      main    no *           yes     no     no      Live only    -         no        main",
      "gone *      public      main    yes            yes     no     no      -            -         no        main",
      "",
      "Live from GitHub. * differs from Repos.ts; a deploy would change:",
      "  jan-ru/demo: delete branch on merge: false → true",
      "  jan-ru/gone: does not exist; a deploy would create it"
    ].join("\n"))
```

- [ ] **Step 2: Run the tests to see them fail**

Run: `npx -y -p node@22 -p pnpm@12.26.0 -c 'pnpm -s check'`
Expected: FAIL. The type-check fails first: the `LiveSettings` literals have properties the type lacks (`allowSquashMerge`), and the readers have `ruleset`.

- [ ] **Step 3: Implement in `GitHub.ts`**

In `LiveSettings`, after `archived`, add:

```ts
  /** The merge buttons GitHub offers on a pull request. */
  readonly allowSquashMerge: boolean
  readonly allowMergeCommit: boolean
  readonly allowRebaseMerge: boolean
```

In `Reader`, add:

```ts
  /** The ruleset named `name` on `repo`, as GitHub returns it, or `undefined` if there is none. */
  readonly ruleset: (repo: string, name: string) => Effect.Effect<unknown | undefined, GitHubError>
```

In the live reader's `settings`, add to the returned object (after `archived`):

```ts
          allowSquashMerge: body["allow_squash_merge"] === true,
          allowMergeCommit: body["allow_merge_commit"] === true,
          allowRebaseMerge: body["allow_rebase_merge"] === true,
```

and add a `ruleset` method beside `file` and `privateReporting`:

```ts
    ruleset: (repo, name) =>
      Effect.gen(function*() {
        const listed = (yield* json(`${repo}'s rulesets`, `${repo}/rulesets?includes_parents=false&per_page=100`)) as
          ReadonlyArray<Ruleset>
        const match = listed.find((r) => r.name === name)
        if (match === undefined || typeof match.id !== "number") return undefined
        return yield* json(`${repo}'s ruleset ${name}`, `${repo}/rulesets/${match.id}`)
      }),
```

(`json` and the `Ruleset` interface already exist in `GitHub.ts` from #55.)

- [ ] **Step 4: Implement in `Settings.ts`**

Add the imports:

```ts
import { MERGE_BUTTONS, type Settings } from "./Repos.ts"
import { RULESET } from "./Rulesets.ts"
```

(replacing the existing `import type { Settings } from "./Repos.ts"`). After the `delete branch on merge` column, add:

```ts
  // Squash only (ADR-0020 decision 3): the same for every repository, so declared here, not per entry.
  {
    name: "squash merge",
    header: "squash",
    live: (l) => l.allowSquashMerge,
    declared: () => MERGE_BUTTONS.allowSquashMerge
  },
  {
    name: "merge commit",
    header: "merge",
    live: (l) => l.allowMergeCommit,
    declared: () => MERGE_BUTTONS.allowMergeCommit
  },
  {
    name: "rebase merge",
    header: "rebase",
    live: (l) => l.allowRebaseMerge,
    declared: () => MERGE_BUTTONS.allowRebaseMerge
  },
```

and replace the ruleset column (and its comment) with:

```ts
  // One ruleset, `main`, on every default branch (ADR-0020): any other set of names is marked.
  {
    name: "default branch rulesets",
    header: "ruleset",
    live: (l) => l.defaultBranchRulesets.join(", "),
    declared: () => RULESET
  }
```

- [ ] **Step 5: Run the tests to see them pass**

Run: `npx -y -p node@22 -p pnpm@12.26.0 -c 'pnpm -s check'`
Expected: type-check clean, all tests pass. If the `render` table differs only in spacing, the expected table above is wrong, not the code: compare column by column (each column is as wide as its widest cell, joined by two spaces, the line's end trimmed), fix the expectation, and say so in the commit message.

- [ ] **Step 6: Prove the tests by mutation** (restore each change after)

| Mutation | Must fail |
|---|---|
| `GitHub.ts`: nothing to mutate offline (the live reader is not tested); instead, in `Settings.ts` change the `merge commit` column's `declared` to `() => true` | `reports a merge button the config turns off` |
| `Settings.ts`: ruleset column `declared: () => RULESET` → `declared: (_d, l) => l?.defaultBranchRulesets.join(", ") ?? null` (the old unmanaged form) | `reports a default branch protected by anything but the one ruleset`, `marks a default branch …` |

- [ ] **Step 7: Commit**

```bash
git add github-config/src/GitHub.ts github-config/src/Settings.ts github-config/test
git commit -m "github-config: merge buttons and the one ruleset are managed settings

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 3: Generate each `main.json`; `check-live` compares rulesets and generated files (`Cli.ts`)

**Files:**
- Modify: `github-config/src/Cli.ts`
- Test: `github-config/test/Cli.test.ts`

**Interfaces:**
- Consumes: `declared`, `differences`, `render`, `RULESET`, `RULESET_FILE` from `Rulesets.ts`; `Reader.ruleset` from Task 2; `managed[].rulesetFile` from Task 1.
- Produces: `generatedFiles(owner: string): ReadonlyArray<readonly [repo: string, path: string, text: string]>` (replaces `dotGithubFiles`); `findings` now also holds ruleset and generated-file findings.

- [ ] **Step 1: Write the failing tests**

In `test/Cli.test.ts`:

Replace the import of `dotGithubFiles` with `generatedFiles`, and add `import * as Rulesets from "../src/Rulesets.ts"`.

Make the `conforming` reader return each repository's declared ruleset and the generated `main.json` files:

```ts
const conforming: Reader = {
  settings: (repo) => Effect.succeed(liveOf(repo)),
  file: (repo, path) =>
    Effect.succeed(
      path === Rulesets.RULESET_FILE
        ? managed.find((m) => m.name === repo)?.rulesetFile
          ? Rulesets.render(Rulesets.declared(managed.find((m) => m.name === repo)!))
          : undefined
        : path !== "SECURITY.md"
        ? undefined
        : repo === ".github"
        ? accountDefault("jan-ru")
        : managed.find((m) => m.name === repo)?.visibility === "private"
        ? "Tell @jan-ru directly."
        : undefined
    ),
  privateReporting: () => Effect.succeed(true),
  ruleset: (repo) => Effect.succeed(Rulesets.declared(managed.find((m) => m.name === repo)!))
}
```

Add, inside `describe("check-live", ...)`:

```ts
  it.effect("reports a repository whose ruleset differs, and one without it", () =>
    Effect.gen(function*() {
      const found = yield* run({
        ...conforming,
        ruleset: (repo) =>
          repo === "syncdb"
            ? Effect.succeed(undefined)
            : repo === "cap-tools"
            ? Effect.succeed({ ...Rulesets.declared(managed.find((m) => m.name === repo)!), enforcement: "evaluate" })
            : conforming.ruleset(repo, Rulesets.RULESET)
      })
      expect(found).toEqual([
        { repository: "cap-tools", problem: "ruleset main: enforcement: \"evaluate\" → \"active\"" },
        { repository: "syncdb", problem: "ruleset main: no ruleset \"main\" on the default branch" }
      ])
    }))

  it.effect("reports a main.json that differs from what generate writes", () =>
    Effect.gen(function*() {
      const found = yield* run({
        ...conforming,
        file: (repo, path) =>
          repo === "finance-tools" && path === Rulesets.RULESET_FILE ? Effect.succeed("{}\n") : conforming.file(repo, path)
      })
      expect(found).toEqual([
        { repository: "finance-tools", problem: ".github/rulesets/main.json differs from what generate writes" }
      ])
    }))
```

Replace the `generate` test with:

```ts
describe("generate", () => {
  it("writes jan-ru/.github's SECURITY.md and each kept ruleset file, from the one template", () => {
    expect(generatedFiles("jan-ru")).toEqual([
      [".github", "SECURITY.md", accountDefault("jan-ru")],
      ["finance-tools", ".github/rulesets/main.json", Rulesets.render(Rulesets.declared(managed.find((m) => m.name === "finance-tools")!))],
      ["cap-tools", ".github/rulesets/main.json", Rulesets.render(Rulesets.declared(managed.find((m) => m.name === "cap-tools")!))]
    ])
  })
})
```

The existing tests `finds nothing when GitHub matches the config` and `reports a setting a deploy would change, and a drifted .github file` keep their expectations: with the `conforming` reader above, the new comparisons find nothing.

- [ ] **Step 2: Run the tests to see them fail**

Run: `npx -y -p node@22 -p pnpm@12.26.0 -c 'pnpm -s exec vitest run test/Cli.test.ts'`
Expected: FAIL, `generatedFiles` is not exported; once it is, the two new `check-live` tests fail because nothing compares rulesets or ruleset files yet.

- [ ] **Step 3: Implement in `Cli.ts`**

Add `import * as Rulesets from "./Rulesets.ts"`. Replace `dotGithubFiles` with:

```ts
/** Every file `generate` writes, as (repository, path in it, text). */
export const generatedFiles = (owner: string): ReadonlyArray<readonly [repo: string, path: string, text: string]> => [
  [DOT_GITHUB, "SECURITY.md", Security.accountDefault(owner)],
  ...managed
    .filter((repo) => repo.rulesetFile)
    .map((repo) => [repo.name, Rulesets.RULESET_FILE, Rulesets.render(Rulesets.declared(repo))] as const)
]
```

In `generate`, loop over `generatedFiles(OWNER)` as `[repo, file, text]` and write to `path.join(out, repo, file)` (today's `path.join(out, DOT_GITHUB, file)` is the same layout for jan-ru/.github). Update its flag description to `"Where to write; each file goes under OUT/<repository>/."`.

Replace `drift` with:

```ts
/** The generated files that differ from what `generate` writes, in their repositories. */
const drift = Effect.gen(function*() {
  const github = yield* GitHub
  const findings: Array<Security.Finding> = []
  for (const [repo, file, text] of generatedFiles(OWNER)) {
    if ((yield* github.file(repo, file)) !== text) {
      findings.push({ repository: repo, problem: `${file} differs from what generate writes` })
    }
  }
  return findings
})
```

Add, after `settingsDrift`:

```ts
/** Each managed repository whose ruleset `main` differs from the one ADR-0020 declares. */
const rulesetDrift = Effect.gen(function*() {
  const github = yield* GitHub
  const found = yield* Effect.forEach(managed, (repo) =>
    github.ruleset(repo.name, Rulesets.RULESET).pipe(
      Effect.map((live) =>
        Rulesets.differences(Rulesets.declared(repo), live).map((d) => ({
          repository: repo.name,
          problem: `ruleset ${Rulesets.RULESET}: ${d}`
        }))
      )
    ), { concurrency: 4 })
  return found.flat()
})
```

and add `...(yield* rulesetDrift),` to `findings`, right after `...(yield* settingsDrift),`. Update the module comment's `check-live` bullet to say it also compares each repository's ruleset `main` and every generated file.

- [ ] **Step 4: Run the tests to see them pass**

Run: `npx -y -p node@22 -p pnpm@12.26.0 -c 'pnpm -s check'`
Expected: type-check clean, all tests pass.

- [ ] **Step 5: Prove the tests by mutation** (restore each change after)

| Mutation in `Cli.ts` | Must fail |
|---|---|
| remove `...(yield* rulesetDrift),` from `findings` | `reports a repository whose ruleset differs, and one without it` |
| `generatedFiles`: drop the `...managed.filter(...)` part | `generate …` and `reports a main.json that differs …` |

- [ ] **Step 6: Commit**

```bash
git add github-config/src/Cli.ts github-config/test/Cli.test.ts
git commit -m "github-config: generate each kept main.json; check-live compares rulesets and generated files

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 4: Apply it with Alchemy, and document it (`alchemy.run.ts`, README)

**Files:**
- Modify: `github-config/alchemy.run.ts`
- Modify: `github-config/README.md`

**Interfaces:**
- Consumes: `alchemyProps` from `Rulesets.ts`, `MERGE_BUTTONS` from `Repos.ts`.
- Produces: the deployable stack: per repository a `GitHub.Repository` with the merge buttons and a `GitHub.Ruleset` with logical id `<name>-ruleset`.

- [ ] **Step 1: Change `alchemy.run.ts`**

Change the imports to:

```ts
import { managed, MERGE_BUTTONS, OWNER } from "./src/Repos.ts"
import { alchemyProps } from "./src/Rulesets.ts"
```

In the `GitHub.Repository(...)` props, after `deleteBranchOnMerge: repo.deleteBranchOnMerge,`, add `...MERGE_BUTTONS,`. After the `repos` `Effect.forEach`, add:

```ts
    // ADR-0020: one ruleset, `main`, on each default branch. `--adopt` takes over a live ruleset of that
    // name (finance-tools, cap-tools) and updates it in place; elsewhere it is created.
    const rulesets = yield* Effect.forEach(managed, (repo) => GitHub.Ruleset(`${repo.name}-ruleset`, alchemyProps(repo)))
```

and return `{ repositories: repos.map((repo) => repo.fullName), rulesets: rulesets.map((r) => r.name) }`. Extend the file's header comment with one line: `Each repository also gets the one ruleset of ADR-0020 (src/Rulesets.ts).`

- [ ] **Step 2: Type-check and test**

Run: `npx -y -p node@22 -p pnpm@12.26.0 -c 'pnpm -s check'`
Expected: clean, all tests pass. (`tsc` covers `alchemy.run.ts`; if it reports that `r.name` does not exist on the ruleset output, use `r.rulesetId` and say so in the commit.)

- [ ] **Step 3: README**

In `github-config/README.md`:
- Layout table: add a row after `src/Security.ts`:
  `| [\`src/Rulesets.ts\`](src/Rulesets.ts) | The one ruleset on every default branch ([ADR-0020](../docs/adr/0020-one-ruleset-on-every-default-branch.md)): as GitHub's JSON and as Alchemy props, and compared with the live one. Pure. |`
- Commands block: change the `pnpm generate` comment to `# writes out/<repo>/…: jan-ru/.github's SECURITY.md and each kept .github/rulesets/main.json`.
- Under "Changing a setting", add a paragraph: "A required check is declared with its repository in `Repos.ts` (`requiredChecks`). Renaming a required CI job: deploy the new name first, then merge the rename right away (ADR-0020)."

- [ ] **Step 4: Commit**

```bash
git add github-config/alchemy.run.ts github-config/README.md
git commit -m "github-config: alchemy applies the one ruleset and squash-only merge buttons

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 5 (orchestrator): Dry run against GitHub, and the pull request

Read-only; needs `GITHUB_TOKEN=$(gh auth token)`.

- [ ] **Step 1:** `npx -y -p node@22 -p pnpm@12.26.0 -c 'pnpm -s check-live'`. Expected findings, **and no others**:
  - `deploy would change merge commit: true → false` and/or `rebase merge: true → false` for each repository that still allows them;
  - `deploy would change default branch rulesets: "…" → "main"` for my-svelte-app, businessglossary, cap-tools, control-tower and every repository without a ruleset (`"" → "main"`);
  - `ruleset main: no ruleset "main" on the default branch` for every repository but finance-tools and cap-tools;
  - for finance-tools and cap-tools' existing `main`: `rule pull_request allowed_merge_methods: … → ["squash"]` and `require_extra_approval_for_unattributed_changes` if live differs;
  - `.github/rulesets/main.json differs from what generate writes` for finance-tools and cap-tools.

  Anything else (visibility, branch, description, a SECURITY.md finding) stops the rollout: report it to the maintainer.
- [ ] **Step 2:** `npx -y -p node@22 -p pnpm@12.26.0 -c 'pnpm -s matrix'` and keep the output for the PR.
- [ ] **Step 3:** `npx -y -p node@22 -p pnpm@12.26.0 -c 'pnpm plan'` (read-only). Expected: the nine repositories (create, adopted at deploy, ADR-0012) and nine rulesets.
- [ ] **Step 4:** Push `feat/adr-0020-rulesets`, open the PR with the check-live and matrix output, wait for CI, and merge only on the maintainer's word.

### Task 6 (orchestrator, after the maintainer's go-ahead): Deploy and remove the old rulesets

Do these back to back: while an old ruleset and the new `main` both apply, the merge methods each allows are intersected, and businessglossary's old ruleset (merge only) with the new one (squash only) allows none.

- [ ] **Step 1:** `npx -y -p node@22 -p pnpm@12.26.0 -c 'pnpm deploy'` from `github-config/` on `main`, with `GITHUB_TOKEN` set. Confirm the prompt only after reading the plan it prints.
- [ ] **Step 2:** Delete the old rulesets, by id (read them again first with `gh api repos/jan-ru/<repo>/rulesets`):
  - my-svelte-app: `Basic_Rules`, `Protect_main`
  - businessglossary: `Protect main`
  - cap-tools: `Basic_Rules`
  - control-tower: `Protect_main`

  `gh api -X DELETE repos/jan-ru/<repo>/rulesets/<id>` for each.
- [ ] **Step 3:** `pnpm -s check-live`. Expected: only the two `main.json differs` findings (Task 7 fixes them). If `rule pull_request require_extra_approval_for_unattributed_changes: undefined → false` survives the deploy on every repository, GitHub does not echo that key: treat an absent key as false in `Rulesets.differences` (a small PR), rather than chasing it live.
- [ ] **Recovery:** with no bypass, a required check whose name no job reports blocks every merge in that repository. Fix it with `gh api -X PUT repos/jan-ru/<repo>/rulesets/<id> --input <corrected.json>`, then correct `requiredChecks` in `Repos.ts`. (Names were matched against recent check runs on 2026-12-09: a-bos-effect `check`; .github `test`, `actionlint`; control-tower `validate`; all on app 15368.) `pnpm -s matrix`: `ruleset` reads `main` in every row, squash `yes`, merge and rebase `no`.

### Task 7 (orchestrator): The generated files, and finance-tools' ADR

- [ ] **Step 1:** `pnpm generate --out /tmp/<scratch>/out`, then in each of finance-tools and cap-tools, on a branch, copy `out/<repo>/.github/rulesets/main.json` over the repository's file.
- [ ] **Step 2:** finance-tools: in the same PR, add `docs/adr/workspace/0134-the-main-ruleset-is-generated-in-control-tower.md` (MADR front matter, status Proposed): ADR-051's decision stands; its file is now written by control-tower's github-config (ADR-0020) and is not edited by hand; `required_gates` keeps reading it. Add its row to `docs/adr/README.md`. Run `python scripts/checks.py`. The maintainer accepts it.
- [ ] **Step 3:** cap-tools: the PR replaces `.github/rulesets/main.json`; run its `scripts/gates.sh ci` on Node 24.
- [ ] **Step 3b:** In both repositories, after committing, check the file is byte-identical to `out/<repo>/.github/rulesets/main.json` (`cmp`): a commit hook that reformats JSON would make `check-live`'s file drift permanent.
- [ ] **Step 4:** After both merge: `pnpm -s check-live` reports "all repositories follow the convention".
