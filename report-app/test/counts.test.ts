import { readFileSync } from "node:fs"
import { describe, expect, it } from "vitest"

import { counter } from "../src/cloudflare/counts.ts"
import { OTHER, SITES } from "../src/sites.ts"

const TOKEN = "made-up-token"
const DAY = "2027-01-31"

const answer = (rows: unknown) => ({ data: { viewer: { scope: [{ rows }] } } })
const row = (name: string, count: unknown, visits: unknown = 1) => ({ count, sum: { visits }, dimensions: { name } })
const script = (name: string, requests: unknown) => ({ sum: { requests }, dimensions: { name } })

/** A counter on a stand-in that gives this answer, and the requests it was asked. */
const asking = (body: unknown, status = 200) => {
  const asked: Array<{ url: string; init: RequestInit }> = []
  const read = counter({
    token: TOKEN, account: "made-up-account", zone: "made-up-zone",
    sites: ["example.com", "www.example.com"],
    fetch: async (url, init) => {
      asked.push({ url, init })
      return new Response(typeof body === "string" ? body : JSON.stringify(body), { status })
    }
  })
  return { read, asked }
}

describe("the counts of Cloudflare", () => {
  it("gives a count per site, with its visits, and sums two rows of one name", async () => {
    const { read } = asking(answer([row("example.com", 5, 2), row("www.example.com", 3), row("example.com", 4, 1)]))
    expect(await read("site", DAY)).toEqual([
      { day: DAY, name: "example.com", requests: 9, visits: 3 },
      { day: DAY, name: "www.example.com", requests: 3, visits: 1 }
    ])
  })

  it("counts a site's ports with the site, and every address that is not a site in one row", async () => {
    const { read } = asking(answer([
      row("example.com", 5, 2), row("example.com:8443", 3), row("EXAMPLE.com:443", 1, 0),
      row("made.up.example.com", 4), row("www.example.com.example.org", 2), row("", 1)
    ]))
    expect(await read("site", DAY)).toEqual([
      { day: DAY, name: "example.com", requests: 9, visits: 3 },
      { day: DAY, name: OTHER, requests: 7, visits: 3 }
    ])
  })

  it("keeps the name of every Worker, also of one that is no site", async () => {
    const { read } = asking(answer([script("made-up-b:1", 2)]))
    expect((await read("worker", DAY)).map(({ name }) => name)).toEqual(["made-up-b:1"])
  })

  it("lists every address under jrmuller.nl that the front door links to", () => {
    const html = readFileSync(new URL("../../front-door/index.html", import.meta.url), "utf8")
    const linked = [...html.matchAll(/href="https:\/\/([^/"]*jrmuller\.nl)\//g)].map(([, host]) => host!)
    expect(linked.length).toBeGreaterThan(3)
    expect(linked.filter((host) => !SITES.includes(host))).toEqual([])
  })

  it("gives a count per Worker, without visits", async () => {
    const { read } = asking(answer([script("made-up-a", 7), script("made-up-a", 2)]))
    expect(await read("worker", DAY)).toEqual([{ day: DAY, name: "made-up-a", requests: 9, visits: null }])
  })

  it("asks by POST, with the token only in the header and the zone or account in the variables", async () => {
    for (const [kind, id] of [["site", "made-up-zone"], ["worker", "made-up-account"]] as const) {
      const { read, asked } = asking(answer([]))
      await read(kind, DAY)
      const [{ url, init }] = asked as [{ url: string; init: RequestInit }]
      expect(url).toBe("https://api.cloudflare.com/client/v4/graphql")
      expect(init.method).toBe("POST")
      expect(new Headers(init.headers).get("authorization")).toBe(`Bearer ${TOKEN}`)
      expect(url + String(init.body)).not.toContain(TOKEN)
      expect(JSON.parse(String(init.body)).variables)
        .toEqual({ id, from: "2027-01-31T00:00:00Z", to: "2027-02-01T00:00:00Z" })
    }
  })

  it("gives nothing when there was no traffic", async () => {
    expect(await asking(answer([])).read("site", DAY)).toEqual([])
  })

  const good = [row("example.com", 1)]
  const full = Array.from({ length: 1_000 }, (_, n) => row(`${n}.example.com`, 1))
  const refused: ReadonlyArray<[string, unknown, number, string]> = [
    ["HTTP 403", answer(good), 403, "counts: refused"],
    ["errors", { ...answer(good), errors: [{ message: "secret-of-the-answer" }] }, 200, "counts: errors"],
    ["no zone", { data: { viewer: { scope: [] } } }, 200, "counts: no answer"],
    ["no data", { data: null }, 200, "counts: no answer"],
    ["nothing", null, 200, "counts: no answer"],
    ["a negative count", answer([row("example.com", -1)]), 200, "counts: not a count"],
    ["a count as text", answer([row("example.com", "1")]), 200, "counts: not a count"],
    ["no count", answer([row("example.com", undefined)]), 200, "counts: not a count"],
    ["no visits", answer([row("example.com", 1, null)]), 200, "counts: not a count"],
    ["no name", answer([{ count: 1, sum: { visits: 1 } }]), 200, "counts: no name"],
    ["a full page", answer(full), 200, "counts: too many"],
    ["not JSON", "secret-of-the-answer", 200, "counts: not JSON"]
  ]
  it("refuses a site answer that does not say how much traffic there was, with fixed words", async () => {
    for (const [name, body, status, message] of refused) {
      const error = await asking(body, status).read("site", DAY).then(() => undefined, (error: Error) => error)
      expect(error?.message, name).toBe(message)
      expect(error?.cause, name).toBeUndefined()
    }
  })

  it("refuses a Worker answer without an account or without a number", async () => {
    await expect(asking({ data: { viewer: { scope: [] } } }).read("worker", DAY)).rejects.toThrow("counts: no answer")
    await expect(asking(answer([script("made-up-a", undefined)])).read("worker", DAY))
      .rejects.toThrow("counts: not a count")
  })
})
