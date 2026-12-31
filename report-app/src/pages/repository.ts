import { type Content, type Html, html } from "../html.ts"
import { RANK as LEVEL_RANK, type Row } from "../model.ts"
import type {
  Advisory, CheckedRelease, Counts, Delivery, Dependencies, DirectDependency, Flag, Job, Link, Measurement, Report,
  SeverityCounts, UnreadableRelease
} from "../report.ts"
import {
  age, count, day, facts, FAILED, flagText, JOB_MARKS, level, lines, link, muted, NO_REPORT, none, number, page, part,
  reasons, section, stateText, subject, table, time, unread, words
} from "./layout.ts"

const NOT_MEASURED = "Not measured"

/** The value as `show` writes it, or that it was not measured: left out is never 0. */
const measured = <Value>(value: Value | undefined, show: (value: Value) => Content): Content =>
  value === undefined ? muted(NOT_MEASURED) : show(value)

const named = (values: Readonly<Record<string, number | boolean>>): string =>
  Object.entries(values).map(([name, value]) => `${words(name)} ${typeof value === "boolean" ? (value ? "yes" : "no")
    : value}`).join(", ")

const measurement = ({ artifact, commit, ref, measured_at: at, gates, quality, security, performance, extra }:
  Measurement, now: number): Content => {
  const gate = (passed: boolean): string =>
    (gates ?? []).filter((each) => each.passed === passed).map(({ name }) => name).join(", ")
  return [html`<h3>${subject(artifact)}</h3>\n`, facts(`Measurement: ${subject(artifact)}`, [
    ["Measured", `${time(at)}, ${age(at, now)} ago`],
    ["Of", `${ref} at ${commit.slice(0, 7)}`],
    ["Gates", measured(gates, () => [
      gate(false) === "" ? undefined : html`<p>${FAILED}: <strong>${gate(false)}</strong></p>`,
      gate(true) === "" ? undefined : html`<p>Passed: ${gate(true)}</p>`
    ])],
    ["Coverage", measured(quality?.coverage_pct, (percentage) => `${percentage.toFixed(1)} %`)],
    ["Tests", measured(quality?.tests, ({ passed, failed, skipped }) => [
      `${number(passed)} passed, ${number(failed)} failed`,
      skipped === undefined ? undefined : `, ${number(skipped)} skipped`
    ])],
    ["Lint errors", measured(quality?.lint_errors, number)],
    ["Type errors", measured(quality?.type_errors, number)],
    ["Advisories when measured", measured(security?.vulnerabilities, ({ scanner, ...counts }) =>
      `${Object.entries(counts).map(([severity, value]) => `${value} ${severity}`).join(", ")} (${scanner})`)],
    ["Secrets found", measured(security?.secrets_found, number)],
    ["OpenSSF Scorecard", measured(security?.scorecard, ({ version, score, checks }) => [
      html`<p>${score} of 10 (${version})</p>`, checks && html`<p>${named(checks)}</p>`])],
    ["Lighthouse, 0 to 1", measured(performance?.lighthouse, named)],
    ...(extra === undefined ? [] : [["Measured only here", named(extra)] as const])
  ])]
}

const bare = (releases: ReadonlyArray<{ readonly tag: string; readonly published_at: string }>): string =>
  releases.length === 0 ? "None" : releases.map(({ tag, published_at: at }) => `${tag} (${day(at)})`).join(", ")

