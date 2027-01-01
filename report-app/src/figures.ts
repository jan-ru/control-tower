// The figures that every repository is expected to measure, and the groups that its gates are shown in. No database and
// no network, so that each case can be tested.
import type { Flag, Gate, Measurement, Report } from "./report.ts"

export type Figure = "tests" | "coverage" | "type_errors" | "lint_errors" | "secrets" | "scorecard"

/** Why a figure does not apply to a repository, as sources.toml says. */
export type NotApplicable = Readonly<Partial<Record<Figure, string>>>

/** Each with its words in a sentence and where a measurement holds it. scripts/sources.py has the same names. */
export const FIGURES: Readonly<Record<Figure, { readonly name: string; readonly of: (from: Measurement) => unknown }>> = {
  tests: { name: "tests", of: ({ quality }) => quality?.tests },
  coverage: { name: "coverage", of: ({ quality }) => quality?.coverage_pct },
  type_errors: { name: "type errors", of: ({ quality }) => quality?.type_errors },
  lint_errors: { name: "lint errors", of: ({ quality }) => quality?.lint_errors },
  secrets: { name: "secrets found", of: ({ security }) => security?.secrets_found },
  scorecard: { name: "OpenSSF Scorecard", of: ({ security }) => security?.scorecard }
}

export const isFigure = (name: string): name is Figure => Object.hasOwn(FIGURES, name)

/** The expected figures that a measurement lacks and that are not marked as not applicable. */
export const missing = (from: Measurement, not: NotApplicable = {}): Figure[] =>
  (Object.keys(FIGURES) as Figure[])
    .filter((figure) => FIGURES[figure].of(from) === undefined && not[figure] === undefined)

/** A flag per measurement that lacks an expected figure. The report itself does not hold these. */
export const gaps = ({ measurements = [] }: Report, not?: NotApplicable): Flag[] => measurements.flatMap((from) => {
  const lacks = missing(from, not)
  return lacks.length === 0 ? [] : [{
    level: "note", area: "measurement",
    text: `Expected, not measured: ${lacks.map((figure) => FIGURES[figure].name).join(", ")}`,
    ...(from.artifact === undefined ? {} : { artifact: from.artifact })
  } as const]
})

/** The groups of gates, each with the words that lead to it. General words only: this file is public. */
export const GROUPS: ReadonlyArray<{ readonly name: string; readonly words: ReadonlyArray<string> }> = [
  { name: "Tests", words: ["test", "tests", "pytest", "coverage"] },
  { name: "Types", words: ["typecheck", "types", "ty"] },
  { name: "Lint", words: ["lint", "ruff", "actionlint"] },
  { name: "Build", words: ["build"] },
  { name: "Dependencies", words: ["deps", "deptry"] },
  { name: "Features", words: ["features"] }
]
const OTHER = "Other checks"

const groupOf = ({ name }: Gate): string => {
  const words = name.toLowerCase().split(/[^a-z0-9]+/)
  return GROUPS.find((group) => group.words.some((word) => words.includes(word)))?.name ?? OTHER
}

/** The gates in their groups: each group, also an empty one, and the others only when there are any. */
export const grouped = (gates: ReadonlyArray<Gate>): Array<{ name: string; gates: ReadonlyArray<Gate> }> =>
  [...GROUPS.map(({ name }) => name), OTHER]
    .map((name) => ({ name, gates: gates.filter((gate) => groupOf(gate) === name) }))
    .filter(({ name, gates: own }) => name !== OTHER || own.length > 0)
