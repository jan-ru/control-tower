import { isFigure, type NotApplicable } from "./figures.ts"

/** A repository that reports, as sources.toml lists it. */
export interface Listed {
  readonly repo: string
  readonly id: number
  readonly defaultBranch: string
  readonly notApplicable?: NotApplicable
}

interface Source {
  readonly repo?: unknown
  readonly id?: unknown
  readonly default_branch?: unknown
  readonly not_applicable?: unknown
}

function notApplicable(repo: string, value: unknown): NotApplicable {
  const refuse = (what: string) => new Error(`sources.toml: ${repo}: not_applicable ${what}`)
  const entries = typeof value === "object" && value !== null && !Array.isArray(value) ? Object.entries(value) : []
  if (entries.length === 0) throw refuse("is not a table of figures with reasons")
  for (const [name, reason] of entries) {
    if (!isFigure(name)) throw refuse(`names an unknown figure, ${name}`)
    if (typeof reason !== "string" || reason.trim() === "") throw refuse(`gives no reason for ${name}`)
  }
  return value as NotApplicable
}

/**
 * The repositories of a parsed sources.toml, one entry each, in order. scripts/sources.py checks the values and that
 * the sources of one repository agree; this only refuses to build a list with a hole in it, or with a figure that the
 * app cannot show.
 */
export function listed(toml: unknown): Listed[] {
  const sources = (toml as { source?: unknown } | null)?.source
  if (!Array.isArray(sources) || sources.length === 0) throw new Error("sources.toml: no source")
  const entries = new Map<string, Listed>()
  for (const { repo, id, default_branch: defaultBranch, not_applicable: table } of sources as Source[]) {
    if (typeof repo !== "string") throw new Error("sources.toml: a source without a repo")
    if (typeof id !== "number") throw new Error(`sources.toml: ${repo} has no id`)
    if (typeof defaultBranch !== "string") throw new Error(`sources.toml: ${repo} has no default_branch`)
    const optional = table === undefined ? {} : { notApplicable: notApplicable(repo, table) }
    entries.set(repo, { repo, id, defaultBranch, ...optional })
  }
  return [...entries.values()]
}
