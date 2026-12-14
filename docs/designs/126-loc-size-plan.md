# Size per repository (LOC without tests) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** The index counts each repository's non-blank lines of code without tests, and REPORT.md, the browser and `ct` show it.

**Architecture:** `scripts/index.py` already unpacks every repository's default branch and lists its source files as modules. It gains a stricter rule for what a module is, and a line count per module, package and repository (index format v3). `scripts/report.py` reads `index.json` for a new Size column. `browser/render.js` and `scripts/ct.py` add the figure to their metrics line. ADR-0035 records the decision and supersedes ADR-0019.

**Tech Stack:** Python 3.14+, standard library only (`unittest`); the browser is plain JavaScript, tested from Python through Node.

**Spec:** [`docs/designs/126-loc-size.md`](126-loc-size.md). Read it first; this plan implements it.

## Global Constraints

- Python **3.14+**, standard library only. No new dependency.
- Run every test with `python3 -m unittest discover -s scripts` from the repository root (as `validate.yml` does).
- The browser tests run the page's JavaScript in Node. Use **Node 24**, the LTS line this repository pins (`node-version: 24` in `metrics.yml` and `github-config.yml`), never the machine's default Node, which is v26. On this machine, put `/private/tmp/claude-501/s/986868630528/scratchpad/node24/node-v24.24.0-darwin-arm64/bin` first on `PATH` and check `node --version` prints `v24.`. A browser test that reports `skipped` means Node was missing: treat it as a failure.
- A line counts when it has at least one non-whitespace character. Comments count.
- Anything not measured is left out, never shown as 0 (ADR-0003). An index entry without `loc` shows _not measured_.
- Size is shown, never flagged in "Needs attention", never ranked, and never added to what-got-worse (`scripts/worse.py` stays unchanged).
- Every spec statement you add cites its tests as `scripts/test_x.py::Class::test_name`, as the existing statements do. `python3 scripts/features.py` must pass (the `test_features` suite runs it over the real registry).
- Commit after each task. End each commit message with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`. Do not push and do not open a PR; the controller does that.
- Write in the repository's own style: short sentences, British-neutral spelling as the existing docs use, docstrings that say what and why.

---

### Task 1: The index counts lines, with the stricter module rule

**Files:**
- Modify: `scripts/index.py`
  - module docstring;
  - `VERSION` (line 53);
  - new constants and functions after `is_test_file` (line 192);
  - `index_repo` (lines 399-434);
  - `metrics` (lines 376-396);
  - `TOTALS` (lines 453-455).
- Test: `scripts/test_index.py`
- Modify: `docs/specs/index.md` (the file section and Behaviour)
- Modify: `.github/workflows/collect.yml` (the header comment's index paragraph only)

**Interfaces:**
- Produces, used by Task 2 and Task 3:
  - in `index.json`, `repos.<repo>.modules[].lines: int` (left out for a module that isn't a regular file, such as a symlink);
  - `repos.<repo>.packages[].lines: int`;
  - `repos.<repo>.metrics.loc: int` and `repos.<repo>.metrics.loc_files: int`;
  - top-level `metrics.loc` and `metrics.loc_files`;
  - `version: 3`.
- Produces in `index.py`:
  - `is_test_support(path: str) -> bool`
  - `linguist_patterns(text: str | None) -> list[str]`
  - `attribute_matches(path: str, pattern: str) -> bool`
  - `is_built(path: str, patterns: Sequence[str]) -> bool`
  - `line_count(root: Path, path: str) -> int | None`

- [ ] **Step 1: Write the failing tests**

Add this class to `scripts/test_index.py` after `class Tests` (before `class Repo`):

```python
class Size(unittest.TestCase):
    """Lines of code without tests (docs/adr/0035-size-is-lines-of-code-without-tests.md)."""

    def test_a_line_counts_when_it_has_a_non_whitespace_character_comments_included(self):
        with tempfile.TemporaryDirectory() as tmp:
            write(Path(tmp), {"a.py": "# a comment\n\n   \nx = 1\n\t\ny = 2"})
            (Path(tmp) / "bad.py").write_bytes(b"x = '\xff'\n\n")
            self.assertEqual(index.line_count(Path(tmp), "a.py"), 3)
            self.assertEqual(index.line_count(Path(tmp), "bad.py"), 1)  # not UTF-8: read with replacements, counted
            self.assertIsNone(index.line_count(Path(tmp), "missing.py"))  # e.g. a symlink, listed but not written

    def test_test_support_is_a_test_name_a_test_directory_or_conftest(self):
        for path in ("pkg/test_a.py", "pkg/a_test.py", "web/app.test.ts", "web/app.spec.js", "tests/_compat.ts",
                     "pkg/test/helpers.py", "web/__tests__/setup.js", "e2e/login.ts", "pkg/fixtures/data.py",
                     "a/b/tests/c/d.py", "conftest.py", "pkg/conftest.py"):
            with self.subTest(path):
                self.assertTrue(index.is_test_support(path))
        for path in ("pkg/src/a.py", "pkg/testing.py", "pkg/contest.py", "latest/a.py", "tests.py"):
            with self.subTest(path):
                self.assertFalse(index.is_test_support(path))

    def test_generated_or_vendored_is_a_build_directory_a_minified_file_or_a_linguist_attribute(self):
        patterns = index.linguist_patterns(
            "# comment\n*.pb.go linguist-generated\ngen/** linguist-generated=true\n/third/** linguist-vendored\n"
            "kept.js -linguist-generated\nalso.js linguist-generated=false\nlib/ linguist-vendored\n*.md text\n")
        self.assertEqual(patterns, ["*.pb.go", "gen/**", "/third/**", "lib/"])
        for path in ("dist/a.js", "web/build/b.js", "vendor/c.py", "x/vendor/y/z.go", "web/app.min.js",
                     "api/v1/x.pb.go", "gen/a/b.py", "third/lib.js"):
            with self.subTest(path):
                self.assertTrue(index.is_built(path, patterns))
        for path in ("src/a.js", "kept.js", "also.js", "lib/a.js", "x/third/lib.js", "src/gen/a.py", "distance.py"):
            with self.subTest(path):
                self.assertFalse(index.is_built(path, patterns))

    def test_a_pattern_without_a_slash_matches_the_name_at_any_depth_one_with_a_slash_from_the_root(self):
        self.assertTrue(index.attribute_matches("a/b/c.pb.go", "*.pb.go"))
        self.assertTrue(index.attribute_matches("gen/x/y.py", "gen/**"))
        self.assertFalse(index.attribute_matches("src/gen/y.py", "gen/**"))
        self.assertTrue(index.attribute_matches("third/a.js", "/third/**"))
        self.assertFalse(index.attribute_matches("lib/a.js", "lib/"))  # git applies no attribute to a directory's files
        self.assertFalse(index.attribute_matches("a/b.py", "a/*.js"))
