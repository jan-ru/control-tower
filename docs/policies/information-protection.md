# Information Protection Policy

- **Status:** Approved, version 1.5, 2027-01-01
- **Owner:** the owner (see the [System Control Policy](system-control.md))
- **Approved:** 2026-12-12, by the owner ([ADR-0032](../adr/0032-information-protection-policy-approved.md)); version 1.1
  with [ADR-0034](../adr/0034-the-offsite-backups-secrets-and-frequency.md); version 1.2 with
  [ADR-0036](../adr/0036-history-kept-at-least-a-year.md); version 1.3 with
  [ADR-0050](../adr/0050-each-repository-reports-for-itself.md); version 1.4 with
  [ADR-0054](../adr/0054-traffic-counts-and-warnings.md); version 1.5, the names of tokens in §6, by the owner's merge of
  #PRNUM
- **Related:** [Vision](../vision.md), [System Control Policy](system-control.md), [Approved third parties](third-parties.md),
  [Delegation schedule](delegations.md), [ADR-0029](../adr/0029-company-data-is-confidential-and-lives-in-a-store-per-company.md)
  (company data)

## 1. Purpose

Information in the system is kept only where it is allowed to be, seen only by those allowed to see it, sent only to
the parties allowed to receive it, and kept no longer than needed. The [Vision](../vision.md) asks that the system can
be trusted with clients' and students' data; this policy says how.

## 2. Scope

- **The system and its infrastructure**, as defined in the [System Control Policy](system-control.md).
- **The agents** that work for the owner, and the accounts they use.
- **The third parties** that receive any of the system's information.
- **The data stores** that hold Confidential information outside the repositories (§5), although they sit on the
  owner's machine.
- The owner's machines are otherwise outside the scope.

## 3. External obligations

- This policy applies on top of the GDPR and of the contracts with clients. It is never weaker than either.
- Where a client contract is stricter, the contract wins for that client's information.

## 4. Classification

| Class | What | Examples |
|---|---|---|
| **Public** | May be published | Code, tests, docs, specs, release assets, a public repository's own report, public reference data (NYU, World Bank) |
| **Internal** | Not published, but harmless if seen | Application logs without personal data; a private repository's own report; the report app's combined view and weekly records (ADR-0050), and its traffic counts (ADR-0054) |
| **Confidential** | Harm, or a legal or contractual duty, if seen by the wrong party | Company data, of every company the system runs: a client's, or one of the owner's own, the demo company included (its figures, documents, policies, risks, appetite and control results); students' data (results, feedback, submissions); other personal data, such as email addresses |
| **Secret** | Grants access | API keys, tokens, session secrets, the infrastructure state and its store's credentials |

When in doubt, use the higher class.

The view that control-tower collects on its `history` branch was made under version 1.2 and stays public until
control-tower#235 removes it. That is a known exception (§10).

## 5. Where information may be

- **Repositories hold Public information only.** Nothing Confidential or Secret is committed, not even to a branch, a
  pull request description or a test fixture. A test uses made-up data.
- **Internal information** is shown only where its readers are. A private repository's report may be in the summary and
  the log of that repository's own workflow runs, and in the report app's store. It is not committed to a repository.
- **Confidential information lives outside every repository**, in the place the application that uses it defines:
  - in the browser of the person who opened it;
  - in a client's own file;
  - in a data store outside every checkout: `finance-data`, with one directory per company, and `finance-courses` for
    students' data (located by `FT_DATA_DIR` and `FT_COURSES_DIR`, finance-tools' ADR-088). A data store is encrypted
    on disk and backed up off the machine, encrypted before it leaves, so the backup's provider holds ciphertext only
    and is on the [approved list](third-parties.md).

  A server keeps it no longer than the request that uses it, unless a decision record says otherwise.
- **Secrets live only in a secret store:**
  - the hosting provider's environment variables;
  - GitHub's repository secrets;
  - the infrastructure code's remote state;
  - the owner's macOS login Keychain, for the secrets a scheduled job on the owner's machine needs
    ([ADR-0034](../adr/0034-the-offsite-backups-secrets-and-frequency.md)).

  A secret is never printed, logged, committed, or pasted into a conversation with an agent.
- **Logs and metrics hold no Confidential or Secret information.** A person appears only as a keyed hash. An error
  appears only as its class name, never as upstream text that could carry data.

## 6. Access

- **Least privilege.** A person, an agent or a token gets only the access its task needs, and only for as long as it
  needs it.
- **People.** Sign-in to a private application is by an approved identity provider, against an explicit allow-list
  that is checked again on every request. Admin rights are a separate, shorter list.

  For an application that shows Internal information and nothing higher, a one-time code sent to an address on the
  allow-list is accepted too. The application checks the sign-in on every request, and a sign-in lasts at most
  24 hours, so a person taken off the list has no access after that.
- **Agents** use the owner's tools and accounts only through the access the owner granted to the session. They never
  widen their own permissions.
- **A token's name says who uses it.** At the service that issues it, a token is named after the place that holds it and
  its name there: `github: infra/production/CLOUDFLARE_API_TOKEN` is the secret `CLOUDFLARE_API_TOKEN` in the
  environment `production` of the repository infra. A secret of a whole repository leaves the environment out. Its entry
  in Bitwarden has the same name. The name holds no rights and no date: those change, and the service shows them. Each
  use has a token of its own, so that one can be withdrawn without breaking another. A token from before version 1.5
  gets its name when it is next changed.
- **Review.** Every six months the owner reviews the allow-lists, the admin lists and the tokens, and removes any
  access that is no longer needed.

## 7. Third parties

- Only a party on the [approved list](third-parties.md) receives the system's information. The list states what each
  may receive, by class.
- An AI service may receive Confidential information only if the list names it for that class, and only as far as
  the task needs.
- An agent does not put the owner's name, email address or project details into a request to an outside service,
  unless the owner asks.

## 8. Retention

| Kind | Kept until |
|---|---|
| Students' data | The end of the course, plus three months |
| Client data | The end of the engagement, plus three months |
| The owner's own companies' data, the demo company's included | Ten years after the end of the financial year it belongs to |
| Application logs | The hosting provider's default retention |
| The report app's weekly records, and their second copy | 53 weeks |
| A repository's daily report in the report app | The next report replaces it |
| The report app's traffic counts per site and per Worker | 400 days |
| The view on control-tower's `history` branch | control-tower#235 removes it |

At the end of its period the information is deleted. Its backups are deleted within 30 days after that
([Service Continuity Policy](service-continuity.md), §5).

## 9. Incidents

- **A Secret that leaves its store**, for example by a commit or a log line, is revoked and replaced at once. Removing
  it from history is not enough. Containing it is allowed while the owner is reachable but not at work (delegation D-2).
- **Confidential information that reaches a place it may not be** is removed. The owner assesses the harm and reports
  it where the GDPR or a client contract requires.
- Every incident gets an issue that records what happened and what was changed so it does not happen again. The issue
  never repeats the Confidential or Secret content.

## 10. Compliance and review

- Checks enforce this policy wherever they can decide it:
  - secret scanning of every pull request;
  - tests that no upstream text reaches a log or a visitor;
  - tests that no `console` call escapes the logging module.
- A known exception is recorded as the [System Control Policy](system-control.md) says (§7).
- The owner reviews this policy at least once a year, after every incident, and whenever a new kind of information or
  a new third party enters the system.
