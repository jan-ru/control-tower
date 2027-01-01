import { describe, expect, it } from "vitest"

import type { Listed } from "../src/list.ts"
import { flagsOf, MISSING_AFTER, overview } from "../src/model.ts"
import type { DirectDependency, Flag, Level, Measurement, Report } from "../src/report.ts"
import type { Kept } from "../src/store.ts"

const NOW = 1_000_000_000

const listed = (...names: string[]): Listed[] =>
  names.map((name, index) => ({ repo: `jan-ru/${name}`, id: index + 1, defaultBranch: "main" }))

const report = (changes: Partial<Report> = {}): Report => ({
  format: 1,
  made_at: "2026-01-01T00:00:00Z",
  repository: { name: "jan-ru/example", id: 1, private: false, default_branch: "main", commit: "0".repeat(40) },
  run: { id: 1, attempt: 1, program: "0".repeat(40) },
  flags: [],
  not_read: [],
  ...changes
})

const stored = (changes: Partial<Report> = {}, age = 0): Kept => ({ receivedAt: NOW - age, report: report(changes) })

const flag = (level: Level, text: string): Flag => ({ level, area: "jobs", text })

const direct = (name: string, version?: string, ecosystem = "npm"): DirectDependency =>
  ({ name, ecosystem, scope: "runtime", footprint: 1, ...(version === undefined ? {} : { version }) })

/** A stored report with one artifact per list of dependencies. */
const having = (...artifacts: DirectDependency[][]): Kept =>
  stored({ dependencies: artifacts.map((list) => ({ tag: "v1", totals: { all: list.length }, direct: list })) })

/** The differences between repositories of which each has its artifacts' dependencies. */
const differences = (...repos: DirectDependency[][][]) => {
  const list = listed(...repos.map((_, index) => `repo-${index + 1}`))
  return overview(list, new Map(repos.map((artifacts, index) => [index + 1, having(...artifacts)])), NOW).differences
}

const versions = (name: string, ...pairs: [string, ...number[]][]) =>
  ({ name, ecosystem: "npm", versions: pairs.map(([version, ...repos]) =>
    ({ version, repos: repos.map((repo) => `jan-ru/repo-${repo}`) })) })

describe("the rows of the overview", () => {
  it("has one row per listed repository, in the list's order, whatever is stored", () => {
    const kept = new Map([[2, stored()], [9, stored()]])
    const { rows } = overview(listed("zulu", "alpha", "mike"), kept, NOW)
    expect(rows.map((row) => [row.repo, row.state])).toEqual([
      ["jan-ru/zulu", "never"], ["jan-ru/alpha", "read"], ["jan-ru/mike", "never"]
    ])
    expect(rows[0]).toStrictEqual({ repo: "jan-ru/zulu", state: "never" })
    expect(rows[1]).toStrictEqual({ repo: "jan-ru/alpha", state: "read", receivedAt: NOW, report: kept.get(2)!.report })
  })

  it("calls a report missing when it is more than 36 hours old, and not at 36 hours", () => {
    expect(MISSING_AFTER).toBe(36 * 60 * 60 * 1000)
    const kept = new Map([[1, stored({}, MISSING_AFTER)], [2, stored({}, MISSING_AFTER + 1)]])
    expect(overview(listed("example", "other"), kept, NOW).rows.map((row) => row.state)).toEqual(["read", "missing"])
  })

  it("calls a report incomplete when it names a part that was not read", () => {
    const kept = new Map([[1, stored({ not_read: [{ part: "jobs", why: "HTTP 403" }] })]])
    expect(overview(listed("example"), kept, NOW).rows[0]!.state).toBe("incomplete")
  })

  it("calls an old incomplete report missing, and keeps what was not read", () => {
    const not_read = [{ part: "jobs", why: "HTTP 403" }] as const
    const kept = new Map([[1, stored({ not_read }, MISSING_AFTER + 1)]])
    const [row] = overview(listed("example"), kept, NOW).rows
    expect(row!.state).toBe("missing")
    expect(row!.report!.not_read).toEqual(not_read)
  })

  it("names as missing the repositories that never reported or whose report is too old", () => {
    const kept = new Map([
      [1, stored()],
      [3, stored({}, MISSING_AFTER + 1)],
      [4, stored({ not_read: [{ part: "jobs", why: "invalid" }] })]
    ])
    const { rows, missing } = overview(listed("read", "never", "old", "incomplete"), kept, NOW)
    expect(missing).toEqual([rows[1], rows[2]])
  })
})

