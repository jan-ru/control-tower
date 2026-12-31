import { readdirSync, readFileSync } from "node:fs"
import { describe, expect, it } from "vitest"

import type { Html } from "../src/html.ts"
import { MISSING_AFTER, overview } from "../src/model.ts"
import { overviewPage } from "../src/pages/overview.ts"
import { repositoryPage } from "../src/pages/repository.ts"
import type { CheckedRelease, Flag, Level, Report } from "../src/report.ts"

const HOUR = 3_600_000
const NOW = Date.UTC(2027, 0, 4, 8, 17)
const VALID = new URL("../../examples/report/valid/", import.meta.url)
const NAMES = readdirSync(VALID).filter((name) => name.endsWith(".json"))
const example = (name: string): Report => JSON.parse(readFileSync(new URL(name, VALID), "utf8")) as Report
const FULL = example("full.json")

const EMPTY: Report = {
  format: 1,
  made_at: "2027-01-04T05:17:00Z",
  repository: { name: "jan-ru/example", id: 1, private: false, default_branch: "main", commit: "0".repeat(40) },
  run: { id: 1, attempt: 1, program: "0".repeat(40) },
  flags: [],
  not_read: []
}

/** What the app knows of repositories with these reports, `undefined` for one that never reported. */
const known = (reports: ReadonlyArray<Report | undefined>, age: number) => {
  const listed = reports.map((_, index) =>
    ({ repo: `jan-ru/${["example", "other", "third"][index]!}`, id: index + 1, defaultBranch: "main" }))
  const kept = reports.flatMap((report, index) =>
    report === undefined ? [] : [[index + 1, { receivedAt: NOW - age, report }] as const])
  return overview(listed, new Map(kept), NOW)
}

const front = (reports: ReadonlyArray<Report | undefined>, age = 3 * HOUR): Html =>
  overviewPage(known(reports, age), NOW)

const own = (report: Report | undefined, age = 3 * HOUR): Html =>
  repositoryPage(known([report], age).rows[0]!, NOW)

/** What a reader sees: the text without its tags, a space for each. */
const seen = (text: string): string => text
  .replace(/<style>.*?<\/style>/gs, "").replace(/<[^>]*>/g, " ").replace(/\s+/g, " ")
  .replaceAll("&lt;", "<").replaceAll("&gt;", ">").replaceAll("&quot;", '"').replaceAll("&#39;", "'")
  .replaceAll("&amp;", "&").trim()

const headings = ({ text }: Html): string[] => [...text.matchAll(/<h2>(.*?)<\/h2>/g)].map(([, title]) => title!)

/** The text of the section under this heading. */
const section = ({ text }: Html, title: string): string => {
  const found = text.split("<section>").find((each) => each.startsWith(`<h2>${title}</h2>`))
  if (found === undefined) throw new Error(`no section ${title}`)
  return seen(found.split("</section>")[0]!)
}

const flag = (level: Level, text: string, more: Partial<Flag> = {}): Flag => ({ level, area: "jobs", text, ...more })

const NOTHING = "Nothing to report"

/** The heading of each part of the schema, in the schema's order. */
const PARTS = {
  measurements: "Measurements",
  releases: "Releases",
  delivery: "Delivery",
  advisories: "Advisories",
  dependencies: "Dependencies",
  jobs: "Jobs",
  production: "Production",
  counts: "Counts",
  links: "Links"
} as const

/** Texts whose value the schema fixes, so that they hold nothing of anyone's choosing. */
const FIXED = new Set([
  "level", "area", "severity", "kind", "state", "scope", "counted", "sbom", "source", "justification", "part",
  "unscored"
])
/** Shown as a date, a link's address or seven characters, or not at all. */
const SHAPED = new Set(["made_at", "commit", "program", "url", "at", "since", "last_change", "measured_at",
  "published_at", "published"])

