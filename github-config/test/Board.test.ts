/** The board's auto-add coverage of the managed repositories, as pure functions over what GitHub reports. */
import { describe, expect, it } from "@effect/vitest"
import { allAutoAdded, coverage, render } from "../src/Board.ts"
import type { Workflow } from "../src/Board.ts"
import { managed } from "../src/Repos.ts"

const on = (name: string): Workflow => ({ name, enabled: true })
const off = (name: string): Workflow => ({ name, enabled: false })
const names = managed.map((m) => m.name)
const autoAddAll = names.map((n) => on(`Auto-add to project - ${n}`))

const of = (workflows: ReadonlyArray<Workflow>, items: ReadonlyArray<string | undefined> = [], hidden = 0) =>
  coverage(managed, { workflows, items, hidden })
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

  it("matches the repository exactly: a longer name, another case or another dash covers nothing and is unattributed", () => {
    const longer = on("Auto-add to project - finance-tools-x")
    const cased = on("Auto-add to project - Finance-Tools")
    const shorter = on("Auto-add to project - finance")
    const c = of([longer, cased, shorter])
    expect(row(c, "finance-tools").autoAdd).toBe("none")
    expect(c.unattributed).toEqual([longer, cased, shorter])
  })

  it("does not recognise a differently cased prefix as an auto-add workflow: it is one of the others", () => {
    const lower = on("auto-add to project - finance-tools")
    const c = of([lower])
    expect(row(c, "finance-tools").autoAdd).toBe("none")
    expect(c.otherWorkflows).toEqual([lower])
    expect(c.unattributed).toEqual([])
  })

  it("ignores space around the name", () => {
    const c = of([on(" Auto-add to project - finance-tools "), off("  Auto-add to project - cap-tools"), on("Auto-add to project - syncdb  ")])
    expect(row(c, "finance-tools").autoAdd).toBe("on")
    expect(row(c, "cap-tools").autoAdd).toBe("off")
    expect(row(c, "syncdb").autoAdd).toBe("on")
    expect(c.unattributed).toEqual([])
  })

  it("is on when any of two workflows for one repository is enabled, whichever comes first", () => {
    const a = on("Auto-add to project - finance-tools")
    const b = off("Auto-add to project - finance-tools")
    expect(row(of([a, b]), "finance-tools").autoAdd).toBe("on")
    expect(row(of([b, a]), "finance-tools").autoAdd).toBe("on")
    expect(row(of([b, b]), "finance-tools").autoAdd).toBe("off")
  })

  it("keeps the items the token cannot see apart from the drafts", () => {
    const c = of([], ["syncdb", undefined], 3)
    expect(c.hidden).toBe(3)
    expect(c.drafts).toBe(1)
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
  const sections = of(
    [on("Auto-add to project - finance-tools"), off("Auto-add to project - cap-tools"), on("Auto-add to project"), on("Item closed"), off("Auto-close issue")],
    ["finance-tools", "finance-tools", "zeta", undefined],
    2
  )

  it("prints rows in Repos.ts order, each column starting where its header does", () => {
    const lines = render(sections).split("\n")
    const width = Math.max(...names.map((n) => n.length))
    const stateAt = width + 2
    const itemsAt = stateAt + "auto-add".length + 2
    expect(lines[0]).toBe(`${"repository".padEnd(width)}  auto-add  items`)
    expect(lines[1]).toBe(`${"-".repeat(width)}  ${"-".repeat(8)}  ${"-".repeat(5)}`)
    const rows = lines.slice(2, 2 + names.length)
    expect(rows.map((l) => l.slice(0, width).trimEnd())).toEqual(names)
    const cells = rows.map((l) => [l.slice(stateAt, itemsAt - 2).trimEnd(), l.slice(itemsAt)])
    const states = Object.fromEntries(names.map((n, i) => [n, cells[i]]))
    expect(states["finance-tools"]).toEqual(["on", "2"])
    expect(states["cap-tools"]).toEqual(["off", "0"])
    expect(states["syncdb"]).toEqual(["none", "0"])
  })

  it("aligns the names of the other workflows and the unattributed ones", () => {
    expect(render(sections)).toContain(
      "\nOther workflows:\n  Item closed       on\n  Auto-close issue  off\n"
    )
    const odd = of([on("Auto-add to project"), off("Auto-add to project - nowhere")])
    expect(render(odd)).toContain(
      "\nAuto-add workflows that cover no managed repository:\n  Auto-add to project            on\n  Auto-add to project - nowhere  off\n"
    )
  })

  it("lists the unmanaged repositories' items, the drafts and the hidden items after the rows", () => {
    const text = render(sections)
    expect(text).toContain("Items in repositories that are not managed:\n  zeta  1")
    expect(text).toContain("Draft items: 1")
    expect(text).toContain("Items this token cannot see: 2 (a classic token needs the repo permission to see a private repository's)")
  })

  it("ends with the exact line naming every repository that is not on, off ones too", () => {
    const last = render(sections).split("\n").at(-1)
    const notOn = names.filter((n) => n !== "finance-tools")
    expect(last).toBe(`${notOn.length} managed repositories are not auto-added: ${notOn.join(", ")}`)
    const withOff = names.filter((n) => n !== "cap-tools" && n !== "syncdb")
    const some = [...withOff.map((n) => on(`Auto-add to project - ${n}`)), off("Auto-add to project - cap-tools")]
    expect(render(of(some)).split("\n").at(-1)).toBe("2 managed repositories are not auto-added: cap-tools, syncdb")
  })

  it("says repository, not repositories, when one is not auto-added", () => {
    const all = names.filter((n) => n !== "syncdb").map((n) => on(`Auto-add to project - ${n}`))
    expect(render(of(all)).split("\n").at(-1)).toBe("1 managed repository is not auto-added: syncdb")
  })

  it("prints no empty section, and says so when every repository is auto-added", () => {
    const text = render(of(autoAddAll))
    expect(text).not.toContain("Other workflows")
    expect(text).not.toContain("cover no managed repository")
    expect(text).not.toContain("not managed")
    expect(text).not.toContain("Draft items")
    expect(text).not.toContain("cannot see")
    expect(text.split("\n").at(-1)).toBe("Every managed repository is auto-added.")
  })
})
