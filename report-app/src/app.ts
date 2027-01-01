// The app that shows the reports. It only reads, and only for who is logged in. What a request holds is in no log line.
import type { Database } from "./database.ts"
import type { Html } from "./html.ts"
import type { Listed } from "./list.ts"
import { overview } from "./model.ts"
import { message } from "./pages/layout.ts"
import { overviewPage } from "./pages/overview.ts"
import { repositoryPage } from "./pages/repository.ts"
import { SHOWN, trafficPage } from "./pages/traffic.ts"
import { latest } from "./store.ts"
import { contentPolicy } from "./style.ts"
import { reads, recent } from "./traffic-store.ts"
import { dayOf, LIMIT } from "./traffic.ts"

const STATUS = {
  "overview": 200,
  "repository": 200,
  "traffic": 200,
  "login": 403,
  "not-found": 404,
  "method": 405,
  "error": 500
} as const

/** The one word a log line holds. */
type Word = keyof typeof STATUS

interface App {
  readonly db: Database
  readonly listed: ReadonlyArray<Listed>
  /** Whether the request comes from a reader. */
  readonly allowed: (request: Request) => Promise<boolean>
  /** The time in milliseconds. */
  readonly now: () => number
  readonly log: (line: string) => void
}

const respond = async (word: Word, body: Html | string, method: string): Promise<Response> =>
  new Response(method === "HEAD" ? null : typeof body === "string" ? body : body.text, {
    status: STATUS[word],
    headers: {
      "content-type": `text/${typeof body === "string" ? "plain" : "html"}; charset=utf-8`,
      "content-security-policy": await contentPolicy(),
      "cache-control": "no-store",
      "x-content-type-options": "nosniff",
      "referrer-policy": "no-referrer",
      "strict-transport-security": "max-age=31536000",
      "cross-origin-opener-policy": "same-origin",
      ...(word === "method" ? { allow: "GET, HEAD" } : {})
    }
  })

export const show = async (request: Request, { db, listed, allowed, now, log }: App): Promise<Response> => {
  const at = now()
  const known = async (repositories: ReadonlyArray<Listed>) =>
    overview(repositories, await latest(db, repositories.map(({ id }) => id)), at)
  const outcome = async (): Promise<[Word, Html | string]> => {
    if (!await allowed(request)) return ["login", "login\n"]
    if (request.method !== "GET" && request.method !== "HEAD") {
      return ["method", message("Only for reading", "This app only shows pages.")]
    }
    const { pathname } = new URL(request.url)
    if (pathname === "/") return ["overview", overviewPage(await known(listed), at)]
    if (pathname === "/traffic") {
      const rows = await recent(db, dayOf(at - (SHOWN - 1) * 86_400_000))
      return ["traffic", trafficPage(rows, await reads(db), LIMIT, at)]
    }
    // The path as it was sent: a listed name needs no encoding, so an encoded path is not one.
    const repository = listed.find(({ repo }) => pathname === `/${repo}`)
    if (repository === undefined) return ["not-found", message("Page not found", "There is no page at this address.")]
    return ["repository", repositoryPage((await known([repository])).rows[0]!, at)]
  }
  let word: Word, body: Html | string
  try {
    [word, body] = await outcome()
  } catch {
    // Never the error's text: it may hold a value of the request or of a report.
    [word, body] = ["error", message("Something went wrong", "The page could not be made. Try again later.")]
  }
  log(JSON.stringify({ at: new Date(at).toISOString(), status: STATUS[word], word }))
  return respond(word, body, request.method)
}
