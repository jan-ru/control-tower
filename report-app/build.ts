// `node build.ts generate` writes src/generated/: the schema's check compiled to code, since a Worker may not make code
// from text, and the repositories of sources.toml. Vitest runs it first too, through `setup`.
import { mkdir, readFile, writeFile } from "node:fs/promises"
import { fileURLToPath } from "node:url"
import { Ajv2020 } from "ajv/dist/2020.js"
import standaloneCode from "ajv/dist/standalone/index.js"
import addFormats from "ajv-formats"
import * as esbuild from "esbuild"
import { parse } from "smol-toml"
import { listed } from "./src/list.ts"

const HERE = fileURLToPath(new URL(".", import.meta.url))
const ROOT = new URL("../", import.meta.url)
const GENERATED = new URL("src/generated/", import.meta.url)
const NOTE = "// Written by build.ts; not in git.\n"

async function validator(): Promise<string> {
  const schema = JSON.parse(await readFile(new URL("schema/report.v1.schema.json", ROOT), "utf8"))
  const ajv = new Ajv2020({ code: { source: true, esm: true }, strict: false, allErrors: false })
  addFormats.default(ajv)
  const code = standaloneCode.default(ajv, ajv.compile(schema)) // still has require() calls to Ajv's own runtime
  const { outputFiles } = await esbuild.build({
    stdin: { contents: code, resolveDir: HERE, loader: "js" },
    bundle: true, format: "esm", platform: "neutral", mainFields: ["main"], write: false
  })
  return outputFiles[0]!.text
}

async function list(): Promise<string> {
  const repositories = listed(parse(await readFile(new URL("sources.toml", ROOT), "utf8")))
  return `import type { Listed } from "../list.ts"\n\n` +
    `export const LISTED: ReadonlyArray<Listed> = ${JSON.stringify(repositories, null, 2)}\n`
}

async function generate(): Promise<void> {
  await mkdir(GENERATED, { recursive: true })
  const files = {
    "validate.js": await validator(),
    "validate.d.ts": "export default function validate(document: unknown): boolean\n",
    "listed.ts": await list()
  }
  for (const [name, content] of Object.entries(files)) await writeFile(new URL(name, GENERATED), NOTE + content)
}

export const setup = generate

if (import.meta.main) {
  if (process.argv[2] !== "generate") throw new Error("usage: node build.ts generate")
  await generate()
}
