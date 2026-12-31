/**
 * jan-ru's repositories: the one place their settings are written down.
 *
 * `alchemy.run.ts` turns `managed` into `GitHub.Repository` resources, and `Security.ts`
 * derives each repository's reporting rule from its `visibility`. Nothing else in this
 * folder names a repository.
 *
 * The values are the live settings as of 2026-12-05, so the first `pnpm plan` adopts every
 * repository and changes nothing. Change a value here, run `pnpm plan`, and the plan shows
 * exactly that change.
 *
 * Only the settings named in `Settings` are managed. A setting left out is not reset to a
 * default: Alchemy sends only what is declared (`@alchemy.run/github` Repository.ts).
 */
import type { Shortfall } from "./Readme.ts"

export const OWNER = "jan-ru"

/** The number of the System board, the GitHub Project (v2) owned by `OWNER` that `github-config board` reads. */
export const BOARD = 4

export type Visibility = "public" | "private"

/** The settings this stack manages for a repository. */
export interface Settings {
  readonly name: string
  readonly visibility: Visibility
  readonly description?: string
  readonly homepage?: string
  readonly defaultBranch: string
  /** Delete a pull request's head branch once it is merged. */
  readonly deleteBranchOnMerge: boolean
  /**
   * The checks the default branch's ruleset requires, by the name CI reports (ADR-0020).
   * Empty for a repository without CI: its ruleset then has no required-checks rule.
   */
  readonly requiredChecks: ReadonlyArray<string>
  /** The repository keeps its ruleset as `.github/rulesets/main.json`, which `generate` writes. */
  readonly rulesetFile?: true
  /**
   * The Dependabot secrets the repository's workflows expect, by name. `check-live` reports one
   * that is not set. Nothing here holds or sets a value: Alchemy has no Dependabot secret resource,
   * and a token is created by hand, then stored with `gh secret set NAME --app dependabot`.
   */
  readonly dependabotSecrets?: ReadonlyArray<string>
  /**
   * Why the repository does not carry the shared block of `docs/policies/agents.md` in its
   * `AGENTS.md`. `check-live` then skips it and prints this reason. No repository sets it today.
   */
  readonly agentsOptOut?: string
  /**
   * What the root README fell short on when the standard came in (ADR-0046, measured 2026-12-24). `check-live` prints
   * these apart from its findings, and reports one that no longer holds, to be removed here. The list only shrinks.
   */
  readonly readmeShortfalls?: ReadonlyArray<Shortfall>
}

/** Squash only, as the ruleset allows (ADR-0020 decision 3): GitHub then offers no other button. */
export const MERGE_BUTTONS = { allowSquashMerge: true, allowMergeCommit: false, allowRebaseMerge: false } as const

