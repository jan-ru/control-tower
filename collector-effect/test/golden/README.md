# Golden answers from CPython

Written by Python 3.14 from `scripts/collect.py` and the standard library, so the Effect collector's tests compare
against Python without running it. Regenerate with `python3.14 collector-effect/test/golden/generate.py` from the
repository root after a change to `collect.py`'s CVSS formula.

- `cvss.json`: `collect.cvss3_score` of every CVSS v3.1 base vector.
- `json.json`: `json.loads` of each document's UTF-8 bytes: the error message, or `json.dumps` of the value, compact
  and with `indent=2`.
- `floats.json`: `repr`, `round(x, 1)`, `round(x, 2)` and `round(x)` of edge cases and random values.