```

Add these tests to `class Repo` in `scripts/test_index.py`:

```python
    def test_test_support_and_generated_code_are_not_modules_and_no_test_id_is_lost(self):
        files = {**REPO, "pkgs/a/tests/helpers.py": "def make(): ...\n", "pkgs/a/conftest.py": "import pytest\n",
                 "pkgs/a/dist/built.py": "x = 1\n", "pkgs/a/src/gen.py": "y = 2\n",
                 ".gitattributes": "pkgs/a/src/gen.py linguist-generated\n"}
        with tempfile.TemporaryDirectory() as tmp:
            entry = index.index_repo(Path(tmp), write(Path(tmp), files))
        self.assertEqual(sorted(m["path"] for m in entry["modules"]), ["pkgs/a/src/parse.py", "pkgs/b/b.py"])
        self.assertEqual(entry["metrics"]["tests"], 2)

    def test_lines_are_counted_per_module_summed_per_package_and_per_repository(self):
        files = {**REPO, "pkgs/a/src/more.py": "a = 1\n\nb = 2\n", "tool.py": "print(1)\n"}
        with tempfile.TemporaryDirectory() as tmp:
            entry = index.index_repo(Path(tmp), write(Path(tmp), files))
        lines = {m["path"]: m["lines"] for m in entry["modules"]}
        self.assertEqual(lines, {"pkgs/a/src/more.py": 2, "pkgs/a/src/parse.py": 1, "pkgs/b/b.py": 0, "tool.py": 1})
        self.assertEqual({p["path"]: p["lines"] for p in entry["packages"]}, {"pkgs/a": 3, "pkgs/b": 0})
        # tool.py is in no package: it counts for the repository only
        self.assertEqual((entry["metrics"]["loc"], entry["metrics"]["loc_files"]), (4, 4))
