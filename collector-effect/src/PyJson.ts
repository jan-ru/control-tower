/**
 * JSON read and written as Python's `json` module does, so this collector writes byte for byte what
 * `scripts/collect.py` writes.
 *
 * `JSON.parse` and `JSON.stringify` differ from Python in four ways that show in the files: an integer
 * and a float are one `number` (Python writes `24.0` and `1e-05`, JavaScript `24` and `0.00001`),
 * object keys that look like integers move to the front, non-ASCII text is not escaped, and the error
 * messages differ (an unreadable SBOM's message is stored in `advisories.json`). So `parse` builds a
 * tree that keeps what Python keeps (`PyInt`, `PyFloat`, `PyObject` in insertion order, the last value
 * of a repeated key in its first place) and fails with CPython's messages, and `dumps` writes Python's
 * layout. `toJs` turns a tree into plain values for the logic; anything copied unchanged into a file
 * (a stored measurement, a reused delivery) is written from the tree.
 */

/** A JSON integer: Python's `int`, unbounded. */
export class PyInt {
  readonly value: bigint
  constructor(value: bigint) {
    this.value = value
  }
}

/** A JSON number with a fraction or exponent, or a computed float that must be written as one (`24.0`). */
export class PyFloat {
  readonly value: number
  constructor(value: number) {
    this.value = value
  }
}

/** A JSON object as Python's `dict`: insertion order, a repeated key keeps its first place and its last value. */
export class PyObject {
  readonly entries: Map<string, PyValue>
  constructor(entries: Map<string, PyValue>) {
    this.entries = entries
  }
  get(key: string): PyValue | undefined {
    return this.entries.get(key)
  }
  has(key: string): boolean {
    return this.entries.has(key)
  }
}

export type PyValue = null | boolean | string | PyInt | PyFloat | PyObject | ReadonlyArray<PyValue>

/** A value `dumps` writes: a tree, or plain values (a `number` must be an integer; wrap a float in `PyFloat`). */
export type Out =
  | PyValue
  | number
  | bigint
  | undefined
  | ReadonlyArray<Out>
  | { readonly [key: string]: Out }

/** Python's `json.JSONDecodeError`: its message carries the line, column and character offset. */
export class JsonDecodeError extends Error {
  constructor(msg: string, doc: string, pos: number) {
    const chars = codePoints(doc, pos)
    const before = doc.slice(0, pos)
    const line = before.split("\n").length
    const lastNewline = before.lastIndexOf("\n")
    const column = lastNewline < 0 ? chars + 1 : chars - codePoints(doc, lastNewline)
    super(`${msg}: line ${line} column ${column} (char ${chars})`)
  }
}

/** Python's `UnicodeDecodeError` for undecodable bytes: a `ValueError`, as the JSON errors are. */
export class UnicodeError extends Error {}

// Python counts characters (code points); a JavaScript index counts UTF-16 units.
const codePoints = (s: string, end: number): number => {
  let n = 0
  for (let i = 0; i < end; i++) {
    const c = s.charCodeAt(i)
    if (c >= 0xd800 && c <= 0xdbff && i + 1 < end) {
      const d = s.charCodeAt(i + 1)
      if (d >= 0xdc00 && d <= 0xdfff) i++
    }
    n++
  }
  return n
}

/** `json.loads(bytes)`: the encoding detected as `json.detect_encoding` does, then `parseText`. */
export const parse = (bytes: Uint8Array): PyValue => parseText(decode(bytes))

