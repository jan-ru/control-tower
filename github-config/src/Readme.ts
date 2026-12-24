/**
 * The standard for a repository's root README (docs/policies/readme.md, ADR-0046): what a README falls
 * short on, and that compared with the shortfalls `Repos.ts` accepts as the baseline. Pure.
 */

export const README = "README.md"

/** Everything a README can fall short on. No entry holds a count, so a baseline changes only when one is resolved. */
export const SHORTFALLS = [
  "is missing",
  "title is not the repository's name",
  "has no badge",
  "has more than 3 badges",
  "has no mission before its first section",
  "has no Contents section",
  "has no Documentation section",
  "sections are out of order"
] as const
export type Shortfall = typeof SHORTFALLS[number]

/** The second-level headings with a fixed name, in their fixed order. */
const SECTIONS: ReadonlyArray<string> = ["Contents", "Quick start", "Documentation", "License and security"]
const MAX_BADGES = 3

/** An image, linked or not. */
const IMAGE = /\[!\[[^\]]*\]\([^)]*\)\]\([^)]*\)|!\[[^\]]*\]\([^)]*\)/g

/** The lines outside fenced code. A fence closes on a line of the same character, at least as long as it opened. */
const outsideFences = (lines: ReadonlyArray<string>): ReadonlyArray<string> => {
  let fence: string | undefined
  return lines.filter((line) => {
    const mark = /^ {0,3}(`{3,}|~{3,})(.*)$/.exec(line)
    if (fence === undefined) {
      fence = mark?.[1]
      return mark === null
    }
    if (mark !== null && mark[1]!.startsWith(fence) && mark[2]!.trim() === "") fence = undefined
    return false
  })
}

/** How many badges a line holds: its images, if it holds nothing else. */
const badgesOn = (line: string): number => line.replace(IMAGE, "").trim() === "" ? (line.match(IMAGE) ?? []).length : 0

/** What the README `text` (undefined when there is none) of `repo` falls short on, in the order of `SHORTFALLS`. */
export const shortfalls = (
  text: string | undefined,
  repo: { readonly name: string; readonly hasCi: boolean }
): ReadonlyArray<Shortfall> => {
  if (text === undefined) return ["is missing"]
  const all = text.split(/\r?\n/)
  const lines = outsideFences(all)
  const firstSection = lines.findIndex((line) => line.startsWith("## "))
  const top = firstSection === -1 ? lines : lines.slice(0, firstSection)
  const badges = top.reduce((sum, line) => sum + badgesOn(line), 0)
  const hasMission = top.some((line) => line.trim() !== "" && !/^#{1,6} /.test(line) && badgesOn(line) === 0)
  const headings = lines.filter((line) => line.startsWith("## ")).map((line) => line.slice(3).trim())
  const places = SECTIONS.map((name) => headings.indexOf(name)).filter((at) => at !== -1)

  const found: Array<Shortfall> = []
  if (all[0]!.trimEnd() !== `# ${repo.name}`) found.push("title is not the repository's name")
  if (repo.hasCi && badges === 0) found.push("has no badge")
  if (badges > MAX_BADGES) found.push("has more than 3 badges")
  if (!hasMission) found.push("has no mission before its first section")
  if (!headings.includes("Contents")) found.push("has no Contents section")
  if (!headings.includes("Documentation")) found.push("has no Documentation section")
  if (places.some((at, i) => i > 0 && at < places[i - 1]!)) found.push("sections are out of order")
  return found
}

/**
 * The findings: each shortfall `accepted` does not hold, and each accepted one that no longer holds. A missing
 * README says nothing about the accepted ones, so it is then the only finding.
 */
export const compare = (found: ReadonlyArray<Shortfall>, accepted: ReadonlyArray<Shortfall>): ReadonlyArray<string> => [
  ...found.filter((shortfall) => !accepted.includes(shortfall)).map((shortfall) => `${README} ${shortfall}`),
  ...(found.includes("is missing") ? [] : accepted.filter((shortfall) => !found.includes(shortfall)))
    .map((shortfall) => `remove "${shortfall}" from readmeShortfalls: it no longer holds`)
]
