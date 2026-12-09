/**
 * One collection, as `scripts/collect.py` runs it (docs/specs/collector.md): fetch every source side by side,
 * validate and store the metrics files, then per repository write releases.json, deliveries.json and
 * advisories.json. The same decisions and the same files; Effect does the concurrency, the errors and the I/O.
 *
 * Concurrency follows `collect.py`'s two pools: one fiber per source (per repository in stage 3), and at most
 * `IO_WORKERS` leaf calls (asset downloads, OSV records) at a time, through one semaphore.
 */
import { Duration, Effect, Fiber, FileSystem, Result, Scope, Semaphore } from "effect"
import {
  applyAnalyses, type Advisory, type Purls, releaseAdvisories, SBOM_ASSET, sbomAnalyses, sbomAsset, sbomPurls, SEVERITIES,
  type VexEntry
} from "./Advisories.ts"
import { globJson, join, py, readTree, writeJson } from "./History.ts"
import * as PyJson from "./PyJson.ts"
import {
  compareStrings, get, instant, isDict, item, items, list, PyException, repr, round, sortedBy, sortedStrings, str, truthy,
  utcStamp
} from "./Py.ts"
import {
  type AtTags, deliveriesStatus, type DeliveriesDoc, getJson, releaseStatus, type Shared, type StatusDoc,
  storedAtTags, WHOLE_REPOSITORY
} from "./Releases.ts"
import { DataError, GitHub, type GitHubError, Osv, type OsvApi, type OsvError, SchemaCheck } from "./Services.ts"
import * as Zip from "./Zip.ts"

export const IO_WORKERS = 16 // leaf calls only (downloads, advisories), as collect.py's pool
const RELEASES_PER_PAGE = 100 // GitHub's largest page
const OSV_BATCH = 1000 // the most queries OSV takes in one querybatch call
export const KINDS = ["artifact", "release"] as const

export interface Source {
  readonly repo: string
  readonly kind: string
  readonly releases?: number
  readonly name?: string
  readonly branch?: string
}

/** One metrics.json as fetched, before it is trusted. */
interface Candidate {
  readonly origin: string
  readonly content: Uint8Array
}

export interface AdvisoriesDoc {
  readonly repo: string
  readonly checked_at: string
  readonly source: "osv"
  readonly releases: ReadonlyArray<AdvisoryEntry>
  readonly missing_sbom?: ReadonlyArray<{ readonly tag: string; readonly published_at: string; readonly url: string }>
}

type AdvisoryEntry =
  | { readonly artifact?: string; readonly tag: string; readonly error: string }
  | {
    readonly artifact?: string
    readonly tag: string
    readonly components: number
    readonly not_checked: number
    readonly counts: Readonly<Record<string, number>>
    readonly ignored_analyses: number
    readonly advisories: ReadonlyArray<Advisory>
    readonly outside_stated_range?: ReadonlyArray<{ readonly id: string; readonly purl: string; readonly range: string }>
  }

export interface Report {
  readonly stored: Array<string>
  readonly already: Array<string>
  readonly invalid: Array<string>
  readonly errors: Array<string>
  readonly empty: Array<string>
  readonly releases: Map<string, StatusDoc>
  readonly advisories: Map<string, AdvisoriesDoc>
  readonly deliveries: Map<string, DeliveriesDoc>
  readonly timings: Map<string, { metrics?: number; status?: number }>
}

const emptyReport = (): Report => ({
  stored: [], already: [], invalid: [], errors: [], empty: [],
  releases: new Map(), advisories: new Map(), deliveries: new Map(), timings: new Map()
})

export const failed = (report: Report): boolean => report.invalid.length > 0 || report.errors.length > 0

type Listing = Effect.Effect<ReadonlyArray<unknown>, GitHubError | DataError, GitHub>

// --- fetching -------------------------------------------------------------------------------------------------------

