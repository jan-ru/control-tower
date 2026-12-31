import { type Content, type Html, html } from "../html.ts"
import type { Attention, Difference, Overview, Row } from "../model.ts"
import type { Report } from "../report.ts"
import {
  about, age, count, flagText, JOB_MARKS, level, lines, link, muted, NO_REPORT, none, number, page, part,
  reasons, repositoryLink, section, stateText, STATES, table, time
} from "./layout.ts"

const attention = (flags: ReadonlyArray<Attention>, complete: boolean): Content =>
  flags.length === 0
    ? html`<p>${complete ? "Nothing needs attention." : "No flags in the reports that were read."}</p>`
    : table("Needs attention",
      [{ title: "Level" }, { title: "Repository", width: "name" }, { title: "Artifact" },
        { title: "What", width: "wide" }],
      flags.map(({ repo, flag }) =>
        [level(flag.level), repositoryLink(repo), flag.artifact ?? muted("whole repository"), flagText(flag)]))

const missing = (rows: ReadonlyArray<Row>, now: number): Content => table("Missing reports",
  [{ title: "Repository", width: "name" }, { title: "Last report", width: "wide" }],
  rows.map(({ repo, receivedAt }) => [repositoryLink(repo), receivedAt === undefined
    ? STATES.never
    : `${time(receivedAt)}, ${age(receivedAt, now)} ago`]))

const releases = (report: Report, now: number): Content => part(report, "releases", ({ latest }, complete) =>
  latest.length === 0 ? none("No release yet.", complete) : lines(latest.map((release) =>
    about(release.artifact, [link(release.url, release.tag), muted(`, ${age(release.published_at, now)} ago`)]))))

const severe = ({ critical, high }: { readonly critical: number; readonly high: number }): Html => {
  const counted = (value: number, name: string): Content =>
    value === 0 ? `0 ${name}` : html`<strong>${number(value)} ${name}</strong>`
  return html`${counted(critical, "critical")}, ${counted(high, "high")}`
}

/** The advisories that the measurements counted, of the artifacts of which no release is checked. */
const measuredAdvisories = ({ measurements = [], advisories }: Report): Content[] =>
  measurements.flatMap(({ artifact, security }) =>
    security?.vulnerabilities === undefined || advisories?.releases.some((release) => release.artifact === artifact)
      ? []
      : [about(artifact, html`${severe(security.vulnerabilities)} ${
        muted(`(${security.vulnerabilities.scanner}, when measured)`)}`)])

const advisories = (report: Report): Content => {
  const measured = measuredAdvisories(report)
  if (report.advisories === undefined && reasons(report, "advisories") === "" && measured.length > 0) {
    return lines(measured)
  }
  return part(report, "advisories", ({ releases }, complete) => {
    const checked = releases.flatMap((release) => {
      if (release.sbom === "unreadable") return [about(release.artifact, "SBOM could not be read")]
      const { artifact, counts, development } = release
      return [about(artifact, severe(counts)),
        ...(development ? [about(artifact, html`development tools ${severe(development.counts)}`)] : [])]
    })
    const all = [...checked, ...measured]
    return all.length === 0 ? none("No release was checked.", complete) : lines(all)
  })
}

const gates = (report: Report): Content => part(report, "measurements", (measurements, complete) =>
  measurements.length === 0 ? none("No measurement yet.", complete) : lines(measurements.map(({ artifact, gates }) => {
    if (gates === undefined) return about(artifact, "Not measured")
    const failed = gates.filter(({ passed }) => !passed).map(({ name }) => name)
    return about(artifact, failed.length === 0
      ? `None of ${gates.length}`
      : html`<strong>${failed.join(", ")}</strong>`)
  })))

const jobs = (report: Report): Content => part(report, "jobs", (all, complete) => {
  if (all.length === 0) return none("No jobs.", complete)
  const wrong = all.filter(({ state }) => state !== "ok")
  return wrong.length === 0
    ? html`<p>None of ${all.length}</p>`
    : lines(wrong.map(({ name, state }) => html`${JOB_MARKS[state]} ${name}: <strong>${state}</strong>`))
})

const status = (rows: ReadonlyArray<Row>, now: number): Content => table("Status", [
  { title: "Repository", width: "name" }, { title: "State" }, { title: "Latest release" },
  { title: "Critical and high advisories" }, { title: "Failed gates" }, { title: "Jobs that are not ok" },
  { title: "Age of the report" }
], rows.map((row) => {
  const { repo, receivedAt, report } = row
  return report === undefined || receivedAt === undefined
    ? [repositoryLink(repo), stateText(row), muted(NO_REPORT)]
    : [repositoryLink(repo), stateText(row), releases(report, now), advisories(report), gates(report), jobs(report),
      age(receivedAt, now)]
}))

const differences = (found: ReadonlyArray<Difference>, complete: boolean): Content =>
  found.length === 0
    ? html`<p>No version differences${complete ? "" : " in the reports that were read"}.</p>`
    : html`<p>The same direct dependency, at different versions in two or more repositories.</p>
${table("Version differences",
  [{ title: "Package" }, { title: "Kind" }, { title: "Versions, the highest first", width: "wide" }],
  found.map(({ name, ecosystem, versions }) => [name, ecosystem, lines(versions.map(({ version, repos }) =>
    html`<strong>${version}:</strong> ${repos.join(", ")}`))]))}`

/** The page with the state of all repositories, at the time `now` in milliseconds. */
export const overviewPage = ({ rows, attention: flags, missing: gone, differences: found }: Overview,
  now: number): Html => {
  const complete = rows.every(({ state }) => state === "read")
  return page("Repository reports", [
    html`<p class="muted">${count(rows.length, "repository", "repositories")}, as of ${time(now)}</p>\n`,
    section("Needs attention", attention(flags, complete)),
    gone.length === 0 ? undefined : section("Missing reports", missing(gone, now)),
    section("Status", status(rows, now)),
    section("Version differences", differences(found, complete))
  ])
}
