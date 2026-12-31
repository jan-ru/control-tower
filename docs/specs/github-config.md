# github-config: the repositories' settings and shared files as code

- **Date:** 2026-12-09
- **Status:** implemented, and applied by hand from the maintainer's machine (ADR-0012); its local Alchemy state
  lists all ten repositories, each with its ruleset `main`. CI only type-checks and tests it, offline.
- **Decision records:** [ADR-0012](../adr/0012-github-config-as-code.md) (settings with Alchemy, shared files
  generated, `check-live`), [ADR-0020](../adr/0020-one-ruleset-on-every-default-branch.md) (one ruleset on every
  default branch), [ADR-0045](../adr/0045-every-agents-md-carries-the-shared-rules.md) (the shared `AGENTS.md` block),
  [ADR-0046](../adr/0046-one-standard-for-every-readme.md) (the README standard)
- **Code:** [`github-config/`](../../github-config/README.md): `src/Repos.ts` (the config), `alchemy.run.ts` (the
  stack), `src/Rulesets.ts`, `src/Settings.ts`, `src/Security.ts`, `src/Matrix.ts`, `src/Agents.ts`, `src/Readme.ts`,
  `src/GitHub.ts`, `src/Cli.ts`; tests in `github-config/test/` (Vitest); CI in
  [`github-config.yml`](../../.github/workflows/github-config.yml)