/** Every release, newest first, page by page until a page is short: an artifact's newest one may be far back. */
const allReleases = (repo: string): Listing =>
  Effect.gen(function*() {
    const found: Array<unknown> = []
    for (let page = 1; ; page++) {
      const listed = yield* getJson(`repos/${repo}/releases?per_page=${RELEASES_PER_PAGE}&page=${page}`)
      const releases = yield* py(() => list(listed))
      found.push(...releases)
      if (releases.length < RELEASES_PER_PAGE) return found
    }
  })

const fetchArtifact = (source: Source) =>
  Effect.gen(function*() {
    const { repo, name, branch } = source
    const gh = yield* GitHub
    const listing = yield* getJson(`repos/${repo}/actions/artifacts?name=${name}&per_page=50`)
    const runs = yield* py(() =>
      list(get(listing, "artifacts") ?? []).filter((a) => {
        const run = get(a, "workflow_run")
        return !truthy(get(a, "expired")) && get(truthy(run) ? run : {}, "head_branch") === branch
      })
    )
    if (runs.length === 0) return []
    const newest = yield* py(() => runs.reduce((best, a) => (compareStrings(str(a, "created_at"), str(best, "created_at")) > 0 ? a : best)))
    const archive = yield* gh.get(`repos/${repo}/actions/artifacts/${item(newest, "id")}/zip`).pipe(
      Effect.flatMap((bytes) => py(() => Zip.open(bytes)))
    )
    return yield* py((): ReadonlyArray<Candidate> => {
      if (!archive.names.includes("metrics.json")) {
        throw new PyException(
          "ValueError",
          `artifact ${item(newest, "id")} of ${repo} has no metrics.json (it holds [${archive.names.map(repr).join(", ")}])`
        )
      }
      const run = item(item(newest, "workflow_run"), "id")
      return [{ origin: `https://github.com/${repo}/actions/runs/${run}`, content: archive.read("metrics.json") }]
    })
  })

/** The newest `releases` releases' metrics.json assets, from the shared listing, downloaded side by side. */
const fetchReleases = (source: Source, listing: Listing, leaf: Semaphore.Semaphore) =>
  Effect.gen(function*() {
    const gh = yield* GitHub
    const releases = (yield* listing).slice(0, source.releases ?? 10)
    const assets = yield* py(() =>
      releases.flatMap((r) => list(get(r, "assets") ?? [])).filter((a) => item(a, "name") === "metrics.json")
    )
    return yield* Effect.forEach(assets, (a) =>
      Effect.gen(function*() {
        const id = yield* py(() => item(a, "id"))
        const content = yield* Semaphore.withPermit(leaf, gh.get(`repos/${source.repo}/releases/assets/${id}`, { download: true }))
        return { origin: str(a, "browser_download_url"), content } satisfies Candidate
      }), { concurrency: "unbounded" })
  })

// --- validation and storing ----------------------------------------------------------------------------------------

const problems = (data: unknown, repo: string, schema: string | undefined): Array<string> => {
  if (!isDict(data)) return ["not a JSON object"]
  const found: Array<string> = []
  if (schema) found.push(`schema: ${schema}`)
  if (get(data, "repo") !== repo) found.push(`repo is ${repr(get(data, "repo"))}, but the file was fetched from ${repo}`)
  const names = list(get(data, "packages") ?? []).filter(isDict).map((p) => get(p, "name"))
  const duplicates = sortedStrings(new Set(names.filter((n, i) => names.indexOf(n) !== i).map(String)))
  if (duplicates.length > 0) found.push(`package names are not unique: ${duplicates.join(", ")}`)
  return found
}

/** Only validated fields go into the path: repo, artifact and commit are all pattern-checked by the schema. */
const target = (data: unknown): string => {
  const [owner, name] = str(data, "repo").split("/")
  return join(owner!, name!, (get(data, "artifact") as string | undefined) ?? WHOLE_REPOSITORY, `${str(data, "commit")}.json`)
}

