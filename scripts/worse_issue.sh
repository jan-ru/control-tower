#!/usr/bin/env bash
# The daily "what got worse" issue (ADR-0028): opens, updates or closes the one open issue labelled what-got-worse.
#
#   scripts/worse_issue.sh PREVIOUS_INDEX NEW_INDEX DATE [PREVIOUS_SCHEDULES NEW_SCHEDULES]
#
# With the two schedules.json files (scripts/schedules.py), a scheduled job that went from ok to failing, late or
# disabled is worse too; worse.py leaves the jobs out when either file is missing.
# Needs `gh` with a token that may write issues (GH_TOKEN), and python3. Without two indexes it does nothing: the first
# run, or a run whose index step wrote nothing, has nothing to compare.
#
# - Something got worse and no issue is open: opens one, titled with the date.
# - Something got worse and one is open: renames it to the date and replaces its body; when the list of worse lines
#   differs from the body it replaces, it also comments, so a new regression notifies and the same one does not.
# - Nothing got worse and one is open: closes it with a comment. Nothing open: does nothing.
set -euo pipefail

previous=${1:?previous index} new=${2:?new index} today=${3:?date}
jobs=()
if [ $# -ge 5 ]; then jobs=(--schedules "$4" "$5"); fi
label=what-got-worse
here=$(cd "$(dirname "$0")" && pwd)

if [ ! -f "$previous" ] || [ ! -f "$new" ]; then
  echo "No two indexes to compare."
  exit 0
fi

body=$(mktemp)
python3 "$here/worse.py" "$previous" "$new" --date "$today" ${jobs[@]+"${jobs[@]}"} > "$body"
open=$(gh issue list --label "$label" --state open --json number --jq '.[0].number // empty')

if [ -s "$body" ]; then
  title="What got worse: $today"
  if [ -n "$open" ]; then
    before=$(gh issue view "$open" --json body --jq .body | grep -F -- '- **' || true)
    gh issue edit "$open" --title "$title" --body-file "$body"
    if [ "$before" != "$(grep -F -- '- **' "$body" || true)" ]; then
      gh issue comment "$open" --body "Changed in the collection of $today; the description lists what is worse now."
    fi
    echo "Updated issue #$open."
  else
    gh label create "$label" --color B60205 --force \
      --description "Numbers that got worse in the daily collection (ADR-0028)"
    gh issue create --title "$title" --label "$label" --body-file "$body"
  fi
elif [ -n "$open" ]; then
  gh issue close "$open" --comment "Nothing got worse in the collection of $today."
else
  echo "Nothing got worse."
fi
