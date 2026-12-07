/**
 * The security policy convention, written once.
 *
 * - A **public** repository takes reports through GitHub's private vulnerability reporting
 *   (the **Report a vulnerability** button), and has that feature turned on.
 * - A **private** repository cannot offer that button, so its policy points to
 *   [@jan-ru](https://github.com/jan-ru) or to an issue, which only people with access see.
 * - No policy gives an email address.
 *
 * `accountDefault` is jan-ru/.github's `SECURITY.md`, which GitHub shows for any repository
 * without its own. `audit` checks one repository's policy against the rule for its
 * visibility. Both are pure: `Cli.ts` does the reading and writing.
 */
import type { Visibility } from "./Repos.ts"

/** jan-ru/.github's `SECURITY.md`: the policy of every repository without its own. */
export const accountDefault = (owner: string): string =>
  `# Security policy

This is the default security policy for [@${owner}](https://github.com/${owner})'s repositories.
GitHub shows it for any repository that has no \`SECURITY.md\` of its own; a repository's own
policy takes precedence.

These are one-person projects. Replies are best effort; expect an acknowledgement within about
a week.

## Reporting a vulnerability

Please **do not open a public issue** for a security problem.

Report it privately through GitHub instead: go to the affected repository's **Security** tab and
choose **Report a vulnerability**
([GitHub docs](https://docs.github.com/en/code-security/security-advisories/guidance-on-reporting-and-writing-information-about-vulnerabilities/privately-reporting-a-security-vulnerability)).

Include the repository, what you found, where (file, commit or dependency), and how to reproduce
it if you can.

## Data

These repositories should never contain real client data, personal data or credentials. If you
find anything that looks like it, in a repository or its history, report it privately as above
rather than in an issue or pull request, so it can be removed without spreading it further.
`

/** What one repository's policy and settings look like from outside. */
export interface Observed {
  readonly name: string
  readonly visibility: Visibility
  /** The repository's own `SECURITY.md`; `undefined` when it has none and the default applies. */
  readonly policy: string | undefined
  /** Whether private vulnerability reporting is on; `undefined` where GitHub cannot say (private). */
  readonly privateReporting: boolean | undefined
}

/** One way a repository departs from the convention. */
export interface Finding {
  readonly repository: string
  readonly problem: string
}

const EMAIL = /[\w.+-]+@[\w-]+\.[\w.-]+/

/** The sentences of a policy, so a rule can look at one claim at a time. */
const sentences = (text: string): ReadonlyArray<string> =>
  text
    .replace(/\s+/g, " ")
    .split(/(?<=[.!?])\s+|\s-\s|\s\*\s/)

/**
 * A sentence that sends the reader to GitHub's button, rather than saying it is not there.
 * The button is named in bold (`**Report a vulnerability**`, `**Security → Report a
 * vulnerability**`); the plain words can be a verb ("Report a vulnerability by opening an issue").
 */
const offersButton = (sentence: string): boolean =>
  /\*\*[^*]*Report a vulnerability\*\*/.test(sentence) && !/not available/i.test(sentence)

const publicRules = (repo: Observed, policy: string): ReadonlyArray<string> => [
  ...(repo.privateReporting === false
    ? ["private vulnerability reporting is off, so the Report a vulnerability button is missing"]
    : []),
  ...(sentences(policy).some(offersButton) ? [] : ["the policy does not send reporters to Report a vulnerability"])
]

const privateRules = (owner: string, policy: string): ReadonlyArray<string> => [
  ...(sentences(policy).some(offersButton)
    ? ["the policy offers Report a vulnerability, which a private repository does not have"]
    : []),
  ...(policy.includes(`@${owner}`) || /\bissue\b/i.test(policy)
    ? []
    : [`the policy names neither @${owner} nor an issue as the way to report`])
]

/** Where `repo` departs from the convention. An empty list means it follows it. */
export const audit = (owner: string, repo: Observed): ReadonlyArray<Finding> => {
  const policy = repo.policy ?? accountDefault(owner)
  const problems =
    repo.visibility === "private" && repo.policy === undefined
      ? ["it has no SECURITY.md, so the account default applies, and it offers Report a vulnerability"]
      : [
        ...(EMAIL.test(policy) ? ["the policy gives an email address"] : []),
        ...(repo.visibility === "public" ? publicRules(repo, policy) : privateRules(owner, policy))
      ]
  return problems.map((problem) => ({ repository: repo.name, problem }))
}
