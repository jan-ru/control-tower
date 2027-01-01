import { readdirSync, readFileSync } from "node:fs"
import { describe, expect, it } from "vitest"

import type { NotApplicable } from "../src/figures.ts"
import type { Html } from "../src/html.ts"
import { MISSING_AFTER, overview } from "../src/model.ts"
import { number } from "../src/pages/layout.ts"
import { overviewPage } from "../src/pages/overview.ts"
import { repositoryPage } from "../src/pages/repository.ts"
import { trafficPage } from "../src/pages/traffic.ts"
import type { CheckedRelease, Flag, Gate, Level, Measurement, Report } from "../src/report.ts"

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
const known = (reports: ReadonlyArray<Report | undefined>, age: number, notApplicable?: NotApplicable) => {
  const listed = reports.map((_, index) => ({
    repo: `jan-ru/${["example", "other", "third"][index]!}`, id: index + 1, defaultBranch: "main",
    ...(notApplicable && { notApplicable })
  }))
  const kept = reports.flatMap((report, index) =>
    report === undefined ? [] : [[index + 1, { receivedAt: NOW - age, report }] as const])
  return overview(listed, new Map(kept), NOW)
}

const front = (reports: ReadonlyArray<Report | undefined>, age = 3 * HOUR): Html =>
  overviewPage(known(reports, age), NOW)

const own = (report: Report | undefined, age = 3 * HOUR, notApplicable?: NotApplicable): Html =>
  repositoryPage(known([report], age, notApplicable).rows[0]!, NOW)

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

/** The page of the traffic, of which everything or nothing was counted. */
const traffic = (counted: boolean): Html => trafficPage(
  counted ? [
    { day: "2027-01-04", kind: "site", name: "a.example.com", requests: 5, visits: 2 },
    { day: "2027-01-04", kind: "worker", name: "made-up-worker", requests: 3, visits: null }
  ] : [],
  (["site", "worker"] as const).map((kind) => ({ kind, since: 0, readAt: counted ? NOW - HOUR : null })),
  { requests: 1_000, per: "day" }, NOW)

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
    traffic(true), traffic(false),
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

  it("links only to GitHub, to an advisory at osv.dev and to the app itself", () => {
    const links = pages().flatMap(({ text }) => [...text.matchAll(/<a [^>]*href="([^"]*)"/g)].map(([, href]) => href!))
    expect(links).toContain("https://github.com/jan-ru/example/actions/runs/8")
    expect(links).toContain("https://github.com/jan-ru/example/releases/tag/2027.01.01")
    expect(links).toContain("https://osv.dev/vulnerability/GHSA-aaaa-bbbb-cccc")
    for (const href of links) {
      expect(href).toMatch(/^(https:\/\/(github\.com\/jan-ru|osv\.dev\/vulnerability)\/|\/(traffic)?$|\/jan-ru\/[a-z]+$)/)
    }
    const others = ["javascript:alert(1)", "//example.com", "https://github.com.example.com/", "http://github.com/",
      "https://osv.dev/", "https://osv.dev.example.com/vulnerability/A", "http://osv.dev/vulnerability/A"]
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
      const boxes = text.match(/<div class="scroll" tabindex="0" role="region" aria-label="[^"]+"><table[ >]/g) ?? []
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
  })

  it("takes a time a few minutes ahead for now, and says of a later one that it is in the future", () => {
    const minute = HOUR / 60
    expect(section(front([EMPTY], -5 * minute), "Status")).toContain("less than 1 hour")
    expect(section(front([EMPTY], -5 * minute - 1), "Status")).toMatch(/in the future$/)
    const text = seen(own({ ...EMPTY, made_at: "2027-01-06T00:00:00Z" }).text)
    expect(text).toContain("Made 2027-01-06 00:00 UTC, in the future Default branch")
  })

  it("groups the digits of a number in threes", () => {
    expect([0, 12, 999, 1000, 12345, 123456, 1000000000].map(number))
      .toEqual(["0", "12", "999", "1,000", "12,345", "123,456", "1,000,000,000"])
  })

  it("shows the flags as a table whose roles stay when a narrow screen stacks them", () => {
    const report = { ...EMPTY, flags: [flag("critical", "a bad thing")] }
    for (const [page, columns] of [[front([report]), 4], [own(report), 3]] as const) {
      const table = /<table class="stacked".*?<\/table>/s.exec(page.text)![0]
      const roles = [...table.matchAll(/<(\w+)[^>]* role="(\w+)"/g)].map(([, tag, role]) => `${tag} ${role}`)
      expect(roles).toEqual(["table table", "thead rowgroup", "tr row", ...Array(columns).fill("th columnheader"),
        "tbody rowgroup", "tr row", "th rowheader", ...Array(columns - 1).fill("td cell")])
      expect(page.text).toMatch(/@media \(max-width: 44rem\) \{\s*\.stacked/)
    }
  })
})

