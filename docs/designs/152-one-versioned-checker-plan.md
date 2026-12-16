# Plan: one versioned checker (#152)

Design: [152-one-versioned-checker.md](152-one-versioned-checker.md), approved by the owner 2026-12-16.

## In this pull request (control-tower)

1. `features.py`: a statement that neither cites a test nor says `untested` fails; the `untested` ratchet in
   `features.toml`; `specs` globs for specs no feature links (`!` excludes, `README.md` never a spec). Tests first in
   `scripts/test_features.py`.
2. `action.yml` at the root: setup-python 3.14, then `features.py --root`. `validate.yml` runs the check through
   `uses: ./`, so every change exercises the action.
3. ADR-0038 (Proposed; Accepted in the last commit before the merge), the spec `docs/specs/feature-registry.md`,
   `features.toml` registration.
4. Remove this plan and the design before the merge.

## After the merge

5. Tag the merge commit `2026.12.DD` and publish a GitHub release (the owner's go-ahead: it is outward-facing).
6. One pull request per consumer, each pinning `jan-ru/control-tower@<sha> # <tag>`:
   - infra: replace the three steps; add a Dependabot `github-actions` entry.
   - businessglossary: replace the steps (it runs `uv run --no-project python`; the action brings its own Python).
   - my-svelte-app: replace the steps; `untested = 1`.
   - cap-tools: replace the steps; `untested = 2`.
   - finance-tools: add the step to the `Repo guards` job, `specs` and `untested = 2` in `features.toml`, delete
     `feature_registry.py`, `spec_citations.py` and its baseline, and a finance-tools ADR for the #1115 exception.
   - a-bos-effect: `features.toml`, citations rewritten to `file::describe::test`, `SpecCitations.test.ts` deleted, the
     step in CI.
7. Close #152 when the last consumer has merged.
