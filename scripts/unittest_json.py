"""Run the scripts' unittest suite, as `python3 -m unittest discover -s scripts` does, and write its counts as JSON.

control-tower's metrics workflow (.github/workflows/metrics.yml) runs it under coverage.py, and scripts/self_metrics.py
reads what it writes: {"passed": N, "failed": N, "skipped": N}. A failure or an error counts as failed, as does an
unexpected success; an expected failure counts as none of them.

Usage: python3 scripts/unittest_json.py OUT.json. Exits 1 when the suite fails, after writing OUT.json.

Standard library only, Python 3.11+.
"""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path


def counts(result: unittest.TestResult) -> dict[str, int]:
    failed = len(result.failures) + len(result.errors) + len(result.unexpectedSuccesses)
    skipped = len(result.skipped)
    return {"passed": result.testsRun - failed - skipped - len(result.expectedFailures), "failed": failed, "skipped": skipped}


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print("usage: unittest_json.py OUT.json", file=sys.stderr)
        return 2
    suite = unittest.defaultTestLoader.discover(str(Path(__file__).resolve().parent))
    result = unittest.TextTestRunner(verbosity=1).run(suite)
    out = Path(argv[1])
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(counts(result)) + "\n", encoding="utf-8")
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
