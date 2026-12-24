/** The README standard (ADR-0046): what a README falls short on, and that against the accepted baseline. */
import { describe, expect, it } from "vitest"
import { compare, shortfalls } from "../src/Readme.ts"

const repo = { name: "syncdb", hasCi: true }
const BADGE = "[![CI](https://example.com/ci.svg?branch=main)](https://example.com/ci)"
const readme = ({ title = "# syncdb", badges = BADGE, mission = "It copies tables.", sections = "## Contents\n\n## Documentation\n" } = {}) =>
  `${title}\n\n${badges}\n\n${mission}\n\n${sections}`

describe("shortfalls", () => {
  it("finds none in a README that follows the standard", () => {
    expect(shortfalls(readme(), repo)).toEqual([])
    const all = "## Contents\n\n## Quick start\n\n## Documentation\n\n## License and security\n"
    expect(shortfalls(readme({ sections: all }), repo)).toEqual([])
  })

  it("reports a missing README and nothing else", () => {
    expect(shortfalls(undefined, repo)).toEqual(["is missing"])
  })

  it("reports a first line that is not the repository's name", () => {
    for (const title of ["# SyncDB", "# jan-ru/syncdb", "syncdb", "\n# syncdb"]) {
      expect(shortfalls(readme({ title }), repo)).toEqual(["title is not the repository's name"])
    }
  })

  it("asks for a badge only where there is CI", () => {
    expect(shortfalls(readme({ badges: "" }), repo)).toEqual(["has no badge"])
    expect(shortfalls(readme({ badges: "" }), { ...repo, hasCi: false })).toEqual([])
  })

  it("allows three badges and reports a fourth, on one line or several, linked or not", () => {
    expect(shortfalls(readme({ badges: `${BADGE} ${BADGE}\n![v](v.svg)` }), repo)).toEqual([])
    expect(shortfalls(readme({ badges: `${BADGE} ${BADGE}\n![v](v.svg)\n![w](w.svg)` }), repo)).toEqual(["has more than 3 badges"])
  })

  it("counts no image inside a sentence or below the first section as a badge", () => {
    expect(shortfalls(readme({ badges: "", mission: "See ![this](a.svg) picture." }), repo)).toEqual(["has no badge"])
    expect(shortfalls(readme({ badges: "", sections: `## Contents\n\n${BADGE}\n\n## Documentation\n` }), repo)).toEqual(["has no badge"])
  })

  it("reports a README without a mission before its first section", () => {
    expect(shortfalls(readme({ mission: "" }), repo)).toEqual(["has no mission before its first section"])
    expect(shortfalls(readme({ mission: "### Note" }), repo)).toEqual(["has no mission before its first section"])
  })

  it("reports a missing Contents and a missing Documentation, by their exact names", () => {
    expect(shortfalls(readme({ sections: "## Documentation\n" }), repo)).toEqual(["has no Contents section"])
    expect(shortfalls(readme({ sections: "## Contents\n\n## Docs\n" }), repo)).toEqual(["has no Documentation section"])
  })

  it("reports the fixed sections out of order, and lets own sections stand anywhere", () => {
    expect(shortfalls(readme({ sections: "## Documentation\n\n## Contents\n" }), repo)).toEqual(["sections are out of order"])
    const own = "## Why\n\n## Contents\n\n## Releasing\n\n## Documentation\n\n## Status\n"
    expect(shortfalls(readme({ sections: own }), repo)).toEqual([])
  })

  it("skips fenced code", () => {
    const fenced = "````md\n```\n## Documentation\n```\n## Contents\n````\n\n~~~\n## Documentation\n~~~\n\n"
    expect(shortfalls(readme({ sections: `${fenced}## Contents\n\n## Documentation\n` }), repo)).toEqual([])
    expect(shortfalls(readme({ sections: `## Contents\n\n${fenced}` }), repo)).toEqual(["has no Documentation section"])
    expect(shortfalls(readme({ badges: `\`\`\`\n${BADGE}\n\`\`\`` }), repo)).toEqual(["has no badge"])
  })

  it("reads a README with Windows line endings", () => {
    expect(shortfalls(readme().replaceAll("\n", "\r\n"), repo)).toEqual([])
  })
})

describe("compare", () => {
  it("reports a shortfall that is not accepted, and not one that is", () => {
    expect(compare(["has no badge", "has no Contents section"], ["has no Contents section"])).toEqual(["README.md has no badge"])
  })

  it("reports an accepted shortfall that no longer holds", () => {
    expect(compare([], ["has no badge"])).toEqual(["remove \"has no badge\" from readmeShortfalls: it no longer holds"])
  })

  it("reports a missing README only as missing, whatever is accepted", () => {
    expect(compare(["is missing"], ["has no badge"])).toEqual(["README.md is missing"])
  })
})
