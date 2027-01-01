import { type Figure, grouped, type NotApplicable } from "../figures.ts"
import { type Content, type Html, html } from "../html.ts"
import { flagsOf, RANK as LEVEL_RANK, type Row } from "../model.ts"
import type {
  BareRelease, Counts, Delivery, Dependencies, DirectDependency, Flag, Gate, Job, Link, Measurement, Report
} from "../report.ts"
import { advisories } from "./advisories.ts"
import {
  ago, count, day, facts, FAILED, flagText, JOB_MARKS, level, lines, link, muted, NO_REPORT, none, number, page, part,
  reasons, section, stateText, subject, table, time, unread, words
} from "./layout.ts"

const NOT_MEASURED = "Not measured"

/** The value as `show` writes it, or that it was not measured: left out is never 0. */
const measured = <Value>(value: Value | undefined, show: (value: Value) => Content): Content =>
  value === undefined ? muted(NOT_MEASURED) : show(value)

/** As `measured`, for a figure that is expected of every repository, unless `not` tells why it does not apply. */
const expected = <Value>(
  figure: Figure, not: NotApplicable, value: Value | undefined, show: (value: Value) => Content
): Content => {
  if (value !== undefined) return show(value)
  const reason = not[figure]
  return muted(reason === undefined ? "Expected, not measured" : `Does not apply: ${reason}`)
}

const names = (gates: ReadonlyArray<Gate>): string => gates.map(({ name }) => name).join(", ")

const outcome = (gates: ReadonlyArray<Gate>): Content => {
  if (gates.length === 0) return muted("Not reported")
  const passed = gates.filter((gate) => gate.passed), failed = gates.filter((gate) => !gate.passed)
  if (failed.length === 0) return `passed (${names(passed)})`
  return [html`${FAILED}: <strong>${names(failed)}</strong>`,
    passed.length === 0 ? undefined : `; passed: ${names(passed)}`]
}

/** A line per group: the failed gates, then the passed ones, by the repository's own names. */
const groups = (all: ReadonlyArray<Gate>): Content =>
  lines(grouped(all).map(({ name, gates }) => html`<strong>${name}</strong>: ${outcome(gates)}`))

const named = (values: Readonly<Record<string, number | boolean>>): string =>
  Object.entries(values).map(([name, value]) => `${words(name)} ${typeof value === "boolean" ? (value ? "yes" : "no")
    : value}`).join(", ")

const measurement = ({ artifact, commit, ref, measured_at: at, gates, quality, security, performance, extra }:
  Measurement, now: number, not: NotApplicable = {}): Content =>
  [html`<h3>${subject(artifact)}</h3>\n`, facts(`Measurement: ${subject(artifact)}`, [
    ["Measured", `${time(at)}, ${ago(at, now)}`],
    ["Of", `${ref} at ${commit.slice(0, 7)}`],
    ["Gates", gates === undefined ? muted("No gates") : groups(gates)],
    ["Coverage", expected("coverage", not, quality?.coverage_pct, (percentage) => `${percentage.toFixed(1)} %`)],
    ["Tests", expected("tests", not, quality?.tests, ({ passed, failed, skipped }) => [
      `${number(passed)} passed, ${number(failed)} failed`,
      skipped === undefined ? undefined : `, ${number(skipped)} skipped`
    ])],
    ["Lint errors", expected("lint_errors", not, quality?.lint_errors, number)],
    ["Type errors", expected("type_errors", not, quality?.type_errors, number)],
    ["Advisories when measured", measured(security?.vulnerabilities, ({ scanner, ...counts }) =>
      `${Object.entries(counts).map(([severity, value]) => `${value} ${severity}`).join(", ")} (${scanner})`)],
    ["Secrets found", expected("secrets", not, security?.secrets_found, number)],
    ["OpenSSF Scorecard", expected("scorecard", not, security?.scorecard, ({ version, score, checks }) => [
      html`<p>${score} of 10 (${version})</p>`, checks && html`<p>${named(checks)}</p>`])],
    ["Lighthouse, 0 to 1", measured(performance?.lighthouse, named)],
    ...(extra === undefined ? [] : [["Measured only here", named(extra)] as const])
  ])]

const bare = (releases: ReadonlyArray<BareRelease>, complete: boolean): string => releases.length === 0
  ? complete ? "None" : "None in what was read"
  : releases.map(({ tag, published_at: at }) => `${tag} (${day(at)})`).join(", ")

/** `checked`: whether the advisories were read, with which the releases without an SBOM are found. */
const releases = ({ last_change: changed, latest, without_metrics: noMetrics, without_sbom: noSbom }:
  NonNullable<Report["releases"]>, complete: boolean, checked: boolean, now: number): Content => [
  latest.length === 0 ? none("No release yet.", complete) : table("Latest releases",
    [{ title: "Artifact" }, { title: "Latest release" }, { title: "Published" }, { title: "Commits since" }],
    latest.map(({ artifact, tag, url, published_at: at, commits_since: since, counted, unmatched }) => [
      subject(artifact), link(url, tag), `${time(at)}, ${ago(at, now)}`, [
        `${count(since, "commit")} to ${counted === "paths" ? "its packages" : "the whole repository"}`,
        unmatched ? html`<p>${muted(`${count(unmatched, "package")} not found on the default branch`)}</p>` : undefined
      ]
    ])),
  facts("Releases as a whole", [
    ["Last change on the default branch", time(changed)],
    ["Releases without metrics.json", bare(noMetrics, complete)],
    ["Releases without an SBOM", noSbom === undefined ? muted("Not known") : bare(noSbom, complete && checked)]
  ])
]

