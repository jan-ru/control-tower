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
  // GitHub leaves the list out for a token that cannot write the ruleset; absent is not empty.
  if (Array.isArray(ruleset["bypass_actors"])) compare("bypass actors", ruleset["bypass_actors"], want.bypass_actors)
  else found.push("bypass actors: not visible to this token")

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
