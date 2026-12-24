# README standard Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development to implement this plan
> task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** One written standard for every repository's root README, and `check-live` reporting where a README drifts from it.

**Architecture:** A pure module, `Readme.ts`, turns a README's text into a list of shortfalls and compares that with the
shortfalls `Repos.ts` accepts as the baseline. `Cli.ts` reads each repository's README through the existing `github.file`
and adds the result to `check-live`. The policy, ADR-0046 and control-tower's own README go in the same pull request.

**Tech Stack:** TypeScript on Node 24, Effect 4.2.0, Vitest with `@effect/vitest`, pnpm through corepack.

**Spec:** `docs/designs/203-readme-standard.md`

## Global Constraints

- Work in the clone on branch `readme-standard/203`. Commit there; do not push, merge or open a pull request.
- Node 24: `export PATH=/opt/homebrew/opt/node@24/bin:$PATH`, then `corepack pnpm …` in `github-config/`. No new dependency.
- Follow the style of `src/Agents.ts`: no semicolons, `ReadonlyArray`, a doc comment on what is exported.
- The four headings, exactly and in this order: `Contents`, `Quick start`, `Documentation`, `License and security`.
- Three badges at most.
- The check is read-only and changes no other repository.
- Prose is plain English, wrapped near 120 characters.
- Commit messages end with `Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>`.

---

### Task 1: `Readme.ts`, the pure check

**Files:**
- Create: `github-config/src/Readme.ts`
- Test: `github-config/test/Readme.test.ts`

**Interfaces:**
- Consumes: nothing.
- Produces: `README: "README.md"`; `SHORTFALLS` and `type Shortfall`;
  `shortfalls(text: string | undefined, repo: { readonly name: string; readonly hasCi: boolean }): ReadonlyArray<Shortfall>`;
  `compare(found: ReadonlyArray<Shortfall>, accepted: ReadonlyArray<Shortfall>): ReadonlyArray<string>`.

- [ ] **Step 1: Write the failing test**

