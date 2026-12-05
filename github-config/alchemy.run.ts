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
 * Authentication: the GitHub provider takes `GITHUB_TOKEN` from the environment, or the
 * `gh` CLI's login. Never commit a token.
 */
import * as GitHub from "@alchemy.run/github"
import * as Alchemy from "alchemy"
import * as Effect from "effect/Effect"
import { managed, OWNER } from "./src/Repos.ts"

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
        ...(repo.description === undefined ? {} : { description: repo.description }),
        ...(repo.homepage === undefined ? {} : { homepage: repo.homepage })
      }))
    return { repositories: repos.map((repo) => repo.fullName) }
  })
)
