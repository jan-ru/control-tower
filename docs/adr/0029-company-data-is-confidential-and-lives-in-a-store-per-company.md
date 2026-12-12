---
status: Accepted
date: 2026-12-12
decision-makers: Jan-Ru Muller (sole maintainer)
---
# ADR-0029: All company data is Confidential and lives outside the repositories, in a data store with one directory per company

- **Proposed:** 2026-12-12, when the vision's demo company, which runs on the owner's own companies, turned out to
  have no class in the Information Protection Policy.
- **Accepted:** 2026-12-12, by the owner.
- **Component:** the [Information Protection Policy](../policies/information-protection.md) (§2, §4, §5)
- **Related:** [ADR-0030](0030-several-views-of-one-model.md) (the views that show company data);
  finance-tools' ADR-088 (client data outside the repository, `FT_DATA_DIR` and `FT_COURSES_DIR`) and ADR-115 (the
  control evidence store per client)

## Context

The system runs companies: the owner's own, a demo company built on them, and, in operations, clients' companies. The
Information Protection Policy classed a client's files and figures as Confidential, but said nothing of the owner's own
companies, and so nothing of the demo company.

Where company data lives was already decided in finance-tools (ADR-088): outside every checkout, in `finance-data`,
one directory per company, and students' data in `finance-courses`. Those directories sit on the owner's machine, which
both policies leave out of scope, so the one place that holds Confidential information had no rule for encryption,
backup or access.

And one company's register of policies, risks and appetite is committed to finance-tools' `a-bos/policies/`, where
a-bos keeps the register's format.

## Decision

1. **All company data is Confidential**, whether the company is a client's or one of the owner's own, the demo company
   included: its figures, documents, policies, risks, appetite and control results.
2. **It lives in a data store, outside every repository.** The data stores are `finance-data` (one directory per
   company) and `finance-courses` (students' data), located by `FT_DATA_DIR` and `FT_COURSES_DIR` (finance-tools'
   ADR-088). One directory per company means that access, export and deletion happen per company.
3. **The data stores are in the Information Protection Policy's scope**, although they sit on the owner's machine,
   which stays outside it. A data store is encrypted on disk, and backed up off the machine, encrypted before it leaves,
   so the backup's provider holds ciphertext only. That provider is on the approved list of third parties before the
   first backup.
4. **The repositories keep the code**, the formats (such as the register's) and a made-up example company for tests.
   Company content found in a repository is a known non-conformance until it moves to its company's directory.
5. **The owner's own companies' data is kept ten years** after the end of the financial year it belongs to, then
   deleted. A client's data keeps its own period: the end of the engagement, plus three months.

Not decided here: a store in the cloud, with a bucket and a database per company, for when agents run there. It keeps
the same layout, and its provider needs approval for Confidential information.

## Consequences

- The Information Protection Policy names the company data, the data stores and the own companies' retention (§2, §4,
  §5, §8), and goes to version 0.5.
- One company's register in finance-tools' `a-bos/policies/` is a known non-conformance, until finance-tools#2119
  moves it.
- The data stores need encryption on disk and an encrypted off-machine backup (finance-tools#2120); the backup's
  provider joins the approved list in the same change.
- The weekly view, being Public, never shows company data, not even as counts (ADR-0030).