/** The repositories this stack manages. */
export const managed: ReadonlyArray<Settings> = [
  {
    // Private since 2026-12-31 (control-tower#245). The owner decided that it stays private.
    name: "a-bos-effect",
    visibility: "private",
    description: "A learning port of finance-tools' a-bos to TypeScript with Effect, Effect UI and Alchemy",
    defaultBranch: "main",
    deleteBranchOnMerge: true,
    requiredChecks: ["check"],
    readmeShortfalls: ["has no badge", "has no Contents section", "has no Documentation section"]
  },
  {
    name: "my-svelte-app",
    visibility: "public",
    description: "SvelteKit app comparing valuation multiples from the NYU Stern (Damodaran) industry datasets",
    homepage: "https://my-svelte-app-alpha.vercel.app",
    defaultBranch: "main",
    deleteBranchOnMerge: true,
    requiredChecks: ["test"],
    readmeShortfalls: ["has no Contents section"]
  },
  {
    name: ".github",
    visibility: "public",
    description: "GitHub profile and default community health files",
    defaultBranch: "main",
    deleteBranchOnMerge: true,
    requiredChecks: ["test", "actionlint"],
    readmeShortfalls: ["title is not the repository's name", "has no Documentation section"]
  },
  {
    name: "businessglossary",
    visibility: "public",
    description:
      "Research plan on setting up a business glossary at the start of an enterprise software implementation project.",
    homepage: "https://glossary.jrmuller.nl",
    defaultBranch: "main",
    deleteBranchOnMerge: true,
    requiredChecks: ["test (3.14)", "test (3.15)", "secrets"],
    readmeShortfalls: ["has no badge", "has no Contents section", "has no Documentation section"]
  },
  {
    name: "phd-research",
    visibility: "public",
    description: "PhD research monorepo (lss_greenbelt, yr2_website, biblatex2qmd)",
    defaultBranch: "main",
    deleteBranchOnMerge: true,
    requiredChecks: [],
    readmeShortfalls: ["has no Contents section", "has no Documentation section"]
  },
  {
    name: "finance-tools",
    visibility: "private",
    description: "Finance tools monorepo (fintran, B2T, fpa, excel2budget, DBT_CDS, FPA_Arquero, xaf)",
    defaultBranch: "main",
    deleteBranchOnMerge: true,
    requiredChecks: ["QA gate", "Repo guards gate", "Quality checks gate"],
    rulesetFile: true,
    readmeShortfalls: ["title is not the repository's name", "has more than 3 badges", "has no Contents section"]
  },
  {
    name: "cap-tools",
    visibility: "private",
    description:
      "SAP CAP/UI5 tools monorepo (cap_aas, cap9ui5_3apps, cap_data, cap_oclif_keycloack, cap_cds_fiori, duck_ui5)",
    defaultBranch: "main",
    deleteBranchOnMerge: true,
    requiredChecks: ["Maintainability Index", "ESLint", "Dependencies (knip)", "TypeScript build (duck_ui5)", "TypeScript build (archi_bpmn)", "TypeScript build (cap_aas)", "TypeScript build (cap_oclif_keycloack)", "Tests (cap_aas)", "Data checks (cap_cds_fiori)", "Features", "Quality docs", "Tests (confluence_structure)", "Tests (analytics-core)", "Tests (duck_ui5)", "Tests (cap_oclif_keycloack)", "wdi5 UI tests (cap_cds_fiori)", "Secrets (gitleaks)"],
    rulesetFile: true,
    // dependabot-quality-docs.yml pushes the regenerated docs/quality with it (cap-tools#233): a
    // fine-grained token, Contents read and write on cap-tools only.
    dependabotSecrets: ["DEPENDABOT_DOCS_TOKEN"],
    readmeShortfalls: ["has no Contents section"]
  },
  {
    name: "control-tower",
    visibility: "public",
    description:
      "Cross-repo quality, security and performance indicators: one metrics format, collected centrally; gates stay in each repo",
    defaultBranch: "main",
    deleteBranchOnMerge: true,
    requiredChecks: ["validate", "Secrets (gitleaks)", "report-app"]
  },
  {
    name: "syncdb",
    visibility: "private",
    description: "Exports MS SQL Server tables to Parquet or DuckDB with Hive-style partitioning",
    defaultBranch: "main",
    deleteBranchOnMerge: true,
    requiredChecks: [],
    readmeShortfalls: ["title is not the repository's name", "has more than 3 badges", "has no Contents section"]
  },
  {
    name: "infra",
    visibility: "private",
    description:
      "Shared infrastructure for the jan-ru repositories: the Hetzner host, its Docker swarm and the Rivet control plane, with Alchemy and Effect",
    defaultBranch: "main",
    deleteBranchOnMerge: true,
    requiredChecks: ["features", "Secrets (gitleaks)", "check", "tui"],
    readmeShortfalls: ["has no badge", "has no Contents section", "has no Documentation section"]
  },
  {
    // Created 2026-12-17 (control-tower#154): the SAP Horizon tokens as one released source,
    // pinned by finance-tools (its ADR-140) and my-svelte-app. Its CI is businessglossary's shape.
    name: "design-tokens",
    visibility: "public",
    description: "SAP Horizon design tokens (Figma export, CC BY 4.0) and their renderers, released for the jan-ru apps",
    defaultBranch: "main",
    deleteBranchOnMerge: true,
    requiredChecks: ["test (3.14)", "test (3.15)", "features", "secrets"],
    readmeShortfalls: ["has no badge", "has no Contents section", "has no Documentation section"]
  }
]

/**
 * Archived repositories: listed so nobody adds them to `managed` by mistake, and never
 * declared as resources. They stay as they are.
 */
export const archived: ReadonlyArray<string> = ["exact", "analytics-dashboard"]

/** The repository whose files GitHub uses as defaults for every other one. */
export const DOT_GITHUB = ".github"
