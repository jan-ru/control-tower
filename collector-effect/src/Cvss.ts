/**
 * Severity: the highest CVSS v3.x base score among an advisory's entries, by FIRST's formula
 * (docs/adr/0008-current-advisories.md). Pure; `collect.py`'s `cvss3_score`, `band` and `severity_of`.
 */
import { get, items, roundInt, strip, splitOnce } from "./Py.ts"

/** CVSS v3.1's Roundup: the smallest number with one decimal that is not below `value`, free of float noise. */
export const roundup = (value: number): number => {
  const whole = roundInt(value * 100_000)
  return whole % 10_000 === 0 ? whole / 100_000 : (Math.floor(whole / 10_000) + 1) / 10
}

const WEIGHTS: Record<string, Record<string, number>> = {
  AV: { N: 0.85, A: 0.62, L: 0.55, P: 0.2 },
  AC: { L: 0.77, H: 0.44 },
  UI: { N: 0.85, R: 0.62 },
  C: { H: 0.56, L: 0.22, N: 0.0 },
  I: { H: 0.56, L: 0.22, N: 0.0 },
  A: { H: 0.56, L: 0.22, N: 0.0 }
}
const PR: Record<string, Record<string, number>> = { U: { N: 0.85, L: 0.62, H: 0.27 }, C: { N: 0.85, L: 0.68, H: 0.5 } }

const weight = (table: Record<string, Record<string, number>>, metric: string, value: string | undefined) =>
  value === undefined || !Object.hasOwn(table[metric] ?? {}, value) ? undefined : table[metric]![value]

/** The base score of a CVSS v3.0 or v3.1 vector; `undefined` if it is not one. */
export const cvss3Score = (vector: string): number | undefined => {
  const parts = strip(vector).split("/")
  if (parts[0] !== "CVSS:3.0" && parts[0] !== "CVSS:3.1") return undefined
  const pairs = parts.slice(1).map((p) => splitOnce(p, ":"))
  const metrics = new Map(pairs.filter((p) => p.length === 2).map((p) => [p[0]!, p[1]!]))
  if (metrics.size !== pairs.length) return undefined // a metric given twice, or a part that is no metric
  const scope = metrics.get("S")
  const w: Record<string, number> = {}
  for (const metric of Object.keys(WEIGHTS)) {
    const found = weight(WEIGHTS, metric, metrics.get(metric))
    if (found === undefined) return undefined
    w[metric] = found
  }
  const pr = scope === undefined ? undefined : weight(PR, scope, metrics.get("PR"))
  if (pr === undefined) return undefined
  const iss = 1 - (1 - w["C"]!) * (1 - w["I"]!) * (1 - w["A"]!)
  const impact = scope === "U" ? 6.42 * iss : 7.52 * (iss - 0.029) - 3.25 * (iss - 0.02) ** 15
  const exploitability = 8.22 * w["AV"]! * w["AC"]! * pr * w["UI"]!
  if (impact <= 0) return 0
  const total = scope === "U" ? impact + exploitability : 1.08 * (impact + exploitability)
  return roundup(Math.min(total, 10))
}

export type Band = "critical" | "high" | "medium" | "low" | "none"

/** critical ≥ 9.0, high ≥ 7.0, medium ≥ 4.0, low > 0; a score of 0.0 is `none`, listed but not counted. */
export const band = (score: number): Band =>
  score >= 9 ? "critical" : score >= 7 ? "high" : score >= 4 ? "medium" : score > 0 ? "low" : "none"

export type Severity = Band | "unscored"
export type Unscored = "cvss_v4_only" | "no_cvss"

/** `str(e.get("score", ""))`, for the values a severity entry can hold. */
const pyStr = (v: unknown): string => (v === undefined ? "" : v === null ? "None" : typeof v === "string" ? v : String(v))

/** (severity, score, why unscored): the highest CVSS v3.x score among the advisory's severity entries. */
export const severityOf = (vuln: unknown): readonly [Severity, number | undefined, Unscored | undefined] => {
  const entries = [...items(get(vuln, "severity")), ...items(get(vuln, "affected")).flatMap((a) => items(get(a, "severity")))]
  const scores = entries
    .filter((e) => get(e, "type") === "CVSS_V3")
    .map((e) => cvss3Score(pyStr(get(e, "score"))))
    .filter((s): s is number => s !== undefined)
  if (scores.length > 0) {
    const top = Math.max(...scores)
    return [band(top), top, undefined]
  }
  return ["unscored", undefined, entries.some((e) => get(e, "type") === "CVSS_V4") ? "cvss_v4_only" : "no_cvss"]
}