const decode = (b: Uint8Array): string => {
  const starts = (...prefix: Array<number>) => prefix.every((v, i) => b[i] === v)
  let encoding = "utf-8"
  if (starts(0x00, 0x00, 0xfe, 0xff) || starts(0xff, 0xfe, 0x00, 0x00)) encoding = "utf-32"
  else if (starts(0xfe, 0xff) || starts(0xff, 0xfe)) encoding = "utf-16"
  else if (starts(0xef, 0xbb, 0xbf)) encoding = "utf-8-sig"
  else if (b.length >= 4) {
    if (b[0] === 0) encoding = b[1] ? "utf-16be" : "utf-32be"
    else if (b[1] === 0) encoding = b[2] || b[3] ? "utf-16le" : "utf-32le"
  } else if (b.length === 2) {
    if (b[0] === 0) encoding = "utf-16be"
    else if (b[1] === 0) encoding = "utf-16le"
  }
  if (encoding.startsWith("utf-32")) {
    throw new UnicodeError(`${encoding} is not read here`) // a known difference: no real source sends it
  }
  try {
    const label = encoding === "utf-8-sig" ? "utf-8" : encoding
    // TextDecoder drops a BOM itself, as Python's utf-8-sig and utf-16 do.
    return new TextDecoder(label, { fatal: true, ignoreBOM: false }).decode(b)
  } catch {
    throw new UnicodeError(`'${encoding.replace("-sig", "")}' codec can't decode the bytes`)
  }
}

const WS = (c: number) => c === 0x20 || c === 0x09 || c === 0x0a || c === 0x0d
const DIGIT = (c: number) => c >= 0x30 && c <= 0x39