```

Change the two existing exact-value tests in `class Repo` so they expect the new fields:

```python
    def test_modules_are_source_files_with_their_package_and_features_and_tests_are_not_modules(self):
        modules = {m["path"]: m for m in self.entry()["modules"]}
        self.assertEqual(sorted(modules), ["pkgs/a/src/parse.py", "pkgs/b/b.py"])
        self.assertEqual(modules["pkgs/a/src/parse.py"], {"path": "pkgs/a/src/parse.py", "package": "pkgs/a",
                                                          "features": ["parser", "everything"], "lines": 1})

    def test_the_metrics_count_features_statements_and_tests(self):
        self.assertEqual(self.entry()["metrics"], {
            "features": 2, "features_with_spec": 1, "features_without_spec": 1, "features_first_cut": 0, "specs": 1,
            "statements": 2,
            "statements_citing_tests": 1, "statements_untested": 1, "tests": 2, "tests_cited": 1, "tests_uncited": 1,
            "adrs": 0, "adrs_by_status": {}, "adrs_unnamed": 0, "loc": 1, "loc_files": 2})
```

In `class Build`, change the version assertion in `test_each_repository_is_indexed_at_its_default_branch_head_with_totals` from `(2, "2026-12-08T06:30:00Z")` to `(3, "2026-12-08T06:30:00Z")`, and add after its last line:

```python
        self.assertEqual((data["metrics"]["loc"], data["metrics"]["loc_files"]), (2, 4))  # 1 line in 2 files, twice
```

Add to `class Build`:

```python
    def test_a_kept_entry_from_before_the_size_adds_nothing_to_the_totals(self):
        with tempfile.TemporaryDirectory() as tmp:
            old = {"repos": {"jan-ru/b": {"checked_at": "2026-12-07T06:30:00Z", "metrics": {"tests": 7}}}}
            (Path(tmp) / index.OUTPUT).write_text(json.dumps(old))
            data = index.build(["jan-ru/a", "jan-ru/b"], Path(tmp), self.api({"jan-ru/b"}), NOW)
        self.assertNotIn("loc", data["repos"]["jan-ru/b"]["metrics"])
        self.assertEqual(data["metrics"]["loc"], 1)
```

- [ ] **Step 2: Run the tests to check they fail**

Run: `python3 -m unittest test_index -v` from `scripts/` (or `python3 -m unittest discover -s scripts -p test_index.py -v` from the root).
Expected: FAIL or ERROR on the new and changed tests, for example `AttributeError: module 'index' has no attribute 'line_count'`.

- [ ] **Step 3: Implement**

In `scripts/index.py`, set `VERSION = 3`.

Add after `is_test_file`:

```python
# --- size (docs/adr/0035-size-is-lines-of-code-without-tests.md) ----------------------------------------------------

#: A directory, anywhere in a path, that holds tests' helpers and data: its files are not modules.
TEST_DIRS = frozenset({"test", "tests", "__tests__", "e2e", "fixtures"})
#: A directory, anywhere in a path, that holds generated or vendored code: its files are not modules.
BUILT_DIRS = frozenset({"dist", "build", "vendor"})
_LINGUIST = frozenset({"linguist-generated", "linguist-generated=true", "linguist-vendored", "linguist-vendored=true"})


def is_test_support(path: str) -> bool:
    """A test file, a file under a test directory, or a conftest.py: part of the tests, so not code."""
    p = PurePosixPath(path)
    return is_test_file(path) or p.name == "conftest.py" or any(d in TEST_DIRS for d in p.parts[:-1])


def linguist_patterns(text: str | None) -> list[str]:
    """The patterns a .gitattributes marks linguist-generated or linguist-vendored, set or `=true`."""
    found = []
    for line in (text or "").splitlines():
        fields = line.split()
        if len(fields) > 1 and not fields[0].startswith("#") and _LINGUIST.intersection(fields[1:]):
            found.append(fields[0])
    return found


def attribute_matches(path: str, pattern: str) -> bool:
    """Whether a .gitattributes *pattern* applies to *path*, as git matches it.

    A pattern without a slash matches the file name at any depth; one with a slash matches the path from the root
    (a leading slash is dropped); `**` spans directories. A pattern ending in a slash names a directory, and git
    applies no attribute to the files in it.
    """
    if pattern.endswith("/"):
        return False
    if "/" in pattern:
        return PurePosixPath(path).full_match(pattern.lstrip("/"))
    return PurePosixPath(PurePosixPath(path).name).full_match(pattern)


def is_built(path: str, patterns: Sequence[str]) -> bool:
    """Generated or vendored code: under a build directory, minified, or marked so by a linguist pattern."""
    p = PurePosixPath(path)
    return (p.name.endswith(".min.js") or any(d in BUILT_DIRS for d in p.parts[:-1])
            or any(attribute_matches(path, pattern) for pattern in patterns))


