# Browser: the index in a static page

- **Date:** 2026-12-09
- **Status:** third layer of #42
- **Decision records:** [ADR-0021](../adr/0021-static-browser.md), [ADR-0022](../adr/0022-decisions-in-the-index.md)
  (decision records), [ADR-0023](../adr/0023-changes-between-two-indexes.md) (changes between two indexes),
  [ADR-0024](../adr/0024-first-cut-features.md) (first cuts)
- **Code:** [`browser/`](../../browser/index.html) (`ct.js`, `history.js`, `render.js`, `app.js`), tests in
  [`scripts/test_browser.py`](../../scripts/test_browser.py)

## Goal

Click through what [`ct`](ct.md) answers: repositories, packages, directories, modules, features, specs, tests, decision records and what changed since an earlier index,
the gaps and search, with red on what is missing, from `index.json` alone ([index](index.md)).

## Usage

Open `browser/index.html` from a checkout, or serve the directory (`python3 -m http.server -d browser`). It reads
`index.json` from the `history` branch; `?index=<url>` reads another, and "Open a file" a local copy, such as the index
[`ct index`](ct.md) builds: `~/.cache/ct/local-index.json` (`$XDG_CACHE_HOME/ct/` when that is set).

| Hash | Shows | As |
|---|---|---|
| `#/` | every repository, its metrics and any read error | `ct repos` |
| `#/show/<ref>` | a repository, package, directory, module, feature, spec, decision record or test, with its specs, tests, modules and a feature's decisions; `?uncited=1`, `?limit=0` | `ct show <ref> --specs --tests --modules` |
| `#/features/<repo>` | features, `?spec=with` or `?spec=without` | `ct features` |
| `#/gaps/<repo>` | features without a spec, statements without a test, uncited tests per repository | `ct gaps` |
| `#/adrs/<repo>` | decision records with their status, date and the features naming each; `?unnamed=1`, `?status=<text>`; `?sort=record\|status\|date\|features`, `&desc=1` (the page's order, not a `ct` flag) | `ct adrs` |
| `#/find/<text>` | features, statements, modules and tests holding the text | `ct find` |
| `#/about/<topic>` | what a feature, a spec, a statement and a test are, and what "no spec", "first cut", "untested" and an uncited test mean, and the quality loop; a topic scrolls to its paragraph | none |
| `#/changes/<repo>` | what changed from an earlier version of the index to the one shown: features, statements, decision records, metrics; `?since=<commit or date>`, else the version last shown, else the newest earlier one that differs | `ct changes <old> --repo <repo>` |

The search box goes to a reference when one matches what was typed, and finds the text otherwise.
The repositories page says how many changes there are since the version this browser last showed it, and links them.

## Behaviour

- `ct show` answers as `ct.py` does, as JSON, for every kind of reference (a decision record included), every flag,
  and either index version, with decision records or without.
  `scripts/test_browser.py::Views::test_show_answers_as_ct_does_for_every_reference_and_flag_from_either_index_version`
- `repos`, `features`, `gaps` and `find` answer as `ct.py` does.
  `scripts/test_browser.py::Views::test_repos_features_gaps_and_find_answer_as_ct_does`
- The metrics line, on the repositories page and a repository's page, ends with `N lines of code` when the index counts
  them, and says nothing about lines otherwise.
  `scripts/test_browser.py::Page::test_the_metrics_line_adds_the_lines_of_code_when_the_index_counts_them`
- `adrs` answers as `ct.py` does, from an index with decision records or without, for every filter.
  `scripts/test_browser.py::Views::test_adrs_answers_as_ct_does_from_an_index_with_decision_records_or_without`
- `changes` answers as `ct.py` does for every pair of indexes: alike, one with decision records and one without, a
  repository added, removed or unreadable on one side, a metric with its keys in another order, and for `--repo`.
  `scripts/test_browser.py::Views::test_changes_answers_as_ct_does_for_every_pair_of_indexes`
- The earlier version `#/changes` compares with is, in this order: `?since=` (a commit by its first digits, or a date,
  which takes the last version committed on or before that day); else the version this browser last showed, when it
  is older than the one shown (a newer or equal one is ignored); else the newest of up to three earlier versions that
  differs, or the oldest of them when none does. A `?since=` that is neither a commit nor a date, or names no version,
  says so.
  `scripts/test_browser.py::History::test_since_takes_a_commit_or_the_last_version_on_or_before_a_date`
  `scripts/test_browser.py::History::test_without_since_the_version_last_shown_else_up_to_three_earlier_ones_newest_first`
- A version of the index is the oldest commit on `history` dated at or after its `generated_at`, and none when GitHub's
  list does not reach back to it.
  `scripts/test_browser.py::History::test_an_index_is_the_oldest_version_committed_at_or_after_it_was_generated`
- Without GitHub's list (its API answers 60 requests an hour without a token), only a full commit in `?since=` names
  the earlier version, and the page says so; an index from `?index=` or a chosen file has no earlier version but one
  named by `?since=`. The list comes from `api.github.com`, the earlier index from `raw.githubusercontent.com` at its
  commit.
  `scripts/test_browser.py::History::test_without_github_s_list_or_the_history_branch_only_since_can_name_the_earlier_version`
- A statement reads without its citations and the commas between them, as in `ct`'s text.
  `scripts/test_browser.py::Views::test_a_statement_reads_without_its_citations_and_the_commas_between_them`
- The route is the location hash, and a reference survives it whole (its `/` and `#` included).
  `scripts/test_browser.py::Page::test_a_route_is_the_location_hash_and_a_reference_survives_it_whole`
- Each view is a page that links to what it names (repositories, features, specs, tests, modules) and marks red a
  feature without a spec, an untested statement, an uncited test and a read error.
  `scripts/test_browser.py::Page::test_each_view_is_a_page_linking_to_what_it_names_and_red_marks_what_is_missing`
- A first cut is not marked red: it reads "first cut" in muted text where a feature without a spec reads "no spec",
  and the Gaps page leaves it out, as `ct gaps` does.
  `scripts/test_browser.py::Page::test_a_first_cut_is_not_marked_red_and_not_listed_as_a_gap`
- The About page explains a feature, a spec and its statements, how they relate to tests, each label ("no spec",
  "first cut", "untested", an uncited test), and the quality loop with its drawing (ADR-0028), a paragraph each; the
  header links to it.
  `scripts/test_browser.py::Page::test_the_about_page_explains_each_word_and_label_and_the_header_links_to_it`
- "no spec", "first cut" and "untested" link to their paragraph of the About page.
  `scripts/test_browser.py::Page::test_no_spec_first_cut_and_untested_link_to_their_paragraph_of_the_about_page`
- Tests and modules are paged at 100, with links to show all and to switch between all tests and the uncited ones.
  `scripts/test_browser.py::Page::test_tests_and_lists_are_paged_with_links_to_all_and_to_only_the_uncited`
- A reference that matches nothing shows the error with links to its near matches.
  `scripts/test_browser.py::Page::test_a_reference_that_matches_nothing_shows_the_error_and_links_its_near_matches`
- A decision record links to its file on GitHub at the indexed commit, to the records it supersedes and is
  superseded by, and to the features that name it; a feature lists its records or says they were not read, and a
  record it names that the index does not list shows as plain text marked "(not in the index)", not as a link; the
  repositories page counts each repository's records and links to them; the decisions page counts its records after
  its heading, and keeps an active `?status=` on its "all" and "named by no feature" links.
  `scripts/test_browser.py::Page::test_a_decision_links_to_its_file_at_the_indexed_commit_its_supersessions_and_the_features_naming_it`
- The decisions page sorts by any of its four columns, each header a link that sorts by it and, when it is the
  sorted column, turns the order around; an empty value sorts last either way and ties keep the index's order. Its
  status links, one per first word of a status with its count, filter by that word and keep the sort; the active
  one is not a link. A record's GitHub link sits beside its path, so no column is without a header, and a date
  does not wrap at its hyphens.
  `scripts/test_browser.py::Page::test_the_decisions_page_sorts_by_a_column_and_filters_by_the_first_word_of_a_status`
- A GitHub link into a private repository reads "GitHub (private)", with a title saying that GitHub shows 404 unless
  you are signed in with access; one into a public repository, or one the index does not mark, reads "GitHub".
  `scripts/test_browser.py::Page::test_a_link_into_a_private_repository_says_so_and_why_github_may_answer_404`
  `scripts/test_browser.py::Page::test_a_decision_links_to_its_file_at_the_indexed_commit_its_supersessions_and_the_features_naming_it`
- Every text from the index is escaped.
  `scripts/test_browser.py::Page::test_every_text_from_the_index_is_escaped`
- The changes page names the earlier version by its commit, linked to it on GitHub, and the shown one the same when
  GitHub's list holds it (else "the index shown"); each with when it was generated. It says why the earlier one was
  chosen: asked for, last seen, "the newest earlier version that differs", or "the oldest of the last N earlier
  versions; none of them differs", N the number it tried, at most 3 ("the only earlier version, which does not differ"
  when it tried one). What the shown index has links to its page: a feature added or that gained or lost its spec, a
  statement's spec, a decision record added or changing status, a repository added or changed. What only the earlier
  index had (a feature, statement or record removed, a repository removed) is plain text, with a link to its file on
  GitHub at the earlier index's commit; an added statement links to its file at the shown index's commit.
  `scripts/test_browser.py::Page::test_the_changes_page_names_both_versions_and_links_what_each_change_names`
  `scripts/test_browser.py::Page::test_an_empty_comparison_and_an_unread_repository_say_so_and_a_repository_narrows_it`
