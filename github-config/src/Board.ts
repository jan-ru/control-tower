/**
 * The System board's auto-add coverage of the managed repositories. Pure: `Cli.ts` reads the board
 * through `GitHub.ts` and prints what `render` returns.
 *
 * GitHub's API names a project workflow and says whether it is enabled; it does not say which
 * repository an auto-add workflow watches. This reads that from a naming convention, not from
 * GitHub: the owner types `Auto-add to project - <repository>` (a plain hyphen-minus, one space
 * each side) when duplicating the workflow for another repository. The match is exact and
 * case-sensitive, ignoring space around the whole name. A workflow named otherwise covers nothing
 * and is listed as unattributed.
 */
import type { Settings } from "./Repos.ts"

/** A project workflow as GitHub's API reports it: its name and whether it is enabled. */
export interface Workflow {
  readonly name: string
  readonly enabled: boolean
}

/**
 * What the reader returns for a board. Each item is the name of its repository when that is under the
 * owner, `<owner>/<name>` when it is another owner's, and `undefined` for a draft (which has none).
 */
export interface BoardData {
  readonly workflows: ReadonlyArray<Workflow>
  readonly items: ReadonlyArray<string | undefined>
  /** The items the token cannot see (GitHub's type `REDACTED`): no repository, and not drafts. */
  readonly hidden: number
}

export type AutoAdd = "on" | "off" | "none"

export interface RepoCoverage {
  readonly repository: string
  /** `on`: an enabled workflow watches it; `off`: only disabled ones do; `none`: no workflow does. */
  readonly autoAdd: AutoAdd
  readonly items: number
}

export interface Coverage {
  /** One per managed repository, in `Repos.ts` order. */
  readonly repos: ReadonlyArray<RepoCoverage>
  /** Auto-add workflows that name no managed repository by the rule; they cover nothing. */
  readonly unattributed: ReadonlyArray<Workflow>
  /** Every other workflow, including the built-in "Auto-add sub-issues to project". */
  readonly otherWorkflows: ReadonlyArray<Workflow>
  /** Repositories with items that are not managed, sorted by name. */
  readonly unmanaged: ReadonlyArray<{ readonly repository: string; readonly items: number }>
  /** Items that are drafts, which belong to no repository. */
  readonly drafts: number
  /** Items the token cannot see; for a private repository that means it lacks the `repo` permission. */
  readonly hidden: number
}

const AUTO_ADD = "Auto-add to project"

/** The workflow name that watches `repository`. */
export const autoAddName = (repository: string): string => `${AUTO_ADD} - ${repository}`

// "Auto-add sub-issues to project", the other built-in, does not start with this and so is not one.
const isAutoAdd = (workflow: Workflow): boolean => workflow.name.trim().startsWith(AUTO_ADD)

/** Each managed repository's auto-add state and item count, and what on the board is not about one. */
export const coverage = (managed: ReadonlyArray<Pick<Settings, "name">>, board: BoardData): Coverage => {
  const autoAdds = board.workflows.filter(isAutoAdd)
  const watched = new Set(managed.map((m) => autoAddName(m.name)))
  const counts = new Map<string, number>()
  for (const item of board.items) if (item !== undefined) counts.set(item, (counts.get(item) ?? 0) + 1)
  const managedNames = new Set(managed.map((m) => m.name))
  return {
    repos: managed.map((m) => {
      const mine = autoAdds.filter((w) => w.name.trim() === autoAddName(m.name))
      const autoAdd: AutoAdd = mine.some((w) => w.enabled) ? "on" : mine.length > 0 ? "off" : "none"
      return { repository: m.name, autoAdd, items: counts.get(m.name) ?? 0 }
    }),
    unattributed: autoAdds.filter((w) => !watched.has(w.name.trim())),
    otherWorkflows: board.workflows.filter((w) => !isAutoAdd(w)),
    unmanaged: [...counts]
      .filter(([repository]) => !managedNames.has(repository))
      .map(([repository, items]) => ({ repository, items }))
      .sort((a, b) => (a.repository < b.repository ? -1 : a.repository > b.repository ? 1 : 0)),
    drafts: board.items.filter((i) => i === undefined).length,
    hidden: board.hidden
  }
}

/** Whether every managed repository has an enabled auto-add workflow. */
export const allAutoAdded = (c: Coverage): boolean => c.repos.every((r) => r.autoAdd === "on")

/** Workflows as lines, their states in one column. */
const workflowLines = (workflows: ReadonlyArray<Workflow>): ReadonlyArray<string> => {
  const width = Math.max(...workflows.map((w) => w.name.length))
  return workflows.map((w) => `${w.name.padEnd(width)}  ${w.enabled ? "on" : "off"}`)
}

/** The coverage as aligned text; a section with nothing in it is left out. */
export const render = (c: Coverage): string => {
  const header = ["repository", "auto-add", "items"]
  const body = c.repos.map((r) => [r.repository, r.autoAdd, String(r.items)])
  const widths = header.map((h, i) => Math.max(h.length, ...body.map((line) => line[i]!.length)))
  const line = (cells: ReadonlyArray<string>) => cells.map((cell, i) => cell.padEnd(widths[i]!)).join("  ").trimEnd()
  const section = (title: string, lines: ReadonlyArray<string>) => lines.length === 0 ? [] : ["", title, ...lines.map((l) => `  ${l}`)]
  const missing = c.repos.filter((r) => r.autoAdd !== "on").map((r) => r.repository)
  return [
    line(header),
    line(widths.map((w) => "-".repeat(w))),
    ...body.map(line),
    ...section("Other workflows:", workflowLines(c.otherWorkflows)),
    ...section("Auto-add workflows that cover no managed repository:", workflowLines(c.unattributed)),
    ...section("Items in repositories that are not managed:", c.unmanaged.map((u) => `${u.repository}  ${u.items}`)),
    ...(c.drafts === 0 ? [] : ["", `Draft items: ${c.drafts}`]),
    ...(c.hidden === 0
      ? []
      : ["", `Items this token cannot see: ${c.hidden} (a classic token needs the repo permission to see a private repository's)`]),
    "",
    missing.length === 0
      ? "Every managed repository is auto-added."
      : `${missing.length} managed ${missing.length === 1 ? "repository is" : "repositories are"} not auto-added: ${missing.join(", ")}`
  ].join("\n")
}
