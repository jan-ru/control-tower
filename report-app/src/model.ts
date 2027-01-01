import { gaps, type NotApplicable } from "./figures.ts"
import type { Listed } from "./list.ts"
import type { Flag, Level, Report } from "./report.ts"
import type { Kept } from "./store.ts"

export const MISSING_AFTER = 36 * 3_600_000

/** Never reported; the last report is over 36 hours old; it names a part that was not read; or none of these. */
export type State = "never" | "missing" | "incomplete" | "read"

export interface Row {
  readonly repo: string
  readonly state: State
  readonly receivedAt?: number
  readonly report?: Report
  /** The figures that do not apply to it, only when the list names any. */
  readonly notApplicable?: NotApplicable
}

export interface Attention {
  readonly repo: string
  readonly flag: Flag
}

export interface Difference {
  readonly name: string
  readonly ecosystem: string
  readonly versions: ReadonlyArray<{ readonly version: string; readonly repos: ReadonlyArray<string> }>
}

export interface Overview {
  readonly rows: ReadonlyArray<Row>
  readonly attention: ReadonlyArray<Attention>
  readonly missing: ReadonlyArray<Row>
  readonly differences: ReadonlyArray<Difference>
}

/** The order of the levels, the worst first. */
export const RANK: Readonly<Record<Level, number>> = {
  critical: 0, failed: 1, high: 2, late: 3, stale: 4, note: 5, unknown: 6
}

const state = ({ receivedAt, report }: Kept, now: number): State => {
  if (now - receivedAt > MISSING_AFTER) return "missing"
  return report.not_read.length > 0 ? "incomplete" : "read"
}

const row = ({ repo, notApplicable }: Listed, kept: Kept | undefined, now: number): Row => ({
  repo,
  ...(kept === undefined
    ? { state: "never" }
    : { state: state(kept, now), receivedAt: kept.receivedAt, report: kept.report }),
  ...(notApplicable === undefined ? {} : { notApplicable })
})

/** What needs attention of one repository: its report's flags, then the expected figures that it lacks. */
export const flagsOf = ({ report, notApplicable }: Row): ReadonlyArray<Flag> =>
  report === undefined ? [] : [...report.flags, ...gaps(report, notApplicable)]

/** The order of two values of one type: numbers by size, texts by their code units, so no locale plays a part. */
const order = <T extends bigint | number | string>(a: T, b: T): number => a < b ? -1 : a > b ? 1 : 0

/** Part by part, a number below a text; a list that is the start of the other is the lower one. */
const byParts = (a: ReadonlyArray<bigint | string>, b: ReadonlyArray<bigint | string>): number => {
  for (let at = 0; at < Math.min(a.length, b.length); at++) {
    const [x, y] = [a[at]!, b[at]!]
    const found = typeof x === typeof y ? order(x, y) : typeof x === "bigint" ? -1 : 1
    if (found !== 0) return found
  }
  return order(a.length, b.length)
}

const byNumbers = (a: ReadonlyArray<bigint>, b: ReadonlyArray<bigint>): number => {
  for (let at = 0; at < Math.max(a.length, b.length); at++) {
    const found = order(a[at] ?? 0n, b[at] ?? 0n)
    if (found !== 0) return found
  }
  return 0
}

// A pre-release of semver (`-beta.2`) or of Python (`rc1`, `.dev3`).
const PRE_RELEASE = /^(-|\.?(a|b|rc|dev)\d)/

/** The dotted numbers a version starts with, and what follows them; nothing for a version that starts otherwise. */
const parsed = (version: string) => {
  const [, numbers, rest] = /^(\d+(?:\.\d+)*)(.*)$/s.exec(version) ?? []
  if (numbers === undefined) return undefined
  // Build metadata, from the `+`, says nothing about the order.
  const suffix = rest!.split("+")[0]!
  return {
    numbers: numbers.split(".").map(BigInt),
    released: PRE_RELEASE.test(suffix) ? 0 : 1,
    parts: (suffix.match(/\d+|[^\d.-]+/g) ?? []).map((part) => /^\d/.test(part) ? BigInt(part) : part)
  }
}

/** Ascending, and total: versions that are equal by their parts, such as `1.0` and `1.0.0`, are ordered as text. */
const byVersion = (a: string, b: string): number => {
  const [x, y] = [parsed(a), parsed(b)]
  if (x === undefined || y === undefined) return order(Number(x !== undefined), Number(y !== undefined)) || order(a, b)
  return byNumbers(x.numbers, y.numbers) || order(x.released, y.released) || byParts(x.parts, y.parts) || order(a, b)
}

/** A repository's versions of each direct dependency, over all of its artifacts. */
const dependencies = (report: Report) => {
  const found = new Map<string, { name: string; ecosystem: string; versions: Set<string> }>()
  for (const { name, ecosystem, version } of (report.dependencies ?? []).flatMap((artifact) => artifact.direct ?? [])) {
    if (version === undefined) continue
    const key = JSON.stringify([ecosystem, name])
    const entry = found.get(key) ?? { name, ecosystem, versions: new Set<string>() }
    entry.versions.add(version)
    found.set(key, entry)
  }
  return found
}

const differences = (rows: ReadonlyArray<Row>): Difference[] => {
  const found = new Map<string, { name: string; ecosystem: string; repos: Array<[string, Set<string>]> }>()
  for (const { repo, report } of rows) {
    if (report === undefined) continue
    for (const [key, { name, ecosystem, versions }] of dependencies(report)) {
      const entry = found.get(key) ?? { name, ecosystem, repos: [] }
      entry.repos.push([repo, versions])
      found.set(key, entry)
    }
  }
  return [...found.values()].flatMap(({ name, ecosystem, repos }) => {
    const all = [...new Set(repos.flatMap(([, versions]) => [...versions]))]
    // A repository alone, or repositories that all have the same versions, do not differ.
    if (repos.every(([, versions]) => versions.size === all.length)) return []
    const versions = all.sort((a, b) => byVersion(b, a)).map((version) =>
      ({ version, repos: repos.filter(([, has]) => has.has(version)).map(([repo]) => repo) }))
    return [{ name, ecosystem, versions }]
  }).sort((a, b) => order(a.name, b.name) || order(a.ecosystem, b.ecosystem))
}

/** What the app shows of the listed repositories and their latest reports, at the time `now` in milliseconds. */
export const overview = (
  listed: ReadonlyArray<Listed>,
  kept: ReadonlyMap<number, Kept>,
  now: number
): Overview => {
  const rows = listed.map((each) => row(each, kept.get(each.id), now))
  const flags = rows.flatMap((each) => flagsOf(each).map((flag) => ({ repo: each.repo, flag })))
  return {
    rows,
    // The sort keeps the order of the list, and within a repository that of flagsOf, for flags of one level.
    attention: flags.sort((a, b) => RANK[a.flag.level] - RANK[b.flag.level]),
    missing: rows.filter(({ state }) => state === "never" || state === "missing"),
    differences: differences(rows)
  }
}
