# ADR-0022: decision records in the index — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** The index lists every repository's decision records with their title, status, date and supersessions. A feature names its records in `features.toml`'s `adrs`. `ct` and the browser show a repository's records, a feature's records, and from a record the features that name it, as ADR-0022 decides.

**Architecture:** `features.py` accepts and checks an optional `adrs` list per feature. `index.py` finds the records without running anything: Markdown under any `docs/adr` directory except `README.md`, read for front matter, `**Status:**` lines and `**Supersedes:**` links. It writes them as a new `adrs` key per repository, writes each feature's `adrs`, and counts records by status and those no feature names. `ct.py` gains three things: an `adrs` command, an `adr` reference kind, and a feature's records in `show`. `browser/ct.js` ports them function for function, and `render.js` draws them with a link to GitHub at the indexed commit. The index's `version` stays 2, and an absent key reads as "not read" (`null`), never as "none" (`[]`).

**Tech Stack:** Python 3.14 standard library only (`unittest`, `re`, `posixpath`, `collections.Counter`). Plain JavaScript classic scripts with no build step, run in Node 22 by `scripts/test_browser.py`.

**Spec:** [`docs/adr/0022-decisions-in-the-index.md`](../../adr/0022-decisions-in-the-index.md) (Accepted). Background: [ADR-0016](../../adr/0016-feature-registry.md) (`features.toml`), [ADR-0018](../../adr/0018-ct-cli.md) (`ct`), [ADR-0019](../../adr/0019-index-lists-only-uncited-tests.md) (the index, version 2), [ADR-0021](../../adr/0021-static-browser.md) (the browser: a port of `ct`, tested against it, every text escaped).

## Global Constraints

**Runtime and dependencies**
- Python scripts are **standard library only**: no third-party import anywhere in `scripts/`. They run with `python3`.
- Run Python 3.14 locally, never the machine's default `python3`: `uv run --no-project --python 3.14 python …`.

**CI**
- CI (`.github/workflows/validate.yml`, Python 3.14) runs three commands, and all three must pass after every task:
  - `scripts/validate.sh`
  - `python3 scripts/features.py`
  - `python3 -m unittest discover -s scripts -v`
- Local equivalents, from the repository root `/Users/jrm/Projects/control-tower`:
  - Every test: `npx -y -p node@22 -c 'uv run --no-project --python 3.14 python -m unittest discover -s scripts -v'`
  - The registry check: `uv run --no-project --python 3.14 python scripts/features.py`
  - One file or one class: `uv run --no-project --python 3.14 python -m unittest discover -s scripts -p test_ct.py -k Decisions -v`

**The browser and Node**
- The browser is plain JavaScript with no build step and no dependencies. `ct.js` and `render.js` are classic scripts that set `globalThis.ct` and `globalThis.ctRender`.
- `scripts/test_browser.py` runs them with `node -e HARNESS` over `test_ct.py`'s indexes and compares their JSON with `ct.py`'s answers.
- **Node 22** is the LTS line this repository pins (`metrics.yml` and `github-config.yml` use `node-version: 22`). `validate.yml` has no `setup-node` and uses the runner's preinstalled `node`. This machine's default Node is v26, so never run the browser tests with it.
  - Run them as `npx -y -p node@22 -c 'node --version && uv run --no-project --python 3.14 python -m unittest discover -s scripts -p test_browser.py -v'`.
  - The output must show `v22.` and every `Views` and `Page` test as `ok`. `@unittest.skipUnless(shutil.which("node"))` turns a missing Node into a silent pass, so a `skipped` is a failure of the step.

**Specs**
- A spec (`docs/specs/*.md`) says what the code does now. Each top-level bullet of `## Behaviour` ends in the test ids that prove it, in backticks, on indented continuation lines (ADR-0016): `scripts/test_x.py::Class::test_name`.
- Each task updates its spec in the same commit as its code, citing the new tests. `python3 scripts/features.py` fails a citation that does not resolve.

**Tests**
- Every new assertion is proven by mutation. Make the change the step names, see the named test fail, then restore the code.

**The index format**
- The index's `version` stays **2**. The new keys are additions:
  - per repository: `adrs`
  - per feature: `adrs`
  - per repository's `metrics`: `adrs`, `adrs_by_status`, `adrs_unnamed`
- A reader treats an absent key as "not read" (`null` in a view), not as "none" (`[]`).

**Which files are records, and what is read from them (ADR-0022 decision 1)**
- **A record** is a file whose name ends in `.md`, is not `README.md`, and lies under a directory `docs/adr` at any depth (`"/docs/adr/" in "/" + path`).
  - `a-bos/docs/adr/…` counts.
  - finance-tools' `overview/tests/fixtures/adr/…` does not, because it is not under `docs/adr`.
  - `docs/adr/index.qmd` does not, because it is not Markdown.
- **Title:** the first line starting `# `, as written.
- **Status and date:** from the front matter, a leading `---` block of `key: value` lines read without a YAML parser, with quotes dropped.
  - Else from a `**Status:**` / `**Date:**` line, bulleted or not, above the first `## ` heading. a-bos writes `-   **Status:** Accepted`.
  - The colon is inside the bold, so finance-tools' `**Status note (…):**` is not one.
