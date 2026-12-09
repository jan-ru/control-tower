/**
 * The Python semantics the port depends on, each named after what it reproduces.
 *
 * The decisions in `scripts/collect.py` lean on Python's behaviour in places JavaScript differs:
 * dictionary access that raises, truthiness of empty containers, string order by code point,
 * `round()` to even on exact ties, `urllib.parse.quote`, `datetime.fromisoformat` and `str.strip()`.
 * Pure functions here throw `PyException` where Python would raise; the effects wrap them with
 * `Collect.py`, so a failure is a typed error with Python's message.
 */

/** A Python exception, as the collector's `except Exception` sees it: its class and `str(error)`. */
export class PyException extends Error {
  readonly kind: "ValueError" | "KeyError" | "TypeError" | "AttributeError"
  constructor(kind: PyException["kind"], message: string) {
    super(message)
    this.kind = kind
  }
}

export const valueError = (message: string): never => {
  throw new PyException("ValueError", message)
}

export type Dict = { readonly [key: string]: unknown }

export const isDict = (v: unknown): v is Dict => typeof v === "object" && v !== null && !Array.isArray(v)

const typeName = (v: unknown): string =>
  v === null || v === undefined ? "NoneType" : Array.isArray(v) ? "list" : typeof v === "string" ? "str"
  : typeof v === "boolean" ? "bool" : typeof v === "number" ? (Number.isInteger(v) ? "int" : "float") : "dict"

/** `d.get(key)`: `undefined` for a missing key (Python's None); an `AttributeError` when `d` is not a dict. */
export const get = (d: unknown, key: string): unknown => {
  if (!isDict(d)) throw new PyException("AttributeError", `'${typeName(d)}' object has no attribute 'get'`)
  return Object.hasOwn(d, key) ? d[key] : undefined
}

/** `d[key]`: a `KeyError` when it is missing, a `TypeError` when `d` is no dict. */
export const item = (d: unknown, key: string): unknown => {
  if (!isDict(d)) throw new PyException("TypeError", `'${typeName(d)}' object is not subscriptable`)
  if (!Object.hasOwn(d, key)) throw new PyException("KeyError", repr(key))
  return d[key]
}

/** `d[key]` that must be a `str`, as the code that uses it would fail on anything else. */
export const str = (d: unknown, key: string): string => {
  const v = item(d, key)
  if (typeof v !== "string") throw new PyException("TypeError", `${key} is a ${typeName(v)}, not a str`)
  return v
}

/** `d[key]` that must be an `int`. */
export const int = (d: unknown, key: string): number => {
  const v = item(d, key)
  if (typeof v !== "number" || !Number.isInteger(v)) throw new PyException("TypeError", `${key} is a ${typeName(v)}, not an int`)
  return v
}

/** `bool(v)`. */
export const truthy = (v: unknown): boolean => {
  if (v === null || v === undefined || v === false || v === 0 || v === "") return false
  if (Array.isArray(v)) return v.length > 0
  if (isDict(v)) return Object.keys(v).length > 0
  return true
}

/** `list(v)`: a list's items, a dict's keys, a string's characters; a `TypeError` for anything else. */
export const list = (v: unknown): Array<unknown> => {
  if (Array.isArray(v)) return [...v]
  if (isDict(v)) return Object.keys(v)
  if (typeof v === "string") return Array.from(v)
  throw new PyException("TypeError", `'${typeName(v)}' object is not iterable`)
}

/** `v or []` iterated: Python's `for x in v or []`. */
export const items = (v: unknown): Array<unknown> => (truthy(v) ? list(v) : [])

/** `repr()` of the values that reach a message: strings, numbers, None, booleans. */
export const repr = (v: unknown): string => {
  if (v === null || v === undefined) return "None"
  if (v === true) return "True"
  if (v === false) return "False"
  if (typeof v === "number") return String(v)
  if (typeof v !== "string") return JSON.stringify(v)
  const quote = v.includes("'") && !v.includes('"') ? '"' : "'"
  const body = [...v].map((c) => {
    if (c === "\\") return "\\\\"
    if (c === quote) return "\\" + c
    if (c === "\n") return "\\n"
    if (c === "\r") return "\\r"
    if (c === "\t") return "\\t"
    const code = c.codePointAt(0)!
    return code < 0x20 || code === 0x7f ? "\\x" + code.toString(16).padStart(2, "0") : c
  })
  return quote + body.join("") + quote
}

// --- strings ------------------------------------------------------------------------------------------------------

// UTF-16 units compare like code points once surrogates (above U+FFFF) are moved above U+E000..U+FFFF.
const unit = (c: number) => (c >= 0xd800 && c <= 0xdfff ? c + 0x2000 : c >= 0xe000 ? c - 0x800 : c)

/** Python's string order, by code point. JavaScript's `<` orders UTF-16 units, which differs above U+FFFF. */
export const compareStrings = (a: string, b: string): number => {
  const n = Math.min(a.length, b.length)
  for (let i = 0; i < n; i++) {
    const x = a.charCodeAt(i)
    const y = b.charCodeAt(i)
    if (x !== y) return unit(x) - unit(y)
  }
  return a.length - b.length
}

/** `sorted(strings)`. */
export const sortedStrings = (values: Iterable<string>): Array<string> => [...values].sort(compareStrings)

/** Python's tuple order over the key parts this port sorts by. */
export type Key = ReadonlyArray<string | number | boolean>
export const compareKeys = (a: Key, b: Key): number => {
  for (let i = 0; i < Math.min(a.length, b.length); i++) {
    const x = a[i]!
    const y = b[i]!
    const c = typeof x === "string" && typeof y === "string" ? compareStrings(x, y) : Number(x) - Number(y)
    if (c !== 0) return c
  }
  return a.length - b.length
}

