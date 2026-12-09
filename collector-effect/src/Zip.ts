/**
 * Just enough of `zipfile` to read a workflow artifact: the names in the central directory and one member's
 * content (stored or deflated). Pure; it throws `PyException` where `zipfile` would raise.
 */
import { inflateRawSync } from "node:zlib"
import { PyException } from "./Py.ts"

export interface Archive {
  /** `ZipFile.namelist()`: every entry, in the central directory's order. */
  readonly names: ReadonlyArray<string>
  /** `ZipFile.read(name)`: the last entry of that name. */
  readonly read: (name: string) => Uint8Array
}

const badZip = (): never => {
  throw new PyException("ValueError", "File is not a zip file")
}

export const open = (bytes: Uint8Array): Archive => {
  const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength)
  const u16 = (at: number) => (at + 2 <= bytes.length ? view.getUint16(at, true) : badZip())
  const u32 = (at: number) => (at + 4 <= bytes.length ? view.getUint32(at, true) : badZip())
  let eocd = -1
  for (let i = bytes.length - 22; i >= Math.max(0, bytes.length - 22 - 0xffff); i--) {
    if (view.getUint32(i, true) === 0x06054b50) {
      eocd = i
      break
    }
  }
  if (eocd < 0) badZip()
  const count = u16(eocd + 10)
  let at = u32(eocd + 16)
  const entries = new Map<string, { method: number; size: number; local: number }>()
  const names: Array<string> = []
  for (let n = 0; n < count; n++) {
    if (u32(at) !== 0x02014b50) badZip()
    const flags = u16(at + 8)
    const nameLength = u16(at + 28)
    const raw = bytes.subarray(at + 46, at + 46 + nameLength)
    const name = new TextDecoder(flags & 0x800 ? "utf-8" : "latin1").decode(raw)
    names.push(name)
    entries.set(name, { method: u16(at + 10), size: u32(at + 20), local: u32(at + 42) })
    at += 46 + nameLength + u16(at + 30) + u16(at + 32)
  }
  return {
    names,
    read: (name) => {
      const entry = entries.get(name)
      if (entry === undefined) throw new PyException("KeyError", `"There is no item named '${name}' in the archive"`)
      if (u32(entry.local) !== 0x04034b50) badZip()
      const start = entry.local + 30 + u16(entry.local + 26) + u16(entry.local + 28)
      const data = bytes.subarray(start, start + entry.size)
      if (entry.method === 0) return data
      if (entry.method === 8) return new Uint8Array(inflateRawSync(data))
      throw new PyException("ValueError", "That compression method is not supported")
    }
  }
}
