import { NodeServices } from "@effect/platform-node"
import { Effect, Layer } from "effect"
import { mkdtempSync } from "node:fs"
import { tmpdir } from "node:os"
import { join } from "node:path"
import { describe, expect, it } from "vitest"
import { collect, IO_WORKERS, type Source } from "../src/Collect.ts"
import { GitHub, GitHubError, Osv, SchemaCheck } from "../src/Services.ts"

const REPO = "jan-ru/x"
const json = (v: unknown) => new TextEncoder().encode(JSON.stringify(v))
const sha = (n: number) => n.toString(16).padStart(40, "0")

/** A fake GitHub of one repository whose newest `n` releases each carry metrics.json and an SBOM, and a log of calls. */
const fakeGitHub = (n: number) => {
  const calls: Array<string> = []
  let inFlight = 0
  let most = 0
  const releases = Array.from({ length: n }, (_, i) => ({
    tag_name: `v${i}`, published_at: `2026-11-${String(10 + i).padStart(2, "0")}T00:00:00Z`, html_url: `https://x/v${i}`,
    draft: false, assets: [
      { id: 1000 + i, name: "metrics.json", browser_download_url: `https://x/${i}` },
      { id: 2000 + i, name: "sbom.cdx.json", browser_download_url: `https://x/s${i}` }
    ]
  })).reverse()
  const answer = (endpoint: string): unknown => {
    if (endpoint === `repos/${REPO}`) return { default_branch: "main" }
    if (endpoint.startsWith(`repos/${REPO}/releases?`)) return endpoint.endsWith("page=1") ? releases : []
    if (endpoint.startsWith(`repos/${REPO}/compare/`)) return { ahead_by: 0, commits: [] }
    const asset = /releases\/assets\/(\d+)$/.exec(endpoint)
    if (asset && Number(asset[1]) >= 2000) {
      return { bomFormat: "CycloneDX", components: [{ purl: "pkg:npm/a@1.0.0" }] }
    }
    if (asset) {
      const i = Number(asset[1]) - 1000
      return {
        schema_version: 1, repo: REPO, ref: `refs/tags/v${i}`, commit: sha(i + 1),
        measured_at: "2026-11-20T00:00:00Z"
      }
    }
    return undefined
  }
  const layer = Layer.succeed(GitHub, {
    get: (endpoint) =>
      Effect.gen(function*() {
        calls.push(endpoint)
        inFlight++
        most = Math.max(most, inFlight)
        yield* Effect.sleep("2 millis")
        inFlight--
        const found = answer(endpoint)
        return found === undefined ? yield* GitHubError.of(endpoint, "gh: Not Found (HTTP 404)") : json(found)
      })
  })
  return { layer, calls, most: () => most }
}

const fakeOsv = () => {
  const fetched: Array<string> = []
  const layer = Layer.succeed(Osv, {
    querybatch: (body) =>
      Effect.succeed({ results: (body as { queries: Array<unknown> }).queries.map(() => ({ vulns: [{ id: "GHSA-1" }] })) }),
    vuln: (id) => Effect.sync(() => (fetched.push(id), { id, published: "2026-11-01T00:00:00Z" }))
  })
  return { layer, fetched }
}

const passes = Layer.succeed(SchemaCheck, { check: (datas) => Effect.succeed(datas.map(() => undefined)) })

const run = (sources: ReadonlyArray<Source>, gh: Layer.Layer<GitHub>, osv: Layer.Layer<Osv>) => {
  const history = mkdtempSync(join(tmpdir(), "collector-effect-"))
  return Effect.runPromise(
    collect(sources, history, Date.parse("2026-11-20T12:00:00Z")).pipe(
      Effect.provide(Layer.mergeAll(gh, osv, passes, NodeServices.layer))
    )
  )
}

describe("collect", () => {
  it("lists a repository's releases once, for the metrics and the release status, however many sources name it", async () => {
    const gh = fakeGitHub(3)
    const osv = fakeOsv()
    const source: Source = { repo: REPO, kind: "release", releases: 10 }
    const report = await run([source, source], gh.layer, osv.layer)
    expect(gh.calls.filter((c) => c.includes("/releases?"))).toHaveLength(1)
    expect(report.stored).toHaveLength(3)
    expect(report.errors).toEqual([])
  })

  it("downloads at most IO_WORKERS (16) assets at a time", async () => {
    const gh = fakeGitHub(40)
    const report = await run([{ repo: REPO, kind: "release", releases: 40 }], gh.layer, fakeOsv().layer)
    expect(report.stored).toHaveLength(40)
    expect(gh.most()).toBeLessThanOrEqual(IO_WORKERS)
    expect(gh.most()).toBeGreaterThan(1)
  })

  it("fetches each advisory once per run, across the sources that name it", async () => {
    const osv = fakeOsv()
    const report = await run(
      [{ repo: REPO, kind: "release", releases: 2 }, { repo: REPO, kind: "release", releases: 2 }],
      fakeGitHub(2).layer,
      osv.layer
    )
    expect(report.advisories.get(REPO)?.releases).toHaveLength(1)
    expect(osv.fetched).toEqual(["GHSA-1"])
  })
})
