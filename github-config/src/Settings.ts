/**
 * Declared settings against live ones: what a deploy would change.
 *
 * `alchemy plan` cannot show this on the first run. With an empty state it plans every
 * repository as a "create", and only the deploy finds the live repository and adopts it,
 * sending the declared settings in one update. So `check-live` compares them first: when it
 * reports nothing, that first deploy changes nothing.
 *
 * `columns` is the one list of compared settings: `differences` (for `check-live`) and
 * `Matrix.ts` (for `matrix`) both read it, so a setting added here shows up in both.
 */
import type { LiveSettings } from "./GitHub.ts"
import { MERGE_BUTTONS, type Settings } from "./Repos.ts"
import { RULESET } from "./Rulesets.ts"

/** A setting's value, as either side holds it. `null` is "not set". */
export type Value = string | boolean | null

/** One compared setting: how to read it from GitHub, and what the config wants. */
export interface Column {
  /** The name `check-live` prints. */
  readonly name: string
  /** A short column heading for `matrix`. */
  readonly header: string
  readonly live: (live: LiveSettings) => Value
  /** The wanted value. Given the live settings, so an unmanaged setting can want what is live. */
  readonly declared: (declared: Settings, live?: LiveSettings) => Value
}

export const columns: ReadonlyArray<Column> = [
  { name: "visibility", header: "visibility", live: (l) => l.visibility, declared: (d) => d.visibility },
  { name: "default branch", header: "branch", live: (l) => l.defaultBranch, declared: (d) => d.defaultBranch },
  {
    name: "delete branch on merge",
    header: "delete merged",
    live: (l) => l.deleteBranchOnMerge,
    declared: (d) => d.deleteBranchOnMerge
  },
  // Squash only (ADR-0020 decision 3): the same for every repository, so declared here, not per entry.
  {
    name: "squash merge",
    header: "squash",
    live: (l) => l.allowSquashMerge,
    declared: () => MERGE_BUTTONS.allowSquashMerge
  },
  {
    name: "merge commit",
    header: "merge",
    live: (l) => l.allowMergeCommit,
    declared: () => MERGE_BUTTONS.allowMergeCommit
  },
  {
    name: "rebase merge",
    header: "rebase",
    live: (l) => l.allowRebaseMerge,
    declared: () => MERGE_BUTTONS.allowRebaseMerge
  },
  // An undeclared description or homepage is not managed, so it cannot differ.
  {
    name: "description",
    header: "description",
    live: (l) => l.description ?? "",
    declared: (d, l) => d.description ?? l?.description ?? (l === undefined ? null : "")
  },
  {
    name: "homepage",
    header: "homepage",
    live: (l) => l.homepage ?? "",
    declared: (d, l) => d.homepage ?? l?.homepage ?? (l === undefined ? null : "")
  },
  { name: "archived", header: "archived", live: (l) => l.archived, declared: () => false },
  // One ruleset, `main`, on every default branch (ADR-0020): any other set of names is marked.
  {
    name: "default branch rulesets",
    header: "ruleset",
    live: (l) => l.defaultBranchRulesets.join(", "),
    declared: () => RULESET
  }
]

/** Each declared setting that differs from the live value, as `name: live → declared`. */
export const differences = (declared: Settings, live: LiveSettings): ReadonlyArray<string> =>
  columns
    .map((c) => [c.name, c.live(live), c.declared(declared, live)] as const)
    .filter(([, now, wanted]) => now !== wanted)
    .map(([name, now, wanted]) => `${name}: ${JSON.stringify(now)} → ${JSON.stringify(wanted)}`)
