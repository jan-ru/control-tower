# The Python package `effect` for the Python repositories

Whether [python-effect/effect](https://github.com/python-effect/effect) (PyPI `effect`, sometimes called pyeffect)
fits the system's Python repositories and would benefit them. It is a library for writing side effects as data:
code builds *intents*, and a dispatcher performs them.

**Status:** research, measured 2026-12-14. Commits: control-tower `b6a62ccc`, finance-tools `41b1b3f7`, cap-tools
`a5167d07`, businessglossary `4d716c6f`, syncdb `7ead7f44`, phd-research `450f95db`, .github `9dcb1696`. Nothing
here is built.

**Verdict: do not adopt.** The package is unmaintained, it has no type annotations, and nothing in the
repositories uses the pattern it serves. To keep pure logic apart from I/O, write the I/O at the edges in plain
typed Python. To get typed error and effect containers, look at
[`returns`](https://github.com/dry-python/returns) (dry-python), which is maintained and typed. Its fit with
Python 3.14 and ty was not checked here.

Not to be confused with **Effect**, the TypeScript library (`effect` 4.2.0 on npm), which control-tower's
`github-config/` already uses ([ADR-0012](../adr/0012-github-config-as-code.md)). They are unrelated.

## The package

| Point | Fact |
|---|---|
| Maintenance | Last release 1.1.0, 2019-11-24. Last commit 2022-06-26, a README edit. 11 open issues. Not archived. |
| Python support | `setup.py` sets no `python_requires`, and CI (`.travis.yml`) was set up for Python 3.6, 3.7, 3.8 and PyPy3. Nothing declares or tests 3.14, the floor of every Python repository here. |
| Types | No type annotations and no `py.typed`. ty treats its values as untyped, and the generator-based `@do` notation hides types anyway. Every repository that type-checks uses ty. |
| Dependencies and licence | `attrs` only; MIT. |
| Model | Effects are performed through its own dispatcher (`sync_perform`), with threads or its own parallel performers. Asyncio, httpx and FastAPI code would have to be adapted to it. |

## Per repository

| Repository | Its Python | Fit | Benefit |
|---|---|---|---|
| finance-tools | 2,076 files: polars, pydantic, duckdb, FastAPI, async httpx (100 files with `async def`); ty | Poor | Low. It would sit between the code and its async stack, and add untyped code to a codebase that passes ty. |
| cap-tools (duck_ui5) | 18 files: batch scripts from Excel to DuckDB through pandas and pyarrow; ty | Poor | None. Straight batch scripts with little I/O to orchestrate. |
| businessglossary | 24 files: pydantic and pyyaml; ty | Poor | None. Data modelling, not effect handling. |
| control-tower | 20 standard-library scripts (index, metrics, report), unit-tested | Poor | None. Already small and testable without it. |
| syncdb | About 313 KB of Python on GitHub; not read, as the local copy is not a git checkout | Not assessed | Not assessed. |
| phd-research | Mostly TeX, about 127 KB of Python | Poor | Unlikely. Research scripts. |
| .github | About 39 KB of Python: shared workflow tooling | Poor | None. CI glue. |

## How this was measured

- The package: PyPI's JSON API (`pypi.org/pypi/effect/json`), the GitHub API for the repository and its commits,
  and its `setup.py` and `.travis.yml` on the default branch.
- The repositories: the checked-out `main` of control-tower, finance-tools, cap-tools and businessglossary
  (`git ls-files '*.py'`, `git grep` for `async def` and for imports); GitHub's language figures for syncdb,
  phd-research and .github.

## Revisit when

- `effect` makes a release that declares Python 3.14 and ships types, or
- a repository needs side effects described as data, for example to test long I/O workflows without mocks.
