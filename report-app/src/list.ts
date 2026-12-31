/** A repository that reports, as sources.toml lists it. */
export interface Listed {
  readonly repo: string
  readonly id: number
  readonly defaultBranch: string
}

interface Source {
  readonly repo?: unknown
  readonly id?: unknown
  readonly default_branch?: unknown
}

/**
 * The repositories of a parsed sources.toml, one entry each, in order. scripts/sources.py checks the values and that
 * the sources of one repository agree; this only refuses to build a list with a hole in it.
 */
export function listed(toml: unknown): Listed[] {
  const sources = (toml as { source?: unknown } | null)?.source
  if (!Array.isArray(sources) || sources.length === 0) throw new Error("sources.toml: no source")
  const entries = new Map<string, Listed>()
  for (const { repo, id, default_branch: defaultBranch } of sources as Source[]) {
    if (typeof repo !== "string") throw new Error("sources.toml: a source without a repo")
    if (typeof id !== "number") throw new Error(`sources.toml: ${repo} has no id`)
    if (typeof defaultBranch !== "string") throw new Error(`sources.toml: ${repo} has no default_branch`)
    entries.set(repo, { repo, id, defaultBranch })
  }
  return [...entries.values()]
}