/** The report with a marker of its own in each text and in each name that a repository chooses. */
const marked = (report: Report) => {
  const free: string[] = []
  let count = 0
  const mark = (key: string): string => {
    const marker = `<script>"${++count}'&`
    if (!SHAPED.has(key)) free.push(marker)
    return marker
  }
  const walk = (value: unknown, key: string): unknown => {
    if (typeof value === "string") return FIXED.has(key) ? value : mark(key)
    if (Array.isArray(value)) return value.map((each) => walk(each, key))
    if (typeof value !== "object" || value === null) return value
    const chosen = key === "extra" || key === "loc_per_artifact" || key === "checks"
    return Object.fromEntries(Object.entries(value).map(([name, each]) =>
      [chosen ? mark(name) : name, walk(each, name)]))
  }
  const { repository, run, ...rest } = report // the page takes the name from the list
  return { free, report: { ...walk(rest, "") as Report, repository, run } }
}

const escaped = (text: string): string => text.replaceAll("&", "&amp;").replaceAll("<", "&lt;")
  .replaceAll(">", "&gt;").replaceAll('"', "&quot;").replaceAll("'", "&#39;")

describe("every page", () => {
  const pages = () => [
    front([FULL, undefined, EMPTY]), front([FULL], 3 * MISSING_AFTER), front([]), own(undefined),
    ...NAMES.flatMap((name) => [front([example(name), FULL]), own(example(name))])
  ]

  it("shows every free text of every example escaped, and none of them raw", () => {
    for (const name of NAMES) {
      const { free, report } = marked(example(name))
      const { text } = own(report)
      for (const marker of free) expect(text, name).toContain(escaped(marker))
      for (const page of [text, front([report, FULL]).text]) expect(page).not.toMatch(/<script|"\d+'/)
    }
  })

  it("shows the texts of a report on the overview escaped", () => {
    const raw = `<script>"`
    const bad: Report = {
      ...EMPTY,
      flags: [flag("high", `${raw}text`, { artifact: `${raw}flagged` })],
      not_read: [{ part: "links", why: `${raw}why` }],
      measurements: [{ artifact: `${raw}measured`, commit: "", ref: "", measured_at: "",
        gates: [{ name: `${raw}gate`, passed: false }] }],
      releases: { ...FULL.releases!, latest: [{ ...FULL.releases!.latest[0]!, tag: `${raw}tag`, url: `${raw}url` }] },
      jobs: [{ name: `${raw}job`, kind: "schedule", state: "failing", schedule: [] }],
      dependencies: [{ tag: "v1", totals: { all: 1 }, direct: [
        { name: "example", version: `${raw}version`, ecosystem: "npm", scope: "dev", footprint: 1 }] }]
    }
    const { text } = front([bad, FULL])
    expect(text).not.toContain("<script")
    for (const word of ["text", "flagged", "why", "measured", "gate", "tag", "job", "version"]) {
      expect(text).toContain(`&lt;script&gt;&quot;${word}`)
    }
  })

  it("links only to GitHub and to the app itself", () => {
    const links = pages().flatMap(({ text }) => [...text.matchAll(/<a [^>]*href="([^"]*)"/g)].map(([, href]) => href!))
    expect(links).toContain("https://github.com/jan-ru/example/actions/runs/8")
    expect(links).toContain("https://github.com/jan-ru/example/releases/tag/2027.01.01")
    for (const href of links) expect(href).toMatch(/^(https:\/\/github\.com\/jan-ru\/|\/$|\/jan-ru\/[a-z]+$)/)
    const others = ["javascript:alert(1)", "//example.com", "https://github.com.example.com/", "http://github.com/"]
    for (const url of others) {
      const { text } = own({ ...EMPTY, flags: [flag("note", "a flag", { url })] })
      expect(text).toContain("a flag")
      expect(text).not.toContain(url)
    }
  })

  it("names its language, has a title and one main heading, and tables whose headers have a scope", () => {
    for (const { text } of pages()) {
      expect(text).toMatch(/^<!doctype html>\n<html lang="en">/)
      expect(text).toMatch(/<title>[^<]+<\/title>/)
      expect(text.match(/<h1>/g)).toHaveLength(1)
      expect(text).not.toMatch(/<th(?! scope="(col|row)")[ >]/)
      // Each table is in a box that scrolls by itself, which the keyboard can reach.
      const boxes = text.match(/<div class="scroll" tabindex="0" role="region" aria-label="[^"]+">\s*<table>/g) ?? []
      expect(boxes).toHaveLength((text.match(/<table/g) ?? []).length)
    }
  })

  it("gives times in UTC and says so, whatever the offset", () => {
    expect(section(own(example("other-optional-fields.json")), "Measurements")).toContain("2027-01-03 09:00 UTC")
  })

  it("shows a leap second, and a time it cannot read as it is, without failing", () => {
    expect(seen(own({ ...EMPTY, made_at: "2026-12-31T23:59:60Z" }).text)).toContain("2026-12-31 23:59 UTC")
    expect(seen(own({ ...EMPTY, made_at: "no time" }).text)).toContain("no time")
  })

  it("gives an age in whole hours below 48 and in days from there", () => {
    const aged = (age: number): string => section(front([EMPTY], age), "Status")
    expect(aged(HOUR - 1)).toContain("less than 1 hour")
    expect(aged(HOUR)).toMatch(/\b1 hour\b/)
    expect(aged(48 * HOUR - 1)).toContain("47 hours")
    expect(aged(48 * HOUR)).toContain("2 days")
    expect(aged(72 * HOUR - 1)).toContain("2 days")
    expect(aged(-HOUR)).toContain("less than 1 hour") // a clock that ran ahead
  })
})

describe("the overview's page", () => {
  it("has its sections in order, and leaves out Missing reports when there are none", () => {
    expect(headings(front([EMPTY, undefined])))
      .toEqual(["Needs attention", "Missing reports", "Status", "Version differences"])
    expect(headings(front([EMPTY]))).toEqual(["Needs attention", "Status", "Version differences"])
  })

  it("lists the flags of all repositories, the worst first, each with its level, place, text and link", () => {
    const url = "https://github.com/jan-ru/other/actions/runs/5"
    const page = front([
      { ...EMPTY, flags: [flag("note", "a small thing")] },
      { ...EMPTY, flags: [flag("critical", "a bad thing", { artifact: "finance", url })] }
    ])
    const text = section(page, "Needs attention")
    expect(text).toContain("🔴 critical jan-ru/other finance a bad thing Open the run")
    expect(text).toContain("⚪ note jan-ru/example whole repository a small thing")
    expect(text.indexOf("a bad thing")).toBeLessThan(text.indexOf("a small thing"))
    expect(page.text).toContain(`<a href="${url}">`)
  })

  it("gives each level the word and the mark of the daily page", () => {
    const source = readFileSync(new URL("../../scripts/flags.py", import.meta.url), "utf8")
    const levels = [...(/^LEVELS = \{(.*)\}$/m.exec(source)![1]!).matchAll(/"([^"]+)": "([a-z]+)"/g)]
    expect(levels).toHaveLength(7)
    for (const [, mark, level] of levels) {
      expect(section(front([{ ...EMPTY, flags: [flag(level as Level, "text")] }]), "Needs attention"))
        .toContain(`${mark} ${level} jan-ru/example`)
    }
  })

  it("says that nothing needs attention only when every report was read completely", () => {
    const all = "Nothing needs attention"
    const some = "No flags in the reports that were read"
    const incomplete: Report = { ...EMPTY, not_read: [{ part: "jobs", why: "HTTP 403" }] }
    expect(section(front([EMPTY, EMPTY]), "Needs attention")).toContain(all)
    for (const page of [front([EMPTY, undefined]), front([EMPTY, incomplete]), front([EMPTY], MISSING_AFTER + 1)]) {
      expect(section(page, "Needs attention")).toContain(some)
      expect(page.text).not.toContain(all)
    }
  })

  it("names under Missing reports who never reported, and when the last report came", () => {
    expect(section(front([undefined]), "Missing reports")).toContain("jan-ru/example Never reported")
    expect(section(front([EMPTY], 72 * HOUR), "Missing reports"))
      .toContain("jan-ru/example 2027-01-01 08:17 UTC, 3 days ago")
  })

  it("gives the state of each repository in words, four that differ", () => {
    const incomplete: Report = { ...EMPTY, not_read: [{ part: "open_issues", why: "HTTP 502" }] }
    const text = section(front([EMPTY, incomplete, undefined]), "Status")
    expect(text).toContain("jan-ru/example Complete")
    expect(text).toContain("jan-ru/other Incomplete Not read: open issues (HTTP 502)")
    expect(text).toContain("jan-ru/third Never reported No report has arrived yet")
    expect(section(front([EMPTY], MISSING_AFTER + 1), "Status")).toContain("jan-ru/example Missing")
  })

  it("shows per repository the latest releases, advisories, failed gates, jobs that are not ok and the age", () => {
    const measurement = FULL.measurements![0]!
    const text = section(front([{
      ...FULL,
      not_read: [],
      measurements: [{ ...measurement, gates: [{ name: "lint", passed: false }, { name: "types", passed: true }] }],
      jobs: [FULL.jobs![0]!, { name: "nightly", kind: "schedule", state: "late", schedule: ["0 1 * * *"] }]
    }]), "Status")
    expect(text).toContain("finance: 2027.01.01 , 2 days ago")
    expect(text).toContain("finance: 0 critical, 1 high")
    expect(text).toContain("finance: lint")
    expect(text).not.toContain("types")
    expect(text).toContain("⏰ nightly: late")
    expect(text).not.toContain("weekly-builds")
    expect(text).toMatch(/3 hours$/)
  })

  it("shows the advisories of development tools apart, and an SBOM that could not be read", () => {
    const text = section(front([example("development-tools-apart.json")]), "Status")
    expect(text).toContain("app: 0 critical, 0 high app: development tools 0 critical, 1 high")
    expect(text).toContain("SBOM could not be read")
  })

  it("shows the advisories of the measurement, with their scanner, when no release was checked", () => {
    const text = section(front([example("other-optional-fields.json")]), "Status")
    expect(text).toContain("0 critical, 0 high (osv-scanner, when measured)")
  })

  it("shows the measured advisories of an artifact of which no release was checked, beside those that were", () => {
    const vulnerabilities = { scanner: "osv-scanner", critical: 2, high: 0 }
    const measurements = ["finance", "education"].map((artifact) =>
      ({ ...FULL.measurements![0]!, artifact, security: { vulnerabilities } }))
    const text = section(front([{ ...FULL, measurements }]), "Status")
    expect(text).toMatch(/finance: 0 critical, 1 high education: 2 critical ?, 0 high \(osv-scanner, when measured\)/)
    expect(text).not.toContain("finance: 2 critical")
    const unchecked = section(front([{ ...FULL, measurements, advisories: { source: "osv", releases: [] } }]), "Status")
    expect(unchecked).toContain("finance: 2 critical")
    expect(unchecked).not.toContain("No release was checked")
  })

  it("never shows a number for what was not read, not measured or not there", () => {
    const row = (changes: Partial<Report>): string => section(front([{ ...EMPTY, ...changes }]), "Status")
    expect(row({}).split(NOTHING)).toHaveLength(5)
    const parts = ["measurements", "releases", "advisories", "jobs"] as const
    const unread = row({ not_read: parts.map((part) => ({ part, why: "HTTP 403" })) })
    expect(unread.split("Could not be read (HTTP 403)")).toHaveLength(5)
    expect(unread).not.toContain(NOTHING)
    const { gates: _, ...ungated } = FULL.measurements![0]!
    expect(row({ measurements: [ungated] })).toContain("finance: Not measured")
    expect(row({ jobs: [] })).toContain("No jobs")
    expect(row({ releases: { ...FULL.releases!, latest: [] } })).toContain("No release yet")
    expect(row({ jobs: FULL.jobs!, not_read: [{ part: "jobs", why: "invalid" }] }))
      .toContain("Incomplete: something could not be read (invalid)")
  })

  it("lists the version differences with who has which", () => {
    const having = (version: string): Report => ({ ...EMPTY, dependencies: [{ tag: "v1", totals: { all: 1 }, direct: [
      { name: "example", version, ecosystem: "npm", scope: "runtime", footprint: 1 }] }] })
    expect(section(front([having("1.0.0"), having("2.0.0"), having("1.0.0")]), "Version differences"))
      .toContain("example npm 2.0.0: jan-ru/other 1.0.0: jan-ru/example, jan-ru/third")
    expect(section(front([EMPTY]), "Version differences")).toMatch(/No version differences\.$/)
    expect(section(front([EMPTY, undefined]), "Version differences"))
      .toContain("No version differences in the reports that were read")
  })
})

describe("a repository's page", () => {
  it("has its flags and what was not read first, then a section per part in the schema's order", () => {
    const schema = JSON.parse(
      readFileSync(new URL("../../schema/report.v1.schema.json", import.meta.url), "utf8")) as { properties: object }
    const parts = Object.keys(schema.properties).filter((name): name is keyof typeof PARTS => name in PARTS)
    expect(parts).toHaveLength(9)
    for (const report of [EMPTY, FULL]) {
      expect(headings(own(report))).toEqual(["Needs attention", "Not read", ...parts.map((part) => PARTS[part])])
    }
  })

  it("says what it is about: the state, the times, the branch and the run", () => {
    const text = seen(own(FULL).text)
    expect(text).toContain("jan-ru/example")
    expect(text).toContain("Incomplete")
    expect(text).toContain("2027-01-04 05:17 UTC, 3 hours ago")
    expect(text).toContain("main at 0123456")
  })

  it("says only that no report has arrived for a repository that never reported", () => {
    const page = own(undefined)
    expect(headings(page)).toEqual([])
    expect(seen(page.text)).toContain("No report has arrived yet")
  })

  it("says that a report is old when it is missing", () => {
    expect(seen(own(FULL, 72 * HOUR).text)).toContain("Missing: this is the last report, of 3 days ago")
  })

  it("lists its flags, the worst first, and says none only for what was read", () => {
    const flags = [flag("note", "small"), flag("critical", "bad")]
    expect(section(own({ ...EMPTY, flags }), "Needs attention")).toMatch(/🔴 critical .*bad.*⚪ note .*small/)
    expect(section(own(EMPTY), "Needs attention")).toContain("Nothing needs attention")
    const not_read = [{ part: "jobs", why: "HTTP 403" }] as const
    expect(section(own({ ...EMPTY, not_read }), "Needs attention")).toContain("No flags in what was read")
    expect(section(own(EMPTY, MISSING_AFTER + 1), "Needs attention")).toContain("No flags in what was read")
  })

  it("lists what was not read, each reason once", () => {
    const not_read = [{ part: "jobs", why: "HTTP 403" }, { part: "jobs", why: "HTTP 403" },
      { part: "jobs", why: "invalid" }, { part: "open_issues", why: "HTTP 502" }] as const
    const page = own({ ...EMPTY, not_read })
    expect(section(page, "Not read")).toMatch(/Jobs: HTTP 403, invalid Open issues: HTTP 502$/)
    expect(section(own(EMPTY), "Not read")).toContain("Everything was read")
  })

  it("tells apart a part that was not read, one that is incomplete and one with nothing to report", () => {
    const why = "HTTP 403"
    for (const [part, title] of Object.entries(PARTS) as Array<[keyof typeof PARTS, string]>) {
      const not_read = [{ part, why }]
      const present = { ...EMPTY, [part]: FULL[part] }
      expect(section(own({ ...EMPTY, not_read }), title)).toBe(`${title} Could not be read (HTTP 403).`)
      expect(section(own(EMPTY), title)).toBe(`${title} ${NOTHING}.`)
      const whole = section(own(present), title)
      expect(whole).not.toMatch(/Incomplete|could not be read|Nothing to report/i)
      expect(section(own({ ...present, not_read }), title))
        .toBe(whole.replace(title, `${title} Incomplete: something could not be read (HTTP 403).`))
    }
  })

  it("has a sentence of its own for each empty list, and none of them for an incomplete part", () => {
    const empty = {
      measurements: ["Measurements", "No measurement yet"],
      delivery: ["Delivery", "No delivery figures yet"],
      dependencies: ["Dependencies", "No release has a list of dependencies"],
      jobs: ["Jobs", "No scheduled jobs and no watched workflows"],
      production: ["Production", "No result of the production check yet"],
      links: ["Links", "It uses no other repository of the system"]
    } as const
    for (const [part, [title, sentence]] of Object.entries(empty)) {
      const report = { ...EMPTY, [part]: [] }
      expect(section(own(report), title)).toContain(sentence)
      const incomplete = section(own({ ...report, not_read: [{ part, why: "invalid" }] } as Report), title)
      expect(incomplete).toContain("None in what was read")
      expect(incomplete).not.toContain(sentence)
    }
    const unreleased = { ...EMPTY, releases: { last_change: "2027-01-03T09:00:00Z", latest: [], without_metrics: [] } }
    expect(section(own(unreleased), "Releases")).toContain("No release yet")
    expect(section(own({ ...EMPTY, advisories: { source: "osv", releases: [] } }), "Advisories"))
      .toContain("No release was checked")
  })

  it("shows what each measurement holds, and calls the rest not measured", () => {
    const text = section(own(FULL), "Measurements")
    for (const shown of ["finance", "2027-01-01 10:00 UTC", "refs/tags/2027.01.01", "Passed: lint", "91.5 %",
      "120 passed, 0 failed", "Lint errors Not measured", "Secrets found 0", "7.1 of 10", "performance 0.98",
      "pages 12"]) expect(text).toContain(shown)
    const other = section(own(example("other-optional-fields.json")), "Measurements")
    for (const shown of ["Whole repository", "Gates Not measured", "Coverage Not measured", "Lint errors 0",
      "40 passed, 0 failed, 3 skipped", "0 critical, 0 high, 1 medium, 0 low (osv-scanner)",
      "Secrets found Not measured",
      "Branch-Protection 8", "Fuzzing 0", "best practices 0.96"]) expect(other).toContain(shown)
  })

  it("shows the latest releases, and the releases without metrics.json or an SBOM", () => {
    const text = section(own(FULL), "Releases")
    expect(text).toContain("finance 2027.01.01 2027-01-01 10:05 UTC, 2 days ago 3 commits to its packages")
    expect(text).toContain("Last change on the default branch 2027-01-03 09:00 UTC")
    expect(text).toContain("Releases without metrics.json None")
    expect(text).toContain("Releases without an SBOM edu-2026.12.20 (2026-12-20)")
    const other = section(own(example("other-optional-fields.json")), "Releases")
    expect(other).toContain("0 commits to the whole repository")
    expect(other).toContain("Releases without metrics.json v1.1.0 (2027-01-02)")
    expect(other).toContain("Releases without an SBOM Not known")
  })

  it("shows the delivery figures, and no lead time or fix releases where there are none to count", () => {
    expect(section(own(FULL), "Delivery"))
      .toContain("finance 2026-10-06 05:17 UTC 6 41.5 hours, over 80 commits 1 of 5 settled")
    expect(section(own(example("other-optional-fields.json")), "Delivery"))
      .toContain("2027-01-01 10:05 UTC, its first release 1 Not measured None settled yet")
  })

  it("shows the advisories of the product first and those of the development tools apart", () => {
    const page = own(example("development-tools-apart.json"))
    const text = section(page, "Advisories")
    expect(text).toContain("Product 0 0 0 0 1 1")
    expect(text).toContain("Development tools 0 1 0 0 0 0")
    expect(text).toContain("520 components, 410 of them development tools, 2 not checked")
    const [product, tools] = text.split("Found in development tools")
    expect(product).toContain("GHSA-dddd-eeee-ffff")
    expect(product).toContain("code not reachable")
    expect(product).toContain("unscored, only CVSS v4")
    expect(product).not.toContain("GHSA-aaaa-bbbb-cccc")
    expect(tools).toContain("high 8.1 GHSA-aaaa-bbbb-cccc CVE-2026-00001 pkg:npm/%40example/tool@1.0.0")
    expect(text).toContain("GHSA-kkkk-mmmm-nnnn")
    expect(text).toContain("The SBOM could not be read, so its advisories are not checked")
  })

  it("says so when the release does not mark its development tools, and not when they are not counted apart", () => {
    const sentence = "The release does not mark its development tools"
    expect(section(own(FULL), "Advisories")).toContain(sentence)
    const { development: _, ...release } = FULL.advisories!.releases[0] as CheckedRelease
    const text = section(own({ ...EMPTY, advisories: { source: "osv", releases: [release] } }), "Advisories")
    expect(text).not.toContain(sentence)
    expect(text).toContain("All components 0 1 0 0 0 0")
  })

  it("lists the advisories of a release by severity, the worst first", () => {
    const release = FULL.advisories!.releases[0] as CheckedRelease
    const found = (["none", "low", "unscored", "critical", "medium", "high"] as const)
      .map((severity) => ({ id: `ID-${severity}`, purl: "pkg:npm/example@1.0.0", severity }))
    const { text } = own({ ...EMPTY, advisories: { source: "osv", releases: [{ ...release, found }] } })
    expect([...text.matchAll(/ID-([a-z]+)/g)].map(([, severity]) => severity))
      .toEqual(["critical", "high", "medium", "low", "unscored", "none"])
  })

  it("shows the dependencies of each release, and says when the SBOM does not tell which are direct", () => {
    const text = section(own(FULL), "Dependencies")
    expect(text).toContain("1 direct, 306 transitive, 307 in all")
    expect(text).toContain("example 1.0.0 npm runtime 4")
    expect(text).toContain("npm/other 1.0.0, 2.0.0")
    const other = section(own(example("other-optional-fields.json")), "Dependencies")
    expect(other).toContain("12 in all")
    expect(other).toContain("does not tell which are direct")
  })

  it("shows the jobs, those that are not ok first, with their last run and last success", () => {
    const text = section(own(example("other-optional-fields.json")), "Jobs")
    expect(text).toContain("quality-docs ❌ failing watched workflow pull_request 2027-01-03 08:00 UTC timed out None")
    expect(text).toContain("dependabot npm 2 ok Dependabot weekly None None")
    expect(text.indexOf("quality-docs")).toBeLessThan(text.indexOf("dependabot npm 2"))
  })

  it("shows the days of the production check, the newest first, with the pages that failed", () => {
    const days = [{ day: "2027-01-02", passed: true, failed_pages: [], pages: 2 }, ...FULL.production!]
    expect(section(own({ ...EMPTY, production: days }), "Production"))
      .toMatch(/2027-01-03 ❌ failed \/financials 2 2027-01-02 passed None 2/)
  })

  it("shows the counts there are, 0 included, and no line for one that is left out", () => {
    const text = section(own(FULL), "Counts")
    expect(text).toContain("Lines of code 48,210")
    expect(text).toContain("Lines of code, finance 30,100")
    expect(text).toContain("Features without a spec 0")
    expect(text).not.toContain("Specs")
  })

  it("says with the counts that the open issues could not be read", () => {
    const text = section(own(example("nothing-read.json")), "Counts")
    expect(text).toContain("Open issues could not be read (HTTP 502)")
    const { open_issues: _, ...counts } = FULL.counts!
    const page = own({ ...EMPTY, counts, not_read: [{ part: "open_issues", why: "HTTP 502" }] })
    expect(section(page, "Counts")).toContain("Open issues could not be read (HTTP 502)")
  })

  it("names the other repositories it uses, and how", () => {
    expect(section(own(FULL), "Links")).toContain("jan-ru/other workflow")
  })
})
