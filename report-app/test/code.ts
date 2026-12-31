// What neither the generated schema check nor a built Worker may hold: code made from text, or another module.

// Ajv's runtime helpers name their own module in a `code` string: text that is kept, not a call.
const KEPT = /\.code = 'require\("ajv\/dist\/runtime\/[\w-]+"\)\.default'/g

const BANNED: ReadonlyArray<readonly [name: string, pattern: RegExp]> = [
  ["eval", /\beval\s*\(/],
  ["Function", /\bFunction\s*\(/], // with or without `new`; `function (` is lower case
  // Also esbuild's `__require`, its stand-in for a require it could not resolve; not the function it declares.
  ["require", /(?<!function __)require\s*\(/],
  ["import", /\bimport\s*[({"'*]|\bimport\s+[\w$]/],
  ["export from", /\bexport\s*(?:\*(?:\s*as\s+[\w$]+)?|\{[^}]*\})\s*from\b/],
  ["node:", /["'`]node:/]
]

/** The names of what `code` holds and may not. */
export function forbidden(code: string): string[] {
  const calls = code.replace(KEPT, "")
  return BANNED.filter(([, pattern]) => pattern.test(calls)).map(([name]) => name)
}
