/**
 * Release status (docs/adr/0007-release-status.md) and delivery history (docs/adr/0010-delivery-performance.md):
 * `collect.py`'s `stored_at_tags`, `Lookups`, `release_status` and `deliveries_status`.
 */
import { Effect, FileSystem } from "effect"
import { globJson, join, py, readTree } from "./History.ts"
import * as PyJson from "./PyJson.ts"
import { get, instant, int, item, items, list, quote, round, sortedBy, sortedStrings, str, truthy, utcStamp } from "./Py.ts"
import { DataError, GitHub, type GitHubError } from "./Services.ts"

export const WHOLE_REPOSITORY = "_repository" // `_` is not allowed in an artifact name, so it cannot collide with one

/** `json.loads(api(endpoint))`. */
export const getJson = (endpoint: string, options?: { readonly download?: boolean }) =>
  Effect.gen(function*() {
    const gh = yield* GitHub
    const body = yield* gh.get(endpoint, options)
    return yield* py(() => PyJson.loads(body))
  })

/** For each tag: the (artifact, package names) of each stored file whose ref is that tag. */
export type AtTags = ReadonlyMap<string, ReadonlyArray<readonly [string | null, ReadonlyArray<string> | null]>>

export const storedAtTags = (history: string, repo: string) =>
  Effect.gen(function*() {
    const found = new Map<string, Map<string | null, readonly [number, ReadonlyArray<string> | null]>>()
    for (const parts of yield* globJson(join(history, repo), 2)) {
      const data = PyJson.toJs(yield* readTree(join(history, repo, ...parts)))
      yield* py(() => {
        const prefix = "refs/tags/"
        const ref = str(data, "ref")
        if (!ref.startsWith(prefix)) return
        const packages = list(get(data, "packages") ?? []).map((p) => item(p, "name") as string)
        const names = packages.length > 0 ? packages : null
        const measured = instant(str(data, "measured_at"))
        const tag = ref.slice(prefix.length)
        const byArtifact = found.get(tag) ?? found.set(tag, new Map()).get(tag)!
        const artifact = (get(data, "artifact") ?? null) as string | null
        const known = byArtifact.get(artifact)
        if (known === undefined || measured > known[0]) byArtifact.set(artifact, [measured, names])
      })
    }
    const atTags: AtTags = new Map(
      [...found].map(([tag, byArtifact]) => [tag, [...byArtifact].map(([artifact, [, names]]) => [artifact, names] as const)])
    )
    return atTags
  })

/** Which package names are paths on the branch, and which files a commit touches: each asked once per source. */
export interface Lookups {
  readonly isPath: (name: string) => Effect.Effect<boolean, GitHubError | DataError, GitHub>
  readonly touches: (commit: string, names: ReadonlyArray<string>) => Effect.Effect<boolean, GitHubError | DataError, GitHub>
}

export const makeLookups = (repo: string, branch: string): Lookups => {
  const exists = new Map<string, boolean>()
  const touched = new Map<string, ReadonlyArray<string>>()
  const isPath = (name: string) =>
    Effect.gen(function*() {
      const known = exists.get(name)
      if (known !== undefined) return known
      const gh = yield* GitHub
      const found = yield* gh.get(`repos/${repo}/contents/${quote(name, "/")}?ref=${quote(branch, "")}`).pipe(
        Effect.as(true),
        Effect.catchIf((error) => error.notFound, () => Effect.succeed(false))
      )
      exists.set(name, found)
      return found
    })
  const filesOf = (commit: string) =>
    Effect.gen(function*() {
      const known = touched.get(commit)
      if (known !== undefined) return known
      const data = yield* getJson(`repos/${repo}/commits/${commit}`)
      const files = yield* py(() => list(get(data, "files") ?? []).map((f) => item(f, "filename") as string))
      touched.set(commit, files)
      return files
    })
  return {
    isPath,
    touches: (commit, names) =>
      filesOf(commit).pipe(Effect.map((files) => files.some((f) => names.some((n) => f === n || f.startsWith(n + "/")))))
  }
}

export type Shared = Map<string, Lookups>
const lookupsFor = (shared: Shared, repo: string, branch: string): Lookups =>
  shared.get(branch) ?? shared.set(branch, makeLookups(repo, branch)).get(branch)!

const compareSpec = (base: string, head: string) => `${quote(base, "")}...${quote(head, "")}`

/** (ahead_by, the SHAs of the commits after the tag). The SHAs are paged only when `listing`. */
const unreleasedCommits = (repo: string, tag: string, branch: string, listing: boolean) =>
  Effect.gen(function*() {
    const shas: Array<string> = []
    for (let page = 1; ; page++) {
      const compared = yield* getJson(`repos/${repo}/compare/${compareSpec(tag, branch)}?per_page=100&page=${page}`)
      const [ahead, listed] = yield* py(() =>
        [int(compared, "ahead_by"), items(get(compared, "commits") ?? []).map((c) => item(c, "sha") as string)] as const
      )
      shas.push(...listed)
      if (!listing || listed.length === 0 || shas.length >= ahead) return [ahead, shas] as const
    }
  })

