# Release overview: one PDF per audience with every release, from one generator here

- **Date:** 2026-12-18
- **Status:** first part: the curation's schema, the Cover, In the system, Design and Decisions pages, and the print.
  The Releases, Quality and security, and Roadmap pages, the fiches and a repository's own pages follow; the design
  page waits on the C4 model's format (ADR-0040 part 7).
- **Decision record:** [ADR-0040](../adr/0040-one-release-overview.md); what it reads:
  [ADR-0022](../adr/0022-decisions-in-the-index.md) (decision records), [ADR-0015](../adr/0015-dependency-graph.md) and
  [ADR-0039](../adr/0039-deploy-targets.md) (edges and deploy targets)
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
- uses: actions/checkout@<sha> # v7.0.1, the tagged commit
  with:
    persist-credentials: false
- uses: jan-ru/control-tower/overview@<sha> # 2026.12.DD
  with:
    out: release-assets   # the directory the release job uploads; default `overview`
```

The action sets up Python 3.14 and Playwright's Chromium, and runs `scripts/overview.py` with the tag (`tag`, default
the pushed ref) and the repository (`root`, default `.`). Locally, with a control-tower checkout beside the repository:
`python3 ../control-tower/scripts/overview.py --repo jan-ru/<name> --tag 2026.12.18 --no-pdf` writes the HTML only.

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

[[themes]]                         # optional: the Decisions page's groups, in order
title = "Releases"
adrs = ["0001", "0012"]            # record numbers, the leading digits of the file name; "ADR-0012" also reads
```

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
- The pages are, in order: Cover (the audience's title and reader, the project's summary, the tag, the tagged commit's
  date and the commit), In the system, Design and Decisions. Everything shown is escaped, and the page fetches nothing
  from elsewhere, so it prints offline.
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
  records are one group. A record's number is the leading digits of its file name, `ADR-` dropped. A title's
  `code` spans are shown as code.
  `scripts/test_overview.py::Decisions::test_accepted_records_are_grouped_by_theme_then_the_rest`
  `scripts/test_overview.py::Decisions::test_a_theme_lists_only_accepted_records_and_an_empty_group_is_left_out`
  `scripts/test_overview.py::Decisions::test_without_themes_the_accepted_records_are_one_group`
  `scripts/test_overview.py::Decisions::test_a_record_number_is_read_from_a_file_name_or_a_theme_entry`
  `scripts/test_overview.py::Pages::test_a_record_title_s_code_spans_are_shown_as_code_and_the_rest_escaped`
- The HTML is printed to an A4 PDF by Chromium through Playwright, with backgrounds; Playwright is needed only to
  print.
  `scripts/test_overview.py::Printing::test_the_html_is_printed_to_an_a4_pdf_by_chromium`

## Out of scope, for now

- The Releases, Quality and security, and Roadmap pages, the fiches and a repository's own pages (ADR-0040 parts 3 and
  6): the next part.
- The C4 model and its views on the Design page: after the later ADR that chooses its format. The ArchiMate views an
  audience may name come with the finance audience.
