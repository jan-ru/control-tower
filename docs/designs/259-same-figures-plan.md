# The same figures and the same names for the checks: implementation plan (#259)

> **For agentic workers:** REQUIRED SUB-SKILL: use superpowers:subagent-driven-development. Steps use checkbox syntax.

**Goal:** the report app shows the same six figures and the same groups of gates for every repository, and lists each
expected figure that is missing.

**Architecture:** the app works it out from the stored report and from `sources.toml`, which is built in. A new file with
pure rules (`report-app/src/figures.ts`) is used by the model and by the repository's page. The report's format, the
receiver, the database and the other repositories do not change.

**Tech stack:** TypeScript on Node 26 with Vitest (`report-app/`, run with `pnpm`, there is no corepack here); Python 3.14,
standard library and unittest (`scripts/`).

**Spec:** `docs/designs/259-same-figures.md`

## Global constraints

- `schema/report.v1.schema.json`, `report-app/src/receiver.ts`, `report-app/migrations/` and `examples/` do not change.
- The six figures, by their keys in `sources.toml`: `tests`, `coverage`, `type_errors`, `lint_errors`, `secrets`, `scorecard`.
- The texts: `Expected, not measured` (missing), `Does not apply: <reason>`, `Not reported` (a group without a gate),
  `Other checks`. A missing figure is a flag of level `note`, area `measurement`.
- A measured value is always shown, also when the figure is marked as not applicable. 0 is measured.
- `sources.toml` gets no `not_applicable` entry in this change, only its description.
- control-tower is public: no name of a gate, figure or finding of a private repository in code, tests, docs or commits.
  Private are cap-tools, finance-tools, infra and a-bos-effect. Made-up names in tests.
- No locale-dependent code, no new dependency. All text goes through `html`, which escapes it.
- Every statement in a spec cites its tests by exact title (ADR-0016); `python3.14 scripts/features.py` must say OK at each commit.
- Work test first. Commits end with a `Co-Authored-By:` line that names the model that wrote them.

## Task 1: a source can say which figure does not apply

**Files:**
- Create: `report-app/src/figures.ts`
- Modify: `scripts/sources.py`, `scripts/test_sources.py`, `report-app/src/list.ts`, `report-app/test/list.test.ts`,
  `sources.toml` (the description at the top only), `docs/specs/collector.md` (the table of keys and the statements on what is
  refused), `docs/specs/report-app.md` (The list), `features.toml` (the new file, beside `report-app/src/list.ts`)

**Interfaces, produced:**
- `type Figure`, `type NotApplicable = Readonly<Partial<Record<Figure, string>>>`, `FIGURES`, `isFigure(name: string): name is Figure`
  in `report-app/src/figures.ts`
- `Listed.notApplicable?: NotApplicable`, only there when a source gives it

- [ ] **Step 1: failing Python tests** in `scripts/test_sources.py`, class `Check`:

```python
    def test_not_applicable_names_known_figures_each_with_a_reason(self):
        self.assertEqual(problems(RELEASE + 'not_applicable = { type_errors = "No typed code" }\n'), [])
        cases = {
            'not_applicable = "tests"\n': "jan-ru/a: not_applicable is not a table of figures with reasons",
            "not_applicable = {}\n": "jan-ru/a: not_applicable is not a table of figures with reasons",
            'not_applicable = { types = "No typed code" }\n': "jan-ru/a: not_applicable: unknown figure 'types'",
            'not_applicable = { tests = " " }\n': "jan-ru/a: not_applicable: no reason for tests",
            "not_applicable = { tests = true }\n": "jan-ru/a: not_applicable: no reason for tests",
        }
        for text, problem in cases.items():
            with self.subTest(text):
                self.assertEqual(problems(RELEASE + text), [problem])

    def test_two_sources_of_one_repository_agree_on_what_does_not_apply(self):
        one, other = ('not_applicable = { tests = "None" }\n', 'not_applicable = { coverage = "None" }\n')
        self.assertEqual(problems(RELEASE + one + RELEASE + one), [])
        for second in (other, ""):
            self.assertEqual(problems(RELEASE + one + RELEASE + second), ["jan-ru/a: its sources differ in not_applicable"])
```

