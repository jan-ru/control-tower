# Vision

- **Status:** Draft, 2026-12-12
- **Owner:** the owner (see the [System Control Policy](policies/system-control.md))
- **Below it:** the [System Control Policy](policies/system-control.md), the
  [Information Protection Policy](policies/information-protection.md), the
  [Service Continuity Policy](policies/service-continuity.md) and the
  [Service Level Policy](policies/service-level.md). Each repository's own mission fits within this
  vision.

A point on the horizon, not a plan: it says where the system is heading, so that the weekly review can choose what to
work on next.

## The system

A business operating system: a set of tools that work together so that AI agents can run part of a company, under the
control of its owner.

The agents' work centres on the company's financial and governance functions:
- its books and reports;
- planning and valuation;
- investment;
- control and compliance.

## Whom it serves

Clients, in three ways:
- **Demonstration.** Clients see these functions run by agents, in a demo company that runs on the system itself.
- **Education.** Clients, students among them, learn these functions with it.
- **Operations.** It supports clients in running these functions in their own company.

## The system and the company

The system and the company it runs are kept apart, and so are their controls:
- **System controls** keep the system itself under control: its code, infrastructure, tests and information. They live
  in control-tower.
- **Company controls** keep the company's financial and governance functions under control. They live in a-bos.

The line runs between code and content. The code of every tool, a-bos's included, is the system. A company's data,
whether a client's or the owner's own, is the company's: it is Confidential and kept outside the repositories, one
store per company ([ADR-0029](adr/0029-company-data-is-confidential-and-lives-in-a-store-per-company.md)). Company
controls rely on the system controls: a control that the system performs is only as reliable as the system.

## The point on the horizon

A company whose financial and governance functions are run by agents, and whose owner governs them from one model,
through several views, each for one concern ([ADR-0030](adr/0030-several-views-of-one-model.md)), in a weekly rhythm. The agents' autonomy grows one explicit delegation at a time
([Delegation schedule](policies/delegations.md)), never by a jump.

## What good looks like

- Every part of the system is known, tested and observable.
- It can be trusted with clients' and students' data.
- One person can keep it under control in a weekly rhythm.

## What it is not

- Not a platform or a product for sale.
- No work outside the repositories in scope.
