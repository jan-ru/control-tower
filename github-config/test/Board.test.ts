/** The board's auto-add coverage of the managed repositories, as pure functions over what GitHub reports. */
import { describe, expect, it } from "@effect/vitest"
import { allAutoAdded, coverage, render } from "../src/Board.ts"
import type { Workflow } from "../src/Board.ts"
import { managed } from "../src/Repos.ts"

const on = (name: string): Workflow => ({ name, enabled: true })
const off = (name: string): Workflow => ({ name, enabled: false })
const names = managed.map((m) => m.name)
const autoAddAll = names.map((n) => on(`Auto-add to project - ${n}`))

const of = (workflows: ReadonlyArray<Workflow>, items: ReadonlyArray<string | undefined> = []) =>
  coverage(managed, { workflows, items })
const row = (c: ReturnType<typeof of>, repository: string) => c.repos.find((r) => r.repository === repository)!

describe("coverage", () => {
  it("covers a repository with the workflow named for it: on when enabled, off when disabled", () => {
    const c = of([on("Auto-add to project - finance-tools"), off("Auto-add to project - cap-tools")])
    expect(row(c, "finance-tools").autoAdd).toBe("on")
    expect(row(c, "cap-tools").autoAdd).toBe("off")
  })

  it("reads a repository without such a workflow as none", () => {
    const c = of([on("Auto-add to project - finance-tools")])
    expect(row(c, "syncdb").autoAdd).toBe("none")
  })

  it("lists an auto-add workflow with another name as unattributed, and lets it cover nothing", () => {
    const plain = on("Auto-add to project")
    const typo = on("Auto-add to project - finnance-tools")
    const dash = on("Auto-add to project – finance-tools")
    const c = of([plain, typo, dash])
    expect(c.unattributed).toEqual([plain, typo, dash])
    expect(c.repos.every((r) => r.autoAdd === "none")).toBe(true)
    expect(c.otherWorkflows).toEqual([])
  })

  it("does not take the sub-issues workflow for an auto-add workflow: it is one of the others", () => {
    const sub = on("Auto-add sub-issues to project")
    const closed = off("Auto-close issue")
    const c = of([sub, closed])
    expect(c.unattributed).toEqual([])
    expect(c.otherWorkflows).toEqual([sub, closed])
  })

  it("counts items per managed repository, lists the others with counts, and counts drafts apart", () => {
    const c = of([], [
      "finance-tools", "finance-tools", "syncdb", "zeta", "alpha", "zeta", "other/thing", undefined, undefined
    ])
    expect(row(c, "finance-tools").items).toBe(2)
    expect(row(c, "syncdb").items).toBe(1)
    expect(row(c, "cap-tools").items).toBe(0)
    expect(c.unmanaged).toEqual([
      { repository: "alpha", items: 1 },
      { repository: "other/thing", items: 1 },
      { repository: "zeta", items: 2 }
    ])
    expect(c.drafts).toBe(2)
  })

  it("keeps the managed repositories in the order of Repos.ts", () => {
    expect(of([]).repos.map((r) => r.repository)).toEqual(names)
  })
})

describe("allAutoAdded", () => {
  it("is true only when every managed repository is on", () => {
    expect(allAutoAdded(of(autoAddAll))).toBe(true)
    expect(allAutoAdded(of(autoAddAll.slice(1)))).toBe(false)
    expect(allAutoAdded(of([off(autoAddAll[0]!.name), ...autoAddAll.slice(1)]))).toBe(false)
  })
})

describe("render", () => {
  it("prints aligned rows in Repos.ts order, then the sections that have something in them", () => {
    const text = render(of(
      [on("Auto-add to project - finance-tools"), off("Auto-add to project - cap-tools"), on("Auto-add to project"), on("Item closed")],
      ["finance-tools", "finance-tools", "zeta", undefined]
    ))
    const lines = text.split("\n")
    expect(lines[0]).toBe("repository".padEnd(Math.max(...names.map((n) => n.length))) + "  auto-add  items")
    const rows = lines.slice(2, 2 + names.length)
    expect(rows.map((l) => l.split(/\s+/)[0])).toEqual(names)
    expect(rows.find((l) => l.startsWith("finance-tools"))).toMatch(/^finance-tools\s+on\s+2$/)
    expect(rows.find((l) => l.startsWith("cap-tools"))).toMatch(/^cap-tools\s+off\s+0$/)
    expect(rows.find((l) => l.startsWith("syncdb"))).toMatch(/^syncdb\s+none\s+0$/)
    expect(text).toContain("Other workflows:\n  Item closed  on")
    expect(text).toContain("Auto-add workflows that cover no managed repository:\n  Auto-add to project  on")
    expect(text).toContain("Items in repositories that are not managed:\n  zeta  1")
    expect(text).toContain("Draft items: 1")
    expect(text).toMatch(/\d+ managed repositories? (is|are) not auto-added: /)
  })

  it("prints no empty section, and says so when every repository is auto-added", () => {
    const text = render(of(autoAddAll))
    expect(text).not.toContain("Other workflows")
    expect(text).not.toContain("cover no managed repository")
    expect(text).not.toContain("not managed")
    expect(text).not.toContain("Draft items")
    expect(text.split("\n").at(-1)).toBe("Every managed repository is auto-added.")
  })
})
