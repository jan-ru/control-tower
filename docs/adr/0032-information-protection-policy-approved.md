---
status: Accepted
date: 2026-12-12
decision-makers: Jan-Ru Muller (sole maintainer)
---
# ADR-0032: The Information Protection Policy is approved as version 1.0

- **Proposed:** 2026-12-12, in the review that new third parties call for (Information Protection Policy, §10).
- **Accepted:** 2026-12-12, by the owner.
- **Component:** the policies (`docs/policies/`)
- **Related:** [Information Protection Policy](../policies/information-protection.md),
  [Approved third parties](../policies/third-parties.md),
  [Change](../procedures/change.md) §8 (approving a draft as version 1.0 needs a decision record)

## Context

The Information Protection Policy has been a draft since it was written, at version 0.6 on 2026-12-12. On the same
day the approved third parties gained Sentry, Bitwarden, Coolify and the Hetzner app-hosting server (#113). Its §10
asks for a review whenever a new third party enters the system.

The review found three points where the policy doesn't yet name what jan-ru/infra's ADR-0001 brings:

- §5 lists where Secrets may live: the hosting provider's environment variables, GitHub's secrets and the
  infrastructure's remote state. It names neither Bitwarden, which infra makes the source of every key's value, nor
  Coolify, which holds the apps' environment variables until it's shut down.
- §8 keeps application logs for "the hosting provider's default retention". That doesn't cover Sentry, which now keeps
  errors, traces and logs.
- §5 says logs hold nothing Confidential. With Sentry receiving every app's telemetry, that holds only if each app keeps
  personal data out; Sentry's scrubbing is a second line.

## Decision

The owner approves the policy as it stands, as **version 1.0**. Its text is unchanged. The three points above are left
for a later version, each made as a change to the policy with its own decision record (System Control Policy, §9).

## Consequences

- Good: the policy is in force, not a draft. Its rules are now requirements, not intentions.
- Bad: until the later version, §5 and §8 don't name Bitwarden, Coolify or Sentry. Bitwarden isn't in use yet. Coolify
  is a hosting step and is shut down soon. Sentry's retention is its own default.
- Neutral: the review that the next new third party calls for starts from version 1.0.
