# Procedure: weekly review

- **Status:** Draft, version 0.6, 2026-12-13
- **ITIL 4 practice:** continual improvement, with the reviews that monitoring, information security, service
  continuity and service level management ask for ([ADR-0031](../adr/0031-itil-4-is-the-reference-for-the-practices.md))
- **Carries out:** [System Control Policy](../policies/system-control.md), §3 (Observable) and §7;
  [Information Protection Policy](../policies/information-protection.md), §6 and §8 (twice a year);
  [Service Continuity Policy](../policies/service-continuity.md), §5 (the backups);
  [Service Level Policy](../policies/service-level.md), §6 and §7
- **Related:** [Change](change.md), [Vision](../vision.md), [Engagement](engagement.md)

Every **Sunday** the owner reviews the system's state and the board, and decides the next week's work. The review is
recorded in an issue in control-tower titled `Weekly review YYYY-Www` (ISO week), opened at the start of the review and
closed at its end.

## Agenda

1. **The view.** Read the week's report on control-tower's `history` branch. Note what changed since last week:
   anything red, any repository that published nothing, any change in the number of open issues or untested
   statements. Check the date of the last successful backup of the data stores: the local backup more than a day
   old, or the off-site backup older than its frequency allows, is a fault and gets an issue
   ([Service Continuity Policy](../policies/service-continuity.md), §5). The off-site backup's date is in the latest
   run of finance-tools' `backup-freshness` workflow, and an open issue labelled `backup` there is the fault.
2. **In review.** Merge or send back every pull request waiting for the owner. Finishing comes before starting.
3. **The board, oldest first.** For each issue in progress: still moving? If not, say why on the issue, or move it
   back to Ready.
4. **Service levels** ([Service Level Policy](../policies/service-level.md), §5 to §7). Count the week's misses of
   each target: the days a web application failed its daily check, and how long each took to work again; the
   questions from clients and students left unanswered for more than 2 working days; the incidents that affected a
   client's work and were not told to the client the same working day; the deliverables and course feedback past
   their agreed date. A web application that missed Available this month, every missed date, and the same target
   missed two weeks running get an issue.
5. **Non-conformances.** Check the counts in the view: `untested` statements, ratchet baselines, the list of
   [infrastructure not yet in code](../policies/infrastructure-not-in-code.md), recorded "not affected" analyses,
   known test failures. A count that went up without a recorded reason is a fault, and gets an issue. And the
   engagements whose `delete_after` has passed: delete them ([Engagement](engagement.md), §4).
6. **Releases.** Decide which repositories release their merged changes this week (Change, §5).
7. **Refill Ready.** Look at the Inbox. Classify the issues worth doing next, measured against the
   [Vision](../vision.md), and move them to Ready. Close what is no longer worth doing, saying why.
8. **One improvement.** What is the one thing to do differently next week? It becomes an issue, or a change to a
   procedure.

## Twice a year

In the first review of January and of July, also review access, as the
[Information Protection Policy](../policies/information-protection.md) (§6) asks: the allow-lists, the admin lists and
the tokens: every person with access belongs to a running engagement's `access` line, or to the owner's own work
([Engagement](engagement.md)). And check retention (§8): every client and course directory has an `engagement.toml`,
and none is past its `delete_after`.

## Once a year

In the first review of January, also review the [Vision](../vision.md), the policies and these procedures. And
review the services' year ([Service Level Policy](../policies/service-level.md), §6): each target's misses, and
whether the catalogue and the targets still fit.

And prove the backups ([Service Continuity Policy](../policies/service-continuity.md), §5): restore the latest
off-site backup of each data store into a scratch directory, using the key's offline copy, compare it with the live
store, delete the scratch copy, and record the result. A failed restore gets an issue.

## When the scope changed

In the first review after a repository joined or left the system, also review both policies for the new scope
([A repository joins or leaves the system](repository.md)).

## After an absence

While the owner is absent, everything stops (System Control Policy, §5): work in progress stays where it is, and no
review is held. The first review after the owner returns covers every week missed: compare the view with the last
review's record, read every incident issue and every D-2 action of the period, and check that nothing reached `main`
or the infrastructure without the owner's approval. The review's issue is titled for the week it is held, and names
the weeks it covers.

## The record

The review's issue lists, in short: what the view showed, what was merged and released, what moved to Ready, the
service levels' misses, the non-conformances found, and the improvement decided. It holds no Confidential or Secret information: an engagement
appears only as a count, never by name.
