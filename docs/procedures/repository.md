# Procedure: a repository joins or leaves the system

- **Status:** Draft, version 0.4, 2027-01-02
- **Carries out:** [System Control Policy](../policies/system-control.md), §2 (Scope) and §9 (review when the scope
  changes); [Information Protection Policy](../policies/information-protection.md), §7 and §10
- **Related:** [Change](change.md), [Weekly review](weekly-review.md), [Vision](../vision.md)

A repository is in the system when it is listed in control-tower's `sources.toml`, and only then. This procedure says
what a repository must bring before that line is added, and what happens when it is removed.

## Joining

The work is one issue in control-tower, worked as the [change procedure](change.md) says, with sub-issues in the
joining repository where its own changes are needed. The repository joins when the owner merges the change to
`sources.toml`. Only its daily report follows after that (step 10).

1. **README and mission.** The repository's README follows the [README standard](../policies/readme.md). It states the
   mission in a few sentences, and the mission fits within the [Vision](../vision.md).
2. **Settings as code.** The repository is declared in control-tower's `github-config` (`Repos.ts`), and the deploy
   has applied its settings and ruleset.
3. **Features and specs.** It has a `features.toml` that owns every tracked file, and as-built specs in
   `docs/specs/`; CI runs control-tower's `features.py` and fails on an orphan file or a citation that does not
   resolve. Statements not yet proved are marked `untested`: that count is its baseline.
4. **Metrics.** It publishes a `metrics.json` in the shared format, as a release asset or as a workflow artifact on
   `main`.
5. **Pull requests.** Its pull request template carries the Definition of Done ([Change](change.md), §4). The shared
   template in jan-ru/.github applies to a repository that has none of its own.
6. **Labels and board.** It has the `incident` label, and its new issues reach the board.
7. **Infrastructure.** Every resource it uses is declared in infrastructure code. A resource that already existed and
   is still set by hand is added to the [list of infrastructure not yet in code](../policies/infrastructure-not-in-code.md)
   in the same pull request, which says so; a new resource is never added that way.
8. **Third parties.** Every outside service it sends information to is on the
   [approved list](../policies/third-parties.md) for that class of information, before the repository joins
   (Information Protection Policy, §7). Adding a party to the list is a change to a governance document
   ([Change](change.md), §8), and the owner reviews the Information Protection Policy with it (§10).
9. **Join.** Add the repository to `sources.toml` in a pull request that links the issue. The owner's merge is the
   decision. The entry has the repository's `id` (GitHub's number for it) and `default_branch`: without them the
   [report app](../specs/report-app.md) cannot be built.
10. **Daily report.** The app that receives the daily reports has the list of repositories built in. It accepts
    a new repository's report only after a control-tower release and a run of infra's Deploy report app. Then add
    `.github/workflows/report.yml` to the repository: it calls control-tower's
    [`repository-report.yml`](../../.github/workflows/repository-report.yml) every day, pinned to a commit, as the other
    repositories do. Added earlier, every daily run fails with `not-listed`. Start one run by hand, and check that the
    app shows the repository as Complete.

## Leaving

1. Open an issue in control-tower that says why.
2. Remove the repository from `sources.toml` in a pull request that links the issue. Its collected history stays on
   the `history` branch, for at least a year.
3. Remove `.github/workflows/report.yml` from the repository. After the next control-tower release and run of infra's
   Deploy report app, the app no longer shows the repository, and the next report that arrives from another one
   removes its last report. A `report.yml` that stays fails every day from then on, with `not-listed`.
4. Remove its rows from the [list of infrastructure not yet in code](../policies/infrastructure-not-in-code.md).
   Whether `github-config` keeps managing its settings is the owner's choice: managing a repository's settings does not
   put it in the system.
5. Information the repository's applications held is kept and deleted as the
   [Information Protection Policy](../policies/information-protection.md) says (§8).

## After either

The scope has changed, so in the next [weekly review](weekly-review.md) the owner reviews both policies for the new
scope (System Control Policy, §9), and records the outcome in the review's issue. A change the review finds needed is
a change to a governance document ([Change](change.md), §8).
