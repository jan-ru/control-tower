# Shared AGENTS.md Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** The rules that hold in every jan-ru repository are written once, in `docs/policies/agents.md`. `github-config agents <checkout>` splices them into a checkout's `AGENTS.md` as a marked block, and `github-config check-live` reports any repository whose block, `AGENTS.md` or `CLAUDE.md` link has drifted.

**Architecture:**
- `github-config/src/Agents.ts` holds the pure part: build the block from the policy, read a block out of a file, splice a block into a file, and compare what a repository has with what it should have.
- `GitHub.ts` gains one read: what a root path is in the git tree (missing, file or symlink, with the link's target). The contents API follows symlinks, so it cannot tell.
- `Cli.ts` gains the `agents` command and an `agentsDrift` step in `check-live`.
- `Repos.ts` gains an optional `agentsOptOut` reason.

**Tech Stack:** TypeScript 7, Effect 4.2.0 (`effect/cli`, `FileSystem`), Vitest 5 with `@effect/vitest`. Node 24 LTS, pnpm via corepack.

**Spec:** the design is the description of jan-ru/control-tower#197 (an epic, so the design lives in the issue, not a file; `docs/procedures/change.md`). This plan implements its sub-issue #198.

## Global Constraints

- **Node 24 LTS.** On this machine run `export PATH=/opt/homebrew/opt/node@24/bin:$PATH` before any `pnpm` or `node` call. The default `node` is 26 and must not be used.
- **Install** in the worktree once: `cd github-config && corepack pnpm install --frozen-lockfile`. Never add or upgrade a dependency.
- **Gate:** `corepack pnpm check` (typecheck with Effect diagnostics, knip, vitest) must pass in `github-config/` after every task.
- **Repo checks:**
  - `python3.14 -m unittest discover -s scripts` and `python3.14 scripts/features.py --root .` must pass at the repo root after every task.
  - Before `features.py` runs, `git add` every new file, because it reads the index.
- **ADR number:** ADR-0045. ADR-0044 is taken on main.
- **Markers, byte for byte:**
  - opening: `<!-- shared: generated from jan-ru/control-tower docs/policies/agents.md; edit it there, not here -->`
  - closing: `<!-- /shared -->`
- **Links in `docs/policies/agents.md`** are full URLs (`https://github.com/jan-ru/control-tower/blob/main/...`), because the text is copied into other repositories.
- **Read-only:** `check-live` only reads GitHub. CI runs only offline tests (ADR-0012 §5). Tests never touch the network: GitHub is a fake layer, and a filesystem test uses a temp directory.
- **Style:**
  - follow the existing modules: a doc comment at the top of each file;
  - pure functions in their own module;
  - `ReadonlyArray`;
  - findings as `{ repository, problem }` (`Security.Finding`);
  - one-line errors through `stop`.
- **Commits** end with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
- **Privacy:** no email address and no secret anywhere in code, tests or docs.

---

### Task 1: The policy text and ADR-0045

**Files:**
- Create: `docs/policies/agents.md`
- Create: `docs/adr/0045-every-agents-md-carries-the-shared-rules.md`
- Modify: `docs/adr/README.md` (one table row after ADR-0044)
- Modify: `features.toml` only if `features.py` reports either new file as unowned

**Interfaces:**
- Produces: `docs/policies/agents.md`. Its first `# ` heading line, and everything above it, is **not** copied; everything below it is the block's body. Task 2's `block()` relies on that.

- [ ] **Step 1: Write `docs/policies/agents.md`** with exactly this content:

```markdown
<!-- The source of the shared block at the top of every repository's AGENTS.md (ADR-0045). Everything below the
     title is copied by `github-config agents <checkout>`; `github-config check-live` reports a copy that differs. -->
# Shared agent instructions

These rules hold in every jan-ru repository. They are a floor: this repository's own rules, below this block, may be
stricter but never weaker. Each rule cites its source; read it there when a case is unclear.

1. **Changes follow the [change procedure](https://github.com/jan-ru/control-tower/blob/main/docs/procedures/change.md).**
   Working documents (designs and plans) go in `docs/designs/`, never `docs/superpowers/`, and are removed in the build
   pull request before it is merged.
2. **Plans run subagent-driven.** Once an implementation plan is written and committed, start it with
   superpowers:subagent-driven-development; do not offer the "subagent-driven or inline" choice. Run a plan inline
   only when the owner asks. An agent without those skills skips this rule.
3. **Work on a branch and open a pull request; only the owner merges.** The only approvals given in advance are the
   [delegations](https://github.com/jan-ru/control-tower/blob/main/docs/policies/delegations.md). `gh pr merge --auto`
   is never used.
4. **Runtimes.** Node: LTS only, on the line the repository pins (`engines`, `.nvmrc`, CI, `@types/node`), and never a
   Dependabot major bump of `@types/node` on its own. Python: 3.14 or newer, and never a pin lowered below 3.14.
   Changing a line is one pull request that moves every pin together. A repository still on an older version is
   reported, not worked around.
5. **Every tracked file belongs to a feature in `features.toml`, and a spec says what the code does now:** present
   tense, each statement ending in the tests that prove it, or `untested`
   ([ADR-0016](https://github.com/jan-ru/control-tower/blob/main/docs/adr/0016-feature-registry.md)).
6. **A new convention binds new code only.** Existing code is brought under it when it is changed for another reason;
   a pull request whose only motive is conformance is not opened
   ([ADR-0045](https://github.com/jan-ru/control-tower/blob/main/docs/adr/0045-every-agents-md-carries-the-shared-rules.md)).
7. **A changed decision is a new ADR that supersedes the old one,** never an edit to it; the superseded ADR is kept
   for its reasoning ([ADR-0045](https://github.com/jan-ru/control-tower/blob/main/docs/adr/0045-every-agents-md-carries-the-shared-rules.md)).
8. **Every suppression or allowlist entry carries its reason:** a lint or type ignore, a scanner's false positive, an
   unused-dependency exception
   ([ADR-0045](https://github.com/jan-ru/control-tower/blob/main/docs/adr/0045-every-agents-md-carries-the-shared-rules.md)).
9. **Confidential and Secret information never enters a repository, a log or a printout**
   ([Information Protection Policy](https://github.com/jan-ru/control-tower/blob/main/docs/policies/information-protection.md)
   §4–5): personal data (names, email addresses, IBANs, students' and clients' data) as much as secrets. That holds for
   commits, branches, pull request and issue text, test fixtures (use made-up data) and allowlists, where a false
   positive's entry never contains a real value. A log shows a person only as a keyed hash. A leak is handled by §9:
   a secret is revoked at once, and the incident's issue never repeats the content.
10. **Nothing about the owner or a client goes to an outside service** unless the owner asks (§7). Credentials come
    from Bitwarden through the owner: an agent never searches dotfiles, `.env` or token files for them, and hands the
    step that needs them to the owner.
11. **Read a file before overwriting it;** if it has content, edit it in place.
```

- [ ] **Step 2: Write ADR-0045.** Copy the front matter and header style of `docs/adr/0044-finance-courses-is-not-backed-up-off-the-machine.md` (status `Proposed`, today's date, the same `decision-makers` line). Title: `# ADR-0045: Every repository's AGENTS.md carries the shared rules, generated from one policy here`. Sections:
  - **Header bullets:**
    - `Proposed: 2026-12-22, with #198 (epic #197)`;
    - `Component: docs/policies/agents.md, github-config's Agents.ts, agents command and check-live`;
    - `Related: ADR-0012 (generated shared files, check-live), ADR-0020 (main.json, generated the same way), ADR-0016`.
  - **Context:**
    - the rules lived in one machine's `~/.claude/CLAUDE.md`, which cloud sessions, other machines and agents in GitHub Actions never see;
    - finance-tools' and my-svelte-app's `AGENTS.md` restate parts of them in different words;
    - Claude Code reads `CLAUDE.md` and pi reads `AGENTS.md`, hence one file under two names.
  - **Decision** (numbered):
    1. The rules that hold in every repository are written once, in `docs/policies/agents.md`.
    2. Every managed, unarchived repository's root `AGENTS.md` carries them as a block between the two markers, first after the title. A repository's own rules follow and may be stricter, never weaker.
    3. `CLAUDE.md` is a symlink to `AGENTS.md`.
    4. `github-config agents <checkout>` writes the block. A copy reaches a repository by a pull request there.
    5. `check-live` reports a missing file, a missing or broken block, a block that differs, and a `CLAUDE.md` that is not a link to `AGENTS.md`.
    6. A repository may opt out with a reason in `Repos.ts` (`agentsOptOut`); `check-live` names it as not checked.
    7. Three rules that so far held only in finance-tools are adopted account-wide, and the policy cites this ADR for them: a new convention binds new code only (finance-tools ADR-083), a changed decision is a new ADR that supersedes the old one, and every suppression carries its reason.
    8. Nested `AGENTS.md` or `CLAUDE.md` files are the repository's own and are not checked.
  - **Consequences:**
    - Good: one edit here reaches every agent in every repository.
    - Bad: each change to the policy needs one pull request per repository.
    - Machine-only preferences stay in `~/.claude/CLAUDE.md`.
  - **Alternatives considered:**
    - a separate file imported with `@path`: other agents see only a link;
    - generating the whole `AGENTS.md` here: a repository's guards would be edited away from the code they cite;
    - symlinks only on the owner's machine: cloud and CI agents miss the rules.

- [ ] **Step 3: Add the README row** under ADR-0044 in `docs/adr/README.md`, in the same format:
  `| ADR-0045 | Every repository's AGENTS.md carries the shared rules, generated from one policy here | Proposed | [0045-every-agents-md-carries-the-shared-rules.md](0045-every-agents-md-carries-the-shared-rules.md) |`

- [ ] **Step 4: Run the repo checks**

Run: `git add docs && python3.14 -m unittest discover -s scripts && python3.14 scripts/features.py --root .`
Expected: OK. If `features.py` names a new file as unowned, add it to the feature whose `code` already holds `docs/policies/*` or `docs/adr/*`. Find that with `grep -n 'docs/policies\|docs/adr' features.toml`. If an ADR test such as `test_validate.py` or the overview's ADR themes requires a new accepted ADR to have a theme, note that it applies only once the ADR is Accepted; `Proposed` needs nothing more. Re-run until OK.

- [ ] **Step 5: Commit**

```bash
git add docs features.toml
git commit -m "docs: the shared agent policy and ADR-0045 (#198)"
```

---

### Task 2: `Agents.ts`: block, read, splice

**Files:**
- Create: `github-config/src/Agents.ts`
- Test: `github-config/test/Agents.test.ts`

**Interfaces:**
- Produces (exact):

```ts
export const OPEN = "<!-- shared: generated from jan-ru/control-tower docs/policies/agents.md; edit it there, not here -->"
export const CLOSE = "<!-- /shared -->"
export const FILE = "AGENTS.md"
export const LINK = "CLAUDE.md"
/** The block for `policy` (the text of docs/policies/agents.md): OPEN, the policy below its first `# ` line, trimmed, CLOSE; ends in "\n". */
export const block: (policy: string) => string
export type Read =
  | { readonly kind: "none" }
  | { readonly kind: "block"; readonly text: string }      // text = from the OPEN line through the CLOSE line, plus "\n"
  | { readonly kind: "broken"; readonly problem: string }
export const read: (text: string) => Read
export type Spliced = { readonly ok: true; readonly text: string } | { readonly ok: false; readonly problem: string }
export const splice: (existing: string | undefined, block: string) => Spliced
```

Semantics:
- **Markers:**
  - a line is the opening marker when it starts with `<!-- shared:`, and the closing marker when, trimmed, it equals `CLOSE`;
  - `read` counts both: 0 and 0 gives `none`; exactly 1 and 1 with the opening first gives `block`;
  - otherwise `broken`, with the problem:
    - `has an opening marker without its closing one`, when there are more opening markers than closing ones;
    - `has a closing marker without its opening one`, when there are more closing markers, or the closing one comes first;
    - `has more than one shared block`, when the counts are equal and above 1.
- **`splice`:**
  - `undefined` gives `# AGENTS.md\n\n` + block + `\n## This repository\n`;
  - `none`: insert after the first line that starts with `# `, as heading line, blank line, block, blank line, then the rest with its leading blank lines dropped. With no such heading, insert at the top as block, blank line, rest;
  - `block`: replace exactly the old block's lines (OPEN through CLOSE) with the new block, leaving everything around them byte-identical;
  - `broken`: `{ ok: false, problem }`.
- **Idempotent:** `splice(splice(x).text, b)` equals `splice(x)` for every case.

- [ ] **Step 1: Write the failing tests** in `github-config/test/Agents.test.ts`:

```ts
/** The shared block: built from the policy, read out of an AGENTS.md, spliced into one. */
import { describe, expect, it } from "vitest"
import { block, CLOSE, OPEN, read, splice } from "../src/Agents.ts"

const POLICY = "<!-- source note -->\n# Shared agent instructions\n\nThese rules hold.\n\n1. **One.**\n"
const B = block(POLICY)
const ok = (s: ReturnType<typeof splice>) => {
  if (!s.ok) throw new Error(s.problem)
  return s.text
}

describe("block", () => {
  it("is the policy below its title, between the markers", () => {
    expect(B).toBe(`${OPEN}\nThese rules hold.\n\n1. **One.**\n${CLOSE}\n`)
  })
})

describe("read", () => {
  it("finds no block in a file without markers", () => {
    expect(read("# AGENTS.md\n\nown rules\n")).toEqual({ kind: "none" })
  })
  it("returns the block from its opening line through its closing line", () => {
    expect(read(`# AGENTS.md\n\n${B}\n## Own\n`)).toEqual({ kind: "block", text: B })
  })
  it("calls an opening marker without its closing one broken", () => {
    expect(read(`# A\n${OPEN}\nx\n`)).toEqual({ kind: "broken", problem: "has an opening marker without its closing one" })
  })
  it("calls a closing marker without its opening one broken", () => {
    expect(read(`# A\n${CLOSE}\n${OPEN}\n`)).toEqual({ kind: "broken", problem: "has a closing marker without its opening one" })
  })
  it("calls two blocks broken", () => {
    expect(read(`${B}${B}`)).toEqual({ kind: "broken", problem: "has more than one shared block" })
  })
})