def line_count(root: Path, path: str) -> int | None:
    """The lines of *path* with a non-whitespace character; None when it is not a regular file (a symlink)."""
    file = root / path
    if not file.is_file() or file.is_symlink():
        return None
    return sum(1 for line in file.read_text(encoding="utf-8", errors="replace").splitlines() if line.strip())
```

In `index_repo`, replace the `"modules": [...]` item with a `modules` variable built before `entry`, and give each package its sum. Replace:

```python
    entry = {
        "registry": text is not None,
        "check_errors": checked.errors,
        "workspaces": spaces,
        "packages": pkgs,
        "modules": [{"path": p, "package": package_of(p, dirs), "features": owners.get(p, [])}
                    for p in files if PurePosixPath(p).suffix in SOURCE and not is_test_file(p)],
```

with:

```python
    built = linguist_patterns(_text(root, ".gitattributes"))
    modules = []
    for p in files:
        if PurePosixPath(p).suffix not in SOURCE or is_test_support(p) or is_built(p, built):
            continue
        module = {"path": p, "package": package_of(p, dirs), "features": owners.get(p, [])}
        if (count := line_count(root, p)) is not None:
            module["lines"] = count
        modules.append(module)
    for pkg in pkgs:  # the root can be listed twice (pyproject.toml and package.json): both get its sum
        pkg["lines"] = sum(m.get("lines", 0) for m in modules if m["package"] == pkg["path"])
    entry = {
        "registry": text is not None,
        "check_errors": checked.errors,
        "workspaces": spaces,
        "packages": pkgs,
        "modules": modules,
```

In `metrics`, add at the end of the returned dict:

```python
        "loc": sum(m.get("lines", 0) for m in entry["modules"]),
        "loc_files": sum(1 for m in entry["modules"] if "lines" in m),
```

Add `"loc", "loc_files"` at the end of the `TOTALS` tuple.

In the module docstring:
- change the **modules** bullet to: `- **modules**: the source files that are code (not test support, not generated or vendored), each with its package, the features that own it and its lines (docs/adr/0035-size-is-lines-of-code-without-tests.md);`
- add to the **metrics** bullet: `, and the lines of code (\`loc\`) in how many files (\`loc_files\`)`.

- [ ] **Step 4: Run the tests to check they pass**

Run: `python3 -m unittest discover -s scripts -p test_index.py -v`
Expected: all PASS.

Then run the whole suite: `python3 -m unittest discover -s scripts` (with Node 24 on `PATH`).
Expected: OK. If `test_ct` or `test_browser` fixtures assert `version`, they read their own fixtures and need no change; if any test fails, fix the cause, not the assertion, unless the assertion is the old v2 or module shape.

- [ ] **Step 5: Document**

In `docs/specs/index.md`:
- In the file section, describe `lines` on modules and packages, `loc` and `loc_files` in each repository's `metrics` and in the totals, and version 3.
- In the Decision records line, add ADR-0035.
- Add these Behaviour statements, each citing its tests:
  - A line counts when it has a non-whitespace character; comments count; a file that isn't UTF-8 is counted with replacements, and a module that isn't a regular file has no `lines`.
    `scripts/test_index.py::Size::test_a_line_counts_when_it_has_a_non_whitespace_character_comments_included`
  - Test support is a test-named file, a file under `test`, `tests`, `__tests__`, `e2e` or `fixtures`, or a `conftest.py`.
    `scripts/test_index.py::Size::test_test_support_is_a_test_name_a_test_directory_or_conftest`
  - Generated or vendored code is under `dist`, `build` or `vendor`, a `*.min.js`, or a path the root `.gitattributes` marks `linguist-generated` or `linguist-vendored`, matched as git matches patterns.
    `scripts/test_index.py::Size::test_generated_or_vendored_is_a_build_directory_a_minified_file_or_a_linguist_attribute`
    `scripts/test_index.py::Size::test_a_pattern_without_a_slash_matches_the_name_at_any_depth_one_with_a_slash_from_the_root`
  - Neither is a module, and test discovery is unchanged.
    `scripts/test_index.py::Repo::test_test_support_and_generated_code_are_not_modules_and_no_test_id_is_lost`
  - Lines are summed per package and per repository; lines in no package count for the repository only.
    `scripts/test_index.py::Repo::test_lines_are_counted_per_module_summed_per_package_and_per_repository`
  - The totals sum `loc` and `loc_files`; a kept entry from before v3 adds nothing.
    `scripts/test_index.py::Build::test_each_repository_is_indexed_at_its_default_branch_head_with_totals`
    `scripts/test_index.py::Build::test_a_kept_entry_from_before_the_size_adds_nothing_to_the_totals`
- In Known gaps (add the section if there is none): only the root `.gitattributes` and its two `linguist-*` attributes are read; a directory named `build`, `dist` or `vendor` is excluded at any depth, even if it holds source.

In `.github/workflows/collect.yml`'s header comment, append to the index paragraph: ` It also counts each repository's lines of code without tests (docs/adr/0035-size-is-lines-of-code-without-tests.md). Newly needed: none.`

Run `python3 scripts/features.py` and `python3 -m unittest discover -s scripts`. Expected: no errors; OK.

- [ ] **Step 6: Commit**

```bash
git add scripts/index.py scripts/test_index.py docs/specs/index.md .github/workflows/collect.yml
git commit -m "index: count lines of code without tests, per module, package and repository (#126)

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 2: REPORT.md shows a Size column

**Files:**
- Modify: `scripts/report.py`
  - module docstring;
  - new `read_index` and `size_text` near the other `*_text` helpers (after `coverage_text`, line 106);
  - `render` (lines 643-700).
- Test: `scripts/test_report.py`
- Modify: `docs/specs/report.md` (The page, in order; Behaviour)

**Interfaces:**
- Consumes: `index.json` v3 fields from Task 1:
  - `repos.<repo>.branch` and `repos.<repo>.commit`;
  - `repos.<repo>.metrics.loc`;
  - `repos.<repo>.packages[].path` and `.lines`.
- Produces:
  - `read_index(history: Path) -> dict | None`
  - `size_text(index: dict | None, repo: str, packages: Sequence[str] | None) -> str`

- [ ] **Step 1: Write the failing tests**

Add to `class Report` in `scripts/test_report.py`:

```python
    def write_index(self, repos: dict):
        (self.history / "index.json").write_text(json.dumps({"version": 3, "repos": repos}), encoding="utf-8")

    def overview(self, text):
        return text.split("## Overview")[1].split("\n## ")[0]

    def test_the_size_is_the_whole_repository_s_lines_on_its_default_branch(self):
        self.store(measurement())
        self.write_index({"jan-ru/cap-tools": {"branch": "main", "commit": "b" * 40, "metrics": {"loc": 48210},
                                               "packages": []}})
        overview = self.overview(self.render())
        self.assertIn("| Repository | Measured | Gates | Coverage | Tests | Size | Advisories | Scorecard | Lighthouse |",
                      overview)
        self.assertIn("| 48,210 lines <sub>main · bbbbbbb</sub> |", overview)
        self.assertIn("Size: non-blank lines of code without tests", overview)

    def test_an_artifact_of_a_repository_with_several_counts_the_lines_in_its_packages(self):
        self.store(measurement("jan-ru/finance-tools", artifact="finance", packages=[{"name": "a"}, {"name": "b"}]),
                   measurement("jan-ru/finance-tools", artifact="education", packages=[{"name": "b"}, {"name": "c"}]))
        self.write_index({"jan-ru/finance-tools": {"branch": "main", "commit": "c" * 40, "metrics": {"loc": 100},
                                                   "packages": [{"path": "a", "lines": 10}, {"path": "b", "lines": 20}]}})
        overview = self.overview(self.render())
        self.assertIn("| 30 lines <sub>main · ccccccc</sub> <sub>in its packages</sub> |", overview)  # finance: a + b
        self.assertIn("| 100 lines <sub>main · ccccccc</sub> <sub>whole repository</sub> <sub>no path for: c</sub> |",
                      overview)  # education: c is not in the index

    def test_a_repository_that_published_nothing_still_has_its_size(self):
        self.store(measurement())
        self.write_index({"jan-ru/finance-tools": {"branch": "main", "commit": "d" * 40, "metrics": {"loc": 7}}})
        self.assertIn("| finance-tools | _nothing published yet_ | | | | 7 lines <sub>main · ddddddd</sub> | | | |",
                      self.overview(self.render()))

    def test_without_an_index_or_a_count_the_size_is_not_measured_and_raises_nothing(self):
        self.store(measurement())
        row = next(line for line in self.overview(self.render()).splitlines() if line.startswith("| **cap-tools**"))
        self.assertEqual(row.split(" | ")[5], report.NM)
        self.write_index({"jan-ru/cap-tools": {"checked_at": None, "error": "cannot read"}})
        row = next(line for line in self.overview(self.render()).splitlines() if line.startswith("| **cap-tools**"))
        self.assertEqual(row.split(" | ")[5], report.NM)
        self.assertNotIn("lines", self.attention(self.render()))
```

- [ ] **Step 2: Run the tests to check they fail**

Run: `python3 -m unittest discover -s scripts -p test_report.py -v`
Expected: FAIL on the four new tests (no Size column).

- [ ] **Step 3: Implement**

In `scripts/report.py`, add after `coverage_text`:

```python
def read_index(history: Path) -> dict | None:
    """index.json from the history directory (docs/adr/0035-size-is-lines-of-code-without-tests.md), or None."""
    path = history / "index.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def size_text(index: dict | None, repo: str, packages: Sequence[str] | None) -> str:
    """The Size cell: lines of code without tests on the default branch, for the whole repository or, given the
    package paths of one of its artifacts, for those packages. A path the index does not hold falls back to the
    whole repository and is named, as the Releases table does."""
    entry = (index or {}).get("repos", {}).get(repo) or {}
    loc = entry.get("metrics", {}).get("loc")
    if loc is None:
        return NM
    where = f"<sub>{cell(entry.get('branch', '?'))} · {cell(str(entry.get('commit', ''))[:7])}</sub>"
    if packages is None:
        return f"{num(loc)} lines {where}"
    known = {p["path"]: p.get("lines", 0) for p in entry.get("packages", [])}
    missing = [p for p in packages if p not in known]
    if missing:
        return f"{num(loc)} lines {where} <sub>whole repository</sub> <sub>no path for: {cell(', '.join(missing))}</sub>"
    return f"{num(sum(known[p] for p in packages))} lines {where} <sub>in its packages</sub>"
```

If `Sequence` is not yet imported in `report.py`, add `from collections.abc import Sequence`.

In `render`, before the Overview:

```python
    index = read_index(history)
    artifacts = Counter(d["repo"] for d in docs)
```

(`from collections import Counter`, if not imported.) Change the Overview header and separator to:

```python
            "| Repository | Measured | Gates | Coverage | Tests | Size | Advisories | Scorecard | Lighthouse |",
            "|---|---|---|---|---|---|---|---|---|"]
```

In the loop over `docs`, compute:

```python
        names = [p["name"] for p in d.get("packages", [])] if artifacts[d["repo"]] > 1 and d.get("packages") else None
        size = size_text(index, d["repo"], names)
```

and put `{size} |` between `{tests_text(q)} |` and `{advisories} |` in the row. Change the silent row to:

```python
        out.append(f"| {repo.split('/')[1]} | _nothing published yet_ | | | | {size_text(index, repo, None)} | | | |")
```

Append to the Overview note string (the `<sub>Coverage of the whole repository ...` line), before `"".join(f" {n}" ...)`:

```python
"Size: non-blank lines of code without tests, counted on the default branch at the commit shown, not at the "
"release like the other columns (docs/adr/0035-size-is-lines-of-code-without-tests.md). "
```

In the module docstring, add a paragraph: `"Overview" has a Size column: each repository's non-blank lines of code without tests, from the index.json that scripts/index.py stored (docs/adr/0035-size-is-lines-of-code-without-tests.md), on its default branch; for an artifact of a repository with several, the lines in the packages its metrics.json lists. It is never flagged.`

- [ ] **Step 4: Run the tests to check they pass**

Run: `python3 -m unittest discover -s scripts -p test_report.py -v`, then `python3 -m unittest discover -s scripts`.
Expected: all PASS. An existing test that asserts a whole Overview row or the old 8-column separator must be updated to the 9-column form. Change only the column count, nothing else it asserts.

- [ ] **Step 5: Document**

In `docs/specs/report.md`:
- In "The page, in order", describe the Size column and its note.
- Add ADR-0035 to the decision records named at the top.
- Add these Behaviour statements, each citing its test:
  - The Size cell is the whole repository's lines on its default branch, with branch and short commit, and the note explains it.
    `scripts/test_report.py::Report::test_the_size_is_the_whole_repository_s_lines_on_its_default_branch`
  - For a repository with several artifacts, each artifact's cell sums the packages its metrics.json lists; a missing path falls back to the whole repository and is named.
    `scripts/test_report.py::Report::test_an_artifact_of_a_repository_with_several_counts_the_lines_in_its_packages`
  - A repository that published nothing still has its size.
    `scripts/test_report.py::Report::test_a_repository_that_published_nothing_still_has_its_size`
  - Without an index or a count it is _not measured_, and Size raises nothing in "Needs attention".
    `scripts/test_report.py::Report::test_without_an_index_or_a_count_the_size_is_not_measured_and_raises_nothing`

Run `python3 scripts/features.py`. Expected: no errors.

- [ ] **Step 6: Commit**

```bash
git add scripts/report.py scripts/test_report.py docs/specs/report.md
git commit -m "report: a Size column, lines of code without tests from the index (#126)

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 3: The browser and `ct` show lines of code in the metrics line

**Files:**
- Modify: `browser/render.js` (`metricsLine`, lines 150-154)
- Modify: `scripts/ct.py` (`_metrics_line`, lines 474-483)
- Test: `scripts/test_browser.py`, `scripts/test_ct.py`
- Modify: `docs/specs/browser.md`, `docs/specs/ct.md` (Behaviour)

**Interfaces:**
- Consumes: `metrics.loc` (an index's totals, or a repository's metrics) from Task 1.
- Produces: the text `, N lines of code` at the end of the metrics line when `loc` is present, and nothing when it's absent. The browser and `ct` must say the same thing.

- [ ] **Step 1: Write the failing tests**

In `scripts/test_browser.py`, add a test to the class that holds `test_the_changes_route_waits_for_the_earlier_index...` or to the class that renders pages with `node(INDEX, [["page", "#/"], ...])` (line 245):

```python
    def test_the_metrics_line_adds_the_lines_of_code_when_the_index_counts_them(self):
        counted = json.loads(json.dumps(INDEX))
        counted["metrics"]["loc"] = 1234
        counted["repos"]["jan-ru/demo"].setdefault("metrics", {})["loc"] = 1200
        repos, demo = node(counted, [["page", "#/"], ["page", "#/show/jan-ru%2Fdemo"]])
        self.assertIn("1234 lines of code", json.dumps(repos))
        self.assertIn("1200 lines of code", json.dumps(demo))
        self.assertNotIn("lines of code", json.dumps(node(INDEX, [["page", "#/"]])))
```

In `scripts/test_ct.py`, find the test that checks `_metrics_line` or the `repos` text output (`test_repos_lists_every_repository_with_its_metrics_and_any_read_error`, line 244) and add next to it:

```python
    def test_the_metrics_line_adds_the_lines_of_code_when_the_index_counts_them(self):
        self.assertTrue(ct._metrics_line({"features": 1, "loc": 1200}).endswith(", 1200 lines of code"))
        self.assertNotIn("lines of code", ct._metrics_line({"features": 1}))
```

- [ ] **Step 2: Run the tests to check they fail**

Run, with Node 24 on `PATH`: `python3 -m unittest discover -s scripts -p "test_[bc]*.py" -v`
Expected: the two new tests FAIL; none is `skipped`.

- [ ] **Step 3: Implement**

In `browser/render.js`, end `metricsLine`'s expression with:

```javascript
    (m.adrs === undefined ? "" : `, ${escape(m.adrs)} decisions (${escape(m.adrs_unnamed ?? 0)} named by no feature)`) +
    (m.loc === undefined ? "" : `, ${escape(m.loc)} lines of code`);
```

(The first line exists already; it loses its `;` and gains `+`.)

In `scripts/ct.py`, in `_metrics_line`, before `return line`:

```python
    if "loc" in m:
        line += f", {m['loc']} lines of code"
```

- [ ] **Step 4: Run the tests to check they pass**

Run, with Node 24 on `PATH`: `python3 -m unittest discover -s scripts`
Expected: OK, and the browser tests ran (not skipped).

- [ ] **Step 5: Document**

Add a Behaviour statement to `docs/specs/browser.md`: the metrics line, on the repositories page and a repository's page, ends with `N lines of code` when the index counts them, and says nothing otherwise. It cites `scripts/test_browser.py::<Class>::test_the_metrics_line_adds_the_lines_of_code_when_the_index_counts_them`, with the class you put it in.

Add the matching statement to `docs/specs/ct.md`, citing `scripts/test_ct.py::<Class>::test_the_metrics_line_adds_the_lines_of_code_when_the_index_counts_them`.

Run `python3 scripts/features.py`. Expected: no errors.

- [ ] **Step 6: Commit**

```bash
git add browser/render.js scripts/ct.py scripts/test_browser.py scripts/test_ct.py docs/specs/browser.md docs/specs/ct.md
git commit -m "browser, ct: the metrics line shows lines of code (#126)

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 4: ADR-0035, superseding ADR-0019

**Files:**
- Create: `docs/adr/0035-size-is-lines-of-code-without-tests.md`
- Modify: `docs/adr/0019-index-lists-only-uncited-tests.md` (front matter status; a **Superseded by** line under its **Supersedes** line)
- Modify: `docs/adr/README.md` (the ADR-0019 row's status; a new ADR-0035 row after ADR-0034)
- Modify: `features.toml` (the `index` feature's `adrs`: add ADR-0035; the `report` feature's `adrs`: add ADR-0035)

**Interfaces:**
- Consumes: the rules as built in Tasks 1-3.
- Produces: the ADR path `docs/adr/0035-size-is-lines-of-code-without-tests.md`, which Tasks 1-2 already cite in docstrings and comments.

- [ ] **Step 1: Write ADR-0035**

Follow `docs/adr/0034-the-offsite-backups-secrets-and-frequency.md`'s layout: front matter `status: Proposed`, `date: 2026-12-14`, `decision-makers: Jan-Ru Muller (sole maintainer)`.

- **Title:** `# ADR-0035: The index counts each repository's size as non-blank lines of code without tests`
- **Header bullets:**
  - **Proposed:** 2026-12-14, for #126.
  - **Component:** `scripts/index.py`, `scripts/report.py`, `browser/render.js`, `scripts/ct.py`; specs index, report, browser, ct.
  - **Supersedes:** ADR-0019. Its definition of a module changes; everything else in it stands.
  - **Related:** ADR-0006, ADR-0017, ADR-0028 (size is not added to what got worse).
- **Context:** the report has no size figure; the index already reads each tree and lists source files as modules.
- **Decision:** the line rule, the file rule (source extensions; test support; generated or vendored), the default branch as the basis, and where it's shown (`index.json` v3 fields, the report's Size column with "in its packages" for an artifact, the browser's and `ct`'s metrics line). Never flagged or compared.
- **Considered options:**
  - a separate `sizes.py`: a second download of every repository;
  - a field in `metrics.json`: changes the shared format and needs every repository;
  - non-comment lines: a parser per language;
  - physical lines: depends on formatting;
  - counting markup and styles.
- **Consequences:**
  - Good: one rule for every repository, no new requests.
  - Bad: the default branch rather than the release.
  - Bad: a source directory named `build`, `dist` or `vendor` is left out.
  - Bad: only the root `.gitattributes` is read.
  - Neutral: the modules list shrinks by the test helpers and generated files.

- [ ] **Step 2: Mark ADR-0019 superseded**

In `docs/adr/0019-index-lists-only-uncited-tests.md`:
- set the front matter to `status: Superseded by ADR-0035`;
- add under its `- **Supersedes:**` line: `- **Superseded by:** [ADR-0035](0035-size-is-lines-of-code-without-tests.md) on 2026-12-14: a module is a source file that is code, not test support and not generated or vendored; the rest of this decision stands there.`

Change nothing else in it.

In `docs/adr/README.md`:
- change ADR-0019's status cell to `Superseded by ADR-0035`;
- add the row `| ADR-0035 | The index counts each repository's size as non-blank lines of code without tests | Proposed | [0035-size-is-lines-of-code-without-tests.md](0035-size-is-lines-of-code-without-tests.md) |` after ADR-0034's.

- [ ] **Step 3: Register it**

In `features.toml`, add `"docs/adr/0035-size-is-lines-of-code-without-tests.md"` to the `adrs` lists of the `index` and `report` features.

- [ ] **Step 4: Check**

Run: `python3 scripts/features.py && python3 -m unittest discover -s scripts` (Node 24 on `PATH`).
Expected: no errors; OK. The index's own tests over the real repository (if any read `docs/adr`) must still pass.

- [ ] **Step 5: Commit**

```bash
git add docs/adr/0035-size-is-lines-of-code-without-tests.md docs/adr/0019-index-lists-only-uncited-tests.md docs/adr/README.md features.toml
git commit -m "docs(adr): ADR-0035, size is lines of code without tests; supersedes ADR-0019 (#126)

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Finish (the controller, not a task subagent)

1. Run the whole suite on Node 24, `scripts/validate.sh` and `python3 scripts/features.py`.
2. Run the index and the report locally against today's history branch, to see real figures:
   - `git worktree add /private/tmp/claude-501/s/986868630528/scratchpad/hist origin/history`
   - `GH_TOKEN=$(gh auth token) python3 scripts/index.py <that worktree>`
   - `python3 scripts/report.py <that worktree>`
   - read the Overview;
   - remove the worktree. Don't commit anything to `history`.
3. Remove `docs/designs/126-loc-size.md` and this plan in a commit.
4. Push and open the PR with `Closes #126`. Fill in the shared template, and move #126 to In review.
5. Once the PR is ready to merge, its last commit sets ADR-0035 to `Accepted`, in the front matter, with an **Accepted:** line, and in the README row. The owner's merge is the approval.