- [ ] **Step 2:** run `python3.14 -m unittest discover -s scripts -p test_sources.py`: both fail.
- [ ] **Step 3:** in `scripts/sources.py`: add `"not_applicable"` to `COMMON`, and

```python
# The figures that every repository is expected to measure; report-app/src/figures.ts has the same names.
FIGURES = ("tests", "coverage", "type_errors", "lint_errors", "secrets", "scorecard")


def _not_applicable_problems(repo: str, value: object) -> list[str]:
    if not isinstance(value, dict) or not value:
        return [f"{repo}: not_applicable is not a table of figures with reasons"]
    return [f"{repo}: not_applicable: unknown figure {name!r}" if name not in FIGURES
            else f"{repo}: not_applicable: no reason for {name}"
            for name, reason in value.items()
            if name not in FIGURES or not isinstance(reason, str) or not reason.strip()]
```

  call it in `_source_problems` when the key is there. In `_disagreements`, two sources of one repository differ when their
  `not_applicable` differ, also when only one has it; name it once per repository.
- [ ] **Step 4:** run the same tests: they pass.
- [ ] **Step 5: failing TypeScript tests** in `report-app/test/list.test.ts`:

```ts
  it("keeps which figures do not apply, each with its reason, and only when a source says so", () => {
    const not_applicable = { type_errors: "No typed code" }
    expect(listed({ source: [{ ...source("jan-ru/example"), not_applicable }, source("jan-ru/other", 2)] })).toStrictEqual([
      { repo: "jan-ru/example", id: 1, defaultBranch: "main", notApplicable: not_applicable },
      { repo: "jan-ru/other", id: 2, defaultBranch: "main" }
    ])
  })

  it("throws, naming the repository, for a figure it does not know or one without a reason", () => {
    for (const not_applicable of [{ types: "No typed code" }, { toString: "x" }, { tests: " " }, { tests: 1 }, "tests", {}]) {
      expect(() => listed({ source: [{ ...source("jan-ru/example"), not_applicable }] })).toThrow("jan-ru/example")
    }
  })

  it("knows the same figures as the check of sources.toml", () => {
    const python = readFileSync(new URL("../../scripts/sources.py", import.meta.url), "utf8")
    const names = /^FIGURES = \(([^)]*)\)/m.exec(python)![1]!.match(/\w+/g)
    expect(Object.keys(FIGURES)).toEqual(names)
  })
```

- [ ] **Step 6:** run `pnpm exec vitest run test/list.test.ts` in `report-app/`: they fail.
- [ ] **Step 7:** create `report-app/src/figures.ts`:

```ts
// The figures that every repository is expected to measure. No database and no network, so that each case can be tested.
import type { Measurement } from "./report.ts"

export type Figure = "tests" | "coverage" | "type_errors" | "lint_errors" | "secrets" | "scorecard"

/** Why a figure does not apply to a repository, as sources.toml says. */
export type NotApplicable = Readonly<Partial<Record<Figure, string>>>

/** Each with its words in a sentence and where a measurement holds it. scripts/sources.py has the same names. */
export const FIGURES: Readonly<Record<Figure, { readonly name: string; readonly of: (from: Measurement) => unknown }>> = {
  tests: { name: "tests", of: ({ quality }) => quality?.tests },
  coverage: { name: "coverage", of: ({ quality }) => quality?.coverage_pct },
  type_errors: { name: "type errors", of: ({ quality }) => quality?.type_errors },
  lint_errors: { name: "lint errors", of: ({ quality }) => quality?.lint_errors },
  secrets: { name: "secrets found", of: ({ security }) => security?.secrets_found },
  scorecard: { name: "OpenSSF Scorecard", of: ({ security }) => security?.scorecard }
}

export const isFigure = (name: string): name is Figure => Object.hasOwn(FIGURES, name)
```

  and in `report-app/src/list.ts` the optional `notApplicable` of `Listed`, read from `not_applicable`. It throws
  `sources.toml: <repo>: not_applicable ...` for what the tests name. `scripts/sources.py` already holds the sources of one
  repository to the same value, so the last one may win, as for the other fields.