describe("splice", () => {
  it("creates an AGENTS.md with the block and an empty section when there is none", () => {
    expect(ok(splice(undefined, B))).toBe(`# AGENTS.md\n\n${B}\n## This repository\n`)
  })
  it("puts the block right after the title of a file without one", () => {
    expect(ok(splice("# AGENTS.md\n\n## Own\n\nrule\n", B))).toBe(`# AGENTS.md\n\n${B}\n## Own\n\nrule\n`)
  })
  it("puts the block at the top of a file without a title", () => {
    expect(ok(splice("rule\n", B))).toBe(`${B}\nrule\n`)
  })
  it("replaces only the old block, leaving the rest byte for byte", () => {
    const old = `# AGENTS.md\n\nintro\n${OPEN}\nold text\n${CLOSE}\n\n## Own\n`
    expect(ok(splice(old, B))).toBe(`# AGENTS.md\n\nintro\n${B}\n## Own\n`)
  })
  it("refuses a file whose block is broken, naming the problem", () => {
    expect(splice(`# A\n${OPEN}\n`, B)).toEqual({ ok: false, problem: "has an opening marker without its closing one" })
  })
  it("changes nothing the second time", () => {
    for (const start of [undefined, "# AGENTS.md\n\n## Own\n", "rule\n"]) {
      const once = ok(splice(start, B))
      expect(ok(splice(once, B))).toBe(once)
    }
  })
})
```

- [ ] **Step 2: Run them and see them fail**

Run: `cd github-config && corepack pnpm vitest run test/Agents.test.ts`
Expected: FAIL, because `../src/Agents.ts` cannot be resolved.

- [ ] **Step 3: Implement `github-config/src/Agents.ts`**

```ts
/**
 * The shared block at the top of every repository's AGENTS.md (ADR-0045): built from
 * docs/policies/agents.md, read out of a file, and spliced into one. Pure.
 *
 * The block runs from the line that opens with `<!-- shared:` through the line `<!-- /shared -->`.
 * Everything outside it is the repository's own and is never touched.
 */