- **Related:** [self-metrics](self-metrics.md) (its tests and `pnpm audit` are the `github-config` package of
  control-tower's own `metrics.json`)

## Goal

Write down once, and check against GitHub, what the managed repositories share: their settings, the ruleset on their
default branch, and how a vulnerability is reported.

## Decisions

- **One config, `Repos.ts`.** Every managed repository with its visibility, description, homepage, default branch,
  delete-merged-branches, required checks and whether it keeps `.github/rulesets/main.json`. `exact` and
  `analytics-dashboard` are listed as archived, so they are never managed.
- **Alchemy applies it** (`alchemy` and `@alchemy.run/github` 2.0.0-beta.88, `effect` 4.2.0, all pinned exactly). Per
  repository, one `GitHub.Repository` (squash merge only, a setting not declared is not sent, `retain` on removal) and
  one `GitHub.Ruleset` named `main`. `--adopt` takes over what already exists.
- **One ruleset everywhere** (ADR-0020): `~DEFAULT_BRANCH`, active, no bypass; no deletion, no force push; a pull
  request with no approval required, squash only; the repository's required checks, strict, pinned to the GitHub
  Actions app (15368). Without checks, no required-checks rule.
- **Shared files generated:** jan-ru/.github's `SECURITY.md` and finance-tools' and cap-tools' `main.json`, written
  under `out/<repo>/` and copied by pull requests there.
- **The security convention:** a public repository takes reports through **Report a vulnerability** with private
  reporting on; a private one names @jan-ru or an issue and does not offer the button; no policy gives an email
  address.
- **One shared block in every `AGENTS.md`** (ADR-0045): the rules that hold in every repository are written once, in
  `docs/policies/agents.md`, and spliced into a repository's `AGENTS.md` between two markers; what is outside the
  markers is the repository's own and is never touched. `CLAUDE.md` is a symbolic link to `AGENTS.md`. `check-live`
  compares each managed repository with the policy; a repository opts out only with a written reason
  (`agentsOptOut`), and none does.
- **One standard for every root README** (ADR-0046, [`docs/policies/readme.md`](../policies/readme.md)): `check-live`
  reports what a README falls short on. What fell short on 2026-12-24 is accepted per repository (`readmeShortfalls`),
  printed apart and not counted; one that no longer holds is a finding.
- **Dependabot secrets are declared, not managed.** A repository names the Dependabot secrets its workflows
  expect (`dependabotSecrets`, by name only; cap-tools declares `DEPENDABOT_DOCS_TOKEN`) and `check-live` reports
  one that is not set. Alchemy has no Dependabot secret resource, and a fine-grained token cannot be created through
  the API, so the value is set by hand: `gh secret set NAME --app dependabot`.
- **Nothing applies itself.** `check-live`, `plan` and `deploy` run on the maintainer's machine with their token;
  Alchemy's state stays in `.alchemy/`, ignored by git.

## Commands

| Command | Reads GitHub | Does |
|---|---|---|
| `pnpm check` | no | type-check with Effect's diagnostics (`effect-tsgo tsc`), then the dependency check (`pnpm deps`), then Vitest; what CI runs |
| `pnpm deps` | no | `knip --dependencies`: fails on a declared dependency nothing uses, or a used one not declared; its exceptions, each with a reason, are in `knip.jsonc` (#142) |
| `pnpm generate [--out DIR]` | no | writes the generated files under `DIR/<repo>/` (default `out`) |
| `pnpm check-live` | yes, read-only | each setting a deploy would change, ruleset differences, declared Dependabot secrets that are not set, policy findings, generated files that drifted, a repository whose `AGENTS.md` or `CLAUDE.md` differs from the shared block and a README that falls short of the standard; exit 3 if any, 1 on an error |
| `pnpm agents <checkout>` | no | splices the shared block of `docs/policies/agents.md` into the checkout's `AGENTS.md` (creating it) and links `CLAUDE.md` to it; says `is up to date` when nothing changes |
| `pnpm matrix [--config]` | yes, unless `--config` | repositories × settings, a `*` on each value a deploy would change |
| `pnpm board` | yes, read-only, with `BOARD_TOKEN` | per managed repository whether an auto-add workflow of the System board watches it and its item count, then the other workflows, unattributed ones and unmanaged repositories; exit 3 if a managed repository is not auto-added, 1 on an error |
| `pnpm plan`, `pnpm run deploy` | yes | `alchemy plan --adopt`, `alchemy deploy --adopt` (asks first) |

The reader takes `GITHUB_TOKEN` as a redacted value (`board` takes `BOARD_TOKEN`: a user-owned project needs a classic
token with `read:project`, and `repo` for the items of private repositories, which a fine-grained one cannot be). A 404 is "no such repository" or "no such file"; a 404 or 422
on private reporting is "cannot say" (a private repository); a 404 on a Dependabot secret is "not set". GitHub
answers whether a Dependabot secret exists, never its value.

## Behaviour

Each statement cites the Vitest tests that prove it (ADR-0016), run by `pnpm check` in `github-config.yml`, offline,
GitHub replaced by a fake layer.

### The config

- Each repository is named once, and no archived repository is managed.
  `github-config/test/Settings.test.ts::the repository list::names each repository once`
  `github-config/test/Settings.test.ts::the repository list::never manages an archived repository`
- Every repository declares its required checks, and only finance-tools and cap-tools keep a `main.json`.
  `github-config/test/Rulesets.test.ts::the managed repositories::each declare their checks, and only finance-tools and cap-tools keep a main.json`
- cap-tools declares, by name, the one Dependabot secret its docs workflow pushes with; no other repository declares
  one.
  `github-config/test/Settings.test.ts::the repository list::declares, by name, the Dependabot secret cap-tools' docs workflow pushes with, and no other`

### The ruleset (ADR-0020)

- The declared ruleset is `main` on the default branch, active, without bypass, forbidding deletion and force pushes,
  requiring a squash-merged pull request without approval and the repository's checks, strict and pinned to GitHub
  Actions.
  `github-config/test/Rulesets.test.ts::declared::is the ruleset ADR-0020 decides, with the repository's checks pinned to GitHub Actions`
- A repository without checks gets no required-checks rule, in GitHub's shape and in Alchemy's.
  `github-config/test/Rulesets.test.ts::declared::has no required-checks rule for a repository without checks`
  `github-config/test/Rulesets.test.ts::alchemyProps::leaves out the required checks for a repository without them`
- Alchemy's props say what the GitHub shape says, the extra-approval flag set to false explicitly.
  `github-config/test/Rulesets.test.ts::alchemyProps::says what declared says, in Alchemy's names`
- The live ruleset as GitHub returns it matches the declared one: fields and parameters ADR-0020 does not decide, and
  the order of the checks, are ignored.
  `github-config/test/Rulesets.test.ts::differences::is empty for the declared ruleset as GitHub returns it`
  `github-config/test/Rulesets.test.ts::differences::ignores the order of the required checks`
- A missing ruleset, each differing setting as `live → wanted`, a bypass list the token cannot see, a missing or
  undeclared rule, a differing parameter and an undeclared required check are each reported.
  `github-config/test/Rulesets.test.ts::differences::reports a missing ruleset`
  `github-config/test/Rulesets.test.ts::differences::names each setting that differs, with the live and the wanted value`
  `github-config/test/Rulesets.test.ts::differences::reports a bypass list the token cannot see, rather than reading it as empty`
  `github-config/test/Rulesets.test.ts::differences::names a rule parameter that differs, a missing rule and an undeclared one`
  `github-config/test/Rulesets.test.ts::differences::reports a required check that is not declared`
- `main.json` is the ruleset as GitHub imports it, two-space indented with a final newline.
  `github-config/test/Rulesets.test.ts::render::is the JSON GitHub imports, indented, with a final newline`
- The rulesets on a default branch are named once each, in the order of their first rule; one the listing does not
  name shows as `#<id>`, and a rule without a ruleset id is skipped.
  `github-config/test/GitHub.test.ts::rulesetNames::names each ruleset once, in the order of its first rule`
  `github-config/test/GitHub.test.ts::rulesetNames::is empty when no rule applies`
  `github-config/test/GitHub.test.ts::rulesetNames::shows a ruleset the list does not name by its id`
  `github-config/test/GitHub.test.ts::rulesetNames::skips a rule without a ruleset id`

### Settings and the matrix

- Declared settings against live ones name each one a deploy would change, as `name: live → declared`: an
  undeclared homepage or description is not managed, an archived repository is flagged, as are a merge button the
  config turns off and any ruleset on the default branch other than `main`.
  `github-config/test/Settings.test.ts::differences::is empty when the declared settings are live, and ignores an undeclared homepage`
  `github-config/test/Settings.test.ts::differences::names each setting a deploy would change, with the live and the declared value`
  `github-config/test/Settings.test.ts::differences::flags a managed repository that is archived on GitHub`
  `github-config/test/Settings.test.ts::differences::reports a merge button the config turns off`
  `github-config/test/Settings.test.ts::differences::reports a default branch protected by anything but the one ruleset`
  `github-config/test/Matrix.test.ts::fromLive::shows live values and marks only what the config would change`
- The matrix from the config marks nothing; from GitHub it shows live values and marks what the config would change,
  a missing repository counting as one change.
  `github-config/test/Matrix.test.ts::fromConfig::has a row per repository and a cell per setting, none marked`
  `github-config/test/Matrix.test.ts::fromLive::shows live values and marks only what the config would change`
  `github-config/test/Matrix.test.ts::fromLive::marks a default branch protected by anything but the one ruleset`
  `github-config/test/Matrix.test.ts::fromLive::counts a missing repository as one change`
  `github-config/test/Matrix.test.ts::liveMatrix::reads every managed repository from GitHub`
- The matrix renders as aligned columns with a note per marked cell, booleans as yes/no and long values shortened.
  `github-config/test/Matrix.test.ts::render::aligns the columns and lists each marked cell under the table`
  `github-config/test/Matrix.test.ts::render::shortens long values`

### The security convention

- jan-ru/.github's `SECURITY.md` sends reporters to the button, names @jan-ru and gives no email address.
  `github-config/test/Security.test.ts::accountDefault::sends reporters to the button and gives no email address`
- A public repository follows the convention with the button offered (in bold, across a line break too) and private
  reporting on; it is flagged when reporting is off, when its policy does not name the button, and for an email
  address.
  `github-config/test/Security.test.ts::a public repository::follows the convention with the account default and reporting on`
  `github-config/test/Security.test.ts::a public repository::accepts the button behind the Security tab, across a line break`
  `github-config/test/Security.test.ts::a public repository::is flagged when private reporting is off`
  `github-config/test/Security.test.ts::a public repository::is flagged when its own policy does not name the button`
  `github-config/test/Security.test.ts::a public repository::is flagged for an email address`
- A private repository follows it by naming @jan-ru or an issue, and may say the button is not available; it is
  flagged when it offers the button, names no way to report, or has no policy of its own.
  `github-config/test/Security.test.ts::a private repository::follows the convention when it points to the maintainer`
  `github-config/test/Security.test.ts::a private repository::may say the button is not available, and report a vulnerability by issue`
  `github-config/test/Security.test.ts::a private repository::is flagged when it offers the button`
  `github-config/test/Security.test.ts::a private repository::is flagged when it names no way to report`
  `github-config/test/Security.test.ts::a private repository::is flagged when it has no policy of its own`

### check-live and generate

- `check-live` finds nothing when GitHub matches the config; it reports a setting a deploy would change, a ruleset
  that differs or is missing, and a generated file that drifted; a repository that does not exist is reported once,
  without reading its ruleset.
  `github-config/test/Cli.test.ts::check-live::finds nothing when GitHub matches the config`
  `github-config/test/Cli.test.ts::check-live::reports a setting a deploy would change, and a drifted .github file`
  `github-config/test/Cli.test.ts::check-live::reports a repository whose ruleset differs, and one without it`
  `github-config/test/Cli.test.ts::check-live::reports a main.json that differs from what generate writes`
  `github-config/test/Cli.test.ts::check-live::reports a repository that does not exist once, without reading its ruleset`
- `check-live` reports each declared Dependabot secret that is not set, asking only for the declared names, and
  does not ask for the secrets of a repository that does not exist.
  `github-config/test/Cli.test.ts::check-live::reports a declared Dependabot secret that is not set, asking only for the declared ones`
  `github-config/test/Cli.test.ts::check-live::does not ask for the Dependabot secrets of a repository that does not exist`
- `generate` writes jan-ru/.github's `SECURITY.md` and finance-tools' and cap-tools' `main.json`, from the same
  functions `check-live` compares with.
  `github-config/test/Cli.test.ts::generate::writes jan-ru/.github's SECURITY.md and each kept ruleset file, from the one template`
- `check-live` exits 3 when it finds something; a GitHub error or a missing `GITHUB_TOKEN` is one line on stderr and
  exit 1.
  `github-config/test/Cli.test.ts::the check-live command::exits 3 when it finds something`
  `github-config/test/Cli.test.ts::the check-live command::reports a GitHub error in one line on stderr and exits 1`
  `github-config/test/Cli.test.ts::the check-live command::reports a missing GITHUB_TOKEN in one line on stderr and exits 1, without asking GitHub`
- The live reader reads a 404 as absent and a 404 or 422 on private reporting as "cannot say".
  `github-config/test/GitHub.test.ts::the live reader::reads a 404 as no such repository, file or ruleset`
  `github-config/test/GitHub.test.ts::the live reader::fails on any other refusal rather than reading it as absent`
  `github-config/test/GitHub.test.ts::the live reader::reads a 404 or 422 on private reporting as cannot say`
- The live reader reads a Dependabot secret as set on a 200 and not set on a 404, and fails on any other answer.
  `github-config/test/GitHub.test.ts::the live reader::reads a Dependabot secret as set (200) or not set (404), and fails on any other answer`
- The live reader of the board reads the workflows, follows the pages of items while GitHub says there is a next one,
  and gives each item's repository name (`<owner>/<name>` for another owner's, none for a draft, an issue or a pull
  request alike); it asks GitHub for the workflows' names and state and each item's type and repository.
  `github-config/test/GitHub.test.ts::the live reader of the board::reads the workflows and follows the pages of items until there is no next one`
  `github-config/test/GitHub.test.ts::the live reader of the board::asks for the workflows' names and state and each item's type and, for an issue or a pull request, its repository`
- Items the token cannot see (type `REDACTED`, no content) are counted apart over all the pages, not as drafts; for a
  private repository that takes the classic token's `repo` permission as well as `read:project`.
  `github-config/test/GitHub.test.ts::the live reader of the board::counts the items the token cannot see apart, over all the pages, and not as drafts`
- A project that does not exist (GitHub's `NOT_FOUND` error with a null project, or a null project alone) is the one
  line "<owner> has no project <n> that BOARD_TOKEN can read", which says a fine-grained token cannot read a
  user's project and a classic one with `read:project` can, and exit 1.
  `github-config/test/GitHub.test.ts::the live reader of the board::fails with a one-line error when there is no such project: GitHub's NOT_FOUND, or a null project`
  `github-config/test/Cli.test.ts::the board command::says the number of the project when GitHub has none, in one line, and exits 1`
- A refusal of the board says why: 401 is a token that is invalid or expired, a 403 with no rate limit left is the rate
  limit, and any other 403 or a GraphQL scope error (by its type or by its message) names the `read:project`
  permission; any other GraphQL error or HTTP refusal fails with its message or status.
  `github-config/test/GitHub.test.ts::the live reader of the board::reads a 401 as a token that is invalid or expired`
  `github-config/test/GitHub.test.ts::the live reader of the board::reads a 403 with no calls left as the rate limit, and any other 403 as a missing permission`
  `github-config/test/GitHub.test.ts::the live reader of the board::names the permission for a GraphQL scope error, by its type alone or by its message alone`
  `github-config/test/GitHub.test.ts::the live reader of the board::fails with GraphQL's message on any other error, and on any other HTTP refusal`
- The stack declares one repository and one ruleset per managed entry, with squash-only merge buttons, and never an
  archived repository.
  `github-config/test/Stack.test.ts::the stack::declares one repository and one ruleset per managed repository`
  `github-config/test/Stack.test.ts::the stack::offers only the squash merge button on every repository`
  `github-config/test/Stack.test.ts::the stack::never declares an archived repository`

### The shared AGENTS.md

- The block is the policy below its title, between an opening and a closing marker.
  `github-config/test/Agents.test.ts::block::is the policy below its title, between the markers`
- Reading a file finds no block, the block from its opening line through its closing line, or a broken file: an
  opening marker without its closing one, a closing one without its opening one (alone or before it), or two blocks.
  An opening marker may be indented.
  `github-config/test/Agents.test.ts::read::finds no block in a file without markers`
  `github-config/test/Agents.test.ts::read::returns the block from its opening line through its closing line`
  `github-config/test/Agents.test.ts::read::calls an opening marker without its closing one broken`
  `github-config/test/Agents.test.ts::read::calls a closing marker without its opening one broken`
  `github-config/test/Agents.test.ts::read::calls a lone closing marker broken`
  `github-config/test/Agents.test.ts::read::recognises an indented opening marker`
  `github-config/test/Agents.test.ts::read::calls two blocks broken`
- Splicing creates an `AGENTS.md` with the block and an empty section, and puts the block right after the title of a
  file without one, keeping everything up to the title byte for byte. A title is the first non-blank line, and only
  when it starts with `# `; a file without one gets the block at the top and its whole text below, unchanged, so front
  matter or a `# ` line in a code fence is never taken for the title. Splicing replaces only the old block, leaving
  the rest byte for byte (also when the file ends at the closing marker without a final newline, and when the opening
  marker is indented), refuses a broken file naming the problem, and changes nothing the second time.
  `github-config/test/Agents.test.ts::splice::creates an AGENTS.md with the block and an empty section when there is none`
  `github-config/test/Agents.test.ts::splice::puts the block right after the title of a file without one`
  `github-config/test/Agents.test.ts::splice::puts the block at the top of a file without a title`
  `github-config/test/Agents.test.ts::splice::takes no title when the first non-blank line is not one, keeping the whole file below the block`
  `github-config/test/Agents.test.ts::splice::never takes a heading inside a code fence for the title`
  `github-config/test/Agents.test.ts::splice::keeps the blank lines before a title`
  `github-config/test/Agents.test.ts::splice::replaces only the old block, leaving the rest byte for byte`
  `github-config/test/Agents.test.ts::splice::replaces a block that ends the file without a final newline`
  `github-config/test/Agents.test.ts::splice::replaces an indented opening marker's block`
  `github-config/test/Agents.test.ts::splice::refuses a file whose block is broken, naming the problem`
  `github-config/test/Agents.test.ts::splice::changes nothing the second time`
- A repository conforms when its `AGENTS.md` carries the block unchanged and its `CLAUDE.md` links to `AGENTS.md`;
  each of these is otherwise a problem, a differing block with the first line that differs: a missing file, a file
  without the block or with a broken one, and a `CLAUDE.md` that is a file, links elsewhere or is neither.
  `github-config/test/Agents.test.ts::problems::finds none when the block matches and CLAUDE.md links to AGENTS.md`
  `github-config/test/Agents.test.ts::problems::reports a missing AGENTS.md and a missing CLAUDE.md`
  `github-config/test/Agents.test.ts::problems::reports a file without the block, and a broken one`
  `github-config/test/Agents.test.ts::problems::reports a block that differs, with the first line that does`
  `github-config/test/Agents.test.ts::problems::reports a CLAUDE.md that is a file, links elsewhere, or is neither`
- A tree entry is a link when its mode is 120000, a file when its mode is 100644 or 100755, other for any other mode
  (a directory among them) and missing when the path is not in the tree.
  `github-config/test/GitHub.test.ts::entryOf::tells a link from a file by its mode, as the contents API cannot`
  `github-config/test/GitHub.test.ts::entryOf::calls a directory other, and a path that is not there missing`
- The live reader reads the git tree of HEAD, because the contents API follows a link and shows its target as a
  file; a link's target is the body of its blob, a 404 or 409 tree is a missing path, and any other refusal fails.
  `github-config/test/GitHub.test.ts::the live reader::reads a link's target from its blob, asking for the tree of HEAD`
  `github-config/test/GitHub.test.ts::the live reader::reads a 404 or 409 tree as missing, and fails on any other refusal`
- `check-live` reports a repository whose `AGENTS.md` has no block and whose `CLAUDE.md` is a file, and does not read
  either `AGENTS.md` or `CLAUDE.md` of a repository that does not exist.
  `github-config/test/Cli.test.ts::check-live::reports a repository whose AGENTS.md has no block and whose CLAUDE.md is a file`
  `github-config/test/Cli.test.ts::check-live::does not read the AGENTS.md of a repository that does not exist`
- No repository opts out of the block, and an opt-out always has a reason.
  `github-config/test/Cli.test.ts::agents opt-out::lists no repository, since none opts out`
  `github-config/test/Cli.test.ts::agents opt-out::gives each opt-out a reason`
- `agents <checkout>` links `CLAUDE.md` and then writes the block into an empty checkout, says `is up to date` the
  second time, and keeps the repository's own rules below the block. The link comes after every check and before the
  write: alone it is harmless, and a re-run writes `AGENTS.md`.
  `github-config/test/Cli.test.ts::the agents command::writes the block into an empty checkout and links CLAUDE.md`
  `github-config/test/Cli.test.ts::the agents command::is idempotent: the second run says it is up to date`
  `github-config/test/Cli.test.ts::the agents command::keeps a repository's own rules below the block`
- It stops in one line on stderr, exit 1 and nothing written, when `CLAUDE.md` is a separate file or links elsewhere,
  when `AGENTS.md` is broken (left unchanged), and when the directory is not a git checkout.
  `github-config/test/Cli.test.ts::the agents command::stops when CLAUDE.md is a separate file, and writes nothing`
  `github-config/test/Cli.test.ts::the agents command::stops when CLAUDE.md links elsewhere`
  `github-config/test/Cli.test.ts::the agents command::stops on a broken AGENTS.md and leaves it unchanged`
  `github-config/test/Cli.test.ts::the agents command::stops when the directory is not a git checkout`
- control-tower's own `AGENTS.md` carries the block its policy yields and its `CLAUDE.md` links to it, checked offline
  on every CI run, so the copy cannot drift from `docs/policies/agents.md` unnoticed.
  `github-config/test/Cli.test.ts::control-tower's own AGENTS.md::carries the block the policy yields, and CLAUDE.md links to it`

### The README standard

- A README that follows the standard has no shortfall, with only `Contents` and `Documentation` or with `Quick start`
  and `License and security` too; Windows line endings are read the same.
  `github-config/test/Readme.test.ts::shortfalls::finds none in a README that follows the standard`
  `github-config/test/Readme.test.ts::shortfalls::reads a README with Windows line endings`
- A missing README is reported as missing, and nothing else is.
  `github-config/test/Readme.test.ts::shortfalls::reports a missing README and nothing else`
- The first line must be `# ` and the repository's name, without the owner and in the same case.
  `github-config/test/Readme.test.ts::shortfalls::reports a first line that is not the repository's name`
- A badge is an image, linked or not, on a line above the first section that holds nothing but images; several on one
  line count separately. More than three are a shortfall, and so is none where there is CI.
  `github-config/test/Readme.test.ts::shortfalls::asks for a badge only where there is CI`
  `github-config/test/Readme.test.ts::shortfalls::allows three badges and reports a fourth, on one line or several, linked or not`
  `github-config/test/Readme.test.ts::shortfalls::counts no image inside a sentence or below the first section as a badge`
- The mission is any other text above the first section; a heading is not one.
  `github-config/test/Readme.test.ts::shortfalls::reports a README without a mission before its first section`
- `## Contents` and `## Documentation` are required, by those exact names. The four fixed sections (`Contents`,
  `Quick start`, `Documentation`, `License and security`) keep that order; the repository's own sections stand anywhere.
  `github-config/test/Readme.test.ts::shortfalls::reports a missing Contents and a missing Documentation, by their exact names`
  `github-config/test/Readme.test.ts::shortfalls::reports the fixed sections out of order, and lets own sections stand anywhere`
- Fenced code is skipped, so a heading or an image in it does not count.
  `github-config/test/Readme.test.ts::shortfalls::skips fenced code`
- Against the accepted baseline, a shortfall that is not accepted is a finding and an accepted one is not; an accepted
  one that no longer holds is a finding that says to remove it. A README that is missing where that is not accepted is
  reported only as missing.
  `github-config/test/Readme.test.ts::compare::reports a shortfall that is not accepted, and not one that is`
  `github-config/test/Readme.test.ts::compare::reports an accepted shortfall that no longer holds`
  `github-config/test/Readme.test.ts::compare::reports a missing README only as missing, whatever is accepted`
- `check-live` reads each repository's `README.md` and reports these findings. It asks for a badge only from a
  repository with required checks, which is what it takes as having CI, and does not read the README of a repository
  that does not exist.
  `github-config/test/Cli.test.ts::check-live::reports a new README shortfall, and an accepted one that no longer holds`
  `github-config/test/Cli.test.ts::check-live::asks for a README badge only from a repository with required checks`
  `github-config/test/Cli.test.ts::check-live::does not read the README of a repository that does not exist`
- The accepted shortfalls are printed apart from the findings, one line per repository that has some, and are not
  counted.
  `github-config/test/Cli.test.ts::accepted README shortfalls::lists each repository that has some, on one line, and no other`
  `github-config/test/Cli.test.ts::the check-live command::exits 3 when it finds something`
- control-tower's own `README.md` follows the standard with nothing accepted, checked offline on every CI run.
  `github-config/test/Cli.test.ts::control-tower's own README.md::follows the standard, with nothing accepted`

### The board

- The repository an auto-add workflow watches is read from a naming convention, not from GitHub: a workflow named
  `Auto-add to project - <repository>` (exactly, case-sensitively, ignoring space around the name) covers that managed
  repository, `on` when enabled and `off` when disabled; a managed repository without one is `none`, and the
  repositories keep the order of `Repos.ts`.
  `github-config/test/Board.test.ts::coverage::covers a repository with the workflow named for it: on when enabled, off when disabled`
  `github-config/test/Board.test.ts::coverage::reads a repository without such a workflow as none`
  `github-config/test/Board.test.ts::coverage::matches the repository exactly: a longer name, another case or another dash covers nothing and is unattributed`
  `github-config/test/Board.test.ts::coverage::ignores space around the name`
  `github-config/test/Board.test.ts::coverage::keeps the managed repositories in the order of Repos.ts`
- With two workflows for one repository it is `on` when either is enabled.
  `github-config/test/Board.test.ts::coverage::is on when any of two workflows for one repository is enabled, whichever comes first`
- An auto-add workflow with any other name is listed as unattributed and covers nothing; "Auto-add sub-issues to
  project" and a name with another case of the prefix are not auto-add workflows and are listed with the others.
  `github-config/test/Board.test.ts::coverage::lists an auto-add workflow with another name as unattributed, and lets it cover nothing`
  `github-config/test/Board.test.ts::coverage::does not take the sub-issues workflow for an auto-add workflow: it is one of the others`
  `github-config/test/Board.test.ts::coverage::does not recognise a differently cased prefix as an auto-add workflow: it is one of the others`
- Items are counted per managed repository; repositories with items that are not managed are listed with counts,
  drafts are counted apart, and so are the items the token cannot see.
  `github-config/test/Board.test.ts::coverage::counts items per managed repository, lists the others with counts, and counts drafts apart`
  `github-config/test/Board.test.ts::coverage::keeps the items the token cannot see apart from the drafts`
- The report is rows in `Repos.ts` order with each column starting under its header, then only the sections that have
  something in them (the names of the workflows aligned), and a last line naming every repository that is not `on`,
  or saying that every one is auto-added.
  `github-config/test/Board.test.ts::render::prints rows in Repos.ts order, each column starting where its header does`
  `github-config/test/Board.test.ts::render::aligns the names of the other workflows and the unattributed ones`
  `github-config/test/Board.test.ts::render::lists the unmanaged repositories' items, the drafts and the hidden items after the rows`
  `github-config/test/Board.test.ts::render::ends with the exact line naming every repository that is not on, off ones too`
  `github-config/test/Board.test.ts::render::says repository, not repositories, when one is not auto-added`
  `github-config/test/Board.test.ts::render::prints no empty section, and says so when every repository is auto-added`
- `board` reads board 4 from the GitHub service and prints the coverage; it exits 3 iff some managed repository is
  not `on`.
  `github-config/test/Board.test.ts::allAutoAdded::is true only when every managed repository is on`
  `github-config/test/Cli.test.ts::the board command::reads board 4 from the GitHub service and prints the coverage, exiting 0 when every repository is auto-added`
  `github-config/test/Cli.test.ts::the board command::exits 3 when a managed repository is not auto-added, and prints the coverage all the same`
  `github-config/test/Cli.test.ts::the board command::prints the coverage from GitHub's own answer, and exits 3 where a repository is not auto-added`
- `board` reads `BOARD_TOKEN` and not `GITHUB_TOKEN`; without it, or on a refusal, it is one line on stderr naming the
  permission and exit 1.
  `github-config/test/Cli.test.ts::the board command::asks for BOARD_TOKEN, naming the permission, and does not take GITHUB_TOKEN for it`
  `github-config/test/Cli.test.ts::the board command::reports a refusal in one line that names the permission, and exits 1`

## Known gaps (as found on 2026-12-09)

- **Other rulesets are not deleted.** ADR-0020 (decision 4) says any other ruleset on a default branch is deleted;
  the stack only declares `main`, and `@alchemy.run/github`'s `Ruleset` deletes only the ruleset it manages. Yet
  `check-live` reports another ruleset as "deploy would change default branch rulesets", and `matrix` marks it as
  something a deploy would change: a deploy does not.
- **control-tower's ruleset requires `validate` and `Secrets (gitleaks)`** (read again on 2026-12-31). `report-app` is
  declared in `Repos.ts` and not applied yet. `github-config.yml` calls `github-config` the job a ruleset would require,
  but `Repos.ts` does not declare it, and `metrics.yml` says the required checks are in `validate.yml` and
  `github-config.yml`.
- **Stale names in comments:** `Cli.ts` and `GitHub.ts` still call `check-live` `audit`; the README calls the
  matrix's ruleset column "shown and not managed", which ADR-0020 (decision 5) made managed.
- No test covers `generate` writing its files to disk, or `matrix` as a command. `alchemy.run.ts` is tested with
  Alchemy replaced by a fake, so nothing checks it against Alchemy's own planning.

## Out of scope

- Settings Alchemy has no resource for, such as private vulnerability reporting and Dependabot secrets: `check-live`
  reports them, nothing sets them. A Dependabot secret's value is never read or held here.
- Each repository's own `SECURITY.md` beyond the reporting rule; only jan-ru/.github's is generated.
- READMEs other than the root `README.md`. Of that one, not checked: whether a badge's value can go stale or its link
  works, whether the badges are the ones the standard names, whether a repository needs a `Quick start` or a
  `License and security`, or has one under another name, such as `License`, whether a repository without required checks
  needs a badge, and whether the badges stand directly under the title, rather than elsewhere above the first section.
  A badge is recognised only when it is written as a Markdown image with its address in place, `![…](…)`, linked or
  not, on a line above the first section that holds nothing but such images; neither the image's nor the link's
  address may hold parentheses.
- Applying anything from CI, or keeping Alchemy's state anywhere but the deploying machine.
- Moving the repositories to an organization for rulesets that span them (ADR-0020).