/** `sorted(values, key=key)`: stable, as Python's. */
export const sortedBy = <A>(values: Iterable<A>, key: (a: A) => Key): Array<A> =>
  [...values].map((v) => [key(v), v] as const).sort((x, y) => compareKeys(x[0], y[0])).map(([, v]) => v)

// `str.isspace()` characters, which `str.strip()` removes.
export const PY_SPACE = "\\t\\n\\v\\f\\r\\x1c-\\x20\\x85\\xa0\\u1680\\u2000-\\u200a\\u2028\\u2029\\u202f\\u205f\\u3000"
const STRIP = new RegExp(`^[${PY_SPACE}]+|[${PY_SPACE}]+$`, "g")

/** `str.strip()`: Python's whitespace, which is not JavaScript's `trim()` (U+FEFF, U+001C..U+001F). */
export const strip = (s: string): string => s.replace(STRIP, "")

/** `s.split(sep, 1)`. */
export const splitOnce = (s: string, sep: string): Array<string> => {
  const i = s.indexOf(sep)
  return i < 0 ? [s] : [s.slice(0, i), s.slice(i + sep.length)]
}

/** `s.partition(sep)`. */
export const partition = (s: string, sep: string): [string, string, string] => {
  const i = s.indexOf(sep)
  return i < 0 ? [s, "", ""] : [s.slice(0, i), sep, s.slice(i + sep.length)]
}

/** `s.rpartition(sep)`. */
export const rpartition = (s: string, sep: string): [string, string, string] => {
  const i = s.lastIndexOf(sep)
  return i < 0 ? ["", "", s] : [s.slice(0, i), sep, s.slice(i + sep.length)]
}

const ALWAYS_SAFE = /[A-Za-z0-9_.\-~]/

/** `urllib.parse.quote(s, safe=safe)`: UTF-8 bytes, upper-case hex. */
export const quote = (s: string, safe = "/"): string => {
  let out = ""
  for (const c of s) {
    if (ALWAYS_SAFE.test(c) || safe.includes(c)) out += c
    else {
      for (const byte of new TextEncoder().encode(c)) out += "%" + byte.toString(16).toUpperCase().padStart(2, "0")
    }
  }
  return out
}

/** `urllib.parse.unquote(s)`: `%XX` runs decoded as UTF-8, with U+FFFD for bytes that are no UTF-8. */
export const unquote = (s: string): string =>
  s.replace(/(?:%[0-9a-fA-F]{2})+/g, (run) => {
    const bytes = new Uint8Array(run.length / 3)
    for (let i = 0; i < bytes.length; i++) bytes[i] = parseInt(run.slice(3 * i + 1, 3 * i + 3), 16)
    return new TextDecoder("utf-8").decode(bytes)
  })

// --- numbers ------------------------------------------------------------------------------------------------------

/**
 * `round(x, digits)`: the decimal nearest the exact binary value, an exact tie going to the even digit.
 * `toFixed` rounds the exact value too, but a tie away from zero, so a tie (0.25 to one digit) is found
 * from the exact expansion and settled here.
 */
export const round = (x: number, digits: number): number => {
  if (!Number.isFinite(x) || x === 0) return x // keeps -0.0, as Python does
  const exact = Math.abs(x).toFixed(100)
  const point = exact.indexOf(".")
  const tail = exact.slice(point + 1 + digits)
  if (/^50*$/.test(tail)) {
    const kept = exact.slice(0, point + 1 + digits).replace(/\.$/, "")
    const last = kept.replace(".", "").slice(-1)
    const down = Number(kept)
    const step = 10 ** -digits
    const result = Number(last) % 2 === 0 ? down : Number((down + step).toFixed(digits))
    return x < 0 ? -result : result
  }
  return Number(x.toFixed(digits))
}

/** `round(x)` to an int, ties to even. */
export const roundInt = (x: number): number => round(x, 0) + 0 // an int has no -0

// --- time ---------------------------------------------------------------------------------------------------------

const ISO = new RegExp(
  "^(\\d{4})-(\\d{2})-(\\d{2})" +
    "(?:[T ](\\d{2})(?::?(\\d{2})(?::?(\\d{2})(?:[.,](\\d{1,6})\\d*)?)?)?" +
    "(Z|[+-]\\d{2}(?::?\\d{2}(?::?\\d{2}(?:\\.\\d{1,6})?)?)?)?)?$"
)

/**
 * `datetime.fromisoformat(timestamp)` as an instant, in microseconds since the epoch. A timestamp without a
 * zone is taken as UTC: Python would refuse to compare it with an aware one, and no source sends one.
 */
export const instant = (timestamp: string): number => {
  const m = ISO.exec(timestamp)
  if (!m) throw new PyException("ValueError", `Invalid isoformat string: ${repr(timestamp)}`)
  const [, y, mo, d, h = "0", mi = "0", sec = "0", frac = "", zone] = m
  const micros = Number(frac.padEnd(6, "0") || "0")
  const days = Date.UTC(Number(y), Number(mo) - 1, Number(d)) / 86_400_000
  let offset = 0
  if (zone && zone !== "Z") {
    const sign = zone.startsWith("-") ? -1 : 1
    const [zh = "0", zm = "0", zs = "0"] = zone.slice(1).match(/\d{2}(?:\.\d+)?/g) ?? []
    offset = sign * (Number(zh) * 3600 + Number(zm) * 60 + Number(zs))
  }
  const seconds = days * 86_400 + Number(h) * 3600 + Number(mi) * 60 + Number(sec) - offset
  return seconds * 1_000_000 + micros
}

/** `now.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")`. */
export const utcStamp = (millis: number): string => new Date(millis).toISOString().replace(/\.\d{3}Z$/, "Z")