export const OPEN = "<!-- shared: generated from jan-ru/control-tower docs/policies/agents.md; edit it there, not here -->"
export const CLOSE = "<!-- /shared -->"
/** The file that carries the block, and the name every other agent reads it under (a symlink). */
export const FILE = "AGENTS.md"
export const LINK = "CLAUDE.md"

const isOpen = (line: string) => line.startsWith("<!-- shared:")
const isClose = (line: string) => line.trim() === CLOSE

/** The block for `policy`: the policy below its first `# ` line, trimmed, between the markers. */
export const block = (policy: string): string => {
  const lines = policy.split("\n")
  const title = lines.findIndex((line) => line.startsWith("# "))
  const body = lines.slice(title + 1).join("\n").trim()
  return `${OPEN}\n${body}\n${CLOSE}\n`
}

export type Read =
  | { readonly kind: "none" }
  | { readonly kind: "block"; readonly text: string }
  | { readonly kind: "broken"; readonly problem: string }

/** Where the block is, as line indexes, or why there is none to use. */
const locate = (lines: ReadonlyArray<string>):
  | { readonly kind: "none" }
  | { readonly kind: "block"; readonly from: number; readonly to: number }
  | { readonly kind: "broken"; readonly problem: string } => {
  const opens = lines.flatMap((line, i) => (isOpen(line) ? [i] : []))
  const closes = lines.flatMap((line, i) => (isClose(line) ? [i] : []))
  if (opens.length === 0 && closes.length === 0) return { kind: "none" }
  if (opens.length > closes.length) return { kind: "broken", problem: "has an opening marker without its closing one" }
  if (closes.length > opens.length || closes[0]! < opens[0]!) {
    return { kind: "broken", problem: "has a closing marker without its opening one" }
  }
  if (opens.length > 1) return { kind: "broken", problem: "has more than one shared block" }
  return { kind: "block", from: opens[0]!, to: closes[0]! }
}

