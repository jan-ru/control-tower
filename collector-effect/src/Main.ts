/**
 * The collector's run, as `collect.py`'s `main()`: read sources.toml, collect into HISTORY, write run.json, print the
 * summary (and append it to `$GITHUB_STEP_SUMMARY`). Exit 1 when a file was invalid or a source failed, 2 when
 * sources.toml names an unknown kind. The services come from the caller: `bin.ts` gives the live ones, the parity
 * harness recorded ones.
 */
import { Clock, Console, Effect, FileSystem } from "effect"
import { parse as parseToml } from "smol-toml"
import { collect, failed, KINDS, runRecord, type Source, summary } from "./Collect.ts"
import { join, writeJson } from "./History.ts"
import { repr } from "./Py.ts"

export const RUN_FILE = "run.json" // when the last collection ran and how long it took, per source; report.py reads it

export interface Options {
  /** The repository root: sources.toml is read from it. */
  readonly root: string
  /** Where the history is, absolute. */
  readonly history: string
  /** The instant the derived files are stamped with (epoch milliseconds); the clock's when absent. */
  readonly now?: number
  readonly env: Readonly<Record<string, string | undefined>>
}

export const main = (options: Options) =>
  Effect.gen(function*() {
    const fs = yield* FileSystem.FileSystem
    const toml = parseToml(yield* fs.readFileString(join(options.root, "sources.toml"))) as { readonly source?: ReadonlyArray<Source> }
    const sources = toml.source ?? []
    for (const source of sources) {
      if (!(KINDS as ReadonlyArray<string>).includes(source.kind)) {
        yield* Console.error(`sources.toml: ${source.repo}: unknown kind ${repr(source.kind)}`)
        return 2
      }
    }
    const runFile = join(options.history, RUN_FILE)
    // A run that crashes must not leave the last run's timing behind.
    if (yield* fs.exists(runFile)) yield* fs.remove(runFile)
    const started = yield* Clock.currentTimeMillis
    const report = yield* collect(sources, options.history, options.now ?? started)
    const finished = yield* Clock.currentTimeMillis
    yield* writeJson(runFile, runRecord(started, finished, report.timings, options.env))
    const text = summary(report)
    yield* Console.log(text)
    const stepSummary = options.env["GITHUB_STEP_SUMMARY"]
    if (stepSummary) yield* fs.writeFileString(stepSummary, text + "\n", { flag: "a" })
    return failed(report) ? 1 : 0
  })
