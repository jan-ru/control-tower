/** How the live reader names the rulesets on a default branch, without GitHub. */
import { describe, expect, it } from "vitest"
import { rulesetNames } from "../src/GitHub.ts"

describe("rulesetNames", () => {
  const rulesets = [{ id: 1, name: "Basic_Rules" }, { id: 2, name: "Protect_main" }]

  it("names each ruleset once, in the order of its first rule", () => {
    const rules = [{ ruleset_id: 2 }, { ruleset_id: 1 }, { ruleset_id: 2 }, { ruleset_id: 1 }]
    expect(rulesetNames(rules, rulesets)).toEqual(["Protect_main", "Basic_Rules"])
  })

  it("is empty when no rule applies", () => {
    expect(rulesetNames([], rulesets)).toEqual([])
  })

  it("shows a ruleset the list does not name by its id", () => {
    expect(rulesetNames([{ ruleset_id: 9 }], rulesets)).toEqual(["#9"])
  })

  it("skips a rule without a ruleset id", () => {
    expect(rulesetNames([{}, { ruleset_id: "1" }, { ruleset_id: 1 }], rulesets)).toEqual(["Basic_Rules"])
  })
})