export const read = (text: string): Read => {
  const lines = text.split("\n")
  const at = locate(lines)
  return at.kind === "block" ? { kind: "block", text: `${lines.slice(at.from, at.to + 1).join("\n")}\n` } : at
}

export type Spliced = { readonly ok: true; readonly text: string } | { readonly ok: false; readonly problem: string }

/** `existing` with `shared` in place of its block, or after its title, or a new AGENTS.md when there is none. */
export const splice = (existing: string | undefined, shared: string): Spliced => {
  if (existing === undefined) return { ok: true, text: `# AGENTS.md\n\n${shared}\n## This repository\n` }
  const lines = existing.split("\n")
  const at = locate(lines)
  if (at.kind === "broken") return { ok: false, problem: at.problem }
  const sharedLines = shared.replace(/\n$/, "").split("\n")
  if (at.kind === "block") {
    return { ok: true, text: [...lines.slice(0, at.from), ...sharedLines, ...lines.slice(at.to + 1)].join("\n") }
  }
  const title = lines.findIndex((line) => line.startsWith("# "))
  const rest = lines.slice(title + 1)
  const firstContent = rest.findIndex((line) => line.trim() !== "")
  const tail = (firstContent === -1 ? [] : rest.slice(firstContent)).join("\n")
  const head = title === -1 ? "" : `${lines[title]}\n\n`
  return { ok: true, text: `${head}${shared}\n${tail}` }
}
```

Note for the implementer: check the replace-block case against the test that expects `` `# AGENTS.md\n\nintro\n${B}\n## Own\n` ``. The old file has a blank line after `CLOSE`, and so does the result, because `B` ends in `\n` and is followed by the old `\n## Own`. If a test fails on whitespace, fix the code, not the test. The tests state the contract.

- [ ] **Step 4: Run the tests and the gate**

Run: `corepack pnpm vitest run test/Agents.test.ts && corepack pnpm check`
Expected: all pass. knip may flag `FILE` or `LINK` as unused exports until Task 4; if it does, finish Task 4 before committing, or keep them and commit when knip passes.

- [ ] **Step 5: Commit**

```bash
git add github-config/src/Agents.ts github-config/test/Agents.test.ts
git commit -m "feat(github-config): build, read and splice the shared AGENTS.md block (#198)"
```

---

