# Front door: one page that links to every app and site

- **Date:** 2026-12-27
- **Status:** built for each release. jan-ru/infra publishes it from the release at `https://jrmuller.nl`, open to
  everyone, since 2026-12-29
- **Decision records:** [ADR-0048](../adr/0048-one-front-door.md), [ADR-0021](../adr/0021-static-browser.md)
- **Code:** [`front-door/`](../../front-door/index.html) (`index.html`, `front-door.css`, `figures.js`, `app.js`), the
  release's archive in [`metrics.yml`](../../.github/workflows/metrics.yml); tests in
  [`scripts/test_front_door.py`](../../scripts/test_front_door.py)
- **Related:** [self-metrics](self-metrics.md) (the release run), [availability](availability.md) (the daily check)

## Goal

One public page that lists every app and site, with each one's latest release and last daily check. jan-ru/infra
publishes it at `jrmuller.nl`, and `www.jrmuller.nl` redirects to it (ADR-0048).

## The entries

| Name | Address | Access | Repository | Daily check |
|---|---|---|---|---|
| Business glossary | `https://glossary.jrmuller.nl/` | open | `jan-ru/businessglossary` | no |
| Valuation multiples | `https://my-svelte-app-alpha.vercel.app/` | open | `jan-ru/my-svelte-app` | yes |
| Repository reports | `https://report.jrmuller.nl/` | login | `jan-ru/control-tower` | no |
| Valuation multiples: API reference | `https://my-svelte-app-docs.pages.dev/` | open | `jan-ru/my-svelte-app` | no |
| finance-tools | `https://finance-docs.jrmuller.nl/` | login | `jan-ru/finance-tools` | no |
| cap-tools | `https://cap-docs.jrmuller.nl/` | login | `jan-ru/cap-tools` | no |
| control-tower | `https://control-docs.jrmuller.nl/` | login | `jan-ru/control-tower` | no |

## Usage

Serve the directory (`python3 -m http.server -d front-door`) and open `localhost:8000`.

To add or move an app, change its entry in `front-door/index.html` and the list in `scripts/test_front_door.py`, and
the table above. Its repository must be a source in `sources.toml`. Then release control-tower and
deploy with infra.

## Behaviour

The figures come from `<owner>/<repo>/releases.json` and, for an app with a daily check, `probe.json` on the `history`
branch.

- An entry shows its latest release with the release's date, and reads "Daily check: not measured" without a daily
  check.
  `scripts/test_front_door.py::Figures::test_an_entry_shows_its_latest_release_and_that_it_has_no_daily_check`
- Of several releases, the one published last is shown.
  `scripts/test_front_door.py::Figures::test_of_several_releases_the_one_published_last_is_shown`
- That holds for a release without a `metrics.json` too, which the collector lists apart.
  `scripts/test_front_door.py::Figures::test_a_newer_release_without_a_metrics_json_is_the_latest`
- A repository without a release reads "No release yet".
  `scripts/test_front_door.py::Figures::test_a_repository_without_a_release_says_so`
- The newest check reads "Up on" or "Problem found on", with its date.
  `scripts/test_front_door.py::Figures::test_the_newest_check_says_up_or_problem_found_with_its_day`
- A check more than 3 days old reads "Last checked on <date>, out of date", whatever its outcome.
  `scripts/test_front_door.py::Figures::test_a_check_more_than_three_days_old_is_out_of_date_and_neither_up_nor_down`
- An app that is checked but has no result yet reads "Daily check: not measured".
  `scripts/test_front_door.py::Figures::test_an_app_that_is_checked_but_has_no_result_yet_reads_not_measured`
- Dates are days in UTC, whatever the visitor's time zone.
  `scripts/test_front_door.py::Figures::test_days_are_utc`
- A releases file that does not load or is not as expected makes only its own entries read "Figures not available".
  `scripts/test_front_door.py::Page::test_a_file_that_does_not_load_or_is_not_as_expected_affects_only_its_own_entries`
- A daily check's file that does not load makes the entry read "Figures not available", and so does an unknown outcome
  of at most 3 days old.
  `scripts/test_front_door.py::Page::test_a_check_that_does_not_load_or_has_an_unknown_outcome_makes_the_entry_unavailable`
- A file that two entries need is asked for once.
  `scripts/test_front_door.py::Page::test_a_file_two_entries_need_is_asked_for_once`
- The page says "Figures collected on <date>." with the oldest collection among the files of the entries that show
  figures.
  `scripts/test_front_door.py::Page::test_the_figures_date_is_the_oldest_collection_among_the_files_read`
- That date counts the daily check's file too.
  `scripts/test_front_door.py::Page::test_the_figures_date_counts_the_daily_checks_file`
- It leaves out the files of an entry whose figures are not available.
  `scripts/test_front_door.py::Page::test_the_figures_date_leaves_out_the_files_of_an_entry_without_figures`
- The page reads the files as the collector writes them.
  `scripts/test_front_door.py::Collector::test_the_page_reads_what_the_collector_writes`
- A request is given up after 10 seconds.
  `scripts/test_front_door.py::Requests::test_a_request_is_given_up_after_10_seconds`
- A request sends no credentials and no referrer.
  `scripts/test_front_door.py::Requests::test_a_request_sends_no_credentials_and_no_referrer`
- `figures.js` runs before `app.js`, and the collection date has one place in the page.
  `scripts/test_front_door.py::Html::test_figures_js_runs_before_app_js_and_the_collection_date_has_one_place`
- Without a file read, the page shows no such date.
  `scripts/test_front_door.py::Page::test_no_date_is_shown_when_no_file_was_read`
- Text from the data goes into the page as text, never as HTML.
  `scripts/test_front_door.py::Page::test_text_from_the_data_is_put_in_as_text`
- Without JavaScript the page lists the seven apps and sites with their links and access, the business glossary first.
  `scripts/test_front_door.py::Html::test_the_entries_are_the_seven_apps_and_sites_with_the_glossary_first`
- Every entry says what it is for.
  `scripts/test_front_door.py::Html::test_every_entry_says_what_it_is_for`
- Every entry's repository is a source in `sources.toml`, and the repositories with an entry that shows a daily check
  are the sources that probe.
  `scripts/test_front_door.py::Html::test_every_repository_is_a_source_and_the_ones_with_a_daily_check_are_those_that_probe`
- The page's Content Security Policy allows its own scripts and style, and connections to
  `raw.githubusercontent.com` only; nothing is inline.
  `scripts/test_front_door.py::Html::test_the_policy_allows_the_pages_own_files_and_the_history_branchs_host_only`
- `front-door/` holds `index.html` and the files it loads, and nothing more.
  `scripts/test_front_door.py::Html::test_the_directory_holds_the_page_and_the_files_it_loads_and_nothing_more`
- A release packs those four files at the root of `front-door.tar.gz`.
  `scripts/test_front_door.py::Release::test_a_release_packs_the_four_files_at_the_root_of_the_archive`

## Out of scope

- Whether SvelteKit becomes the standard for web interfaces in every repository.
- One searchable library of every repository's documents, and a page for the report's figures.
- Daily checks for the other sites.