- [ ] **Step 8:** describe the key at the top of `sources.toml` (optional; the six names; that the reason is public, says what
  kind of code there is, and holds no figure or detail of a private repository), and in the specs. Add the file to
  `features.toml`.
- [ ] **Step 9:** run `pnpm check` in `report-app/`, `python3.14 -m unittest discover -s scripts` and
  `python3.14 scripts/features.py` (at the same time); all pass. Commit:
  `feat(sources): a source can say which figure does not apply (#259)`

## Task 2: the app shows the figures, the gaps and the groups

**Files:**
- Modify: `report-app/src/figures.ts`, `report-app/src/model.ts`, `report-app/src/pages/repository.ts`,
  `report-app/test/model.test.ts`, `report-app/test/pages.test.ts`, `docs/specs/report-app.md`, `features.toml`, `CHANGELOG.md`,
  `docs/adr/README.md`
- Create: `report-app/test/figures.test.ts`, `docs/adr/0055-the-same-figures-for-every-repository.md`

**Interfaces, consumed:** `FIGURES`, `Figure`, `NotApplicable`, `Listed.notApplicable` of task 1.
**Produced:** in `figures.ts` `missing(from: Measurement, not?: NotApplicable): Figure[]`, `gaps(report: Report, not?: NotApplicable): Flag[]`,
`GROUPS`, `grouped(gates: ReadonlyArray<Gate>): Array<{ name: string; gates: ReadonlyArray<Gate> }>`; in `model.ts`
`Row.notApplicable?` and `flagsOf(row: Row): ReadonlyArray<Flag>`.

- [ ] **Step 1: failing tests** in `report-app/test/figures.test.ts`, with made-up data, one `it` for each of:
  - a measurement with all six gives nothing missing, also when each number is 0;
  - each of the six left out alone is the only one missing;
  - a figure that does not apply is not missing, and one that is measured all the same is not either;
  - `gaps` gives one flag per measurement with gaps, with its artifact, `{ level: "note", area: "measurement", text:
    "Expected, not measured: type errors, lint errors" }` in the order of `FIGURES`, and no `artifact` key without one;
  - `gaps` gives nothing for a report without measurements, or with an empty list;
  - each word of each group leads to its group, whatever the capitals and the signs between words (`Ruff Format`, `a-b-tests`);
  - a name with words of two groups goes to the first (`build-tests` is Tests), a word inside a longer word does not count
    (`latest`, `rebuild`), and an unknown name goes to `Other checks`;
  - `grouped` gives the six groups always, in order, also empty, and `Other checks` last and only when it holds a gate.
- [ ] **Step 2:** run them: they fail.
- [ ] **Step 3:** add to `figures.ts`:

```ts
/** The expected figures that a measurement lacks and that are not marked as not applicable. */
export const missing = (from: Measurement, not: NotApplicable = {}): Figure[] =>
  (Object.keys(FIGURES) as Figure[]).filter((figure) => FIGURES[figure].of(from) === undefined && not[figure] === undefined)

/** A flag per measurement that lacks an expected figure. The report itself does not hold these. */
export const gaps = ({ measurements = [] }: Report, not?: NotApplicable): Flag[] => measurements.flatMap((from) => {
  const lacks = missing(from, not)
  return lacks.length === 0 ? [] : [{
    level: "note", area: "measurement", text: `Expected, not measured: ${lacks.map((figure) => FIGURES[figure].name).join(", ")}`,
    ...(from.artifact === undefined ? {} : { artifact: from.artifact })
  } as const]
})

/** The groups of gates, each with the words that lead to it. General words only: this file is public. */
export const GROUPS: ReadonlyArray<{ readonly name: string; readonly words: ReadonlyArray<string> }> = [
  { name: "Tests", words: ["test", "tests", "pytest", "coverage"] },
  { name: "Types", words: ["typecheck", "types", "ty"] },
  { name: "Lint", words: ["lint", "ruff", "actionlint"] },
  { name: "Build", words: ["build"] },
  { name: "Dependencies", words: ["deps", "deptry"] },
  { name: "Features", words: ["features"] }
]
const OTHER = "Other checks"

const groupOf = ({ name }: Gate): string => {
  const words = name.toLowerCase().split(/[^a-z0-9]+/)
  return GROUPS.find((group) => group.words.some((word) => words.includes(word)))?.name ?? OTHER
}

/** The gates in their groups: each group, also an empty one, and the others only when there are any. */
export const grouped = (gates: ReadonlyArray<Gate>): Array<{ name: string; gates: ReadonlyArray<Gate> }> =>
  [...GROUPS.map(({ name }) => name), OTHER]
    .map((name) => ({ name, gates: gates.filter((gate) => groupOf(gate) === name) }))
    .filter(({ name, gates: own }) => name !== OTHER || own.length > 0)
```

