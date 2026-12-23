# Delegation schedule

- **Status:** Draft, version 0.4, 2026-12-23
- **Governed by:** [System Control Policy](system-control.md), §5 and §6

A delegation lets an action count as approved by the owner without the owner approving it separately. Each delegation
says what it covers and what it does not. An approval that is not listed here has not been given. Only the owner adds,
changes or removes a delegation, by a pull request in control-tower.

| # | When… | …this counts as approved | It does not cover | Since |
|---|---|---|---|---|
| D-1 | the owner asks for a release of a repository | merging that release's pull request once its CI is green and it is up to date with the default branch, and pushing the release tag on the merge commit, which deploys | any other pull request; a release whose CI is not green | 2026-12-08 |
| D-2 | a Secret has left its store, or production is harmed by the running release, and the owner is reachable but not at work | revoking and replacing the exposed secret; rolling production back to the previous release; in each case reporting it to the owner at once | any change to code; a merge; a new release; any change beyond containment; any action while the owner cannot be reached | draft |
| D-3 | Dependabot opens a pull request that updates dependencies within their major version (a patch or minor update, 0.x versions included, alone or in a group) | asking Dependabot to rebase it (`@dependabot rebase`); merging it by squash once its CI is green and it is up to date with the default branch | a major update; an update that moves a runtime line (AGENTS.md rule 4: Node, Python, `@types/node`); a pull request that changes anything besides dependency manifests and lockfiles, or holds a commit not made by Dependabot; CI that is red, pending or skipped as a whole; `gh pr merge --auto`; a release | 2026-12-23 |
