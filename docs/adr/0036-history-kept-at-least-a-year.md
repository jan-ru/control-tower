---
status: Superseded by ADR-0050
date: 2026-12-15
decision-makers: Jan-Ru Muller (sole maintainer)
---
# ADR-0036: The history branch keeps at least a year, not exactly a year

- **Proposed:** 2026-12-15, in control-tower#77.
- **Accepted:** 2026-12-15, by the owner's merge of control-tower#137.
- **Superseded by:** [ADR-0050](0050-each-repository-reports-for-itself.md) on 2026-12-30: 53 weekly records are kept,
  and the `history` branch goes when the new report has taken over. Until then it keeps what this decision says.
- **Component:** the [System Control Policy](../policies/system-control.md) (§3, Observable), the
  [Information Protection Policy](../policies/information-protection.md) (§8, Retention) and the
  [repository procedure](../procedures/repository.md) (a repository leaving)
- **Related:** [ADR-0002](0002-pull-metrics-do-not-push.md) (the history branch),
  [ADR-0032](0032-information-protection-policy-approved.md) (version 1.0),
  [ADR-0034](0034-the-offsite-backups-secrets-and-frequency.md) (version 1.1)

## Context

The System Control Policy says the `history` branch keeps one year, and the Information Protection Policy keeps the
weekly view for one year. Nothing prunes the branch, so it keeps everything since the first collection on
2026-11-22. The policies and the system disagree, and one of them has to move (control-tower#77).

Pruning would mean rewriting a branch whose commits are its record: each collection is a commit, and the report,
the trends and the what-got-worse comparison read back through them. A rewrite would need a force push by the
collector, which today only appends.

A retention period in the Information Protection Policy exists to limit how long information is held. The history
holds only Public information (System Control Policy §8): figures the repositories already publish. Holding it
longer harms no one.

## Decision

1. **The `history` branch keeps at least one year.** The System Control Policy (§3) and the Information Protection
   Policy (§8, "The weekly view") say "at least one year". Nothing is pruned.
2. **A repository that leaves keeps its collected history** on the branch, for at least a year (repository
   procedure).
3. The Information Protection Policy goes to **version 1.2**, and the System Control Policy, still a draft, to
   **version 0.6**.

## Consequences

- Good: the policies say what the system does; no prune job and no rewriting of the record.
- Good: trends and comparisons can reach further back than a year.
- Bad: the branch grows without limit. At about one commit a day of small JSON files this is not a concern for years;
  if it becomes one, a size limit is a new decision.
- Bad: "at least" sets no upper bound. That is acceptable only because the history holds Public information; if it
  ever held anything classed higher, this decision must be revisited.