/** `json.loads(str)` with CPython's C scanner: the same values and the same error messages. */
export const parseText = (s: string): PyValue => {
  if (s.startsWith("﻿")) throw new JsonDecodeError("Unexpected UTF-8 BOM (decode using utf-8-sig)", s, 0)
  const len = s.length
  const end = len - 1
  const at = (i: number) => s.charCodeAt(i)

  const stopIteration = (idx: number): never => {
    throw new JsonDecodeError("Expecting value", s, idx)
  }

  const scanString = (start: number): [string, number] => {
    // `start` is just past the opening quote, as in scanstring_unicode.
    const begin = start - 1
    const chunks: Array<string> = []
    let i = start
    for (;;) {
      let next = i
      let c = 0
      for (; next < len; next++) {
        c = at(next)
        if (c === 0x22 || c === 0x5c) break
        if (c <= 0x1f) throw new JsonDecodeError("Invalid control character at", s, next)
      }
      if (next >= len) throw new JsonDecodeError("Unterminated string starting at", s, begin)
      if (next > i) chunks.push(s.slice(i, next))
      if (c === 0x22) return [chunks.join(""), next + 1]
      next++ // past the backslash
      if (next === len) throw new JsonDecodeError("Unterminated string starting at", s, begin)
      const e = s[next]!
      if (e !== "u") {
        i = next + 1
        const simple: Record<string, string> = { '"': '"', "\\": "\\", "/": "/", b: "\b", f: "\f", n: "\n", r: "\r", t: "\t" }
        const value = simple[e]
        if (value === undefined) throw new JsonDecodeError("Invalid \\escape", s, i - 2)
        chunks.push(value)
        continue
      }
      next++
      i = next + 4
      if (i >= len) throw new JsonDecodeError("Invalid \\uXXXX escape", s, next - 1)
      const hex = (from: number, to: number): number => {
        const text = s.slice(from, to)
        if (!/^[0-9a-fA-F]{4}$/.test(text)) throw new JsonDecodeError("Invalid \\uXXXX escape", s, to - 5)
        return parseInt(text, 16)
      }
      let code = hex(next, i)
      next = i
      if (code >= 0xd800 && code <= 0xdbff && i + 6 < len && at(next) === 0x5c && at(next + 1) === 0x75) {
        const low = hex(next + 2, i + 6)
        if (low >= 0xdc00 && low <= 0xdfff) {
          chunks.push(String.fromCharCode(code, low))
          i += 6
          continue
        }
      }
      chunks.push(String.fromCharCode(code))
    }
  }

  const scanNumber = (start: number): [PyValue, number] => {
    let idx = start
    if (at(idx) === 0x2d) {
      idx++
      if (idx > end) stopIteration(start)
    }
    const c = at(idx)
    if (c >= 0x31 && c <= 0x39) {
      idx++
      while (idx <= end && DIGIT(at(idx))) idx++
    } else if (c === 0x30) idx++
    else stopIteration(start)
    let isFloat = false
    if (idx < end && at(idx) === 0x2e && DIGIT(at(idx + 1))) {
      isFloat = true
      idx += 2
      while (idx <= end && DIGIT(at(idx))) idx++
    }
    if (idx < end && (at(idx) === 0x65 || at(idx) === 0x45)) {
      const eStart = idx
      idx++
      if (idx < end && (at(idx) === 0x2d || at(idx) === 0x2b)) idx++
      while (idx <= end && DIGIT(at(idx))) idx++
      if (DIGIT(at(idx - 1))) isFloat = true
      else idx = eStart
    }
    const text = s.slice(start, idx)
    return [isFloat ? new PyFloat(Number(text)) : new PyInt(BigInt(text)), idx]
  }

  const scan = (idx: number): [PyValue, number] => {
    if (idx >= len) stopIteration(idx)
    const c = s[idx]
    switch (c) {
      case '"':
        return scanString(idx + 1)
      case "{":
        return scanObject(idx + 1)
      case "[":
        return scanArray(idx + 1)
      case "n":
        if (s.startsWith("null", idx)) return [null, idx + 4]
        break
      case "t":
        if (s.startsWith("true", idx)) return [true, idx + 4]
        break
      case "f":
        if (s.startsWith("false", idx)) return [false, idx + 5]
        break
      case "N":
        if (s.startsWith("NaN", idx)) return [new PyFloat(NaN), idx + 3]
        break
      case "I":
        if (s.startsWith("Infinity", idx)) return [new PyFloat(Infinity), idx + 8]
        break
      case "-":
        if (s.startsWith("-Infinity", idx)) return [new PyFloat(-Infinity), idx + 9]
        break
    }
    return scanNumber(idx)
  }

  const skip = (idx: number) => {
    while (idx <= end && WS(at(idx))) idx++
    return idx
  }

  const scanObject = (start: number): [PyValue, number] => {
    const entries = new Map<string, PyValue>()
    let idx = skip(start)
    if (idx > end || at(idx) !== 0x7d) {
      for (;;) {
        if (idx > end || at(idx) !== 0x22) {
          throw new JsonDecodeError("Expecting property name enclosed in double quotes", s, idx)
        }
        const [key, afterKey] = scanString(idx + 1)
        idx = skip(afterKey)
        if (idx > end || at(idx) !== 0x3a) throw new JsonDecodeError("Expecting ':' delimiter", s, idx)
        const [value, afterValue] = scan(skip(idx + 1))
        entries.set(key, value)
        idx = skip(afterValue)
        if (idx <= end && at(idx) === 0x7d) break
        if (idx > end || at(idx) !== 0x2c) throw new JsonDecodeError("Expecting ',' delimiter", s, idx)
        const comma = idx
        idx = skip(idx + 1)
        if (idx <= end && at(idx) === 0x7d) {
          throw new JsonDecodeError("Illegal trailing comma before end of object", s, comma)
        }
      }
    }
    return [new PyObject(entries), idx + 1]
  }

  const scanArray = (start: number): [PyValue, number] => {
    const items: Array<PyValue> = []
    let idx = skip(start)
    if (idx > end || at(idx) !== 0x5d) {
      for (;;) {
        const [value, after] = scan(idx)
        items.push(value)
        idx = skip(after)
        if (idx <= end && at(idx) === 0x5d) break
        if (idx > end || at(idx) !== 0x2c) throw new JsonDecodeError("Expecting ',' delimiter", s, idx)
        const comma = idx
        idx = skip(idx + 1)
        if (idx <= end && at(idx) === 0x5d) {
          throw new JsonDecodeError("Illegal trailing comma before end of array", s, comma)
        }
      }
    }
    return [items, idx + 1]
  }

  const [value, after] = scan(skip(0))
  const rest = skip(after)
  if (rest !== len) throw new JsonDecodeError("Extra data", s, rest)
  return value
}

/** Plain values for the logic: ints and floats as `number`, objects as plain objects (keys in any order). */
export const toJs = (value: PyValue): unknown => {
  if (value instanceof PyInt) return Number(value.value)
  if (value instanceof PyFloat) return value.value
  if (value instanceof PyObject) {
    return Object.fromEntries([...value.entries].map(([k, v]) => [k, toJs(v)]))
  }
  if (Array.isArray(value)) return value.map(toJs)
  return value
}

/** `json.loads` of bytes, as plain values. */
export const loads = (bytes: Uint8Array): unknown => toJs(parse(bytes))

