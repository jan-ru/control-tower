# Design: size per repository, lines of code without tests (#126)

- **Status:** for the owner's approval; removed from the branch before the merge (change procedure, §3)
- **Class:** Architectural
- **Decision record:** ADR-0035 (Proposed in this branch), which supersedes ADR-0019
- **Touches:** [`scripts/index.py`](../../scripts/index.py), [`scripts/report.py`](../../scripts/report.py),
  [`browser/render.js`](../../browser/render.js); specs [index](../specs/index.md), [report](../specs/report.md),
  [browser](../specs/browser.md)

## Goal

One size figure per repository in the daily report: how much code it holds, without its tests. It is shown, never
flagged and never compared, like the delivery figures in Performance.

## Approach

The index counts it. `index.py` already downloads each repository's default branch head as one tarball and lists its
source files as modules (ADR-0017, ADR-0019), so the count needs no new request and no new token scope. These were
rejected:

- **A separate `sizes.py` and `sizes.json`.** It would download every repository a second time, or have to share the
  download with the index, and the browser and `ct` would need a second file.
- **A field in each repository's `metrics.json`.** It changes the shared format (change procedure, §7), so it needs a
  sub-issue and a release in every repository, and each repository would apply its own rules. It would also measure
  the release rather than the tree, which is closer to the other figures but not worth that cost.

## 1. What is counted

**A line** is a line with at least one non-whitespace character, comments included. The same rule holds for every
language and needs no parser; `grep -c .` checks it by hand. A file that is not valid UTF-8 is read with replacement
characters, never skipped.

**A file counts** when all three of these hold:

1. **Its extension is one of the index's source extensions** (`SOURCE`: `.py`, `.js`, `.jsx`, `.mjs`, `.cjs`, `.ts`,
   `.tsx`, `.mts`, `.cts`, `.svelte`, `.vue`, `.rs`, `.go`, `.cds`, `.sql`, `.sh`). Markup, styles, config and data
   files don't count.
2. **It is not test support:**
   - a file whose name is a test's (the current `is_test_file`: `test_*.py`, `*_test.py`, `*.test.*`, `*.spec.*`);
   - any file with a directory named `test`, `tests`, `__tests__`, `e2e` or `fixtures` anywhere in its path;
   - `conftest.py`.
3. **It is not generated or vendored:**
   - a file with a directory named `dist`, `build` or `vendor` anywhere in its path;
   - a `*.min.js` file;
   - a path that the repository's root `.gitattributes` marks `linguist-generated` or `linguist-vendored` (set, or
     `=true`). Only the root file is read, and only its plain patterns, matched as `git` matches them: a pattern
     without a `/` against the file name at any depth, one with a `/` against the path from the root, and a trailing
     `/**` for everything under a directory. Other attributes and nested `.gitattributes` files are ignored, and the
     spec says so.

**The modules list follows the same rule**, so LOC and the modules always agree. Test discovery doesn't change: test
ids still come from the test-named files only. The test-support rule is a new check, `is_test_support(path)`, beside
`is_test_file`, not a change to it. That way a helper under `tests/` is no longer a module, but it isn't treated as a
test file either.

## 2. What `index.json` holds

| Where | New field | Value |
|---|---|---|
| `repos.<repo>.modules[]` | `lines` | the file's line count |
| `repos.<repo>.packages[]` | `lines` | the sum over the modules whose `package` is this package |
| `repos.<repo>.metrics` | `loc`, `loc_files` | the repository's lines and the number of files counted |
| `metrics` (totals) | `loc`, `loc_files` | the sums over the repositories that have them |

- **The format version goes from 2 to 3.**
- **An entry kept from a repository that could not be read** (ADR-0017, point 6) has no `loc` when it predates v3. It
  adds nothing to the totals, and every reader shows it as not measured, never 0.
- **Lines in no package** (the root of a repository whose root is not a package) count in the repository's `loc` but
  in no package's `lines`.
- **Cost:** each counted file is read once more from the tarball that's already unpacked. The index grows by about
  one integer per module.

## 3. REPORT.md

The report reads `index.json` from the history directory it is given. That is a stored file, so ADR-0006's rule that
the report fetches nothing still holds.

- **A "Size" column in the Overview,** between Tests and Advisories. It holds the default branch's lines, with the
  branch and the short commit: `48,210 lines <sub>main · abc1234</sub>`.
