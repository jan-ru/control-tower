/**
 * The history directory: reading stored files as `collect.py` globs and sorts them, and writing JSON as it does
 * (`json.dumps(value, indent=2) + "\n"`).
 */
import { Effect, FileSystem } from "effect"
import { DataError } from "./Services.ts"
import * as PyJson from "./PyJson.ts"
import { compareStrings } from "./Py.ts"

/** Turns whatever a pure step throws into the error Python's `except Exception` would see, with its message. */
export const py = <A>(f: () => A): Effect.Effect<A, DataError> =>
  Effect.try({ try: f, catch: (error) => new DataError({ message: error instanceof Error ? error.message : String(error) }) })

export const join = (...parts: ReadonlyArray<string>): string => parts.join("/").replace(/\/+/g, "/")

/**
 * `sorted(root.glob("*\/…\/*.json"))` with `depth` parts: every directory at each level (hidden ones too, as
 * pathlib's glob), files ending in `.json` at the last, sorted part by part as `PurePath` compares. Each as the
 * parts below `root`.
 */
export const globJson = (root: string, depth: number) =>
  Effect.gen(function*() {
    const fs = yield* FileSystem.FileSystem
    let found: Array<Array<string>> = [[]]
    for (let level = 0; level < depth; level++) {
      const last = level === depth - 1
      const next: Array<Array<string>> = []
      for (const parts of found) {
        const dir = join(root, ...parts)
        const isDir = yield* fs.stat(dir).pipe(Effect.map((s) => s.type === "Directory"), Effect.orElseSucceed(() => false))
        if (!isDir) continue
        for (const name of yield* fs.readDirectory(dir)) {
          if (last) {
            if (name.endsWith(".json")) next.push([...parts, name])
          } else next.push([...parts, name])
        }
      }
      found = next
    }
    return found.sort((a, b) => {
      for (let i = 0; i < Math.min(a.length, b.length); i++) {
        const c = compareStrings(a[i]!, b[i]!)
        if (c !== 0) return c
      }
      return a.length - b.length
    })
  })

/** A stored JSON file as a tree (Python's view of it), failing as `json.loads` would. */
export const readTree = (path: string) =>
  Effect.gen(function*() {
    const fs = yield* FileSystem.FileSystem
    const bytes = yield* fs.readFile(path).pipe(Effect.mapError((e) => new DataError({ message: e.message })))
    return yield* py(() => PyJson.parse(bytes))
  })

/** `path.write_text(json.dumps(value, indent=2) + "\n")`, creating the parent directories first when asked. */
export const writeJson = (path: string, value: PyJson.Out, options: { readonly mkdir?: boolean } = {}) =>
  Effect.gen(function*() {
    const fs = yield* FileSystem.FileSystem
    if (options.mkdir) yield* fs.makeDirectory(path.slice(0, path.lastIndexOf("/")), { recursive: true })
    yield* fs.writeFileString(path, PyJson.dumps(value, { indent: 2 }) + "\n")
  })
