#!/usr/bin/env bash
# ASK FOR THE CI OF A PR, ONCE PER HEAD (CI budget, lot 2, CADRAGE-r3 §2.5). `tests.yml` runs only when a PR turns ready
# (`ready_for_review`): a push runs nothing and leaves the required check `tests` absent on the new head. This asks for
# the head as it is now: when a run of `tests.yml` already exists for that SHA — queued, running or finished — it says so
# and asks nothing (two requests of one SHA: one run); otherwise it turns the PR into a draft and back to ready, which
# runs the suite on that head. A run red on A, a fix B pushed: a new request, one run on B. `merge_when_green.sh` asks on
# the final head it merges (main moved: the updated head is another head). A list of runs that cannot be read asks
# nothing and fails: an absence is proven, never inferred from a failure.
#
#   scripts/ci_ask.sh <pr-number>
set -uo pipefail
PR="${1:-}"
[ -n "$PR" ] || { echo "usage: ci_ask.sh <pr-number>"; exit 2; }
head=$(gh pr view "$PR" --json headRefOid -q .headRefOid 2>/dev/null)
[[ "$head" =~ ^[0-9a-f]{40}$ ]] || { echo "PR #$PR: its head could not be read — nothing asked"; exit 1; }
if ! runs=$(gh run list --workflow tests.yml --commit "$head" --limit 20 --json databaseId,status,conclusion,event 2>/dev/null); then
  echo "PR #$PR: the runs of ${head:0:8} could not be read — nothing asked"; exit 1
fi
if ! seen=$(python3 -c 'import json, sys
runs = json.loads(sys.argv[1])
print("; ".join("run %s %s" % (r["databaseId"], r.get("conclusion") or r.get("status")) for r in runs))' "$runs" 2>/dev/null); then
  echo "PR #$PR: the runs of ${head:0:8} could not be read — nothing asked"; exit 1
fi
if [ -n "$seen" ]; then
  echo "PR #$PR: tests already asked on ${head:0:8} ($seen) — nothing asked"
  exit 0
fi
draft=$(gh pr view "$PR" --json isDraft -q .isDraft 2>/dev/null)
if [ "$draft" = false ]; then
  gh pr ready "$PR" --undo >/dev/null || { echo "PR #$PR: could not be turned into a draft — nothing asked"; exit 1; }
elif [ "$draft" != true ]; then
  echo "PR #$PR: its state could not be read — nothing asked"; exit 1
fi
gh pr ready "$PR" >/dev/null || { echo "PR #$PR: could not be made ready — the CI of ${head:0:8} was NOT asked"; exit 1; }
echo "PR #$PR: tests asked on ${head:0:8}"