### Task 3: Comparing a repository with the policy; reading what `CLAUDE.md` is

**Files:**
- Modify: `github-config/src/Agents.ts` (add `Entry`, `problems`)
- Modify: `github-config/src/GitHub.ts` (add `entryOf` and the reader's `entry`)
- Modify: `github-config/test/Cli.test.ts` (the `conforming` fake gets `entry`)
- Test: `github-config/test/Agents.test.ts`, `github-config/test/GitHub.test.ts`

**Interfaces:**
- Consumes: `block`, `read`, `FILE`, `LINK` from Task 2.
- Produces (exact):

```ts
// Agents.ts
export type Entry =
  | { readonly kind: "missing" }
  | { readonly kind: "file" }
  | { readonly kind: "link"; readonly target: string }
  | { readonly kind: "other" }
/** What is wrong with a repository's AGENTS.md (its text, or undefined) and CLAUDE.md (its entry), against `shared`. */
export const problems: (agents: string | undefined, claude: Entry, shared: string) => ReadonlyArray<string>

// GitHub.ts
/** The entry for the root path `path` in a GET /git/trees answer; a link's target is read separately. */
export const entryOf: (tree: unknown, path: string) =>
  { readonly kind: "missing" } | { readonly kind: "file" } | { readonly kind: "link"; readonly sha: string } | { readonly kind: "other" }
// Reader gains:
readonly entry: (repo: string, path: string) => Effect.Effect<Entry, GitHubError>
```

`problems` returns these exact strings, in this order:
- `AGENTS.md` undefined: `AGENTS.md is missing`;
- `read` broken: `AGENTS.md ${problem}`;
- `read` none: `AGENTS.md has no shared block`;
- block that is not `shared`: `AGENTS.md's shared block differs from docs/policies/agents.md (first at line N)`. N is the 1-based line within the block where the two first differ, or the shorter one's length + 1;
- `claude` missing: `CLAUDE.md is missing; it should be a link to AGENTS.md`;
- `claude` a file: `CLAUDE.md is a file, not a link to AGENTS.md`;
- a link whose target is not `AGENTS.md`: `CLAUDE.md links to ${target}, not AGENTS.md`;
- other: `CLAUDE.md is not a link to AGENTS.md`.

`entryOf`:
- `tree.tree` is an array of `{ path, mode, type, sha }`;
- mode `120000` is a link, `100644` or `100755` a file, anything else `other`;
- no entry means missing;
- a malformed answer (no `tree` array) means missing.

The live `entry` does this:
- reads `GET /repos/{owner}/{repo}/git/trees/HEAD` (the default branch; not recursive, so only root paths, which is all that is needed);
- for a link, reads `GET /repos/{owner}/{repo}/git/blobs/{sha}` with accept `application/vnd.github.raw`, whose body is the link's target (checked by hand: finance-tools' `CLAUDE.md` gives `AGENTS.md`), and trims it;
- returns missing on a 404 or 409 tree (an empty repository), and fails with `refused(...)` on any other error.

- [ ] **Step 1: Write the failing tests.** Append to `test/Agents.test.ts`:

```ts
import { problems } from "../src/Agents.ts"

const LINKED = { kind: "link", target: "AGENTS.md" } as const
const GOOD = `# AGENTS.md\n\n${B}\n## Own\n`