describe("what needs attention", () => {
  it("orders the flags by level, then by the list, then as the report has them, also of an old report", () => {
    const levels: Level[] = ["unknown", "note", "stale", "late", "high", "failed", "critical"]
    const first = [...levels.map((level) => flag(level, `first ${level}`)), flag("high", "first high again")]
    const second = levels.map((level) => flag(level, `second ${level}`))
    const kept = new Map([[2, stored({ flags: second })], [1, stored({ flags: first }, MISSING_AFTER + 1)]])
    const { attention } = overview(listed("example", "other"), kept, NOW)
    expect(attention.map(({ repo, flag }) => `${repo}: ${flag.text}`)).toEqual([
      "jan-ru/example: first critical", "jan-ru/other: second critical",
      "jan-ru/example: first failed", "jan-ru/other: second failed",
      "jan-ru/example: first high", "jan-ru/example: first high again", "jan-ru/other: second high",
      "jan-ru/example: first late", "jan-ru/other: second late",
      "jan-ru/example: first stale", "jan-ru/other: second stale",
      "jan-ru/example: first note", "jan-ru/other: second note",
      "jan-ru/example: first unknown", "jan-ru/other: second unknown"
    ])
  })

  it("passes on the flags of a report as they are, and has none for a repository without a report", () => {
    const one = flag("note", "one")
    const { attention } = overview(listed("example", "never"), new Map([[1, stored({ flags: [one] })]]), NOW)
    expect(attention).toHaveLength(1)
    expect(attention[0]!.flag).toBe(one)
    expect(one).toEqual(flag("note", "one"))
  })

  const measurement: Measurement =
    { commit: "0".repeat(40), ref: "refs/heads/main", measured_at: "2026-01-01T00:00:00Z" }
  const lacks = (names: string): Flag =>
    ({ level: "note", area: "measurement", text: `Expected, not measured: ${names}` })

  it("adds the expected figures that a report lacks after its own notes, and changes no report", () => {
    const own = [flag("unknown", "own unknown"), flag("note", "own note")]
    const old = stored({ flags: own, measurements: [measurement] }, MISSING_AFTER + 1)
    const before = structuredClone(old)
    const kept = new Map([[1, old], [2, stored({ flags: [flag("note", "other note")] })]])
    const { attention, rows } = overview(listed("example", "other"), kept, NOW)
    const gap = lacks("tests, coverage, type errors, lint errors, secrets found, OpenSSF Scorecard")
    expect(attention).toEqual([
      { repo: "jan-ru/example", flag: own[1] }, { repo: "jan-ru/example", flag: gap },
      { repo: "jan-ru/other", flag: flag("note", "other note") }, { repo: "jan-ru/example", flag: own[0] }
    ])
    expect(flagsOf(rows[0]!)).toEqual([...own, gap])
    expect(old).toEqual(before)
  })

  it("takes the missing figures from the measurements in the report, also when one could not be read", () => {
    const not_read = [{ part: "measurements", why: "HTTP 502" }] as const
    const kept = new Map([[1, stored({ measurements: [measurement], not_read })], [2, stored({ not_read })]])
    expect(overview(listed("example", "other"), kept, NOW).attention).toEqual([
      { repo: "jan-ru/example",
        flag: lacks("tests, coverage, type errors, lint errors, secrets found, OpenSSF Scorecard") }
    ])
  })

  it("leaves out the figures that the list says do not apply to that repository, and to no other", () => {
    const [first, second, never] = listed("example", "other", "never")
    const notApplicable = { type_errors: "No types", scorecard: "Made up" }
    const kept = new Map([1, 2].map((id) => [id, stored({ measurements: [measurement] })]))
    const { attention, rows } = overview(
      [{ ...first!, notApplicable }, second!, { ...never!, notApplicable }], kept, NOW)
    expect(attention.map(({ flag }) => flag)).toEqual([
      lacks("tests, coverage, lint errors, secrets found"),
      lacks("tests, coverage, type errors, lint errors, secrets found, OpenSSF Scorecard")
    ])
    expect(rows.map((row) => row.notApplicable)).toEqual([notApplicable, undefined, notApplicable])
    expect(rows[1]).not.toHaveProperty("notApplicable")
    expect(flagsOf(rows[2]!)).toEqual([])
  })
})