const writeLatest = (history: string) =>
  Effect.gen(function*() {
    const latest = new Map<string, readonly [number, { readonly [key: string]: PyJson.Out }]>()
    for (const parts of yield* globJson(history, 4)) {
      const tree = yield* readTree(join(history, ...parts))
      yield* py(() => {
        if (!(tree instanceof PyJson.PyObject)) throw new PyException("TypeError", "a stored file is not an object")
        const data = PyJson.toJs(tree)
        const key = `${str(data, "repo")}/${(get(data, "artifact") as string | undefined) ?? WHOLE_REPOSITORY}`
        // Compared as instants: as strings, 10:00+02:00 would sort after 09:00Z, which is later.
        const measured = instant(str(data, "measured_at"))
        const known = latest.get(key)
        if (known === undefined || measured > known[0]) {
          latest.set(key, [measured, {
            repo: tree.get("repo")!,
            ...(tree.has("artifact") ? { artifact: tree.get("artifact")! } : {}),
            commit: tree.get("commit")!,
            ref: tree.get("ref")!,
            measured_at: tree.get("measured_at")!,
            file: parts.join("/")
          }])
        }
      })
    }
    const entries = sortedBy([...latest.values()].map(([, e]) => e), (e) => [e["file"] as string])
    yield* writeJson(join(history, "latest.json"), entries)
  })

// --- current advisories (docs/adr/0008-current-advisories.md) --------------------------------------------------------

/** purl -> the ids of the advisories OSV lists for it, every page of every batch. */
const affecting = (purls: ReadonlyArray<string>, osv: OsvApi) =>
  Effect.gen(function*() {
    const found = new Map<string, Array<string>>(purls.map((p) => [p, []]))
    let pending: Array<readonly [string, unknown]> = purls.map((p) => [p, null])
    while (pending.length > 0) {
      const batch = pending.slice(0, OSV_BATCH)
      pending = pending.slice(OSV_BATCH)
      const queries = batch.map(([p, t]) => ({ package: { purl: p }, ...(truthy(t) ? { page_token: t } : {}) }))
      const answer = yield* osv.querybatch({ queries })
      yield* py(() => {
        const results = list(get(answer, "results") ?? [])
        if (results.length !== batch.length) {
          throw new PyException("ValueError", `OSV answered ${results.length} results to ${batch.length} queries`)
        }
        batch.forEach(([purl], i) => {
          const result = results[i]
          found.get(purl)!.push(...items(get(result, "vulns")).map((v) => str(v, "id")))
          const token = get(result, "next_page_token")
          if (truthy(token)) pending.push([purl, token])
        })
      })
    }
    return found
  })

type Held = (Purls & { readonly analyses: ReadonlyArray<VexEntry> }) | string

/**
 * (advisories.json for the source, or `null` when none of its releases carries an SBOM; the SBOMs it could not
 * read). The latest release per artifact is the one in `status`, so the SBOM comes from the release whose
 * metrics.json names the artifact.
 */