- [ ] **Step 4:** run them: they pass.
- [ ] **Step 5: failing tests of the model and the pages:**
  - `model.test.ts`: the overview's attention holds the gaps after the report's own flags of the same level, also of an old
    report, and uses the list's `notApplicable`; the report's own flags are passed on unchanged and the stored report is not
    changed. The test "passes on the flags of the reports and makes none, also for a repository without a report" gets a title
    that is true now.
  - `pages.test.ts`: on a repository's page each of the six reads its value, `Does not apply: <reason>` or
    `Expected, not measured`, per artifact; a measured value wins from a reason; the other figures still read
    `Not measured`; Needs attention holds the gap; a reason is escaped; the gates are shown by group, a failed one named in its
    group with the mark, a passed one by its own name, an empty group as `Not reported`; a measurement without gates still reads
    `No gates`.
- [ ] **Step 6:** run them: they fail.
- [ ] **Step 7:** implement:
  - `model.ts`: `Row.notApplicable?` (only there when the list gives it), and

```ts
/** What needs attention of one repository: its report's flags, then the expected figures that it lacks. */
export const flagsOf = ({ report, notApplicable }: Row): ReadonlyArray<Flag> =>
  report === undefined ? [] : [...report.flags, ...gaps(report, notApplicable)]
```

    `overview` uses it for `attention`.
  - `pages/repository.ts`: the page's Needs attention uses `flagsOf(row)`. `measurement` gets the row's `notApplicable`. For the
    six figures the text of an absent value comes from the reason or is `Expected, not measured`, both muted. The row `Gates`
    has one line per group: `<strong>Tests</strong>: passed (pytest)`, or `: ❌ failed: <strong>name</strong>` and then, when
    there are any, `; passed: name`, or `: Not reported`, muted.
  - The overview's column Failed gates stays as it is.
- [ ] **Step 8:** existing tests that now see a gap: change what they expect only where the new behaviour is the reason, and never
  by weakening them. Say in the report which ones and why.
- [ ] **Step 9: documents.** In `docs/specs/report-app.md` every changed or new statement, with its tests; under the decisions that
  the gaps are only in the app and not in the summary of a repository's own run. ADR-0055 (status `Proposed`, the form of
  ADR-0054): context, decision (six figures; not applicable with a public reason; the app works it out; groups by words), the
  alternative of a new field in the report and of exact names per repository, consequences. Its row in `docs/adr/README.md`. In
  `features.toml` the new test and the ADR with the feature `report-app`. `CHANGELOG.md` under Unreleased, Added.
- [ ] **Step 10:** run `pnpm check` and `pnpm bundle` in `report-app/`, `python3.14 -m unittest discover -s scripts`,
  `python3.14 scripts/features.py` and `bash scripts/validate.sh` (independent ones at the same time); all pass. Commit:
  `feat(report-app): the same figures and groups of gates for every repository (#259)`

## After the tasks

The final review over the whole branch, one round of fixes, the removal of the design and this plan, ADR-0055 to `Accepted` in
the last commit, and the pull request with `Closes #259`.
