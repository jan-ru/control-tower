# Release overview: one PDF per audience with every release, from one generator here

- **Date:** 2026-12-18
- **Status:** every common page but the fiches, a repository's own pages, and the print. The design page and the
  fiches wait on the C4 model's format (ADR-0040 part 7).
- **Decision record:** [ADR-0040](../adr/0040-one-release-overview.md); what it reads:
  [ADR-0022](../adr/0022-decisions-in-the-index.md) (decision records), [ADR-0015](../adr/0015-dependency-graph.md) and
  [ADR-0039](../adr/0039-deploy-targets.md) (edges and deploy targets), [ADR-0003](../adr/0003-metrics-format-v1.md)
  (the metrics, and "not measured")
- **Code:** [`scripts/overview.py`](../../scripts/overview.py), tests in
  [`scripts/test_overview.py`](../../scripts/test_overview.py); run by
  [`overview/action.yml`](../../overview/action.yml) in each repository's release job, and on every change here in
  [`validate.yml`](../../.github/workflows/validate.yml) over control-tower's own [`docs/overview.toml`](../overview.toml)

## Goal

Every release hands its readers, who do not open GitHub, one PDF that says what the repository is, where it sits in the
system, how it is designed and what it has decided: the same pages for every repository, so finance-tools,
my-svelte-app and cap-tools stop keeping a generator each.

## Running it in another repository

```yaml
permissions:
  contents: read
  issues: read                     # the roadmap's open issues
steps:
  - uses: actions/checkout@<sha> # v7.0.1, the tagged commit
    with:
      fetch-depth: 0               # the previous tag and what was merged since
      persist-credentials: false
  # ... the steps that write metrics.json and sbom.cdx.json
  - uses: jan-ru/control-tower/overview@<sha> # 2026.12.DD
    with:
      out: release-assets          # the directory the release job uploads; default `overview`
      metrics: release-assets/metrics.json
      sbom: release-assets/sbom.cdx.json
      pages: overview-pages        # optional: the repository's own pages, *.html
      # preview: "true"            # on a pull request: a preview of the commit, for every audience, no tag
```

