import { readFileSync } from "node:fs"
import { describe, expect, it } from "vitest"
import { band, cvss3Score, severityOf } from "../src/Cvss.ts"

const scores = JSON.parse(readFileSync(new URL("golden/cvss.json", import.meta.url), "utf-8")) as Record<string, number>

describe("cvss3Score", () => {
  it("gives collect.py's score for every one of the 2592 CVSS v3.1 base vectors", () => {
    for (const [vector, score] of Object.entries(scores)) expect(cvss3Score(vector), vector).toBe(score)
    expect(Object.keys(scores)).toHaveLength(2592)
  })

  it("reads v3.0 alike and refuses a repeated metric, a part that is no metric and another version", () => {
    expect(cvss3Score("CVSS:3.0/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H")).toBe(9.8)
    expect(cvss3Score("CVSS:3.1/AV:N/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H")).toBeUndefined()
    expect(cvss3Score("CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H/X")).toBeUndefined()
    expect(cvss3Score("CVSS:4.0/AV:N/AC:L/AT:N/PR:N/UI:N/VC:H/VI:H/VA:H/SC:N/SI:N/SA:N")).toBeUndefined()
  })
})

describe("severityOf", () => {
  it("takes the highest v3 score, and says why an advisory is unscored", () => {
    const v3 = (score: string) => ({ type: "CVSS_V3", score })
    expect(severityOf({ severity: [v3("CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:N/A:N")], affected: [{ severity: [v3("CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H")] }] }))
      .toEqual(["critical", 9.8, undefined])
    expect(severityOf({ severity: [{ type: "CVSS_V4", score: "CVSS:4.0/AV:N" }] })).toEqual(["unscored", undefined, "cvss_v4_only"])
    expect(severityOf({})).toEqual(["unscored", undefined, "no_cvss"])
    expect(band(0)).toBe("none")
  })
})
