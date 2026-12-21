#!/usr/bin/env bash
# The daily run's collection step (docs/specs/collector.md, "The daily run"): runs the collection scripts on the history
# worktree, commits and pushes what they wrote, and only then fails when one of them failed.
#
#   scripts/collect_and_commit.sh HISTORY
#
# HISTORY is the checked-out history branch, with an origin to push to. The scripts beside this one run in order:
# collect.py, schedules.py, availability.py, dependencies.py, index.py, report.py, third_party.py. Each failure is remembered rather
# than stopping the step (the last failing status is kept), so the later scripts still run and the day's data is
# committed and pushed before the step fails with that status (#145, #150). For the what-got-worse step (ADR-0028), the
# index from before index.py is copied to $RUNNER_TEMP/previous-index.json and schedules.json from before schedules.py
# to $RUNNER_TEMP/previous-schedules.json (#157). REPORT.md, when written, is appended to $GITHUB_STEP_SUMMARY. The
# collection scripts read GH_TOKEN and CHECK from the environment.
#
# Run by .github/workflows/collect.yml under `bash -e`; tested by scripts/test_collect_and_commit.py.
set -e

history=${1:?history worktree}
here=$(cd "$(dirname "$0")" && pwd)
runner_temp=${RUNNER_TEMP:?RUNNER_TEMP}
summary=${GITHUB_STEP_SUMMARY:-/dev/null}

status=0
python3 "$here/collect.py" "$history" || status=$?
if [ -f "$history/schedules.json" ]; then cp "$history/schedules.json" "$runner_temp/previous-schedules.json"; fi
python3 "$here/schedules.py" "$history" || status=$?
python3 "$here/availability.py" "$history" || status=$?
python3 "$here/dependencies.py" "$history" || status=$?
if [ -f "$history/index.json" ]; then cp "$history/index.json" "$runner_temp/previous-index.json"; fi
python3 "$here/index.py" "$history" || status=$?
python3 "$here/report.py" "$history" || status=$?
python3 "$here/third_party.py" "$history" || status=$?
if [ -f "$history/REPORT.md" ]; then cat "$history/REPORT.md" >> "$summary"; fi
cd "$history"
git add -A
if git diff --cached --quiet; then
  echo "Nothing new to commit."
else
  new=$(( $(git diff --cached --name-only -- '*/*/*/*.json' | wc -l) )) # macOS' wc pads the number
  if [ "$new" -eq 0 ]; then message="report: refreshed"; else message="collect: $new new measurement(s)"; fi
  git -c user.name='github-actions[bot]' -c user.email='41898282+github-actions[bot]@users.noreply.github.com' \
    commit -q -m "$message"
  git push origin history
fi
exit "$status"