// --- writing -----------------------------------------------------------------------------------------------------

/** `float.__repr__`, as `json.dumps` writes a float: the shortest digits, `1e-05`, `1e+16`, `24.0`. */
export const floatRepr = (x: number): string => {
  if (Number.isNaN(x)) return "NaN"
  if (x === Infinity) return "Infinity"
  if (x === -Infinity) return "-Infinity"
  if (x === 0) return Object.is(x, -0) ? "-0.0" : "0.0"
  const sign = x < 0 ? "-" : ""
  const [mantissa, exponent] = Math.abs(x).toExponential().split("e") as [string, string]
  const digits = mantissa.replace(".", "")
  const exp = Number(exponent)
  const point = exp + 1 // where the decimal point falls, counted from the first digit
  if (point > -4 && point <= 16) {
    if (point <= 0) return `${sign}0.${"0".repeat(-point)}${digits}`
    if (point >= digits.length) return `${sign}${digits}${"0".repeat(point - digits.length)}.0`
    return `${sign}${digits.slice(0, point)}.${digits.slice(point)}`
  }
  const rest = digits.length > 1 ? `.${digits.slice(1)}` : ""
  const e = Math.abs(exp).toString().padStart(2, "0")
  return `${sign}${digits[0]}${rest}e${exp < 0 ? "-" : "+"}${e}`
}

/** A string as `json.dumps` writes it with `ensure_ascii`: everything outside space to `~` escaped, in lower hex. */
export const quoteString = (s: string): string => {
  let out = '"'
  for (let i = 0; i < s.length; i++) {
    const c = s.charCodeAt(i)
    if (c === 0x22) out += '\\"'
    else if (c === 0x5c) out += "\\\\"
    else if (c >= 0x20 && c <= 0x7e) out += s[i]
    else if (c === 0x0a) out += "\\n"
    else if (c === 0x0d) out += "\\r"
    else if (c === 0x09) out += "\\t"
    else if (c === 0x08) out += "\\b"
    else if (c === 0x0c) out += "\\f"
    else out += "\\u" + c.toString(16).padStart(4, "0")
  }
  return out + '"'
}

/** `json.dumps(value)` (compact: `, ` and `: `) or `json.dumps(value, indent=2)`. */
export const dumps = (value: Out, options: { readonly indent?: number } = {}): string => {
  const indent = options.indent
  const parts: Array<string> = []
  const write = (v: Out, level: number): void => {
    if (v === null || v === undefined) parts.push("null")
    else if (v === true) parts.push("true")
    else if (v === false) parts.push("false")
    else if (typeof v === "string") parts.push(quoteString(v))
    else if (typeof v === "bigint") parts.push(v.toString())
    else if (typeof v === "number") {
      if (!Number.isInteger(v)) throw new Error(`dumps: ${v} is not an integer; wrap a float in PyFloat`)
      parts.push(Object.is(v, -0) ? "0" : v.toFixed(0))
    } else if (v instanceof PyInt) parts.push(v.value.toString())
    else if (v instanceof PyFloat) parts.push(floatRepr(v.value))
    else if (Array.isArray(v)) container("[", "]", v.map((item) => () => write(item, level + 1)), level)
    else {
      const entries: Array<[string, Out]> = v instanceof PyObject
        ? [...v.entries]
        : Object.entries(v as { readonly [key: string]: Out }).filter(([, x]) => x !== undefined)
      container("{", "}", entries.map(([k, x]) => () => {
        parts.push(quoteString(k), ": ")
        write(x, level + 1)
      }), level)
    }
  }
  const container = (open: string, close: string, items: Array<() => void>, level: number) => {
    if (items.length === 0) {
      parts.push(open + close)
      return
    }
    parts.push(open)
    items.forEach((item, i) => {
      if (indent === undefined) {
        if (i > 0) parts.push(", ")
      } else {
        parts.push(i > 0 ? "," : "", "\n", " ".repeat(indent * (level + 1)))
      }
      item()
    })
    if (indent !== undefined) parts.push("\n", " ".repeat(indent * level))
    parts.push(close)
  }
  write(value, 0)
  return parts.join("")
}
