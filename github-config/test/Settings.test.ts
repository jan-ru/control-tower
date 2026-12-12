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
  allowSquashMerge: true,
  allowMergeCommit: false,
  allowRebaseMerge: false,
  defaultBranchRulesets: ["main"]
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

  it("reports a default branch protected by anything but the one ruleset", () => {
    expect(differences(declared, { ...live, defaultBranchRulesets: ["Basic_Rules", "main"] })).toEqual([
      "default branch rulesets: \"Basic_Rules, main\" → \"main\""
    ])
  })

  it("reports a merge button the config turns off", () => {
    expect(differences(declared, { ...live, allowMergeCommit: true })).toEqual(["merge commit: true → false"])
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

  it("declares, by name, the Dependabot secret cap-tools' docs workflow pushes with, and no other", () => {
    expect(managed.filter((r) => r.dependabotSecrets !== undefined).map((r) => [r.name, r.dependabotSecrets]))
      .toEqual([["cap-tools", ["DEPENDABOT_DOCS_TOKEN"]]])
  })
})