```ts
/** The README standard (ADR-0046): what a README falls short on, and that against the accepted baseline. */
import { describe, expect, it } from "vitest"
import { compare, shortfalls } from "../src/Readme.ts"

const repo = { name: "syncdb", hasCi: true }
const BADGE = "[![CI](https://example.com/ci.svg?branch=main)](https://example.com/ci)"
const readme = ({ title = "# syncdb", badges = BADGE, mission = "It copies tables.", sections = "## Contents\n\n## Documentation\n" } = {}) =>
  `${title}\n\n${badges}\n\n${mission}\n\n${sections}`

describe("shortfalls", () => {
  it("finds none in a README that follows the standard", () => {
    expect(shortfalls(readme(), repo)).toEqual([])
    const all = "## Contents\n\n## Quick start\n\n## Documentation\n\n## License and security\n"
    expect(shortfalls(readme({ sections: all }), repo)).toEqual([])
  })

  it("reports a missing README and nothing else", () => {
    expect(shortfalls(undefined, repo)).toEqual(["is missing"])
  })

  it("reports a first line that is not the repository's name", () => {
    for (const title of ["# SyncDB", "# jan-ru/syncdb", "syncdb", "\n# syncdb"]) {
      expect(shortfalls(readme({ title }), repo)).toEqual(["title is not the repository's name"])
    }
  })

  it("asks for a badge only where there is CI", () => {
    expect(shortfalls(readme({ badges: "" }), repo)).toEqual(["has no badge"])
    expect(shortfalls(readme({ badges: "" }), { ...repo, hasCi: false })).toEqual([])
  })

  it("allows three badges and reports a fourth, on one line or several, linked or not", () => {
    expect(shortfalls(readme({ badges: `${BADGE} ${BADGE}\n![v](v.svg)` }), repo)).toEqual([])
    expect(shortfalls(readme({ badges: `${BADGE} ${BADGE}\n![v](v.svg)\n![w](w.svg)` }), repo)).toEqual(["has more than 3 badges"])
  })

  it("counts no image inside a sentence or below the first section as a badge", () => {
    expect(shortfalls(readme({ badges: "", mission: "See ![this](a.svg) picture." }), repo)).toEqual(["has no badge"])
    expect(shortfalls(readme({ badges: "", sections: `## Contents\n\n${BADGE}\n\n## Documentation\n` }), repo)).toEqual(["has no badge"])
  })

  it("reports a README without a mission before its first section", () => {
    expect(shortfalls(readme({ mission: "" }), repo)).toEqual(["has no mission before its first section"])
    expect(shortfalls(readme({ mission: "### Note" }), repo)).toEqual(["has no mission before its first section"])
  })

  it("reports a missing Contents and a missing Documentation, by their exact names", () => {
    expect(shortfalls(readme({ sections: "## Documentation\n" }), repo)).toEqual(["has no Contents section"])
    expect(shortfalls(readme({ sections: "## Contents\n\n## Docs\n" }), repo)).toEqual(["has no Documentation section"])
  })

  it("reports the fixed sections out of order, and lets own sections stand anywhere", () => {
    expect(shortfalls(readme({ sections: "## Documentation\n\n## Contents\n" }), repo)).toEqual(["sections are out of order"])
    const own = "## Why\n\n## Contents\n\n## Releasing\n\n## Documentation\n\n## Status\n"
    expect(shortfalls(readme({ sections: own }), repo)).toEqual([])
  })

  it("skips fenced code", () => {
    const fenced = "````md\n```\n## Documentation\n```\n## Contents\n````\n\n~~~\n## Documentation\n~~~\n\n"
    expect(shortfalls(readme({ sections: `${fenced}## Contents\n\n## Documentation\n` }), repo)).toEqual([])
    expect(shortfalls(readme({ sections: `## Contents\n\n${fenced}` }), repo)).toEqual(["has no Documentation section"])
    expect(shortfalls(readme({ badges: `\`\`\`\n${BADGE}\n\`\`\`` }), repo)).toEqual(["has no badge"])
  })

  it("reads a README with Windows line endings", () => {
    expect(shortfalls(readme().replaceAll("\n", "\r\n"), repo)).toEqual([])
  })
})

describe("compare", () => {
  it("reports a shortfall that is not accepted, and not one that is", () => {
    expect(compare(["has no badge", "has no Contents section"], ["has no Contents section"])).toEqual(["README.md has no badge"])
  })

  it("reports an accepted shortfall that no longer holds", () => {
    expect(compare([], ["has no badge"])).toEqual(["remove \"has no badge\" from readmeShortfalls: it no longer holds"])
  })

  it("reports a missing README only as missing, whatever is accepted", () => {
    expect(compare(["is missing"], ["has no badge"])).toEqual(["README.md is missing"])
  })
})
```

- [ ] **Step 2: Run it to see it fail**

Run in `github-config/`: `corepack pnpm vitest run test/Readme.test.ts`
Expected: FAIL, `../src/Readme.ts` cannot be found.

- [ ] **Step 3: Write the module**

```ts
/**
 * The standard for a repository's root README (docs/policies/readme.md, ADR-0046): what a README falls
 * short on, and that compared with the shortfalls `Repos.ts` accepts as the baseline. Pure.
 */

export const README = "README.md"

/** Everything a README can fall short on. No entry holds a count, so a baseline changes only when one is resolved. */
export const SHORTFALLS = [
  "is missing",
  "title is not the repository's name",
  "has no badge",
  "has more than 3 badges",
  "has no mission before its first section",
  "has no Contents section",
  "has no Documentation section",
  "sections are out of order"
] as const
export type Shortfall = typeof SHORTFALLS[number]

/** The second-level headings with a fixed name, in their fixed order. */
const SECTIONS: ReadonlyArray<string> = ["Contents", "Quick start", "Documentation", "License and security"]
const MAX_BADGES = 3

