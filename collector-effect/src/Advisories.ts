/**
 * The pure half of the advisory checks (docs/adr/0008-current-advisories.md, 0013, 0014): what an SBOM holds, how
 * OSV's records group, score and rank. `Collect.ts` does the fetching. `collect.py`'s `checkable` to
 * `release_advisories`.
 */
import { type Severity, type Unscored, severityOf } from "./Cvss.ts"
import * as PyJson from "./PyJson.ts"
import {
  compareKeys, get, instant, isDict, items, PyException, rpartition, partition, sortedBy, sortedStrings, strip,
  truthy, valueError
} from "./Py.ts"
import { statedRange } from "./StatedRange.ts"

export const SBOM_ASSET = "sbom.cdx.json"
export const SEVERITIES = ["critical", "high", "medium", "low", "unscored"] as const
const RANK: Record<string, number> = { critical: 0, high: 1, medium: 2, low: 3, none: 4, unscored: 5 }

/** The purl as sent to OSV, without qualifiers or subpath; `undefined` when it is not a purl with a version. */
export const checkable = (purl: unknown): string | undefined => {
  if (typeof purl !== "string" || !purl.startsWith("pkg:")) return undefined
  const bare = purl.split("#")[0]!.split("?")[0]!
  const version = partition(rpartition(bare, "/")[2], "@")[2] // after the last `/`: an npm scope's `@` is no version
  return version ? bare : undefined
}

/** `json.loads` of an SBOM: a `ValueError` saying "not JSON: ..." when it is none. */
const bomOf = (content: Uint8Array): unknown => {
  try {
    return PyJson.loads(content)
  } catch (error) {
    if (error instanceof PyJson.JsonDecodeError || error instanceof PyJson.UnicodeError) {
      return valueError(`not JSON: ${error.message}`)
    }
    throw error
  }
}

export interface Purls {
  readonly components: number
  readonly purls: ReadonlyArray<string>
  readonly notChecked: number
}

/** (components, the distinct purls to check, components not checked). A `ValueError` when it is no CycloneDX JSON. */
export const sbomPurls = (content: Uint8Array): Purls => {
  const bom = bomOf(content)
  if (!isDict(bom) || get(bom, "bomFormat") !== "CycloneDX") valueError("not a CycloneDX SBOM (bomFormat is not CycloneDX)")
  let components = 0
  let notChecked = 0
  const purls = new Set<string>()
  const pending = items(get(bom, "components"))
  while (pending.length > 0) {
    const component = pending.pop()
    if (!isDict(component)) valueError("a component is not a JSON object")
    components += 1
    pending.push(...items(get(component, "components")))
    const purl = checkable(get(component, "purl"))
    if (purl === undefined) notChecked += 1
    else purls.add(purl)
  }
  return { components, purls: sortedStrings(purls), notChecked }
}

// CycloneDX's `analysis.justification` values (docs/adr/0013-recorded-not-affected-analyses.md).
const JUSTIFICATIONS = new Set([
  "code_not_present", "code_not_reachable", "requires_configuration", "requires_dependency", "requires_environment",
  "protected_by_compiler", "protected_at_runtime", "protected_at_perimeter", "protected_by_mitigating_control"
])

export interface Analysis {
  readonly state: "not_affected"
  readonly justification: string
  readonly detail: string
}

export interface VexEntry {
  readonly ids: ReadonlySet<unknown>
  readonly purls: ReadonlySet<string>
  readonly analysis: Analysis | undefined
}

/**
 * The `not_affected` entries of the SBOM's VEX: the advisory ids each names, the checkable purls of the components
 * its `affects` names by `bom-ref`, and the analysis stored beside the advisory (`undefined` when it lacks a
 * justification from CycloneDX's list or a detail). Called after `sbomPurls`; a `ValueError` when `vulnerabilities`
 * is not a list.
 */
export const sbomAnalyses = (content: Uint8Array): ReadonlyArray<VexEntry> => {
  const bom = PyJson.loads(content)
  const refs = new Map<string, string>()
  const pending = items(get(bom, "components"))
  while (pending.length > 0) {
    const component = pending.pop()
    pending.push(...items(get(component, "components")))
    const purl = checkable(get(component, "purl"))
    const ref = get(component, "bom-ref")
    if (typeof ref === "string" && purl) refs.set(ref, purl)
  }
  const entries = get(bom, "vulnerabilities")
  if (truthy(entries) && !Array.isArray(entries)) valueError("vulnerabilities is not a list")
  const found: Array<VexEntry> = []
  for (const entry of items(entries)) {
    if (!isDict(entry)) {
      found.push({ ids: new Set(), purls: new Set(), analysis: undefined })
      continue
    }
    const analysis = isDict(entry["analysis"]) ? entry["analysis"] : {}
    if (get(analysis, "state") !== "not_affected") continue
    const names = [get(entry, "id"), ...items(get(entry, "references")).filter(isDict).map((r) => get(r, "id"))]
    const affects = items(get(entry, "affects")).filter(isDict).map((a) => get(a, "ref"))
    const detail = get(analysis, "detail")
    const justification = get(analysis, "justification")
    if (justification !== null && typeof justification === "object") {
      throw new PyException("TypeError", "unhashable type: 'list'") // `in` a set, as Python's would raise
    }
    const valid = typeof justification === "string" && JUSTIFICATIONS.has(justification) && typeof detail === "string" &&
      strip(detail) !== ""
    found.push({
      ids: new Set(names.filter((n) => typeof n === "string")),
      purls: new Set(affects.filter((r): r is string => typeof r === "string" && refs.has(r)).map((r) => refs.get(r)!)),
      analysis: valid ? { state: "not_affected", justification: justification, detail: strip(detail) } : undefined
    })
  }
  return found
}

