// The advisories on a repository's page.
import { type Content, html } from "../html.ts"
import type { Advisory, CheckedRelease, SeverityCounts, UnreadableRelease } from "../report.ts"
import { advisoryLink, ago, count, day, muted, none, number, subject, table, words } from "./layout.ts"

const SEVERITIES = ["critical", "high", "medium", "low", "unscored", "not_affected"] as const satisfies
  ReadonlyArray<keyof SeverityCounts>

const SEVERITY_RANK: Readonly<Record<Advisory["severity"], number>> =
  { critical: 0, high: 1, medium: 2, low: 3, unscored: 4, none: 5 }

const UNSCORED: Readonly<Record<NonNullable<Advisory["unscored"]>, string>> =
  { no_cvss: "no CVSS score", cvss_v4_only: "only CVSS v4" }

const found = (title: string, advisories: ReadonlyArray<Advisory>, now: number): Content =>
  advisories.length === 0 ? undefined : [html`<h4>${title}</h4>\n`, table(title, [
    { title: "Severity" }, { title: "Advisory", kind: "wide" }, { title: "Package", kind: "wide" },
    { title: "Published" }, { title: "Why not affected" }
  ], advisories.toSorted((a, b) => SEVERITY_RANK[a.severity] - SEVERITY_RANK[b.severity]).map((advisory) => [
    [advisory.severity, advisory.score === undefined ? undefined : ` ${advisory.score.toFixed(1)}`,
      advisory.unscored && `, ${UNSCORED[advisory.unscored]}`],
    [advisoryLink(advisory.id), advisory.aliases && html`<p>${muted(advisory.aliases.join(", "))}</p>`],
    advisory.purl, // as it is: decoded it could hold marks that the schema refuses
    advisory.published === undefined
      ? muted("Not known")
      : `${day(advisory.published)}, ${ago(advisory.published, now)}`,
    advisory.analysis && words(advisory.analysis.justification)
  ]))]

const NONE: SeverityCounts = { critical: 0, high: 0, medium: 0, low: 0, unscored: 0, not_affected: 0 }

/** How many advisories are counted and not listed: the program leaves out one that the schema would refuse. */
const unlisted = (counts: SeverityCounts, listed: ReadonlyArray<Advisory>): number => {
  const counted = SEVERITIES.reduce((sum, severity) => sum + counts[severity], 0)
  // One of severity `none` is listed and not counted, unless an analysis makes it one that does not affect.
  return Math.max(0, counted - listed.filter(({ severity, analysis }) => severity !== "none" || analysis).length)
}

const checked = (release: CheckedRelease, now: number): Content => {
  const { components, not_checked: skipped, ignored_analyses: ignored, counts, development, found: all } = release
  const row = (name: string, of: SeverityCounts): Content[] => [name, ...SEVERITIES.map((severity) => of[severity])]
  const tools = development ? `, ${number(development.components)} of them development tools` : ""
  const product = all.filter((advisory) => !advisory.development)
  const own = all.filter((advisory) => advisory.development)
  const missing = unlisted(counts, product) + unlisted(development?.counts ?? NONE, own)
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
    missing === 0 ? undefined
      : html`<p>${count(missing, "advisory is", "advisories are")} counted but not listed.</p>\n`,
    found("Found", product, now),
    found("Found in development tools", own, now),
    release.outside_stated_range && [html`<h4>Not counted: outside the range that GitHub states</h4>\n`,
      table("Not counted",
        [{ title: "Advisory", kind: "wide" }, { title: "Package", kind: "wide" }, { title: "Affected versions" }],
        release.outside_stated_range.map(({ id, purl, range }) => [advisoryLink(id), purl, range]))]
  ]
}

/** The advisories of each release that was checked. */
export const advisories = (entries: ReadonlyArray<CheckedRelease | UnreadableRelease>, complete: boolean,
  now: number): Content =>
  entries.length === 0 ? none("No release was checked.", complete) : entries.map((release) => [
    html`<h3>${subject(release.artifact)}, ${release.tag}</h3>\n`,
    release.sbom === "read"
      ? checked(release, now)
      : html`<p>The SBOM could not be read, so its advisories are not checked.</p>\n`
  ])