/** An image, linked or not. */
const IMAGE = /\[!\[[^\]]*\]\([^)]*\)\]\([^)]*\)|!\[[^\]]*\]\([^)]*\)/g

/** The lines outside fenced code. A fence closes on a line of the same character, at least as long as it opened. */
const outsideFences = (lines: ReadonlyArray<string>): ReadonlyArray<string> => {
  let fence: string | undefined
  return lines.filter((line) => {
    const mark = /^ {0,3}(`{3,}|~{3,})(.*)$/.exec(line)
    if (fence === undefined) {
      fence = mark?.[1]
      return mark === null
    }
    if (mark !== null && mark[1]!.startsWith(fence) && mark[2]!.trim() === "") fence = undefined
    return false
  })
}

/** How many badges a line holds: its images, if it holds nothing else. */
const badgesOn = (line: string): number => line.replace(IMAGE, "").trim() === "" ? (line.match(IMAGE) ?? []).length : 0

/** What the README `text` (undefined when there is none) of `repo` falls short on, in the order of `SHORTFALLS`. */
export const shortfalls = (
  text: string | undefined,
  repo: { readonly name: string; readonly hasCi: boolean }
): ReadonlyArray<Shortfall> => {
  if (text === undefined) return ["is missing"]
  const all = text.split(/\r?\n/)
  const lines = outsideFences(all)
  const firstSection = lines.findIndex((line) => line.startsWith("## "))
  const top = firstSection === -1 ? lines : lines.slice(0, firstSection)
  const badges = top.reduce((sum, line) => sum + badgesOn(line), 0)
  const hasMission = top.some((line) => line.trim() !== "" && !/^#{1,6} /.test(line) && badgesOn(line) === 0)
  const headings = lines.filter((line) => line.startsWith("## ")).map((line) => line.slice(3).trim())
  const places = SECTIONS.map((name) => headings.indexOf(name)).filter((at) => at !== -1)

  const found: Array<Shortfall> = []
  if (all[0]!.trimEnd() !== `# ${repo.name}`) found.push("title is not the repository's name")
  if (repo.hasCi && badges === 0) found.push("has no badge")
  if (badges > MAX_BADGES) found.push("has more than 3 badges")
  if (!hasMission) found.push("has no mission before its first section")
  if (!headings.includes("Contents")) found.push("has no Contents section")
  if (!headings.includes("Documentation")) found.push("has no Documentation section")
  if (places.some((at, i) => i > 0 && at < places[i - 1]!)) found.push("sections are out of order")
  return found
}

/**
 * The findings: each shortfall `accepted` does not hold, and each accepted one that no longer holds. A missing
 * README says nothing about the accepted ones, so it is then the only finding.
 */
export const compare = (found: ReadonlyArray<Shortfall>, accepted: ReadonlyArray<Shortfall>): ReadonlyArray<string> => [
  ...found.filter((shortfall) => !accepted.includes(shortfall)).map((shortfall) => `${README} ${shortfall}`),
  ...(found.includes("is missing") ? [] : accepted.filter((shortfall) => !found.includes(shortfall)))
    .map((shortfall) => `remove "${shortfall}" from readmeShortfalls: it no longer holds`)
]
```

- [ ] **Step 4: Run the test, then the whole check**

Run: `corepack pnpm vitest run test/Readme.test.ts`, expected: PASS. Then `corepack pnpm check`, expected: exit 0.

- [ ] **Step 5: Commit**

```bash
git add github-config/src/Readme.ts github-config/test/Readme.test.ts
git commit -m "feat(github-config): what a README falls short on (#203)"
```

---

### Task 2: the baseline, and `check-live`

**Files:**
- Modify: `github-config/src/Repos.ts` (`Settings`, and ten entries of `managed`)
- Modify: `github-config/src/Cli.ts` (header comment, import, `readmeDrift`, `acceptedReadme`, `findings`, `checkLive`)
- Test: `github-config/test/Cli.test.ts`

**Interfaces:**
- Consumes from Task 1: `README`, `Shortfall`, `shortfalls`, `compare`.
- Produces: `Settings.readmeShortfalls?: ReadonlyArray<Shortfall>`; `acceptedReadme: ReadonlyArray<string>` exported from `Cli.ts`.

- [ ] **Step 1: Write the failing tests** in `test/Cli.test.ts`

Add `acceptedReadme` to the import from `../src/Cli.ts`. Add above `conforming`:

```ts
/** A README for `name` that falls short on exactly what `Repos.ts` accepts for it. */
const readmeOf = (name: string): string => {
  const accepted = managed.find((m) => m.name === name)!.readmeShortfalls ?? []
  const badges = accepted.includes("has more than 3 badges") ? 4 : accepted.includes("has no badge") ? 0 : 1
  return [
    accepted.includes("title is not the repository's name") ? "# Another name" : `# ${name}`,
    ...Array.from({ length: badges }, () => "![CI](ci.svg)"),
    "What it is for.",
    ...(accepted.includes("has no Contents section") ? [] : ["## Contents"]),
    ...(accepted.includes("has no Documentation section") ? [] : ["## Documentation"])
  ].join("\n\n")
}
```

In `conforming.file`, answer the README before the other paths:

```ts
  file: (repo, path) =>
    path === "README.md"
      ? Effect.succeed(readmeOf(repo))
      : path === "AGENTS.md"
      ? // … the rest as it is
```

In the existing test `reports a setting a deploy would change, and a drifted .github file`, keep the hand edit off the README:
replace `repo === ".github" && path !== "AGENTS.md"` with
`repo === ".github" && path !== "AGENTS.md" && path !== "README.md"`.

Add at the end of `describe("check-live", …)`:

```ts
  it.effect("reports a new README shortfall, and an accepted one that no longer holds", () =>
    Effect.gen(function*() {
      const found = yield* run({
        ...conforming,
        file: (repo, path) =>
          repo === "phd-research" && path === "README.md"
            ? Effect.succeed("# PhD\n\nResearch.\n\n## Contents\n")
            : conforming.file(repo, path)
      })
      expect(found).toEqual([
        { repository: "phd-research", problem: "README.md title is not the repository's name" },
        { repository: "phd-research", problem: "remove \"has no Contents section\" from readmeShortfalls: it no longer holds" }
      ])
    }))

  it.effect("asks for a README badge only from a repository with required checks", () =>
    Effect.gen(function*() {
      const bare = (name: string) => `# ${name}\n\nWhat it is for.\n\n## Contents\n\n## Documentation\n`
      const found = yield* run({
        ...conforming,
        file: (repo, path) =>
          (repo === "control-tower" || repo === "phd-research") && path === "README.md"
            ? Effect.succeed(bare(repo))
            : conforming.file(repo, path)
      })
      expect(found.filter((f) => f.problem.includes("badge"))).toEqual([
        { repository: "control-tower", problem: "README.md has no badge" }
      ])
    }))

  it.effect("does not read the README of a repository that does not exist", () =>
    Effect.gen(function*() {
      const asked: Array<string> = []
      yield* run({
        ...conforming,
        settings: (repo) => Effect.succeed(repo === "syncdb" ? undefined : liveOf(repo)),
        file: (repo, path) => (asked.push(`${repo}/${path}`), conforming.file(repo, path))
      })
      expect(asked).toContain("cap-tools/README.md")
      expect(asked).not.toContain("syncdb/README.md")
    }))
```

Add after `describe("agents opt-out", …)`:

```ts
describe("accepted README shortfalls", () => {
  it("lists each repository that has some, on one line, and no other", () => {
    expect(acceptedReadme).toContain("jan-ru/cap-tools: README.md accepted for now: has no Contents section")
    expect(acceptedReadme).toHaveLength(managed.filter((r) => (r.readmeShortfalls ?? []).length > 0).length)
    expect(acceptedReadme.some((line) => line.startsWith("jan-ru/control-tower:"))).toBe(false)
  })
})
```

In `describe("the check-live command", …)`, test `exits 3 when it finds something`, add at the end:

```ts
      // The accepted README shortfalls are printed, and not counted.
      expect(run.stdout).toContain("jan-ru/cap-tools: README.md accepted for now: has no Contents section")
      const printed = run.stdout.length - 1 - acceptedReadme.length
      expect(run.stdout.at(-1)).toBe(`${printed} finding(s)`)
```

- [ ] **Step 2: Run them to see them fail**

Run: `corepack pnpm vitest run test/Cli.test.ts`
Expected: FAIL; `acceptedReadme` is undefined and no README finding is reported.

- [ ] **Step 3: The baseline in `Repos.ts`**

Below the file's header comment add `import type { Shortfall } from "./Readme.ts"`. In `Settings`, after `agentsOptOut`:

```ts
  /**
   * What the root README fell short on when the standard came in (ADR-0046, measured 2026-12-24). `check-live` prints
   * these apart from its findings, and reports one that no longer holds, to be removed here. The list only shrinks.
   */
  readonly readmeShortfalls?: ReadonlyArray<Shortfall>
```

Add to the entries, as the last field of each (control-tower gets none):

| Repository | `readmeShortfalls` |
|---|---|
| a-bos-effect, businessglossary, infra, design-tokens | `["has no badge", "has no Contents section", "has no Documentation section"]` |
| phd-research | `["has no Contents section", "has no Documentation section"]` |
| my-svelte-app, cap-tools | `["has no Contents section"]` |
| .github | `["title is not the repository's name", "has no Documentation section"]` |
| finance-tools, syncdb | `["title is not the repository's name", "has more than 3 badges", "has no Contents section"]` |

- [ ] **Step 4: `Cli.ts`**

Import `import { compare, README, shortfalls } from "./Readme.ts"`. In the header comment, let the `check-live` item also name
each repository's `README.md` (against ADR-0046's standard). After `notChecked` add:

```ts
/**
 * Each managed repository whose README falls short on something `Repos.ts` does not accept, or no longer on something
 * it does (ADR-0046). A repository that does not exist is skipped, as in `rulesetDrift`.
 */
const readmeDrift = Effect.gen(function*() {
  const github = yield* GitHub
  const found = yield* Effect.forEach(managed, (repo) =>
    Effect.gen(function*() {
      if ((yield* github.settings(repo.name)) === undefined) return []
      const text = yield* github.file(repo.name, README)
      const now = shortfalls(text, { name: repo.name, hasCi: repo.requiredChecks.length > 0 })
      return compare(now, repo.readmeShortfalls ?? []).map((problem) => ({ repository: repo.name, problem }))
    }), { concurrency: 4 })
  return found.flat()
})

/** The README shortfalls `Repos.ts` accepts, one line per repository, which check-live prints apart from its findings. */
export const acceptedReadme: ReadonlyArray<string> = managed.flatMap((repo) =>
  (repo.readmeShortfalls ?? []).length === 0
    ? []
    : [`${OWNER}/${repo.name}: ${README} accepted for now: ${repo.readmeShortfalls!.join("; ")}`])
```

In `findings`, add `...(yield* readmeDrift)` after `...(yield* agentsDrift(policy))`. In `checkLive`, print
`[...notChecked, ...acceptedReadme]` where it prints `notChecked`.

- [ ] **Step 5: Run everything**

Run: `corepack pnpm check`. Expected: exit 0, every test passing.

- [ ] **Step 6: Commit**

```bash
git add github-config/src/Repos.ts github-config/src/Cli.ts github-config/test/Cli.test.ts
git commit -m "feat(github-config): check-live reports READMEs that drift from the standard (#203)"
```

---

### Task 3: the policy, ADR-0046, the spec and control-tower's own README

**Files:**
- Create: `docs/policies/readme.md`, `docs/adr/0046-one-standard-for-every-readme.md`
- Modify: `README.md`, `docs/adr/README.md`, `docs/governance.md`, `docs/procedures/repository.md`,
  `docs/specs/github-config.md`, `github-config/README.md`, `features.toml`, `CHANGELOG.md`
- Test: `github-config/test/Cli.test.ts`

**Interfaces:**
- Consumes from Task 1: `shortfalls`. From Task 2: the test names, which the spec cites.

- [ ] **Step 1: Write the failing test** in `test/Cli.test.ts`

Import `shortfalls` from `../src/Readme.ts` and add after `describe("control-tower's own AGENTS.md", …)`:

```ts
describe("control-tower's own README.md", () => {
  it("follows the standard, with nothing accepted", () => {
    const own = readFileSync(fileURLToPath(new URL("../../README.md", POLICY)), "utf8")
    expect(shortfalls(own, { name: "control-tower", hasCi: true })).toEqual([])
    expect(managed.find((m) => m.name === "control-tower")!.readmeShortfalls).toBeUndefined()
  })
})
```

Run: `corepack pnpm vitest run test/Cli.test.ts`. Expected: FAIL with `has no Contents section`, `has no Documentation section`.

- [ ] **Step 2: control-tower's `README.md`**

1. Replace the Metrics format and ADRs badges with the release badge; keep Validate:

   ```md
   [![Release](https://img.shields.io/github/v/release/jan-ru/control-tower?include_prereleases&sort=date)](https://github.com/jan-ru/control-tower/releases)
   ```
2. Rename `## Layout` to `## Contents`.
3. Move these rows, text unchanged, out of that table into a new `## Documentation` section directly after it, with the
   header `| Path | What it holds |`: `docs/adr/`, `docs/specs/`, `docs/vision.md`, `docs/policies/`, `docs/procedures/`,
   `docs/governance.md`, `docs/services.md`, `docs/research/`. In the `docs/policies/` row, add the
   [README standard](docs/policies/readme.md) beside the policies it names.
4. Add at the end:

   ```md
   ## License and security

   This repository has no license file. Report a vulnerability as [SECURITY.md](SECURITY.md) says.
   ```

There is no `Quick start`: control-tower runs in GitHub Actions, and `Checking` lists the commands to run by hand.

Run the test again. Expected: PASS.

- [ ] **Step 3: `docs/policies/readme.md`**

```md
# README standard

- **Status:** Draft, version 0.1, 2026-12-24
- **Governed by:** [System Control Policy](system-control.md), §4
- **Decision record:** [ADR-0046](../adr/0046-one-standard-for-every-readme.md)

A reader who opens any jan-ru repository finds the same things in the same place: what it is, whether it is healthy, what
is in it, how to start and where the documentation is.

This covers the root `README.md` of every repository that control-tower's `github-config` manages (`managed` in
`Repos.ts`). READMEs elsewhere in a repository, such as those of packages in a monorepo, are the repository's own.

## 1. What a README holds

1. **Title.** The first line is `# <name>`: the repository's name on GitHub, without the owner.
2. **Badges.** Directly under the title, three at most:
   - **CI on `main`**, only where CI runs on pushes to `main`: GitHub's workflow badge with `?branch=main`.
   - **The latest release**, where the repository makes releases. A public repository uses shields.io's
     `github/v/release` badge. shields.io cannot read a private repository, so a private one uses GitHub's badge of the
     workflow that runs on the release tag, with `?event=push`. That badge shows whether the run passed, not the version.
   - **One more** that is useful there, such as the API docs.

   No badge holds a value typed by hand that can go stale, such as a version or a count. A repository with neither CI nor
   releases needs no badge.
3. **Mission.** A few sentences after the badges and before the first section.
4. **Sections.** Four second-level headings have a fixed name and order:

   | Heading | Holds | Required |
   |---|---|---|
   | `## Contents` | what is in the repository, and where | always |
   | `## Quick start` | the fewest steps to a working state | where there is something to run |
   | `## Documentation` | where the rest is written | always |
   | `## License and security` | the license, and how to report a vulnerability | where it applies |

   A repository adds its own sections wherever they fit. Only the order of these four is fixed.

## 2. When it binds

A new repository conforms when it [joins](../procedures/repository.md). An existing README conforms when it is next
changed for another reason. No pull request is opened only to conform ([Change](../procedures/change.md), §7).

## 3. How it is checked

`github-config check-live` reads each README and reports what it falls short on. What fell short on 2026-12-24 is accepted
per repository in `Repos.ts` (`readmeShortfalls`) and printed apart. Once a README no longer falls short on an accepted
point, `check-live` reports that too, and a pull request in control-tower removes the entry. The list only shrinks.

Not checked, and left to the reviewer:

- whether a badge's value can go stale, and whether its link works;
- whether the badges are the ones named above;
- whether a repository needs a `Quick start` or a `License and security`, and whether one exists under another name, such
  as `License`.
```

- [ ] **Step 4: `docs/adr/0046-one-standard-for-every-readme.md`**

```md
---
status: Proposed
date: 2026-12-24
decision-makers: Jan-Ru Muller (sole maintainer)
---
# ADR-0046: Every repository's README follows one standard, reported centrally

- **Proposed:** 2026-12-24, with #203
- **Component:** `docs/policies/readme.md`, github-config's `Readme.ts` and `check-live`
- **Related:** [ADR-0001](0001-observe-centrally-gate-locally.md) (observe centrally, gate locally),
  [ADR-0012](0012-github-config-as-code.md) (`check-live`),
  [ADR-0045](0045-every-agents-md-carries-the-shared-rules.md) (reported the same way)

## Context

The repositories' READMEs differ in title, sections and badges. Some have no badge and some have four or five, among them
versions and counts typed by hand. The only rule was that a README states the repository's mission.

The change procedure (§7) says that each repository enforces a shared standard in its own checks. For a README that means
the same check and its own baseline in every repository, for a document whose drift does no immediate harm.

## Decision

1. **One standard, `docs/policies/readme.md`,** covers the root README of every managed repository: the title, three
   badges at most, the mission, and four section names in a fixed order, of which `Contents` and `Documentation` are
   always required.
2. **control-tower reports it; no repository gates on it.** `check-live` reads each README and lists what falls short.
   This departs from §7 on purpose, as ADR-0045 did for `AGENTS.md`.
3. **The baseline is in `Repos.ts`** (`readmeShortfalls`), per repository, and only shrinks. `check-live` reports an
   accepted shortfall that no longer holds.
4. **There is no sweep.** An existing README conforms when it is next changed for another reason.

## Consequences

- Good: a reader finds the same things in the same place, and drift is seen without a check in every repository.
- Bad: a drifted README is noticed only when someone runs `check-live`, not in the pull request that causes it.
- Bad: bringing a README up to standard takes a second, small pull request here to remove its accepted shortfalls.
- A private repository's release badge shows whether the release run passed, not the version: shields.io cannot read it.

## Alternatives considered

- **A written rule without a check.** Nothing would notice drift, which is how the differences arose.
- **A check in each repository's CI.** It costs a pull request and a baseline in every repository. It can still be added:
  the check is a pure function.
- **Free section names.** Only the title and the badges could then be checked.
```

- [ ] **Step 5: The documents around them**

- `docs/adr/README.md`, after the ADR-0045 row:
  `| ADR-0046 | Every repository's README follows one standard, reported centrally by check-live, with today's shortfalls as the baseline | Proposed | [0046-one-standard-for-every-readme.md](0046-one-standard-for-every-readme.md) |`
- `docs/governance.md`: in the map's Policies subgraph add `READ["README standard"]`; beside the `SCP` arrows add
  `SCP -->|"§4"| READ`; after the paragraph "Two of them keep lists: …" add, at the same indent, "The
  [README standard](policies/readme.md) says what every repository's README holds."
- `docs/procedures/repository.md`, Joining step 1 becomes: "**README and mission.** The repository's README follows the
  [README standard](../policies/readme.md). It states the mission in a few sentences, and the mission fits within the
  [Vision](../vision.md)." Raise the header to version 0.2, 2026-12-24.
- `features.toml`, feature `github-config`: add `"docs/adr/0046-one-standard-for-every-readme.md"` to `adrs`.
- `github-config/README.md`: a row for `src/Readme.ts` after `src/Agents.ts` ("What a repository's README falls short on
  under the [README standard](../docs/policies/readme.md)
  ([ADR-0046](../docs/adr/0046-one-standard-for-every-readme.md)), and that against the accepted baseline. Pure."); the
  `pnpm check-live` comment names README.md too.
- `CHANGELOG.md`, first item under `## [Unreleased]`, `### Added`: "**One standard for every repository's README** (#203,
  ADR-0046): `docs/policies/readme.md` fixes the title, at most three badges, the mission and four section names.
  `check-live` reports a README that falls short; what fell short on 2026-12-24 is accepted per repository in `Repos.ts`.
  control-tower's own README follows it." Under `### Changed`, the item "The README matches `sources.toml`…" ends "and the
  ADR badge counts 45"; that badge goes, so end the sentence after "design-tokens is among the public sources".

- [ ] **Step 6: The spec, `docs/specs/github-config.md`**

- Decision records: add ADR-0046 (the README standard). Code: add `src/Readme.ts`.
- Decisions, after "One shared block in every `AGENTS.md`": "**One standard for every root README** (ADR-0046,
  [`docs/policies/readme.md`](../policies/readme.md)): `check-live` reports what a README falls short on. What fell short
  on 2026-12-24 is accepted per repository (`readmeShortfalls`), printed apart and not counted; one that no longer holds
  is a finding."
- Commands, the `check-live` row: also a README that falls short of the standard.
- A new part `### The README standard` after `### The shared AGENTS.md`. State each behaviour in the present tense, each
  followed by the full citation in the form the file uses, so that every test below is cited:
  - `github-config/test/Readme.test.ts::shortfalls::…`, all eleven tests of Task 1;
  - `github-config/test/Readme.test.ts::compare::…`, all three;
  - `github-config/test/Cli.test.ts::check-live::…`, the three of Task 2;
  - `github-config/test/Cli.test.ts::accepted README shortfalls::lists each repository that has some, on one line, and no other`;
  - `github-config/test/Cli.test.ts::control-tower's own README.md::follows the standard, with nothing accepted`.
- Out of scope: what the policy lists as not checked.

- [ ] **Step 7: Run every check**

In `github-config/`: `corepack pnpm check`, expected exit 0. In the root: `git add -A && python3 scripts/features.py`,
expected `OK` with `untested: 0`; `python3 -m unittest discover -s scripts`, expected OK. Every relative link added resolves
to a file that exists.

- [ ] **Step 8: Commit**

```bash
git add -A
git commit -m "docs: one standard for every README, ADR-0046; control-tower's follows it (#203)"
```

---

## Closing (the controller, not a subagent)

- [ ] Compare the baseline with the eleven live READMEs, using `shortfalls` and `compare` on fresh copies. Until the merge,
      control-tower's live README is the only one that differs.
- [ ] Final review of the whole branch; fix what it finds; gitleaks.
- [ ] `git rm docs/designs/203-readme-standard.md docs/designs/203-readme-standard-plan.md` and commit.
- [ ] Push, open the pull request with `Closes #203`, move the issue to In review.
- [ ] Last commit before the merge: ADR-0046 `Accepted`, in its front matter and the index, with an **Accepted:** line that
      names the pull request. The owner merges.
