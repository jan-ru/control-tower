---
status: Accepted
date: 2026-11-20
decision-makers: Jan-Ru Muller (sole maintainer)
---
# ADR-0005: Record how each repository is run: OpenSSF Scorecard results in `security.scorecard`

- **Accepted:** 2026-11-20, in #7.
- **Its rule "Measured in the repository, in the metrics run" is replaced by [ADR-0009](0009-scorecard-cli-in-the-release-run.md)**
  (Accepted 2026-11-24): the command-line tool in each release run, in default mode. The rest of this ADR stands.
- **Component:** [`schema/metrics.v1.schema.json`](../../schema/metrics.v1.schema.json), `examples/`, each repository's
  metrics step

## Context

The format so far measures the code at a commit: coverage, tests, lint and type errors, advisories in the
dependencies and Lighthouse scores (ADR-0003). It says nothing about how the repository itself is run: whether `main`
is protected, whether workflows pin their actions and keep their token read-only, whether dependencies are updated
automatically, whether anything does static analysis. Those practices differ between the repositories today. For
example, my-svelte-app pins every action by commit SHA and cap-tools uses `@v4` tags. The difference is visible only
by reading each repository's workflows.

[OpenSSF Scorecard](https://github.com/ossf/scorecard) measures exactly this. It runs a fixed set of named checks
(`Branch-Protection`, `Pinned-Dependencies`, `Token-Permissions`, `Dependency-Update-Tool`, `SAST`, `Code-Review` and
others). It scores each check from 0 to 10, or `-1` when the check could not be decided, and gives an overall score
from 0 to 10 that weights the checks by risk. It runs as a GitHub Action (`ossf/scorecard-action`) or as a command-line
tool, and writes its results as JSON or SARIF.

Two limits shape how it can be used here:

- **Private repositories.** The action's documentation supports private repositories only with GitHub Advanced
  Security, and otherwise points to the command-line tool. cap-tools and finance-tools are private.
- **Checks that cannot be decided.** A check that lacks access or data scores `-1`, and the overall score is computed
  over the checks that were decided. Two repositories can therefore have overall scores built from different checks.
  Repository rulesets, which these repositories use, can be read with the default `GITHUB_TOKEN`. Classic branch
  protection needs an extra token.

## Decision

An optional `security.scorecard` object, a version 1 change under ADR-0003 (no valid file becomes invalid). The
numbers and version below are illustrative:

```json
"security": {
  "scorecard": {
    "version": "v5.3.0",
    "score": 7.4,
    "checks": { "Branch-Protection": 8, "Pinned-Dependencies": 10, "Token-Permissions": 10, "SAST": 0 }
  }
}
```

- **`version`** (required): the Scorecard version that produced the result, taken from `scorecard.version` in its JSON
  output, not from the tag of `ossf/scorecard-action`, which is versioned separately. This is the rule that counts
  name their tool (ADR-0003). Checks change between Scorecard versions, so results from different versions are not compared as
  if they were the same.
- **`score`** (required): the overall score, 0 to 10, as Scorecard reports it.
- **`checks`** (optional): one entry per check that was decided, from its name to its score, an integer from 0 to 10.
  **A check that scored `-1` is left out**, because it was not measured (ADR-0003), and never written as `0` or
  `-1`. Check names are Scorecard's own (`^[A-Z][A-Za-z]*(-[A-Z][A-Za-z]*)*$`), not a closed list, so a check that a
  new Scorecard version adds needs no schema change.
- **Nothing decided, nothing written.** When Scorecard decides no check, it reports an overall score of `-1`. The
  schema does not accept that, so `scorecard` is then left out entirely.
- **Repository level only.** Scorecard measures the repository, not a package, so `scorecard` is allowed in the
  top-level `security` object and not in a package's (ADR-0004). This is the same rule `gates` follows.
- **Measured in the repository, in the metrics run.** Each repository runs Scorecard in the same run that produces its
  `metrics.json`, on its `main` branch, and writes the result into that file. Only some checks describe that commit:
  the ones that read files (`Pinned-Dependencies`, `Token-Permissions`, `Dangerous-Workflow`,
  `Dependency-Update-Tool`, `SAST`, `Binary-Artifacts`). The others ask GitHub's API about the repository as it is
  at the time of the run (`Branch-Protection`, `Code-Review`, `Maintained`, `Contributors`), whatever commit is
  checked out. Nothing here runs Scorecard
  (ADR-0001, ADR-0002). A public repository uses the action with `publish_results: false`, which avoids the workflow
  restrictions the action enforces when it publishes. A private repository without Advanced Security uses the
  command-line tool.
- **Compared per check.** The page compares repositories check by check. It shows the overall score of each
  repository, but because the overall scores can be computed over different checks, it does not rank repositories by
  them.

## Alternatives ruled out

- **`extra.scorecard_score`.** It needs no schema change. But `extra` is shown and never compared, and one number
  would lose the per-check scores, which are the useful part.
- **The collector runs Scorecard against every repository.** One place, no change in the repositories, and one
  Scorecard version for all of them. But the collector's token is read-only on Actions and Contents (ADR-0002), and
  some checks need more access than that. And it moves measuring into this repository, which ADR-0001 keeps in each
  repository.
- **Fetching the published results from the Scorecard API** (`api.securityscorecards.dev`). That covers public
  repositories only, and only results that a repository chose to publish.
- **Scorecard's SARIF in GitHub code scanning instead.** Code scanning gives a per-finding view in each repository,
  but no history across repositories, and it needs Advanced Security on private ones. A repository can do both. This
  ADR concerns only what reaches `metrics.json`.
- **A version 2 schema.** Nothing existing changes meaning.

## Consequences

- The schema gains `security.scorecard` in the top-level `security` object only. `examples/` gains a valid file with a
  Scorecard result and invalid files for a score over 10, a missing `version`, a check scored `-1` and `scorecard`
  inside a package.
- Each repository adds a Scorecard step to its metrics run and maps its JSON output into the file, dropping the `-1`
  checks. Until it does, `security.scorecard` is left out and the page shows not measured.
- For the private repositories, it has to be confirmed that the command-line tool runs with the token their workflows
  have. A check it cannot decide shows as not measured, which is honest, but it narrows what the overall score
  covers.
- Some checks reward a second person's review and stay low in a repository with one maintainer whatever it does:
  `Code-Review`, partly `Branch-Protection` (the rulesets require no approvals), `Contributors` and
  `CII-Best-Practices`. They are expected to stay low here and are not a to-do; the page should mark them as not
  actionable. This is one more reason to compare per check rather than by overall score.
- A new Scorecard version can move scores without any change in the repository. The `version` field keeps that
  visible, and the page should mark a version change in a repository's history.
