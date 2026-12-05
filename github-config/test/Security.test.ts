/** The security policy convention: which policies follow it, and which do not. */
import { describe, expect, it } from "vitest"
import { accountDefault, audit, type Observed } from "../src/Security.ts"

const OWNER = "jan-ru"

const repo = (over: Partial<Observed>): Observed => ({
  name: "demo",
  visibility: "public",
  policy: undefined,
  privateReporting: true,
  ...over
})

const problems = (over: Partial<Observed>) => audit(OWNER, repo(over)).map((f) => f.problem)

describe("accountDefault", () => {
  it("sends reporters to the button and gives no email address", () => {
    const text = accountDefault(OWNER)
    expect(text).toContain("**Report a vulnerability**")
    expect(text).toContain("[@jan-ru](https://github.com/jan-ru)")
    expect(text).not.toMatch(/[\w.+-]+@[\w-]+\.[\w.-]+/)
  })
})

describe("a public repository", () => {
  it("follows the convention with the account default and reporting on", () => {
    expect(problems({})).toEqual([])
  })

  it("is flagged when private reporting is off", () => {
    expect(problems({ privateReporting: false })).toEqual([
      "private vulnerability reporting is off, so the Report a vulnerability button is missing"
    ])
  })

  it("is flagged when its own policy does not name the button", () => {
    expect(problems({ policy: "# Security\n\nOpen an issue." })).toEqual([
      "the policy does not send reporters to Report a vulnerability"
    ])
  })

  it("accepts the button behind the Security tab, across a line break", () => {
    expect(problems({ policy: "Go to the **Security →\nReport a vulnerability** tab." })).toEqual([])
  })

  it("is flagged for an email address", () => {
    expect(problems({ policy: "Choose **Report a vulnerability**, or mail sec@example.org." })).toEqual([
      "the policy gives an email address"
    ])
  })
})

describe("a private repository", () => {
  it("follows the convention when it points to the maintainer", () => {
    expect(problems({ visibility: "private", policy: "Tell [@jan-ru](https://github.com/jan-ru) directly." }))
      .toEqual([])
  })

  it("may say the button is not available, and report a vulnerability by issue", () => {
    const policy = "GitHub's **Report a vulnerability** button is not available here. " +
      "Report a vulnerability by opening an issue."
    expect(problems({ visibility: "private", policy })).toEqual([])
  })

  it("is flagged when it offers the button", () => {
    const policy = "- **Preferred:** the **Security → Report a vulnerability** tab.\n- Or contact @jan-ru."
    expect(problems({ visibility: "private", policy })).toEqual([
      "the policy offers Report a vulnerability, which a private repository does not have"
    ])
  })

  it("is flagged when it names no way to report", () => {
    expect(problems({ visibility: "private", policy: "Be careful." })).toEqual([
      "the policy names neither @jan-ru nor an issue as the way to report"
    ])
  })

  it("is flagged when it has no policy of its own", () => {
    expect(problems({ visibility: "private", privateReporting: undefined })).toEqual([
      "it has no SECURITY.md, so the account default applies, and it offers Report a vulnerability"
    ])
  })
})
