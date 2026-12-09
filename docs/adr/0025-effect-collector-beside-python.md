---
status: Proposed
date: 2026-12-09
decision-makers: Jan-Ru Muller (sole maintainer)
---
# ADR-0025: Build an Effect-TS collector beside `collect.py`, prove it writes the same files, and choose one by measurement

- **Proposed:** 2026-12-09
- **Component:** [`collector-effect/`](../../collector-effect/README.md), [`scripts/collect.py`](../../scripts/collect.py)
  (unchanged); spec: [Effect collector](../specs/collector-effect.md)
- **Related:** [ADR-0002](0002-pull-metrics-do-not-push.md) (what the collector does),
  [ADR-0012](0012-github-config-as-code.md) (github-config, the first Effect code here), control-tower#38 (the Rust
  port, measured and removed)

## Context

The maintainer wants to know whether part of control-tower is better written in Effect-TS than in Python, and to
decide by comparing two working versions rather than by argument. The collector is the part where Effect's strengths
apply: it is concurrent HTTP and file I/O with errors that must not stop the other sources. It also has a measured
baseline (17.7 s live, 5 runs, 2026-12-07) and a parity method from the Rust trial in #38: both collectors answer
from the same recorded GitHub and OSV, and every file they write is compared byte for byte.

## Decision

1. **The Effect collector lives beside the Python one, in `collector-effect/`**, its own pnpm package set up as
   github-config is (Effect 4.2.0, TypeScript 7, `@effect/tsgo`, Node 22 running the `.ts` files directly, no build).
   `scripts/collect.py` and `collect.yml` do not change; the daily run stays on Python until a decision says otherwise.
2. **It is a port, not a redesign.** Same decisions, same files, same summary and exit codes, so the comparison is of
   the implementation alone. Where JavaScript differs from Python in what shows in a file (float and integer
   layout, key order, escapes, `round()` ties, string order, JSON error messages), the port reproduces Python
   (`PyJson.ts`, `Py.ts`), checked against answers written by CPython.
3. **Parity is checked, not assumed.** `collector-effect/parity/` revives #38's harness with the Effect collector as
   the candidate: eleven scenarios from `scripts/test_collect.py`'s fakes, a recorded run of the real sources, and a
   live run. The scenarios run in CI on every change to either collector.
4. **The benchmark is live and in CI**, as #38's was: hyperfine, one warm-up and five runs each, against the real
   GitHub and OSV on a copy of the history branch, with `METRICS_READ_TOKEN`. A cloud session cannot reach
   `api.osv.dev`, so numbers from one are not the benchmark.
5. **The choice is the maintainer's, after the benchmark and a review of both**: performance, the parity result, and
   the quality of each (readability, typed errors, tests, what a change costs). Then either `collector-effect/` is
   deleted, or a later ADR moves the daily run to it and deletes `collect.py`'s port of what it replaces. Not both
   kept: two collectors to maintain is the outcome #38 rejected.

## Consequences

- Good: the comparison is fair by construction: same inputs, same outputs, same schema checker (`check-jsonschema`
  through `CHECK`, in both).
- Good: the parity harness catches a divergence in either collector while both exist.
- Bad: two collectors exist until the decision, and a change to `collect.py` meanwhile has to be ported, or the
  scenarios fail. The trial should be short.
- Bad: reproducing Python's JSON and number formatting is code the Effect collector would not need on its own; if it
  is kept, the files' format could be relaxed in a later step (with `report.py` and the browser reading either).
- Neutral: Node's start-up (about 0.5 s with Effect loaded) is part of the measured time, as Python's is.
