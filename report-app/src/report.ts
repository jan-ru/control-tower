// A repository's daily report, written by hand from schema/report.v1.schema.json, where each field is described.
// A part or field that is left out was not read, was not measured, does not apply or holds nothing: `not_read` tells
// what was not read, and left out is never 0.

export interface Report {
  readonly format: 1
  readonly made_at: string
  readonly repository: Repository
  readonly run: Run
  readonly measurements?: ReadonlyArray<Measurement>
  readonly releases?: Releases
  readonly delivery?: ReadonlyArray<Delivery>
  readonly advisories?: Advisories
  readonly dependencies?: ReadonlyArray<Dependencies>
  readonly jobs?: ReadonlyArray<Job>
  readonly production?: ReadonlyArray<ProductionDay>
  readonly counts?: Counts
  readonly links?: ReadonlyArray<Link>
  readonly flags: ReadonlyArray<Flag>
  readonly not_read: ReadonlyArray<NotRead>
}

export interface Repository {
  readonly name: string
  readonly id: number
  readonly private: boolean
  readonly default_branch: string
  readonly commit: string
}

export interface Run {
  readonly id: number
  readonly attempt: number
  readonly url?: string
  readonly program: string
}

export interface Measurement {
  readonly artifact?: string
  readonly commit: string
  readonly ref: string
  readonly measured_at: string
  readonly gates?: ReadonlyArray<Gate>
  readonly quality?: Quality
  readonly security?: Security
  readonly performance?: Performance
  readonly extra?: Readonly<Record<string, number | boolean>>
}

export interface Gate {
  readonly name: string
  readonly passed: boolean
}

export interface Quality {
  readonly coverage_pct?: number
  readonly lint_errors?: number
  readonly type_errors?: number
  readonly tests?: { readonly passed: number; readonly failed: number; readonly skipped?: number }
}

export interface Security {
  readonly vulnerabilities?: {
    readonly scanner: string
    readonly critical: number
    readonly high: number
    readonly medium?: number
    readonly low?: number
  }
  readonly secrets_found?: number
  readonly scorecard?: {
    readonly version: string
    readonly score: number
    readonly checks?: Readonly<Record<string, number>>
  }
}

export interface Performance {
  readonly lighthouse?: {
    readonly performance?: number
    readonly accessibility?: number
    readonly best_practices?: number
    readonly seo?: number
  }
}

export interface Releases {
  readonly last_change: string
  readonly latest: ReadonlyArray<Release>
  readonly without_metrics: ReadonlyArray<BareRelease>
  readonly without_sbom?: ReadonlyArray<BareRelease>
}

export interface Release {
  readonly artifact?: string
  readonly tag: string
  readonly published_at: string
  readonly url: string
  readonly commits_since: number
  readonly counted: "paths" | "repository"
  readonly unmatched?: number
}

export interface BareRelease {
  readonly tag: string
  readonly published_at: string
}

export interface Delivery {
  readonly artifact?: string
  readonly since: string
  readonly full: boolean
  readonly releases: number
  readonly settled: number
  readonly fix_releases: number
  readonly commits: number
  readonly lead_time_hours?: number
}

export interface Advisories {
  readonly source: "osv"
  readonly releases: ReadonlyArray<CheckedRelease | UnreadableRelease>
}

export interface UnreadableRelease {
  readonly artifact?: string
  readonly tag: string
  readonly sbom: "unreadable"
}

export interface CheckedRelease {
  readonly artifact?: string
  readonly tag: string
  readonly sbom: "read"
  readonly components: number
  readonly not_checked: number
  readonly ignored_analyses: number
  readonly counts: SeverityCounts
  /** `null` when the SBOM marks no tools, left out when the repository does not count them apart. */
  readonly development?: { readonly components: number; readonly counts: SeverityCounts } | null
  readonly found: ReadonlyArray<Advisory>
  readonly outside_stated_range?: ReadonlyArray<{ readonly id: string; readonly purl: string; readonly range: string }>
}

export interface SeverityCounts {
  readonly critical: number
  readonly high: number
  readonly medium: number
  readonly low: number
  readonly unscored: number
  readonly not_affected: number
}

export interface Advisory {
  readonly id: string
  readonly aliases?: ReadonlyArray<string>
  readonly purl: string
  readonly severity: "critical" | "high" | "medium" | "low" | "none" | "unscored"
  readonly score?: number
  readonly published?: string
  readonly unscored?: "no_cvss" | "cvss_v4_only"
  readonly development?: true
  readonly analysis?: { readonly justification: Justification }
}

export type Justification =
  | "code_not_present"
  | "code_not_reachable"
  | "requires_configuration"
  | "requires_dependency"
  | "requires_environment"
  | "protected_by_compiler"
  | "protected_at_runtime"
  | "protected_at_perimeter"
  | "protected_by_mitigating_control"

export interface Dependencies {
  readonly artifact?: string
  readonly tag: string
  readonly totals: { readonly direct?: number; readonly transitive?: number; readonly all: number }
  readonly direct?: ReadonlyArray<DirectDependency>
  readonly several_versions?: ReadonlyArray<{ readonly name: string; readonly versions: ReadonlyArray<string> }>
}

export interface DirectDependency {
  readonly name: string
  readonly version?: string
  readonly ecosystem: string
  readonly scope: "runtime" | "dev"
  readonly footprint: number
}

export interface Job {
  readonly name: string
  readonly kind: "schedule" | "dependabot" | "watched"
  readonly state: "ok" | "late" | "failing" | "disabled" | "missing" | "unrecognised"
  readonly schedule: ReadonlyArray<string>
  readonly last_run?: { readonly at: string; readonly conclusion: string; readonly url: string }
  readonly last_success?: { readonly at: string; readonly url: string }
}

export interface ProductionDay {
  readonly day: string
  readonly passed: boolean
  readonly failed_pages: ReadonlyArray<string>
  readonly pages: number
}

export interface Counts {
  readonly features?: number
  readonly features_without_spec?: number
  readonly specs?: number
  readonly statements?: number
  readonly statements_untested?: number
  readonly check_errors?: number
  readonly tests?: number
  readonly tests_uncited?: number
  readonly adrs?: number
  readonly adrs_unnamed?: number
  readonly baseline_files?: number
  readonly baseline_entries?: number
  readonly known_test_failures?: number
  readonly infrastructure_not_in_code?: number
  readonly loc?: number
  readonly loc_per_artifact?: Readonly<Record<string, number>>
  readonly open_issues?: number
}

export interface Link {
  readonly target: string
  readonly kind: "workflow" | "action" | "npm" | "python" | "submodule"
}

export type Level = "critical" | "failed" | "high" | "late" | "stale" | "note" | "unknown"

export interface Flag {
  readonly level: Level
  readonly area: "advisories" | "secrets" | "quality" | "measurement" | "releases" | "jobs" | "production"
  readonly artifact?: string
  readonly text: string
  readonly url?: string
}

export interface NotRead {
  readonly part:
    | "measurements"
    | "releases"
    | "delivery"
    | "advisories"
    | "dependencies"
    | "jobs"
    | "production"
    | "counts"
    | "open_issues"
    | "links"
  /** The class of the error: `HTTP 403`, `not readable` or `invalid`. */
  readonly why: string
}
