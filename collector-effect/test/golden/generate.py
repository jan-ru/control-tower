#!/usr/bin/env python3
"""Writes the golden answers in this directory (README.md). Run from the repository root with Python 3.14."""
import itertools, json, random, sys
sys.path.insert(0, "scripts")
import collect
out = "collector-effect/test/golden/"
# CVSS: every v3.1 base vector
vals = {"AV": "NALP", "AC": "LH", "PR": "NLH", "UI": "NR", "S": "UC", "C": "HLN", "I": "HLN", "A": "HLN"}
vectors = {}
for combo in itertools.product(*vals.values()):
    v = "CVSS:3.1/" + "/".join(f"{k}:{c}" for k, c in zip(vals, combo))
    vectors[v] = collect.cvss3_score(v)
json.dump(vectors, open(out + "cvss.json", "w"), indent=0, sort_keys=True)
# JSON: error messages and values, through json.loads of bytes
docs = ['', ' ', 'x', '{', '{"a"', '{"a" 1}', '{"a": }', '{"a": 1,}', '{"a": 1 "b": 2}', '[1,]', '[1 2]', '[', '"abc', '"a\\x"',
        '"\\u12"', '"\\u12G4"', '"\\ud83d\\ude0"x', '"a\tb"', '1 2', '01', '-', '-x', '1.', '1e', '1e+', 'nul', 'tru', '{"a":1}\n\n x',
        '{\n  "a": [1, 2,\n  ]\n}', '"é" x', '"😀😀" x', '﻿{}', '{"a": NaN, "b": Infinity, "c": -Infinity}', '{"a": 1, "a": 2, "b": 3, "1": 4}',
        '[1.0, 1e-05, 1E5, 0.1, 100000000000000000000000, -0.0, 1e400, 12345678901234567890, 2.5e-7, 1e16, 1e15, 123456789.123456789]',
        '"\\ud800" ', '"\\u0000\\u001f\\u007f\\u0080\\u00e9\\ud83d\\ude00\\/\\b\\f"', '[true, false, null, {}, [], ""]']
results = []
for d in docs:
    b = d.encode("utf-8")
    try:
        v = json.loads(b)
        results.append({"doc": d, "dumps": json.dumps(v), "indented": json.dumps(v, indent=2)})
    except ValueError as e:
        results.append({"doc": d, "error": str(e)})
json.dump(results, open(out + "json.json", "w"), indent=1)
# floats: repr and round
random.seed(7)
floats = [0.0, -0.0, 1.0, 0.1, 1e-5, 1e-4, 1e16, 1e15, 123.456, 2.5, 0.25, 0.35, 0.45, 1.25, -0.25, 24.0, 7.5, 9.8, 1/3, 2/3, 1e22, 5e-324, 1.7976931348623157e308]
floats += [random.uniform(-1000, 1000) for _ in range(300)] + [random.randint(-4000, 4000) / 4 for _ in range(200)] + [random.randint(0, 10**6) / 3600 for _ in range(300)]
json.dump([{"x": repr(x), "repr": repr(x), "round1": repr(round(x, 1)), "round2": repr(round(x, 2)), "round0": round(x)} for x in floats], open(out + "floats.json", "w"), indent=0)
