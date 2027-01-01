// The figures that every repository is expected to measure. No database and no network, so that each case can be tested.
import type { Measurement } from "./report.ts"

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