describe("problems", () => {
  it("finds none when the block matches and CLAUDE.md links to AGENTS.md", () => {
    expect(problems(GOOD, LINKED, B)).toEqual([])
  })
  it("reports a missing AGENTS.md and a missing CLAUDE.md", () => {
    expect(problems(undefined, { kind: "missing" }, B)).toEqual([
      "AGENTS.md is missing",
      "CLAUDE.md is missing; it should be a link to AGENTS.md"
    ])
  })
  it("reports a file without the block, and a broken one", () => {
    expect(problems("# AGENTS.md\n", LINKED, B)).toEqual(["AGENTS.md has no shared block"])
    expect(problems(`${OPEN}\n`, LINKED, B)).toEqual(["AGENTS.md has an opening marker without its closing one"])
  })
  it("reports a block that differs, with the first line that does", () => {
    const drifted = GOOD.replace("1. **One.**", "1. **Uno.**")
    expect(problems(drifted, LINKED, B)).toEqual([
      "AGENTS.md's shared block differs from docs/policies/agents.md (first at line 4)"
    ])
  })
  it("reports a CLAUDE.md that is a file, links elsewhere, or is neither", () => {
    expect(problems(GOOD, { kind: "file" }, B)).toEqual(["CLAUDE.md is a file, not a link to AGENTS.md"])
    expect(problems(GOOD, { kind: "link", target: "docs/x.md" }, B)).toEqual(["CLAUDE.md links to docs/x.md, not AGENTS.md"])
    expect(problems(GOOD, { kind: "other" }, B)).toEqual(["CLAUDE.md is not a link to AGENTS.md"])
  })
})
```

Append to `test/GitHub.test.ts`, adding `entryOf` to its existing import from `../src/GitHub.ts`:

```ts
describe("entryOf", () => {
  // Recorded from GET /repos/jan-ru/finance-tools/git/trees/HEAD on 2026-12-22, cut to three entries.
  const tree = {
    tree: [
      { path: "AGENTS.md", mode: "100644", type: "blob", sha: "f16eb95cda7c688e7e78c556038552daf8161d4f" },
      { path: "CLAUDE.md", mode: "120000", type: "blob", sha: "47dc3e3d863cfb5727b87d785d09abf9743c0a72" },
      { path: "docs", mode: "040000", type: "tree", sha: "0000000000000000000000000000000000000000" }
    ]
  }
  it("tells a link from a file by its mode, as the contents API cannot", () => {
    expect(entryOf(tree, "CLAUDE.md")).toEqual({ kind: "link", sha: "47dc3e3d863cfb5727b87d785d09abf9743c0a72" })
    expect(entryOf(tree, "AGENTS.md")).toEqual({ kind: "file" })
  })
  it("calls a directory other, and a path that is not there missing", () => {
    expect(entryOf(tree, "docs")).toEqual({ kind: "other" })
    expect(entryOf(tree, "GEMINI.md")).toEqual({ kind: "missing" })
    expect(entryOf({}, "CLAUDE.md")).toEqual({ kind: "missing" })
  })
})
```

- [ ] **Step 2: Run them and see them fail**

Run: `corepack pnpm vitest run test/Agents.test.ts test/GitHub.test.ts`
Expected: FAIL, because `problems` and `entryOf` are not exported.

- [ ] **Step 3: Implement**
  - **In `Agents.ts`:** add `Entry` and `problems`. Compute the differing line by splitting both blocks on `"\n"` and taking the first index where they differ, plus 1.
  - **In `GitHub.ts`:**
    - add `entryOf`;
    - add `readonly entry: (repo: string, path: string) => Effect.Effect<Entry, GitHubError>` to `Reader`, with a doc comment saying the contents API follows a symlink and reports its target as a file, so the git tree is read;
    - implement it in `live` with the existing `get`, `text` and `refused` helpers, as described above;
    - import `type Entry` from `./Agents.ts`.
  - **In `test/Cli.test.ts`:** add `entry: () => Effect.succeed({ kind: "link", target: "AGENTS.md" } as const)` to `conforming`, so every fake reader still type-checks.

- [ ] **Step 4: Run the gate**

Run: `corepack pnpm check`
Expected: all pass.

- [ ] **Step 5: Commit**

```bash
git add github-config/src github-config/test
git commit -m "feat(github-config): compare a repository's AGENTS.md and CLAUDE.md with the policy (#198)"
```

---

### Task 4: `check-live` reports AGENTS.md drift; `Repos.ts` opt-out

**Files:**
- Modify: `github-config/src/Repos.ts` (add `agentsOptOut?: string` to `Settings`, with a doc comment; no repository sets it)
- Modify: `github-config/src/Cli.ts` (`POLICY`, `readPolicy`, `agentsDrift`, `notChecked`, and `findings` becomes a function of the policy text)
- Test: `github-config/test/Cli.test.ts`

**Interfaces:**
- Consumes: `block`, `problems`, `FILE`, `LINK` (Agents.ts) and `Reader.entry` (Task 3).
- Produces (exact):

```ts
// Cli.ts
/** docs/policies/agents.md, found from this file so it works from any directory. */
export const POLICY: URL = new URL("../../docs/policies/agents.md", import.meta.url)
/** The findings of check-live for the policy text `policy`, without printing them. */
export const findings: (policy: string) => Effect.Effect<ReadonlyArray<Security.Finding>, GitHubError, GitHub>
/** The repositories that opted out of the shared block, as lines check-live prints apart from its findings. */
export const notChecked: ReadonlyArray<string>   // `${OWNER}/${name}: AGENTS.md not checked: ${reason}`
```

Behaviour:
- **`agentsDrift(policy)`:** for each managed repository without `agentsOptOut`, skip it when `github.settings` is `undefined`, as `rulesetDrift` does. Otherwise:
  - read `github.file(repo, "AGENTS.md")` and `github.entry(repo, "CLAUDE.md")`;
  - map `problems(agents, claude, block(policy))` to `{ repository, problem }`;
  - use concurrency 4.
- **`findings(policy)`:** the existing list, followed by `...(yield* agentsDrift(policy))`.
- **The `check-live` command:**
  - reads the policy with `FileSystem.readFileString(fileURLToPath(POLICY))` before `withGitHub`. A missing file stops with `error: cannot read docs/policies/agents.md` and exit 1;
  - prints each `notChecked` line before the findings;
  - otherwise behaves as before.
- **Existing tests** call `run(reader)`. Change that helper to `findings(POLICY_TEXT).pipe(...)` with `const POLICY_TEXT = "# P\n\nrule\n"`, and give `conforming.file` a branch that returns `` `# AGENTS.md\n\n${block(POLICY_TEXT)}\n## Own\n` `` for `AGENTS.md`, so the existing "finds nothing" test still finds nothing.

- [ ] **Step 1: Write the failing tests** in `test/Cli.test.ts` (inside `describe("check-live", ...)`), after updating `run` and `conforming` as described:

