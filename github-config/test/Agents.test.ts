/** The shared block: built from the policy, read out of an AGENTS.md, spliced into one. */
import { describe, expect, it } from "vitest"
import { block, CLOSE, OPEN, problems, read, splice } from "../src/Agents.ts"

const POLICY = "<!-- source note -->\n# Shared agent instructions\n\nThese rules hold.\n\n1. **One.**\n"
const B = block(POLICY)
const ok = (s: ReturnType<typeof splice>) => {
  if (!s.ok) throw new Error(s.problem)
  return s.text
}

describe("block", () => {
  it("is the policy below its title, between the markers", () => {
    expect(B).toBe(`${OPEN}\nThese rules hold.\n\n1. **One.**\n${CLOSE}\n`)
  })
})

describe("read", () => {
  it("finds no block in a file without markers", () => {
    expect(read("# AGENTS.md\n\nown rules\n")).toEqual({ kind: "none" })
  })
  it("returns the block from its opening line through its closing line", () => {
    expect(read(`# AGENTS.md\n\n${B}\n## Own\n`)).toEqual({ kind: "block", text: B })
  })
  it("calls an opening marker without its closing one broken", () => {
    expect(read(`# A\n${OPEN}\nx\n`)).toEqual({ kind: "broken", problem: "has an opening marker without its closing one" })
  })
  it("calls a closing marker without its opening one broken", () => {
    expect(read(`# A\n${CLOSE}\n${OPEN}\n`)).toEqual({ kind: "broken", problem: "has a closing marker without its opening one" })
  })
  it("calls two blocks broken", () => {
    expect(read(`${B}${B}`)).toEqual({ kind: "broken", problem: "has more than one shared block" })
  })
})

describe("splice", () => {
  it("creates an AGENTS.md with the block and an empty section when there is none", () => {
    expect(ok(splice(undefined, B))).toBe(`# AGENTS.md\n\n${B}\n## This repository\n`)
  })
  it("puts the block right after the title of a file without one", () => {
    expect(ok(splice("# AGENTS.md\n\n## Own\n\nrule\n", B))).toBe(`# AGENTS.md\n\n${B}\n## Own\n\nrule\n`)
  })
  it("puts the block at the top of a file without a title", () => {
    expect(ok(splice("rule\n", B))).toBe(`${B}\nrule\n`)
  })
  it("replaces only the old block, leaving the rest byte for byte", () => {
    const old = `# AGENTS.md\n\nintro\n${OPEN}\nold text\n${CLOSE}\n\n## Own\n`
    expect(ok(splice(old, B))).toBe(`# AGENTS.md\n\nintro\n${B}\n## Own\n`)
  })
  it("refuses a file whose block is broken, naming the problem", () => {
    expect(splice(`# A\n${OPEN}\n`, B)).toEqual({ ok: false, problem: "has an opening marker without its closing one" })
  })
  it("changes nothing the second time", () => {
    for (const start of [undefined, "# AGENTS.md\n\n## Own\n", "rule\n"]) {
      const once = ok(splice(start, B))
      expect(ok(splice(once, B))).toBe(once)
    }
  })
})

const LINKED = { kind: "link", target: "AGENTS.md" } as const
const GOOD = `# AGENTS.md\n\n${B}\n## Own\n`

describe("problems", () => {
  it("finds none when the block matches and CLAUDE.md links to AGENTS.md", () => {
    expect(problems(GOOD, LINKED, B)).toEqual([])
  })
  it("reports a missing AGENTS.md and a missing CLAUDE.md", () => {
    expect(problems(undefined, { kind: "missing" }, B)).toEqual([
      "AGENTS.md is missing",
      "CLAUDE.md is missing; it should be a link to AGENTS.md"
    ])
  })
  it("reports a file without the block, and a broken one", () => {
    expect(problems("# AGENTS.md\n", LINKED, B)).toEqual(["AGENTS.md has no shared block"])
    expect(problems(`${OPEN}\n`, LINKED, B)).toEqual(["AGENTS.md has an opening marker without its closing one"])
  })
  it("reports a block that differs, with the first line that does", () => {
    const drifted = GOOD.replace("1. **One.**", "1. **Uno.**")
    expect(problems(drifted, LINKED, B)).toEqual([
      "AGENTS.md's shared block differs from docs/policies/agents.md (first at line 4)"
    ])
  })
  it("reports a CLAUDE.md that is a file, links elsewhere, or is neither", () => {
    expect(problems(GOOD, { kind: "file" }, B)).toEqual(["CLAUDE.md is a file, not a link to AGENTS.md"])
    expect(problems(GOOD, { kind: "link", target: "docs/x.md" }, B)).toEqual(["CLAUDE.md links to docs/x.md, not AGENTS.md"])
    expect(problems(GOOD, { kind: "other" }, B)).toEqual(["CLAUDE.md is not a link to AGENTS.md"])
  })
})
