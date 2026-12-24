# github-config

jan-ru's GitHub repositories as code: their settings, managed with
[Alchemy](https://alchemy.run) v2, and the files they share, generated from one config. Why it lives here and what
it leaves out: [ADR-0012](../docs/adr/0012-github-config-as-code.md).

TypeScript with [Effect](https://effect.website) 4, in the same style as jan-ru/a-bos-effect. It is its own pnpm
package; the Python next to it does not use it.

## Layout

| Path | What it holds |
|---|---|
| [`src/Repos.ts`](src/Repos.ts) | **The config.** Every managed repository and its settings. The archived ones are listed so they are never managed. |
| [`alchemy.run.ts`](alchemy.run.ts) | The Alchemy stack: one `GitHub.Repository` and the one ruleset (`GitHub.Ruleset`) per entry in `Repos.ts`. |
| [`src/Security.ts`](src/Security.ts) | The security policy convention: jan-ru/.github's `SECURITY.md`, and the rule each repository's policy must follow for its visibility. Pure. |
| [`src/Rulesets.ts`](src/Rulesets.ts) | The one ruleset on every default branch ([ADR-0020](../docs/adr/0020-one-ruleset-on-every-default-branch.md)): as GitHub's JSON and as Alchemy props, and compared with the live one. Pure. |
| [`src/Settings.ts`](src/Settings.ts) | The compared settings, and declared against live: what a deploy would change. Pure. |
| [`src/Matrix.ts`](src/Matrix.ts) | The `matrix` table: repositories as rows, settings as columns. Pure. |
| [`src/Board.ts`](src/Board.ts) | The `board` report: which managed repositories an auto-add workflow of the System board watches, and their item counts. Pure. |
| [`src/Agents.ts`](src/Agents.ts) | The shared `AGENTS.md` block ([ADR-0045](../docs/adr/0045-every-agents-md-carries-the-shared-rules.md)): built from `docs/policies/agents.md`, read out of a file, spliced into one, and compared with a repository's `AGENTS.md` and `CLAUDE.md`. Pure. |
| [`src/Readme.ts`](src/Readme.ts) | What a repository's README falls short on under the [README standard](../docs/policies/readme.md) ([ADR-0046](../docs/adr/0046-one-standard-for-every-readme.md)), and that against the accepted baseline. Pure. |
| [`src/GitHub.ts`](src/GitHub.ts) | The read-only GitHub reader `check-live`, `matrix` and `board` use, as an Effect service. |
| [`src/Cli.ts`](src/Cli.ts), [`src/bin.ts`](src/bin.ts) | The `generate`, `check-live`, `matrix`, `board` and `agents` commands. |
| `test/` | Vitest, offline; GitHub is a fake layer. |

## Commands

```sh
corepack enable          # once: runs the pnpm that package.json pins (else prefix each line with `corepack`)
pnpm install
pnpm check               # type-check (with Effect's diagnostics), dependency check and tests; what CI runs, offline
pnpm deps                # knip: unused or undeclared dependencies (exceptions in knip.jsonc, each with a reason)

pnpm generate            # writes out/<repo>/…: jan-ru/.github's SECURITY.md and each kept .github/rulesets/main.json
pnpm check-live          # read-only: what differs between GitHub and the config, AGENTS.md, CLAUDE.md and README.md included (exit 3 if anything)
pnpm agents <checkout>   # splices the shared block of docs/policies/agents.md into <checkout>/AGENTS.md and links CLAUDE.md to it
pnpm matrix              # read-only: repositories × settings, live, marking what a deploy would change;
                         #   the last column, shown and not managed, names the rulesets on each default branch
pnpm matrix --config     # the same table from Repos.ts alone; reads nothing
pnpm board               # read-only: auto-add coverage of the managed repositories on the System board (exit 3 if one lacks it);
                         #   needs BOARD_TOKEN, see below
pnpm plan                # alchemy plan --adopt
pnpm run deploy          # alchemy deploy --adopt: asks before it changes anything
```

`deploy` needs `run`: `pnpm deploy` is pnpm's own command (it copies a workspace package), not this script.

Run it on a Node LTS (CI uses 24). Node 25 and later no longer ship Corepack, so with a newer Node as the machine's
default, put the LTS first on `PATH` before `corepack enable`.

The commands find their GitHub credentials in two different places:

- **`check-live` and `matrix`** read `GITHUB_TOKEN` from the environment and nothing else. With the `gh` CLI logged in,
  `GITHUB_TOKEN=$(gh auth token) pnpm check-live` passes its token for that one command without showing it.
- **`board`** reads `BOARD_TOKEN`, not `GITHUB_TOKEN`: the System board is a user-owned Project (v2), and GitHub's docs
  list "Projects owned by a user account" among the things a fine-grained token cannot do, so it needs a **classic**
  token with the `read:project` permission, and `repo` as well for the counts of private repositories (finance-tools,
  cap-tools, infra and syncdb are private): an item the token cannot see is counted apart, as "cannot see", never as
  a draft. Keeping it apart leaves `check-live`'s token narrow. With the `gh` CLI,
  `BOARD_TOKEN=$(gh auth token) pnpm board` works when its login has the `project` scope (`gh auth refresh -s
  read:project` adds it). A bad token (401), a used-up rate limit and a missing permission each end in one line saying so.
- **`plan` and `deploy`** (Alchemy) read the GitHub provider of an Alchemy auth profile, `default` unless
  `ALCHEMY_PROFILE` names another; without one they stop with "Provider 'GitHub' is not configured in profile
  'default'". Connect it once with `pnpm exec alchemy profile edit --add GitHub`: choose **GitHub CLI**, which asks
  `gh auth token` on every run and stores no token, and leave the host blank for github.com. `pnpm exec alchemy
  profile list` shows what a profile has. (`--method gh-cli` is refused: that method is interactive only.)

A token used instead of the `gh` login (in `GITHUB_TOKEN`, or stored in the profile with the **Personal Access Token**
method) needs, as a fine-grained token on the managed repositories, **Administration: read and write**, **Contents:
read**, **Dependabot secrets: read** and **Metadata: read**; `check-live` and `matrix` alone need only the read
permissions. Keep it in your shell or in a `.env` file, which git ignores. Never commit it.

`check-live` also reports a Dependabot secret that a repository declares (`dependabotSecrets` in `Repos.ts`) but does not
have. It asks GitHub only whether the secret exists; the value is set by hand, with
`gh secret set NAME --app dependabot -R jan-ru/<repo>`, because Alchemy has no resource for Dependabot secrets.

## The board

`board` reads the System board (GitHub Project 4) and shows, for each managed repository, whether an auto-add workflow
watches it and how many items it has. GitHub's API gives a workflow's name and whether it is enabled, nothing about
which repository it watches, and cannot create or edit one: the workflows are still set by hand
(`docs/policies/infrastructure-not-in-code.md`). So the repository is read from the workflow's name, which is a
**convention, not GitHub's**: you type **`Auto-add to project - <repository>`** (hyphen-minus,
one space each side, the repository without its owner) when you duplicate the workflow for another repository. The
match is exact and case-sensitive, ignoring space around the whole name; if two workflows name one repository, it is
`on` when either is enabled. A workflow named otherwise covers nothing and is listed as unattributed, as is one for a
repository that is not in `Repos.ts`; "Auto-add sub-issues to project" is a different built-in and is listed with the other workflows. An item
counts for its repository; a draft has none and is counted apart, and so are the items the token cannot see; another owner's repository shows as `owner/name`.
It exits 3 when a managed repository is not `on`.

## Changing a setting

1. Edit the repository's entry in `src/Repos.ts`, in a pull request here.
2. `pnpm check-live` names each setting a deploy would change, as `name: live → declared`.
3. After the merge, `pnpm run deploy` on your machine.

A required check is declared with its repository in `Repos.ts` (`requiredChecks`). Renaming a required CI job: deploy the new name first, then merge the rename right away (ADR-0020).

## The first deploy

With no state yet, `pnpm plan` lists every managed repository as **create**. That is how Alchemy plans a resource it
has no state for. During the deploy, `GitHub.Repository` finds the existing repository and updates it in place
instead; it never creates a second one. So check first:

1. `pnpm check-live`. On 2026-12-05 it found no settings difference, so the first deploy sends the settings the
   repositories already have. It did find two policy findings: finance-tools' `SECURITY.md` offers **Report a
   vulnerability** although the repository is private, and control-tower has no `SECURITY.md` yet (#27 adds one).
2. `pnpm run deploy`. It asks for confirmation before it changes anything.
3. `pnpm plan` again: it should now show no changes.

## State

Alchemy keeps what it manages in `.alchemy/`, on the machine that deploys, and git ignores it. Losing it costs
nothing: the next `pnpm run deploy` (which passes `--adopt`) takes the repositories over again. Removing a repository
from `Repos.ts` stops managing it; it never deletes it, because `GitHub.Repository` retains what it removes.

## Versions

Alchemy v2 is a beta, so every version is pinned exactly: `alchemy` and `@alchemy.run/github` 2.0.0-beta.88, and
`effect` 4.2.0. `@alchemy.run/github` beta.88 brings `@distilled.cloud/github` rc.23, which asks for effect ~4.1.7
while alchemy asks for ~4.2.0; `pnpm-workspace.yaml` allows 4.2.0, which is what alchemy's own build uses. Upgrade
all three together, in one pull request, and re-run `pnpm check` and `pnpm check-live`.

## Effect's diagnostics

The [Effect language service](https://github.com/Effect-TS/language-service) adds Effect's own diagnostics (a floating
Effect, a missing service, layers provided in the wrong order) to the type check, as in jan-ru/a-bos-effect. On
TypeScript 7 it is [`@effect/tsgo`](https://github.com/Effect-TS/tsgo) (pinned at 0.74.2, npm's `latest`), configured
as the `@effect/language-service` plugin in `tsconfig.json`: `pnpm typecheck` runs `effect-tsgo tsc`, so a warning or
error fails CI, and suggestions are only printed. `unstableApiUsage` and `experimentalApiUsage` are off, because
Effect 4 marks most modules as unstable. Nothing in `node_modules` is patched; for the diagnostics in an editor, point
its TypeScript language server at `pnpm exec effect-tsgo tsc --lsp --stdio` instead of plain `tsgo`.

## What Alchemy teaches here

- **Resources are Effects.** `GitHub.Repository(id, props)` is an Effect yielded inside the stack's
  `Effect.gen`; the logical id (the repository name here) is how state finds it again.
- **Providers are Layers.** `GitHub.providers()` supplies the resource implementations and the credentials, as
  `NodeServices.layer` does for the CLI.
- **Plan, then deploy.** The same program runs in both; only the deploy calls GitHub's write endpoints.
- **Renames are in place.** Changing `name` while keeping the logical id renames the repository once it is managed
  (system-health could have become control-tower this way); only a change of `owner` would replace it.