const advisoriesStatus = (
  repo: string,
  status: StatusDoc,
  releases: ReadonlyArray<unknown>,
  atTags: AtTags,
  osv: OsvApi,
  now: number
) =>
  Effect.gen(function*() {
    const gh = yield* GitHub
    const plan = yield* py(() => {
      const stamped = releases
        .filter((r) => truthy(atTags.get(str(r, "tag_name"))) && sbomAsset(r) !== undefined)
        .map((r) => instant(str(r, "published_at")))
      if (stamped.length === 0) return undefined
      const splitAt = Math.min(...stamped)
      const withoutSbom = releases
        .filter((r) => truthy(atTags.get(str(r, "tag_name"))) && sbomAsset(r) === undefined && instant(str(r, "published_at")) >= splitAt)
        .map((r) => ({ tag: str(r, "tag_name"), published_at: str(r, "published_at"), url: str(r, "html_url") }))
      const byTag = new Map(releases.map((r) => [str(r, "tag_name"), r]))
      return { withoutSbom, byTag }
    })
    if (plan === undefined) return [null, []] as const
    const read = new Map<string, Held>()
    for (const entry of status.releases) {
      const asset = yield* py(() => sbomAsset(plan.byTag.get(entry.tag) ?? {}))
      if (asset === undefined || read.has(entry.tag)) continue
      const content = yield* gh.get(`repos/${repo}/releases/assets/${yield* py(() => item(asset, "id"))}`, { download: true })
      read.set(entry.tag, yield* py((): Held => {
        try {
          return { ...sbomPurls(content), analyses: sbomAnalyses(content) }
        } catch (error) {
          if (error instanceof PyException && error.kind === "ValueError") return error.message
          if (error instanceof PyJson.JsonDecodeError || error instanceof PyJson.UnicodeError) return error.message
          throw error
        }
      }))
    }
    const purls = sortedStrings(new Set([...read.values()].flatMap((r) => (typeof r === "string" ? [] : r.purls))))
    const ids = yield* affecting(purls, osv)
    const vulns = new Map<string, unknown>()
    for (const id of sortedStrings(new Set([...ids.values()].flat()))) vulns.set(id, yield* osv.vuln(id))
    const entries: Array<AdvisoryEntry> = []
    const unreadable: Array<string> = []
    for (const entry of status.releases) {
      const held = read.get(entry.tag)
      if (held === undefined) continue
      const head = { ...(entry.artifact === undefined ? {} : { artifact: entry.artifact }), tag: entry.tag }
      if (typeof held === "string") {
        entries.push({ ...head, error: `${SBOM_ASSET} could not be read: ${held}` })
        unreadable.push(`${repo}: ${SBOM_ASSET} of ${entry.tag}: ${held}`)
        continue
      }
      const [found, excluded] = yield* py(() => releaseAdvisories(held.purls, ids, vulns))
      const ignored = applyAnalyses(found, held.analyses)
      const counts: Record<string, number> = {}
      for (const s of SEVERITIES) counts[s] = found.filter((a) => a.severity === s && a.analysis === undefined).length
      counts["not_affected"] = found.filter((a) => a.analysis !== undefined).length
      entries.push({
        ...head,
        components: held.components,
        not_checked: held.notChecked,
        counts,
        ignored_analyses: ignored,
        advisories: found,
        ...(excluded.length > 0 ? { outside_stated_range: excluded } : {})
      })
    }
    const doc: AdvisoriesDoc = {
      repo,
      checked_at: utcStamp(now),
      source: "osv",
      releases: entries,
      ...(plan.withoutSbom.length > 0 ? { missing_sbom: sortedBy(plan.withoutSbom, (m) => [-instant(m.published_at)]) } : {})
    }
    return [doc, unreadable] as const
  })

/** An advisory as written: its score a float (`7.5`, `10.0`). */
const advisoryOut = (doc: AdvisoriesDoc): PyJson.Out => ({
  ...doc,
  releases: doc.releases.map((e) =>
    "advisories" in e
      ? { ...e, advisories: e.advisories.map((a) => ({ ...a, score: a.score === null ? null : new PyJson.PyFloat(a.score) })) }
      : e
  )
} as unknown as PyJson.Out)

/**
 * OSV, fetching every advisory a querybatch names right away, side by side, in `scope`: the advisories a source
 * asks for in turn are then mostly a join. Each advisory is fetched once per run, across sources.
 */