/** A measurement that counted advisories. */
const COUNTED: Report["measurements"] = [{
  ...FULL.measurements![0]!, security: { vulnerabilities: { scanner: "osv-scanner", critical: 2, high: 0 } }
}]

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
    expect(text).toMatch(/finance: 0 critical, 1 high .*education: 2 critical ?, 0 high \(osv-scanner, when measured\)/)
    expect(text).not.toContain("finance: 2 critical")
    const unchecked = section(front([{ ...FULL, measurements, advisories: { source: "osv", releases: [] } }]), "Status")
    expect(unchecked).toContain("finance: 2 critical")
    expect(unchecked).not.toContain("No release was checked")
  })

  it("gives every measured artifact without a checked release a line, also one without a scanner", () => {
    const measurements = ["finance", "education"].map((artifact) => ({ ...FULL.measurements![0]!, artifact }))
    expect(section(front([{ ...FULL, measurements }]), "Status"))
      .toMatch(/1 high .*education: Not measured finance: None/)
    expect(section(front([{ ...EMPTY, measurements }]), "Status"))
      .toContain("finance: Not measured education: Not measured")
  })

  it("says on the overview that a release does not mark its development tools, only when it does not", () => {
    const sentence = "finance: the release does not mark its development tools"
    expect(section(front([FULL]), "Status")).toContain(sentence)
    const { development: _, ...release } = FULL.advisories!.releases[0] as CheckedRelease
    expect(section(front([{ ...FULL, advisories: { source: "osv", releases: [release] } }]), "Status"))
      .not.toContain("development tools")
  })

  it("shows the measured advisories beside advisories that could not be read", () => {
    const text = section(front([{
      ...EMPTY, measurements: COUNTED, not_read: [{ part: "advisories", why: "HTTP 502" }]
    }]), "Status")
    expect(text)
      .toMatch(/Could not be read \(HTTP 502\)\. finance: 2 critical ?, 0 high \(osv-scanner, when measured\)/)
  })

  it("says that measured advisories are incomplete, or could not be read, when the measurements were not", () => {
    const not_read = [{ part: "measurements", why: "HTTP 502" }] as const
    expect(section(front([{ ...EMPTY, measurements: COUNTED, not_read }]), "Status"))
      .toMatch(/Incomplete: not all measurements could be read \(HTTP 502\)\. finance: 2 critical/)
    expect(section(front([{ ...EMPTY, not_read }]), "Status"))
      .toContain("The measurements could not be read (HTTP 502)")
  })

  it("says None only of what was read when an incomplete part is empty", () => {
    const row = (changes: Partial<Report>): string => section(front([{ ...EMPTY, ...changes }]), "Status")
    const empty = {
      releases: [{ ...FULL.releases!, latest: [] }, "No release yet"],
      advisories: [{ source: "osv", releases: [] }, "No release was checked"],
      measurements: [[], "No measurement yet"],
      jobs: [[], "No jobs"]
    } as const
    for (const [part, [value, sentence]] of Object.entries(empty)) {
      expect(row({ [part]: value }), part).toContain(sentence)
      const incomplete = row({ [part]: value, not_read: [{ part, why: "invalid" }] } as Partial<Report>)
      expect(incomplete, part).toContain("None in what was read")
      expect(incomplete, part).not.toContain(sentence)
    }
  })

  it("never shows a number for what was not read, not measured or not there", () => {
    const row = (changes: Partial<Report>): string => section(front([{ ...EMPTY, ...changes }]), "Status")
    expect(row({}).split(NOTHING)).toHaveLength(5)
    const parts = ["measurements", "releases", "advisories", "jobs"] as const
    const unread = row({ not_read: parts.map((part) => ({ part, why: "HTTP 403" })) })
    expect(unread.split("Could not be read (HTTP 403)")).toHaveLength(5)
    expect(unread).not.toContain(NOTHING)
    const { gates: _, ...ungated } = FULL.measurements![0]!
    expect(row({ measurements: [ungated] })).toContain("finance: No gates")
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
    expect(text).toContain("Visibility Private")
    expect(seen(own(EMPTY).text)).toContain("Visibility Public")
  })

  it("links to the run of the report only when the report has its address", () => {
    const url = "https://github.com/jan-ru/example/actions/runs/1"
    expect(own({ ...EMPTY, run: { ...EMPTY.run, url } }).text).toContain(`<a href="${url}">Open the run</a>`)
    expect(own(EMPTY).text).not.toContain("Open the run")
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
      const incomplete = whole.replace(title, `${title} Incomplete: something could not be read (HTTP 403).`)
      expect(section(own({ ...present, not_read }), title))
        .toBe(part === "releases" ? incomplete.replace("None", "None in what was read") : incomplete)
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
    const unreleased: Report = { ...EMPTY, advisories: { source: "osv", releases: [] },
      releases: { last_change: "2027-01-03T09:00:00Z", latest: [], without_metrics: [], without_sbom: [] } }
    expect(section(own(unreleased), "Releases")).toMatch(
      /No release yet\. .*without metrics\.json None Releases without an SBOM None$/)
    expect(section(own(unreleased), "Advisories")).toContain("No release was checked")
    const not_read = [{ part: "releases", why: "invalid" }, { part: "advisories", why: "invalid" }] as const
    const releases = section(own({ ...unreleased, not_read }), "Releases")
    expect(releases.split("None in what was read")).toHaveLength(4)
    expect(releases).not.toMatch(/No release yet|None(?! in)/)
    const advisories = section(own({ ...unreleased, not_read }), "Advisories")
    expect(advisories).toContain("None in what was read")
    expect(advisories).not.toContain("No release was checked")
    // The releases without an SBOM are read with the advisories.
    expect(section(own({ ...unreleased, not_read: [not_read[1]] }), "Releases"))
      .toMatch(/without metrics\.json None Releases without an SBOM None in what was read$/)
    expect(section(own({ ...unreleased, not_read: [not_read[0]] }), "Releases"))
      .toMatch(/without metrics\.json None in what was read Releases without an SBOM None in what was read$/)
  })

  it("shows what each measurement holds, and calls the rest not measured", () => {
    const text = section(own(FULL), "Measurements")
    for (const shown of ["finance", "2027-01-01 10:00 UTC", "refs/tags/2027.01.01", "Lint : passed (lint)", "91.5 %",
      "120 passed, 0 failed", "Advisories when measured Not measured", "Secrets found 0",
      "7.1 of 10", "performance 0.98", "pages 12"]) expect(text).toContain(shown)
    const other = section(own(example("other-optional-fields.json")), "Measurements")
    for (const shown of ["Whole repository", "Gates No gates", "Coverage Expected, not measured", "Lint errors 0",
      "Type errors 2",
      "40 passed, 0 failed, 3 skipped", "0 critical, 0 high, 1 medium, 0 low (osv-scanner)",
      "Secrets found Expected, not measured",
      "Branch-Protection 8", "Fuzzing 0", "best practices 0.96"]) expect(other).toContain(shown)
  })

  const BARE: Measurement = { commit: "0".repeat(40), ref: "refs/heads/main", measured_at: "2027-01-04T00:00:00Z" }
  const MEASURED: Measurement = { ...BARE,
    quality: { coverage_pct: 0, lint_errors: 0, type_errors: 0, tests: { passed: 0, failed: 0 } },
    security: { secrets_found: 0, scorecard: { version: "v5.3.0", score: 0 } } }
  const SIX = {
    coverage: ["Coverage", "0.0 %"], tests: ["Tests", "0 passed, 0 failed"], lint_errors: ["Lint errors", "0"],
    type_errors: ["Type errors", "0"], secrets: ["Secrets found", "0"],
    scorecard: ["OpenSSF Scorecard", "0 of 10 (v5.3.0)"]
  } as const

  /** The names and values under the heading of this artifact. */
  const values = ({ text }: Html, artifact = "Whole repository"): Record<string, string> => {
    const found = text.split("<h3>").find((each) => each.startsWith(`${artifact}</h3>`))!.split("</table>")[0]!
    return Object.fromEntries([...found.matchAll(/<tr><th scope="row">(.*?)<\/th><td>(.*?)<\/td><\/tr>/gs)]
      .map(([, name, value]) => [name!, seen(value!)]))
  }

  it("shows each expected figure as its value, as not applicable with the reason, or as missing, per artifact", () => {
    const measurements = [{ ...MEASURED, artifact: "one" }, { ...BARE, artifact: "two" }]
    const reasons = Object.fromEntries(Object.keys(SIX).map((figure) => [figure, `No ${figure} here`]))
    const [page, marked] = [own({ ...EMPTY, measurements }), own({ ...EMPTY, measurements }, 0, reasons)]
    for (const [figure, [name, value]] of Object.entries(SIX)) {
      expect(values(page, "one")[name], name).toBe(value)
      expect(values(page, "two")[name], name).toBe("Expected, not measured")
      // A measured value is shown also when the figure is marked.
      expect(values(marked, "one")[name], name).toBe(value)
      expect(values(marked, "two")[name], name).toBe(`Does not apply: No ${figure} here`)
    }
    for (const name of ["Advisories when measured", "Lighthouse, 0 to 1"]) {
      expect(values(page, "two")[name]).toBe("Not measured")
      expect(values(marked, "two")[name]).toBe("Not measured")
    }
    expect(page.text).toContain('<span class="muted">Expected, not measured</span>')
    expect(marked.text).toContain('<span class="muted">Does not apply: No tests here</span>')
  })

  it("names the missing figures under Needs attention, per artifact, and not those that do not apply", () => {
    const { type_errors: _, lint_errors: __, ...quality } = MEASURED.quality!
    const report = { ...EMPTY, flags: [flag("note", "own")],
      measurements: [{ ...MEASURED, artifact: "one" }, { ...MEASURED, quality, artifact: "two" }] }
    expect(section(own(report), "Needs attention"))
      .toMatch(/whole repository own ⚪ note two Expected, not measured: type errors, lint errors$/)
    expect(section(own(report, 0, { type_errors: "No types" }), "Needs attention"))
      .toMatch(/two Expected, not measured: lint errors$/)
    const neither = own({ ...report, flags: [] }, 0, { type_errors: "No types", lint_errors: "No code" })
    expect(section(neither, "Needs attention")).toContain("Nothing needs attention")
  })

  it("shows the reason why a figure does not apply escaped", () => {
    const { text } = own({ ...EMPTY, measurements: [BARE] }, 0, { tests: `<script>"why` })
    expect(text).toContain("Does not apply: &lt;script&gt;&quot;why")
    expect(text).not.toContain("<script")
  })

  it("shows the gates in their groups by their own names, the failed ones marked, and an empty group", () => {
    const gate = (name: string, passed = true): Gate => ({ name, passed })
    const page = (gates: Gate[]): Html => own({ ...EMPTY, measurements: [{ ...MEASURED, gates }] })
    const gates = page([gate("made-up"), gate("unit-tests"), gate("ruff", false), gate("e2e-tests"),
      gate("actionlint", false), gate("lint"), gate("build", false), gate(`<script>"passed`),
      gate(`<script>"failed`, false)])
    expect(values(gates).Gates).toBe([
      "Tests : passed (unit-tests, e2e-tests)",
      "Types : Not reported",
      "Lint : ❌ failed: ruff, actionlint ; passed: lint",
      "Build : ❌ failed: build",
      "Dependencies : Not reported",
      "Features : Not reported",
      `Other checks : ❌ failed: <script>"failed ; passed: made-up, <script>"passed`
    ].join(" "))
    expect(gates.text).toContain("<strong>ruff, actionlint</strong>")
    expect(gates.text).toContain('<strong>Types</strong>: <span class="muted">Not reported</span>')
    expect(gates.text).not.toContain("<script")
    expect(values(page([gate("lint")])).Gates).not.toContain("Other checks")
    expect(section(page([gate("lint")]), "Needs attention")).toContain("Nothing needs attention")
    expect(values(own({ ...EMPTY, measurements: [BARE] })).Gates).toBe("No gates")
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

  it("says how many packages of a release are not on the default branch, and nothing when all are", () => {
    const text = (unmatched?: number): string => section(own({ ...EMPTY, releases: { ...FULL.releases!,
      latest: [{ ...FULL.releases!.latest[0]!, ...(unmatched === undefined ? {} : { unmatched }) }] } }), "Releases")
    expect(text(2)).toContain("3 commits to its packages 2 packages not found on the default branch")
    for (const none of [undefined, 0]) expect(text(none)).not.toContain("not found on the default branch")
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
    expect([...text.matchAll(/>ID-([a-z]+)/g)].map(([, severity]) => severity))
      .toEqual(["critical", "high", "medium", "low", "unscored", "none"])
  })

  it("links each advisory to osv.dev by its id, also one that is not counted, and no alias", () => {
    const release = FULL.advisories!.releases[0] as CheckedRelease
    const purl = "pkg:npm/example@1.0.0"
    const { text } = own({ ...EMPTY, advisories: { source: "osv", releases: [{
      ...release,
      found: [{ id: "A:._-", aliases: ["CVE-2026-00001"], purl, severity: "high" }],
      outside_stated_range: [{ id: "GHSA-kkkk-mmmm-nnnn", purl, range: "< 1.0.0" }]
    }] } })
    expect(text).toContain('<a href="https://osv.dev/vulnerability/A%3A._-">A:._-</a>')
    expect(text).toContain('<a href="https://osv.dev/vulnerability/GHSA-kkkk-mmmm-nnnn">GHSA-kkkk-mmmm-nnnn</a>')
    expect(text.match(/osv\.dev/g)).toHaveLength(2)
  })

  it("says how many advisories are counted but not listed, and nothing when all are", () => {
    const release = FULL.advisories!.releases[0] as CheckedRelease
    const counts = { critical: 1, high: 1, medium: 0, low: 0, unscored: 0, not_affected: 1 }
    const text = (changes: Partial<CheckedRelease>): string => section(own({ ...EMPTY,
      advisories: { source: "osv", releases: [{ ...release, ...changes }] } }), "Advisories")
    const [high] = release.found
    expect(text({ counts })).toContain("2 advisories are counted but not listed.")
    // One of severity none is listed and not counted, unless it is analysed.
    expect(text({ counts, found: [high!, { ...high!, severity: "none" }] })).toContain("2 advisories are counted")
    expect(text({ counts, found: [high!, high!, { ...high!, severity: "none", analysis:
      { justification: "code_not_present" } }] })).not.toContain("not listed")
    const none = { critical: 0, high: 0, medium: 0, low: 0, unscored: 0, not_affected: 0 }
    expect(text({ counts: none, development: { components: 1, counts: { ...none, critical: 1 } } }))
      .toContain("1 advisory is counted but not listed.")
    for (const name of NAMES.filter((name) => example(name).advisories)) {
      expect(section(own(example(name)), "Advisories")).not.toContain("not listed")
    }
  })

  it("says how many recorded analyses applied to no advisory, and nothing when there are none", () => {
    const text = (ignored: number): string => section(own({ ...EMPTY, advisories: { source: "osv", releases: [
      { ...FULL.advisories!.releases[0] as CheckedRelease, ignored_analyses: ignored }] } }), "Advisories")
    expect(text(1)).toContain("1 recorded analysis applied to no advisory.")
    expect(text(0)).not.toContain("applied to no advisory")
  })

  it("says that the version of a dependency is not known when the report has none", () => {
    const { version: _, ...dependency } = FULL.dependencies![0]!.direct![0]!
    expect(section(own({ ...EMPTY, dependencies: [{ ...FULL.dependencies![0]!, direct: [dependency] }] }),
      "Dependencies")).toContain("example Not known npm")
  })

  it("says how many direct dependencies are not named", () => {
    const text = (direct: number, listed: number): string => section(own({ ...EMPTY, dependencies: [{
      ...FULL.dependencies![0]!, totals: { direct, transitive: 1, all: 9 },
      direct: Array(listed).fill(FULL.dependencies![0]!.direct![0]!)
    }] }), "Dependencies")
    expect(text(5, 0)).toContain("5 direct dependencies are not named.")
    expect(text(5, 0)).not.toContain("No direct dependencies")
    expect(text(5, 4)).toContain("1 direct dependency is not named.")
    expect(text(4, 4)).not.toContain("not named")
    expect(text(0, 0)).toContain("No direct dependencies.")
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
    const job = { ...FULL.jobs![0]!, schedule: [] }
    expect(section(own({ ...EMPTY, jobs: [job] }), "Jobs")).toContain("scheduled Not known 2027-01-02")
  })

  it("shows the days of the production check, the newest first, with the pages that failed", () => {
    const days = [{ day: "2027-01-02", passed: true, failed_pages: [], pages: 2 }, ...FULL.production!]
    expect(section(own({ ...EMPTY, production: days }), "Production"))
      .toMatch(/2027-01-03 ❌ failed \/financials 2 2027-01-02 passed None 2/)
    const unnamed = [{ day: "2027-01-03", passed: false, failed_pages: [], pages: 2 }]
    expect(section(own({ ...EMPTY, production: unnamed }), "Production")).toMatch(/❌ failed Not named 2$/)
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
    expect(text).toBe("Counts Open issues could not be read (HTTP 502).")
    const { open_issues: _, ...counts } = FULL.counts!
    const page = own({ ...EMPTY, counts, not_read: [{ part: "open_issues", why: "HTTP 502" }] })
    expect(section(page, "Counts"))
      .toContain("Counts Incomplete: open issues could not be read (HTTP 502). Features 18")
    const why = "invalid"
    const neither = own({ ...EMPTY, not_read: [{ part: "counts", why }, { part: "open_issues", why }] })
    expect(section(neither, "Counts"))
      .toBe("Counts Could not be read (invalid). Open issues could not be read (invalid).")
  })

  it("names the other repositories it uses, and how", () => {
    expect(section(own(FULL), "Links")).toContain("jan-ru/other workflow")
  })
})