export interface Advisory {
  readonly id: string
  readonly aliases: ReadonlyArray<string>
  readonly purl: string
  readonly severity: Severity
  readonly score: number | null
  readonly published: string | null
  readonly unscored?: Unscored
  analysis?: Analysis
}

/**
 * Store each valid analysis beside the advisories it names (by id or alias) on the components it affects. Returns
 * the analyses that applied to none: malformed, or naming no advisory found against those components.
 */
export const applyAnalyses = (found: ReadonlyArray<Advisory>, analyses: ReadonlyArray<VexEntry>): number => {
  const used = new Set<number>()
  for (const adv of found) {
    const names = new Set([adv.id, ...adv.aliases])
    const matching = analyses.flatMap((a, i) =>
      a.analysis && a.purls.has(adv.purl) && [...names].some((n) => a.ids.has(n)) ? [i] : []
    )
    if (matching.length > 0) {
      adv.analysis = analyses[matching[0]!]!.analysis!
      matching.forEach((i) => used.add(i))
    }
  }
  return analyses.length - used.size
}

const idOf = (v: unknown): string => {
  const id = get(v, "id")
  if (id === undefined) throw new PyException("KeyError", "'id'")
  return id as string
}

/** The advisories of one package, grouped so that ids that are aliases of each other count once. */
export const grouped = (vulns: ReadonlyArray<unknown>): Array<Array<unknown>> => {
  let groups: Array<[Set<unknown>, Array<unknown>]> = []
  for (const vuln of vulns) {
    const names = new Set<unknown>([idOf(vuln), ...items(get(vuln, "aliases"))])
    const meets = (g: [Set<unknown>, Array<unknown>]) => [...g[0]].some((n) => names.has(n))
    const joined = groups.filter(meets)
    groups = groups.filter((g) => !meets(g))
    groups.push([new Set([...names, ...joined.flatMap((g) => [...g[0]])]), [...joined.flatMap((g) => g[1]), vuln]])
  }
  return groups.map(([, members]) => members)
}

/** An OSV timestamp as an instant; one without a zone (or a bare date) is taken as UTC. */
export const utc = (timestamp: string): number => instant(timestamp.replace("Z", "+00:00"))

export const advisory = (purl: string, members: ReadonlyArray<unknown>): Advisory => {
  const scored = members.map((v) => [severityOf(v), v] as const)
  const ranked = [...scored].sort((a, b) =>
    compareKeys([a[0][1] === undefined, -(a[0][1] ?? 0), idOf(a[1])], [b[0][1] === undefined, -(b[0][1] ?? 0), idOf(b[1])])
  )
  const [[severity, score, why0], first] = ranked[0]!
  const why = why0 === "no_cvss" && scored.some(([s]) => s[2] === "cvss_v4_only") ? "cvss_v4_only" : why0
  const firstId = idOf(first)
  const names = new Set<string>(members.map(idOf))
  for (const v of members) for (const a of items(get(v, "aliases"))) names.add(a as string)
  names.delete(firstId)
  let published: string | null = null
  for (const v of members) {
    const p = get(v, "published")
    if (truthy(p) && (published === null || utc(p as string) < utc(published))) published = p as string
  }
  return {
    id: firstId,
    aliases: sortedStrings(names),
    purl,
    severity,
    score: score ?? null,
    published,
    ...(why === undefined ? {} : { unscored: why })
  }
}

export interface Excluded {
  readonly id: string
  readonly purl: string
  readonly range: string
}

/** (the advisories that affect the purls, those OSV lists that GitHub's stated range excludes). */
export const releaseAdvisories = (
  purls: ReadonlyArray<string>,
  ids: ReadonlyMap<string, ReadonlyArray<string>>,
  vulns: ReadonlyMap<string, unknown>
): readonly [Array<Advisory>, Array<Excluded>] => {
  const found: Array<Advisory> = []
  const excluded: Array<Excluded> = []
  for (const purl of purls) {
    const live = [...new Set(ids.get(purl) ?? [])].map((i) => vulns.get(i)).filter((v) => !truthy(get(v, "withdrawn")))
    const outside = new Map<string, string>()
    for (const v of live) {
      const range = statedRange(purl, v)
      if (range) outside.set(idOf(v), range)
    }
    excluded.push(...[...outside].map(([id, range]) => ({ id, purl, range })))
    found.push(...grouped(live.filter((v) => !outside.has(idOf(v)))).map((members) => advisory(purl, members)))
  }
  const ranked = sortedBy(found, (a) => [RANK[a.severity]!, -(a.score ?? 0), a.id, a.purl])
  return [ranked, sortedBy(excluded, (e) => [e.purl, e.id])]
}

/** The release's `sbom.cdx.json` asset, if it carries one. */
export const sbomAsset = (release: unknown): unknown =>
  items(get(release, "assets")).find((a) => get(a, "name") === SBOM_ASSET)

