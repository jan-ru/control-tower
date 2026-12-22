/**
 * The shared block at the top of every repository's AGENTS.md (ADR-0045): built from
 * docs/policies/agents.md, read out of a file, and spliced into one. Pure.
 *
 * The block runs from the line that opens with `<!-- shared:` through the line `<!-- /shared -->`.
 * Everything outside it is the repository's own and is never touched.
 */

export const OPEN = "<!-- shared: generated from jan-ru/control-tower docs/policies/agents.md; edit it there, not here -->"
export const CLOSE = "<!-- /shared -->"
/** The file that carries the block, and the name every other agent reads it under (a symlink). */
export const FILE = "AGENTS.md"
export const LINK = "CLAUDE.md"

const isOpen = (line: string) => line.startsWith("<!-- shared:")
const isClose = (line: string) => line.trim() === CLOSE

/** The block for `policy`: the policy below its first `# ` line, trimmed, between the markers. */
export const block = (policy: string): string => {
  const lines = policy.split("\n")
  const title = lines.findIndex((line) => line.startsWith("# "))
  const body = lines.slice(title + 1).join("\n").trim()
  return `${OPEN}\n${body}\n${CLOSE}\n`
}

export type Read =
  | { readonly kind: "none" }
  | { readonly kind: "block"; readonly text: string }
  | { readonly kind: "broken"; readonly problem: string }

/** Where the block is, as line indexes, or why there is none to use. */
const locate = (lines: ReadonlyArray<string>):
  | { readonly kind: "none" }
  | { readonly kind: "block"; readonly from: number; readonly to: number }
  | { readonly kind: "broken"; readonly problem: string } => {
  const opens = lines.flatMap((line, i) => (isOpen(line) ? [i] : []))
  const closes = lines.flatMap((line, i) => (isClose(line) ? [i] : []))
  if (opens.length === 0 && closes.length === 0) return { kind: "none" }
  if (opens.length > closes.length) return { kind: "broken", problem: "has an opening marker without its closing one" }
  if (closes.length > opens.length || closes[0]! < opens[0]!) {
    return { kind: "broken", problem: "has a closing marker without its opening one" }
  }
  if (opens.length > 1) return { kind: "broken", problem: "has more than one shared block" }
  return { kind: "block", from: opens[0]!, to: closes[0]! }
}

export const read = (text: string): Read => {
  const lines = text.split("\n")
  const at = locate(lines)
  return at.kind === "block" ? { kind: "block", text: `${lines.slice(at.from, at.to + 1).join("\n")}\n` } : at
}

export type Spliced = { readonly ok: true; readonly text: string } | { readonly ok: false; readonly problem: string }

/** `existing` with `shared` in place of its block, or after its title, or a new AGENTS.md when there is none. */
export const splice = (existing: string | undefined, shared: string): Spliced => {
  if (existing === undefined) return { ok: true, text: `# AGENTS.md\n\n${shared}\n## This repository\n` }
  const lines = existing.split("\n")
  const at = locate(lines)
  if (at.kind === "broken") return { ok: false, problem: at.problem }
  const sharedLines = shared.replace(/\n$/, "").split("\n")
  if (at.kind === "block") {
    return { ok: true, text: [...lines.slice(0, at.from), ...sharedLines, ...lines.slice(at.to + 1)].join("\n") }
  }
  const title = lines.findIndex((line) => line.startsWith("# "))
  const rest = lines.slice(title + 1)
  const firstContent = rest.findIndex((line) => line.trim() !== "")
  const tail = (firstContent === -1 ? [] : rest.slice(firstContent)).join("\n")
  const head = title === -1 ? "" : `${lines[title]}\n\n`
  return { ok: true, text: `${head}${shared}\n${tail}` }
}
