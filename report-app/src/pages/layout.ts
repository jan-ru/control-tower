// What the pages share: the frame, tables, links, times, and the words for what is not there.
import { type Content, Html, html } from "../html.ts"
import type { Row, State } from "../model.ts"
import type { Flag, Job, Level, NotRead, Report } from "../report.ts"
import { STYLE } from "../style.ts"

const HOUR = 3_600_000

/** A whole page. The empty icon keeps a browser from asking for one. */
export const page = (title: string, content: Content): Html => html`<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>${title}</title>
<link rel="icon" href="data:,">
<style>${new Html(STYLE)}</style>
</head>
<body>
<main>
<h1>${title}</h1>
${content}
</main>
</body>
</html>
`

/** A short page that says one thing. */
export const message = (title: string, text: string): Html =>
  page(title, html`<p>${text}</p>\n<p><a href="/">All repositories</a></p>`)

export const section = (title: string, content: Content): Html =>
  html`<section><h2>${title}</h2>\n${content}\n</section>\n`

export const muted = (content: Content): Html => html`<span class="muted">${content}</span>`

const scrolling = (label: string, content: Content): Html =>
  html`<div class="scroll" tabindex="0" role="region" aria-label="${label}"><table>${content}</table></div>\n`

interface Column {
  readonly title: string
  /** For a column of repositories' names, or of long texts. */
  readonly width?: "name" | "wide"
}

/** A table that scrolls by itself. The first cell of a row is its header. A row may end early: its last cell spans. */
export const table = (
  label: string, columns: ReadonlyArray<Column>, rows: ReadonlyArray<ReadonlyArray<Content>>
): Html => {
  const width = (index: number): Html | undefined => {
    const name = columns[index]!.width
    return name && html` class="${name}"`
  }
  return scrolling(label, html`<thead><tr>${columns.map(({ title }, index) =>
    html`<th scope="col"${width(index)}>${title}</th>`)}</tr></thead>
<tbody>${rows.map((cells) => html`<tr>${cells.map((cell, index) => {
    if (index === 0) return html`<th scope="row"${width(index)}>${cell}</th>`
    const span = index === cells.length - 1 ? columns.length - index : 1
    return html`<td${width(index)}${span > 1 ? html` colspan="${span}"` : undefined}>${cell}</td>`
  })}</tr>\n`)}</tbody>`)
}

/** A table of names and values. */
export const facts = (label: string, rows: ReadonlyArray<readonly [string, Content]>): Html =>
  scrolling(label, html`<tbody class="facts">${rows.map(([name, value]) =>
    html`<tr><th scope="row">${name}</th><td class="wide">${value}</td></tr>\n`)}</tbody>`)

/** Each on a line of its own. */
export const lines = (contents: ReadonlyArray<Content>): Html[] => contents.map((content) => html`<p>${content}</p>`)

/** A link to GitHub. The schema has checked the address; any other is not made into a link. */
export const link = (url: string, text: Content): Content =>
  url.startsWith("https://github.com/") ? html`<a href="${url}">${text}</a>` : text

/** A link to a repository's own page. */
export const repositoryLink = (repo: string): Html => html`<a href="/${repo}">${repo}</a>`

export const number = (value: number): string => value.toLocaleString("en-US")

/** `1 day`, `2 days`. */
export const count = (value: number, one: string, more = `${one}s`): string =>
  `${number(value)} ${value === 1 ? one : more}`

/** The moment of a report's time. The schema allows a leap second, which `Date` does not know. */
const moment = (text: string): number => Date.parse(text.replace(/:60(?=[.Z+-])/, ":59"))

const written = (at: number): string => new Date(at).toISOString().slice(0, 16).replace("T", " ") + " UTC"

export const time = (at: string | number): string => {
  const read = typeof at === "number" ? at : moment(at)
  return Number.isNaN(read) ? String(at) : written(read)
}