- Each changed repository's section opens with its changes counted by kind (features, statements, decisions,
  metrics), kinds with none left out; a repository added or removed is reported alone, without counts. The
  statements of a spec only one index has fold under one line, "new spec <path>: N statements added" or "removed
  spec <path>: N statements removed", that opens to list them; a spec on both sides lists its statements.
  `scripts/test_browser.py::Page::test_a_new_or_removed_spec_folds_its_statements_and_each_repository_counts_its_changes`
- A comparison without changes says "Nothing changed", a repository read in only one of the two says what was not
  compared, and `#/changes/<repo>` keeps one repository, a name in neither showing the near matches.
  `scripts/test_browser.py::Page::test_an_empty_comparison_and_an_unread_repository_say_so_and_a_repository_narrows_it`
- `#/changes` shows that it is loading the earlier index until it is in, never another page; the repositories page
  holds the place of its "N changes since your last visit" line, a link to `#/changes?since=<that version>`, which
  reads "the index's metrics changed since your last visit" when only the index's own metrics changed and is empty
  when nothing did; the header links to `#/changes`.
  `scripts/test_browser.py::Page::test_the_changes_route_waits_for_the_earlier_index_and_the_repositories_page_holds_the_visit_line`
- Every text on the changes page is escaped, from either index and from GitHub's list.
  `scripts/test_browser.py::Page::test_every_text_on_the_changes_page_is_escaped`