```ts
  it.effect("reports a repository whose AGENTS.md has no block and whose CLAUDE.md is a file", () =>
    Effect.gen(function*() {
      const found = yield* run({
        ...conforming,
        file: (repo, path) => (repo === "syncdb" && path === "AGENTS.md" ? Effect.succeed("# AGENTS.md\n") : conforming.file(repo, path)),
        entry: (repo) => Effect.succeed(repo === "syncdb" ? { kind: "file" } as const : { kind: "link", target: "AGENTS.md" } as const)
      })
      expect(found).toEqual([
        { repository: "syncdb", problem: "AGENTS.md has no shared block" },
        { repository: "syncdb", problem: "CLAUDE.md is a file, not a link to AGENTS.md" }
      ])
    }))

  it.effect("does not read the AGENTS.md of a repository that does not exist", () =>
    Effect.gen(function*() {
      const asked: Array<string> = []
      yield* run({
        ...conforming,
        settings: (repo) => Effect.succeed(repo === "syncdb" ? undefined : liveOf(repo)),
        entry: (repo, path) => (asked.push(`${repo}/${path}`), conforming.entry(repo, path))
      })
      expect(asked).not.toContain("syncdb/CLAUDE.md")
    }))
```

Add to `describe("the check-live command", ...)`: the existing 404 test must still pass, and every repository answering 404 must still be reported only as missing. `agentsDrift` skips them because `settings` is `undefined`. Add one assertion to that test: `expect(run.stdout.some((l) => l.includes("AGENTS.md"))).toBe(false)`.

Add a test for `notChecked` in a new `describe("agents opt-out", ...)`: `expect(notChecked).toEqual([])`, since no repository opts out today. Add a `Settings.test.ts`-style assertion that each `agentsOptOut`, where set, is a non-empty string: `managed.every((r) => r.agentsOptOut === undefined || r.agentsOptOut.trim() !== "")`.

- [ ] **Step 2: Run them and see them fail**

Run: `corepack pnpm vitest run test/Cli.test.ts`
Expected: FAIL. `findings` is not a function of the policy yet, and `notChecked` is not exported.

- [ ] **Step 3: Implement** as described, in `Repos.ts` and `Cli.ts`. Update `Cli.ts`'s top doc comment: `check-live` also reads each repository's `AGENTS.md` and what its `CLAUDE.md` is, against `docs/policies/agents.md`.

- [ ] **Step 4: Run the gate**

Run: `corepack pnpm check`
Expected: all pass.

- [ ] **Step 5: Commit**

```bash
git add github-config/src github-config/test
git commit -m "feat(github-config): check-live reports AGENTS.md and CLAUDE.md drift (#198)"
```

---

### Task 5: The `agents <checkout>` command

**Files:**
- Modify: `github-config/src/Cli.ts` (the `agents` command, registered in `Command.withSubcommands`)
- Modify: `github-config/package.json` (script `"agents": "node src/bin.ts agents"`)
- Test: `github-config/test/Cli.test.ts`

**Interfaces:**
- Consumes: `POLICY`, `block`, `splice`, `FILE`, `LINK`.
- Produces: the subcommand `agents`, with one positional argument, `checkout` (a directory path).

Behaviour, in this order. Nothing is written until every check has passed:
1. **The checkout:** if `<checkout>/.git` does not exist (`fs.exists`), stop with `error: <checkout> is not a git checkout` and exit 1.
2. **The policy:** read it as in Task 4, with the same error.
3. **`CLAUDE.md`:**
   - try `fs.readLink(<checkout>/CLAUDE.md)`;
   - if it succeeds with `AGENTS.md`, fine;
   - if it succeeds with anything else, stop with `error: CLAUDE.md links to <target>, not AGENTS.md`;
   - if it fails and `fs.exists` is true, it is a file: stop with `error: CLAUDE.md is a separate file; merge it into AGENTS.md by hand first`;
   - if it doesn't exist, mark it to create.
