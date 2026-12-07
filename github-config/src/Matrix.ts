/**
 * The repositories as a table: one row per managed repository, one column per setting in
 * `Settings.columns`. Pure: `Cli.ts` reads GitHub and prints what `render` returns.
 *
 * From live settings, each cell shows what GitHub has and is marked when the config wants
 * something else (what the next `pnpm deploy` would change). From the config alone, each
 * cell shows the declared value and nothing is marked.
 */
import type { LiveSettings } from "./GitHub.ts"
import type { Settings } from "./Repos.ts"
import { type Column, columns, type Value } from "./Settings.ts"

export interface Cell {
  /** What the cell shows: the live value, or the declared one when there is no live one. */
  readonly shown: Value
  /** The value the config wants. */
  readonly declared: Value
  readonly differs: boolean
}

export interface Row {
  readonly repository: string
  /** `false` when GitHub has no such repository. */
  readonly exists: boolean
  readonly cells: ReadonlyArray<Cell>
}

export interface Matrix {
  readonly source: "live" | "config"
  readonly columns: ReadonlyArray<Column>
  readonly rows: ReadonlyArray<Row>
}

const declaredRow = (repo: Settings, exists: boolean): Row => ({
  repository: repo.name,
  exists,
  cells: columns.map((c) => {
    const declared = c.declared(repo)
    return { shown: declared, declared, differs: false }
  })
})

/** The matrix of what `Repos.ts` declares. */
export const fromConfig = (repos: ReadonlyArray<Settings>): Matrix => ({
  source: "config",
  columns,
  rows: repos.map((repo) => declaredRow(repo, true))
})

/** The matrix of what GitHub has, marked against `Repos.ts`. `live` is `undefined` for a missing repository. */
export const fromLive = (
  repos: ReadonlyArray<readonly [Settings, LiveSettings | undefined]>
): Matrix => ({
  source: "live",
  columns,
  rows: repos.map(([repo, live]) =>
    live === undefined ? declaredRow(repo, false) : {
      repository: repo.name,
      exists: true,
      cells: columns.map((c) => {
        const shown = c.live(live)
        const declared = c.declared(repo, live)
        return { shown, declared, differs: shown !== declared }
      })
    }
  )
})

/** The number of cells a deploy would change, and of repositories it would create. */
export const changes = (matrix: Matrix): number =>
  matrix.rows.reduce((n, row) => n + (row.exists ? row.cells.filter((c) => c.differs).length : 1), 0)

const MARK = "*"
const WIDEST = 28

/** A value as one short line: booleans as yes/no, an unset value as "-". */
export const show = (value: Value): string => {
  const text = value === null || value === "" ? "-" : typeof value === "boolean" ? (value ? "yes" : "no") : value
  return text.length > WIDEST ? `${text.slice(0, WIDEST - 1)}…` : text
}

/** The matrix as aligned text, with a note under it for every marked cell. */
export const render = (matrix: Matrix, owner: string): string => {
  const header = ["repository", ...matrix.columns.map((c) => c.header)]
  const body = matrix.rows.map((row) => [
    row.exists ? row.repository : `${row.repository} ${MARK}`,
    ...row.cells.map((cell) => cell.differs ? `${show(cell.shown)} ${MARK}` : show(cell.shown))
  ])
  const widths = header.map((h, i) => Math.max(h.length, ...body.map((line) => line[i]!.length)))
  const line = (cells: ReadonlyArray<string>) => cells.map((c, i) => c.padEnd(widths[i]!)).join("  ").trimEnd()

  const notes = matrix.rows.flatMap((row) =>
    !row.exists
      ? [`${owner}/${row.repository}: does not exist; a deploy would create it`]
      : row.cells.flatMap((cell, i) =>
        cell.differs
          ? [`${owner}/${row.repository}: ${matrix.columns[i]!.name}: ${JSON.stringify(cell.shown)} → ${
            JSON.stringify(cell.declared)
          }`]
          : []
      )
  )
  const footer = matrix.source === "config"
    ? ["", "From Repos.ts only; GitHub was not read. A \"-\" is not managed."]
    : notes.length === 0
    ? ["", "Live from GitHub; everything matches Repos.ts."]
    : ["", `Live from GitHub. ${MARK} differs from Repos.ts; a deploy would change:`, ...notes.map((n) => `  ${n}`)]

  return [line(header), line(widths.map((w) => "-".repeat(w))), ...body.map(line), ...footer].join("\n")
}
