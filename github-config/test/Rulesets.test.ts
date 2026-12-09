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

  it("reports a bypass list the token cannot see, rather than reading it as empty", () => {
    const { bypass_actors: _hidden, ...live } = asGitHubReturns(withChecks) as Record<string, unknown>
    expect(Rulesets.differences(Rulesets.declared(withChecks), live)).toEqual([
      "bypass actors: not visible to this token"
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
