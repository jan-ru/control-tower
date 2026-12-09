/** Declared settings against live ones, and the repository list's own rules. */
import { describe, expect, it } from "vitest"
import type { LiveSettings } from "../src/GitHub.ts"
import { archived, managed, type Settings } from "../src/Repos.ts"
import { differences } from "../src/Settings.ts"

const declared: Settings = {
  name: "demo",
  visibility: "public",
  defaultBranch: "main",
  deleteBranchOnMerge: true,
  description: "A demo",
  requiredChecks: []
}

const live: LiveSettings = {
  visibility: "public",
  description: "A demo",
  homepage: "https://example.org",
  defaultBranch: "main",
  deleteBranchOnMerge: true,
  archived: false,
  defaultBranchRulesets: []
}

describe("differences", () => {
  it("is empty when the declared settings are live, and ignores an undeclared homepage", () => {
    expect(differences(declared, live)).toEqual([])
  })

  it("names each setting a deploy would change, with the live and the declared value", () => {
    expect(differences({ ...declared, visibility: "private", deleteBranchOnMerge: false }, live)).toEqual([
      "visibility: \"public\" → \"private\"",
      "delete branch on merge: true → false"
    ])
  })

  it("flags a managed repository that is archived on GitHub", () => {
    expect(differences(declared, { ...live, archived: true })).toEqual(["archived: true → false"])
  })

  it("never reports the default branch's rulesets, which are shown and not managed", () => {
    expect(differences(declared, { ...live, defaultBranchRulesets: ["Protect_main"] })).toEqual([])
  })
})

describe("the repository list", () => {
  it("names each repository once", () => {
    const names = managed.map((r) => r.name)
    expect(new Set(names).size).toBe(names.length)
  })

  it("never manages an archived repository", () => {
    expect(managed.filter((r) => archived.includes(r.name))).toEqual([])
  })
})
