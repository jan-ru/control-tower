#!/usr/bin/env bash
# Checks the metrics schema and pins its rules with examples (docs/adr/0003-metrics-format-v1.md):
#   - the schema itself is a valid JSON Schema (draft 2020-12);
#   - every file in examples/valid/ validates;
#   - every file in examples/invalid/ is rejected. Each one breaks exactly one rule, named by its file name, so a
#     rule that silently stops being enforced turns this script red.
#
# Usage: scripts/validate.sh            (uses `uvx`)
#        CHECK="pipx run check-jsonschema==0.39.0" scripts/validate.sh
set -euo pipefail

cd "$(dirname "$0")/.."
read -r -a check <<<"${CHECK:-uvx check-jsonschema@0.39.0}"
schema=schema/metrics.v1.schema.json
failed=0

shopt -s nullglob
valid=(examples/valid/*.json)
invalid=(examples/invalid/*.json)
if [ "${#valid[@]}" -eq 0 ] || [ "${#invalid[@]}" -eq 0 ]; then
	echo "validate: no examples found; refusing to pass on nothing" >&2
	exit 1
fi

echo "== the schema is a valid JSON Schema"
"${check[@]}" --check-metaschema "$schema" || failed=1

echo "== examples/valid/ validates (${#valid[@]} files)"
"${check[@]}" --schemafile "$schema" "${valid[@]}" || failed=1

echo "== examples/invalid/ is rejected, one file at a time (${#invalid[@]} files)"
for file in "${invalid[@]}"; do
	if "${check[@]}" --schemafile "$schema" "$file" >/dev/null 2>&1; then
		echo "  ACCEPTED, should be rejected: $file"
		failed=1
	else
		echo "  rejected: $file"
	fi
done

if [ "$failed" -ne 0 ]; then
	echo "validate: FAILED" >&2
	exit 1
fi
echo "validate: ok"
