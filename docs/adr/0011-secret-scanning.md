---
status: Accepted
date: 2026-11-24
decision-makers: Jan-Ru Muller (sole maintainer)
---
# ADR-0011: Scan for secrets with gitleaks: a gate on each pull request's commits, and a count over the tag's tree

- **Accepted:** 2026-11-24, by the maintainer, in #23, for #13 step 6.
- **Component:** each source repository's required check and its release run (the job that writes `metrics.json`),
  the `security.secrets_found` field of the v1 format (ADR-0003), [`scripts/report.py`](../../scripts/report.py)

## Context

`security.secrets_found` has been in the v1 format from the start ("secrets found by a secret scanner in the tree"),
and the page already has a row for it, but no source measures it: every repository shows "not measured".
system-health#13 asks for "a secret scanner in each repository's gates (for example gitleaks over the tag's tree)".

**What GitHub already does.** my-svelte-app is public, so GitHub's secret scanning and push protection are on for it
at no cost. cap-tools and finance-tools are private, and there they need GitHub Secret Protection, which is paid and
not enabled. Neither produces a figure the collector reads.

**A one-time scan, 2026-11-24.** gitleaks 8.30.1 (`gitleaks git --redact` over each history, `gitleaks dir` over each
current tree), with its default rules and no allowlist:

| Repository | History | Current tree | What was real |
|---|---|---|---|
| cap-tools | 20 | 20 | A live Context7 API key in `duck_ui5/.vscode/settings.json`, on `main`. The rest are documentation examples (curl `-u`, an example auth header, a sample token in `cap_aas/docs/api.md`). |
| finance-tools | 13 | 10 | An older Context7 key in the history of two `.kiro/settings/mcp.json` files, removed since. Brightspace debug HTML with real XSRF tokens and a session user id, and a Brightspace JWT in a test fixture (expired 2026-10-13). The rest are test values and a curl example in `docs/HANDOFF.md`. |
| my-svelte-app | 2 | 2 | None: two placeholders in plan documents. |

Four things follow:

- **A real secret did reach `main`**, in a private repository, and stayed there unnoticed. Nothing in any gate looks
  for one. cap-tools#216 removed the file; the key itself has to be revoked, because it stays in the history.
- **Most findings are false positives.** A count with no allowlist would never be 0 and would soon be ignored, so each repository needs a reviewed list of what is not a secret before
  the count means anything.
- **The history is a different question from the tree.** A secret in an old commit is not in the release, but it is
  readable by anyone who can read the repository, so the fix is to revoke it. Rewriting the history would break every
  tag and SBOM reference the collector keeps (ADR-0007, ADR-0008), and does not un-leak a value.
- **What gitleaks scans by default.** `gitleaks git` walks what `git log` reaches (2,299 commits in finance-tools,
  against 2,520 from `git rev-list --all`). A gate has to say which commits it covers.

## Decision

1. **gitleaks, as a command-line tool, in every source repository.** A pinned release, verified against the SHA-256 of
   its published checksums file, as ADR-0009 does for Scorecard. Not `gitleaks/gitleaks-action`, so the three
   repositories run the same thing the same way, and nothing depends on the action's licence terms.
2. **A gate on each pull request's new commits.** A step in the repository's required check (`test` in my-svelte-app,
   the gates in finance-tools and cap-tools) runs
   `gitleaks git --redact --log-opts="<base sha>..<head sha>"`, which covers exactly the commits the pull request
   adds, and nothing it inherits from `main`. Any finding fails the check. The gate is the repository's own (ADR-0001).
   The step first checks that both commits are present (`git cat-file -e`) and fails if either is not, because
   gitleaks given a range git cannot resolve scans nothing and reports no leaks (tried with 8.30.1). It runs on
   `pull_request` events only; a push to `main` carries the commits its pull request was already gated on.
3. **A count over the tag's tree in the release run.** The job that writes `metrics.json` runs
   `gitleaks dir --redact` over the checked-out tag and writes the number of findings to `security.secrets_found`.
   It covers the files tracked at the tag, so the step runs straight after the checkout, before any install, build or
   test writes into the tree. (`gitleaks dir` skips what `.gitignore` names, such as `node_modules`, but not other
   files a job creates.)
   It is measured, not a gate: a count above 0 does not stop the release (the gate is step 2), and a scan that fails
   leaves the field out, never 0 (ADR-0003).
4. **One reviewed config per repository**, `.gitleaks.toml` at its root, used by both steps. It extends the default
   rules (`[extend] useDefault = true`) and adds allowlists by path or by regex, each with a `description` saying why
   the match is not a secret. An inline `gitleaks:allow` comment is accepted for a single line. Fingerprints in
   `.gitleaksignore` are not used for the tree, because a tree fingerprint names a line number, which moves.
   A change to the config is a change to a gate and goes through a pull request like one.
