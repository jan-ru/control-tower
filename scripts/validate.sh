#!/usr/bin/env bash
# Checks both formats' schemas and pins their rules with examples: the metrics format (docs/adr/0003-metrics-format-v1.md,
# examples/) and the report format (docs/adr/0051-the-report-format-version-1.md, examples/report/). For each:
#   - the schema itself is a valid JSON Schema (draft 2020-12);
#   - every file in its valid/ validates;
#   - every file in its invalid/ is rejected. Each one breaks exactly one rule, named by its file name, so a rule that
#     silently stops being enforced turns this script red.
#
# Usage: scripts/validate.sh            (uses `uvx`)
#        CHECK="pipx run check-jsonschema==0.40.0" scripts/validate.sh
set -euo pipefail

cd "$(dirname "$0")/.."
read -r -a check <<<"${CHECK:-uvx check-jsonschema@0.40.0}"
failed=0
shopt -s nullglob

# check_format SCHEMA EXAMPLES: EXAMPLES holds valid/ and invalid/.
check_format() {
	local schema=$1 examples=$2 file
	local valid=("$examples"/valid/*.json) invalid=("$examples"/invalid/*.json)
	if [ "${#valid[@]}" -eq 0 ] || [ "${#invalid[@]}" -eq 0 ]; then
		echo "validate: no examples found in $examples/valid/ or $examples/invalid/; refusing to pass on nothing" >&2
		exit 1
	fi

	echo "== $schema is a valid JSON Schema"
	"${check[@]}" --check-metaschema "$schema" || failed=1

	echo "== $examples/valid/ validates (${#valid[@]} files)"
	"${check[@]}" --schemafile "$schema" "${valid[@]}" || failed=1

	echo "== $examples/invalid/ is rejected, one file at a time (${#invalid[@]} files)"
	for file in "${invalid[@]}"; do
		if "${check[@]}" --schemafile "$schema" "$file" >/dev/null 2>&1; then
			echo "  ACCEPTED, should be rejected: $file"
			failed=1
		else
			echo "  rejected: $file"
		fi
	done
}

check_format schema/metrics.v1.schema.json examples
check_format schema/report.v1.schema.json examples/report

if [ "$failed" -ne 0 ]; then
	echo "validate: FAILED" >&2
	exit 1
fi
echo "validate: ok"