- **Whole repository or in its packages.** For a repository with one artifact in `latest.json`, the cell is the
  repository's `loc`. For a repository with several (finance-tools: education and finance), each artifact's cell is
  the sum of `lines` over the packages that its newest `metrics.json` lists, matched by path, marked
  `<sub>in its packages</sub>`. When some of its package paths are not in the index, the cell falls back to the whole
  repository and names the missing paths, as the Releases table does: `<sub>no path for: a, b</sub>`.
- **Repositories that have published nothing** (`.github`, a-bos-effect, infra) still get a Size cell, since the index
  reads them; the rest of their row stays empty.
- **Not measured** when `index.json` is missing, the repository is not in it, or its entry has no `loc`.
- **The note under the Overview** says: size is non-blank lines of code without tests, counted on the default branch
  and not at the release like the other columns, with the rule pointing to ADR-0035.
- **Not in "Needs attention", not in Trends, never ranked.**

## 4. Browser and `ct`

- **The repositories page** adds `N lines of code` to each repository's metrics line (`metricsLine` in
  `browser/render.js`), and to the index's own line for the totals. Without `loc` it adds nothing.
- **`ct show`** already prints `metrics` and, with `--modules`, the modules, so it gets `loc` and `lines` with no
  change.
- **The changes view** (`#/changes`, `ct changes`) lists `loc` as a changed metric, like the other metrics.
- **What got worse** (ADR-0028) doesn't change: `WORSE` names its counts, and growth isn't worse.

## 5. Decision record

**ADR-0035, "The index counts each repository's size as non-blank lines of code without tests"**, Proposed in this
branch and set to Accepted in the PR's last commit before the merge.

- It records the line rule, the file rule, the default branch as the basis, and the rejected options above.
- It changes ADR-0019's definition of a module (ADR-0017, point 3), because test support and generated code are no
  longer modules. So it **supersedes ADR-0019**, and everything else in ADR-0019 stands.
- In the same PR, ADR-0019 gets the status `Superseded by ADR-0035` in its front matter and in the ADR index, plus a
  **Superseded by** line. Nothing else in it is rewritten.

## 6. Tests, written first

Every test runs with `python3 -m unittest discover -s scripts`, as `validate.yml` runs it.

**`scripts/test_index.py`**
- The line rule: blank and whitespace-only lines don't count, and comment lines do. A file that isn't valid UTF-8 is
  still counted.
- Each exclusion, one case apiece:
  - a test name;
  - each test directory name;
  - `conftest.py`;
  - `dist/`, `build/` and `vendor/`;
  - `*.min.js`;
  - a `linguist-generated` file name pattern;
  - a `linguist-vendored` directory pattern with `/**`;
  - an extension not in `SOURCE`.
- A helper under `tests/` is no longer a module, and no test id is lost (test discovery is unchanged).
- The sums: package `lines`; the repository's `loc` and `loc_files`, including lines in no package; the totals.
- `VERSION == 3`. A kept pre-v3 entry adds nothing to the totals.

**`scripts/test_report.py`**
- One artifact gives the whole repository's figure.
- Several artifacts each give "in its packages".
- A missing package path falls back to the whole repository and names the path.
- A repository that published nothing still gets its size.
- A missing `index.json`, or an entry without `loc`, shows _not measured_.
- The Overview note is there. Size raises nothing under "Needs attention".

**`scripts/test_browser.py`**
- `metricsLine` shows `N lines of code` when `loc` is there, and nothing when it isn't.

## 7. Documentation

- **Specs:** the index, report and browser specs get statements for the behaviour above, each citing its tests.
- **Code docstrings:** `index.py`'s and `report.py`'s module docstrings describe the new figure.
- **`collect.yml`'s header** says the index now also counts lines; newly needed: none.
- **ADR index:** the ADR-0035 row, and ADR-0019's new status.
- **`features.toml`:** registers ADR-0035 with the index feature, and the report feature if it names ADRs.
- **This design and its plan** are removed before the merge.

## Out of scope

- A breakdown by language. Each module's `lines` makes it possible later.
- Counting markup and styles (`.html`, `.css`, `.xml` views).
- A size per release, or a trend of size over time.
- Nested `.gitattributes` files, and attributes other than the two `linguist-*` ones.