const prefetching = (osv: OsvApi, leaf: Semaphore.Semaphore, scope: Scope.Scope): OsvApi => {
  const pending = new Map<string, Fiber.Fiber<unknown, OsvError>>()
  return {
    querybatch: (body) =>
      Effect.gen(function*() {
        const answer = yield* osv.querybatch(body)
        for (const result of items(get(answer, "results"))) {
          for (const v of items(get(result, "vulns"))) {
            const id = get(v, "id")
            if (typeof id === "string" && !pending.has(id)) {
              pending.set(id, yield* Effect.forkIn(Semaphore.withPermit(leaf, osv.vuln(id)), scope))
            }
          }
        }
        return answer
      }),
    vuln: (id) => {
      const fiber = pending.get(id)
      return fiber ? Fiber.join(fiber) : osv.vuln(id)
    }
  }
}

const message = (error: { readonly message: string }) => error.message

interface Part {
  readonly errors: Array<string>
  releases?: StatusDoc
  deliveries?: DeliveriesDoc
  advisories?: AdvisoriesDoc
}

/** Write one source's releases.json, deliveries.json and advisories.json. */
const checkSource = (source: Source, history: string, listing: Listing, osv: OsvApi, now: number) =>
  Effect.gen(function*() {
    const fs = yield* FileSystem.FileSystem
    const repo = source.repo
    const part: Part = { errors: [] }
    const first = yield* Effect.result(Effect.gen(function*() {
      const releases = yield* listing.pipe(Effect.flatMap((all) => py(() => all.filter((r) => !truthy(get(r, "draft"))))))
      const atTags = yield* storedAtTags(history, repo)
      const shared: Shared = new Map()
      const status = yield* releaseStatus(repo, releases, atTags, now, shared)
      return { releases, atTags, shared, status }
    }))
    if (Result.isFailure(first)) {
      part.errors.push(`${repo}: could not read releases: ${message(first.failure)}`) // the old releases.json stays
      return part
    }
    const { releases, atTags, shared, status } = first.success
    yield* writeJson(join(history, repo, "releases.json"), status as unknown as PyJson.Out, { mkdir: true })
    part.releases = status
    const delivered = yield* Effect.result(deliveriesStatus(history, repo, releases, atTags, status.branch, now, shared))
    if (Result.isFailure(delivered)) {
      part.errors.push(`${repo}: could not read its delivery history: ${message(delivered.failure)}`) // the old file stays
    } else {
      yield* writeJson(join(history, repo, "deliveries.json"), delivered.success as unknown as PyJson.Out)
      part.deliveries = delivered.success
    }
    const checked = yield* Effect.result(advisoriesStatus(repo, status, releases, atTags, osv, now))
    if (Result.isFailure(checked)) {
      part.errors.push(`${repo}: could not check advisories: ${message(checked.failure)}`)
      return part
    }
    const [doc, unreadable] = checked.success
    part.errors.push(...unreadable)
    const path = join(history, repo, "advisories.json")
    if (doc === null) {
      // No release of it carries an SBOM (any more): the page shows metrics.json's count.
      if (yield* fs.exists(path)) yield* fs.remove(path)
    } else {
      yield* writeJson(path, advisoryOut(doc))
      part.advisories = doc
    }
    return part
  })

const seconds = (millis: number) => millis / 1000