The action sets up Python 3.14 and Playwright's Chromium, and runs `scripts/overview.py` with the tag (`tag`, default
the pushed ref), the repository (`root`, default `.`), the files given, and `token` (default the job's) for the open
issues. Locally, with a control-tower checkout beside the repository: `python3 ../control-tower/scripts/overview.py
--repo jan-ru/<name> --tag 2026.12.18 --no-pdf` writes the HTML only; `--no-issues` skips `gh api`.

## The curation: `docs/overview.toml`

```toml
[project]
name = "cap-tools"
summary = "One paragraph: what the repository is."

[[audiences]]                      # one overview each, for the tags of its train
id = "platform"                    # lowercase words joined by hyphens: the file is overview-platform.pdf
title = "cap-tools release overview"
reader = "Who it is for, on the cover."
train = ""                         # optional: what comes before YYYY.0M.0D in its tags, such as "edu-"
intro = "Optional: a paragraph on the cover."
focus = []                         # optional: the systems in its focus, for the fiches to come
changelog = "CHANGELOG.md"         # optional: the changelog of this train's releases

[[themes]]                         # optional: the Decisions page's groups, in order
title = "Releases"
adrs = ["0001", "0012"]            # record numbers, the leading digits of the file name; "ADR-0012" also reads;
                                   # a record path ("docs/adr/0012-calver.md") where two series share a number

[[lanes]]                          # optional: the roadmap's lanes of open issues, in order
title = "Now"
labels = ["lane:now"]              # an issue with any of them; the first lane that has it wins

[[later]]                          # optional: what is planned but has no issue yet
title = "A web version"
text = "Optional: a line on it."
lane = "Now"                       # optional: shown in that lane; without, at the page's end

[intros]                           # optional: a common page's opening paragraph
decisions = "Four ideas recur: ..."  # also in_the_system, design, releases, quality, roadmap

[[history]]                        # optional: what came before the first release
date = "2026-05"
text = "Started as cap9."
```

`[project]` may also set `releases_shown`, the releases on the Releases page (default 5).

## Behaviour

- A curation that follows the schema is read: the project, its audiences with their trains, and the themes with their
  record numbers.
  `scripts/test_overview.py::Curation::test_a_curation_that_follows_the_schema_is_read`
  `scripts/test_overview.py::Build::test_control_tower_s_own_curation_follows_the_schema`
- Every way a curation breaks the schema is named at once: an unknown table or key, a missing or mistyped key, an
  audience id that is not lowercase words joined by hyphens or is used twice, a theme entry that is not a record
  number, a missing `[project]` or no audience, and text that is not TOML.
  `scripts/test_overview.py::Curation::test_every_way_a_curation_breaks_the_schema_is_named`
  `scripts/test_overview.py::Curation::test_a_curation_needs_a_project_and_an_audience`
  `scripts/test_overview.py::Curation::test_an_audience_id_used_twice_fails`
  `scripts/test_overview.py::Curation::test_text_that_is_not_toml_fails_with_its_error`
- A tag selects the audiences of its train: the train's prefix, then exactly `YYYY.0M.0D`.
  `scripts/test_overview.py::Audiences::test_a_tag_selects_the_audiences_of_its_train`
- A release writes one overview per audience of its train, as `overview-<id>.html` and its PDF; with `--no-pdf`, the
  HTML alone.
  `scripts/test_overview.py::Build::test_a_release_writes_one_overview_per_audience_of_its_train`
  `scripts/test_overview.py::Build::test_the_html_alone_is_written_without_printing`
- A missing `docs/overview.toml`, a curation that breaks the schema, or a tag no audience's train matches fails with
  the problem named, and nothing is written; the command line needs a repository and a tag.
  `scripts/test_overview.py::Build::test_a_missing_curation_fails_and_names_itself`
  `scripts/test_overview.py::Build::test_a_broken_curation_or_a_tag_of_no_train_writes_nothing`
  `scripts/test_overview.py::Build::test_the_command_line_needs_a_repository_and_a_tag`
- The common pages are, in order: Cover (the audience's title and reader, the project's summary, the tag, the tagged
  commit's date and the commit), In the system, Design, Decisions, Releases, Quality and security, and Roadmap.
  Everything shown is escaped, and the page fetches nothing from elsewhere, so it prints offline.
  `scripts/test_overview.py::Pages::test_the_document_has_the_pages_in_order_and_escapes_what_it_shows`
- In the system shows where the repository deploys and what it is declared to use, from control-tower's
  `dependencies.toml` and `sources.toml` at the action's commit; what it uses that its own workflows and manifests
  state, read as `scripts/dependencies.py` reads them; and what is declared to use it or collects from it. A repository
  that deploys nothing, or uses no other repository, says so.
  `scripts/test_overview.py::InTheSystem::test_deploys_and_edges_come_from_control_tower_and_the_repository_s_own_files`
  `scripts/test_overview.py::InTheSystem::test_a_repository_that_deploys_nothing_says_so`
- The Design page says the C4 model is not there yet, until its format is decided.
  `scripts/test_overview.py::Pages::test_the_design_page_says_the_model_is_not_there_yet`
- Decisions groups the records, parsed as the index parses them (a README is not one): each theme's accepted records
  in the theme's order, the other accepted ones, the proposed ones, and those no longer in force (superseded, rejected,
  deprecated). A theme lists only accepted records, a group with none is left out, and without themes the accepted
  records are one group. A record's number is the leading digits of its file name, `ADR-` dropped. Code spans in a
  title are shown as code.
  `scripts/test_overview.py::Decisions::test_accepted_records_are_grouped_by_theme_then_the_rest`
  `scripts/test_overview.py::Decisions::test_a_theme_lists_only_accepted_records_and_an_empty_group_is_left_out`
  `scripts/test_overview.py::Decisions::test_without_themes_the_accepted_records_are_one_group`
  `scripts/test_overview.py::Decisions::test_a_record_number_is_read_from_a_file_name_or_a_theme_entry`
- A theme may name a record by its path, with or without `.md`, where two series of records share its number (a
  repository's ADRs and a part's own, such as finance-tools' and a-bos's). A number that several records share, or a
  path that is no record, fails the build with the theme and the records named, and nothing is written, rather than
  showing one of them, or none, without a word.
  `scripts/test_overview.py::Decisions::test_a_theme_names_a_record_by_path_where_two_series_share_its_number`
  `scripts/test_overview.py::Decisions::test_a_shared_number_or_a_path_of_no_record_in_a_theme_is_named`
  `scripts/test_overview.py::Pages::test_a_record_title_s_code_spans_are_shown_as_code_and_the_rest_escaped`
- The roadmap, lanes, *Later* items, history, `releases_shown` and a train's own changelog are read from the
  curation; lanes without labels, a history entry without a date, a `releases_shown` below 1 or not a whole number,
  and such a key that is not a list of tables are named.
  `scripts/test_overview.py::CurationMore::test_the_roadmap_history_and_changelog_keys_are_read`
  `scripts/test_overview.py::CurationMore::test_lanes_later_and_history_that_break_the_schema_are_named`
- Releases reads the audience's changelog in the Keep a Changelog form: each `## [version]` section with its date,
  newest first, `[Unreleased]` and the link definitions left out. It shows the tag's section and the ones before it, up
  to `releases_shown`, then the curated history before the first release. A tag with no section, or no changelog, is
  said so.
  `scripts/test_overview.py::Releases::test_a_changelog_s_released_sections_are_read_newest_first`
  `scripts/test_overview.py::Releases::test_the_tag_s_section_and_those_before_it_are_shown_up_to_the_curated_number`
  `scripts/test_overview.py::Releases::test_a_tag_with_no_section_or_no_changelog_says_so`
  `scripts/test_overview.py::Releases::test_the_history_before_the_first_release_follows_the_releases`
- A section's Markdown is rendered as the changelogs write it: headings, top-level items with their continuation lines
  (a nested item joins its parent), paragraphs, code spans, bold, and a link as its text.
  `scripts/test_overview.py::Releases::test_a_section_s_headings_items_and_paragraphs_are_rendered`
- Quality and security shows the release run's metrics.json (ADR-0003): tests, line coverage, type and lint errors,
  known vulnerabilities with their scanner, secrets found and the Scorecard score, each that is absent reading "not
  measured"; Lighthouse only when measured; the gates and the packages. Without a metrics.json it says nothing was
  measured, and one that measures another commit than the release's is flagged.
  `scripts/test_overview.py::Quality::test_every_figure_measured_is_shown_and_the_rest_reads_not_measured`
  `scripts/test_overview.py::Quality::test_lighthouse_is_shown_only_when_measured`
  `scripts/test_overview.py::Quality::test_without_a_metrics_json_the_page_says_nothing_was_measured`
  `scripts/test_overview.py::Quality::test_a_metrics_json_of_another_commit_is_flagged`
  `scripts/test_overview.py::Quality::test_gates_and_packages_are_listed`
- The SBOM gives the number of components, of distinct licences they state, and of components that state none; an
  SBOM that records no licence at all says so instead of counting none.
  `scripts/test_overview.py::Quality::test_an_sbom_s_components_and_distinct_licences_are_counted`
  `scripts/test_overview.py::Quality::test_an_sbom_that_records_no_licences_says_so_instead_of_counting_none`
- Roadmap lists what was merged since the train's previous tag, from the squash merges' `(#N)` subjects; the train's
  first release says so, and a shallow checkout says why nothing is listed. Then the open issues (pull requests left
  out, read a hundred at a time) by lane, each in the first lane whose labels it has, with how many are in no lane, or
  only how many are open when there are no lanes; then the curated *Later* items.
  `scripts/test_overview.py::Roadmap::test_what_was_merged_since_the_train_s_previous_tag_is_listed`
  `scripts/test_overview.py::Roadmap::test_a_shallow_checkout_says_why_nothing_merged_is_listed`
  `scripts/test_overview.py::Roadmap::test_open_issues_are_read_a_hundred_at_a_time_without_pull_requests`
  `scripts/test_overview.py::Roadmap::test_an_issue_is_in_the_first_lane_whose_labels_it_has`
  `scripts/test_overview.py::Roadmap::test_issues_that_cannot_be_read_are_said_so_and_later_items_close_the_page`
- Open issues that cannot be read do not refuse the release: the roadmap says they were not read.
  `scripts/test_overview.py::BuildMore::test_issues_that_cannot_be_read_do_not_refuse_the_release`
- A repository's own pages, each `*.html` of the directory given, by name, follow the common pages as they are.
  `scripts/test_overview.py::OwnPages::test_a_repository_s_own_pages_follow_the_common_ones_by_name`
- With everything given, an overview has every page in order; a metrics.json or SBOM given that cannot be read, or a
  pages directory that is not one, fails with each named, and nothing is written.
  `scripts/test_overview.py::BuildMore::test_a_release_with_everything_given_has_every_page`
  `scripts/test_overview.py::BuildMore::test_a_given_file_that_cannot_be_read_fails_and_writes_nothing`
- A page's intro, from `[intros]`, opens it; a key for a page that does not exist is named.
  `scripts/test_overview.py::Intros::test_a_page_s_intro_is_read_and_opens_the_page`
  `scripts/test_overview.py::Intros::test_an_intro_for_a_page_that_does_not_exist_is_named`
- A *Later* item with a lane is shown in that lane, after its open issues, and the others at the page's end; a lane
  that no `[[lanes]]` title names is named.
  `scripts/test_overview.py::LaterLanes::test_a_later_item_with_a_lane_is_shown_in_that_lane_and_the_rest_at_the_end`
  `scripts/test_overview.py::LaterLanes::test_a_later_item_whose_issues_were_not_read_is_still_shown`
  `scripts/test_overview.py::LaterLanes::test_a_later_item_in_a_lane_that_does_not_exist_is_named`
- A preview (`--preview`, the action's `preview`) is of the checked-out commit, for every audience: the cover says it
  is not a release, Releases shows the newest released sections, and the roadmap reads what was merged since the
  train's newest tag. The previous tag is always one the commit contains.
  `scripts/test_overview.py::Preview::test_a_preview_is_of_the_commit_for_every_audience`
  `scripts/test_overview.py::Preview::test_a_preview_reads_what_was_merged_since_the_train_s_newest_tag`
  `scripts/test_overview.py::Preview::test_a_tag_the_commit_does_not_contain_is_not_the_previous_release`
  `scripts/test_overview.py::Preview::test_the_command_line_takes_preview_instead_of_a_tag`
- Every printed page has a footer: the project, the tag (or the previewed commit) and the audience, and the page
  number of the page count.
  `scripts/test_overview.py::Footer::test_every_page_has_a_footer_with_the_release_and_the_page_number`
- The HTML is printed to an A4 PDF by Chromium through Playwright, with backgrounds; Playwright is needed only to
  print.
  `scripts/test_overview.py::Printing::test_the_html_is_printed_to_an_a4_pdf_by_chromium`

## Out of scope, for now

- The C4 model, its views on the Design page and the fiches: after the later ADR that chooses its format. The ArchiMate views an
  audience may name come with the finance audience.
