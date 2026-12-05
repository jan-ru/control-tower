/**
 * Declared settings against live ones: what a deploy would change.
 *
 * `alchemy plan` cannot show this on the first run. With an empty state it plans every
 * repository as a "create", and only the deploy finds the live repository and adopts it,
 * sending the declared settings in one update. So `check-live` compares them first: when it
 * reports nothing, that first deploy changes nothing.
 */
import type { LiveSettings } from "./GitHub.ts"
import type { Settings } from "./Repos.ts"

/** Each declared setting that differs from the live value, as `name: live → declared`. */
export const differences = (declared: Settings, live: LiveSettings): ReadonlyArray<string> => {
  const pairs: ReadonlyArray<readonly [string, unknown, unknown]> = [
    ["visibility", live.visibility, declared.visibility],
    ["default branch", live.defaultBranch, declared.defaultBranch],
    ["delete branch on merge", live.deleteBranchOnMerge, declared.deleteBranchOnMerge],
    // An undeclared description or homepage is not managed, so it cannot differ.
    ["description", live.description ?? "", declared.description ?? live.description ?? ""],
    ["homepage", live.homepage ?? "", declared.homepage ?? live.homepage ?? ""],
    ["archived", live.archived, false]
  ]
  return pairs
    .filter(([, now, wanted]) => now !== wanted)
    .map(([name, now, wanted]) => `${name}: ${JSON.stringify(now)} → ${JSON.stringify(wanted)}`)
}