export interface StatusEntry {
  readonly artifact?: string
  readonly tag: string
  readonly published_at: string
  readonly url: string
  commits_since: number
  counted: "repository" | "paths"
  unmatched?: ReadonlyArray<string>
}

export interface StatusDoc {
  readonly repo: string
  readonly branch: string
  readonly checked_at: string
  readonly releases: ReadonlyArray<StatusEntry>
  readonly missing_metrics?: ReadonlyArray<{ readonly tag: string; readonly published_at: string; readonly url: string }>
}

/** releases.json: the newest release per artifact and the commits on the default branch since it. */
export const releaseStatus = (
  repo: string,
  releases: ReadonlyArray<unknown>,
  atTags: AtTags,
  now: number,
  shared: Shared
) =>
  Effect.gen(function*() {
    const branch = yield* getJson(`repos/${repo}`).pipe(Effect.flatMap((d) => py(() => str(d, "default_branch"))))
    const { newest, withoutMetrics } = yield* py(() => {
      const newest = new Map<string, readonly [unknown, ReadonlyArray<string> | null]>()
      // From the first release that carried a metrics.json onwards, every release must carry one. Before it there is
      // no artifact to attribute a release to, and the newest release is the repository's single entry.
      const stamped = releases.filter((r) => truthy(atTags.get(str(r, "tag_name")))).map((r) => instant(str(r, "published_at")))
      const splitAt = stamped.length > 0 ? Math.min(...stamped) : undefined
      const withoutMetrics: Array<{ tag: string; published_at: string; url: string }> = []
      for (const release of releases) {
        const found = atTags.get(str(release, "tag_name"))
        if (!truthy(found) && splitAt !== undefined) {
          if (instant(str(release, "published_at")) >= splitAt) {
            withoutMetrics.push({ tag: str(release, "tag_name"), published_at: str(release, "published_at"), url: str(release, "html_url") })
          }
          continue // older than the split: pre-metrics history
        }
        for (const [artifact, names] of truthy(found) ? found! : [[null, null] as const]) {
          const key = artifact || WHOLE_REPOSITORY
          const known = newest.get(key)
          if (known === undefined || instant(str(release, "published_at")) > instant(str(known[0], "published_at"))) {
            newest.set(key, [release, artifact ? names : null]) // a repository-level status counts every commit
          }
        }
      }
      return { newest, withoutMetrics }
    })

    const compared = new Map<string, readonly [number, ReadonlyArray<string>, boolean]>()
    const lookups = lookupsFor(shared, repo, branch)
    const entries: Array<StatusEntry> = []
    for (const [key, [release, names]] of sortedBy(newest, ([k]) => [k !== WHOLE_REPOSITORY, k])) {
      const [tag, published_at, url] = yield* py(() =>
        [str(release, "tag_name"), str(release, "published_at"), str(release, "html_url")] as const
      )
      const known = compared.get(tag)
      if (known === undefined || (names && !known[2])) {
        const [ahead, shas] = yield* unreleasedCommits(repo, tag, branch, names !== null)
        compared.set(tag, [ahead, shas, names !== null])
      }
      const [ahead, shas] = compared.get(tag)!
      const entry: StatusEntry = {
        ...(key === WHOLE_REPOSITORY ? {} : { artifact: key }),
        tag,
        published_at,
        url,
        commits_since: ahead,
        counted: "repository"
      }
      const missing: Array<string> = []
      for (const n of names ?? []) if (!(yield* lookups.isPath(n))) missing.push(n)
      if (missing.length > 0) entry.unmatched = sortedStrings(missing)
      else if (names && shas.length === ahead) { // fewer SHAs than ahead_by would undercount: keep the repository count
        let count = 0
        for (const c of shas) if (yield* lookups.touches(c, names)) count++
        entry.counted = "paths"
        entry.commits_since = count
      }
      entries.push(entry)
    }
    const status: StatusDoc = {
      repo,
      branch,
      checked_at: utcStamp(now),
      releases: entries,
      ...(withoutMetrics.length > 0
        ? { missing_metrics: sortedBy(withoutMetrics, (m) => [-instant(m.published_at)]) }
        : {})
    }
    return status
  })

/** (ahead_by, the (SHA, committer date) of each commit in `head` and not in `base`), page by page. */
const releasedCommits = (repo: string, base: string, head: string) =>
  Effect.gen(function*() {
    const found: Array<readonly [string, string]> = []
    for (let page = 1; ; page++) {
      const compared = yield* getJson(`repos/${repo}/compare/${compareSpec(base, head)}?per_page=100&page=${page}`)
      const [ahead, listed] = yield* py(() =>
        [
          int(compared, "ahead_by"),
          items(get(compared, "commits") ?? []).map((c) => [str(c, "sha"), str(item(item(c, "commit"), "committer"), "date")] as const)
        ] as const
      )
      found.push(...listed)
      if (listed.length === 0 || found.length >= ahead) return [ahead, found] as const
    }
  })

