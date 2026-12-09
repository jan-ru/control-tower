# Information Protection Policy

- **Status:** Draft, version 0.1, 2026-12-09
- **Owner:** the owner (see the [System Control Policy](system-control.md))
- **Approved:** not yet
- **Related:** [System Control Policy](system-control.md), [Delegation schedule](delegations.md)

Items marked **[open]** wait for a decision by the owner.

## 1. Purpose

Information in the system is kept only where it is allowed to be, seen only by those allowed to see it, and sent only
to the parties allowed to receive it.

## 2. Scope

- **The system and its infrastructure**, as defined in the [System Control Policy](system-control.md).
- **The owner's working environment**, as far as it holds or reaches the system's information: the machines, the
  accounts, and the agents working for the owner.
- **The third parties** that receive any of that information.

## 3. Classification

| Class | What | Examples |
|---|---|---|
| **Public** | May be published | Code, tests, docs, specs, release assets, public reference data (NYU, World Bank) |
| **Internal** | Not published, but harmless if seen | The weekly view and its history; logs without personal data |
| **Confidential** | Harm or a legal duty if seen by the wrong party | Client data (a client's files and figures); personal data (email addresses, students' results) **[open]** |
| **Secret** | Grants access | API keys, tokens, session secrets, the infrastructure state's credentials |

When in doubt, use the higher class.

## 4. Where information may be

- **Public repositories hold Public information only.** Nothing Confidential or Secret is committed, not even to a
  branch or a pull request description, and not even in a test fixture. A test uses made-up data.
- **Confidential information lives outside every repository**, in the place the application that uses it defines:
  - in the browser of the person who opened it;
  - in a client's own file;
  - in a data directory outside every checkout **[open]**.

  A server keeps it no longer than the request that uses it, unless a decision record says otherwise.
- **Secrets live only in a secret store:**
  - the hosting provider's environment variables;
  - GitHub's repository secrets;
  - the infrastructure code's encrypted secrets **[open]**.

  A secret is never printed, logged, committed, or pasted into a conversation with an agent.
- **Logs and metrics hold no Confidential or Secret information.** A person appears only as a keyed hash. An error
  appears only as its class name, never as upstream text that could carry data.

## 5. Access

- **Least privilege.** A person, an agent or a token gets only the access its task needs, and only for as long as it
  needs it.
- **People.** Sign-in to a private application is by an approved identity provider, against an explicit allow-list
  that is checked again on every request. Admin rights are a separate, shorter list.
- **Agents** use the owner's tools and accounts only through the access the owner granted to the session. They never
  widen their own permissions.
- **Review.** The owner reviews the allow-lists, admin lists and tokens **[open: how often]**, and removes any access
  that is no longer needed.

## 6. Third parties

- **Only approved third parties receive the system's information.** The approved list states what each may receive,
  by class **[open: where the list lives]**. Examples:

  | Third party | May receive |
  |---|---|
  | GitHub | Public; Secret (repository secrets) |
  | Vercel, Cloudflare | Public; Secret (environment variables); Confidential in transit while a request is served |
  | FMP, Yahoo, Eulerpool | Public (tickers); Secret (their own key) |
  | AI services (Anthropic and others) | Public and Internal **[open: Confidential?]** |

- Nothing goes to a party that is not on the list. An agent does not put the owner's name, email address or project
  details into a request to an outside service, unless the owner asks.

## 7. Incidents

- **A Secret that leaves its store**, for example by a commit or a log line, is revoked and replaced at once. Removing
  it from history is not enough.
- **Confidential information that reaches a place it may not be** is removed. The owner assesses the harm, and any
  legal duty to report it **[open]**.
- Every incident gets an issue that records what happened and what was changed so it does not happen again. The issue
  never repeats the Confidential or Secret content.

## 8. Retention

- Confidential information is kept no longer than its purpose needs **[open: per kind]**.
- Logs are kept only as long as the hosting provider keeps them by default **[open]**.
- The weekly view keeps one year of history.

## 9. Compliance and review

- Checks enforce this policy wherever they can decide it:
  - secret scanning of every pull request;
  - tests that no upstream text reaches a log or a visitor;
  - tests that no `console` call escapes the logging module.
- A known exception is recorded as the [System Control Policy](system-control.md) says (§6).
- The owner reviews this policy at least once a year, after every incident, and whenever a new kind of information or
  a new third party enters the system.