const duration = (hours: number): string =>
  hours < 48 ? `${hours.toFixed(1)} hours` : `${(hours / 24).toFixed(1)} days`

const delivery = (entries: ReadonlyArray<Delivery>, complete: boolean): Content =>
  entries.length === 0 ? none("No delivery figures yet.", complete) : [table("Delivery", [
    { title: "Artifact" }, { title: "Since" }, { title: "Releases" }, { title: "Time from commit to release, median" },
    { title: "Followed by a fix release" }
  ], entries.map((entry) => [
    subject(entry.artifact),
    `${time(entry.since)}${entry.full ? "" : ", its first release"}`,
    number(entry.releases),
    measured(entry.lead_time_hours, (hours) => `${duration(hours)}, over ${count(entry.commits, "commit")}`),
    entry.settled === 0
      ? muted("None settled yet")
      : `${number(entry.fix_releases)} of ${number(entry.settled)} settled`
  ])), html`<p class="muted">A release is settled when it is known whether a fix release followed.</p>`]

/** `total`: how many the SBOM has; the program leaves out a local one and one whose name does not fit. */
const direct = (all: ReadonlyArray<DirectDependency>, total = all.length): Content => [
  total > all.length ? html`<p>${
    count(total - all.length, "direct dependency is", "direct dependencies are")} not named.</p>\n` : undefined,
  all.length > 0 ? directTable(all) : total === 0 ? html`<p>No direct dependencies.</p>\n` : undefined
]

const directTable = (all: ReadonlyArray<DirectDependency>): Html =>
  html`<details><summary>Direct dependencies: ${all.length}</summary>
${table("Direct dependencies", [
    { title: "Package", kind: "wide" }, { title: "Version" }, { title: "Kind" }, { title: "Used for" },
    { title: "Components it brings, itself included" }
  ], all.map(({ name, version, ecosystem, scope, footprint }) =>
    [name, version ?? muted("Not known"), ecosystem, scope === "dev" ? "development" : scope, number(footprint)]))}
</details>\n`

const dependencies = (entries: ReadonlyArray<Dependencies>, complete: boolean): Content =>
  entries.length === 0 ? none("No release has a list of dependencies.", complete) : entries.map((release) => {
    const { direct: own, transitive, all } = release.totals
    const totals = [own === undefined ? [] : `${number(own)} direct`,
      transitive === undefined ? [] : `${number(transitive)} transitive`, `${number(all)} in all`].flat().join(", ")
    return [
      html`<h3>${subject(release.artifact)}, ${release.tag}</h3>\n<p>${totals}.</p>\n`,
      release.direct === undefined
        ? html`<p>The SBOM does not tell which are direct.</p>\n`
        : direct(release.direct, own),
      release.several_versions && [html`<h4>Present at more than one version</h4>\n`, table("More than one version",
        [{ title: "Package", kind: "wide" }, { title: "Versions", kind: "wide" }],
        release.several_versions.map(({ name, versions }) => [name, versions.join(", ")]))]
    ]
  })

const KINDS: Readonly<Record<Job["kind"], string>> =
  { schedule: "scheduled", dependabot: "Dependabot", watched: "watched workflow" }

const jobs = (all: ReadonlyArray<Job>, complete: boolean): Content =>
  all.length === 0 ? none("No scheduled jobs and no watched workflows.", complete) : table("Jobs", [
    { title: "Job" }, { title: "State" }, { title: "Kind" }, { title: "Runs on" }, { title: "Last run" },
    { title: "Last success" }
  ], all.toSorted((a, b) => Number(a.state === "ok") - Number(b.state === "ok")).map((job) => [
    job.name,
    job.state === "ok" ? job.state : html`${JOB_MARKS[job.state]} <strong>${job.state}</strong>`,
    KINDS[job.kind],
    job.schedule.length === 0 ? muted("Not known") : lines(job.schedule),
    job.last_run === undefined
      ? muted("None")
      : html`${link(job.last_run.url, time(job.last_run.at))} ${words(job.last_run.conclusion)}`,
    job.last_success === undefined ? muted("None") : link(job.last_success.url, time(job.last_success.at))
  ]))

const production = (days: NonNullable<Report["production"]>, complete: boolean): Content =>
  days.length === 0 ? none("No result of the production check yet.", complete) : table("Production", [
    { title: "Day" }, { title: "Result" }, { title: "Pages that failed", kind: "wide" }, { title: "Pages checked" }
  ], days.toSorted((a, b) => a.day < b.day ? 1 : a.day > b.day ? -1 : 0).map((each) => [
    each.day, each.passed ? "passed" : FAILED,
    each.failed_pages.length === 0 ? muted(each.passed ? "None" : "Not named") : lines(each.failed_pages),
    number(each.pages)
  ]))