const DELIVERED = ["previous", "commits", "counted", "lead_time_hours"] as const

export interface DeliveriesDoc {
  readonly repo: string
  readonly checked_at: string
  readonly releases: ReadonlyArray<{ readonly [key: string]: PyJson.Out }>
}

/**
 * deliveries.json: one entry per release attributed to an artifact, oldest first per artifact. An entry with an
 * earlier release of its artifact carries the commits between the two and each commit's lead time; one already
 * stored with the same previous release is reused (its values written as they were stored).
 */
export const deliveriesStatus = (
  history: string,
  repo: string,
  releases: ReadonlyArray<unknown>,
  atTags: AtTags,
  branch: string,
  now: number,
  shared: Shared
) =>
  Effect.gen(function*() {
    const fs = yield* FileSystem.FileSystem
    const path = join(history, repo, "deliveries.json")
    const stored: ReadonlyArray<PyJson.PyValue> = (yield* fs.exists(path).pipe(Effect.orElseSucceed(() => false)))
      ? yield* readTree(path).pipe(Effect.flatMap((tree) =>
        py(() => {
          const listed = tree instanceof PyJson.PyObject ? tree.get("releases") : undefined
          if (listed === undefined) throw new Error("'releases'")
          return Array.isArray(listed) ? listed : []
        })
      ))
      : []
    const known = new Map<string, PyJson.PyObject>()
    yield* py(() => {
      for (const e of stored) {
        if (!(e instanceof PyJson.PyObject)) continue
        known.set(JSON.stringify([PyJson.toJs(e.get("artifact") ?? null), str(PyJson.toJs(e), "tag")]), e)
      }
    })
    const byArtifact = new Map<string | null, Array<readonly [unknown, ReadonlyArray<string> | null]>>()
    yield* py(() => {
      for (const release of releases) {
        for (const [artifact, names] of atTags.get(str(release, "tag_name")) ?? []) {
          const list = byArtifact.get(artifact) ?? byArtifact.set(artifact, []).get(artifact)!
          list.push([release, artifact ? names : null])
        }
      }
    })
    const lookups = lookupsFor(shared, repo, branch)
    const entries: Array<{ readonly [key: string]: PyJson.Out }> = []
    for (const artifact of sortedBy(byArtifact.keys(), (a) => [a !== null, a ?? ""])) {
      const ordered = yield* py(() => sortedBy(byArtifact.get(artifact)!, ([r]) => [instant(str(r, "published_at"))]))
      for (const [i, [release, names]] of ordered.entries()) {
        const tag = str(release, "tag_name")
        const entry = { ...(artifact ? { artifact } : {}), tag, published_at: str(release, "published_at") }
        if (i === 0) { // an artifact's first counted release has nothing to compare with
          entries.push(entry)
          continue
        }
        const previous = str(ordered[i - 1]![0], "tag_name")
        const reused = known.get(JSON.stringify([artifact, tag]))
        if (reused && PyJson.toJs(reused.get("previous") ?? null) === previous && DELIVERED.every((k) => reused.has(k))) {
          entries.push({ ...entry, ...Object.fromEntries(DELIVERED.map((k) => [k, reused.get(k)!])) })
          continue
        }
        let [ahead, commits] = yield* releasedCommits(repo, previous, tag)
        let counted: "repository" | "paths" = "repository"
        let count = ahead
        // As ADR-0007: only the commits in the artifact's packages, unless a name is no path or the list fell short.
        if (names && commits.length === ahead && (yield* allPaths(lookups, names))) {
          const kept: Array<readonly [string, string]> = []
          for (const c of commits) if (yield* lookups.touches(c[0], names)) kept.push(c)
          commits = kept
          counted = "paths"
          count = kept.length
        }
        const published = yield* py(() => instant(str(release, "published_at")))
        const leads = yield* py(() =>
          commits.map(([, date]) => new PyJson.PyFloat(round((published - instant(date)) / 1_000_000 / 3600, 1)))
        )
        entries.push({ ...entry, previous, commits: count, counted, lead_time_hours: leads })
      }
    }
    const doc: DeliveriesDoc = { repo, checked_at: utcStamp(now), releases: entries }
    return doc
  })

/** `all(lookups.is_path(n) for n in names)`: stops at the first name that is no path, as Python's `all` does. */
const allPaths = (lookups: Lookups, names: ReadonlyArray<string>) =>
  Effect.gen(function*() {
    for (const n of names) if (!(yield* lookups.isPath(n))) return false
    return true
  })