5. **Repository level, like Scorecard.** The scan covers the whole tree, not one artifact's paths, so `secrets_found`
   is written in the top-level `security` object and never in a package's (ADR-0004, ADR-0005). In a repository with
   several artifacts, each artifact's file carries the same count.
6. **Output stays redacted.** Both steps pass `--redact`, print only the rule, the file and the line, and upload no
   report as an artifact. A value never reaches a log, a `metrics.json` or the page.
7. **The page flags it.** Needs attention gains 🔴 for a repository whose latest release has `secrets_found` above 0,
   once per repository. The row on each section stays as it is.
8. **Before the first count, each tree is brought to 0.** Real secrets are removed and revoked (finance-tools'
   Brightspace debug HTML and the token in its fixture are deleted or replaced by synthetic values), and false
   positives go into `.gitleaks.toml`. The history is not rewritten and not scanned by the gates; this ADR's one-time
   scan is its record.

## Alternatives ruled out

- **Scanning the whole history at every tag.** The count would include every revoked secret forever, so it could
  never reach 0 without rewriting history, and a revoked key is not a risk in the release.
- **Scanning only the tag's tree, with no pull request gate.** The count would find a secret only after it was merged,
  and usually after it was pushed to more places. The gate is what keeps the count at 0.
- **Scanning in the collector.** The collector reads `metrics.json` and the release assets; it does not check out the
  repositories, and measuring stays in them (ADR-0001, ADR-0002).
- **GitHub Secret Protection for the private repositories.** Paid, and it produces alerts, not a figure in
  `metrics.json`. It would complement this rather than replace it, and can be added later without changing the format.
- **One reusable workflow, here or in `jan-ru/.github`.** ADR-0001 allows it for checks that are the same everywhere,
  but the pull request step has to run inside each repository's existing required check (my-svelte-app's ruleset binds
  to the job `test`), and the step is a few lines. A shared workflow can replace the copies later if they drift.
- **detect-secrets or TruffleHog.** detect-secrets works from a baseline file of every current finding, which is the
  fingerprint problem of step 4 at a larger scale. TruffleHog's strength is verifying a secret against its service by
  sending the value there; with verification off, it has no advantage over gitleaks.

## Consequences

- **A pushed secret is still pushed.** The gate stops it reaching `main`, but a value in a pull request's commits is
  already on GitHub, and stays readable in the pull request after a squash merge. Revoke it. A local pre-commit or pre-push hook would catch
  it earlier; each repository may add one, and this ADR does not require it.
- **False positives fail a pull request** until they are allowed in `.gitleaks.toml`, which is one more file to review.
  That is the price of a count that can be trusted.
- **The pull request gate needs the base commit**, so its checkout fetches enough history (`fetch-depth: 0`, or the
  pull request's commits and its base). The presence check of step 2 turns a clone without them into a failure rather than a silent pass.
- **The version changes only when a repository bumps its pin**, together with its hash, as for Scorecard. A new
  gitleaks version can add rules and so new findings; that shows on the bump's own pull request.
- **Implementation, one pull request per repository:** the config, the pull request step, the release-run count and
  the cleanup of step 8; then one here for the Needs attention flag, its test and the README.

## Clarification, 2026-11-26: the Context7 keys are revoked

The maintainer revoked both Context7 keys from the scan on 2026-11-26: the live key in cap-tools'
`duck_ui5/.vscode/settings.json` (removed from the tree in cap-tools#216) and the older one in the history of
finance-tools' `.kiro/settings/mcp.json` files. They stay readable in those histories, but no longer work. Their
replacement is kept only in the maintainer's user-level Claude Code configuration, outside every repository.

## Clarification, 2026-12-18: control-tower scans itself

control-tower was left out: the one-time scan covered the three sources then, and control-tower does not release, so
step 3's "release run" had no counterpart and its row read "not measured". It now follows the decision as a source
like any other. Its `metrics.yml`, which builds its `metrics.json` on every push to `main`, counts the tree with
jan-ru/.github's shared gitleaks action straight after the checkout (step 3, at the measured commit instead of a tag);
`validate.yml` gains the `Secrets (gitleaks)` check on each pull request's commits (step 2), which its ruleset requires;
and `.gitleaks.toml` holds the default rules and no allowlist (step 4). Step 8 needed nothing: gitleaks 8.30.1 found no
secret in its tree or its history on 2026-12-18.