/** One collection into `history`. `now` (epoch milliseconds) stamps the derived files. */
export const collect = (sources: ReadonlyArray<Source>, history: string, now: number) =>
  Effect.scoped(Effect.gen(function*() {
    const fs = yield* FileSystem.FileSystem
    const schema = yield* SchemaCheck
    const osv = yield* Osv
    const report = emptyReport()
    const leaf = yield* Semaphore.make(IO_WORKERS)
    const listings = new Map<string, Listing>()
    for (const repo of new Set(sources.map((s) => s.repo))) listings.set(repo, yield* Effect.cached(allReleases(repo)))
    const listing = (repo: string) => listings.get(repo)!

    // Stage 1: fetch every source side by side, each timed, a failure kept as its result.
    const fetched = yield* Effect.forEach(sources, (source) =>
      Effect.result(source.kind === "release" ? fetchReleases(source, listing(source.repo), leaf) : fetchArtifact(source)).pipe(
        Effect.timed
      ), { concurrency: "unbounded" })
    const parsed: Array<{ readonly repo: string; readonly candidate: Candidate; readonly data: PyJson.PyValue | Error }> = []
    fetched.forEach(([, result], i) => {
      const repo = sources[i]!.repo
      if (Result.isFailure(result)) {
        report.errors.push(`${repo}: could not fetch: ${message(result.failure)}`)
        return
      }
      if (result.success.length === 0) report.empty.push(repo)
      for (const candidate of result.success) {
        try {
          parsed.push({ repo, candidate, data: PyJson.parse(candidate.content) })
        } catch (error) {
          parsed.push({ repo, candidate, data: new Error(`not JSON: ${(error as Error).message}`) })
        }
      }
    })

    // Stage 2: one schema check for every file, then the checks a schema cannot express, then storing.
    const [validating] = yield* Effect.timed(Effect.gen(function*() {
      const objects = parsed.filter((p) => p.data instanceof PyJson.PyObject)
      const verdicts = new Map(
        (yield* schema.check(objects.map((p) => p.data as PyJson.PyValue))).map((v, i) => [objects[i]!, v] as const)
      )
      for (const p of parsed) {
        if (p.data instanceof Error) {
          report.invalid.push(`${p.candidate.origin}: ${p.data.message}`)
          continue
        }
        const data = PyJson.toJs(p.data)
        const found = yield* py(() => problems(data, p.repo, verdicts.get(p)))
        if (found.length > 0) {
          report.invalid.push(`${p.candidate.origin}: ${found.join("; ")}`)
          continue
        }
        const label = yield* py(() => target(data))
        const path = join(history, label)
        if (yield* fs.exists(path)) {
          report.already.push(label)
          continue
        }
        yield* writeJson(path, p.data, { mkdir: true })
        report.stored.push(label)
      }
    }))
    // A source's metrics time: its own fetch, beside the others, and its share of the one schema check and storing.
    const share = seconds(Duration.toMillis(validating)) / Math.max(1, sources.length)
    sources.forEach((source, i) => {
      const timing = report.timings.get(source.repo) ?? report.timings.set(source.repo, {}).get(source.repo)!
      timing.metrics = round(seconds(Duration.toMillis(fetched[i]![0])) + share, 2)
    })
    yield* fs.makeDirectory(history, { recursive: true })
    yield* writeLatest(history)

    // Stage 3: repositories side by side, the sources of one repository in their order (a later one reads what an
    // earlier one wrote). OSV's advisories are prefetched once per run, across sources.
    const groups = new Map<string, Array<number>>()
    sources.forEach((s, i) => (groups.get(s.repo) ?? groups.set(s.repo, []).get(s.repo)!).push(i))
    const scope = yield* Effect.scope
    const sharedOsv = prefetching(osv, leaf, scope)
    const outcomes = yield* Effect.forEach([...groups.values()], (members) =>
      Effect.forEach(members, (i) =>
        checkSource(sources[i]!, history, listing(sources[i]!.repo), sharedOsv, now).pipe(
          Effect.timed,
          Effect.map(([took, part]) => [i, part, took] as const)
        )), { concurrency: "unbounded" })
    for (const [i, part, took] of outcomes.flat().sort((a, b) => a[0] - b[0])) {
      const repo = sources[i]!.repo
      report.timings.get(repo)!.status = round(seconds(Duration.toMillis(took)), 2)
      report.errors.push(...part.errors)
      if (part.releases) report.releases.set(repo, part.releases)
      if (part.deliveries) report.deliveries.set(repo, part.deliveries)
      if (part.advisories) report.advisories.set(repo, part.advisories)
    }
    return report
  }))

// --- the run's record and summary ------------------------------------------------------------------------------------