- GitHub's list of versions is asked for at most once per page load, only for `#/changes` or a repositories page whose
  last-shown version differs.
  `scripts/test_browser.py::App::test_github_s_list_is_asked_for_once_per_page_load_only_for_changes_or_a_repositories_page_seen_older`
- The earlier index is downloaded at its commit, up to three of them when looking for one that differs (one that
  differs has a change, or an index metric that changed; a repository that only moved its commit does not count).
  `scripts/test_browser.py::App::test_looking_for_an_earlier_index_that_differs_downloads_at_most_three_and_a_moved_commit_alone_is_alike`
- The earlier index is fetched with the default cache, the branch's index and GitHub's list revalidated.
  `scripts/test_browser.py::App::test_the_earlier_index_is_fetched_at_its_commit_with_the_default_cache_the_others_revalidated`
- A failure shows its reason on the changes page and changes nothing elsewhere.
  `scripts/test_browser.py::App::test_a_failure_shows_its_reason_on_the_changes_page_and_changes_nothing_elsewhere`
- Opening another file while the comparison loads drops it, and the new index starts its own.
  `scripts/test_browser.py::App::test_opening_another_file_while_the_comparison_loads_drops_it_and_the_new_index_starts_its_own`
- The repositories page's line comes after its first render, and only while it is still shown.
  `scripts/test_browser.py::App::test_the_visit_line_comes_after_the_first_render_only_while_the_repositories_page_is_shown`
- The line says nothing when no change was found, and stays for the page load, refilled each time the repositories
  page is shown.
  `scripts/test_browser.py::App::test_the_visit_line_says_nothing_without_a_change_and_is_refilled_for_the_page_load`
- Only once the line is shown, or on a first visit, is the version shown remembered, by its `generated_at`, in this
  browser's local storage, and never one older than what is remembered.
  `scripts/test_browser.py::App::test_a_first_visit_remembers_the_version_shown_and_never_one_older_than_what_is_remembered`
  `scripts/test_browser.py::App::test_the_visit_line_comes_after_the_first_render_only_while_the_repositories_page_is_shown`
- Nothing is remembered for an index from `?index=` or a chosen file.
  `scripts/test_browser.py::App::test_nothing_is_remembered_for_an_index_from_the_index_parameter_or_a_chosen_file`
- When GitHub's list answers but no longer reaches back to the remembered version, the version shown is remembered and
  no line appears.
  `scripts/test_browser.py::App::test_when_github_s_list_no_longer_reaches_the_version_remembered_the_shown_one_is_remembered_no_line`
- The index is read from `?index=<url>`, else from the `history` branch, or from a file chosen in the page.
  `scripts/test_browser.py::App::test_the_index_is_read_from_the_index_parameter_else_from_the_history_branch_or_from_a_chosen_file`
- `#/about/<topic>` scrolls to that paragraph once the page is shown; a topic is lowercase words joined by hyphens, and
  anything else, or a topic with no paragraph, scrolls nowhere.
  `scripts/test_browser.py::App::test_an_about_topic_scrolls_to_its_paragraph_and_nothing_else_does`
- The About page shows even when no index has loaded.
  `scripts/test_browser.py::App::test_the_about_page_shows_when_no_index_has_loaded`

## Out of scope

- Spec contents beyond the statements, and a decision record's text: each links to its file on GitHub at the indexed
  commit.
- The dependency graph (`dependencies.json`) and package-level edges, which #42 also names; a later view.
- Hosting: GitHub Pages needs a workflow and the repository setting (ADR-0021).
