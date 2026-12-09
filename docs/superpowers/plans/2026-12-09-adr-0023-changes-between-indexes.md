# ADR-0023: changes between two indexes — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** `ct changes <old index>` and the browser's `#/changes` say what changed between two versions of the index by meaning (features, statements, decision records, metrics), not by text. The repositories page says how much changed since this browser's last visit.

**Architecture:** `ct.py` gains a pure `changes_view(old, new, repo)` that compares two indexes by identity, and the `changes` command around it. `browser/ct.js` ports it function for function, and `scripts/test_browser.py` compares the two as JSON over many index pairs. A new pure script, `browser/history.js`, chooses the earlier version from GitHub's list of the commits that changed `index.json` on `history`. `render.js` draws the comparison. `app.js` alone fetches the list and the earlier index and remembers the version last shown. Nothing is precomputed and the index format does not change.

**Tech Stack:** Python 3.14 standard library only (`unittest`, `json`, `argparse`). Plain JavaScript classic scripts with no build step, run in Node 22 by `scripts/test_browser.py`.

**Spec:** [`docs/adr/0023-changes-between-two-indexes.md`](../../adr/0023-changes-between-two-indexes.md) (Accepted). Background: [ADR-0018](../../adr/0018-ct-cli.md) (`ct`: `--json` on every command, exit codes), [ADR-0021](../../adr/0021-static-browser.md) (the browser: a port of `ct`, tested against it, the index read as it is, the hash is the route with the CLI's flags as parameters, every text escaped), [ADR-0022](../../adr/0022-decisions-in-the-index.md) (an absent key is "not read", not "none").

## Global Constraints

**Runtime and dependencies**
- Python scripts are **standard library only**: no third-party import anywhere in `scripts/`. Python 3.14+.
- Run Python 3.14 locally, never the machine's default `python3`: `uv run --no-project --python 3.14 python …`.

**CI**
- CI runs three commands, and all three must pass after every task:
  - `scripts/validate.sh`
  - `python3 scripts/features.py`
  - `python3 -m unittest discover -s scripts -v`
- Local equivalents, from the repository root `/Users/jrm/Projects/control-tower`:
  - Every test: `npx -y -p node@22 -c 'node --version && uv run --no-project --python 3.14 python -m unittest discover -s scripts -v'`
  - The registry and spec-citation check: `uv run --no-project --python 3.14 python scripts/features.py`
  - The schema check: `scripts/validate.sh`
  - One file or one class: `uv run --no-project --python 3.14 python -m unittest discover -s scripts -p test_ct.py -k Changes -v`

**The browser and Node**
- The browser is plain JavaScript with no build step and no dependencies. `ct.js`, `history.js` and `render.js` are classic scripts that set `globalThis.ct`, `globalThis.ctHistory` and `globalThis.ctRender`. They are **pure**: no DOM, no `fetch`, no `localStorage`. Only `app.js` touches the network, the DOM and storage.
- **Node 22** is the LTS line this repository pins. This machine's default Node is newer, so never run the browser tests with it.
  - Run them as `npx -y -p node@22 -c 'node --version && uv run --no-project --python 3.14 python -m unittest discover -s scripts -p test_browser.py -v'`.
  - The output must show `v22.` and every `Views`, `History` and `Page` test as `ok`. `@unittest.skipUnless(shutil.which("node"))` turns a missing Node into a silent pass, so a `skipped` is a failure of the step.
- Do not start or stop servers. One may already serve `browser/` on port 8000; use it for the manual check in Task 4 only if it answers.
- Do not touch the untracked `browser/local-index.json` or `.superpowers/`.

**Parity and escaping (ADR-0021)**
- `ct.js` gives the same JSON as `ct.py` for the same two indexes. `Views::test_changes_answers_as_ct_does_for_every_pair_of_indexes` is the proof.
- Every text from an index is escaped in HTML: names, statements, paths, titles, statuses, metric names and values, repository names, and commit ids from GitHub's API.

**Style**
- Lines are at most 120 columns. Match the files' existing style. The repository has no formatter. If a tool hook reformats a whole file, restore it with `git checkout -- <file>` and write the change with a script.

**Specs**
- A spec (`docs/specs/*.md`) says what the code does now, in the present tense. Each top-level bullet of `## Behaviour` ends in the test ids that prove it, in backticks, on indented continuation lines: `scripts/test_x.py::Class::test_name`. A behaviour no test can reach (app.js's fetching and storage) ends in `` `untested` ``.
- Each task updates its spec in the same commit as its code. `python3 scripts/features.py` fails a citation that does not resolve.

**Tests**
- Every new assertion is proven by mutation. Make the change the step names, see the named test fail, then restore the code with `git diff` showing nothing but the task's own changes.

**Commits**
- Commit messages end with a blank line and `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`. Write them with a quoted heredoc (`git commit -F - <<'EOF'`), so backticks are not executed.
- The branch is `docs/adr-0023-changes-between-indexes`. Check it with `git branch --show-current` before the first commit. Never commit to `main`. Do not push.

**What "changed" means (ADR-0023 decision 1, and this plan's reading of it)**
- **Identities.** A repository by its name. A feature by its `id`. A statement by its spec's path and its text *without its citations*, as `statement_text` reads it. A decision record by its path.
  - A statement's `text` in the index holds its citations (`` `scripts/test_x.py::T::t` `` or `` `untested` ``). A statement that gains a test therefore changes its raw text. With the raw text as identity, "went from no tests to some" could never be reported; it would always read as one removed and one added.
- **Never a change:** `generated_at`, `checked_at`, a statement's `line`, a feature's other fields, a record's title or date, citing one more test while already tested.
- **"Not read" is not "none" (ADR-0022).** A repository's `features`, `specs`, `adrs` or `metrics` key that is absent on either side is not compared: the section is `null` in the view, and nothing in it is added or removed. A metric key that only one side has is not compared either. An older index without decision records, or a repository that could not be read on one run (`{"checked_at": null, "error": …}`), never reads as everything removed or added.
- **A repository added or removed** is reported as that alone. Its contents are not compared (`null` sections, `{}` metrics).
- **Its commit moving** is reported as `[old, new]` (either may be `null`), and lists the repository. It does not count as a change in `count`.

**The view's JSON shape** (one definition, kept by `ct.py` and `ct.js`):

```json
{"kind": "changes",
 "old": {"generated_at": "…"}, "new": {"generated_at": "…"},
 "count": 16,
 "repos": [
  {"repo": "jan-ru/demo", "status": "changed", "commit": ["0123…", "fedc…"],
   "features": {"added": [{"id", "name", "spec"}], "removed": [...], "spec_gained": [...], "spec_lost": [...]},
   "statements": {"added": [{"spec", "line", "text", "tests"}], "removed": [...], "now_tested": [...],
                  "now_untested": [...]},
   "adrs": {"added": [{"path", "title", "status"}], "removed": [...],
            "status": [{"path", "title", "old", "new"}]},
   "metrics": {"statements": [4, 5]}},
  {"repo": "jan-ru/new", "status": "added", "commit": [null, "aaaa…"],
   "features": null, "statements": null, "adrs": null, "metrics": {}}],
 "metrics": {"features": [4, 5]}}
```

- `repos` lists only the repositories with a change (an added or removed repository, a moved commit, or any item or metric). They come in the new index's order, then the removed ones in the old index's order. Items keep their index's order: the new index's for added and `now_*`, the old index's for removed.
- A feature row is `{"id", "name", "spec"}`: the new side for `added` and `spec_gained`, the old side for `removed` and `spec_lost`, which names the spec it lost.
- A statement row is `{"spec", "line", "text", "tests"}` with the raw `text`. It is the new side's statement, except for a removed one.
- `count` is one per added or removed repository, plus one per item and per changed metric of a changed repository. The index's own `metrics` are not counted, because they sum the repositories'.
- An empty comparison is `{"repos": [], "metrics": {}, "count": 0}`.
- `--repo` keeps one repository, named in either index, and leaves the index's own `metrics` as `{}`.

---

## File structure

| File | Change | Responsibility |
|---|---|---|
| `scripts/ct.py` | modify | `statements_by_identity`, `change_count`, `changes_view` and their private helpers; the text of a `changes` view; the `changes` command; `read_index` and `_report` for an earlier index that cannot be read. |
| `scripts/test_ct.py` | modify | Fixtures `CHANGED`, `ERRORED`, `REORDERED`, `A_NEW`; helpers `changed`, `changes`; class `Changes`. |
| `docs/specs/ct.md` | modify | The ADR-0023 link, usage lines, Behaviour statements for `changes`. |
| `browser/ct.js` | modify | `same`, `statementsByIdentity`, `changeCount`, `changesView` and their private helpers, exported. |
| `browser/history.js` | create | `COMMITS_URL`, `SEARCH_LIMIT`, `indexAt`, `commitUrl`, `versionOf`, `chooseBase`: which earlier version to compare with, from GitHub's commit list. Pure. |
| `browser/render.js` | modify | `changesPage`, `changesNote`, `sinceVisit`; `page` answers `#/changes` with a loading note; `reposPage` holds the `#since-visit` slot. |
| `browser/app.js` | modify | Fetches GitHub's commit list once, the earlier index, fills `#/changes` and the repositories page's line, remembers the version shown. |
| `browser/index.html` | modify | Loads `history.js` between `ct.js` and `render.js`; a "Changes" link in the header. |
| `scripts/test_browser.py` | modify | `HARNESS` loads `history.js` and answers the new calls; `Views` parity over index pairs; class `History`; `Page` tests for the changes page, the route, the visit line and escaping. |
| `docs/specs/browser.md` | modify | The ADR-0023 link, `history.js` in Code, the `#/changes` route, Behaviour statements. |

`features.toml` does not change: `browser/history.js` is already owned by the `browser` feature through `browser/**`.

---

### Task 1: `ct changes` compares two indexes by identity (`ct.py`)

**Files:**
- Modify: `scripts/ct.py` (the module docstring; a new section after `adrs_view`; `text`; new `_changes_text`, `_change_lines`; `parser`; `run`; `main`; new `_report`, `read_index`)
- Modify: `docs/specs/ct.md`
- Test: `scripts/test_ct.py` (fixtures, helpers, a new class `Changes`)

**Interfaces:**
- Consumes: the existing `repo_of(index, name)`, `statement_text(statement)`, `_adr_line(record)`, `load(source, cache)`, `settings`, `NotFound`.
- Produces:
  - `ct.statements_by_identity(entry: Mapping) -> dict[tuple[str, str], dict] | None`. Keys are `(spec path, statement_text)`, values are `{"spec", "line", "text", "tests"}`. It returns `None` when `specs` is absent.
  - `ct.change_count(row: Mapping) -> int`.
  - `ct.changes_view(old: Mapping, new: Mapping, repo: str | None = None) -> dict`, in the shape defined under Global Constraints. It raises `NotFound` for a `repo` named in neither index.
  - `ct.read_index(source: str, cache: Path) -> dict`. It raises `OSError` or `ValueError` (`"not an index: no repos"`).
  - `ct.run(args, index, old=None)`: `old` is the earlier index for `changes`.
  - CLI: `ct changes <old> [--index NEW] [--repo R] [--json] [--refresh]`. Exit 0 with the view; 1 when `--repo` names nothing; 2 when `<old>` cannot be read or is not an index, with `ct: cannot read <old>: <reason>` on stderr, or `{"error", "candidates": []}` with `--json`.
  - `test_ct.py` exports `CHANGED`, `ERRORED`, `REORDERED` and `A_NEW` for `test_browser.py`.

- [ ] **Step 1: Write the fixtures and the failing tests**

In `scripts/test_ct.py`, after the `DECIDED` block (after the line `_DEMO["metrics"] |= {...}`), add:

```python
A_NEW = "docs/adr/0004-parse-thrice.md"

#: DECIDED a run later (ADR-0023), with one of each change `ct changes` reports and some it must not: the statement
#: at line 5 moves to line 6 and cites one more test, a metric only one side has, checked_at, and jan-ru/other
#: unreadable on both runs.
CHANGED = json.loads(json.dumps(DECIDED))
CHANGED["generated_at"] = "2026-12-09T06:30:00Z"
CHANGED["metrics"] = {"features": 5}
_NEXT = CHANGED["repos"]["jan-ru/demo"]
_NEXT |= {"checked_at": "2026-12-09T06:30:00Z", "commit": "fedcba9876543210"}
_NEXT["features"][1]["spec"] = "docs/writer.md"   # writer gains a spec
_NEXT["features"][3]["spec"] = None               # web loses its spec
del _NEXT["features"][2]                          # everything is removed
_NEXT["features"].append(feature("reader", "docs/reader.md", "module", "pkgs/a/src/read.py"))
_NEXT["specs"][0]["statements"] = [
    {"line": 6, "text": f"A line is read. `{T_PARSE}` `{T_CASE}`", "tests": [T_PARSE, T_CASE], "untested": False},
    {"line": 7, "text": "An empty file is refused. `untested`", "tests": [], "untested": True},
    {"line": 9, "text": f"Comments are kept. `{T_FREE}`", "tests": [T_FREE], "untested": False},
    {"line": 11, "text": "Blank lines are skipped. `untested`", "tests": [], "untested": True}]
_NEXT["specs"][1]["statements"] = [
    {"line": 3, "text": f"The app renders twice. `{T_JS}`", "tests": [T_JS], "untested": False}]
_NEXT["adrs"] = [_NEXT["adrs"][1], decision(A_WHOLE, "ADR-0003: One repository", "Accepted", ""),
                 decision(A_NEW, "ADR-0004: Parse thrice", "Proposed", "2026-12-09")]
_NEXT["metrics"] |= {"statements": 5, "adrs_by_status": {"Accepted": 2, "Proposed": 1}, "modules": 4}
del _NEXT["metrics"]["tests_uncited"]
del CHANGED["repos"]["someone/demo"]
CHANGED["repos"]["jan-ru/new"] = {"checked_at": "2026-12-09T06:30:00Z", "branch": "main", "commit": "a" * 16,
                                  "registry": True, "features": [feature("lone", None, "repo", ".")], "specs": [],
                                  "adrs": [], "metrics": {"features": 1}}

#: DECIDED with jan-ru/demo unreadable on this run: none of its keys read, so nothing in it is compared.
ERRORED = json.loads(json.dumps(DECIDED))
ERRORED["repos"]["jan-ru/demo"] = {"checked_at": None, "error": "HTTP 502"}

#: DECIDED with one metric's keys in another order: the same value, so no change.
REORDERED = json.loads(json.dumps(DECIDED))
_STATUSES = REORDERED["repos"]["jan-ru/demo"]["metrics"]["adrs_by_status"]
REORDERED["repos"]["jan-ru/demo"]["metrics"]["adrs_by_status"] = dict(reversed(_STATUSES.items()))
```

After the function `run`, add:

```python
def changes(old: dict, new: dict, *argv: str) -> tuple[int, str, str]:
    """`ct changes <old>` with *old* saved to a file and *new* as the index ct reads."""
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "old.json"
        path.write_text(json.dumps(old), encoding="utf-8")
        return run("changes", str(path), *argv, index=new)


def changed(view: dict, repo: str) -> dict:
    """One repository's row of a changes view."""
    return next(r for r in view["repos"] if r["repo"] == repo)
```

After the class `Decisions`, add:

```python
class Changes(unittest.TestCase):
    def test_nothing_changed_and_what_one_index_did_not_read_is_no_change(self):
        pairs = {"DECIDED > DECIDED": (DECIDED, DECIDED), "INDEX > DECIDED": (INDEX, DECIDED),
                 "SMALL > DECIDED": (SMALL, DECIDED), "DECIDED > INDEX": (DECIDED, INDEX),
                 "DECIDED > REORDERED": (DECIDED, REORDERED)}
        for name, (old, new) in pairs.items():
            with self.subTest(pair=name):
                view = ct.changes_view(old, new)
                self.assertEqual((view["repos"], view["metrics"], view["count"]), ([], {}, 0))
        self.assertEqual(ct.changes_view(DECIDED, DECIDED)["kind"], "changes")

    def test_features_are_added_removed_and_gain_or_lose_their_spec(self):
        self.assertEqual(changed(ct.changes_view(DECIDED, CHANGED), "jan-ru/demo")["features"], {
            "added": [{"id": "reader", "name": "The reader", "spec": "docs/reader.md"}],
            "removed": [{"id": "everything", "name": "The everything", "spec": None}],
            "spec_gained": [{"id": "writer", "name": "The writer", "spec": "docs/writer.md"}],
            "spec_lost": [{"id": "web", "name": "The web", "spec": "docs/web.md"}]})

    def test_a_statement_is_its_spec_and_its_text_without_citations_and_reports_gaining_or_losing_tests(self):
        self.assertEqual(changed(ct.changes_view(DECIDED, CHANGED), "jan-ru/demo")["statements"], {
            "added": [{"spec": "docs/parser.md", "line": 11, "text": "Blank lines are skipped. `untested`",
                       "tests": []},
                      {"spec": "docs/web.md", "line": 3, "text": f"The app renders twice. `{T_JS}`", "tests": [T_JS]}],
            "removed": [{"spec": "docs/web.md", "line": 3, "text": f"The app renders. `{T_JS}`", "tests": [T_JS]}],
            "now_tested": [{"spec": "docs/parser.md", "line": 9, "text": f"Comments are kept. `{T_FREE}`",
                            "tests": [T_FREE]}],
            "now_untested": [{"spec": "docs/parser.md", "line": 7, "text": "An empty file is refused. `untested`",
                              "tests": []}]})
        self.assertEqual(list(ct.statements_by_identity(CHANGED["repos"]["jan-ru/demo"]))[0],
                         ("docs/parser.md", "A line is read."))
        self.assertIsNone(ct.statements_by_identity(ERRORED["repos"]["jan-ru/demo"]))

    def test_decision_records_are_added_removed_and_change_status(self):
        self.assertEqual(changed(ct.changes_view(DECIDED, CHANGED), "jan-ru/demo")["adrs"], {
            "added": [{"path": A_NEW, "title": "ADR-0004: Parse thrice", "status": "Proposed"}],
            "removed": [{"path": A_FIRST, "title": "ADR-0001: Parse first", "status": "Superseded by ADR-0002"}],
            "status": [{"path": A_WHOLE, "title": "ADR-0003: One repository", "old": "", "new": "Accepted"}]})

    def test_repositories_are_added_removed_or_changed_with_their_commit_and_metrics_old_and_new(self):
        view = ct.changes_view(DECIDED, CHANGED)
        self.assertEqual([(r["repo"], r["status"], r["commit"]) for r in view["repos"]], [
            ("jan-ru/demo", "changed", ["0123456789abcdef", "fedcba9876543210"]),
            ("jan-ru/new", "added", [None, "aaaaaaaaaaaaaaaa"]),
            ("someone/demo", "removed", None)])
        self.assertEqual(changed(view, "jan-ru/demo")["metrics"], {
            "statements": [4, 5],
            "adrs_by_status": [{"": 1, "Accepted": 1, "Superseded": 1}, {"Accepted": 2, "Proposed": 1}]})
        self.assertEqual(changed(view, "jan-ru/new"), {
            "repo": "jan-ru/new", "status": "added", "commit": [None, "aaaaaaaaaaaaaaaa"], "features": None,
            "statements": None, "adrs": None, "metrics": {}})
        self.assertEqual((view["old"], view["new"]), ({"generated_at": "2026-12-08T06:30:00Z"},
                                                      {"generated_at": "2026-12-09T06:30:00Z"}))
        self.assertEqual((view["metrics"], view["count"]), ({"features": [4, 5]}, 16))
        self.assertEqual([ct.change_count(r) for r in view["repos"]], [14, 1, 1])

    def test_a_repository_unread_on_one_side_reports_its_commit_and_compares_nothing_inside(self):
        down = ct.changes_view(DECIDED, ERRORED)
        self.assertEqual(down["repos"], [{"repo": "jan-ru/demo", "status": "changed",
                                          "commit": ["0123456789abcdef", None], "features": None,
                                          "statements": None, "adrs": None, "metrics": {}}])
        self.assertEqual(down["count"], 0)
        up = ct.changes_view(ERRORED, DECIDED)
        self.assertEqual([(r["commit"], r["features"], r["adrs"]) for r in up["repos"]],
                         [([None, "0123456789abcdef"], None, None)])

    def test_repo_narrows_to_one_repository_named_in_either_index(self):
        gone = ct.changes_view(DECIDED, CHANGED, "someone/demo")
        self.assertEqual(([r["repo"] for r in gone["repos"]], gone["metrics"], gone["count"]),
                         (["someone/demo"], {}, 1))
        self.assertEqual([r["status"] for r in ct.changes_view(DECIDED, CHANGED, "new")["repos"]], ["added"])
        with self.assertRaises(ct.NotFound) as missing:
            ct.changes_view(DECIDED, CHANGED, "nowhere")
        self.assertEqual(missing.exception.candidates, ["jan-ru/demo", "jan-ru/new", "jan-ru/other", "someone/demo"])

    def test_changes_prints_text_or_json_and_an_earlier_index_that_cannot_be_read_exits_2(self):
        code, out, _ = changes(DECIDED, CHANGED)
        self.assertEqual(code, 0)
        self.assertTrue(out.startswith("changes from 2026-12-08T06:30:00Z to 2026-12-09T06:30:00Z: 16 changes\n"))
        for line in ("jan-ru/demo changed  0123456 -> fedcba9",
                     "  + feature reader  The reader  [docs/reader.md]", "  - feature everything  The everything",
                     "  + spec docs/writer.md of writer", "  - spec docs/web.md of web",
                     "  + statement docs/parser.md:11  Blank lines are skipped.",
                     "  - statement docs/web.md:3  The app renders.",
                     "  ~ now tested docs/parser.md:9  Comments are kept.",
                     "  ~ now untested docs/parser.md:7  An empty file is refused.",
                     f"  + decision {A_NEW}  [Proposed]  ADR-0004: Parse thrice",
                     f"  - decision {A_FIRST}  [Superseded by ADR-0002]  ADR-0001: Parse first",
                     f"  ~ decision {A_WHOLE}  NO STATUS -> Accepted", "  ~ statements: 4 -> 5",
                     '  ~ adrs_by_status: {"": 1, "Accepted": 1, "Superseded": 1} -> {"Accepted": 2, "Proposed": 1}',
                     "jan-ru/new added  none -> aaaaaaa", "someone/demo removed", "index metric features: 4 -> 5"):
            with self.subTest(line=line):
                self.assertIn(line + "\n", out)
        self.assertEqual(changes(DECIDED, DECIDED)[1],
                         "changes from 2026-12-08T06:30:00Z to 2026-12-08T06:30:00Z: 0 changes\n")
        self.assertIn("jan-ru/demo changed  0123456 -> none\n"
                      "  not compared (not read in one of the two): features, statements, decisions\n",
                      changes(DECIDED, ERRORED)[1])
        code, out, _ = changes(DECIDED, CHANGED, "--repo", "new", "--json")
        self.assertEqual((code, [r["repo"] for r in json.loads(out)["repos"]]), (0, ["jan-ru/new"]))
        self.assertEqual(changes(DECIDED, CHANGED, "--repo", "nowhere")[0], 1)
        code, out, err = run("changes", "/nonexistent/old.json")
        self.assertEqual((code, out), (2, ""))
        self.assertIn("ct: cannot read /nonexistent/old.json: ", err)
        code, out, _ = changes({"version": 2}, CHANGED, "--json")
        self.assertEqual(code, 2)
        self.assertTrue(json.loads(out)["error"].endswith(": not an index: no repos"))
        self.assertEqual(json.loads(out)["candidates"], [])
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `uv run --no-project --python 3.14 python -m unittest discover -s scripts -p test_ct.py -k Changes -v`
Expected: every `Changes` test fails or errors, with `AttributeError: module 'ct' has no attribute 'changes_view'` (or `statements_by_identity`). The CLI test fails because argparse exits 2 on `invalid choice: 'changes'`. The tests of the other classes still pass: `-k Changes` runs only this class, so run once more without `-k` and confirm only `Changes` fails.

- [ ] **Step 3: Write the view**

In `scripts/ct.py`, after the function `adrs_view` and before the line `# --- text output ---…`, add:

```python
# --- changes between two indexes (ADR-0023) --------------------------------------------------------------------------


def _feature_brief(feature: Mapping) -> dict:
    return {"id": feature["id"], "name": feature["name"], "spec": feature.get("spec")}


def _record_brief(record: Mapping) -> dict:
    return {"path": record["path"], "title": record.get("title"), "status": record.get("status")}


def _split_changes(old: Mapping, new: Mapping, row: Callable[[Mapping], dict]) -> tuple[list, list, list]:
    """What only *new* has, what only *old* has (each as *row*), and the pairs both have, in their indexes' order."""
    return ([row(v) for k, v in new.items() if k not in old], [row(v) for k, v in old.items() if k not in new],
            [(old[k], v) for k, v in new.items() if k in old])


def statements_by_identity(entry: Mapping) -> dict[tuple[str, str], dict] | None:
    """Each statement as `{"spec", "line", "text", "tests"}` under its identity: its spec and its text without the
    citations, since citing a test changes the text but not the statement (ADR-0023). None when specs were not read."""
    if entry.get("specs") is None:
        return None
    return {(s["path"], statement_text(st)): {"spec": s["path"], "line": st["line"], "text": st["text"],
                                              "tests": st["tests"]}
            for s in entry["specs"] for st in s["statements"]}


def _feature_changes(old: Mapping, new: Mapping) -> dict | None:
    if old.get("features") is None or new.get("features") is None:
        return None
    added, removed, both = _split_changes({f["id"]: f for f in old["features"]},
                                          {f["id"]: f for f in new["features"]}, _feature_brief)
    return {"added": added, "removed": removed,
            "spec_gained": [_feature_brief(n) for o, n in both if n.get("spec") and not o.get("spec")],
            "spec_lost": [_feature_brief(o) for o, n in both if o.get("spec") and not n.get("spec")]}


def _statement_changes(old: Mapping, new: Mapping) -> dict | None:
    before, after = statements_by_identity(old), statements_by_identity(new)
    if before is None or after is None:
        return None
    added, removed, both = _split_changes(before, after, dict)
    return {"added": added, "removed": removed,
            "now_tested": [dict(n) for o, n in both if n["tests"] and not o["tests"]],
            "now_untested": [dict(n) for o, n in both if o["tests"] and not n["tests"]]}


def _adr_changes(old: Mapping, new: Mapping) -> dict | None:
    if old.get("adrs") is None or new.get("adrs") is None:
        return None
    added, removed, both = _split_changes({r["path"]: r for r in old["adrs"]}, {r["path"]: r for r in new["adrs"]},
                                          _record_brief)
    return {"added": added, "removed": removed,
            "status": [{"path": n["path"], "title": n.get("title"), "old": o.get("status"), "new": n.get("status")}
                       for o, n in both if o.get("status") != n.get("status")]}


def _metric_changes(old: Mapping | None, new: Mapping | None) -> dict:
    """Each metric both sides measured whose value changed, as [old, new]; one side's alone is not read on the other."""
    if old is None or new is None:
        return {}
    return {k: [old[k], v] for k, v in new.items() if k in old and old[k] != v}


def _repo_changes(name: str, old: Mapping | None, new: Mapping | None) -> dict:
    """One repository's changes; one added or removed is that alone, its contents not compared."""
    commits = [(old or {}).get("commit"), (new or {}).get("commit")]
    row = {"repo": name, "status": "added" if old is None else "removed" if new is None else "changed",
           "commit": commits if commits[0] != commits[1] else None,
           "features": None, "statements": None, "adrs": None, "metrics": {}}
    if old is not None and new is not None:
        row |= {"features": _feature_changes(old, new), "statements": _statement_changes(old, new),
                "adrs": _adr_changes(old, new), "metrics": _metric_changes(old.get("metrics"), new.get("metrics"))}
    return row


def change_count(row: Mapping) -> int:
    """How many changes a repository's row holds: 1 for one added or removed, else one per item and metric. A moved
    commit alone is not counted: it moves on every run that finds a new commit."""
    if row["status"] != "changed":
        return 1
    parts = [row["features"], row["statements"], row["adrs"]]
    return sum(len(items) for part in parts if part for items in part.values()) + len(row["metrics"])


def changes_view(old: Mapping, new: Mapping, repo: str | None = None) -> dict:
    """What changed from *old* to *new*, by identity (ADR-0023); only the repositories with a change are listed.

    *repo* keeps one repository, named in either index; the index's own metrics are then left out.
    """
    names = ([repo_of({"repos": {**old["repos"], **new["repos"]}}, repo)] if repo
             else [*new["repos"], *(r for r in old["repos"] if r not in new["repos"])])
    rows = [_repo_changes(r, old["repos"].get(r), new["repos"].get(r)) for r in names]
    rows = [r for r in rows if r["commit"] or r["status"] != "changed" or change_count(r)]
    return {"kind": "changes", "old": {"generated_at": old.get("generated_at")},
            "new": {"generated_at": new.get("generated_at")}, "count": sum(change_count(r) for r in rows),
            "repos": rows, "metrics": {} if repo else _metric_changes(old.get("metrics"), new.get("metrics"))}
```

- [ ] **Step 4: Write the text, the command and its errors**

In the function `text`, before the lines `    elif kind == "adr":` / `        lines = _record_text(view)` (not the `elif kind == "adr":` in `show_view`), add:

```python
    elif kind == "changes":
        lines = _changes_text(view)
```

After the function `_list_text`, add:

```python
def _changes_text(view: Mapping) -> list[str]:
    lines = [f"changes from {view['old']['generated_at']} to {view['new']['generated_at']}: {view['count']} changes"]
    for row in view["repos"]:
        moved = row["commit"]
        lines.append(f"{row['repo']} {row['status']}"
                     + (f"  {(moved[0] or 'none')[:7]} -> {(moved[1] or 'none')[:7]}" if moved else ""))
        lines += _change_lines(row)
    return lines + [f"index metric {k}: {json.dumps(o)} -> {json.dumps(n)}" for k, (o, n) in view["metrics"].items()]


def _change_lines(row: Mapping) -> list[str]:
    """A repository's changes, one per line: `+` added, `-` removed, `~` changed."""
    features, statements, adrs = row["features"], row["statements"], row["adrs"]
    lines: list[str] = []
    if features is not None:
        lines += [f"  + feature {f['id']}  {f['name']}  [{f['spec'] or 'NO SPEC'}]" for f in features["added"]]
        lines += [f"  - feature {f['id']}  {f['name']}" for f in features["removed"]]
        lines += [f"  + spec {f['spec']} of {f['id']}" for f in features["spec_gained"]]
        lines += [f"  - spec {f['spec']} of {f['id']}" for f in features["spec_lost"]]
    if statements is not None:
        for mark, key in (("+ statement", "added"), ("- statement", "removed"), ("~ now tested", "now_tested"),
                          ("~ now untested", "now_untested")):
            lines += [f"  {mark} {s['spec']}:{s['line']}  {statement_text(s)}" for s in statements[key]]
    if adrs is not None:
        lines += [f"  + decision {_adr_line(r)}" for r in adrs["added"]]
        lines += [f"  - decision {_adr_line(r)}" for r in adrs["removed"]]
        lines += [f"  ~ decision {r['path']}  {r['old'] or 'NO STATUS'} -> {r['new'] or 'NO STATUS'}"
                  for r in adrs["status"]]
    lines += [f"  ~ {k}: {json.dumps(o)} -> {json.dumps(n)}" for k, (o, n) in row["metrics"].items()]
    unread = [name for name, part in (("features", features), ("statements", statements), ("decisions", adrs))
              if part is None]
    if unread and row["status"] == "changed":
        lines.append(f"  not compared (not read in one of the two): {', '.join(unread)}")
    return lines
```

In `parser`, after the three `adrs` lines and before `return top`, add:

```python
    changes = sub.add_parser("changes", parents=[common], help="what changed since an earlier index, by meaning: "
                             "features, statements, decision records, metrics")
    changes.add_argument("old", help="the earlier index.json, as a path or URL; --index is the later one")
    changes.add_argument("--repo", help="only this repository, named in either index")
```

Replace the whole of `run` and `main` with:

```python
def run(args: argparse.Namespace, index: Mapping, old: Mapping | None = None) -> dict:
    """The view a parsed command asks for; `changes` compares *old* with *index*. Raises NotFound."""
    match args.command:
        case "repos":
            return repos_view(index)
        case "show":
            return show_view(index, resolve(index, args.ref), specs=args.specs, with_tests=args.tests,
                             modules=args.modules, uncited=args.uncited, limit=args.limit)
        case "features":
            return features_view(index, args.repo, without_spec=args.without_spec, with_spec=args.with_spec)
        case "gaps":
            return gaps_view(index, args.repo)
        case "adrs":
            return adrs_view(index, args.repo, status=args.status, unnamed=args.unnamed)
        case "changes":
            return changes_view(old or {"repos": {}}, index, args.repo)
        case _:
            return find_view(index, args.text, args.repo, limit=args.limit)


def read_index(source: str, cache: Path) -> dict:
    """An index named on the command line; raises OSError or ValueError when it cannot be read or is not an index."""
    data = load(source, cache)
    if not isinstance(data, dict) or not isinstance(data.get("repos"), dict):
        raise ValueError("not an index: no repos")
    return data


def _report(as_json: bool, message: str, candidates: Sequence[str] = ()) -> None:
    """An error as JSON on stdout with `--json`, else as one line on stderr."""
    if as_json:
        print(json.dumps({"error": message, "candidates": list(candidates)}, indent=1))
    else:
        print(f"ct: {message}" + (f"; did you mean: {', '.join(candidates)}" if candidates else ""), file=sys.stderr)


def main(argv: Sequence[str] | None = None, environ: Mapping[str, str] | None = None) -> int:
    args = parser().parse_args(argv)
    env = settings(os.environ if environ is None else environ)
    index = load(args.index or env["index"], env["cache"], refresh=args.refresh)
    old = None
    if args.command == "changes":
        try:
            old = read_index(args.old, env["cache"])
        except (OSError, ValueError) as unreadable:  # a missing file, a failed download, not JSON, not an index
            _report(args.json, f"cannot read {args.old}: {unreadable}")
            return 2
    try:
        view = run(args, index, old)
    except NotFound as missing:
        _report(args.json, str(missing), missing.candidates)
        return 1
    print(json.dumps(view, indent=1) if args.json else text(view))
    return 0
```

In the module docstring, after the line `    python3 scripts/ct.py show control-tower/docs/adr/0022-decisions-in-the-index.md   # one record`, add:

```
    python3 scripts/ct.py changes yesterday.json                   # what changed since a saved index, by meaning
```

and replace the line `Read-only, standard library only, Python 3.13+. Exit codes: 0 found, 1 nothing matches the reference, 2 usage.` with:

```
Read-only, standard library only, Python 3.14+. Exit codes: 0 found, 1 nothing matches the reference, 2 usage (an
earlier index for `changes` that cannot be read included).
```

- [ ] **Step 5: Run the tests to verify they pass**

Run: `uv run --no-project --python 3.14 python -m unittest discover -s scripts -p test_ct.py -v`
Expected: every test `ok`, the eight `Changes` tests included.

- [ ] **Step 6: Prove each assertion by mutation**

Apply each mutation in turn, run the command from Step 5, see the named test fail, and restore.

| Mutation | Must fail |
|---|---|
| In `statements_by_identity`, the key `(s["path"], statement_text(st))` → `(s["path"], st["text"])` | `Changes::test_a_statement_is_its_spec_and_its_text_without_citations_and_reports_gaining_or_losing_tests` |
| In `_statement_changes`, `now_untested`'s condition `o["tests"] and not n["tests"]` → `n["tests"] and not o["tests"]` | the same |
| In `_adr_changes`, delete the `if old.get("adrs") is None or new.get("adrs") is None: return None` lines | `Changes::test_nothing_changed_and_what_one_index_did_not_read_is_no_change` (INDEX → DECIDED) |
| In `_metric_changes`, `old[k] != v` → `json.dumps(old[k]) != json.dumps(v)` | the same (DECIDED → REORDERED) |
| In `_metric_changes`, `if k in old and old[k] != v` → `if old.get(k) != v` | `Changes::test_repositories_are_added_removed_or_changed_with_their_commit_and_metrics_old_and_new` (reports `modules`) |
| In `_feature_changes`, `spec_lost`'s `_feature_brief(o)` → `_feature_brief(n)` | `Changes::test_features_are_added_removed_and_gain_or_lose_their_spec` |
| In `_adr_changes`, compare `o.get("title") != n.get("title")` instead of the status | `Changes::test_decision_records_are_added_removed_and_change_status` |
| In `changes_view`, drop `*(r for r in old["repos"] if r not in new["repos"])` | `Changes::test_repositories_are_added_removed_or_changed_with_their_commit_and_metrics_old_and_new` |
| In `change_count`, add `+ (1 if row["commit"] else 0)` to the last line | the same (count 16) |
| In `changes_view`'s filter, drop `r["commit"] or` | `Changes::test_a_repository_unread_on_one_side_reports_its_commit_and_compares_nothing_inside` |
| In `changes_view`, `repo_of({"repos": {**old["repos"], **new["repos"]}}, repo)` → `repo_of(new, repo)` | `Changes::test_repo_narrows_to_one_repository_named_in_either_index` |
| In `main`, delete the `try`/`except (OSError, ValueError)` around `read_index` (keep `old = read_index(...)`) | `Changes::test_changes_prints_text_or_json_and_an_earlier_index_that_cannot_be_read_exits_2` |
| In `read_index`, delete the `isinstance` check | the same |
| In `_change_lines`, `"~ now tested"` → `"+ now tested"` | the same |

- [ ] **Step 7: Update the spec**

In `docs/specs/ct.md`, replace the two lines

```markdown
- **Decision records:** [ADR-0018](../adr/0018-ct-cli.md), [ADR-0022](../adr/0022-decisions-in-the-index.md)
  (decision records)
```

with

```markdown
- **Decision records:** [ADR-0018](../adr/0018-ct-cli.md), [ADR-0022](../adr/0022-decisions-in-the-index.md)
  (decision records), [ADR-0023](../adr/0023-changes-between-two-indexes.md) (changes between two indexes)
```

In the Usage block, after the line `ct show control-tower/docs/adr/0022-decisions-in-the-index.md   # one record, its supersessions, its features`, add:

```sh
ct changes yesterday.json                      # what changed since a saved index, by meaning, not by text
ct changes yesterday.json --repo cap-tools     # in one repository; --index names the later index
```

Under `## Behaviour`, after the bullet that begins `- As text, a record reads as its path` (and its citation line), add:

```markdown
- `changes <old index>` compares a saved index (a path or URL) with the one `ct` reads, by identity: a repository by
  its name, a feature by its id, a statement by its spec and its text without its citations, a decision record by its
  path. `generated_at`, `checked_at` and a statement's line are not changes, and two indexes alike list no repository.
  What one of the two has not read (an older index without decision records, a repository that could not be read)
  is not compared, so it never shows as removed or added; a metric only one of them has is not compared either.
  `scripts/test_ct.py::Changes::test_nothing_changed_and_what_one_index_did_not_read_is_no_change`
  `scripts/test_ct.py::Changes::test_a_repository_unread_on_one_side_reports_its_commit_and_compares_nothing_inside`
- Per repository, `changes` lists the features added or removed and those that gained or lost their spec.
  `scripts/test_ct.py::Changes::test_features_are_added_removed_and_gain_or_lose_their_spec`
- It lists the statements added or removed and those whose cited tests went from none to some or back; citing one
  more test is no change, and a reworded statement is one removed and one added.
  `scripts/test_ct.py::Changes::test_a_statement_is_its_spec_and_its_text_without_citations_and_reports_gaining_or_losing_tests`
- It lists the decision records added or removed and those whose status changed.
  `scripts/test_ct.py::Changes::test_decision_records_are_added_removed_and_change_status`
- A repository added or removed is reported as that, its contents not compared; a changed one with its commit moved
  and each metric both indexes have that changed, old and new; then the index's own metrics. The count is one per
  repository added or removed and per item and metric changed; a moved commit alone does not count.
  `scripts/test_ct.py::Changes::test_repositories_are_added_removed_or_changed_with_their_commit_and_metrics_old_and_new`
- `--repo` keeps one repository, named in either index; a name in neither exits 1 with near matches.
  `scripts/test_ct.py::Changes::test_repo_narrows_to_one_repository_named_in_either_index`
- `changes` prints text, one line per change (`+` added, `-` removed, `~` changed), or the view with `--json`; an
  earlier index that cannot be read or is not an index exits 2 with the reason.
  `scripts/test_ct.py::Changes::test_changes_prints_text_or_json_and_an_earlier_index_that_cannot_be_read_exits_2`
```

- [ ] **Step 8: Run the whole gate**

Run: `uv run --no-project --python 3.14 python scripts/features.py && scripts/validate.sh && npx -y -p node@22 -c 'node --version && uv run --no-project --python 3.14 python -m unittest discover -s scripts -v'`
Expected: `features.py` passes; `validate.sh` passes; `v22.`; every test `ok`; nothing skipped but `test_collect.RealSchema`, which needs `CHECK_REAL=1`. `test_browser.py` is unchanged and still passes: no browser code depends on `changes` yet.

- [ ] **Step 9: Commit**

```bash
git branch --show-current   # docs/adr-0023-changes-between-indexes
git add scripts/ct.py scripts/test_ct.py docs/specs/ct.md
git commit -F - <<'EOF'
ct changes: what changed between two indexes, by identity (ADR-0023)

`ct changes <old> [--index] [--repo] [--json]`: features added, removed, gaining or
losing a spec; statements added, removed, now tested or untested (a statement is its
spec and its text without citations); decision records added, removed, changing
status; each metric both sides have that changed. What one side has not read is not
compared. An earlier index that cannot be read exits 2.

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
EOF
```

---

### Task 2: `ct.js` answers `changes` as `ct.py` does (`browser/ct.js`)

**Files:**
- Modify: `browser/ct.js` (a new section before `statementText`; the `globalThis.ct` export)
- Modify: `docs/specs/browser.md` (the Decision records line and the Views bullets)
- Test: `scripts/test_browser.py` (the import from `test_ct`, `HARNESS`, a new `Views` test)

**Interfaces:**
- Consumes: Task 1's view shape and fixtures `CHANGED`, `ERRORED`, `REORDERED`. The existing `repoOf` and `statementText`.
- Produces:
  - `ct.same(a, b) -> boolean`: Python's `==` over JSON values, objects compared whatever their keys' order.
  - `ct.statementsByIdentity(entry) -> Map<string, {spec, line, text, tests}> | null`. Its key is `JSON.stringify([spec, statementText(st)])`.
  - `ct.changeCount(row) -> number`.
  - `ct.changesView(older, newer, repo = null) -> object`, with the same JSON as `ct.changes_view(old, new, repo)`. The parameters are not named `old` and `new`, because `new` is a reserved word.
  - `HARNESS` answers `["changes", older, newer, repo]`.

- [ ] **Step 1: Write the failing parity test**

In `scripts/test_browser.py`, replace the import line

```python
from test_ct import A_FIRST, A_GONE, A_SECOND, A_WHOLE, DECIDED, INDEX, SMALL, T_CASE, T_FREE, T_PARSE
```

with

```python
from test_ct import (A_FIRST, A_GONE, A_SECOND, A_WHOLE, CHANGED, DECIDED, ERRORED, INDEX, REORDERED, SMALL, T_CASE,
                     T_FREE, T_PARSE)
```

In `HARNESS`, after the line `      case "adrs": return ct.adrsView(index, args[0], args[1]);`, add:

```js
      case "changes": return ct.changesView(args[0], args[1], args[2]);
```

Add to the class `Views`:

```python
    def test_changes_answers_as_ct_does_for_every_pair_of_indexes(self):
        pairs = [(INDEX, DECIDED), (SMALL, DECIDED), (DECIDED, DECIDED), (DECIDED, INDEX), (DECIDED, REORDERED),
                 (DECIDED, CHANGED), (CHANGED, DECIDED), (INDEX, CHANGED), (DECIDED, ERRORED), (ERRORED, DECIDED)]
        calls = [(["changes", old, new, repo], lambda o=old, n=new, r=repo: ct.changes_view(o, n, r))
                 for old, new in pairs
                 for repo in (None, "jan-ru/demo", "someone/demo", "new", "demo", "nowhere")]
        self.assert_same(INDEX, calls)
```

- [ ] **Step 2: Run it to verify it fails**

Run: `npx -y -p node@22 -c 'node --version && uv run --no-project --python 3.14 python -m unittest discover -s scripts -p test_browser.py -k test_changes -v'`
Expected: `v22.`; FAIL with `AssertionError: node failed: … TypeError: ct.changesView is not a function`.

- [ ] **Step 3: Port the view**

In `browser/ct.js`, before the comment `/** A statement without the citations at its end, for a person to read. */`, add:

```js
  // --- changes between two indexes (ADR-0023) ------------------------------------------------------------------------

  /** Whether a key is absent from an entry: "not read", not "none" (ADR-0022). */
  const unread = (value) => value === undefined || value === null;

  /** Python's == over JSON values: objects are equal by their keys and values, whatever the keys' order. */
  const same = (a, b) => {
    if (a === b) return true;
    if (typeof a !== "object" || typeof b !== "object" || a === null || b === null) return false;
    if (Array.isArray(a) !== Array.isArray(b)) return false;
    const keys = Object.keys(a);
    return keys.length === Object.keys(b).length && keys.every((k) => Object.hasOwn(b, k) && same(a[k], b[k]));
  };

  const featureBrief = (f) => ({ id: f.id, name: f.name, spec: f.spec ?? null });
  const recordBrief = (r) => ({ path: r.path, title: r.title ?? null, status: r.status ?? null });
  const byKey = (rows, key) => new Map(rows.map((r) => [key(r), r]));

  /** What only `after` has, what only `before` has (each as `row`), and the pairs both have, in the indexes' order. */
  const splitChanges = (before, after, row) => [
    [...after].filter(([k]) => !before.has(k)).map(([, v]) => row(v)),
    [...before].filter(([k]) => !after.has(k)).map(([, v]) => row(v)),
    [...after].filter(([k]) => before.has(k)).map(([k, v]) => [before.get(k), v]),
  ];

  /**
   * Each statement as `{spec, line, text, tests}` under its identity: its spec and its text without the citations,
   * since citing a test changes the text but not the statement (ADR-0023). null when specs were not read.
   */
  const statementsByIdentity = (entry) => unread(entry.specs) ? null : new Map(entry.specs.flatMap((s) =>
    s.statements.map((st) => [JSON.stringify([s.path, statementText(st)]),
      { spec: s.path, line: st.line, text: st.text, tests: st.tests }])));

  const featureChanges = (before, after) => {
    if (unread(before.features) || unread(after.features)) return null;
    const [added, removed, both] = splitChanges(byKey(before.features, (f) => f.id),
      byKey(after.features, (f) => f.id), featureBrief);
    return { added, removed,
      spec_gained: both.filter(([o, n]) => n.spec && !o.spec).map(([, n]) => featureBrief(n)),
      spec_lost: both.filter(([o, n]) => o.spec && !n.spec).map(([o]) => featureBrief(o)) };
  };

  const statementChanges = (before, after) => {
    const old = statementsByIdentity(before);
    const now = statementsByIdentity(after);
    if (!old || !now) return null;
    const [added, removed, both] = splitChanges(old, now, (s) => ({ ...s }));
    return { added, removed,
      now_tested: both.filter(([o, n]) => n.tests.length && !o.tests.length).map(([, n]) => ({ ...n })),
      now_untested: both.filter(([o, n]) => o.tests.length && !n.tests.length).map(([, n]) => ({ ...n })) };
  };

  const adrChanges = (before, after) => {
    if (unread(before.adrs) || unread(after.adrs)) return null;
    const [added, removed, both] = splitChanges(byKey(before.adrs, (r) => r.path), byKey(after.adrs, (r) => r.path),
      recordBrief);
    return { added, removed, status: both.filter(([o, n]) => (o.status ?? null) !== (n.status ?? null))
      .map(([o, n]) => ({ path: n.path, title: n.title ?? null, old: o.status ?? null, new: n.status ?? null })) };
  };

  /** Each metric both sides measured whose value changed, as [old, new]; one side's alone is not read on the other. */
  const metricChanges = (before, after) => (unread(before) || unread(after) ? {} : Object.fromEntries(
    Object.entries(after).filter(([k, v]) => Object.hasOwn(before, k) && !same(before[k], v))
      .map(([k, v]) => [k, [before[k], v]])));

  /** One repository's changes; one added or removed is that alone, its contents not compared. */
  const repoChanges = (name, before, after) => {
    const commits = [before?.commit ?? null, after?.commit ?? null];
    const row = { repo: name, status: before === null ? "added" : after === null ? "removed" : "changed",
      commit: commits[0] !== commits[1] ? commits : null, features: null, statements: null, adrs: null, metrics: {} };
    if (before === null || after === null) return row;
    return { ...row, features: featureChanges(before, after), statements: statementChanges(before, after),
      adrs: adrChanges(before, after), metrics: metricChanges(before.metrics, after.metrics) };
  };

  /** How many changes a repository's row holds: 1 for one added or removed, else one per item and metric. */
  const changeCount = (row) => (row.status !== "changed" ? 1
    : [row.features, row.statements, row.adrs].filter(Boolean).flatMap((part) => Object.values(part))
      .reduce((n, items) => n + items.length, 0) + Object.keys(row.metrics).length);

  /**
   * What changed from `older` to `newer`, by identity (ADR-0023); only the repositories with a change are listed.
   * `repo` keeps one repository, named in either index; the index's own metrics are then left out.
   */
  const changesView = (older, newer, repo = null) => {
    const names = repo ? [repoOf({ repos: { ...older.repos, ...newer.repos } }, repo)]
      : [...Object.keys(newer.repos), ...Object.keys(older.repos).filter((r) => !Object.hasOwn(newer.repos, r))];
    const entry = (index, r) => (Object.hasOwn(index.repos, r) ? index.repos[r] : null);
    const rows = names.map((r) => repoChanges(r, entry(older, r), entry(newer, r)))
      .filter((r) => r.commit || r.status !== "changed" || changeCount(r));
    return { kind: "changes", old: { generated_at: older.generated_at ?? null },
      new: { generated_at: newer.generated_at ?? null }, count: rows.reduce((n, r) => n + changeCount(r), 0),
      repos: rows, metrics: repo ? {} : metricChanges(older.metrics, newer.metrics) };
  };

```

Replace the export at the end of the file with:

```js
  globalThis.ct = {
    DEFAULT_LIMIT, INDEX_URL, NotFound, within, normalize, tests, homePath, featuresIn, specsOf, adrsOf, namedBy, page,
    repoOf, split, resolve, reposView, showView, featuresView, gapsView, findView, adrsView, statementText,
    same, statementsByIdentity, changeCount, changesView,
  };
```

- [ ] **Step 4: Run the tests to verify they pass**

Run: `npx -y -p node@22 -c 'node --version && uv run --no-project --python 3.14 python -m unittest discover -s scripts -p "test_[cb]*.py" -v'`
Expected: `v22.`; every test `ok`, `Views::test_changes_answers_as_ct_does_for_every_pair_of_indexes` included; nothing skipped but `test_collect.RealSchema`, which needs `CHECK_REAL=1`.

- [ ] **Step 5: Prove each assertion by mutation**

Apply each mutation in turn, run the command from Step 4, see the named test fail, and restore.

| Mutation | Must fail |
|---|---|
| In `metricChanges`, `!same(before[k], v)` → `JSON.stringify(before[k]) !== JSON.stringify(v)` | `test_browser.py::Views::test_changes_answers_as_ct_does_for_every_pair_of_indexes` (DECIDED → REORDERED) |
| In `statementsByIdentity`, `statementText(st)` → `st.text` | the same |
| In `statementChanges`, `n.tests.length && !o.tests.length` → `n.tests && !o.tests` | the same |
| In `adrChanges`, delete the `if (unread(before.adrs) …) return null;` line | the same (INDEX → DECIDED: `node failed`) |
| In `changesView`, drop `...Object.keys(older.repos).filter(…)` | the same |
| In `changeCount`, `: [row.features, …]` → `: (row.commit ? 1 : 0) + [row.features, …]` | the same |
| In `changesView`, `repoOf({ repos: { ...older.repos, ...newer.repos } }, repo)` → `repoOf(newer, repo)` | the same (`someone/demo`) |
| In `featureChanges`, `spec_lost`'s `featureBrief(o)` → `featureBrief(n)` (with `([o, n])`) | the same |

- [ ] **Step 6: Update the spec**

In `docs/specs/browser.md`, replace the two lines

```markdown
- **Decision records:** [ADR-0021](../adr/0021-static-browser.md), [ADR-0022](../adr/0022-decisions-in-the-index.md)
  (decision records)
```

with

```markdown
- **Decision records:** [ADR-0021](../adr/0021-static-browser.md), [ADR-0022](../adr/0022-decisions-in-the-index.md)
  (decision records), [ADR-0023](../adr/0023-changes-between-two-indexes.md) (changes between two indexes)
```

Under `## Behaviour`, after the bullet that begins `` - `adrs` answers as `ct.py` does`` (and its citation line), add:

```markdown
- `changes` answers as `ct.py` does for every pair of indexes: alike, one with decision records and one without, a
  repository added, removed or unreadable on one side, a metric with its keys in another order, and for `--repo`.
  `scripts/test_browser.py::Views::test_changes_answers_as_ct_does_for_every_pair_of_indexes`
```

- [ ] **Step 7: Run the whole gate**

Run: `uv run --no-project --python 3.14 python scripts/features.py && scripts/validate.sh && npx -y -p node@22 -c 'node --version && uv run --no-project --python 3.14 python -m unittest discover -s scripts -v'`
Expected: all pass; `v22.`; nothing skipped but `test_collect.RealSchema`, which needs `CHECK_REAL=1`.

- [ ] **Step 8: Commit**

```bash
git add browser/ct.js scripts/test_browser.py docs/specs/browser.md
git commit -F - <<'EOF'
ct.js: changesView answers as ct changes does (ADR-0023)

A port of changes_view, compared with ct.py as JSON over ten pairs of indexes and
every kind of --repo. Metrics compare by value whatever the order of their keys.

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
EOF
```

---

### Task 3: Which earlier version to compare with (`browser/history.js`)

`ct.js` holds ports of `ct.py`'s functions and nothing else (its header, ADR-0021 point 2). `ct.py` has no notion of the `history` branch's versions, so this choice goes in its own pure script. `render.js` holds HTML, and `app.js` cannot be tested under Node.

**Files:**
- Create: `browser/history.js`
- Modify: `browser/index.html` (load it between `ct.js` and `render.js`)
- Modify: `docs/specs/browser.md` (Code line, Behaviour)
- Test: `scripts/test_browser.py` (`HARNESS` loads `history.js` and answers `chooseBase`, `versionOf`, `urls`; new fixtures `COMMITS`, `SHOWN`; a new class `History`)

**Interfaces:**
- Consumes: nothing from earlier tasks.
- Produces `globalThis.ctHistory` with:
  - `COMMITS_URL`: `https://api.github.com/repos/jan-ru/control-tower/commits?sha=history&path=index.json&per_page=100`.
  - `PER_PAGE = 100` and `SEARCH_LIMIT = 3`.
  - `indexAt(sha) -> string`: `https://raw.githubusercontent.com/jan-ru/control-tower/<sha>/index.json`.
  - `commitUrl(sha) -> string`: `https://github.com/jan-ru/control-tower/commit/<sha>`.
  - `versionOf(commits, generatedAt) -> {sha, date} | null`: the oldest commit dated at or after `generatedAt`. It returns `null` when no commit is, or when that commit is the last of a full page, which may not reach back far enough.
  - `chooseBase(commits | null, {since = null, lastSeen = null, generatedAt = null, fromHistory = true}) -> {reason: "since" | "last-seen", sha, date} | {reason: "search", candidates: [{sha, date}]} | {error}`. `commits` is GitHub's list (`[{sha, commit: {committer: {date}}}]`, newest first), or `null` when the API did not answer.

The rule for each case:
1. A `since` that is neither a date `YYYY-MM-DD` nor 4 to 40 hex digits is an error.
2. Without `since`, an index not from the `history` branch has no earlier version: error.
3. With no list (the API failed or hit its limit), only a full 40-digit commit in `since` can be used, with `date: null`. Anything else is an error that names the limit and `?since=`.
4. A `since` date takes the newest version committed on or before that day (UTC; the day itself counts). A `since` commit takes the version whose sha starts with it, case ignored.
5. Else, when the version last shown (`lastSeen`, a `generated_at`) is not the one shown and maps to a version, that version.
6. Else the newest `SEARCH_LIMIT` versions committed before `generatedAt`, for `app.js` to try in turn until one differs; none is an error.

- [ ] **Step 1: Write the failing tests**

In `scripts/test_browser.py`, in `HARNESS`, replace the two lines

```js
for (const name of ["ct.js", "render.js"]) require(path.join(process.argv[1], name));
const { ct, ctRender } = globalThis;
```

with

```js
for (const name of ["ct.js", "history.js", "render.js"]) require(path.join(process.argv[1], name));
const { ct, ctHistory, ctRender } = globalThis;
```

and after the line `      case "changes": return ct.changesView(args[0], args[1], args[2]);`, add:

```js
      case "chooseBase": return ctHistory.chooseBase(args[0], args[1]);
      case "versionOf": return ctHistory.versionOf(args[0], args[1]);
      case "urls": return { commits: ctHistory.COMMITS_URL, index: ctHistory.indexAt(args[0]),
        commit: ctHistory.commitUrl(args[0]) };
```

After the function `python`, add:

```python
def commit(sha: str, date: str) -> dict:
    """One entry of GitHub's list of commits, as much of it as the browser reads."""
    return {"sha": sha, "commit": {"committer": {"date": date}}}


SHA_C, SHA_B, SHA_A, SHA_9, SHA_8 = "c" * 40, "b" * 40, "a" * 40, "9" * 40, "8" * 40
#: The commits that changed index.json on `history`, newest first, as GitHub's API lists them.
COMMITS = [commit(SHA_C, "2026-12-09T09:50:30Z"), commit(SHA_B, "2026-12-09T06:52:00Z"),
           commit(SHA_A, "2026-12-08T06:31:00Z"), commit(SHA_9, "2026-12-07T06:31:00Z"),
           commit(SHA_8, "2026-12-06T06:31:00Z")]
#: The generated_at of the index commit c holds: a run generates the index, then commits it.
SHOWN = "2026-12-09T09:50:05Z"


def version(sha: str) -> dict:
    """A version as history.js gives it: its commit and the date of that commit."""
    return {"sha": sha, "date": next(c["commit"]["committer"]["date"] for c in COMMITS if c["sha"] == sha)}
```

After the class `Views`, add:

```python
@unittest.skipUnless(shutil.which("node"), "the browser's tests run its JavaScript in Node")
class History(unittest.TestCase):
    def test_since_takes_a_commit_or_the_last_version_on_or_before_a_date(self):
        got = node(INDEX, [["chooseBase", COMMITS, {"since": since, "generatedAt": SHOWN}]
                           for since in ("BBBB", "2026-12-08", "2026-12-09", "2026-12-05", "1234", "last week")])
        self.assertEqual(got[0], {"reason": "since", **version(SHA_B)})   # a commit by its first digits, any case
        self.assertEqual(got[1], {"reason": "since", **version(SHA_A)})   # the day itself counts
        self.assertEqual(got[2]["sha"], SHA_C)
        self.assertEqual(got[3], {"error": "No version of the index on or before 2026-12-05."})
        self.assertEqual(got[4], {"error": "No version of the index at commit 1234."})
        self.assertEqual(got[5], {"error": '?since= takes a commit or a date (YYYY-MM-DD), not "last week".'})

    def test_without_since_the_version_last_shown_else_up_to_three_earlier_ones_newest_first(self):
        got = node(INDEX, [["chooseBase", COMMITS, {"lastSeen": "2026-12-08T06:30:00Z", "generatedAt": SHOWN}],
                           ["chooseBase", COMMITS, {"lastSeen": SHOWN, "generatedAt": SHOWN}],
                           ["chooseBase", COMMITS, {"generatedAt": SHOWN}],
                           ["chooseBase", COMMITS, {"generatedAt": "2026-12-07T06:30:00Z"}],
                           ["chooseBase", COMMITS, {"generatedAt": "2026-12-06T06:30:00Z"}]])
        self.assertEqual(got[0], {"reason": "last-seen", **version(SHA_A)})
        three = {"reason": "search", "candidates": [version(SHA_B), version(SHA_A), version(SHA_9)]}
        self.assertEqual(got[1], three)   # the version last shown is this one: look back instead
        self.assertEqual(got[2], three)
        self.assertEqual(got[3], {"reason": "search", "candidates": [version(SHA_8)]})
        self.assertEqual(got[4], {"error": "There is no earlier version of the index to compare with."})

    def test_an_index_is_the_oldest_version_committed_at_or_after_it_was_generated(self):
        full = [commit(f"{n:040x}", f"2026-11-01T{n // 60:02d}:{n % 60:02d}:00Z") for n in range(99, -1, -1)]
        got = node(INDEX, [["versionOf", COMMITS, SHOWN], ["versionOf", COMMITS, "2026-12-09T06:51:05Z"],
                           ["versionOf", COMMITS, "2026-12-10T00:00:00Z"],
                           ["versionOf", full, "2026-10-31T00:00:00Z"],
                           ["versionOf", full[:99], "2026-10-31T00:00:00Z"]])
        self.assertEqual(got[0], version(SHA_C))
        self.assertEqual(got[1], version(SHA_B))
        self.assertIsNone(got[2])                         # generated after every version listed
        self.assertIsNone(got[3])                         # a full page may not reach back far enough
        self.assertEqual(got[4]["sha"], f"{1:040x}")      # a shorter list is all there is

    def test_without_github_s_list_or_the_history_branch_only_since_can_name_the_earlier_version(self):
        got = node(INDEX, [["chooseBase", None, {"generatedAt": SHOWN}],
                           ["chooseBase", None, {"since": SHA_B.upper(), "generatedAt": SHOWN}],
                           ["chooseBase", None, {"since": "bbbb", "generatedAt": SHOWN}],
                           ["chooseBase", COMMITS, {"generatedAt": SHOWN, "fromHistory": False}],
                           ["chooseBase", COMMITS, {"since": "2026-12-08", "fromHistory": False}],
                           ["urls", SHA_B]])
        self.assertIn("60 requests an hour", got[0]["error"])
        self.assertIn("#/changes?since=", got[0]["error"])
        self.assertEqual(got[1], {"reason": "since", "sha": SHA_B, "date": None})
        self.assertIn("60 requests an hour", got[2]["error"])
        self.assertIn("not read from the history branch", got[3]["error"])
        self.assertEqual(got[4], {"reason": "since", **version(SHA_A)})
        self.assertEqual(got[5], {
            "commits": "https://api.github.com/repos/jan-ru/control-tower/commits?sha=history&path=index.json"
                       "&per_page=100",
            "index": f"https://raw.githubusercontent.com/jan-ru/control-tower/{SHA_B}/index.json",
            "commit": f"https://github.com/jan-ru/control-tower/commit/{SHA_B}"})
```

- [ ] **Step 2: Run them to verify they fail**

Run: `npx -y -p node@22 -c 'node --version && uv run --no-project --python 3.14 python -m unittest discover -s scripts -p test_browser.py -v'`
Expected: `v22.`; every `Views`, `History` and `Page` test fails with `node failed: … Cannot find module '…/browser/history.js'`. The harness now loads a file that does not exist yet.

- [ ] **Step 3: Write `browser/history.js`**

Create `browser/history.js` with:

```js
// @ts-check
/**
 * Which earlier version of the index `#/changes` compares with (docs/adr/0023-changes-between-two-indexes.md).
 *
 * Pure: GitHub's list of the commits that changed index.json on the history branch in, a version out. app.js does the
 * fetching and remembers the version last shown. A classic script; sets `globalThis.ctHistory`.
 */
(() => {
  const REPO = "jan-ru/control-tower";
  /** The most commits one request lists; a list this long may not reach back to the version looked for. */
  const PER_PAGE = 100;
  /** The commits that changed index.json on `history`, newest first. GitHub answers 60 an hour without a token. */
  const COMMITS_URL = `https://api.github.com/repos/${REPO}/commits?sha=history&path=index.json&per_page=${PER_PAGE}`;
  /** How many earlier versions the page downloads, newest first, looking for one that differs (each is over 2 MB). */
  const SEARCH_LIMIT = 3;

  const DATE = /^\d{4}-\d{2}-\d{2}$/;
  const SHA = /^[0-9a-f]{4,40}$/i;
  const FULL_SHA = /^[0-9a-f]{40}$/i;

  const NOT_HISTORY = "This index was not read from the history branch, so it has no earlier version here: "
    + "name one as #/changes?since=<commit or date>.";
  const NO_LIST = "GitHub's API did not list the earlier versions of the index (it answers 60 requests an hour "
    + "without a token). Try again later, or name one as #/changes?since=<full commit>.";
  const NO_EARLIER = "There is no earlier version of the index to compare with.";

  /** The index as committed at `sha`; a commit's file never changes, so any cache may keep it. */
  const indexAt = (sha) => `https://raw.githubusercontent.com/${REPO}/${sha}/index.json`;
  const commitUrl = (sha) => `https://github.com/${REPO}/commit/${sha}`;

  /** GitHub's commits as versions, `{sha, date}`, newest first. */
  const versions = (commits) => commits.map((c) => ({ sha: c.sha, date: c.commit.committer.date }));

  /**
   * The version holding an index generated at `generatedAt`: the oldest commit dated at or after it, since a run
   * generates the index and then commits it. null when no commit is, or when the one found is the last of a full
   * page, which may not reach back far enough.
   */
  const versionOf = (commits, generatedAt) => {
    const all = versions(commits);
    const at = all.findLastIndex((v) => v.date >= generatedAt);
    if (at < 0 || (at === all.length - 1 && all.length >= PER_PAGE)) return null;
    return all[at];
  };

  /**
   * The version to compare the shown index with (ADR-0023 point 3). `commits` is GitHub's list, or null when the API
   * did not answer. `since` (a commit, or a date: the last version on or before it) when given; else the version last
   * shown, `lastSeen` (its generated_at), when it is not this one; else up to SEARCH_LIMIT earlier versions, newest
   * first, for app.js to try in turn. `fromHistory` is false for an index from `?index=` or a chosen file.
   */
  const chooseBase = (commits, { since = null, lastSeen = null, generatedAt = null, fromHistory = true } = {}) => {
    if (since && !DATE.test(since) && !SHA.test(since)) {
      return { error: `?since= takes a commit or a date (YYYY-MM-DD), not "${since}".` };
    }
    if (!since && !fromHistory) return { error: NOT_HISTORY };
    if (commits === null) {
      return since && FULL_SHA.test(since) ? { reason: "since", sha: since.toLowerCase(), date: null }
        : { error: NO_LIST };
    }
    const all = versions(commits);
    if (since) {
      const day = DATE.test(since);
      const found = day ? all.find((v) => v.date.slice(0, 10) <= since)
        : all.find((v) => v.sha.startsWith(since.toLowerCase()));
      return found ? { reason: "since", ...found }
        : { error: `No version of the index ${day ? "on or before" : "at commit"} ${since}.` };
    }
    if (lastSeen && lastSeen !== generatedAt) {
      const seen = versionOf(commits, lastSeen);
      if (seen) return { reason: "last-seen", ...seen };
    }
    const earlier = all.filter((v) => generatedAt !== null && v.date < generatedAt).slice(0, SEARCH_LIMIT);
    return earlier.length ? { reason: "search", candidates: earlier } : { error: NO_EARLIER };
  };

  globalThis.ctHistory = { COMMITS_URL, PER_PAGE, SEARCH_LIMIT, indexAt, commitUrl, versionOf, chooseBase };
})();
```

In `browser/index.html`, replace

```html
<script src="ct.js"></script>
<script src="render.js"></script>
```

with

```html
<script src="ct.js"></script>
<script src="history.js"></script>
<script src="render.js"></script>
```

- [ ] **Step 4: Run the tests to verify they pass**

Run: `npx -y -p node@22 -c 'node --version && uv run --no-project --python 3.14 python -m unittest discover -s scripts -p test_browser.py -v'`
Expected: `v22.`; every test `ok`, the four `History` tests included; no `skipped`.

- [ ] **Step 5: Prove each assertion by mutation**

Apply each mutation in turn, run the command from Step 4, see the named test fail, and restore.

| Mutation | Must fail |
|---|---|
| `v.date.slice(0, 10) <= since` → `v.date.slice(0, 10) < since` | `History::test_since_takes_a_commit_or_the_last_version_on_or_before_a_date` |
| Drop `.toLowerCase()` in `v.sha.startsWith(since.toLowerCase())` | the same |
| `SEARCH_LIMIT = 3` → `4` | `History::test_without_since_the_version_last_shown_else_up_to_three_earlier_ones_newest_first` |
| `lastSeen && lastSeen !== generatedAt` → `lastSeen` | the same |
| Drop `.slice(0, SEARCH_LIMIT)` in the search | the same |
| `findLastIndex` → `findIndex` in `versionOf` | `History::test_an_index_is_the_oldest_version_committed_at_or_after_it_was_generated` |
| Delete `\|\| (at === all.length - 1 && all.length >= PER_PAGE)` | the same |
| Delete the `if (!since && !fromHistory)` line | `History::test_without_github_s_list_or_the_history_branch_only_since_can_name_the_earlier_version` |
| `FULL_SHA = /^[0-9a-f]{40}$/i` → `SHA` in the `commits === null` branch | the same |

- [ ] **Step 6: Update the spec**

In `docs/specs/browser.md`, replace the Code line

```markdown
- **Code:** [`browser/`](../../browser/index.html) (`ct.js`, `render.js`, `app.js`), tests in
```

with

```markdown
- **Code:** [`browser/`](../../browser/index.html) (`ct.js`, `history.js`, `render.js`, `app.js`), tests in
```

Under `## Behaviour`, after the bullet for `changes` added in Task 2, add:

```markdown
- The earlier version `#/changes` compares with is, in this order: `?since=` (a commit by its first digits, or a date,
  which takes the last version committed on or before that day); else the version this browser last showed, when it
  is not the one shown; else the newest of up to three earlier versions that differs. A `?since=` that is neither a
  commit nor a date, or names no version, says so.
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
```

- [ ] **Step 7: Run the whole gate**

Run: `uv run --no-project --python 3.14 python scripts/features.py && scripts/validate.sh && npx -y -p node@22 -c 'node --version && uv run --no-project --python 3.14 python -m unittest discover -s scripts -v'`
Expected: all pass; `v22.`; nothing skipped but `test_collect.RealSchema`, which needs `CHECK_REAL=1`.

- [ ] **Step 8: Commit**

```bash
git add browser/history.js browser/index.html scripts/test_browser.py docs/specs/browser.md
git commit -F - <<'EOF'
browser: choose the earlier version of the index to compare with (ADR-0023)

history.js, pure: ?since= (a commit or a date), else the version last shown, else up
to three earlier versions newest first; a version is the oldest commit at or after
the index's generated_at. Without GitHub's list only a full commit in ?since= works.

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
EOF
```

---

### Task 4: The changes page, the repositories page's line, and the loading (`render.js`, `app.js`, `index.html`)

**Files:**
- Modify: `browser/render.js` (header comment; `page`; `reposPage`; new `REASONS`, `code7`, `versionLabel`, `metricItems`, `changeItems`, `changesPage`, `changesNote`, `sinceVisit`; the export)
- Modify: `browser/app.js` (whole file)
- Modify: `browser/index.html` (the header's "Changes" link)
- Modify: `docs/specs/browser.md` (Usage, the route table, Behaviour)
- Test: `scripts/test_browser.py` (`HARNESS` answers `changesPage`, `changesNote`, `sinceVisit`; four new `Page` tests)

**Interfaces:**
- Consumes:
  - `ct.changesView`, `ct.statementText`, `ct.NotFound` (Task 2).
  - `ctHistory.chooseBase`, `versionOf`, `indexAt`, `commitUrl`, `COMMITS_URL`, `SEARCH_LIMIT` (Task 3).
  - The existing `escape`, `show`, `link`, `github(index, repo, path, line)` and `notFoundPage`.
- Produces:
  - `ctRender.changesPage(older, newer, route, meta) -> string`. `meta` is `{base: {sha, reason}, current: sha | null}`, and `reason` is `"since"`, `"last-seen"` or `"search"`. It answers `notFoundPage` when `route.arg` names no repository in either index.
  - `ctRender.changesNote(text, cls = "none") -> string`, which returns `<h1>Changes</h1><p class="<cls>">…</p>`.
  - `ctRender.sinceVisit(count, sha) -> string`, a link `#/changes?since=<sha>` reading "N changes since your last visit".
  - `ctRender.page(index, {command: "changes"})` returns the loading note, never the repositories page.
  - `reposPage` holds an empty `<p id="since-visit" class="nav"></p>`.
  - The route `#/changes/<repo>?since=<commit or date>`.
  - localStorage key `control-tower.last-seen`, which holds the `generated_at` of the index the repositories page last showed.

What the page shows and links:
- **Both versions**, each by its short commit linked to the commit on GitHub, and when it was generated. It also says why the earlier one was chosen.
- **What the shown index has** links to its page through `show`: an added feature, a feature that gained or lost its spec, an added or now-(un)tested statement's spec, an added record or one whose status changed, an added or changed repository.
- **What only the earlier index had** is plain escaped text. Such a link would land on "Nothing found". This covers a removed feature, statement or record and a removed repository. The text carries a GitHub link to the file at the earlier index's commit for that repository, through `github(older, …)`.
- **An added statement** links its file at the shown index's commit.

- [ ] **Step 1: Write the failing tests**

In `scripts/test_browser.py`, in `HARNESS`, after the line `      case "urls": …` and its continuation line, add:

```js
      case "changesPage": return ctRender.changesPage(args[0], args[1], ctRender.parseRoute(args[2]), args[3]);
      case "changesNote": return ctRender.changesNote(args[0], args[1]);
      case "sinceVisit": return ctRender.sinceVisit(args[0], args[1]);
```

Change the `test_ct` import to also bring in `A_NEW`:

```python
from test_ct import (A_FIRST, A_GONE, A_NEW, A_SECOND, A_WHOLE, CHANGED, DECIDED, ERRORED, INDEX, REORDERED, SMALL,
                     T_CASE, T_FREE, T_PARSE)
```

After the function `version`, add:

```python
#: How app.js describes the versions it compares: the earlier one chosen for a reason, and the one shown.
META = {"base": {"sha": SHA_B, "reason": "last-seen"}, "current": SHA_C}
```

Add to the class `Page`:

```python
    def test_the_changes_page_names_both_versions_and_links_what_each_change_names(self):
        html = node(INDEX, [["changesPage", DECIDED, CHANGED, "#/changes", META]])[0]
        self.assertIn(f'version <code>bbbbbbb</code> <a class="gh" href="https://github.com/jan-ru/control-tower/'
                      f'commit/{SHA_B}"', html)
        self.assertIn("generated 2026-12-08T06:30:00Z (the version you last saw)", html)
        self.assertIn("<code>ccccccc</code>", html)
        self.assertIn(": 16 changes.</p>", html)
        self.assertIn('<h2><a href="#/show/jan-ru%2Fdemo">jan-ru/demo</a> <span class="line">changed</span></h2>', html)
        self.assertIn("commit <code>0123456</code> → <code>fedcba9</code>", html)
        self.assertIn(f'added feature <a href="{at("jan-ru/demo#reader")}">reader</a> The reader', html)
        self.assertIn("removed feature everything The everything", html)
        self.assertNotIn(at("jan-ru/demo#everything"), html)                     # not in the shown index
        self.assertIn(f'gained its spec <a href="{at("jan-ru/demo/docs/writer.md")}">', html)
        self.assertIn('lost its spec</span> docs/web.md <a class="gh" '
                      'href="https://github.com/jan-ru/demo/blob/0123456789abcdef/docs/web.md"', html)
        self.assertIn('Blank lines are skipped. <a class="gh" '
                      'href="https://github.com/jan-ru/demo/blob/fedcba9876543210/docs/parser.md#L11"', html)
        self.assertIn('removed statement docs/web.md:3 The app renders. <a class="gh" '
                      'href="https://github.com/jan-ru/demo/blob/0123456789abcdef/docs/web.md#L3"', html)
        self.assertIn(f'now tested <a href="{at("jan-ru/demo/docs/parser.md")}">docs/parser.md:9</a> '
                      "Comments are kept.", html)
        self.assertIn('<span class="gap">now untested</span>', html)
        self.assertNotIn("`untested`", html)
        self.assertIn(f'added decision <a href="{at("jan-ru/demo/" + A_NEW)}">ADR-0004: Parse thrice</a>', html)
        self.assertIn(f'decision <a href="{at("jan-ru/demo/" + A_WHOLE)}">ADR-0003: One repository</a>: '
                      "no status → Accepted", html)
        self.assertIn('removed decision ADR-0001: Parse first <a class="gh" '
                      f'href="https://github.com/jan-ru/demo/blob/0123456789abcdef/{A_FIRST}"', html)
        self.assertNotIn(at(f"jan-ru/demo/{A_FIRST}"), html)
        self.assertIn("<li>statements: 4 → 5</li>", html)
        self.assertIn('<h2><a href="#/show/jan-ru%2Fnew">jan-ru/new</a> <span class="line">added</span></h2>', html)
        self.assertIn('<h2>someone/demo <span class="line">removed</span></h2>', html)
        self.assertNotIn('href="#/show/someone%2Fdemo"', html)
        self.assertIn("<h2>The index's metrics</h2><ul class=\"list\"><li>features: 4 → 5</li>", html)

    def test_an_empty_comparison_and_an_unread_repository_say_so_and_a_repository_narrows_it(self):
        same, down, nowhere, one, unknown = node(INDEX, [
            ["changesPage", DECIDED, DECIDED, "#/changes", META], ["changesPage", DECIDED, ERRORED, "#/changes", META],
            ["changesPage", DECIDED, CHANGED, "#/changes/nowhere", META],
            ["changesPage", DECIDED, CHANGED, "#/changes/jan-ru%2Fnew", META],
            ["changesPage", DECIDED, CHANGED, "#/changes", {"base": {"sha": SHA_B, "reason": "search"},
                                                            "current": None}]])
        self.assertIn(": 0 changes.</p><p class=\"none\">Nothing changed.</p>", same)
        self.assertIn("commit <code>0123456</code> → <code>none</code>", down)
        self.assertIn("not compared, not read in one of the two: features, statements, decisions", down)
        self.assertIn("<h1>Nothing found</h1>", nowhere)
        self.assertIn("no repository &#39;nowhere&#39;", nowhere)
        self.assertIn("<h1>Changes in jan-ru/new</h1>", one)
        self.assertIn(": 1 change.</p>", one)
        self.assertNotIn("fedcba9", one)
        self.assertNotIn("The index's metrics", one)
        self.assertIn("to the index shown, generated 2026-12-09T06:30:00Z", unknown)
        self.assertIn("(the newest of the last 3 earlier versions that differs, or the oldest of them)", unknown)

    def test_the_changes_route_waits_for_the_earlier_index_and_the_repositories_page_holds_the_visit_line(self):
        changes, repos, twelve, one, note = node(CHANGED, [
            ["page", "#/changes"], ["page", "#/"], ["sinceVisit", 12, SHA_B], ["sinceVisit", 1, SHA_B],
            ["changesNote", "<b>x</b>", "gap"]])
        self.assertEqual(changes, '<h1>Changes</h1><p class="none">Loading the earlier version of the index …</p>')
        self.assertIn('<p id="since-visit" class="nav"></p>', repos)
        self.assertEqual(twelve, f'<a href="#/changes?since={SHA_B}">12 changes since your last visit</a>')
        self.assertIn(">1 change since your last visit<", one)
        self.assertEqual(note, '<h1>Changes</h1><p class="gap">&#60;b&#62;x&#60;/b&#62;</p>')
        html = (BROWSER / "index.html").read_text(encoding="utf-8")
        self.assertIn('<a href="#/changes">Changes</a>', html)
        self.assertLess(html.index('src="ct.js"'), html.index('src="history.js"'))
        self.assertLess(html.index('src="history.js"'), html.index('src="render.js"'))

    def test_every_text_on_the_changes_page_is_escaped(self):
        old, new = json.loads(json.dumps(DECIDED)), json.loads(json.dumps(CHANGED))
        before, after = old["repos"]["jan-ru/demo"], new["repos"]["jan-ru/demo"]
        before["features"][2]["name"] = '<img src=x onerror="alert(1)">'          # everything: removed
        before["adrs"][0]["title"] = "<script>alert(2)</script>"                  # the first record: removed
        after["features"][3]["name"] = "<script>alert(3)</script>"                # reader: added
        after["specs"][0]["statements"][3]["text"] = "<img src=x> `untested`"     # added
        after["adrs"][2] |= {"title": "<script>alert(4)</script>", "status": "<img src=x>"}
        before["metrics"]["<script>m</script>"], after["metrics"]["<script>m</script>"] = 1, "<img src=x>"
        new["metrics"]["features"] = "<script>alert(5)</script>"
        new["repos"]["<img src=x>/r"] = {"checked_at": None, "commit": "<script>"}
        meta = {"base": {"sha": "<script>", "reason": "<img src=x>"}, "current": "<img src=x>"}
        html = node(INDEX, [["changesPage", old, new, "#/changes", meta]])[0]
        self.assertNotRegex(html, re.compile(r"<(img|script)", re.IGNORECASE))
        self.assertIn("&#60;script&#62;alert(2)&#60;/script&#62;", html)
        self.assertIn("&#60;script&#62;alert(5)", html)
```

- [ ] **Step 2: Run them to verify they fail**

Run: `npx -y -p node@22 -c 'node --version && uv run --no-project --python 3.14 python -m unittest discover -s scripts -p test_browser.py -k Page -v'`
Expected: `v22.`; the four new tests fail, each with `node failed: … is not a function` (`changesPage`, `sinceVisit` or `changesNote`), because each one's node batch calls a function that does not exist yet. The other `Page` tests still pass.

- [ ] **Step 3: Write the pages**

In `browser/render.js`, replace the header comment's first paragraph line

```js
 * The views of ct.js as HTML, and the routes that ask for them (docs/adr/0021-static-browser.md, issue #42).
```

with

```js
 * The views of ct.js as HTML, and the routes that ask for them (docs/adr/0021-static-browser.md, issue #42), and the
 * changes between two indexes (docs/adr/0023-changes-between-two-indexes.md).
```

Replace

```js
  const ct = globalThis.ct;
```

with

```js
  const { ct, ctHistory } = globalThis;
```

In `reposPage`, replace

```js
    `<h1>Repositories</h1><p>Index generated ${escape(view.generated_at)}: ${metricsLine(view.metrics)}</p>` +
```

with

```js
    `<h1>Repositories</h1><p>Index generated ${escape(view.generated_at)}: ${metricsLine(view.metrics)}</p>` +
    `<p id="since-visit" class="nav"></p>` +   // app.js fills it once the earlier index is in (ADR-0023 point 4)
```

Before the comment `/** The HTML of a route over an index. */`, add:

```js
  // --- changes between two indexes (ADR-0023) ----------------------------------------------------------------------

  const REASONS = { since: "the version asked for", "last-seen": "the version you last saw",
    search: `the newest of the last ${ctHistory.SEARCH_LIMIT} earlier versions that differs, or the oldest of them` };

  const code7 = (sha) => `<code>${escape((sha ?? "none").slice(0, 7))}</code>`;

  /** A version of the index: its commit, linked on GitHub, and when it was generated; the shown one may have none. */
  const versionLabel = (sha, generatedAt) => (sha ? `version ${code7(sha)} <a class="gh" ` +
    `href="${escape(ctHistory.commitUrl(sha))}" target="_blank" rel="noopener">GitHub</a>` : "the index shown") +
    `, generated ${escape(generatedAt)}`;

  const metricItems = (metrics) => Object.entries(metrics).map(([k, [o, n]]) =>
    `${escape(k)}: ${escape(JSON.stringify(o))} → ${escape(JSON.stringify(n))}`);

  /**
   * A repository's changes as list items. What the shown index has links to its page; what only the earlier one had
   * is plain text with a link to its file on GitHub at the earlier index's commit.
   */
  const changeItems = (older, newer, r) => {
    const { repo, features: f, statements: s, adrs: a } = r;
    const said = (x) => escape(ct.statementText(x));
    const at = (x) => show(`${repo}/${x.spec}`, `${x.spec}:${x.line}`);
    const feature = (x) => show(`${repo}#${x.id}`, x.id);
    const record = (x) => show(`${repo}/${x.path}`, x.title || x.path);
    const items = r.commit ? [`commit ${code7(r.commit[0])} → ${code7(r.commit[1])}`] : [];
    if (f) {
      items.push(...f.added.map((x) => `added feature ${feature(x)} ${escape(x.name)}`),
        ...f.removed.map((x) => `removed feature ${escape(x.id)} ${escape(x.name)}`),
        ...f.spec_gained.map((x) => `${feature(x)} gained its spec ${show(`${repo}/${x.spec}`, x.spec)}`),
        ...f.spec_lost.map((x) => `${feature(x)} <span class="gap">lost its spec</span> ${escape(x.spec)} ` +
          github(older, repo, x.spec)));
    }
    if (s) {
      items.push(...s.added.map((x) => `added statement ${at(x)} ${said(x)} ${github(newer, repo, x.spec, x.line)}`),
        ...s.removed.map((x) => `removed statement ${escape(`${x.spec}:${x.line}`)} ${said(x)} ` +
          github(older, repo, x.spec, x.line)),
        ...s.now_tested.map((x) => `now tested ${at(x)} ${said(x)}`),
        ...s.now_untested.map((x) => `<span class="gap">now untested</span> ${at(x)} ${said(x)}`));
    }
    if (a) {
      items.push(...a.added.map((x) => `added decision ${record(x)} <span class="line">` +
          `${escape(x.status || "no status")}</span>`),
        ...a.removed.map((x) => `removed decision ${escape(x.title || x.path)} ${github(older, repo, x.path)}`),
        ...a.status.map((x) => `decision ${record(x)}: ${escape(x.old || "no status")} → ` +
          `${escape(x.new || "no status")}`));
    }
    items.push(...metricItems(r.metrics));
    const unread = [["features", f], ["statements", s], ["decisions", a]].filter(([, part]) => !part).map(([n]) => n);
    if (r.status === "changed" && unread.length) {
      items.push(`<span class="none">not compared, not read in one of the two: ${unread.join(", ")}</span>`);
    }
    return items;
  };

  const list = (items) => `<ul class="list">${items.map((i) => `<li>${i}</li>`).join("")}</ul>`;

  /**
   * What changed from an earlier index to the one shown (ADR-0023): both versions named and linked, then each
   * repository with a change, then the index's own metrics. `meta` is `{base: {sha, reason}, current}` from app.js.
   */
  const changesPage = (older, newer, route, meta) => {
    let view;
    try {
      view = ct.changesView(older, newer, route.arg || null);
    } catch (error) {
      if (error instanceof ct.NotFound) return notFoundPage(newer, error, route);
      throw error;
    }
    const sections = view.repos.map((r) => `<section><h2>${r.status === "removed" ? escape(r.repo) : show(r.repo)} ` +
      `<span class="line">${escape(r.status)}</span></h2>${list(changeItems(older, newer, r))}</section>`);
    const metrics = metricItems(view.metrics);
    const reason = REASONS[meta.base.reason] ?? meta.base.reason;
    return `<h1>Changes${route.arg ? ` in ${escape(route.arg)}` : ""}</h1>` +
      `<p>From ${versionLabel(meta.base.sha, view.old.generated_at)} (${escape(reason)}) to ` +
      `${versionLabel(meta.current, view.new.generated_at)}: ${view.count} change${view.count === 1 ? "" : "s"}.</p>` +
      (sections.length || metrics.length ? "" : '<p class="none">Nothing changed.</p>') + sections.join("") +
      (metrics.length ? `<section><h2>The index's metrics</h2>${list(metrics)}</section>` : "");
  };

  /** The changes page while the earlier index loads, or when it cannot be found or read. */
  const changesNote = (text, cls = "none") => `<h1>Changes</h1><p class="${escape(cls)}">${escape(text)}</p>`;

  /** The repositories page's line: how much changed since the version this browser last showed (ADR-0023 point 4). */
  const sinceVisit = (count, sha) =>
    link("changes", "", `${count} change${count === 1 ? "" : "s"} since your last visit`, { since: sha });

```

In `page`, replace

```js
  const page = (index, route) => {
    let view;
```

with

```js
  const page = (index, route) => {
    if (route.command === "changes") return changesNote("Loading the earlier version of the index …");
    let view;
```

Replace the export line with:

```js
  globalThis.ctRender = { escape, parseRoute, href, viewFor, page, changesPage, changesNote, sinceVisit };
```

Also update the `parseRoute` comment's list of routes: replace

```js
   * A location hash as a route: `#/show/<ref>`, `#/features/<repo>`, `#/gaps/<repo>`, `#/adrs/<repo>`, `#/find/<text>`, or the
   * repositories (`#/` or nothing). Query parameters after `?` are the CLI's flags.
```

with

```js
   * A location hash as a route: `#/show/<ref>`, `#/features/<repo>`, `#/gaps/<repo>`, `#/adrs/<repo>`, `#/find/<text>`,
   * `#/changes/<repo>`, or the repositories (`#/` or nothing). Query parameters after `?` are the CLI's flags.
```

- [ ] **Step 4: Run the page tests to verify they pass**

Run: `npx -y -p node@22 -c 'node --version && uv run --no-project --python 3.14 python -m unittest discover -s scripts -p test_browser.py -v'`
Expected: `v22.`; every test `ok`; no `skipped`.

- [ ] **Step 5: Wire the page (`app.js`, `index.html`)**

In `browser/index.html`, replace

```html
  <a href="#/">Repositories</a> <a href="#/features">Features</a> <a href="#/gaps">Gaps</a> <a href="#/adrs">Decisions</a>
```

with

```html
  <a href="#/">Repositories</a> <a href="#/features">Features</a> <a href="#/gaps">Gaps</a> <a href="#/adrs">Decisions</a>
  <a href="#/changes">Changes</a>
```

Replace the whole of `browser/app.js` with:

```js
// @ts-check
/**
 * The page's edges: load index.json, follow the location hash, wire the search box (docs/adr/0021-static-browser.md,
 * issue #42), and fetch an earlier index for `#/changes` and the repositories page
 * (docs/adr/0023-changes-between-two-indexes.md). Everything it shows comes from render.js, history.js and ct.js.
 *
 * The index is read from `?index=<url>`, else from the history branch on GitHub; "Open a file" reads a local copy.
 * Only an index from the history branch has earlier versions here, and only its version is remembered, in this
 * browser's local storage, by its `generated_at`. Nothing is sent anywhere.
 */
(() => {
  const { ct, ctHistory, ctRender } = globalThis;
  const main = /** @type {HTMLElement} */ (document.querySelector("main"));
  const status = /** @type {HTMLElement} */ (document.querySelector("#status"));
  const form = /** @type {HTMLFormElement} */ (document.querySelector("#search"));
  const file = /** @type {HTMLInputElement} */ (document.querySelector("#file"));
  /** Where this browser keeps the `generated_at` of the index its repositories page last showed. */
  const SEEN = "control-tower.last-seen";
  /** @type {any} */
  let index = null;
  let fromHistory = false;
  /** @type {Promise<any[] | null> | null} */
  let commits = null;

  const remembered = () => {
    try {
      return localStorage.getItem(SEEN);
    } catch {
      return null; // storage refused (some browsers, for a page opened from disk): nothing remembered
    }
  };

  const remember = (generatedAt) => {
    try {
      localStorage.setItem(SEEN, generatedAt);
    } catch {
      // storage refused: the next visit counts from nothing, as the first one did
    }
  };

  const getJson = async (url) => {
    const response = await fetch(url, { cache: "no-cache" });
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    return response.json();
  };

  /** GitHub's list of the index's versions, asked for once per page load; null when the API does not answer. */
  const history = () => {
    commits ??= getJson(ctHistory.COMMITS_URL).catch((error) => {
      console.warn(`GitHub's list of the index's versions: ${error}`);
      return null;
    });
    return commits;
  };

  /** `#/changes`: choose the earlier version, download it, compare; only while the route is still shown. */
  const showChanges = async (route, hash) => {
    const shown = () => location.hash === hash;
    try {
      const list = await history();
      const base = ctHistory.chooseBase(list, { since: route.params.get("since"), lastSeen: remembered(),
        generatedAt: index.generated_at ?? null, fromHistory });
      if (base.error) {
        if (shown()) main.innerHTML = ctRender.changesNote(base.error, "gap");
        return;
      }
      let older = null;
      let chosen = base;
      for (const version of base.candidates ?? [base]) {
        older = await getJson(ctHistory.indexAt(version.sha));
        chosen = version;
        const found = ct.changesView(older, index);
        if (base.reason !== "search" || found.repos.length || Object.keys(found.metrics).length) break;
      }
      if (!shown()) return;
      const current = fromHistory && list ? ctHistory.versionOf(list, index.generated_at)?.sha ?? null : null;
      main.innerHTML = ctRender.changesPage(older, index, route,
        { base: { sha: chosen.sha, reason: base.reason }, current });
    } catch (error) {
      if (shown()) main.innerHTML = ctRender.changesNote(`Could not compare with the earlier index: ${error}`, "gap");
    }
  };

  /**
   * The repositories page: after its first render, how much changed since the version this browser last showed; then
   * remember this one. Remembered only once the line is shown, so a failed or unseen comparison is tried again.
   */
  const noteVisit = async (hash) => {
    const generatedAt = index.generated_at;
    const seen = remembered();
    if (!fromHistory || !generatedAt || seen === generatedAt) return;
    if (!seen) {
      remember(generatedAt);
      return;
    }
    try {
      const list = await history();
      const base = list && ctHistory.versionOf(list, seen);
      if (!base) return; // GitHub did not answer, or its list does not reach back: keep the memory for next time
      const count = ct.changesView(await getJson(ctHistory.indexAt(base.sha)), index).count;
      const slot = document.querySelector("#since-visit");
      if (location.hash !== hash || !slot) return;
      slot.innerHTML = ctRender.sinceVisit(count, base.sha);
      remember(generatedAt);
    } catch (error) {
      console.warn(`changes since the last visit: ${error}`);
    }
  };

  const draw = () => {
    if (!index) return;
    const hash = location.hash;
    const route = ctRender.parseRoute(hash);
    try {
      main.innerHTML = ctRender.page(index, route);
    } catch (error) {
      main.textContent = `Could not show this page: ${error}`;
      console.error(error);
    }
    document.title = `${route.arg || route.command} · control-tower`;
    window.scrollTo(0, 0);
    if (route.command === "changes") showChanges(route, hash);
    if (route.command === "repos") noteVisit(hash);
  };

  const use = (data, source) => {
    if (!data || typeof data !== "object" || !data.repos) throw new Error("not an index.json: no repos");
    index = data;
    fromHistory = source === ct.INDEX_URL;
    status.textContent = `index version ${data.version ?? 1}, generated ${data.generated_at ?? "?"}, from ${source}`;
    draw();
  };

  const load = async (url) => {
    status.textContent = `loading ${url} …`;
    try {
      use(await getJson(url), url);
    } catch (error) {
      status.textContent = `could not load ${url}: ${error}. Open a local index.json instead.`;
    }
  };

  form.addEventListener("submit", (event) => {
    event.preventDefault();
    const text = String(new FormData(form).get("q") ?? "").trim();
    if (!text || !index) return;
    let named = false;
    try {
      ct.resolve(index, text);
      named = true;
    } catch (error) {
      if (!(error instanceof ct.NotFound)) throw error;
    }
    location.hash = ctRender.href(named ? "show" : "find", text);
  });

  file.addEventListener("change", async () => {
    const chosen = file.files?.[0];
    if (!chosen) return;
    try {
      use(JSON.parse(await chosen.text()), chosen.name);
    } catch (error) {
      status.textContent = `could not read ${chosen.name}: ${error}`;
    }
  });

  window.addEventListener("hashchange", draw);
  load(new URLSearchParams(location.search).get("index") || ct.INDEX_URL);
})();
```

Check that `app.js` parses: `npx -y -p node@22 -c 'node --version && node --check browser/app.js && node --check browser/render.js && node --check browser/history.js'`
Expected: `v22.` and no output from `--check`.

Manual check: this step only applies if `curl -sI http://localhost:8000/ | head -1` answers `200`. Do not start a server.
1. Open `http://localhost:8000/#/changes`. Expect "Loading the earlier version of the index …", then the comparison with the newest earlier version that differs, for example version 1 at 06:44 against version 2. Each version's commit should link to GitHub.
2. Open `http://localhost:8000/#/changes?since=2026-12-01`. Expect `No version of the index on or before 2026-12-01.`
3. Open `#/` twice. The first visit only remembers. The second shows no line, because the version is the same.
4. Report what was seen, or that no server answered. Do not change code for a difference you cannot reproduce in a test.

- [ ] **Step 6: Prove each assertion by mutation**

Apply each mutation in turn, run the command from Step 4, see the named test fail, and restore.

| Mutation | Must fail |
|---|---|
| In `changeItems`, removed features as `${feature(x)}` instead of `${escape(x.id)}` | `Page::test_the_changes_page_names_both_versions_and_links_what_each_change_names` |
| In `changeItems`, `github(older, repo, x.spec, x.line)` → `github(newer, …)` for removed statements | the same |
| In `changeItems`, removed records via `record(x)` | the same |
| In `changesPage`, `r.status === "removed" ? escape(r.repo) : show(r.repo)` → `show(r.repo)` | the same |
| In `changeItems`, delete the `unread` lines | `Page::test_an_empty_comparison_and_an_unread_repository_say_so_and_a_repository_narrows_it` |
| In `changesPage`, `route.arg \|\| null` → `null` | the same |
| In `page`, delete the `if (route.command === "changes")` line | `Page::test_the_changes_route_waits_for_the_earlier_index_and_the_repositories_page_holds_the_visit_line` |
| In `sinceVisit`, drop `{ since: sha }` | the same |
| In `metricItems`, `escape(JSON.stringify(n))` → `JSON.stringify(n)` | `Page::test_every_text_on_the_changes_page_is_escaped` |
| In `versionLabel`, `code7(sha)` → `` `<code>${sha.slice(0, 7)}</code>` `` | the same |
| In `changeItems`, `escape(x.title \|\| x.path)` → `x.title \|\| x.path` for removed records | the same |

- [ ] **Step 7: Update the spec**

In `docs/specs/browser.md`, replace the Goal's first line

```markdown
Click through what [`ct`](ct.md) answers: repositories, packages, directories, modules, features, specs, tests and decision records,
```

with

```markdown
Click through what [`ct`](ct.md) answers: repositories, packages, directories, modules, features, specs, tests, decision records and what changed since an earlier index,
```

In the route table, after the row for `#/find/<text>`, add:

```markdown
| `#/changes/<repo>` | what changed from an earlier version of the index to the one shown: features, statements, decision records, metrics; `?since=<commit or date>`, else the version last shown, else the newest earlier one that differs | `ct changes <old> --repo <repo>` |
```

After the paragraph `The search box goes to a reference when one matches what was typed, and finds the text otherwise.`, add:

```markdown
The repositories page says how many changes there are since the version this browser last showed it, and links them.
```

Under `## Behaviour`, after the bullet `- Every text from the index is escaped.` and its citation line, add:

```markdown
- The changes page names both versions by their commit, each linked to it on GitHub, and says why the earlier one was
  chosen. What the shown index has links to its page: a feature added or that gained or lost its spec, a statement's
  spec, a decision record added or changing status, a repository added or changed. What only the earlier index had
  (a feature, statement or record removed, a repository removed) is plain text, with a link to its file on GitHub at
  the earlier index's commit; an added statement links to its file at the shown index's commit.
  `scripts/test_browser.py::Page::test_the_changes_page_names_both_versions_and_links_what_each_change_names`
- A comparison without changes says "Nothing changed", a repository read in only one of the two says what was not
  compared, and `#/changes/<repo>` keeps one repository, a name in neither showing the near matches.
  `scripts/test_browser.py::Page::test_an_empty_comparison_and_an_unread_repository_say_so_and_a_repository_narrows_it`
- `#/changes` shows that it is loading the earlier index until it is in, never another page; the repositories page
  holds the place of its "N changes since your last visit" line, a link to `#/changes?since=<that version>`; the
  header links to `#/changes`.
  `scripts/test_browser.py::Page::test_the_changes_route_waits_for_the_earlier_index_and_the_repositories_page_holds_the_visit_line`
- Every text on the changes page is escaped, from either index and from GitHub's list.
  `scripts/test_browser.py::Page::test_every_text_on_the_changes_page_is_escaped`
- GitHub's list of versions is asked for at most once per page load, only for `#/changes` or a repositories page whose
  last-shown version differs; the earlier index is downloaded at its commit, up to three of them when looking for one
  that differs. A failure shows its reason on the changes page and changes nothing elsewhere. `untested`
- The repositories page's line comes after its first render, and only while it is still shown. Only then, or on a
  first visit, is the version shown remembered, by its `generated_at`, in this browser's local storage; nothing is
  remembered for an index from `?index=` or a chosen file. `untested`
```

- [ ] **Step 8: Run the whole gate**

Run: `uv run --no-project --python 3.14 python scripts/features.py && scripts/validate.sh && npx -y -p node@22 -c 'node --version && uv run --no-project --python 3.14 python -m unittest discover -s scripts -v'`
Expected: all pass; `v22.`; nothing skipped but `test_collect.RealSchema`, which needs `CHECK_REAL=1`. `git status --short` shows only this task's files, and not `browser/local-index.json` or `.superpowers/`.

- [ ] **Step 9: Commit**

```bash
git add browser/render.js browser/app.js browser/index.html scripts/test_browser.py docs/specs/browser.md
git commit -F - <<'EOF'
browser: #/changes and "N changes since your last visit" (ADR-0023)

The changes page names both versions and links the earlier one on GitHub; what the
shown index has links to its page, what only the earlier one had to its file at
that commit. app.js asks GitHub's list once per load, downloads the earlier index,
and remembers the version the repositories page showed in local storage.

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
EOF
```

---

## Self-review

**Spec coverage (ADR-0023)**

| Decision | Covered by |
|---|---|
| 1, compare by identity, the same in `ct.py` and `ct.js` | Task 1 `changes_view` (repository by name, feature by id, statement by spec and text, record by path; repository added/removed, commit moved, features, statements, records, metrics; `generated_at`, `checked_at` and line ignored). Task 2 ports it and proves parity over ten pairs. |
| 1, an edited statement is one removed and one added | Task 1: `web.md`'s reworded statement. Citing one more test is not an edit (line 5 → 6). |
| 2, `ct changes <old index>`, text or JSON, `--repo` | Task 1 (`--json`, as every `ct` command; see decision 1 below) |
| 3, `#/changes` with an earlier index fetched from `history` at a commit, read as it is | Task 3 chooses it. Task 4 fetches it in `app.js` and draws it through `changesPage`. Nothing is precomputed. |
| 3, the order `?since=` → last shown → newest earlier that differs | Task 3 `chooseBase`, with `app.js` trying the `search` candidates in turn |
| 3, the page names both versions and links the one compared with | Task 4 `versionLabel`, tested |
| 4, the repositories page says how much changed, then remembers; nothing is sent anywhere | Task 4: `#since-visit`, `sinceVisit`, `noteVisit`. The storage is local, and the only requests are GETs to GitHub. |
| Consequence: the 60 requests an hour | Task 3's no-list branch and message. One list request per page load in `app.js`. |

**Placeholder scan.** No TBD, no "similar to". Every code step shows its code, and every test step shows its tests.

**Dry run.** While this plan was written, its code blocks were applied to a scratch copy of `scripts/` and `browser/`. Under Node 22, `test_ct.py` and `test_browser.py` passed: 162 tests, one skipped (`RealSchema`). Four mutations from the tables failed their named tests: the raw-text statement identity, `JSON.stringify` for `same`, the `page` guard and `github(newer, …)` for a removed statement. The implementer still runs every step; the dry run only shows that the code as written fits together.

**Name consistency across tasks**
- Python: `statements_by_identity`, `change_count`, `changes_view`, `read_index`, `_report`, `run(args, index, old)`.
- JavaScript (`ct`): `same`, `statementsByIdentity`, `changeCount`, `changesView(older, newer, repo)`.
- JavaScript (`ctHistory`): `COMMITS_URL`, `PER_PAGE`, `SEARCH_LIMIT`, `indexAt`, `commitUrl`, `versionOf`, `chooseBase`.
- JavaScript (`ctRender`): `changesPage(older, newer, route, meta)`, `changesNote(text, cls)`, `sinceVisit(count, sha)`.
- View keys: `kind`, `old`, `new`, `count`, `repos[].{repo, status, commit, features, statements, adrs, metrics}`, `features.{added, removed, spec_gained, spec_lost}`, `statements.{added, removed, now_tested, now_untested}`, `adrs.{added, removed, status}`.
- `meta`: `{base: {sha, reason}, current}`.
- Fixtures: `CHANGED`, `ERRORED`, `REORDERED`, `A_NEW` in `test_ct.py`, imported by `test_browser.py`. `COMMITS`, `SHOWN`, `SHA_*`, `META`, `commit`, `version` in `test_browser.py`.

## Decisions this plan makes where ADR-0023 is silent

1. **`--json`, not `--format json`.** ADR-0018 gives every `ct` command `--json`, and ADR-0023 "changes nothing they decide". Its "`--format json`" is read as that flag.
2. **A statement's identity is its text without citations** (`statement_text`). The index's `text` holds the citations, so the raw text would turn every statement that gained a test into one removed and one added.
3. **"Not read" covers `features`, `specs`, `adrs` and `metrics`, and single metric keys.** A section absent on either side is `null` and not compared. A repository added or removed is reported alone, without listing its contents.
4. **A moved commit is listed but not counted.** It lists the repository; `count` (the "N changes") leaves it out, because every run that finds a new commit moves it. The search for "the newest earlier version whose comparison is not empty" keeps the brief's definition of empty: `repos: []` and no change in the index's metrics. A version whose only change is a moved commit is therefore not skipped.
5. **No module changes, and no spec path changes.** ADR-0023 gives a module an identity but lists nothing to report about modules. A feature whose spec moved from one path to another, both non-empty, is not reported.
6. **Removed items are not links.** They do not exist in the shown index. They link to their file on GitHub at the earlier index's commit instead.
7. **`browser/history.js` is a fourth script.** It holds the choice of the earlier version, pure and tested under Node. `ct.js` holds only ports of `ct.py`, and `app.js` cannot be tested.
8. **"Last seen" is the `generated_at` of the index the repositories page showed**, kept under `control-tower.last-seen`.
   - Remembering costs no API request.
   - A `generated_at` maps to its version as the oldest commit dated at or after it, so the CDN's lag on the `history` branch cannot misname the version shown.
   - It is remembered only once the line was shown, or on the first visit.
9. **`?since=` is a parameter of the hash route** (`#/changes?since=…`), as the CLI's flags are (ADR-0021 point 4). The visit line links `#/changes?since=<the last-seen commit>`, so following it shows the same comparison after the memory has moved on.
10. **The search tries at most 3 earlier versions** (`SEARCH_LIMIT`), each over 2 MB. When none differs, the page shows the oldest of them with "Nothing changed".
11. **An index from `?index=` or a chosen file** has no earlier version unless `?since=` names one, and is never remembered.
12. **An earlier index that cannot be read exits 2.** That is `ct`'s usage code. The reason goes to stderr, or comes as `{"error", "candidates": []}` with `--json`.
13. **`features.toml` is unchanged.** `browser/history.js` falls under `browser/**`. The `ct` and `browser` features do not yet name ADR-0023 in their `adrs`. Adding it, as ADR-0022's convention suggests, is left to the maintainer.