/** What run.json says about this collection: when it ran, how long it took, per source, and its Actions run. */
export const runRecord = (
  started: number,
  finished: number,
  timings: Report["timings"],
  env: Readonly<Record<string, string | undefined>>
): PyJson.Out => ({
  started: utcStamp(started),
  finished: utcStamp(finished),
  seconds: new PyJson.PyFloat(round((finished - started) / 1000, 2)),
  sources: [...timings].map(([repo, phases]) => ({
    repo,
    ...(phases.metrics === undefined ? {} : { metrics: new PyJson.PyFloat(phases.metrics) }),
    ...(phases.status === undefined ? {} : { status: new PyJson.PyFloat(phases.status) })
  })),
  ...(env["GITHUB_SERVER_URL"] && env["GITHUB_REPOSITORY"] && env["GITHUB_RUN_ID"]
    ? { url: `${env["GITHUB_SERVER_URL"]}/${env["GITHUB_REPOSITORY"]}/actions/runs/${env["GITHUB_RUN_ID"]}` }
    : {})
})

const plural = (n: number, one: string, many: string) => (n === 1 ? one : many)

/** The run's Markdown summary, line for line as `collect.py`'s. */
export const summary = (report: Report): string => {
  const lines = ["## Metrics collected", ""]
  const sections: ReadonlyArray<readonly [string, ReadonlyArray<string>]> = [
    ["Stored", report.stored],
    ["Invalid, not stored", report.invalid],
    ["Could not fetch", report.errors],
    ["Nothing published yet", report.empty],
    ["Already stored", report.already]
  ]
  for (const [title, list] of sections) {
    if (list.length > 0) lines.push(`**${title}** (${list.length})`, "", ...list.map((i) => `- ${i}`), "")
  }
  const nameOf = (repo: string) => repo.split("/")[1]!
  if (report.releases.size > 0) {
    lines.push("**Release status**", "")
    for (const [repo, status] of report.releases) {
      const name = nameOf(repo)
      if (status.releases.length === 0) lines.push(`- ${name}: no release`)
      for (const e of status.releases) {
        const label = e.artifact === undefined ? name : `${name} · ${e.artifact}`
        lines.push(`- ${label}: ${e.tag}, ${e.commits_since} ${plural(e.commits_since, "commit", "commits")} since (${e.counted})`)
      }
    }
    lines.push("")
  }
  if (report.advisories.size > 0) {
    lines.push("**Advisories** (OSV)", "")
    for (const [repo, doc] of report.advisories) {
      const name = nameOf(repo)
      for (const e of doc.releases) {
        const label = e.artifact === undefined ? name : `${name} · ${e.artifact}`
        if ("error" in e) {
          lines.push(`- ${label}: ${e.tag}: ${e.error}`)
          continue
        }
        const counts = [...SEVERITIES, "not_affected"].map((s) => `${e.counts[s]} ${s}`).join(", ")
        lines.push(`- ${label}: ${e.tag}, ${e.components} components: ${counts}`)
      }
      for (const m of doc.missing_sbom ?? []) lines.push(`- ${name}: ${m.tag} has no ${SBOM_ASSET}`)
    }
    lines.push("")
  }
  if (report.deliveries.size > 0) {
    lines.push("**Deliveries**", "")
    for (const [repo, doc] of report.deliveries) {
      const name = nameOf(repo)
      const counts = new Map<unknown, Array<number>>()
      for (const e of doc.releases) {
        const artifact = e["artifact"] ?? null
        const leads = e["lead_time_hours"]
        const list = counts.get(artifact) ?? counts.set(artifact, []).get(artifact)!
        list.push(Array.isArray(leads) ? leads.length : 0)
      }
      for (const [artifact, leads] of counts) {
        const label = truthy(artifact) ? `${name} · ${artifact as string}` : name
        const total = leads.reduce((a, b) => a + b, 0)
        lines.push(`- ${label}: ${leads.length} ${plural(leads.length, "release", "releases")}, lead times of ${total} commits`)
      }
    }
    lines.push("")
  }
  return lines.join("\n")
}

