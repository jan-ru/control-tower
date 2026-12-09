/**
 * GitHub's stated range where OSV's is open (docs/adr/0014-github-stated-range.md). Pure; `collect.py`'s
 * `semver`, `outside_stated_range`, `purl_package` and `stated_range`.
 */
import { get, items, list, PY_SPACE, rpartition, partition, strip, truthy, unquote } from "./Py.ts"

const SEMVER = /^v?(\d+)\.(\d+)\.(\d+)(?:-([0-9A-Za-z.-]+))?(?:\+[0-9A-Za-z.-]+)?$/
const CONSTRAINT = new RegExp(`^(<=|>=|<|>|=)?[${PY_SPACE}]*([^${PY_SPACE}]+)$`)

type Ident = readonly [0, bigint, ""] | readonly [1, 0n, string]
/** A SemVer 2.0 version as a key that sorts by its precedence. */
export interface SemVerKey {
  readonly core: readonly [bigint, bigint, bigint]
  readonly release: boolean
  readonly ids: ReadonlyArray<Ident>
}

/** A Semantic Versioning 2.0 version as a key that sorts by its precedence; `undefined` when it is not one. */
export const semver = (version: string): SemVerKey | undefined => {
  const match = SEMVER.exec(strip(version))
  if (!match) return undefined
  const [, major, minor, patch, pre] = match
  // A release sorts after its pre-releases; numeric identifiers sort below alphanumeric ones and by value.
  const ids: Array<Ident> = pre === undefined
    ? []
    : pre.split(".").map((i) => (/^[0-9]+$/.test(i) ? [0, BigInt(i), ""] as const : [1, 0n, i] as const))
  return { core: [BigInt(major!), BigInt(minor!), BigInt(patch!)], release: pre === undefined, ids }
}

const cmp = (a: bigint | number | string, b: bigint | number | string): number => (a < b ? -1 : a > b ? 1 : 0)

/** Python's tuple comparison of two keys. */
export const compareSemver = (a: SemVerKey, b: SemVerKey): number => {
  for (let i = 0; i < 3; i++) {
    const c = cmp(a.core[i]!, b.core[i]!)
    if (c !== 0) return c
  }
  if (a.release !== b.release) return a.release ? 1 : -1
  for (let i = 0; i < Math.min(a.ids.length, b.ids.length); i++) {
    const x = a.ids[i]!
    const y = b.ids[i]!
    const c = cmp(x[0], y[0]) || cmp(x[1], y[1]) || cmp(x[2], y[2])
    if (c !== 0) return c
  }
  return a.ids.length - b.ids.length
}

/**
 * Whether `version` lies outside a GitHub range such as `< 0.19.3` or `>= 7.0.0, < 11.0.1`. True only when the
 * range ends in an exclusive upper bound; false whenever a part cannot be read.
 */
export const outsideStatedRange = (version: string, stated: string): boolean => {
  const key = semver(version)
  const parts = stated.split(",").map((p) => CONSTRAINT.exec(strip(p)))
  if (key === undefined || !parts.every((p) => p !== null)) return false
  const bounds = parts.map((m) => [m[1] ?? "=", semver(m[2]!)] as const)
  if (bounds.some(([, k]) => k === undefined) || !bounds.some(([op]) => op === "<")) return false
  const holds = (op: string, k: SemVerKey) => {
    const c = compareSemver(key, k)
    return op === "<" ? c < 0 : op === "<=" ? c <= 0 : op === ">" ? c > 0 : op === ">=" ? c >= 0 : c === 0
  }
  return !bounds.every(([op, k]) => holds(op, k!))
}

/** (the purl's type, package name, version): `pkg:npm/%40s/x@1.0` as `npm`, `@s/x`, `1.0`. */
export const purlPackage = (purl: string): readonly [string, string, string] => {
  const [path, , version] = rpartition(purl.startsWith("pkg:") ? purl.slice(4) : purl, "@")
  const [kind, , name] = partition(path, "/")
  return [kind, unquote(name), unquote(version)]
}

/** `set(e) <= {"introduced"}` for an OSV range event. */
const onlyIntroduced = (event: unknown) => list(event).every((k) => k === "introduced")

/**
 * GitHub's stated range when it shows that this npm version is not affected although OSV lists it; else
 * `undefined`. Only when every entry of the advisory for the package is an open range (`introduced` and nothing
 * after it) whose version list does not name this version, and the version lies outside every stated range.
 */
export const statedRange = (purl: string, vuln: unknown): string | undefined => {
  const [kind, name, version] = purlPackage(purl)
  if (kind !== "npm") return undefined // the ranges are compared as SemVer, which is npm's ordering
  const pkg = (a: unknown) => {
    const p = get(a, "package")
    return truthy(p) ? p : {}
  }
  const entries = items(get(vuln, "affected")).filter((a) => get(pkg(a), "ecosystem") === "npm" && get(pkg(a), "name") === name)
  const stated = entries.map((a) => {
    const specific = get(a, "database_specific")
    const range = get(truthy(specific) ? specific : {}, "last_known_affected_version_range")
    return truthy(range) ? String(range) : ""
  })
  const openOnly = entries.every((a) =>
    !items(get(a, "versions")).includes(version) && truthy(get(a, "ranges")) &&
    list(get(a, "ranges")).every((r) => items(get(r, "events")).every(onlyIntroduced))
  )
  if (entries.length > 0 && openOnly && stated.every((s) => s !== "" && outsideStatedRange(version, s))) {
    return [...new Set(stated)].join("; ")
  }
  return undefined
}