const releases = ({ last_change: changed, latest, without_metrics: noMetrics, without_sbom: noSbom }:
  NonNullable<Report["releases"]>, complete: boolean, now: number): Content => [
  latest.length === 0 ? none("No release yet.", complete) : table("Latest releases",
    [{ title: "Artifact" }, { title: "Latest release" }, { title: "Published" }, { title: "Commits since" }],
    latest.map(({ artifact, tag, url, published_at: at, commits_since: since, counted, unmatched }) => [
      subject(artifact), link(url, tag), `${time(at)}, ${age(at, now)} ago`, [
        `${count(since, "commit")} to ${counted === "paths" ? "its packages" : "the whole repository"}`,
        unmatched ? html`<p>${muted(`${count(unmatched, "package")} not found on the default branch`)}</p>` : undefined
      ]
    ])),
  facts("Releases as a whole", [
    ["Last change on the default branch", time(changed)],
    ["Releases without metrics.json", bare(noMetrics)],
    ["Releases without an SBOM", noSbom === undefined ? muted("Not known") : bare(noSbom)]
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

const SEVERITIES = ["critical", "high", "medium", "low", "unscored", "not_affected"] as const satisfies
  ReadonlyArray<keyof SeverityCounts>

const SEVERITY_RANK: Readonly<Record<Advisory["severity"], number>> =
  { critical: 0, high: 1, medium: 2, low: 3, unscored: 4, none: 5 }

const UNSCORED: Readonly<Record<NonNullable<Advisory["unscored"]>, string>> =
  { no_cvss: "no CVSS score", cvss_v4_only: "only CVSS v4" }

const found = (title: string, advisories: ReadonlyArray<Advisory>, now: number): Content =>
  advisories.length === 0 ? undefined : [html`<h4>${title}</h4>\n`, table(title, [
    { title: "Severity" }, { title: "Advisory", width: "wide" }, { title: "Package", width: "wide" },
    { title: "Published" }, { title: "Why not affected" }
  ], advisories.toSorted((a, b) => SEVERITY_RANK[a.severity] - SEVERITY_RANK[b.severity]).map((advisory) => [
    [advisory.severity, advisory.score === undefined ? undefined : ` ${advisory.score.toFixed(1)}`,
      advisory.unscored && `, ${UNSCORED[advisory.unscored]}`],
    [advisory.id, advisory.aliases && html`<p>${muted(advisory.aliases.join(", "))}</p>`],
    advisory.purl, // as it is: decoded it could hold marks that the schema refuses
    advisory.published === undefined
      ? muted("Not known")
      : `${day(advisory.published)}, ${age(advisory.published, now)} ago`,
    advisory.analysis && words(advisory.analysis.justification)
  ]))]

const checked = (release: CheckedRelease, now: number): Content => {
  const { components, not_checked: skipped, ignored_analyses: ignored, counts, development, found: all } = release
  const row = (name: string, of: SeverityCounts): Content[] => [name, ...SEVERITIES.map((severity) => of[severity])]
  const tools = development ? `, ${number(development.components)} of them development tools` : ""
  return [
    html`<p>${count(components, "component")}${tools}, ${number(skipped)} not checked.</p>\n`,
    table("Number of advisories",
      [{ title: "Advisories" }, ...SEVERITIES.map((severity) => ({ title: words(severity) }))], [
        row(development ? "Product" : "All components", counts),
        ...(development ? [row("Development tools", development.counts)] : [])
      ]),
    development === null ? html`<p>The release does not mark its development tools.</p>\n` : undefined,
    ignored === 0 ? undefined
      : html`<p>${count(ignored, "recorded analysis", "recorded analyses")} applied to no advisory.</p>\n`,
    found("Found", all.filter((advisory) => !advisory.development), now),
    found("Found in development tools", all.filter((advisory) => advisory.development), now),
    release.outside_stated_range && [html`<h4>Not counted: outside the range that GitHub states</h4>\n`,
      table("Not counted",
        [{ title: "Advisory", width: "wide" }, { title: "Package", width: "wide" }, { title: "Affected versions" }],
        release.outside_stated_range.map(({ id, purl, range }) => [id, purl, range]))]
  ]
}

const advisories = (entries: ReadonlyArray<CheckedRelease | UnreadableRelease>, complete: boolean,
  now: number): Content =>
  entries.length === 0 ? none("No release was checked.", complete) : entries.map((release) => [
    html`<h3>${subject(release.artifact)}, ${release.tag}</h3>\n`,
    release.sbom === "read"
      ? checked(release, now)
      : html`<p>The SBOM could not be read, so its advisories are not checked.</p>\n`
  ])

const direct = (all: ReadonlyArray<DirectDependency>): Content => all.length === 0
  ? html`<p>No direct dependencies.</p>\n`
  : html`<details><summary>Direct dependencies: ${all.length}</summary>
${table("Direct dependencies", [
    { title: "Package", width: "wide" }, { title: "Version" }, { title: "Kind" }, { title: "Used for" },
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
        : direct(release.direct),
      release.several_versions && [html`<h4>Present at more than one version</h4>\n`, table("More than one version",
        [{ title: "Package", width: "wide" }, { title: "Versions", width: "wide" }],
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
    lines(job.schedule),
    job.last_run === undefined
      ? muted("None")
      : html`${link(job.last_run.url, time(job.last_run.at))} ${words(job.last_run.conclusion)}`,
    job.last_success === undefined ? muted("None") : link(job.last_success.url, time(job.last_success.at))
  ]))

const production = (days: NonNullable<Report["production"]>, complete: boolean): Content =>
  days.length === 0 ? none("No result of the production check yet.", complete) : table("Production", [
    { title: "Day" }, { title: "Result" }, { title: "Pages that failed", width: "wide" }, { title: "Pages checked" }
  ], days.toSorted((a, b) => a.day < b.day ? 1 : a.day > b.day ? -1 : 0).map((each) => [
    each.day, each.passed ? "passed" : FAILED,
    each.failed_pages.length === 0 ? muted("None") : lines(each.failed_pages), number(each.pages)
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

/** The open issues are read apart from the other counts. */
const openIssues = (report: Report): Content => {
  const why = reasons(report, "open_issues")
  return why === "" ? undefined : html`<p>Open issues could not be read (${why}).</p>`
}

const LINKS: Readonly<Record<Link["kind"], string>> = {
  workflow: "workflow", action: "action", npm: "npm package", python: "Python package", submodule: "submodule"
}

const links = (all: ReadonlyArray<Link>, complete: boolean): Content =>
  all.length === 0 ? none("It uses no other repository of the system.", complete) : table("Links",
    [{ title: "It uses" }, { title: "As" }], all.map(({ target, kind }) => [target, LINKS[kind]]))

const flags = (all: ReadonlyArray<Flag>, complete: boolean): Content => all.length === 0
  ? html`<p>${complete ? "Nothing needs attention." : "No flags in what was read."}</p>`
  : table("Needs attention", [{ title: "Level" }, { title: "Artifact" }, { title: "What", width: "wide" }],
    all.toSorted((a, b) => LEVEL_RANK[a.level] - LEVEL_RANK[b.level]).map((flag) =>
      [level(flag.level), flag.artifact ?? muted("whole repository"), flagText(flag)]))

const capital = (text: string): string => text.charAt(0).toUpperCase() + text.slice(1)

const notRead = (report: Report): Content => report.not_read.length === 0
  ? html`<p>Everything was read.</p>`
  : lines(unread(report).map(([name, why]) => `${capital(name)}: ${why}`))

const summary = (row: Row, report: Report, receivedAt: number, now: number): Content => {
  const { made_at: made, repository, run } = report
  return [
    row.state === "missing"
      ? html`<p><strong>Missing: this is the last report, of ${age(receivedAt, now)} ago.</strong></p>\n`
      : undefined,
    facts("This report", [
      ["State", stateText(row)],
      ["Received", `${time(receivedAt)}, ${age(receivedAt, now)} ago`],
      ["Made", `${time(made)}, ${age(made, now)} ago`],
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
    section("Needs attention", flags(report.flags, row.state === "read")),
    section("Not read", notRead(report)),
    section("Measurements", part(report, "measurements", (all, complete) =>
      all.length === 0 ? none("No measurement yet.", complete) : all.map((each) => measurement(each, now)))),
    section("Releases", part(report, "releases", (all, complete) => releases(all, complete, now))),
    section("Delivery", part(report, "delivery", delivery)),
    section("Advisories", part(report, "advisories", (all, complete) => advisories(all.releases, complete, now))),
    section("Dependencies", part(report, "dependencies", dependencies)),
    section("Jobs", part(report, "jobs", jobs)),
    section("Production", part(report, "production", production)),
    section("Counts", [part(report, "counts", counts), openIssues(report)]),
    section("Links", part(report, "links", links))
  ])
}