/** The day of a time, in UTC. */
export const day = (at: string): string => Number.isNaN(moment(at)) ? at : written(moment(at)).slice(0, 10)

export const age = (at: string | number, now: number): string => {
  const hours = Math.floor((now - (typeof at === "number" ? at : moment(at))) / HOUR)
  if (Number.isNaN(hours)) return "unknown"
  if (hours < 1) return "less than 1 hour"
  return hours < 48 ? count(hours, "hour") : count(Math.floor(hours / 24), "day")
}

/** A word that a program wrote, such as `timed_out`. */
export const words = (text: string): string => text.replaceAll("_", " ")

/** Who an entry is about. */
export const subject = (artifact: string | undefined): string => artifact ?? "Whole repository"

/** With the artifact's name before it, when it has one. */
export const about = (artifact: string | undefined, content: Content): Content =>
  artifact === undefined ? content : html`${artifact}: ${content}`

// The words of flags are those of LEVELS in scripts/flags.py, with its marks.
const LEVELS: Readonly<Record<Level, string>> = {
  critical: "🔴", failed: "❌", high: "🟠", late: "⏰", stale: "⏳", note: "⚪", unknown: "❓"
}

const mark = (sign: string): Html => html`<span aria-hidden="true">${sign}</span>`

export const level = (of: Level): Html => html`${mark(LEVELS[of])} ${of}`

/** A flag's text, with the link to its run. */
export const flagText = ({ text, url }: Flag): Content =>
  url === undefined ? text : html`${text} ${link(url, "Open the run")}`

export const JOB_MARKS: Readonly<Record<Job["state"], Content>> = {
  ok: undefined, late: mark("⏰"), failing: mark("❌"), disabled: mark("⚪"), missing: mark("❓"),
  unrecognised: mark("❓")
}

export const FAILED: Html = html`${mark("❌")} failed`

export const STATES: Readonly<Record<State, string>> = {
  never: "Never reported", missing: "Missing", incomplete: "Incomplete", read: "Complete"
}

export const NO_REPORT = "No report has arrived yet."

/** Why this part was not read, each reason once; empty when it was. */
export const reasons = (report: Report, part: NotRead["part"]): string =>
  [...new Set(report.not_read.filter((each) => each.part === part).map(({ why }) => why))].join(", ")

/** What was not read: each part with its reasons. */
export const unread = (report: Report): Array<readonly [string, string]> =>
  [...new Set(report.not_read.map(({ part }) => part))].map((part) => [words(part), reasons(report, part)])

/** The parts of a report that are shown, each with its value. */
export type Part = Exclude<NotRead["part"], "open_issues">

/**
 * A part, with a text that tells apart why it is not there: it could not be read, or there is nothing. `show` gets
 * whether the part is complete, because an incomplete one that is empty does not say that there is nothing.
 */
export const part = <Name extends Part>(
  report: Report, name: Name, show: (value: NonNullable<Report[Name]>, complete: boolean) => Content
): Content => {
  const value = report[name], why = reasons(report, name)
  if (value === undefined) return html`<p>${why === "" ? "Nothing to report." : `Could not be read (${why}).`}</p>`
  return [
    why === "" ? undefined : html`<p>Incomplete: something could not be read (${why}).</p>\n`,
    show(value as NonNullable<Report[Name]>, why === "")
  ]
}

/** What an empty list says: its own sentence, or, when the part is incomplete, only that nothing was found. */
export const none = (sentence: string, complete: boolean): Html =>
  html`<p>${complete ? sentence : "None in what was read."}</p>`

/** The state of a report in words, with what was not read. */
export const stateText = ({ state, report }: Row): Content => [
  state === "read" ? STATES[state] : html`<strong>${STATES[state]}</strong>`,
  report === undefined || report.not_read.length === 0 ? undefined : html`<p>${muted(
    `Not read: ${unread(report).map(([name, why]) => `${name} (${why})`).join(", ")}`)}</p>`
]