const COUNTS: Readonly<Record<Exclude<keyof Counts, "loc_per_artifact">, string>> = {
  features: "Features",
  features_without_spec: "Features without a spec",
  specs: "Specs",
  statements: "Statements in the specs",
  statements_untested: "Statements without a test",
  check_errors: "Errors of the feature check",
  tests: "Tests",
  tests_uncited: "Tests that no spec names",
  adrs: "Decision records",
  adrs_unnamed: "Decision records that no feature names",
  baseline_files: "Files in the baseline",
  baseline_entries: "Entries in the baseline",
  known_test_failures: "Known test failures",
  infrastructure_not_in_code: "Infrastructure that is not in code",
  loc: "Lines of code",
  open_issues: "Open issues"
}

const counts = (values: Counts): Content => facts("Counts", [
  ...(Object.keys(COUNTS) as Array<keyof typeof COUNTS>).flatMap((name) => {
    const value = values[name]
    return value === undefined ? [] : [[COUNTS[name], number(value)] as const]
  }),
  ...Object.entries(values.loc_per_artifact ?? {}).map(([artifact, value]) =>
    [`Lines of code, ${artifact}`, number(value)] as const)
])

/** The counts, and the open issues, which are read apart from the others. */
const allCounts = (report: Report): Content => {
  const why = reasons(report, "open_issues"), shown = part(report, "counts", counts)
  if (why === "") return shown
  if (report.counts !== undefined) return [html`<p>Incomplete: open issues could not be read (${why}).</p>\n`, shown]
  return [reasons(report, "counts") === "" ? undefined : shown, html`<p>Open issues could not be read (${why}).</p>`]
}

const LINKS: Readonly<Record<Link["kind"], string>> = {
  workflow: "workflow", action: "action", npm: "npm package", python: "Python package", submodule: "submodule"
}

const links = (all: ReadonlyArray<Link>, complete: boolean): Content =>
  all.length === 0 ? none("It uses no other repository of the system.", complete) : table("Links",
    [{ title: "It uses" }, { title: "As" }], all.map(({ target, kind }) => [target, LINKS[kind]]))

const flags = (all: ReadonlyArray<Flag>, complete: boolean): Content => all.length === 0
  ? html`<p>${complete ? "Nothing needs attention." : "No flags in what was read."}</p>`
  : table("Needs attention", [{ title: "Level" }, { title: "Artifact", kind: "last" }, { title: "What", kind: "wide" }],
    all.toSorted((a, b) => LEVEL_RANK[a.level] - LEVEL_RANK[b.level]).map((flag) =>
      [level(flag.level), flag.artifact ?? muted("whole repository"), flagText(flag)]), true)

const capital = (text: string): string => text.charAt(0).toUpperCase() + text.slice(1)

const notRead = (report: Report): Content => report.not_read.length === 0
  ? html`<p>Everything was read.</p>`
  : lines(unread(report).map(([name, why]) => `${capital(name)}: ${why}`))

const summary = (row: Row, report: Report, receivedAt: number, now: number): Content => {
  const { made_at: made, repository, run } = report
  return [
    row.state === "missing"
      ? html`<p><strong>Missing: this is the last report, of ${ago(receivedAt, now)}.</strong></p>\n`
      : undefined,
    facts("This report", [
      ["State", stateText(row)],
      ["Received", `${time(receivedAt)}, ${ago(receivedAt, now)}`],
      ["Made", `${time(made)}, ${ago(made, now)}`],
      ["Default branch", `${repository.default_branch} at ${repository.commit.slice(0, 7)}`],
      ["Visibility", repository.private ? "Private" : "Public"],
      ...(run.url === undefined ? [] : [["Run", link(run.url, "Open the run")] as const])
    ])
  ]
}

/** The page of one repository, at the time `now` in milliseconds. */
export const repositoryPage = (row: Row, now: number): Html => {
  const { repo, receivedAt, report } = row
  const back = html`<p><a href="/">All repositories</a></p>\n`
  if (report === undefined || receivedAt === undefined) return page(repo, [back, html`<p>${NO_REPORT}</p>`])
  return page(repo, [
    back,
    summary(row, report, receivedAt, now),
    section("Needs attention", flags(flagsOf(row), row.state === "read")),
    section("Not read", notRead(report)),
    section("Measurements", part(report, "measurements", (all, complete) =>
      all.length === 0
        ? none("No measurement yet.", complete)
        : all.map((each) => measurement(each, now, row.notApplicable)))),
    section("Releases", part(report, "releases", (all, complete) =>
      releases(all, complete, reasons(report, "advisories") === "", now))),
    section("Delivery", part(report, "delivery", delivery)),
    section("Advisories", part(report, "advisories", (all, complete) => advisories(all.releases, complete, now))),
    section("Dependencies", part(report, "dependencies", dependencies)),
    section("Jobs", part(report, "jobs", jobs)),
    section("Production", part(report, "production", production)),
    section("Counts", allCounts(report)),
    section("Links", part(report, "links", links))
  ])
}