- **Supersedes and superseded by:**
  - Taken from the Markdown links on a `**Supersedes:**` / `**Superseded by:**` line above the first `## `. control-tower and finance-tools write `- **Supersedes:** [ADR-M](path)`.
  - Each link is resolved relative to the record's own file, with any `#anchor` dropped.
  - A link is kept only when it names another record of the same repository, so URLs, missing files and prose (a-bos's `- Supersedes the custodian…`) give nothing.
- **Unreadable fields:** a field that cannot be read is empty (`""` or `[]`), never fatal. A record is never dropped.

**"By status"** counts each record under the first word of its status, without trailing punctuation:
- `Superseded by ADR-0019` counts as `Superseded`.
- A missing status counts under `""`.
- Grouping by the status as written would give one bucket per successor.

**Commits**
- Commit messages end with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`. Write them with a quoted heredoc (`git commit -F - <<'EOF'`), so backticks are not executed.
- Never commit to `main`. The branch is `docs/adr-0022-decisions-in-the-index`; check it with `git branch --show-current` before the first commit.

---

## File structure

| File | Change | Responsibility |
|---|---|---|
| `scripts/features.py` | modify | `Feature.adrs`; `load` accepts `adrs`; `check` fails on an `adrs` path that is not a file and carries `adrs` in each feature summary. |
| `scripts/test_features.py` | modify | Class `Decisions`; `Main` gains the test that control-tower names its own records (Task 5). |
| `docs/specs/feature-registry.md` | modify | `adrs` in the registry example and a Behaviour statement. |
| `scripts/index.py` | modify | `is_record`, `front_matter`, `record`, `records`, `status_kind`; `adrs` per repository and per feature; three metrics; totals by status. |
| `scripts/test_index.py` | modify | Fixture `DECIDED`; class `Decisions`; `Build` totals; the exact-metrics test gains the three keys. |
| `docs/specs/index.md` | modify | The JSON example and Behaviour statements for records. |
| `scripts/ct.py` | modify | `adrs_of`, `named_by`, `adrs_view`; the `adr` reference kind; a feature's `adrs`; text; the `adrs` command. |
| `browser/ct.js` | modify | `adrsOf`, `namedBy`, `adrsView`; the `adr` kind in `resolve` and `showView`; a feature's `adrs`. |
| `scripts/test_ct.py` | modify | Fixture `DECIDED` (and `A_FIRST`, `A_SECOND`, `A_WHOLE`, `A_GONE`); class `Decisions`. |
| `scripts/test_browser.py` | modify | `adrs` in `HARNESS`; `DECIDED` and the record references in the parity tests; a `Page` test for decisions; the escaping test over `DECIDED`. |
| `docs/specs/ct.md` | modify | Usage and Behaviour statements for `adrs`, a record, a feature's records. |
| `browser/render.js` | modify | The `#/adrs/<repo>` route, the record page, the decisions on a feature page, a Decisions column on the repositories page. |
| `browser/index.html` | modify | A "Decisions" link in the header. |
| `docs/specs/browser.md` | modify | The route table, and Behaviour statements for the views and the pages. |
| `features.toml` | modify | control-tower's features name their records (Task 5). |

`browser/app.js` does not change. It draws whatever route the hash names through `ctRender.page`, so `#/adrs` needs nothing there.

---

### Task 1: A feature names its decision records (`features.py`)

**Files:**
- Modify: `scripts/features.py` (the module docstring, `_FEATURE_KEYS`, `Feature`, `load`, `check`)
- Modify: `docs/specs/feature-registry.md`
- Test: `scripts/test_features.py` (a new class `Decisions`)

**Interfaces:**
- Consumes: nothing new.
- Produces:
  - `features.Feature.adrs: tuple[str, ...] = ()`. It is the last field and defaulted, so a positional `Feature(id, name, code, spec)` still works.
  - `features.load(text)` accepts `adrs = [<path>, …]` per feature. On anything else it reports `features.toml: <id>: adrs must be a list of paths`.
  - `features.check(root, files)` reports `features.toml: <id>: adr <path> is not a file` for each `adrs` path that is not a file. Each `Result.features` summary gains `"adrs": [<path>, …]`.

- [ ] **Step 1: Write the failing tests**

In `scripts/test_features.py`, after the `REGISTRY` constant, add:

```python
ALPHA_ADR = "docs/adr/0001-alpha.md"
#: REGISTRY with alpha naming one decision record (ADR-0022).
NAMED = REGISTRY.replace('spec = "docs/alpha.md"\n', f'spec = "docs/alpha.md"\nadrs = ["{ALPHA_ADR}"]\n')
```

After the class `Registry`, add:

```python
class Decisions(unittest.TestCase):
    def test_a_feature_names_its_decision_records_by_path(self):
        with good_repo(**{"features.toml": NAMED, ALPHA_ADR: "# ADR-0001: Alpha\n"}) as repo:
            result = repo.check()
        self.assertEqual(result.errors, [])
        self.assertEqual([f["adrs"] for f in result.features], [[ALPHA_ADR], []])
        registry, _, _ = features.load(NAMED)
        self.assertEqual([f.adrs for f in registry], [(ALPHA_ADR,), ()])

    def test_a_decision_record_that_is_not_a_file_fails(self):
        with good_repo(**{"features.toml": NAMED}) as repo:
            errors = repo.check().errors
        self.assertEqual(errors, [f"features.toml: alpha: adr {ALPHA_ADR} is not a file"])

    def test_adrs_that_is_not_a_list_of_paths_fails(self):
        _, _, errors = features.load(NAMED.replace(f'adrs = ["{ALPHA_ADR}"]', f'adrs = "{ALPHA_ADR}"'))
        self.assertEqual(errors, ["features.toml: alpha: adrs must be a list of paths"])
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `uv run --no-project --python 3.14 python -m unittest discover -s scripts -p test_features.py -k Decisions -v`
Expected: 3 failures. The first two report `features.toml: feature 1: unknown key 'adrs'`. The third gets that error instead of the expected one.

- [ ] **Step 3: Implement**

In `scripts/features.py`, extend the module docstring.

Replace:
```
`features.toml` at the repository root lists the features. Each has an `id`, a `name`, the globs of the files it owns
(`code`) and, optionally, the path of its `spec`. `ignore` lists the globs that are not code (documentation, for
```
with:
```
`features.toml` at the repository root lists the features. Each has an `id`, a `name`, the globs of the files it owns
(`code`) and, optionally, the path of its `spec` and the paths of the decision records that shaped it (`adrs`,
docs/adr/0022-decisions-in-the-index.md). `ignore` lists the globs that are not code (documentation, for
```

Replace:
```
registry that is malformed, names a missing spec, or has a glob that matches nothing. Reports, without failing:
```
with:
```
registry that is malformed, names a missing spec or decision record, or has a glob that matches nothing. Reports,
without failing:
```

Replace `_FEATURE_KEYS = {"id", "name", "code", "spec"}` with:

```python
_FEATURE_KEYS = {"id", "name", "code", "spec", "adrs"}
```

Replace the `Feature` dataclass with:

```python
@dataclass(frozen=True)
class Feature:
    id: str
    name: str
    code: tuple[str, ...]
    spec: str | None
    adrs: tuple[str, ...] = ()  # the decision records that shaped it, paths from the root (ADR-0022)
```

In `load`, replace:

```python
        if spec is not None and not isinstance(spec, str):
            errors.append(f"{where}: spec must be a path")
            spec = None
        features.append(Feature(fid, name if isinstance(name, str) else "", tuple(code), spec))
```

with:

```python
        if spec is not None and not isinstance(spec, str):
            errors.append(f"{where}: spec must be a path")
            spec = None
        adrs = entry.get("adrs", [])
        if not _strings(adrs):
            errors.append(f"{where}: adrs must be a list of paths")
            adrs = []
        features.append(Feature(fid, name if isinstance(name, str) else "", tuple(code), spec, tuple(adrs)))
```

In `check`, replace:

```python
        summary = {"id": feature.id, "name": feature.name, "spec": feature.spec,
                   "files": [p for p in files if any(matches(p, g) for g in feature.code)],
                   "statements": 0, "cited": 0}
        result.features.append(summary)
```

with:

```python
        summary = {"id": feature.id, "name": feature.name, "spec": feature.spec, "adrs": list(feature.adrs),
                   "files": [p for p in files if any(matches(p, g) for g in feature.code)],
                   "statements": 0, "cited": 0}
        result.features.append(summary)
        result.errors += [f"{REGISTRY}: {feature.id}: adr {path} is not a file"
                          for path in feature.adrs if not (root / path).is_file()]
```

- [ ] **Step 4: Run the tests to verify they pass**

Run: `uv run --no-project --python 3.14 python -m unittest discover -s scripts -p test_features.py -v`
Expected: every test `ok`, the three `Decisions` tests included.

- [ ] **Step 5: Prove each assertion by mutation**

Apply each mutation in turn, run the command from Step 4, see the named test fail, and restore.

| Mutation | Must fail |
|---|---|
| Drop `"adrs"` from `_FEATURE_KEYS` | `Decisions::test_a_feature_names_its_decision_records_by_path` |
| `if not (root / path).is_file()` → `if False` | `Decisions::test_a_decision_record_that_is_not_a_file_fails` |
| Delete the `if not _strings(adrs):` block | `Decisions::test_adrs_that_is_not_a_list_of_paths_fails` |
| Drop `"adrs": list(feature.adrs),` from the summary | `Decisions::test_a_feature_names_its_decision_records_by_path` |

- [ ] **Step 6: Update the spec `docs/specs/feature-registry.md`**

Replace the header line `- **Decision record:** [ADR-0016](../adr/0016-feature-registry.md)` with:

```markdown
- **Decision records:** [ADR-0016](../adr/0016-feature-registry.md), [ADR-0022](../adr/0022-decisions-in-the-index.md)
  (`adrs`)
```

In the registry example, replace:

```toml
spec = "docs/specs/dependency-graph.md"    # optional
```

with:

```toml
spec = "docs/specs/dependency-graph.md"    # optional
adrs = ["docs/adr/0015-dependency-graph.md"]   # optional: the decision records that shaped it
```

Under `## Behaviour`, after the bullet that begins `- A spec path that does not exist fails;`, add:

```markdown
- A feature may name the decision records that shaped it in `adrs`, paths from the repository root; a path that is
  not a file fails, as does an `adrs` that is not a list of paths. A record no feature names is not a gap.
  `scripts/test_features.py::Decisions::test_a_feature_names_its_decision_records_by_path`
  `scripts/test_features.py::Decisions::test_a_decision_record_that_is_not_a_file_fails`
  `scripts/test_features.py::Decisions::test_adrs_that_is_not_a_list_of_paths_fails`
```

- [ ] **Step 7: Run the whole gate**

Run: `uv run --no-project --python 3.14 python scripts/features.py && npx -y -p node@22 -c 'node --version && uv run --no-project --python 3.14 python -m unittest discover -s scripts -v'`
Expected: `OK` from `features.py`; `v22.`; every test `ok`, none skipped.

- [ ] **Step 8: Commit**

```bash
git branch --show-current   # must print docs/adr-0022-decisions-in-the-index
git add scripts/features.py scripts/test_features.py docs/specs/feature-registry.md
git commit -F - <<'EOF'
features.py: a feature names its decision records in `adrs` (ADR-0022)

A path that is not a file fails, as a citation that does not resolve does.

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
EOF
```

---

### Task 2: The index lists each repository's decision records (`index.py`)

**Files:**
- Modify: `scripts/index.py` (the docstring, imports, a new section `# --- decision records ---`, `index_repo`, `metrics`, `TOTALS`, `build`, `main`)
- Modify: `docs/specs/index.md`
- Test: `scripts/test_index.py` (fixture `DECIDED`, a new class `Decisions`, `Build.api` gains a `files` argument, one new `Build` test, and the exact-metrics test)

**Interfaces:**
- Consumes: `features.Feature.adrs` (Task 1).
- Produces:
  - `index.is_record(path: str) -> bool`
  - `index.front_matter(text: str) -> dict[str, str]`
  - `index.record(path: str, text: str | None, known: Container[str]) -> dict`, which returns `{"path", "title", "status", "date", "supersedes": [path…], "superseded_by": [path…]}`
  - `index.records(root: Path, files: Sequence[str]) -> list[dict]`
  - `index.status_kind(status: str) -> str`
  - In each repository entry: `"adrs": [record, …]`, sorted by path. Each feature entry gains `"adrs": [path, …]`. `metrics` gains `"adrs": int`, `"adrs_by_status": {kind: int}` and `"adrs_unnamed": int`. The top-level `metrics` gains the same three, summed over repositories.

- [ ] **Step 1: Write the failing tests**

In `scripts/test_index.py`, after the `REPO` constant, add:

```python
FIRST = "docs/adr/workspace/0001-first.md"
SECOND = "docs/adr/fintran/0002-second.md"
ABOS = "a-bos/docs/adr/ADR-0001-EDAB.md"
BROKEN = "docs/adr/0009-broken.md"

#: REPO with decision records in the layouts the repositories use (ADR-0022): finance-tools' front matter and
#: `**Supersedes:**` bullets across element directories, a-bos's `**Status:**` lines, and files that are not records.
DECIDED = REPO | {
    "features.toml": REPO["features.toml"]
    .replace('ignore = ["docs/**", "pyproject.toml"]', 'ignore = ["docs/**", "pyproject.toml", "a-bos/**", "overview/**"]')
    .replace('spec = "docs/parser.md"\n', f'spec = "docs/parser.md"\nadrs = ["{SECOND}"]\n'),
    "docs/adr/README.md": "# Decision records\n",
    "docs/adr/index.qmd": "# Not Markdown\n",
    "docs/adrs/0001-not.md": "# ADR-0001: Not under docs/adr\n",
    "overview/tests/fixtures/adr/0001-fixture.md": "# ADR-0001: A test fixture\n",
    FIRST: ("---\nstatus: Superseded by ADR-002\ndate: 2026-12-01\n---\n# ADR-001: Parse first\n\n"
            "- **Superseded by:** [ADR-002](../fintran/0002-second.md#why), [a page](https://example.test/x.md), "
            "[gone](../0404-missing.md)\n"),
    SECOND: ("---\nstatus: 'Accepted'\ndate: 2026-12-02\n---\n# ADR-002: Parse twice\n\n"
             "- **Date:** 2026-11-30 (drafted)\n- **Supersedes:** [ADR-001](../workspace/0001-first.md); the rest stands\n"),
    ABOS: ("# ADR-0001: Adopt EDAB\n\n-   **Status note (2026-07-14):** read below.\n-   **Status:** Accepted\n"
           "-   **Date:** 2026-07-13\n\n## Context\n\n- Supersedes the custodian assumptions, in prose.\n"),
    BROKEN: "No heading, no status.\n\n## Later\n\n- **Status:** Accepted\n",
}
```

In class `Repo`, replace the expected dict in `test_the_metrics_count_features_statements_and_tests` with:

```python
        self.assertEqual(self.entry()["metrics"], {
            "features": 2, "features_with_spec": 1, "features_without_spec": 1, "specs": 1, "statements": 2,
            "statements_citing_tests": 1, "statements_untested": 1, "tests": 2, "tests_cited": 1, "tests_uncited": 1,
            "adrs": 0, "adrs_by_status": {}, "adrs_unnamed": 0})
```

After the class `Repo`, add:

```python
class Decisions(unittest.TestCase):
    def entry(self) -> dict:
        with tempfile.TemporaryDirectory() as tmp:
            return index.index_repo(Path(tmp), write(Path(tmp), DECIDED))

    def by_path(self) -> dict[str, dict]:
        return {r["path"]: r for r in self.entry()["adrs"]}

    def test_every_markdown_file_under_a_docs_adr_directory_but_a_readme_is_a_record(self):
        entry = self.entry()
        self.assertEqual(entry["check_errors"], [])
        self.assertEqual([r["path"] for r in entry["adrs"]], [ABOS, BROKEN, SECOND, FIRST])
        for path in ("docs/adr/README.md", "docs/adr/index.qmd", "docs/adrs/0001-not.md",
                     "overview/tests/fixtures/adr/0001-fixture.md"):
            self.assertFalse(index.is_record(path), path)

    def test_status_and_date_come_from_the_front_matter_else_from_a_line_above_the_first_section(self):
        found = {p: (r["title"], r["status"], r["date"]) for p, r in self.by_path().items()}
        self.assertEqual(found, {
            FIRST: ("ADR-001: Parse first", "Superseded by ADR-002", "2026-12-01"),
            SECOND: ("ADR-002: Parse twice", "Accepted", "2026-12-02"),   # the front matter wins, unquoted
            ABOS: ("ADR-0001: Adopt EDAB", "Accepted", "2026-07-13"),     # a-bos: `-   **Status:**` lines
            BROKEN: ("", "", ""),                                         # below the first `## ` is not read
        })

    def test_supersession_links_resolve_from_the_record_s_directory_to_records_of_the_repository(self):
        found = {p: (r["supersedes"], r["superseded_by"]) for p, r in self.by_path().items()}
        self.assertEqual(found[SECOND], ([FIRST], []))
        self.assertEqual(found[FIRST], ([], [SECOND]))   # the anchor dropped; a URL and a missing file left out
        self.assertEqual(found[ABOS], ([], []))          # prose, not a link

    def test_a_record_that_cannot_be_read_is_listed_with_empty_fields(self):
        empty = {"title": "", "status": "", "date": "", "supersedes": [], "superseded_by": []}
        self.assertEqual(index.record("docs/adr/0001-x.md", None, set()), {"path": "docs/adr/0001-x.md", **empty})
        self.assertEqual(self.by_path()[BROKEN], {"path": BROKEN, **empty})

    def test_a_feature_carries_the_records_it_names_and_the_metrics_count_them_by_status_and_unnamed(self):
        entry = self.entry()
        self.assertEqual({f["id"]: f["adrs"] for f in entry["features"]}, {"parser": [SECOND], "everything": []})
        m = entry["metrics"]
        self.assertEqual((m["adrs"], m["adrs_by_status"], m["adrs_unnamed"]),
                         (4, {"": 1, "Accepted": 2, "Superseded": 1}, 3))
```

In class `Build`, replace `def api(self, broken: set[str]):` with `def api(self, broken: set[str], files: dict[str, str] = REPO):`, and inside it replace `return tarball(REPO)` with `return tarball(files)`. Then add to the class:

```python
    def test_the_totals_count_the_records_of_every_repository_by_status(self):
        with tempfile.TemporaryDirectory() as tmp:
            old = {"repos": {"jan-ru/b": {"checked_at": "2026-12-07T06:30:00Z", "metrics": {"tests": 7}}}}
            (Path(tmp) / index.OUTPUT).write_text(json.dumps(old))
            data = index.build(["jan-ru/a", "jan-ru/b", "jan-ru/c"], Path(tmp), self.api({"jan-ru/b"}, DECIDED), NOW)
        m = data["metrics"]
        self.assertEqual(data["version"], 2)
        self.assertEqual((m["adrs"], m["adrs_unnamed"]), (8, 6))   # jan-ru/b's kept entry predates records: 0
        self.assertEqual(m["adrs_by_status"], {"": 2, "Accepted": 4, "Superseded": 2})
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `uv run --no-project --python 3.14 python -m unittest discover -s scripts -p test_index.py -v`
Expected: the five `Decisions` tests fail. The new `Build` test and `test_the_metrics_count_features_statements_and_tests` fail with `KeyError: 'adrs'` or a dict mismatch. The rest pass.

- [ ] **Step 3: Implement**

In `scripts/index.py`'s docstring, after the `- **tests**: …` bullet, add:

```
- **decision records** (docs/adr/0022-decisions-in-the-index.md): every Markdown file under a `docs/adr` directory but
  a README, with its title, status, date and the records it supersedes and is superseded by; each feature lists the
  records its `features.toml` entry names (`adrs`);
```

Replace the metrics bullet's last line `tests, tests no spec cites.` with `tests, tests no spec cites, decision records (by status) and records no feature names.`

Replace the imports block's

```python
import ast
import io
import json
import re
```

with

```python
import ast
import io
import json
import posixpath
import re
```

and

```python
from collections.abc import Callable, Iterable, Sequence
```

with

```python
from collections import Counter
from collections.abc import Callable, Container, Iterable, Sequence
```

After `_UNTESTED = "`untested`"`, add:

```python
_FRONT_MATTER = re.compile(r"\A---\n(.*?)\n---\n", re.DOTALL)
#: A `**Status:**`-style line, bulleted or not (a-bos writes `-   **Status:** Accepted`). The colon is inside the bold,
#: so finance-tools' `**Status note (…):**` is not one.
_RECORD_FIELD = re.compile(r"\s*(?:[-*]\s+)?\*\*(Status|Date|Supersedes|Superseded by):\*\*(.*)")
_LINK = re.compile(r"\[[^\]]*\]\(([^)\s]+)\)")
```

Before the section `# --- one repository ---`, add:

```python
# --- decision records -----------------------------------------------------------------------------------------------


def is_record(path: str) -> bool:
    """A decision record: a Markdown file under a `docs/adr` directory at any depth, not a README (ADR-0022)."""
    name = PurePosixPath(path).name
    return name.endswith(".md") and name != "README.md" and "/docs/adr/" in f"/{path}"


def front_matter(text: str) -> dict[str, str]:
    """The `key: value` lines of a leading `---` block, read without a YAML parser; quotes around a value dropped."""
    found = _FRONT_MATTER.match(text)
    fields: dict[str, str] = {}
    for line in found.group(1).splitlines() if found else []:
        key, sep, value = line.partition(":")
        if sep and key.strip() and not line[0].isspace():
            fields[key.strip()] = value.strip().strip("'\"")
    return fields


def _record_links(path: str, value: str, known: Container[str]) -> list[str]:
    """The records a `**Supersedes:**` line links to, resolved from *path*'s directory; any other link is dropped."""
    found: list[str] = []
    for target in _LINK.findall(value):
        target = target.split("#", 1)[0]
        if not target or ":" in target or target.startswith("/"):
            continue  # an anchor alone, a URL (`https:`, `mailto:`) or an absolute path
        resolved = posixpath.normpath(posixpath.join(posixpath.dirname(path), target))
        if resolved in known and resolved not in found:
            found.append(resolved)
    return found


def record(path: str, text: str | None, known: Container[str]) -> dict:
    """One decision record (ADR-0022): its title, status and date, and the records it supersedes and is superseded by.

    The title is the first `# ` heading, as written. Status and date come from the front matter, else from a
    `**Status:**` / `**Date:**` line above the first `## ` heading; the supersessions are the links on a
    `**Supersedes:**` / `**Superseded by:**` line there that name a record in *known*. A field that cannot be read is
    empty, never an error: the index reports, the repository's own check gates.
    """
    entry: dict = {"path": path, "title": "", "status": "", "date": "", "supersedes": [], "superseded_by": []}
    if text is None:
        return entry
    text = text.replace("\r\n", "\n")
    front = front_matter(text)
    lines = text.splitlines()
    entry["title"] = next((line[2:].strip() for line in lines if line.startswith("# ")), "")
    stated: dict[str, str] = {}
    for line in lines:
        if line.startswith("## "):
            break
        if (field := _RECORD_FIELD.fullmatch(line)) is None:
            continue
        name, value = field.group(1), field.group(2).strip()
        if name in ("Status", "Date"):
            stated.setdefault(name.lower(), value)
        else:
            key = "supersedes" if name == "Supersedes" else "superseded_by"
            entry[key] += [p for p in _record_links(path, value, known) if p not in entry[key]]
    entry["status"] = front.get("status") or stated.get("status", "")
    entry["date"] = front.get("date") or stated.get("date", "")
    return entry


def records(root: Path, files: Sequence[str]) -> list[dict]:
    """Every decision record of a repository unpacked at *root*, by path (ADR-0022)."""
    paths = sorted(p for p in files if is_record(p))
    known = set(paths)
    return [record(p, _text(root, p), known) for p in paths]


def status_kind(status: str) -> str:
    """The word a status is counted under: `Superseded by ADR-0019` counts as `Superseded`, no status as ``."""
    words = status.split()
    return words[0].rstrip(",.;:") if words else ""
```

In `metrics`, replace:

```python
    cited = {normalize(t) for spec in entry["specs"] for s in spec["statements"] for t in s["tests"]}
    statements = [s for spec in entry["specs"] for s in spec["statements"]]
    return {
```

with:

```python
    cited = {normalize(t) for spec in entry["specs"] for s in spec["statements"] for t in s["tests"]}
    statements = [s for spec in entry["specs"] for s in spec["statements"]]
    named = {path for f in entry["features"] for path in f["adrs"]}
    return {
```

and replace:

```python
        "tests_uncited": sum(1 for t in found if t not in cited),
    }
```

with:

```python
        "tests_uncited": sum(1 for t in found if t not in cited),
        "adrs": len(entry["adrs"]),
        "adrs_by_status": dict(sorted(Counter(status_kind(r["status"]) for r in entry["adrs"]).items())),
        "adrs_unnamed": sum(1 for r in entry["adrs"] if r["path"] not in named),
    }
```

In `index_repo`, replace:

```python
    feature_entries = [{"id": f.id, "name": f.name, "spec": f.spec, "files": len(owned.get(f.id, [])),
```

with:

```python
    feature_entries = [{"id": f.id, "name": f.name, "spec": f.spec, "adrs": list(f.adrs),
                        "files": len(owned.get(f.id, [])),
```

and replace:

```python
        "uncited_tests": uncited_tests(found, cited),
    }
```

with:

```python
        "uncited_tests": uncited_tests(found, cited),
        "adrs": records(root, files),
    }
```

Replace `TOTALS` and `build`'s return with:

```python
TOTALS = ("features", "features_with_spec", "features_without_spec", "specs", "statements", "statements_citing_tests",
          "statements_untested", "tests", "tests_cited", "tests_uncited", "adrs", "adrs_unnamed")


def build(repos: Sequence[str], history: Path, api: Callable[..., bytes], now: datetime) -> dict:
    path = history / OUTPUT
    previous = json.loads(path.read_text(encoding="utf-8")).get("repos", {}) if path.exists() else {}
    read = scan(repos, api, previous, now)
    totals: dict = {k: sum(r.get("metrics", {}).get(k, 0) for r in read.values()) for k in TOTALS}
    by_status: Counter[str] = Counter()
    for entry in read.values():  # a kept entry from before ADR-0022 has no records: it adds nothing
        by_status.update(entry.get("metrics", {}).get("adrs_by_status", {}))
    totals["adrs_by_status"] = dict(sorted(by_status.items()))
    return {
        "version": VERSION,
        "generated_at": f"{now:%Y-%m-%dT%H:%M:%SZ}",
        "metrics": totals,
        "repos": read,
    }
```

In `main`, replace:

```python
          f"{m['tests_uncited']}/{m['tests']} tests no spec cites")
```

with:

```python
          f"{m['tests_uncited']}/{m['tests']} tests no spec cites, "
          f"{m['adrs']} decision records ({m['adrs_unnamed']} named by no feature)")
```

- [ ] **Step 4: Run the tests to verify they pass**

Run: `uv run --no-project --python 3.14 python -m unittest discover -s scripts -p test_index.py -v`
Expected: every test `ok`.

- [ ] **Step 5: Prove each assertion by mutation**

Apply each mutation in turn, run the command from Step 4, see the named test fail, and restore.

| Mutation | Must fail |
|---|---|
| In `is_record`, drop `and name != "README.md"` | `Decisions::test_every_markdown_file_under_a_docs_adr_directory_but_a_readme_is_a_record` |
| In `is_record`, `"/docs/adr/" in f"/{path}"` → `"adr/" in path` | the same (the fixture and `docs/adrs` become records) |
| In `is_record`, `name.endswith(".md")` → `True` | the same (`index.qmd`) |
| `front.get("date") or stated.get("date", "")` → `stated.get("date") or front.get("date", "")` | `…::test_status_and_date_come_from_the_front_matter_else_from_a_line_above_the_first_section` |
| Delete `if line.startswith("## "): break` | the same (`BROKEN` gets `Accepted`) |
| In `front_matter`, drop `.strip("'\"")` | the same (`'Accepted'`) |
| In `_RECORD_FIELD`, `):\*\*(.*)` → `)[^*]*\*\*(.*)` | the same (a-bos reads `read below.`) |
| In `_record_links`, delete `target = target.split("#", 1)[0]` | `…::test_supersession_links_resolve_from_the_record_s_directory_to_records_of_the_repository` |
| `if resolved in known and …` → `if resolved not in found` | the same (the missing file is kept) |
| `posixpath.join(posixpath.dirname(path), target)` → `target` | the same |
| Delete `if text is None: return entry` (so `None.replace` raises) | `…::test_a_record_that_cannot_be_read_is_listed_with_empty_fields` |
| `status_kind(r["status"])` → `r["status"]` in `metrics` | `…::test_a_feature_carries_the_records_it_names_and_the_metrics_count_them_by_status_and_unnamed` |
| `"adrs": list(f.adrs)` → `"adrs": []` in `index_repo` | the same (`parser` and `adrs_unnamed`) |
| Delete the `by_status` loop in `build` | `Build::test_the_totals_count_the_records_of_every_repository_by_status` |

- [ ] **Step 6: Update the spec `docs/specs/index.md`**

Replace the header line:

```markdown
- **Decision records:** [ADR-0017](../adr/0017-cross-repo-index.md), superseded by
  [ADR-0019](../adr/0019-index-lists-only-uncited-tests.md) (only uncited tests, by file)
```

with:

```markdown
- **Decision records:** [ADR-0017](../adr/0017-cross-repo-index.md), superseded by
  [ADR-0019](../adr/0019-index-lists-only-uncited-tests.md) (only uncited tests, by file);
  [ADR-0022](../adr/0022-decisions-in-the-index.md) (decision records)
```

In the JSON example, replace:

```
   "features": [{"id": "camt053-reader", "name": "…", "spec": "fintran/spec/camt053.md", "files": 4,
                 "home": {"kind": "package", "path": "fintran"}}],
```

with:

```
   "features": [{"id": "camt053-reader", "name": "…", "spec": "fintran/spec/camt053.md",
                 "adrs": ["docs/adr/fintran/0108-fintran-declared-public-surface.md"], "files": 4,
                 "home": {"kind": "package", "path": "fintran"}}],
```

replace:

```
   "uncited_tests": {"fintran/tests/readers/test_mt940.py": ["TestHeader::test_y", "test_z"]},
```

with:

```
   "uncited_tests": {"fintran/tests/readers/test_mt940.py": ["TestHeader::test_y", "test_z"]},
   "adrs": [{"path": "docs/adr/workspace/0007-openbb-connector-backing.md", "title": "ADR-007: …",
             "status": "Superseded by ADR-069, ADR-070", "date": "2026-06-21", "supersedes": [],
             "superseded_by": ["docs/adr/workspace/0069-openbb5-core-economy-ecb-only.md", "…"]}],
```

and replace:

```
               "tests_uncited": 14250}}}}
```

with:

```
               "tests_uncited": 14250, "adrs": 145, "adrs_by_status": {"Accepted": 120, "Superseded": 20, "…": 5},
               "adrs_unnamed": 140}}}}
```

Replace the Behaviour bullet that begins `- The metrics count features with and without a spec,` (and its citation line) with:

```markdown
- The metrics count features with and without a spec, specs, statements with and without a test, tests cited and
  not cited, and decision records: all of them, by status, and those no feature names (not a gap).
  `scripts/test_index.py::Repo::test_the_metrics_count_features_statements_and_tests`
  `scripts/test_index.py::Decisions::test_a_feature_carries_the_records_it_names_and_the_metrics_count_them_by_status_and_unnamed`
```

After the last Behaviour bullet (`- A repository without features.toml …`), add:

```markdown
- A decision record is a Markdown file under a `docs/adr` directory at any depth, other than a `README.md`; the
  records are listed by path, the only identity, since numbers repeat within a repository.
  `scripts/test_index.py::Decisions::test_every_markdown_file_under_a_docs_adr_directory_but_a_readme_is_a_record`
- A record's title is its first `# ` heading as written; its status and date come from its front matter, else from a
  `**Status:**` / `**Date:**` line (bulleted or not) above the first `## ` heading.
  `scripts/test_index.py::Decisions::test_status_and_date_come_from_the_front_matter_else_from_a_line_above_the_first_section`
- The records it supersedes and is superseded by are the links on a `**Supersedes:**` / `**Superseded by:**` line,
  resolved from the record's own directory, an anchor dropped, and kept only when they name a record of the same
  repository.
  `scripts/test_index.py::Decisions::test_supersession_links_resolve_from_the_record_s_directory_to_records_of_the_repository`
- A record whose fields cannot be read is listed with them empty, not dropped and not failed.
  `scripts/test_index.py::Decisions::test_a_record_that_cannot_be_read_is_listed_with_empty_fields`
- Each feature lists the records its `features.toml` entry names; the totals count every repository's records by
  the first word of their status (`Superseded by ADR-N` as `Superseded`), and the index's `version` stays 2: a kept
  entry from before has no records and adds none.
  `scripts/test_index.py::Decisions::test_a_feature_carries_the_records_it_names_and_the_metrics_count_them_by_status_and_unnamed`
  `scripts/test_index.py::Build::test_the_totals_count_the_records_of_every_repository_by_status`
```

Under `## Out of scope`, add:

```markdown
- A decision record's text: the browser links to the file at the indexed commit (ADR-0022).
```

- [ ] **Step 7: Run the whole gate**

Run: `uv run --no-project --python 3.14 python scripts/features.py && npx -y -p node@22 -c 'node --version && uv run --no-project --python 3.14 python -m unittest discover -s scripts -v'`
Expected: `OK`; `v22.`; every test `ok`, none skipped. `test_browser.py` is unaffected: its fixtures come from `test_ct.py`, not from `index.py`.

- [ ] **Step 8: Commit**

```bash
git add scripts/index.py scripts/test_index.py docs/specs/index.md
git commit -F - <<'EOF'
index.py: each repository's decision records, and the ones each feature names (ADR-0022)

Records are Markdown under any docs/adr directory but README.md, read for title, status, date and
supersession links; metrics count them by status and those no feature names. Version stays 2.

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
EOF
```

---

### Task 3: `ct` shows decision records, and `ct.js` answers the same (`ct.py`, `browser/ct.js`)

`ct.py` and `ct.js` change in one task. `test_browser.py::Views::test_show_answers_as_ct_does_for_every_reference_and_flag_from_either_index_version` compares every `show` reference, `jan-ru/demo#parser` included. A key that `ct.py` adds and `ct.js` lacks turns the suite red until both have it.

**Files:**
- Modify: `scripts/ct.py` (the docstring, new helpers `adrs_of` and `named_by`, `resolve`, `show_view`, a new `adrs_view`, text, `parser`, `run`)
- Modify: `browser/ct.js` (`adrsOf`, `namedBy`, `resolve`, `showView`, `adrsView`, the `globalThis.ct` export)
- Modify: `docs/specs/ct.md`, and the Views bullets of `docs/specs/browser.md`
- Test: `scripts/test_ct.py` (the fixture `DECIDED` and a new class `Decisions`), `scripts/test_browser.py` (`HARNESS`, `REFS`, the `Views` tests)

**Interfaces:**
- Consumes: the index keys from Task 2. A repository's `adrs` is a list of records `{"path", "title", "status", "date", "supersedes", "superseded_by"}`, and a feature's `adrs` is a list of paths. Either may be absent.
- Produces:
  - `ct.adrs_of(entry: Mapping, feature: Mapping) -> list[dict] | None`. A path the index does not list becomes `{"path": p, "title": None, "status": None}`. It returns `None` when the feature has no `adrs` key.
  - `ct.named_by(entry: Mapping, path: str) -> list[dict]`, the feature entries naming the record.
  - `ct.adrs_view(index, repo: str | None, *, status: str | None = None, unnamed: bool = False) -> dict`, which returns `{"kind": "adrs", "adrs": [{"repo", **record, "features": [id…]}], "repos_not_read": [repo…]}`.
  - `ct.resolve` returns `{"kind": "adr", "repo", "path", "adr": record}` for a record's path. `show_view` of it returns `{"kind": "adr", "repo", **record, "features": [feature row…]}`.
  - `show_view` of a feature gains `"adrs": adrs_of(...)`.
  - CLI: `ct adrs [repo] [--status TEXT] [--unnamed] [--json]`.
  - `ct.js` exports `adrsOf`, `namedBy` and `adrsView(index, repo, {status = null, unnamed = false})`, with the same answers.
  - `test_ct.py` exports `DECIDED`, `A_FIRST`, `A_SECOND`, `A_WHOLE` and `A_GONE` for `test_browser.py`.

- [ ] **Step 1: Write the failing `ct.py` tests**

In `scripts/test_ct.py`, after the `SMALL` definition, add:

```python
A_FIRST = "docs/adr/0001-parse-first.md"
A_SECOND = "docs/adr/0002-parse-twice.md"
A_WHOLE = "docs/adr/0003-one-repository.md"
A_GONE = "docs/adr/0009-gone.md"


def decision(path: str, title: str, status: str, date: str = "2026-12-01", supersedes: tuple[str, ...] = (),
             superseded_by: tuple[str, ...] = ()) -> dict:
    return {"path": path, "title": title, "status": status, "date": date, "supersedes": list(supersedes),
            "superseded_by": list(superseded_by)}


#: SMALL with decision records (ADR-0022). parser names one record the index lists and one it does not, writer names
#: none, and everything and web were not read for them; the other two repositories' records were not read either.
DECIDED = json.loads(json.dumps(SMALL))
_DEMO = DECIDED["repos"]["jan-ru/demo"]
_DEMO["adrs"] = [decision(A_FIRST, "ADR-0001: Parse first", "Superseded by ADR-0002", superseded_by=(A_SECOND,)),
                 decision(A_SECOND, "ADR-0002: Parse twice", "Accepted", "2026-12-02", supersedes=(A_FIRST,)),
                 decision(A_WHOLE, "ADR-0003: One repository", "", "")]
_DEMO["features"][0]["adrs"] = [A_SECOND, A_GONE]
_DEMO["features"][1]["adrs"] = []
_DEMO["metrics"] |= {"adrs": 3, "adrs_by_status": {"": 1, "Accepted": 1, "Superseded": 1}, "adrs_unnamed": 2}
```

After the class `Lists`, add:

```python
class Decisions(unittest.TestCase):
    def test_adrs_lists_the_records_of_each_repository_with_their_status_and_the_features_naming_them(self):
        view = ct.adrs_view(DECIDED, None)
        self.assertEqual([(r["repo"], r["path"], r["status"], r["features"]) for r in view["adrs"]], [
            ("jan-ru/demo", A_FIRST, "Superseded by ADR-0002", []),
            ("jan-ru/demo", A_SECOND, "Accepted", ["parser"]),
            ("jan-ru/demo", A_WHOLE, "", [])])
        self.assertEqual(view["repos_not_read"], ["jan-ru/other", "someone/demo"])
        self.assertEqual(ct.adrs_view(INDEX, "jan-ru/demo"),
                         {"kind": "adrs", "adrs": [], "repos_not_read": ["jan-ru/demo"]})

    def test_adrs_keeps_the_records_whose_status_starts_with_a_text_or_that_no_feature_names(self):
        paths = lambda view: [r["path"] for r in view["adrs"]]  # noqa: E731
        self.assertEqual(paths(ct.adrs_view(DECIDED, "jan-ru/demo", status="superseded")), [A_FIRST])
        self.assertEqual(paths(ct.adrs_view(DECIDED, "jan-ru/demo", status="ACC")), [A_SECOND])
        self.assertEqual(paths(ct.adrs_view(DECIDED, None, unnamed=True)), [A_FIRST, A_WHOLE])

    def test_a_record_path_names_the_record_with_its_supersessions_and_the_features_naming_it(self):
        second = show(f"jan-ru/demo/{A_SECOND}", DECIDED)
        self.assertEqual((second["kind"], second["title"], second["status"], second["supersedes"]),
                         ("adr", "ADR-0002: Parse twice", "Accepted", [A_FIRST]))
        self.assertEqual([f["id"] for f in second["features"]], ["parser"])
        first = show(f"jan-ru/demo/{A_FIRST}", DECIDED)
        self.assertEqual((first["superseded_by"], first["features"]), ([A_SECOND], []))
        with self.assertRaises(ct.NotFound):
            ct.resolve(INDEX, f"jan-ru/demo/{A_SECOND}")

    def test_a_feature_shows_its_records_none_as_an_empty_list_and_unread_as_null(self):
        second = DECIDED["repos"]["jan-ru/demo"]["adrs"][1]
        self.assertEqual(show("jan-ru/demo#parser", DECIDED)["adrs"],
                         [second, {"path": A_GONE, "title": None, "status": None}])
        self.assertEqual(show("jan-ru/demo#writer", DECIDED)["adrs"], [])
        self.assertIsNone(show("jan-ru/demo#web", DECIDED)["adrs"])
        self.assertIsNone(show("jan-ru/demo#parser", INDEX)["adrs"])

    def test_adrs_a_record_and_a_feature_print_their_decisions_as_text_or_json(self):
        code, out, _ = run("adrs", index=DECIDED)
        self.assertEqual(code, 0)
        self.assertIn(f"demo/{A_FIRST}  [Superseded by ADR-0002]  ADR-0001: Parse first  (no feature)\n", out)
        self.assertIn(f"demo/{A_SECOND}  [Accepted]  ADR-0002: Parse twice\n", out)
        self.assertIn("not read: other", out)
        self.assertIn(f"  superseded by {A_SECOND}", run("show", f"jan-ru/demo/{A_FIRST}", index=DECIDED)[1])
        parser = run("show", "jan-ru/demo#parser", index=DECIDED)[1]
        self.assertIn(f"  {A_SECOND}  [Accepted]  ADR-0002: Parse twice\n", parser)
        self.assertIn(f"  {A_GONE}  [NO STATUS]", parser)
        self.assertIn("decisions: not read", run("show", "jan-ru/demo#web", index=DECIDED)[1])
        self.assertIn("3 decisions (2 named by no feature)", run("repos", index=DECIDED)[1])
        self.assertEqual(json.loads(run("adrs", "--unnamed", "--json", index=DECIDED)[1])["kind"], "adrs")
```

- [ ] **Step 2: Write the failing parity tests**

In `scripts/test_browser.py`, replace the import line with:

```python
from test_ct import A_FIRST, A_GONE, A_SECOND, A_WHOLE, DECIDED, INDEX, SMALL, T_CASE, T_FREE, T_PARSE
```

In `HARNESS`, after the line `case "find": return ct.findView(index, args[0], args[1], args[2]);`, add:

```js
      case "adrs": return ct.adrsView(index, args[0], args[1]);
```

In `REFS`, replace the line:

```python
        "jan-ru/demo/web/src/app.test.ts::app",
```

with:

```python
        "jan-ru/demo/web/src/app.test.ts::app",
        f"jan-ru/demo/{A_FIRST}", f"jan-ru/demo/{A_SECOND}", f"jan-ru/demo/{A_WHOLE}",
```

and add `f"jan-ru/demo/{A_GONE}"` at the end of the list, among the references that match nothing.

In `Views.test_show_answers_as_ct_does_for_every_reference_and_flag_from_either_index_version`, replace `for index in (INDEX, SMALL):` with `for index in (INDEX, SMALL, DECIDED):`. Then add to the class `Views`:

```python
    def test_adrs_answers_as_ct_does_from_an_index_with_decision_records_or_without(self):
        for index in (INDEX, DECIDED):
            calls = [(["adrs", repo, {"status": status, "unnamed": unnamed}],
                      lambda r=repo, s=status, u=unnamed, i=index: ct.adrs_view(i, r, status=s, unnamed=u))
                     for repo in (None, "jan-ru/demo", "demo") for status in (None, "superseded")
                     for unnamed in (False, True)]
            self.assert_same(index, calls)
```

- [ ] **Step 3: Run the tests to verify they fail**

Run: `npx -y -p node@22 -c 'node --version && uv run --no-project --python 3.14 python -m unittest discover -s scripts -p "test_[cb]*.py" -v'`
Expected: `v22.`. In `test_ct`, every `Decisions` test fails (`AttributeError: … 'adrs_view'`, `NotFound`, `KeyError: 'adrs'`, or exit code 2 from argparse). In `test_browser`, only `test_adrs_answers…` fails, because Python lacks `adrs_view` and Node lacks `adrsView`. `test_show_answers…` still passes: neither side knows records yet, so both answer the record references with the same `NotFound` and omit a feature's `adrs`. It fails only while one side has changed and the other has not, which Step 7's mutations use. No test is skipped. (`test_[cb]*.py` matches `test_ct.py`, `test_browser.py` and `test_collect*.py`; the collector's tests stay `ok`.)

- [ ] **Step 4: Implement in `scripts/ct.py`**

In the docstring, after the line `    python3 scripts/ct.py find camt053`, add:

```
    python3 scripts/ct.py adrs finance-tools --unnamed             # decision records, their status, who names them
    python3 scripts/ct.py show control-tower/docs/adr/0022-decisions-in-the-index.md   # one record
```

and replace `` `<repo>/<path>` for a package (by path or name), a directory, a module, a spec or a test file; `` with `` `<repo>/<path>` for a package (by path or name), a directory, a module, a spec, a decision record or a test file; ``.

After `specs_of`, add:

```python
def adrs_of(entry: Mapping, feature: Mapping) -> list[dict] | None:
    """The decision records a feature names, as the index lists them; a path it does not list has no title or status.

    None when the index has not read them: an absent key is "not read", not "none" (ADR-0022).
    """
    paths = feature.get("adrs")
    if paths is None:
        return None
    known = {r["path"]: r for r in entry.get("adrs") or []}
    return [known.get(p, {"path": p, "title": None, "status": None}) for p in paths]


def named_by(entry: Mapping, path: str) -> list[dict]:
    """The features that name the decision record at *path*."""
    return [f for f in entry.get("features", []) if path in (f.get("adrs") or [])]
```

In `resolve`, replace:

```python
    for spec in entry.get("specs", []):
        if spec["path"] == rest:
            return {"kind": "spec", "repo": repo, "path": rest, "spec": spec}
```

with:

```python
    for spec in entry.get("specs", []):
        if spec["path"] == rest:
            return {"kind": "spec", "repo": repo, "path": rest, "spec": spec}
    for found in entry.get("adrs") or []:
        if found["path"] == rest:
            return {"kind": "adr", "repo": repo, "path": rest, "adr": found}
```

In `show_view`, replace:

```python
        out |= _feature_row(feature) | {"files": feature["files"]}
        feature_ids = [feature["id"]]
```

with:

```python
        out |= _feature_row(feature) | {"files": feature["files"]}
        out["adrs"] = adrs_of(entry, feature)
        feature_ids = [feature["id"]]
```

and replace:

```python
    elif kind == "spec":
        return out | target["spec"]
```

with:

```python
    elif kind == "adr":
        return out | target["adr"] | {"features": [_feature_row(f) for f in named_by(entry, unit)]}
    elif kind == "spec":
        return out | target["spec"]
```

After `find_view`, add:

```python
def adrs_view(index: Mapping, repo: str | None, *, status: str | None = None, unnamed: bool = False) -> dict:
    """Each repository's decision records with their status and the features naming them (ADR-0022).

    *status* keeps the records whose status starts with it, case ignored (`superseded` keeps `Superseded by ADR-N`);
    *unnamed* keeps those no feature names. A repository whose records the index has not read is listed apart.
    """
    rows, unread = [], []
    for r in _repos(index, repo):
        entry = index["repos"][r]
        if entry.get("adrs") is None:
            unread.append(r)
            continue
        for found in entry["adrs"]:
            names = [f["id"] for f in named_by(entry, found["path"])]
            if status and not (found.get("status") or "").casefold().startswith(status.casefold()):
                continue
            if unnamed and names:
                continue
            rows.append({"repo": r, **found, "features": names})
    return {"kind": "adrs", "adrs": rows, "repos_not_read": unread}
```

In the text output, replace `_metrics_line` with:

```python
def _metrics_line(m: Mapping) -> str:
    if not m:
        return "no metrics"
    line = (f"{m.get('features', 0)} features ({m.get('features_without_spec', 0)} without spec), "
            f"{m.get('statements_citing_tests', 0)}/{m.get('statements', 0)} statements tested, "
            f"{m.get('tests_cited', 0)}/{m.get('tests', 0)} tests cited")
    if "adrs" in m:
        line += f", {m['adrs']} decisions ({m.get('adrs_unnamed', 0)} named by no feature)"
    return line
```

After `_spec_lines`, add:

```python
def _adr_line(r: Mapping) -> str:
    return f"{r['path']}  [{r.get('status') or 'NO STATUS'}]  {r.get('title') or ''}".rstrip()


def _adr_lines(records: Sequence[Mapping] | None) -> list[str]:
    """A feature's decision records, or that the index has not read them."""
    if records is None:
        return ["decisions: not read"]
    return ["decisions:", *("  " + _adr_line(r) for r in records)] if records else ["decisions: (none)"]


def _record_text(view: Mapping) -> list[str]:
    lines = [f"decision {_short(view['repo'])}/{view['path']}", f"  {view['title'] or '(no title)'}",
             f"  status {view['status'] or 'NONE'}, date {view['date'] or 'NONE'}"]
    lines += [f"  supersedes {p}" for p in view["supersedes"]]
    lines += [f"  superseded by {p}" for p in view["superseded_by"]]
    return [*lines, "features:", *(_feature_lines(view["features"]) or ["  (none)"])]
```

In `text`, replace:

```python
    elif kind in ("features", "gaps", "find"):
        lines = _list_text(view)
```

with:

```python
    elif kind in ("features", "gaps", "find", "adrs"):
        lines = _list_text(view)
    elif kind == "adr":
        lines = _record_text(view)
```

In `_unit_text`, replace:

```python
    if kind == "feature":
        lines.append(f"  {view['name']}; spec {view['spec'] or 'NONE'}; home {view['home']['kind']} "
                     f"{view['home']['path']}; {view['files']} files")
```

with:

```python
    if kind == "feature":
        lines.append(f"  {view['name']}; spec {view['spec'] or 'NONE'}; home {view['home']['kind']} "
                     f"{view['home']['path']}; {view['files']} files")
        lines += _adr_lines(view["adrs"])
```

In `_list_text`, replace:

```python
    kind = view["kind"]
    if kind == "features":
```

with:

```python
    kind = view["kind"]
    if kind == "adrs":
        return [*(f"{_short(r['repo'])}/{_adr_line(r)}" + ("" if r["features"] else "  (no feature)")
                  for r in view["adrs"]),
                *(f"not read: {_short(r)}" for r in view["repos_not_read"])]
    if kind == "features":
```

In `parser`, before `return top`, add:

```python
    adrs = sub.add_parser("adrs", parents=[common], help="decision records, in one repository or all, with their status")
    adrs.add_argument("repo", nargs="?")
    adrs.add_argument("--status", help="only the records whose status starts with this text, case ignored")
    adrs.add_argument("--unnamed", action="store_true", help="only the records no feature names")
```

In `run`, replace:

```python
        case "gaps":
            return gaps_view(index, args.repo)
```

with:

```python
        case "gaps":
            return gaps_view(index, args.repo)
        case "adrs":
            return adrs_view(index, args.repo, status=args.status, unnamed=args.unnamed)
```

- [ ] **Step 5: Implement in `browser/ct.js`**

After `specsOf`, add:

```js
  /**
   * The decision records a feature names, as the index lists them; a path it does not list has no title or status.
   * null when the index has not read them: an absent key is "not read", not "none" (ADR-0022).
   */
  const adrsOf = (entry, feature) => {
    if (feature.adrs === undefined || feature.adrs === null) return null;
    const known = new Map((entry.adrs ?? []).map((r) => [r.path, r]));
    return feature.adrs.map((p) => known.get(p) ?? { path: p, title: null, status: null });
  };

  /** The features that name the decision record at `path`. */
  const namedBy = (entry, path) => (entry.features ?? []).filter((f) => (f.adrs ?? []).includes(path));
```

In `resolve`, replace:

```js
    for (const spec of entry.specs ?? []) {
      if (spec.path === rest) return { kind: "spec", repo, path: rest, spec };
    }
```

with:

```js
    for (const spec of entry.specs ?? []) {
      if (spec.path === rest) return { kind: "spec", repo, path: rest, spec };
    }
    for (const found of entry.adrs ?? []) {
      if (found.path === rest) return { kind: "adr", repo, path: rest, adr: found };
    }
```

In `showView`, replace:

```js
      out = { ...out, ...featureRow(feature), files: feature.files };
```

with:

```js
      out = { ...out, ...featureRow(feature), files: feature.files, adrs: adrsOf(entry, feature) };
```

and replace:

```js
    } else if (kind === "spec") {
      return { ...out, ...target.spec };
```

with:

```js
    } else if (kind === "adr") {
      return { ...out, ...target.adr, features: namedBy(entry, target.path).map(featureRow) };
    } else if (kind === "spec") {
      return { ...out, ...target.spec };
```

After `findView`, add:

```js
  /**
   * Each repository's decision records with their status and the features naming them (ADR-0022). `status` keeps the
   * records whose status starts with it, case ignored; `unnamed` keeps those no feature names.
   */
  const adrsView = (index, repo, { status = null, unnamed = false } = {}) => {
    const rows = [];
    const unread = [];
    for (const r of reposNamed(index, repo)) {
      const entry = index.repos[r];
      if (entry.adrs === undefined || entry.adrs === null) {
        unread.push(r);
        continue;
      }
      for (const found of entry.adrs) {
        const names = namedBy(entry, found.path).map((f) => f.id);
        if (status && !(found.status ?? "").toLowerCase().startsWith(status.toLowerCase())) continue;
        if (unnamed && names.length) continue;
        rows.push({ repo: r, ...found, features: names });
      }
    }
    return { kind: "adrs", adrs: rows, repos_not_read: unread };
  };
```

Replace the export with:

```js
  globalThis.ct = {
    DEFAULT_LIMIT, INDEX_URL, NotFound, within, normalize, tests, homePath, featuresIn, specsOf, adrsOf, namedBy, page,
    repoOf, split, resolve, reposView, showView, featuresView, gapsView, findView, adrsView, statementText,
  };
```

- [ ] **Step 6: Run the tests to verify they pass**

Run: `npx -y -p node@22 -c 'node --version && uv run --no-project --python 3.14 python -m unittest discover -s scripts -p "test_[cb]*.py" -v'`
Expected: `v22.`; every test `ok`; no `skipped`.

- [ ] **Step 7: Prove each assertion by mutation**

Apply each mutation in turn, run the command from Step 6, see the named test fail, and restore.

| Mutation | Must fail |
|---|---|
| In `adrs_view`, delete the `if entry.get("adrs") is None:` block | `test_ct.py::Decisions::test_adrs_lists_the_records_of_each_repository_with_their_status_and_the_features_naming_them` |
| `.startswith(status.casefold())` → `== status.casefold()` | `test_ct.py::Decisions::test_adrs_keeps_the_records_whose_status_starts_with_a_text_or_that_no_feature_names` |
| Delete `if unnamed and names: continue` | the same |
| Delete the `for found in entry.get("adrs") or []:` loop in `resolve` | `test_ct.py::Decisions::test_a_record_path_names_the_record_with_its_supersessions_and_the_features_naming_it` |
| `named_by` returns `[]` | the same |
| In `adrs_of`, `if paths is None:` → `if not paths:` | `test_ct.py::Decisions::test_a_feature_shows_its_records_none_as_an_empty_list_and_unread_as_null` |
| In `_adr_lines`, `"decisions: not read"` → `"decisions: (none)"` | `test_ct.py::Decisions::test_adrs_a_record_and_a_feature_print_their_decisions_as_text_or_json` |
| In `ct.js`'s `adrsOf`, `return null` → `return []` | `test_browser.py::Views::test_show_answers_as_ct_does_for_every_reference_and_flag_from_either_index_version` |
| In `ct.js`'s `adrsOf`, `title: null, status: null` → `title: null` | the same |
| In `ct.js`'s `adrsView`, drop `.toLowerCase()` on `found.status` | `test_browser.py::Views::test_adrs_answers_as_ct_does_from_an_index_with_decision_records_or_without` |
| In `ct.js`'s `resolve`, delete the `entry.adrs` loop | `test_browser.py::Views::test_show_answers_as_ct_does_for_every_reference_and_flag_from_either_index_version` |

- [ ] **Step 8: Update the specs**

In `docs/specs/ct.md`, replace `- **Decision record:** [ADR-0018](../adr/0018-ct-cli.md)` with:

```markdown
- **Decision records:** [ADR-0018](../adr/0018-ct-cli.md), [ADR-0022](../adr/0022-decisions-in-the-index.md)
  (decision records)
```

Replace the Goal's first line `Answer questions about every repository's structure, features, specs and tests with one command each, as text for a` with `Answer questions about every repository's structure, features, specs, tests and decision records with one command each, as text for a`.

In the Usage block, after the `ct find camt053 …` line, add:

```sh
ct adrs finance-tools --unnamed                # decision records, their status and the features naming each
ct adrs --status superseded                    # the records whose status starts with a text, case ignored
ct show control-tower/docs/adr/0022-decisions-in-the-index.md   # one record, its supersessions, its features
```

Under `## Behaviour`, after the bullet for `find`, add:

```markdown
- `adrs` lists each repository's decision records with their status and the features naming each, and apart from
  them the repositories whose records the index has not read; `--status` keeps the records whose status starts with
  the text, case ignored, and `--unnamed` those no feature names.
  `scripts/test_ct.py::Decisions::test_adrs_lists_the_records_of_each_repository_with_their_status_and_the_features_naming_them`
  `scripts/test_ct.py::Decisions::test_adrs_keeps_the_records_whose_status_starts_with_a_text_or_that_no_feature_names`
- A record's path names it: its title, status, date, the records it supersedes and is superseded by, and the
  features that name it.
  `scripts/test_ct.py::Decisions::test_a_record_path_names_the_record_with_its_supersessions_and_the_features_naming_it`
- A feature shows the records it names beside its spec, a record the index does not list by its path alone; a feature
  the index has not read for records shows `null` ("not read"), not an empty list ("none").
  `scripts/test_ct.py::Decisions::test_a_feature_shows_its_records_none_as_an_empty_list_and_unread_as_null`
- As text, a record reads as its path, `[status]` and title, a record no feature names is marked so, `repos` counts
  each repository's records and those no feature names, and a feature says when its records were not read.
  `scripts/test_ct.py::Decisions::test_adrs_a_record_and_a_feature_print_their_decisions_as_text_or_json`
```

In `docs/specs/browser.md`, replace the first two Behaviour bullets (with their citation lines) with:

```markdown
- `ct show` answers as `ct.py` does, as JSON, for every kind of reference (a decision record included), every flag,
  and either index version, with decision records or without.
  `scripts/test_browser.py::Views::test_show_answers_as_ct_does_for_every_reference_and_flag_from_either_index_version`
- `repos`, `features`, `gaps` and `find` answer as `ct.py` does.
  `scripts/test_browser.py::Views::test_repos_features_gaps_and_find_answer_as_ct_does`
- `adrs` answers as `ct.py` does, from an index with decision records or without, for every filter.
  `scripts/test_browser.py::Views::test_adrs_answers_as_ct_does_from_an_index_with_decision_records_or_without`
```

- [ ] **Step 9: Run the whole gate**

Run: `uv run --no-project --python 3.14 python scripts/features.py && npx -y -p node@22 -c 'node --version && uv run --no-project --python 3.14 python -m unittest discover -s scripts -v'`
Expected: `OK`; `v22.`; every test `ok`, none skipped.

- [ ] **Step 10: Commit**

```bash
git add scripts/ct.py scripts/test_ct.py browser/ct.js scripts/test_browser.py docs/specs/ct.md docs/specs/browser.md
git commit -F - <<'EOF'
ct: decision records, a record's features, a feature's records; ct.js answers the same (ADR-0022)

`ct adrs [repo] [--status] [--unnamed]`, a record's path as a reference, and a feature's
records in `show`. An absent key reads as not read (null), not as none.

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
EOF
```

---

### Task 4: The browser's pages for decision records (`render.js`, `index.html`)

**Files:**
- Modify: `browser/render.js` (`viewFor`, `metricsLine`, new `adrItem`, `adrList`, `adrsPage` and `adrPage`, `reposPage`, `unitPage`, `page`)
- Modify: `browser/index.html` (the header)
- Modify: `docs/specs/browser.md`
- Test: `scripts/test_browser.py` (a new `Page` test, and the escaping test over `DECIDED`)

**Interfaces:**
- Consumes: `ct.adrsView` and the `adr` kind from `ct.showView` (Task 3); the existing `github(index, repo, path, line)`, `show`, `link`, `featureTable`, `breadcrumbs` and `escape`.
- Produces:
  - The route `#/adrs/<repo>?status=<text>&unnamed=1`.
  - A page for the `adr` kind.
  - A "Decisions" section on a feature's page.
  - A "Decisions" column on the repositories page.
  - The header link `#/adrs`.

- [ ] **Step 1: Write the failing tests**

In `scripts/test_browser.py`, add `import urllib.parse` to the imports. After the function `python`, add:

```python
def at(ref: str) -> str:
    """The hash of `#/show/<ref>`, the reference encoded whole as render.js's href encodes it."""
    return "#/show/" + urllib.parse.quote(ref, safe="")
```

Add to the class `Page`:

```python
    def test_a_decision_links_to_its_file_at_the_indexed_commit_its_supersessions_and_the_features_naming_it(self):
        first, second, parser, web, adrs, unnamed, repos = node(DECIDED, [
            ["page", at(f"jan-ru/demo/{A_FIRST}")], ["page", at(f"jan-ru/demo/{A_SECOND}")],
            ["page", at("jan-ru/demo#parser")], ["page", at("jan-ru/demo#web")], ["page", "#/adrs"],
            ["page", "#/adrs?unnamed=1"], ["page", "#/"]])
        self.assertIn(f'href="https://github.com/jan-ru/demo/blob/0123456789abcdef/{A_FIRST}"', first)
        self.assertIn("Superseded by ADR-0002", first)
        self.assertIn(f'href="{at("jan-ru/demo/" + A_SECOND)}"', first)   # the record that replaced it
        self.assertIn(f'href="{at("jan-ru/demo/" + A_FIRST)}"', second)   # the record it supersedes
        self.assertIn(f'href="{at("jan-ru/demo#parser")}"', second)       # the feature that names it
        self.assertIn("ADR-0002: Parse twice", parser)                    # a feature's records
        self.assertIn(A_GONE, parser)
        self.assertIn("decisions not read", web)
        self.assertIn("no feature", adrs)
        self.assertIn('href="#/show/jan-ru%2Fother"', adrs)                # a repository whose records were not read
        self.assertIn(f'href="https://github.com/jan-ru/demo/blob/0123456789abcdef/{A_WHOLE}"', adrs)
        self.assertNotIn(A_SECOND, unnamed)
        self.assertIn('href="#/adrs/jan-ru%2Fdemo"', repos)
```

In `Page.test_every_text_from_the_index_is_escaped`, replace the body with:

```python
        hostile = json.loads(json.dumps(DECIDED))
        entry = hostile["repos"]["jan-ru/demo"]
        entry["features"][0]["name"] = '<img src=x onerror="alert(1)">'
        entry["specs"][0]["statements"][2]["text"] = "<script>alert(2)</script> `untested`"
        entry["adrs"][1]["title"] = '<img src=x onerror="alert(3)">'
        entry["adrs"][1]["status"] = "<script>alert(4)</script>"
        html = "".join(node(hostile, [["page", "#/show/jan-ru%2Fdemo%2Fpkgs%2Fa"], ["page", "#/features"],
                                      ["page", "#/find/alert"], ["page", "#/gaps"], ["page", "#/adrs"],
                                      ["page", at(f"jan-ru/demo/{A_SECOND}")], ["page", at("jan-ru/demo#parser")]]))
        self.assertNotRegex(html, re.compile(r"<(img|script)", re.IGNORECASE))
        self.assertIn("&#60;script&#62;alert(2)&#60;/script&#62;", html)
        self.assertIn("&#60;script&#62;alert(4)&#60;/script&#62;", html)
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `npx -y -p node@22 -c 'node --version && uv run --no-project --python 3.14 python -m unittest discover -s scripts -p test_browser.py -v'`
Expected: `v22.`. `test_a_decision_links…` fails, because the `adrs` route falls through to the repositories page and the `adr` kind renders as a unit page without supersession links. `test_every_text_from_the_index_is_escaped` fails on the missing `alert(4)` text, since no page shows a record's status yet. No test is skipped.

- [ ] **Step 3: Implement in `browser/render.js`**

In the header comment's `parseRoute` doc, replace `` `#/show/<ref>`, `#/features/<repo>`, `#/gaps/<repo>`, `#/find/<text>`, or the `` with `` `#/show/<ref>`, `#/features/<repo>`, `#/gaps/<repo>`, `#/adrs/<repo>`, `#/find/<text>`, or the ``.

In `viewFor`, replace:

```js
      case "gaps":
        return ct.gapsView(index, arg || null);
```

with:

```js
      case "gaps":
        return ct.gapsView(index, arg || null);
      case "adrs":
        return ct.adrsView(index, arg || null, { status: params.get("status") || null,
          unnamed: params.get("unnamed") === "1" });
```

Replace `metricsLine` with:

```js
  const metricsLine = (m) => !m || !Object.keys(m).length ? "no metrics" :
    `${m.features ?? 0} features (<span class="${m.features_without_spec ? "gap" : ""}">${m.features_without_spec ?? 0}` +
    ` without spec</span>), ${m.statements_citing_tests ?? 0}/${m.statements ?? 0} statements tested, ` +
    `${m.tests_cited ?? 0}/${m.tests ?? 0} tests cited` +
    (m.adrs === undefined ? "" : `, ${escape(m.adrs)} decisions (${escape(m.adrs_unnamed ?? 0)} named by no feature)`);
```

After `testItem`, add:

```js
  /** A decision record: a link to its page, its status, and its file on GitHub at the indexed commit (ADR-0022). */
  const adrItem = (index, repo, a) => `<li>${show(`${repo}/${a.path}`, a.title || a.path)} ` +
    `<span class="line">${escape(a.status || "no status")}</span> ${github(index, repo, a.path)}</li>`;

  /** A feature's records; null when the index has not read them, which is not the same as none. */
  const adrList = (index, repo, records) => records === null || records === undefined
    ? '<p class="none">decisions not read</p>'
    : !records.length ? '<p class="none">(none)</p>'
      : `<ul class="list">${records.map((a) => adrItem(index, repo, a)).join("")}</ul>`;
```

In `reposPage`, replace:

```js
    `<th>Tests cited</th><th></th></tr>${view.repos.map((r) => {
      const m = r.metrics ?? {};
      const state = r.error ? `<td colspan="3" class="gap">error: ${escape(r.error)}</td>` :
        `<td>${m.features ?? 0} <span class="${m.features_without_spec ? "gap" : ""}">(${m.features_without_spec ?? 0}` +
        ` without spec)</span></td><td class="${m.statements_untested ? "gap" : ""}">` +
        `${m.statements_citing_tests ?? 0}/${m.statements ?? 0}</td><td>${m.tests_cited ?? 0}/${m.tests ?? 0}</td>`;
```

with:

```js
    `<th>Tests cited</th><th>Decisions</th><th></th></tr>${view.repos.map((r) => {
      const m = r.metrics ?? {};
      const decisions = m.adrs === undefined ? '<span class="none">not read</span>'
        : link("adrs", r.repo, `${m.adrs} (${m.adrs_unnamed ?? 0} named by no feature)`);
      const state = r.error ? `<td colspan="4" class="gap">error: ${escape(r.error)}</td>` :
        `<td>${m.features ?? 0} <span class="${m.features_without_spec ? "gap" : ""}">(${m.features_without_spec ?? 0}` +
        ` without spec)</span></td><td class="${m.statements_untested ? "gap" : ""}">` +
        `${m.statements_citing_tests ?? 0}/${m.statements ?? 0}</td><td>${m.tests_cited ?? 0}/${m.tests ?? 0}</td>` +
        `<td>${decisions}</td>`;
```

In `unitPage`, replace:

```js
    const specs = view.specs?.length ? `<section><h2>Specs</h2>${view.specs.map((s) => specBlock(index, repo, s)).join("")}` +
      `</section>` : "";
    return `<h1>${escape(kind)} ${title}</h1><ul class="facts">${facts.map((f) => `<li>${f}</li>`).join("")}</ul>` +
      packages + features + specs +
```

with:

```js
    const specs = view.specs?.length ? `<section><h2>Specs</h2>${view.specs.map((s) => specBlock(index, repo, s)).join("")}` +
      `</section>` : "";
    const decisions = kind === "feature" ? `<section><h2>Decisions</h2>${adrList(index, repo, view.adrs)}</section>` : "";
    return `<h1>${escape(kind)} ${title}</h1><ul class="facts">${facts.map((f) => `<li>${f}</li>`).join("")}</ul>` +
      packages + features + decisions + specs +
```

After `gapsPage`, add:

```js
  /** A repository's decision records, or every repository's, with their status and the features naming each. */
  const adrsPage = (index, view, route) => {
    const repo = route.arg;
    const filter = (params, label) => link("adrs", repo, label, params);
    const features = (a) => a.features.length ? a.features.map((f) => show(`${a.repo}#${f}`, f)).join(", ")
      : '<span class="none">no feature</span>';
    return `<h1>Decisions${repo ? ` in ${show(repo, short(repo))}` : ""}</h1>` +
      `<p class="nav">${filter({}, "all")} · ${filter({ unnamed: 1 }, "named by no feature")} (${view.adrs.length})</p>` +
      (!view.adrs.length ? '<p class="none">(none)</p>' :
        `<table><tr><th>Record</th><th>Status</th><th>Date</th><th>Features</th><th></th></tr>${view.adrs.map((a) =>
          `<tr><td>${show(`${a.repo}/${a.path}`, `${short(a.repo)}/${a.path}`)}<br>${escape(a.title)}</td>` +
          `<td>${escape(a.status || "no status")}</td><td>${escape(a.date)}</td><td>${features(a)}</td>` +
          `<td>${github(index, a.repo, a.path)}</td></tr>`).join("")}</table>`) +
      (view.repos_not_read.length ? `<p class="none">not read: ${view.repos_not_read.map((r) => show(r, short(r)))
        .join(", ")}</p>` : "");
  };

  /** One decision record: its status, its file on GitHub, the records it supersedes or that replaced it, its features. */
  const adrPage = (index, view) => {
    const { repo } = view;
    const records = (paths) => paths.map((p) => show(`${repo}/${p}`, p)).join(", ");
    const facts = [escape(view.title || "(no title)"), `status ${escape(view.status || "none")}`,
      `date ${escape(view.date || "none")}`, github(index, repo, view.path)];
    if (view.supersedes.length) facts.push(`supersedes ${records(view.supersedes)}`);
    if (view.superseded_by.length) facts.push(`superseded by ${records(view.superseded_by)}`);
    return `<h1>decision ${breadcrumbs(repo, view.path)}</h1>` +
      `<ul class="facts">${facts.map((f) => `<li>${f}</li>`).join("")}</ul>` +
      `<section><h2>Features naming it</h2>${featureTable(view.features, () => repo)}</section>`;
  };
```

In `page`, replace:

```js
      case "gaps": return gapsPage(index, view, route);
```

with:

```js
      case "gaps": return gapsPage(index, view, route);
      case "adrs": return adrsPage(index, view, route);
      case "adr": return adrPage(index, view);
```

- [ ] **Step 4: Add the header link in `browser/index.html`**

Replace:

```html
  <a href="#/">Repositories</a> <a href="#/features">Features</a> <a href="#/gaps">Gaps</a>
```

with:

```html
  <a href="#/">Repositories</a> <a href="#/features">Features</a> <a href="#/gaps">Gaps</a> <a href="#/adrs">Decisions</a>
```

- [ ] **Step 5: Run the tests to verify they pass**

Run: `npx -y -p node@22 -c 'node --version && uv run --no-project --python 3.14 python -m unittest discover -s scripts -p test_browser.py -v'`
Expected: `v22.`; every `Views` and `Page` test `ok`; no `skipped`.

- [ ] **Step 6: Prove each assertion by mutation**

Apply each mutation in turn, run the command from Step 5, see the named test fail, and restore.

| Mutation | Must fail |
|---|---|
| In `adrItem`, `${github(index, repo, a.path)}` → `""`, and in `adrPage` drop `github(index, repo, view.path)` from `facts` | `Page::test_a_decision_links_to_its_file_at_the_indexed_commit_its_supersessions_and_the_features_naming_it` |
| In `adrPage`, delete the `superseded_by` line | the same |
| In `adrList`, `'decisions not read'` → `'(none)'` | the same |
| In `adrsPage`, drop the `repos_not_read` paragraph | the same |
| In `reposPage`, `link("adrs", r.repo, …)` → `escape(m.adrs)` | the same |
| In `viewFor`, `params.get("unnamed") === "1"` → `false` | the same (`unnamed` shows `A_SECOND`) |
| In `adrsPage`, `${escape(a.title)}` → `${a.title}` | `Page::test_every_text_from_the_index_is_escaped` |
| In `adrsPage`, `${escape(a.status \|\| "no status")}` → `${a.status \|\| "no status"}` | the same |

- [ ] **Step 7: Update the spec `docs/specs/browser.md`**

Replace `- **Decision record:** [ADR-0021](../adr/0021-static-browser.md)` with:

```markdown
- **Decision records:** [ADR-0021](../adr/0021-static-browser.md), [ADR-0022](../adr/0022-decisions-in-the-index.md)
  (decision records)
```

Replace the Goal's first line `Click through what [`ct`](ct.md) answers: repositories, packages, directories, modules, features, specs and tests,` with `Click through what [`ct`](ct.md) answers: repositories, packages, directories, modules, features, specs, tests and decision records,`.

In the Usage table, replace the `#/show/<ref>` row with:

```markdown
| `#/show/<ref>` | a repository, package, directory, module, feature, spec, decision record or test, with its specs, tests, modules and a feature's decisions; `?uncited=1`, `?limit=0` | `ct show <ref> --specs --tests --modules` |
```

and after the `#/gaps/<repo>` row add:

```markdown
| `#/adrs/<repo>` | decision records with their status, date and the features naming each; `?unnamed=1`, `?status=<text>` | `ct adrs` |
```

Under `## Behaviour`, after the bullet that begins `- A reference that matches nothing shows the error`, add:

```markdown
- A decision record links to its file on GitHub at the indexed commit, to the records it supersedes and is
  superseded by, and to the features that name it; a feature lists its records or says they were not read; the
  repositories page counts each repository's records and links to them.
  `scripts/test_browser.py::Page::test_a_decision_links_to_its_file_at_the_indexed_commit_its_supersessions_and_the_features_naming_it`
```

Under `## Out of scope`, replace `- Spec contents beyond the statements: each spec links to its file on GitHub at the indexed commit.` with:

```markdown
- Spec contents beyond the statements, and a decision record's text: each links to its file on GitHub at the indexed
  commit.
```

- [ ] **Step 8: Run the whole gate**

Run: `uv run --no-project --python 3.14 python scripts/features.py && npx -y -p node@22 -c 'node --version && uv run --no-project --python 3.14 python -m unittest discover -s scripts -v'`
Expected: `OK`; `v22.`; every test `ok`, none skipped.

- [ ] **Step 9: Open the page once**

The tests check HTML strings, not a rendered page.
- Serve the directory, in the background: `uv run --no-project --python 3.14 python -m http.server -d browser 8765`.
- Write `DECIDED` to `browser/decided.json`: `uv run --no-project --python 3.14 python -c 'import json,sys; sys.path.insert(0,"scripts"); import test_ct; open("browser/decided.json","w").write(json.dumps(test_ct.DECIDED))'`.
- Open `http://localhost:8765/?index=decided.json#/adrs` and click through to a record, to `jan-ru/demo#parser`, and back.
- Expected: the Decisions link, the table and the record page render; no console errors.
- Then stop the server and delete `browser/decided.json`. Never `git add` it; `git status --short` must not list it.

- [ ] **Step 10: Commit**

```bash
git add browser/render.js browser/index.html scripts/test_browser.py docs/specs/browser.md
git commit -F - <<'EOF'
browser: decision records, a record's page and a feature's decisions (ADR-0022)

`#/adrs/<repo>`, a record linking to its file at the indexed commit, to its supersessions and to
the features naming it; every text escaped.

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
EOF
```

---

### Task 5: control-tower's features name their decision records (`features.toml`)

ADR-0016's adoption started in this repository, and ADR-0022's starts here too.

ADR-0001 (observe centrally, gate locally) is about the whole repository and stays unnamed. It shows the "named by no feature" count working without being a gap.

Each feature names the records its `Component:` line or its `# ADR-…` comment points to:

| Feature | Records | Why |
|---|---|---|
| `metrics-format` | 0003, 0004, 0005, 0009, 0011 | The v1 format, artifacts and packages, `security.scorecard` and how it is measured, and `security.secrets_found` |
| `collector` | 0002, 0007, 0010 | Pull rather than push; it collects the releases and deliveries |
| `advisory-checks` | 0008, 0013, 0014 | Current advisories, recorded "not affected" analyses, GitHub's stated range |
| `sbom-ingestion` | 0008, 0013 | The release's SBOM, and the VEX in it |
| `dependency-graph` | 0015 | |
| `report` | 0006, 0007, 0010, 0011 | The Markdown report, release status, delivery performance, secrets found |
| `self-metrics` | 0003 | It writes `metrics.json` in the v1 format |
| `github-config` | 0012, 0020 | |
| `feature-registry` | 0016, 0022 | |
| `index` | 0017, 0019, 0022 | 0017 is superseded and stays named, so the history reads in order |
| `ct` | 0018, 0022 | |
| `browser` | 0021, 0022 | |

**Files:**
- Modify: `features.toml`
- Test: `scripts/test_features.py` (class `Main`)

**Interfaces:**
- Consumes: `features.load`, `Feature.adrs` and the `adr … is not a file` check (Task 1).
- Produces: nothing new in code. The next index run lists 22 records for `jan-ru/control-tower`, 1 named by no feature.

- [ ] **Step 1: Write the failing test**

In `scripts/test_features.py`, add to the class `Main`:

```python
    def test_control_tower_s_features_name_the_decisions_that_shaped_them(self):
        root = Path(__file__).resolve().parent.parent
        registry, _, errors = features.load((root / features.REGISTRY).read_text(encoding="utf-8"))
        adrs = {f.id: f.adrs for f in registry}
        self.assertEqual(errors, [])
        self.assertIn("docs/adr/0022-decisions-in-the-index.md", adrs["index"])
        self.assertIn("docs/adr/0016-feature-registry.md", adrs["feature-registry"])
        self.assertIn("docs/adr/0021-static-browser.md", adrs["browser"])
```

- [ ] **Step 2: Run it to verify it fails**

Run: `uv run --no-project --python 3.14 python -m unittest discover -s scripts -p test_features.py -k test_control_tower -v`
Expected: FAIL, because `'docs/adr/0022-decisions-in-the-index.md' not found in ()`.

- [ ] **Step 3: Write the registry**

Replace the whole of `features.toml` with:

```toml
# control-tower's features (docs/adr/0016-feature-registry.md). Every tracked file is owned by at least one feature or
# matched by `ignore`; scripts/features.py checks it in validate.yml. A file may belong to several features: collect.py
# serves the collector, the advisory checks and SBOM ingestion. `adrs` names the decision records that shaped each
# feature (docs/adr/0022-decisions-in-the-index.md); a record about the whole repository (ADR-0001) is named by none.

# Not code: documentation, whose links are not checked here.
ignore = ["README.md", "SECURITY.md", "docs/**", ".gitignore"]

[[feature]]
id = "metrics-format"
name = "The metrics format, version 1, and its examples"
adrs = ["docs/adr/0003-metrics-format-v1.md", "docs/adr/0004-artifact-and-packages.md",
        "docs/adr/0005-openssf-scorecard.md", "docs/adr/0009-scorecard-cli-in-the-release-run.md",
        "docs/adr/0011-secret-scanning.md"]
code = ["schema/**", "examples/**", "scripts/validate.sh", ".github/workflows/validate.yml"]

[[feature]]
id = "collector"
name = "The daily collection into the history branch"
spec = "docs/specs/collector.md"
adrs = ["docs/adr/0002-pull-metrics-do-not-push.md", "docs/adr/0007-release-status.md",
        "docs/adr/0010-delivery-performance.md"]
code = ["scripts/collect.py", "scripts/test_collect.py", "scripts/test_collect_io.py", "sources.toml",
        ".github/workflows/collect.yml"]

[[feature]]
id = "advisory-checks"
name = "Each latest release's advisories, looked up in OSV"
spec = "docs/specs/advisory-checks.md"
adrs = ["docs/adr/0008-current-advisories.md", "docs/adr/0013-recorded-not-affected-analyses.md",
        "docs/adr/0014-github-stated-range.md"]
code = ["scripts/collect.py", "scripts/test_collect.py", "scripts/report.py", "scripts/test_report.py"]

[[feature]]
id = "sbom-ingestion"
name = "How each release's SBOM reaches control-tower"
spec = "docs/specs/sbom-ingestion.md"
adrs = ["docs/adr/0008-current-advisories.md", "docs/adr/0013-recorded-not-affected-analyses.md"]
code = ["scripts/collect.py", "scripts/test_collect.py"]

[[feature]]
id = "dependency-graph"
name = "How the repositories depend on each other"
spec = "docs/specs/dependency-graph.md"
adrs = ["docs/adr/0015-dependency-graph.md"]
code = ["scripts/dependencies.py", "scripts/test_dependencies.py", "dependencies.toml", "scripts/report.py"]

[[feature]]
id = "report"
name = "REPORT.md, rendered from what is stored"
adrs = ["docs/adr/0006-markdown-report.md", "docs/adr/0007-release-status.md", "docs/adr/0010-delivery-performance.md",
        "docs/adr/0011-secret-scanning.md"]
code = ["scripts/report.py", "scripts/test_report.py"]

[[feature]]
id = "self-metrics"
name = "control-tower's own metrics.json"
adrs = ["docs/adr/0003-metrics-format-v1.md"]
code = ["scripts/self_metrics.py", "scripts/test_self_metrics.py", "scripts/unittest_json.py",
        ".github/workflows/metrics.yml"]

[[feature]]
id = "github-config"
name = "The repositories' settings and shared files as code"
adrs = ["docs/adr/0012-github-config-as-code.md", "docs/adr/0020-one-ruleset-on-every-default-branch.md"]
code = ["github-config/**", ".github/workflows/github-config.yml"]

[[feature]]
id = "feature-registry"
name = "Every file owned by a feature, every spec statement citing a test"
spec = "docs/specs/feature-registry.md"
adrs = ["docs/adr/0016-feature-registry.md", "docs/adr/0022-decisions-in-the-index.md"]
code = ["features.toml", "scripts/features.py", "scripts/test_features.py"]

[[feature]]
id = "index"
name = "One index of every repository's structure, features, specs, tests and decision records"   # #42
spec = "docs/specs/index.md"
adrs = ["docs/adr/0017-cross-repo-index.md", "docs/adr/0019-index-lists-only-uncited-tests.md",
        "docs/adr/0022-decisions-in-the-index.md"]
code = ["scripts/index.py", "scripts/test_index.py", "scripts/features.py", ".github/workflows/collect.yml"]

[[feature]]
id = "ct"
name = "ct: the index from the command line"   # #42
spec = "docs/specs/ct.md"
adrs = ["docs/adr/0018-ct-cli.md", "docs/adr/0022-decisions-in-the-index.md"]
code = ["scripts/ct.py", "scripts/test_ct.py"]

[[feature]]
id = "browser"
name = "The index in a static page"   # #42
spec = "docs/specs/browser.md"
adrs = ["docs/adr/0021-static-browser.md", "docs/adr/0022-decisions-in-the-index.md"]
code = ["browser/**", "scripts/test_browser.py", "scripts/ct.py"]
```

- [ ] **Step 4: Run the tests and the check to verify they pass**

Run: `uv run --no-project --python 3.14 python scripts/features.py && uv run --no-project --python 3.14 python -m unittest discover -s scripts -p test_features.py -v`
Expected: `features.py` prints `OK`. Every test is `ok`, including `Main::test_the_real_registry_passes`, which fails on any `adrs` path that is not a file, and the new test.

- [ ] **Step 5: Prove the assertions by mutation**

| Mutation | Must fail |
|---|---|
| Delete the `adrs` line of the `index` feature | `Main::test_control_tower_s_features_name_the_decisions_that_shaped_them` |
| Misspell one path, e.g. `docs/adr/0015-dependency-graf.md` | `Main::test_the_real_registry_passes` (and `python3 scripts/features.py` exits 1 with `adr … is not a file`) |

Restore after each mutation.

- [ ] **Step 6: Count what the index will show for this repository**

Run:

```bash
uv run --no-project --python 3.14 python -c 'import sys; sys.path.insert(0, "scripts"); import index, features; from pathlib import Path; root = Path("."); e = index.index_repo(root, features.tracked(root)); print(e["metrics"]["adrs"], e["metrics"]["adrs_by_status"], e["metrics"]["adrs_unnamed"], e["check_errors"])'
```

Expected: `22 {'Accepted': 17, 'Proposed': 4, 'Superseded': 1} 1 []`. The one unnamed record is ADR-0001. If a status count differs, read the record's front matter before changing anything. The counts come from the files, and this step only shows them.

- [ ] **Step 7: Add the statement to the feature-registry spec**

In `docs/specs/feature-registry.md`, after the bullet added in Task 1 (`- A feature may name the decision records…`), add:

```markdown
- control-tower's own features name the decision records that shaped them; ADR-0001, about the whole repository, is
  named by none.
  `scripts/test_features.py::Main::test_control_tower_s_features_name_the_decisions_that_shaped_them`
```

- [ ] **Step 8: Run the whole gate**

Run: `scripts/validate.sh && uv run --no-project --python 3.14 python scripts/features.py && npx -y -p node@22 -c 'node --version && uv run --no-project --python 3.14 python -m unittest discover -s scripts -v'`
Expected: `validate.sh` passes. If it needs `CHECK`, set it as CI does: `CHECK='pipx run check-jsonschema==0.40.0'`. `features.py` prints `OK`; then `v22.` and every test `ok`, none skipped.

- [ ] **Step 9: Commit**

```bash
git add features.toml scripts/test_features.py docs/specs/feature-registry.md
git commit -F - <<'EOF'
features.toml: control-tower's features name their decision records (ADR-0022)

Adoption starts here, as ADR-0016's did. ADR-0001, about the whole repository, stays unnamed.

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
EOF
```

---

## Self-review

**Spec coverage (ADR-0022)**

| Decision | Covered by |
|---|---|
| 1, every record listed without running anything | Task 2: `is_record` for `.md` files under any `docs/adr` but `README.md`. Path, title, status and date come from the front matter, else from the lines above the first `## `. Supersedes and superseded-by come from links. A record that cannot be read is listed with empty fields. |
| 2, `adrs` in `features.toml` | Task 1: `load` and `check`, which fail on a path that is not a file |
| 3, unnamed records are not a gap | Task 2's metrics: `adrs`, `adrs_by_status`, `adrs_unnamed`. `gaps_view` is unchanged on purpose. |
| 4, `ct` and the browser | Task 3: `ct adrs`, the `adr` reference and a feature's `adrs`, ported to `ct.js` and parity-tested. Task 4: the pages, GitHub links at the indexed commit, escaping. |
| 5, version 2 and absence as "not read" | `VERSION` is untouched. Absence is `null` in `adrs_of` and `adrsOf`, and in `repos_not_read`. The tests use `INDEX` and `SMALL`, which have no records, beside `DECIDED`. |
| Use here first | Task 5 |

**Placeholder scan.** No TBD or "similar to". Every code step shows its code.

**Name consistency across tasks**
- Python: `Feature.adrs`, `index.record` / `records` / `is_record` / `status_kind`, `ct.adrs_of` / `named_by` / `adrs_view`.
- JavaScript: `adrsOf`, `namedBy`, `adrsView`, all exported.
- View keys: `adrs`, `repos_not_read`, `features`, and kind `adr` / `adrs`.
- Fixtures: `DECIDED` in `test_index.py` and in `test_ct.py` are separate fixtures, each local to its file. `test_browser.py` imports `test_ct.DECIDED`.

## Decisions this plan makes where ADR-0022 is silent

1. **"By status"** groups by the first word of the status, so `Superseded by ADR-N` counts as `Superseded` and a missing status counts as `""`. Grouping by the text as written would give a bucket per successor.
2. **The "first lines"** that may hold `**Status:**` / `**Date:**` / `**Supersedes:**` are the lines before the first `## ` heading.
3. **A supersession link** is kept only when it resolves to another record of the same repository. a-bos's prose "Supersedes …" bullets give nothing, and so do URLs and missing files. Only `**Supersedes:**` / `**Superseded by:**` are read. control-tower's ADR-0009 writes `**Replaces**`, which is not a supersession by this repository's rules, so it is not read.
4. **An `adrs` path the index does not list** shows as `{"path", "title": null, "status": null}`, not dropped. `features.py` fails it in the repository's own CI.
5. **`ct` shows a repository's records** in a new `adrs` command, filtered by `--status` (a prefix, case ignored) and `--unnamed`, rather than in `show <repo>`, which would grow by about 145 rows for finance-tools.
