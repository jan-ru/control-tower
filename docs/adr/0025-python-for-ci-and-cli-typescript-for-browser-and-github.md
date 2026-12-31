---
status: Accepted
date: 2026-12-09
decision-makers: Jan-Ru Muller (sole maintainer)
---
# ADR-0025: Python for CI and the command line; JavaScript only in the browser, TypeScript only in github-config

- **Proposed:** 2026-12-09, with the Effect collector trial in #68.
- **Accepted:** 2026-12-09, by the maintainer, after the Effect collector trial in #68.
- **Component:** the whole repository: [`scripts/`](../../scripts), [`browser/`](../../browser),
  [`github-config/`](../../github-config/README.md)
- **Related:** [ADR-0012](0012-github-config-as-code.md) (github-config, TypeScript, Effect and Alchemy),
  [ADR-0018](0018-ct-cli.md) (`ct` in Python), [ADR-0021](0021-static-browser.md) (the browser in plain JavaScript),
  control-tower#38 (the Rust collector, measured and removed), control-tower#68 (the Effect collector, measured and
  removed)

## Context

control-tower is already written in two languages, and the question was whether that is an accident or the right
shape. Judged by what each part does rather than by language:

- **The data pipeline and its command line** (`collect.py`, `index.py`, `dependencies.py`, `features.py`,
  `report.py`, `ct.py`) are batch jobs: fetch over HTTP, parse files, write JSON and Markdown, run by a schedule or a
  pull request. Other repositories' CI runs `features.py` from a checkout of this one.
- **The browser** runs in a web page, so it has to be JavaScript.
- **github-config** drives Alchemy, which is a TypeScript tool.

To test this on evidence, #68 ported the collector, the part where Effect's strengths apply most (concurrent I/O,
errors that must not stop other sources), to Effect 4.2 beside `collect.py`, at commit
[`a5bdb17`](https://github.com/jan-ru/control-tower/commit/a5bdb176dc19be5c2403b7b1060f0d099f16415e). It wrote the
same files byte for byte: 11 of 11 parity scenarios, a recorded real run and a live run
([CI run](https://github.com/jan-ru/control-tower/actions/runs/48370347478)). The results:

| Measure | Python (`collect.py`) | Effect |
|---|---|---|
| Live run, hyperfine, 5 runs (CI) | 17.3 s ± 1.0 | 18.5 s ± 2.5 (within noise) |
| CPU time | 1.8 s | 0.46 s |
| Security review | no findings | no findings |
| Size (code lines) | **857** | 1,424 |
| Tests: coverage, mutants killed | **94 %, 10 of 12** | 92 %, 9 of 12 |
| Runtime dependencies | **0** | 15 packages |
| Highest cyclomatic complexity | 32 | **18** |
| Type safety | pyright strict: 574 errors | **tsc strict: 0, typed errors** |
| Cost of a same change | tie | tie |
| Blind readability review | 36 of 60 | **43 of 60** |

The six measured criteria (size, tests, runtime dependencies, highest complexity, type safety and the cost of a
same change) weighed equally, and the code that copies Python's output (`PyJson.ts`, `Py.ts`) was not
counted against Effect. Python won three (size, tests, dependencies), Effect two (complexity, type safety), and one
was a tie. Speed was equal: the run waits on the network. Two rows are shown but not counted, and Effect led on
both: CPU time, because the run waits on the network and wall-clock speed is the measure; and the blind
readability review, a judgement rather than a measurement. So the Effect collector was better written in places but
bought no capability, and it would have added a toolchain, a lockfile and 15 runtime packages to the part of the
repository that has none.

## Decision

1. **Code that runs in CI or on the command line is Python 3.14, standard library only.** That is the pipeline, its
   checks and `ct`. A new script joins it; it does not start a second language.
2. **TypeScript is used only where the platform needs it**: the browser (plain JavaScript, no build, ADR-0021) and
   github-config (TypeScript, Effect and Alchemy, its own pnpm package, ADR-0012).
3. **A port of Python code into another language is not kept beside it.** Where a page must show what `ct` shows, the
   browser ports the views and a test compares the two (ADR-0021). That is the one port, and it exists because a page
   cannot run Python.
4. **The Effect collector is removed.** Its code stays reachable at `a5bdb17` and in #68.
5. **Moving a part across the line needs a new ADR** that supersedes this one, with a measured reason in the shape of
   #38 and #68: the same outputs, and a comparison on speed, security and the six measured criteria above.

## Considered options

- **All Effect-TS.** The browser and `ct` could share types and code instead of a tested port. Not taken: that gain
  is narrow, it means rewriting the whole pipeline, and the trial showed no gain in speed and a loss in size, tests and
  dependencies.
- **All Python.** Not possible: a web page runs JavaScript, and Alchemy is TypeScript.
- **Keep both collectors.** Rejected, as in #38: two implementations of one job to maintain.

## Consequences

- Good: one rule answers "which language?" for any new part, and the pipeline keeps zero runtime dependencies.
- Good: the trial's numbers are kept here, so the question need not be re-run without a new reason.
- Bad: the pipeline keeps Python's weaker typing (pyright strict reports 574 errors in `collect.py`); stricter typing
  there is a separate piece of work, not a reason to change language.
- Bad: the `ct` views stay ported by hand to `browser/ct.js`, guarded by `scripts/test_browser.py`.

## Amended, 2026-12-31: TypeScript for Cloudflare Workers too ([ADR-0052](0052-the-receiver-and-the-report-app.md))

Point 2: TypeScript is also used for the receiver of the daily reports and the report app, two Cloudflare Workers in
`report-app/`, with their own pnpm package. They are a new part and not a port, so point 5 does not apply to them. The
rest of this ADR is unchanged.
