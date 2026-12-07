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
files=(scripts/pr_says.py scripts/local_tests.py)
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
git -C "$repo" archive "$sha" scripts/merge_guard.py "${files[@]}" | tar -x -C "$snapshot"
python3 "$snapshot/scripts/merge_guard.py" "$repo" "$sha" "$@"
