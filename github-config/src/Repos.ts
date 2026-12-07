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

export const OWNER = "jan-ru"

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
}

/** The repositories this stack manages. */
export const managed: ReadonlyArray<Settings> = [
  {
    name: "a-bos-effect",
    visibility: "public",
    defaultBranch: "main",
    deleteBranchOnMerge: true
  },
  {
    name: "my-svelte-app",
    visibility: "public",
    homepage: "https://my-svelte-app-alpha.vercel.app",
    defaultBranch: "main",
    deleteBranchOnMerge: true
  },
  {
    name: ".github",
    visibility: "public",
    description: "GitHub profile and default community health files",
    defaultBranch: "main",
    deleteBranchOnMerge: false
  },
  {
    name: "businessglossary",
    visibility: "public",
    description:
      "Research plan on setting up a business glossary at the start of an enterprise software implementation project.",
    homepage: "https://jan-ru.github.io/businessglossary/",
    defaultBranch: "master",
    deleteBranchOnMerge: false
  },
  {
    name: "phd-research",
    visibility: "public",
    description: "PhD research monorepo (lss_greenbelt, yr2_website, biblatex2qmd)",
    defaultBranch: "main",
    deleteBranchOnMerge: false
  },
  {
    name: "finance-tools",
    visibility: "private",
    description: "Finance tools monorepo (fintran, B2T, fpa, excel2budget, DBT_CDS, FPA_Arquero, xaf)",
    defaultBranch: "main",
    deleteBranchOnMerge: true
  },
  {
    name: "cap-tools",
    visibility: "private",
    description:
      "SAP CAP/UI5 tools monorepo (cap_aas, cap9ui5_3apps, cap_data, cap_oclif_keycloack, cap_cds_fiori, duck_ui5)",
    defaultBranch: "main",
    deleteBranchOnMerge: true
  },
  {
    name: "control-tower",
    visibility: "private",
    description:
      "Cross-repo quality, security and performance indicators: one metrics format, collected centrally; gates stay in each repo",
    defaultBranch: "main",
    deleteBranchOnMerge: false
  },
  {
    name: "syncdb",
    visibility: "private",
    defaultBranch: "main",
    deleteBranchOnMerge: false
  }
]

/**
 * Archived repositories: listed so nobody adds them to `managed` by mistake, and never
 * declared as resources. They stay as they are.
 */
export const archived: ReadonlyArray<string> = ["exact", "analytics-dashboard"]

/** The repository whose files GitHub uses as defaults for every other one. */
export const DOT_GITHUB = ".github"
