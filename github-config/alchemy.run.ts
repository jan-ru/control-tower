/**
 * jan-ru's repository settings as an Alchemy stack.
 *
 * Each repository in `Repos.managed` becomes one `GitHub.Repository`, under its own name as
 * the logical id. The archived ones are not declared, so Alchemy never touches them.
 *
 *   pnpm plan     # alchemy plan --adopt: what a deploy would change; changes nothing
 *   pnpm deploy   # alchemy deploy --adopt: applies it, after a confirmation prompt
 *
 * `--adopt` lets the first run take over repositories that exist already instead of failing.
 * A repository is never deleted when it leaves this file or the stack is destroyed:
 * `GitHub.Repository` defaults to the `retain` removal policy.
 *
 * Each repository also gets the one ruleset of ADR-0020 (src/Rulesets.ts).
 *
 * Authentication: the GitHub provider reads the Alchemy auth profile (`default`, or
 * `ALCHEMY_PROFILE`), connected once with `alchemy profile edit --add GitHub`; see the README.
 * Never commit a token.
 */
import * as GitHub from "@alchemy.run/github"
import * as Alchemy from "alchemy"
import * as Effect from "effect/Effect"
import { managed, MERGE_BUTTONS, OWNER } from "./src/Repos.ts"
import { alchemyProps } from "./src/Rulesets.ts"

export default Alchemy.Stack(
  "GitHubConfig",
  {
    providers: GitHub.providers(),
    state: Alchemy.localState()
  },
  Effect.gen(function*() {
    const repos = yield* Effect.forEach(managed, (repo) =>
      GitHub.Repository(repo.name, {
        owner: OWNER,
        name: repo.name,
        visibility: repo.visibility,
        defaultBranch: repo.defaultBranch,
        deleteBranchOnMerge: repo.deleteBranchOnMerge,
        ...MERGE_BUTTONS,
        ...(repo.description === undefined ? {} : { description: repo.description }),
        ...(repo.homepage === undefined ? {} : { homepage: repo.homepage })
      }))
    // ADR-0020: one ruleset, `main`, on each default branch. `--adopt` takes over a live ruleset of that
    // name (finance-tools, cap-tools) and updates it in place; elsewhere it is created.
    const rulesets = yield* Effect.forEach(managed, (repo) => GitHub.Ruleset(`${repo.name}-ruleset`, alchemyProps(repo)))
    return { repositories: repos.map((repo) => repo.fullName), rulesets: rulesets.map((r) => r.name) }
  })
)
