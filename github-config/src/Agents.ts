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

const isOpen = (line: string) => line.trimStart().startsWith("<!-- shared:")
const isClose = (line: string) => line.trim() === CLOSE

/**
 * A file's title: its first non-blank line, and only if that starts with `# `; the index, or -1 when there is none.
 * A `# ` line further down (a comment in a code fence, a heading after front matter) is never taken for it.
 */
const titleIndex = (lines: ReadonlyArray<string>): number => {
  const first = lines.findIndex((line) => line.trim() !== "")
  return first !== -1 && lines[first]!.startsWith("# ") ? first : -1
}

/**
 * The block for `policy`: the policy below its first `# ` line, trimmed, between the markers. Not `titleIndex`: the
 * policy opens with a source note above its title, and is control-tower's own text, with no fence before the title.
 */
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

/**
 * `existing` with `shared` in place of its block; else right after its title (the text above and including it kept
 * byte for byte, the blank lines after it collapsed to one); else at the top of the whole text, unchanged; or a new
 * AGENTS.md when there is no file.
 */
export const splice = (existing: string | undefined, shared: string): Spliced => {
  if (existing === undefined) return { ok: true, text: `# AGENTS.md\n\n${shared}\n## This repository\n` }
  const lines = existing.split("\n")
  const at = locate(lines)
  if (at.kind === "broken") return { ok: false, problem: at.problem }
  const sharedLines = shared.replace(/\n$/, "").split("\n")
  if (at.kind === "block") {
    return { ok: true, text: [...lines.slice(0, at.from), ...sharedLines, ...lines.slice(at.to + 1)].join("\n") }
  }
  const title = titleIndex(lines)
  if (title === -1) return { ok: true, text: `${shared}\n${existing}` }
  const rest = lines.slice(title + 1)
  const firstContent = rest.findIndex((line) => line.trim() !== "")
  const tail = (firstContent === -1 ? [] : rest.slice(firstContent)).join("\n")
  return { ok: true, text: `${lines.slice(0, title + 1).join("\n")}\n\n${shared}\n${tail}` }
}

/** What `CLAUDE.md` is in a repository: absent, a regular file, a symlink (with its target), or something else. */
export type Entry =
  | { readonly kind: "missing" }
  | { readonly kind: "file" }
  | { readonly kind: "link"; readonly target: string }
  | { readonly kind: "other" }

/** The 1-based line within the blocks where they first differ, or the shorter one's length + 1. */
const firstDifference = (a: string, b: string): number => {
  const x = a.split("\n")
  const y = b.split("\n")
  const at = x.findIndex((line, i) => line !== y[i])
  return (at === -1 ? Math.min(x.length, y.length) : at) + 1
}

/** What is wrong with a repository's AGENTS.md (its text, or undefined) and CLAUDE.md (its entry), against `shared`. */
export const problems = (agents: string | undefined, claude: Entry, shared: string): ReadonlyArray<string> => {
  const found: Array<string> = []
  if (agents === undefined) {
    found.push(`${FILE} is missing`)
  } else {
    const had = read(agents)
    if (had.kind === "broken") found.push(`${FILE} ${had.problem}`)
    else if (had.kind === "none") found.push(`${FILE} has no shared block`)
    else if (had.text !== shared) {
      found.push(`${FILE}'s shared block differs from docs/policies/agents.md (first at line ${firstDifference(had.text, shared)})`)
    }
  }
  if (claude.kind === "missing") found.push(`${LINK} is missing; it should be a link to ${FILE}`)
  else if (claude.kind === "file") found.push(`${LINK} is a file, not a link to ${FILE}`)
  else if (claude.kind === "link") {
    if (claude.target !== FILE) found.push(`${LINK} links to ${claude.target}, not ${FILE}`)
  } else found.push(`${LINK} is not a link to ${FILE}`)
  return found
}