4. **`AGENTS.md`:** read it if it exists. `splice(existing, block(policy))`; on `ok: false` stop with `error: AGENTS.md <problem>`.
5. **Write:**
   - write `AGENTS.md` and print `wrote <checkout>/AGENTS.md`, or `<checkout>/AGENTS.md is up to date` when the text is unchanged (then don't write);
   - if marked, `fs.symlink("AGENTS.md", <checkout>/CLAUDE.md)` and print `linked <checkout>/CLAUDE.md -> AGENTS.md`.

The positional argument comes from `effect/cli`'s `Argument`. Check the installed `.d.ts` (`node_modules/effect/dist/cli/Argument.d.ts`, or wherever `Argument` lives in 4.2.0) for the exact constructor, `Argument.directory` or `Argument.string`, rather than guessing.

- [ ] **Step 1: Write the failing tests.** Add a `describe("the agents command", ...)` that:
  - makes a temp directory per test with `fs.makeTempDirectoryScoped()` from `FileSystem` (inside `Effect.scoped`), creates `.git` in it with `fs.makeDirectory`;
  - runs `Command.runWith(cli, { version: "0.1.0" })(["agents", dir])` with the stdout and stderr capture and `NodeServices.layer`, as the existing `checkLive` helper does;
  - asserts each case:
    - **empty checkout:** afterwards `AGENTS.md` equals `splice(undefined, block(policy)).text`, where `policy` is the real `docs/policies/agents.md` read with `fs.readFileString(fileURLToPath(POLICY))`; `fs.readLink(dir/CLAUDE.md)` is `AGENTS.md`; the exit code is unset or 0;
    - **run twice:** the second run prints `… is up to date` and leaves the text unchanged;
    - **existing `AGENTS.md` with its own rules:** the rules are kept below the block;
    - **`CLAUDE.md` as a separate file:** exit 1, the one-line error, and `AGENTS.md` is not created;
    - **broken `AGENTS.md` (opening marker only):** exit 1, `error: AGENTS.md has an opening marker without its closing one`, and the file is unchanged;
    - **no `.git`:** exit 1, `error: <dir> is not a git checkout`.

- [ ] **Step 2: Run them and see them fail**

Run: `corepack pnpm vitest run test/Cli.test.ts`
Expected: FAIL, because there is no `agents` subcommand.

- [ ] **Step 3: Implement the command** in `Cli.ts`. Reuse `stop`, and add to the top doc comment: `agents <checkout>` writes the shared block into that checkout's `AGENTS.md` and links `CLAUDE.md` to it. Offline. Add the `package.json` script.

- [ ] **Step 4: Run the gate**

Run: `corepack pnpm check`
Expected: all pass.

- [ ] **Step 5: Commit**

```bash
git add github-config/src/Cli.ts github-config/package.json github-config/test/Cli.test.ts
git commit -m "feat(github-config): the agents command splices the shared block into a checkout (#198)"
```

---

### Task 6: Docs, control-tower's own AGENTS.md, and the change record

**Files:**
- Modify: `docs/specs/github-config.md`:
  - Decisions: a bullet on the shared block;
  - Commands: `pnpm agents <checkout>`;
  - Behaviour: a new `### The shared AGENTS.md` subsection whose statements cite Task 2–5 tests in the exact form `` `github-config/test/<file>.test.ts::<describe>::<it>` ``;
  - the Code line gains `src/Agents.ts`;
  - the Decision records line gains ADR-0045.
- Modify: `github-config/README.md` (a layout row for `src/Agents.ts`; the `agents` command in Commands; `check-live`'s description mentions AGENTS.md)
- Modify: `features.toml` (the `github-config` feature's `adrs` gains ADR-0045; `AGENTS.md`, `CLAUDE.md` and `docs/policies/agents.md` go into whichever feature or `ignore` list `features.py` accepts. Look at how `README.md` and `SECURITY.md` are owned first)
- Modify: `CHANGELOG.md` (an `### Added` entry under `## [Unreleased]`)
- Create, by running the command: `AGENTS.md`, `CLAUDE.md` (symlink) at the repo root

- [ ] **Step 1: Generate control-tower's own files**

Run: `cd github-config && corepack pnpm agents ..`
Expected: `wrote ../AGENTS.md` and `linked ../CLAUDE.md -> AGENTS.md`. Then replace the empty `## This repository` section's body with one line: `See [README.md](README.md) and [docs/procedures/change.md](docs/procedures/change.md); the collector is stdlib-only Python 3.14 (\`python3.14 -m unittest discover -s scripts\`), github-config is its own pnpm package (\`corepack pnpm check\`).` Then run `corepack pnpm agents ..` again. Expected: `is up to date`, which proves your edit sits outside the block.

- [ ] **Step 2: Update the spec, README, features.toml and CHANGELOG** as listed above. CHANGELOG entry:

```markdown
- **One shared AGENTS.md for every repository** (#198, epic #197, ADR-0045): the rules that hold in every repository
  are written once in `docs/policies/agents.md`. `github-config agents <checkout>` splices them into a checkout's
  `AGENTS.md` as a marked block and links `CLAUDE.md` to it; `check-live` reports a repository whose block is missing,
  broken or different, or whose `CLAUDE.md` is not a link to `AGENTS.md` (read from the git tree, as the contents API
  follows links). control-tower's own `AGENTS.md` is the first copy.
```

- [ ] **Step 3: Run every check**

Run: `git add -A && python3.14 -m unittest discover -s scripts && python3.14 scripts/features.py --root . && (cd github-config && corepack pnpm check)`
Expected: all OK. A spec citation that does not resolve fails `features.py`; fix the citation to match the test's exact `describe` and `it` titles.

- [ ] **Step 4: Commit**

```bash
git add -A
git commit -m "docs: the shared AGENTS.md in the spec, README and changelog; control-tower's own copy (#198)"
```

---

### Task 7 (controller, not a subagent): live check, plan removal, pull request

- [ ] Run `cd github-config && GITHUB_TOKEN=$(gh auth token) corepack pnpm check-live` and keep the output. Expected:
  - no new finding other than the AGENTS.md lines;
  - every repository except control-tower reports `AGENTS.md is missing` or `has no shared block`, plus a `CLAUDE.md` line where one applies. Those are the sub-issues of #197;
  - control-tower is not reported until this PR merges, since `check-live` reads the default branch.
- [ ] `git rm docs/designs/2026-12-22-shared-agents-md-plan.md` and commit (`docs: remove the #198 plan before merge`).
- [ ] Push, open the PR with `Closes #198`, the check-live output summarised, and `🤖 Generated with [Claude Code](https://claude.com/claude-code)`. Move #198 to In review.
