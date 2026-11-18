#!/usr/bin/env bash
# MERGE A PR ONCE ITS CI IS GREEN ON ITS FINAL HEAD — the one path every autonomous merge takes (docs/LIVRAISON.md,
# « Merger »). The repository requires a branch up to date with main: when several PRs move in parallel, each merge
# leaves the others behind. Waiting for the CI and then merging a branch that fell behind failed four times on
# 2026-11-16/17 (#1364, #1369, #1377, #1378). So, in a loop: update the branch if it is behind, wait for the `tests`
# workflow on THAT head, re-run the browser journeys once if only they failed (their known flakiness), merge; if main
# moved in between, start again. Never --admin, never a bypass: a red `tests` stops here and says so.
#
#   scripts/merge_when_green.sh <pr-number> [max-rounds, default 5]
set -uo pipefail
PR="${1:?usage: merge_when_green.sh <pr-number> [max-rounds]}"
ROUNDS="${2:-5}"
head_of() { gh pr view "$PR" --json headRefOid -q .headRefOid; }
branch=$(gh pr view "$PR" --json headRefName -q .headRefName)
base=$(gh pr view "$PR" --json baseRefName -q .baseRefName)

for round in $(seq 1 "$ROUNDS"); do
  state=$(gh pr view "$PR" --json state -q .state)
  [ "$state" = MERGED ] && { echo "PR #$PR: merged"; exit 0; }
  [ "$state" != OPEN ] && { echo "PR #$PR: $state — nothing to merge"; exit 1; }
  # UP TO DATE, FROM GIT ITSELF — never from `mergeStateStatus`: right after another merge GitHub reports it UNKNOWN
  # for a while, the update was skipped, and a stale head was judged and its journeys re-run for nothing (#1396–#1400,
  # 2026-11-18). A head that does not contain its base's tip is updated, and a refused update stops here.
  head=$(head_of)
  behind=$(gh api "repos/{owner}/{repo}/compare/${base}...${head}" -q .behind_by)
  if [ "$behind" != 0 ]; then
    if ! out=$(gh pr update-branch "$PR" 2>&1); then
      echo "PR #$PR: ${head:0:8} is $behind commit(s) behind $base and the update was refused — not merged"; echo "$out"
      exit 1
    fi
    echo "round $round: branch updated with $base (it was $behind behind)"
    for _ in $(seq 1 12); do [ "$(head_of)" != "$head" ] && break; sleep 10; done
    [ "$(head_of)" = "$head" ] && { echo "PR #$PR: the update did not move the head — not merged"; exit 1; }
    continue
  fi
  echo "round $round: waiting for the tests workflow on ${head:0:8}"
  until [ -n "$(gh run list --branch "$branch" --limit 5 --json headSha,status,workflowName \
        -q ".[] | select(.headSha==\"$head\" and .status==\"completed\" and .workflowName==\"tests\") | .headSha")" ]; do
    sleep 30
    [ "$(head_of)" != "$head" ] && continue 2          # the head moved under us: start the round again
  done
  run=$(gh run list --branch "$branch" --limit 5 --json databaseId,headSha,workflowName \
        -q ".[] | select(.headSha==\"$head\" and .workflowName==\"tests\") | .databaseId" | head -1)
  checks=$(gh pr checks "$PR" 2>/dev/null)
  if ! grep -qE "^tests\s+pass" <<<"$checks"; then
    echo "PR #$PR: tests failed on ${head:0:8} — not merged"; echo "$checks"; exit 1
  fi
  if ! grep -qE "^journeys\s+pass" <<<"$checks"; then
    echo "round $round: journeys failed — one re-run of the same head (their known flakiness)"
    gh run rerun "$run" --failed >/dev/null; sleep 20
    until [ "$(gh run view "$run" --json status -q .status)" = completed ]; do sleep 30; done
    checks=$(gh pr checks "$PR" 2>/dev/null)
    grep -qE "^journeys\s+pass" <<<"$checks" || { echo "PR #$PR: journeys failed twice on ${head:0:8} — not merged"; echo "$checks"; exit 1; }
  fi
  if gh pr merge "$PR" --merge >/dev/null 2>&1; then echo "PR #$PR: merged at ${head:0:8}"; exit 0; fi
  echo "round $round: merge refused ($(gh pr view "$PR" --json mergeStateStatus -q .mergeStateStatus)) — again"
done
echo "PR #$PR: not merged after $ROUNDS rounds"; exit 1
