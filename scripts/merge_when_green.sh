#!/usr/bin/env bash
# Bootstrap from the remote main ref in an isolated directory. The old guard
# also calls this entry point after extracting main during the transition.
set -euo pipefail
# Main's commit as GitHub has it: no `git replace` nor graft of the clone substitutes another (#1640, R-A).
export GIT_NO_REPLACE_OBJECTS=1 GIT_GRAFT_FILE=/dev/null
# Without git's hint on grafts at each call (`GIT_GRAFT_FILE` set): the merge's output says only what it decides.
export GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=advice.graftFileDeprecated GIT_CONFIG_VALUE_0=false

if [ "${OI_MERGE_AS_MAIN:-}" = 1 ]; then
  # The legacy launcher did not pass the SHA. Resolve it from origin again.
  repo=$OI_MERGE_REPO
  rm -rf "${OI_MERGE_SELF:?}"
else
  repo=$(git -C "$(dirname "$0")" rev-parse --show-toplevel)
fi

snapshot=$(mktemp -d "${TMPDIR:-/tmp}/oi-merge-main.XXXXXX")
ref="refs/oi-merge/${snapshot##*/}"
cleanup() {
  git -C "$repo" update-ref -d "$ref" || true
  rm -rf "$snapshot"
}
trap cleanup EXIT
git -C "$repo" fetch --quiet --no-tags origin "refs/heads/main:$ref"
sha=$(git -C "$repo" rev-parse "$ref")
pins="$snapshot/pins"
git -C "$repo" ls-tree -r --name-only -z "$sha" -- tests/fixtures > "$pins"
# The receipt's reader is main's, beside main's guard (scripts/local_tests.py, receipt_of): never the candidate's.
# Every module main's guard imports, at any depth (tests/test_merge_when_green.py holds this list to its imports).
files=(scripts/pr_says.py scripts/local_tests.py scripts/ci_select.py)
while IFS= read -r -d '' path; do
  case "$path" in */VALIDATED.json) files+=("$path");; esac
done < "$pins"
# Delegate to the legacy entry point while main still uses the legacy guard.
if ! git -C "$repo" cat-file -e "$sha:scripts/merge_guard.py"; then
  unset OI_MERGE_AS_MAIN OI_MERGE_REPO OI_MERGE_SELF
  git -C "$repo" archive "$sha" scripts .github/workflows "${files[@]}" | tar -x -C "$snapshot"
  cd "$repo"
  OI_MERGE_AS_MAIN=1 OI_MERGE_REPO="$repo" OI_MERGE_SELF="$snapshot" \
    bash "$snapshot/scripts/merge_when_green.sh" "$@"
  exit
fi
# Behind main, the clone moves itself, at each merge (Vincent, 2026-12-07: « Tu me feras toi-même automatiquement. »):
# a fast-forward of a clean main to the exact commit just fetched, never over a local file, even ignored (`.env`,
# `data/`, `docs/v5/`: Opus review of #1644, C1), then one relaunch as main's wrapper. Anything else leaves it untouched.
from=$(git -C "$repo" rev-parse HEAD)
why=""
if [ "$from" != "$sha" ]; then
  branch=$(git -C "$repo" symbolic-ref -q --short HEAD || echo "a detached HEAD")
  if [ "${OI_MERGE_RELAUNCHED:-}" = 1 ]; then
    why="main moved after its one fast-forward"
  elif [ "$branch" != main ]; then
    why="the clone is on $branch, not main"
  elif [ -n "$(git -C "$repo" status --porcelain --untracked-files=no)" ]; then
    why="the clone has local changes (git -C $repo status)"
  elif ! git -C "$repo" merge-base --is-ancestor "$from" "$sha"; then
    why="the clone's main has commits main lacks"
  elif ! git -C "$repo" merge --ff-only --no-overwrite-ignore --quiet "$sha"; then
    why="git could not fast-forward it (a local file, even ignored, in the way)"
  else
    echo "merge_when_green.sh: the clone fast-forwarded from ${from:0:12} to ${sha:0:12}; relaunched as main's" >&2
    cleanup
    trap - EXIT
    OI_MERGE_RELAUNCHED=1 exec bash "$0" "$@"
  fi
fi
# Only main's own wrapper runs main's guard: an older one would extract another list of companions (the merge of
# #1642, 2026-12-07: ModuleNotFoundError). Its bytes against main's blob, before anything is extracted or run.
if [ "$(git hash-object --no-filters -- "$0")" != "$(git -C "$repo" rev-parse "$sha:scripts/merge_when_green.sh")" ]
then
  if [ "${OI_MERGE_RELAUNCHED:-}" = 1 ]; then
    why="it is still not main's after its fast-forward"
  fi
  echo "merge_when_green.sh: refused, this clone's wrapper is not main's (${sha:0:12}) and" \
    "${why:-the clone has local changes (git -C $repo status)}; nothing was changed in $repo" >&2
  exit 2
fi
if [ -n "$why" ]; then
  echo "merge_when_green.sh: the clone stays at ${from:0:12}, not fast-forwarded to ${sha:0:12}: $why" >&2
fi
git -C "$repo" archive "$sha" scripts/merge_guard.py "${files[@]}" | tar -x -C "$snapshot"
python3 "$snapshot/scripts/merge_guard.py" "$repo" "$sha" "$@"