describe("the differences between repositories", () => {
  it("lists a dependency that two repositories have at different versions, naming who has each", () => {
    expect(differences([[direct("a", "1.0.0")]], [[direct("a", "2.0.0")]], [[direct("a", "1.0.0")]]))
      .toEqual([versions("a", ["2.0.0", 2], ["1.0.0", 1, 3])])
  })

  it("lists none for one version, or for two artifacts of one repository", () => {
    expect(differences([[direct("a", "1.0.0")]], [[direct("a", "1.0.0")], [direct("a", "1.0.0")]])).toEqual([])
    expect(differences([[direct("a", "1.0.0")], [direct("a", "2.0.0")]], [[direct("b", "1.0.0")]])).toEqual([])
  })

  it("shows both versions of one repository once another has a third or only one of them", () => {
    const both = [[direct("a", "1.0.0")], [direct("a", "2.0.0")]]
    expect(differences(both, [[direct("a", "3.0.0")]]))
      .toEqual([versions("a", ["3.0.0", 2], ["2.0.0", 1], ["1.0.0", 1])])
    expect(differences(both, [[direct("a", "1.0.0")]])).toEqual([versions("a", ["2.0.0", 1], ["1.0.0", 1, 2])])
  })

  it("lists none when every repository has exactly the same versions", () => {
    const both = [[direct("a", "1.0.0")], [direct("a", "2.0.0")]]
    expect(differences(both, [[direct("a", "2.0.0"), direct("a", "1.0.0")]])).toEqual([])
  })

  it("skips a dependency without a version, and a report without dependencies", () => {
    expect(differences([[direct("a", "1.0.0")]], [[direct("a")]])).toEqual([])
    expect(differences([[direct("a", "1.0.0")]], [[direct("a")], [direct("a", "2.0.0")]]))
      .toEqual([versions("a", ["2.0.0", 2], ["1.0.0", 1])])
    const kept = new Map([[1, stored()], [2, stored({ dependencies: [{ tag: "v1", totals: { all: 0 } }] })]])
    expect(overview(listed("example", "other"), kept, NOW).differences).toEqual([])
  })

  it("compares the reports of old and incomplete repositories too", () => {
    const old: Kept = { ...having([direct("a", "1.0.0")]), receivedAt: NOW - MISSING_AFTER - 1 }
    const kept = new Map([[1, old], [2, having([direct("a", "2.0.0")])]])
    expect(overview(listed("repo-1", "repo-2"), kept, NOW).differences).toHaveLength(1)
  })

  it("compares runtime and development dependencies with each other", () => {
    const development: DirectDependency = { ...direct("a", "2.0.0"), scope: "dev" }
    expect(differences([[direct("a", "1.0.0")]], [[development]]))
      .toEqual([versions("a", ["2.0.0", 2], ["1.0.0", 1])])
  })

  it("keeps the ecosystems apart and sorts by name, then ecosystem", () => {
    const of = (version: string) => [[
      direct("b", version), direct("constructor", version), direct("a", version, "pypi"), direct("a", version),
      direct("B", version)
    ]]
    expect(differences(of("1.0.0"), of("2.0.0")).map(({ name, ecosystem }) => `${name} ${ecosystem}`))
      .toEqual(["B npm", "a npm", "a pypi", "b npm", "constructor npm"])
    expect(differences([[direct("a", "1.0.0")]], [[direct("a", "2.0.0", "pypi")]])).toEqual([])
  })

  const highestFirst = [
    "10.0.0",
    "9.1.0.post1",
    "9.1.0+build-1",
    "9.1.0",
    "9.1.0rc10",
    "9.1.0rc1",
    "9.1.0-rc.1",
    "9.1.0-beta.11",
    "9.1.0-beta.2",
    "9.1.0-beta",
    "9.1.0-alpha.beta",
    "9.1.0-alpha.10",
    "9.1.0-alpha.9",
    "9.1.0-alpha.1a",
    "9.1.0-alpha",
    "9.0",
    "2.0.0",
    "1.0.0",
    "1.0",
    "v10.0.0",
    "latest"
  ]

  const ordered = (input: string[]) => {
    const each = input.map((version) => [[direct("a", version)]])
    return differences(...each)[0]!.versions.map((entry) => entry.version)
  }

  it("orders versions by their numbers, the highest first, a pre-release below its release, other text last", () => {
    expect(ordered([...highestFirst].sort())).toEqual(highestFirst)
  })

  it("gives the same order whatever order the versions come in", () => {
    const shuffled = highestFirst.map((_, index) => highestFirst[(index * 8) % highestFirst.length]!)
    expect(new Set(shuffled).size).toBe(highestFirst.length)
    for (const input of [highestFirst, [...highestFirst].reverse(), shuffled]) {
      expect(ordered(input)).toEqual(highestFirst)
    }
  })

  it("ignores what follows a + and orders versions that are then equal as text", () => {
    expect(ordered(["1.0.0+9", "1.0.0+10", "1.0.0-rc.1+99"])).toEqual(["1.0.0+9", "1.0.0+10", "1.0.0-rc.1+99"])
    expect(ordered(["1.0", "1.0.0"])).toEqual(["1.0.0", "1.0"])
  })

  it("compares numbers that are too large for a number exactly", () => {
    expect(ordered(["1.9007199254740992", "1.9007199254740993"])).toEqual(["1.9007199254740993", "1.9007199254740992"])
  })
})
