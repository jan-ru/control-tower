# Docs site: the documents as a site

- **Date:** 2026-12-27
- **Status:** built on every pull request and for each release. jan-ru/infra publishes it from the release at
  `https://control-docs.jrmuller.nl`, behind a login, since 2026-12-27
- **Decision records:** [ADR-0047](../adr/0047-the-documents-as-a-site.md)
- **Code:** [`great-docs.yml`](../../great-docs.yml), [`scripts/docs_site.py`](../../scripts/docs_site.py),
  [`docs-site/action.yml`](../../docs-site/action.yml); tests in
  [`scripts/test_docs_site.py`](../../scripts/test_docs_site.py)
- **Related:** [self-metrics](self-metrics.md) (the release run)

## Goal

Read and search the documents in one place, without writing them differently.

## How it is built

`docs-site/action.yml` runs four steps, on a pull request (`validate.yml`) and at a release tag (`metrics.yml`):

1. `docs_site.py stage` writes copies of the documents and `great-docs.yml` into a folder.
2. `great-docs build` (0.17, with Quarto 1.11.9) makes the site there.
3. `docs_site.py finish` takes out a box that Great Docs adds without its files, and fails on a link that leads nowhere.
4. The result is packed as `docs-site.tar.gz`.

| Section | From |
|---|---|
| Home | `README.md` |
| Overview | `docs/vision.md`, `docs/governance.md`, `docs/services.md` |
| Policies, Procedures, Specs | the folder; Great Docs makes the index page |
| Decisions, Research | `docs/adr/`, `docs/research/`; the folder's README is the index page |

A new document in one of the folders is on the site by itself. One directly in `docs/` needs a line in `PLACES`.

## Behaviour

- Every document in the five folders is on the site, and so are the README, the vision and the two maps. A
  working document in `docs/designs/`, which is only ever on a branch, is not.
  `scripts/test_docs_site.py::Repository::test_every_document_has_a_place_on_the_site`
- No two documents have the same place, and none has that of an index page that Great Docs makes.
  `scripts/test_docs_site.py::Repository::test_no_document_takes_anothers_place_or_a_generated_index_pages`
- A copy whose name would start with a number, which Great Docs drops, starts with its folder's name.
  `scripts/test_docs_site.py::Repository::test_no_copys_name_starts_with_a_number`
- A link to a document on the site goes to its copy, with the same section; a link to one of the folders goes to its index
  page.
  `scripts/test_docs_site.py::Staged::test_a_link_to_a_published_document_goes_to_its_copy`
- A link to any other file goes to GitHub, at the release's tag or `main`.
  `scripts/test_docs_site.py::Staged::test_a_link_to_another_file_goes_to_github_at_the_ref`
- Web addresses, links within a page and anything written as code stay as they are.
  `scripts/test_docs_site.py::Staged::test_other_links_and_code_stay_as_they_are`
- The title moves from the heading to the front matter, beside what was there; a document without one stops the build.
  `scripts/test_docs_site.py::Staged::test_the_title_moves_to_the_front_matter`
  `scripts/test_docs_site.py::Staged::test_a_document_without_a_title_is_refused`
- A Mermaid diagram gets Quarto's form.
  `scripts/test_docs_site.py::Staged::test_a_diagram_gets_quartos_form`
- The README keeps its heading and loses its badges.
  `scripts/test_docs_site.py::Staged::test_the_readme_keeps_its_heading_and_loses_its_badges`
- `finish` names each link to a page or a section that the site does not have, and exits 1.
  `scripts/test_docs_site.py::Finish::test_a_link_that_leads_nowhere_fails_and_is_named`
- It passes a site whose links all lead somewhere, and takes the box out of the home page.
  `scripts/test_docs_site.py::Finish::test_a_whole_site_passes_without_the_box`
- A folder without a home page is no site.
  `scripts/test_docs_site.py::Finish::test_a_folder_without_a_home_page_fails`
- The site is built on every pull request, with the same action as a release's.
  `scripts/test_docs_site.py::Workflow::test_a_pull_request_builds_the_site_as_a_release_does`

## Known gaps

- Links to GitHub and other sites are not checked.
- How a page looks is not tested: the size of the diagrams and the tables is style in `great-docs.yml`, checked by eye.
- The pages load some styles and scripts from cdnjs and jsDelivr, as Great Docs makes them.
- A document outside `docs/`, such as `github-config/README.md`, is not on the site; links to it go to GitHub.
