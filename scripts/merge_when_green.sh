#!/usr/bin/env bash
# MERGE A PR ONCE ITS CI IS GREEN ON ITS FINAL HEAD — the one path every merge takes (skill `livraison`, §5; a
# `gh pr merge` by hand is a deny rule of .claude/settings.json). The repository requires a branch up to date with main: when several PRs move in parallel, each merge
# leaves the others behind. Waiting for the CI and then merging a branch that fell behind failed four times on
# 2026-11-16/17 (#1364, #1369, #1377, #1378). So, in a loop: update the branch if it is behind, wait for the `tests`
# workflow on THAT head, require green browser journeys when selected, merge; if main
# moved in between, start again. Never --admin, never a bypass: a red `tests` stops here and says so.
#
#   scripts/merge_when_green.sh <pr-number> [max-rounds, default 5] [--alone "<reason>"] [--repairs-night "<reason>"]
#                               [--ratified "<Vincent's words>" --ratified-head <the head he saw>]
set -uo pipefail
# THE SCRIPT THAT JUDGES IS MAIN'S (second security review of this lot): a branch that changed this script, or the
# gate it runs, must never be judged by its own copy. At start — unless it already is main's copy — main is fetched
# by its ref (`refs/heads/main`, into a ref of this run, never a remote-tracking ref that may be stale), its `scripts/`,
# workflows and the VALIDATED.json of its reference folders are extracted to a temporary folder, and that copy runs with the same arguments. A failed fetch or
# extraction refuses: fail closed. The marker is a guard against error, not against an agent that sets it on purpose
# (CLAUDE.md, « Ce qui revient à Vincent »: these guardrails catch mistakes and drift).
if [ "${OI_MERGE_AS_MAIN:-}" != 1 ]; then
  repo=$(git -C "$(dirname "$0")" rev-parse --show-toplevel 2>/dev/null) || { echo "not merged — no repository here"; exit 1; }
  self=$(mktemp -d "${TMPDIR:-/tmp}/oi-merge-main.XXXXXX")
  #: A REF OF ITS OWN (adversarial pass on this script): FETCH_HEAD is shared by every fetch of the worktree, and another
  #: fetch between the two lines would hand over another branch's scripts; main's validated folders come with it
  ref="refs/oi-merge/main-$$"
  if ! git -C "$repo" fetch -q origin "+refs/heads/main:$ref" 2>/dev/null \
     || ! pins=$(git -C "$repo" ls-tree -r --name-only "$ref" -- tests/fixtures 2>/dev/null) \
     || ! git -C "$repo" archive "$ref" scripts .github/workflows $(grep '/VALIDATED\.json$' <<<"$pins") 2>/dev/null \
          | tar -x -C "$self" 2>/dev/null \
     || [ ! -s "$self/scripts/merge_when_green.sh" ]; then
    git -C "$repo" update-ref -d "$ref" 2>/dev/null
    rm -rf "$self"; echo "not merged — main could not be fetched (refs/heads/main): the merge runs main's script only"
    exit 1
  fi
  git -C "$repo" update-ref -d "$ref" 2>/dev/null
  OI_MERGE_AS_MAIN=1 OI_MERGE_REPO="$repo" OI_MERGE_SELF="$self" exec bash "$self/scripts/merge_when_green.sh" "$@"
fi
trap 'rm -rf "${OI_MERGE_SELF:-}"' EXIT                 # main's copy, removed however this ends
ALONE=""
REPAIRS=""
RATIFIED=""
RATIFIED_HEAD=""
args=()
while [ $# -gt 0 ]; do
  case "$1" in
    --repairs-night) REPAIRS="${2:-}"; [ -n "$REPAIRS" ] || { echo "--repairs-night needs its reason"; exit 2; }; shift 2 ;;
    --repairs-night=*) REPAIRS="${1#--repairs-night=}"; [ -n "$REPAIRS" ] || { echo "--repairs-night needs its reason"; exit 2; }; shift ;;
    --ratified-head) RATIFIED_HEAD="${2:-}"; shift 2 ;;
    --ratified-head=*) RATIFIED_HEAD="${1#--ratified-head=}"; shift ;;
    --ratified) RATIFIED="${2:-}"; [ -n "$RATIFIED" ] || { echo "--ratified needs Vincent's words"; exit 2; }; shift 2 ;;
    --ratified=*) RATIFIED="${1#--ratified=}"; [ -n "$RATIFIED" ] || { echo "--ratified needs Vincent's words"; exit 2; }; shift ;;
    --alone) ALONE="${2:-}"; [ -n "$ALONE" ] || { echo "--alone needs its reason: --alone \"<reason>\""; exit 2; }; shift 2 ;;
    --alone=*) ALONE="${1#--alone=}"; [ -n "$ALONE" ] || { echo "--alone needs its reason"; exit 2; }; shift ;;
    *) args+=("$1"); shift ;;
  esac
done
#: HIS WORDS NAME THE HEAD HE SAW (second adversarial pass): read from him, never from the PR when the script starts
if [ -n "$RATIFIED" ] && ! [[ "$RATIFIED_HEAD" =~ ^[0-9a-f]{40}$ ]]; then
  echo "--ratified needs --ratified-head <the full sha of the head he saw>"; exit 2
fi
PR="${args[0]:-}"
[ -n "$PR" ] || { echo "usage: merge_when_green.sh <pr-number> [max-rounds] [--alone \"<reason>\"]"; exit 2; }
ROUNDS="${args[1]:-5}"
head_of() { gh pr view "$PR" --json headRefOid -q .headRefOid; }
branch=$(gh pr view "$PR" --json headRefName -q .headRefName)
base=$(gh pr view "$PR" --json baseRefName -q .baseRefName)

# ONE LOT, ONE MERGE (rule #1482; Vincent, 2026-11-25: « Nous avons à plusieurs reprises ancré les bons process pour
# rester agiles. Et régulièrement on perd tous ce que nous avions amélioré »): successive merges of PRs ready together
# made each one behind main and re-paid its CI. A PR is not merged alone while ANOTHER is ready — open, not a draft, on
# the same base, without `stop` or `checkpoint` (which keep it from merging now), and
# either its newest `tests` check on its head concluded SUCCESS (the check the ruleset requires: it could merge now,
# and would re-run its CI behind this merge), or it changes a file this PR changes (they are one lot: they conflict or
# are judged together). A PR still running or red on other files is not ready: waiting on it would hold an urgent fix
# for nothing. Exempt: an integration PR (branch `integration/…`), the one that merges them all; `--alone "<reason>"`,
# a true emergency, its reason said in the report. A list that cannot be read refuses: an absence is proven, never
# inferred from a failure.
ready_with() {
  local mine open
  mine=$(gh pr view "$PR" --json files 2>/dev/null) || return 2
  open=$(gh pr list --state open --base "$base" --limit 200 \
           --json number,isDraft,labels,headRefName,files,statusCheckRollup 2>/dev/null) || return 2
  python3 - "$PR" "$mine" "$open" <<'PY'
import json, sys
pr, mine, open_ = int(sys.argv[1]), json.loads(sys.argv[2]), json.loads(sys.argv[3])
ours = {f["path"] for f in mine["files"]}
for p in open_:
    if p["number"] == pr or p["isDraft"] or {l["name"] for l in p["labels"]} & {"stop", "checkpoint"}:
        continue
    runs = sorted((c for c in p["statusCheckRollup"] if c.get("name") == "tests"), key=lambda c: c.get("startedAt") or "")
    shared = sorted(ours & {f["path"] for f in p["files"]})
    why = (["CI green"] if runs and runs[-1].get("conclusion") == "SUCCESS" else []) + (
        [f"shares {', '.join(shared[:3])}{' …' if len(shared) > 3 else ''}"] if shared else [])
    if why:
        print(f"#{p['number']} ({p['headRefName']}: {'; '.join(why)})")
PY
}
alone_or_refused() {
  [ -n "$ALONE" ] && return 0
  case "$branch" in integration/*) return 0 ;; esac
  local others
  if ! others=$(ready_with); then
    echo "PR #$PR: the open PRs could not be read — not merged (an absence is proven, never inferred from a failure)"
    exit 1
  fi
  [ -z "$others" ] && return 0
  echo "PR #$PR: not merged alone — other PR(s) ready:"
  echo "$others" | sed 's/^/  /'
  echo "build one integration branch (integration/<lot>) merging them all: one CI, one merge (rule #1482)"
  echo "(a true emergency only: --alone \"<reason>\", said in the report)"
  exit 1
}
# Same base policy and immutable Git diff as CI. A stale or unreadable diff keeps the full lane.
delivery_lane() {
  local head_sha="$1" base_sha policy lane
  if [ "$base" = main ] && [[ "$head_sha" =~ ^[0-9a-f]{40}$ ]] &&
     base_sha=$(gh pr view "$PR" --json baseRefOid -q .baseRefOid) && [[ "$base_sha" =~ ^[0-9a-f]{40}$ ]] &&
     { git -C "$OI_MERGE_REPO" cat-file -e "$base_sha^{commit}" 2>/dev/null &&
       git -C "$OI_MERGE_REPO" cat-file -e "$head_sha^{commit}" 2>/dev/null ||
       git -C "$OI_MERGE_REPO" fetch -q origin "$base_sha" "$head_sha"; } &&
     policy=$(git -C "$OI_MERGE_REPO" show "$base_sha:scripts/ci_delivery_lane.py" 2>/dev/null) &&
     lane=$(python3 -I - --repo "$OI_MERGE_REPO" "$base_sha" "$head_sha" <<<"$policy"); then
    printf '%s\n' "$lane"
  else
    echo "delivery base=${base_sha:-$base} head=$head_sha lane=full reason=policy or revisions unavailable, or non-main base" >&2
    echo full
  fi
}

# Weekly proof freshness applies before paying for the full lane and again before merging.
fresh_or_refused() {
  if [ "$1" = targeted ]; then
    echo "delivery head=$head lane=targeted controls=tests,SDK,inventory; weekly proof is surveillance"
    return 0
  fi
  [ -n "$REPAIRS" ] && return 0
  local out
  if out=$(python3 "$(dirname "$0")/full_suite_green.py" --main-fresh 2>&1); then
    echo "delivery head=$head lane=full controls=tests,SDK,inventory,selected journeys; $out"
    return 0
  fi
  echo "PR #$PR: not merged — main has no fresh green proof: ${out#NOT FRESH: }"
  echo "either this PR repairs it (--repairs-night \"<reason>\", said in the report), or a replacement proof:"
  echo "  gh workflow run browser-nightly.yml --ref main"
  exit 1
}
# A PR HELD IS NEVER MERGED, WHATEVER ITS CI (CI budget, CADRAGE-r3 §2.5; skill `livraison`, §5): a draft, or one
# carrying `stop` (waiting for Vincent) or `checkpoint` — read here, at the start and again just before the merge, never
# left to a red check. `stop` set during or after a green CI: refused, no suite replayed; `stop` removed: the green CI
# of that head still counts. A state that cannot be read refuses (an absence is proven, never inferred from a failure).
held_or_refused() {
  local state held
  if ! state=$(gh pr view "$PR" --json isDraft,labels 2>/dev/null) \
     || ! held=$(python3 -c 'import json, sys
s = json.loads(sys.argv[1])
print(" ".join((["draft"] if s["isDraft"] else []) + sorted({l["name"] for l in s["labels"]} & {"stop", "checkpoint"})))' "$state" 2>/dev/null); then
    echo "PR #$PR: its state (draft, stop, checkpoint) could not be read — not merged"; exit 1
  fi
  [ -z "$held" ] && return 0
  echo "PR #$PR: ${held// /, } — not merged (a draft, \`stop\` or \`checkpoint\` is held)"
  exit 1
}
# WHAT DOES NOT UNDO ITSELF WAITS FOR VINCENT, AND NOTHING ELSE DOES (his « Ok » of 2026-11-27 on reviews/73 §4: « son
# accord seulement pour ce qui ne se défait pas »): a PR changing a path of his column — the capital contract, the
# references he validated, a secret (`scripts/pr_says.py --reserved`) — is held, at the start before any CI is asked
# and again on the files of the head about to merge. His words release it: `--ratified "<his words>"`, said in the
# report. Code, tests, workflows, CLAUDE.md, skills, documents and `deploy/` merge on their proof. Files that cannot be
# read refuse (an absence is proven, never inferred from a failure).
#: THE GATE AS ON MAIN (security review of this lot): this script runs as main's copy (above); the `pr_says.py` beside it
#: and the reference folders it reads (`--root`, main's VALIDATED.json extracted with it) are main's too — never the
#: checkout's, never a stale clone's.
GATE_ROOT="${OI_MERGE_SELF:-}"
#: THE FILES OF THE PR, EVERY ONE, AND THE OLD PATH OF EACH RENAMED (adversarial pass on this script): `gh pr diff
#: --name-only` and `gh pr view --json files` give a rename's new path only, and the latter stops at 100 files — moving
#: the contract or a pinned picture out of its folder would have passed
pr_files() {
  gh api "repos/{owner}/{repo}/pulls/$PR/files" --paginate -q '.[] | .filename, (.previous_filename // empty)' \
    > "$1" 2>/dev/null || : > "$1"
}
#: WHAT THE RATIFICATION COVERS: the reserved paths seen at the start, when his words were given — one that arrives
#: later, with a new head, is held again (adversarial pass on this script)
HELD_AT_START=""
reserved_or_refused() {
  local list="$1" phase="$2" held extra
  [ -s "$list" ] || { echo "PR #$PR: its files could not be read — not merged"; exit 1; }
  [ -n "$GATE_ROOT" ] || { echo "PR #$PR: main's gate could not be read — not merged"; exit 1; }
  held=$(python3 "$(dirname "$0")/pr_says.py" --reserved "$list" --root "$GATE_ROOT"); local rc=$?
  [ "$rc" = 0 ] && return 0
  [ -n "$held" ] || { echo "PR #$PR: its files could not be judged — not merged"; exit 1; }
  if [ -n "$RATIFIED" ]; then
    if [ "$phase" = start ]; then
      HELD_AT_START="$held"
    else
      extra=$(grep -vxF -f <(printf '%s\n' "$HELD_AT_START") <<<"$held")
      if [ -n "$extra" ]; then
        echo "PR #$PR: changes what is Vincent's after his words were given — not merged:"
        echo "$extra" | sed 's/^/  /'
        exit 1
      fi
      #: HIS WORDS COVER THE HEAD HE SAW (fresh-context review): a held path changed since that head is held again —
      #: both heads fetched by their SHA and compared here, every file (GitHub's compare stops at 300), each path as it
      #: is — NUL-separated, never quoted (fourth security review: a non-ASCII name came back quoted and was missed); the
      #: statuses among them only add lines; any failure refuses
      if [ "$head" != "$RATIFIED_HEAD" ]; then
        local moved
        if ! git -C "$OI_MERGE_REPO" fetch -q origin "$RATIFIED_HEAD" "$head" 2>/dev/null \
           || ! moved=$(git -C "$OI_MERGE_REPO" -c core.quotePath=false diff -z --name-status -M "$RATIFIED_HEAD" "$head" \
                          2>/dev/null | tr '\0' '\n'); then
          echo "PR #$PR: what changed since his words could not be read — not merged"; exit 1
        fi
        extra=$(grep -xF -f <(printf '%s\n' "$held") <<<"$moved")
        if [ -n "$extra" ]; then
          echo "PR #$PR: changes what is Vincent's after his words were given — not merged:"
          echo "$extra" | sed 's/^/  /'
          exit 1
        fi
      fi
    fi
    echo "PR #$PR: ratified by Vincent — his words: $RATIFIED — for: $(echo "$held" | paste -sd ' ' -)"; return 0
  fi
  echo "PR #$PR: changes what is Vincent's to decide — not merged:"
  echo "$held" | sed 's/^/  /'
  echo "present it once (skill \`livraison\`, §4); on his words: --ratified \"<his words>\" --ratified-head <sha>, which the harness asks him to confirm"
  exit 1
}
reserved_at_start() {
  local list
  list=$(mktemp "${TMPDIR:-/tmp}/oi-pr-files.XXXXXX")
  pr_files "$list"
  reserved_or_refused "$list" start
  rm -f "$list"
}
held_or_refused
reserved_at_start
[ -n "$ALONE" ] && echo "PR #$PR: merged ALONE on purpose — reason: $ALONE"
alone_or_refused
[ -n "$REPAIRS" ] && echo "PR #$PR: merged while main's proof is not fresh — it repairs the night — reason: $REPAIRS"

# ONE MERGE WINDOW AT A TIME (Vincent, 2026-11-19: « il faut faire quelque chose pour éviter ces dérives […] C'est
# important »): parallel merges kept moving main under each other, so each small fix paid two or three CI runs (#1432:
# 1 h 45 for 15 min of code). The window is a directory on this Mac, held by a live process; a dead holder's is taken.
LOCK="${OI_MERGE_LOCK:-${XDG_CACHE_HOME:-$HOME/.cache}/openinterests/merge.lock}"
WAIT="${OI_MERGE_LOCK_WAIT:-5400}"
mkdir -p "$(dirname "$LOCK")"
waited=0
until mkdir "$LOCK" 2>/dev/null; do
  read -r pid pr < "$LOCK/holder" 2>/dev/null || { pid=""; pr="?"; }
  if [ -n "$pid" ] && ! kill -0 "$pid" 2>/dev/null; then
    rm -rf "$LOCK"; echo "merge window: PR #$pr's holder is gone — taken"; continue
  fi
  if [ "$waited" -ge "$WAIT" ]; then echo "PR #$PR: merge window held by PR #$pr — not merged"; exit 1; fi
  [ "$waited" = 0 ] && echo "PR #$PR: waiting — merge window held by PR #$pr"
  sleep 30; waited=$((waited + 30))
done
echo "$$ $PR" > "$LOCK/holder"
trap 'rm -rf "$LOCK" "${OI_MERGE_SELF:-}"' EXIT

# THE LEAD TIME OF EACH MERGE, SAID (same decision): opened → merged, the tests runs it took; a small change past 45
# minutes or three runs is flagged « DRIFT », never hidden.
said() {
  read -r opened merged added removed < <(gh pr view "$PR" --json createdAt,mergedAt,additions,deletions \
      -q '"\(.createdAt) \(.mergedAt) \(.additions) \(.deletions)"')
  runs=$(gh run list --branch "$branch" --workflow tests.yml --limit 50 --json databaseId -q length)
  mins=$(python3 -c "import sys,datetime as d;f=lambda s:d.datetime.fromisoformat(s.replace('Z','+00:00'));print(int((f(sys.argv[2])-f(sys.argv[1])).total_seconds()//60))" "$opened" "$merged" 2>/dev/null)
  echo "PR #$PR: lead ${mins:-?} min from opened to merged, ${runs:-?} tests run(s), +$added/-$removed"
  [ -n "$ALONE" ] && echo "PR #$PR: merged alone — reason: $ALONE"
  [ -n "$REPAIRS" ] && echo "PR #$PR: merged as it repairs the night — reason: $REPAIRS"
  [ -n "$RATIFIED" ] && echo "PR #$PR: merged on Vincent's words: $RATIFIED"
  #: ITS ACTIONS MINUTES (Vincent, 2026-11-21: « Le coût de GitHub Actions doit être maîtrisé »): what its runs billed
  local billed head_billed totals limit=20
  [ "$lane" = targeted ] && limit=15
  if totals=$(python3 "$(dirname "$0")/actions_minutes.py" pr "$PR" "$head" 2>/dev/null); then
    read -r billed head_billed <<<"$totals"
    echo "delivery head=$head lane=$lane job_minutes_head=$head_billed job_minutes_pr=$billed (rounded per job)"
  else
    echo "delivery head=$head lane=$lane job_minutes=unavailable"
  fi
  #: Surface budget drift with the existing monthly counter, including retries and earlier PR heads.
  if [ -n "${billed:-}" ] && [ "$billed" -gt "$limit" ]; then
    echo "COST DRIFT: PR #$PR had $billed rounded job minutes, target $limit ($lane)"
  fi
  #: THE MONTH SAID, NEVER APPLIED (CADRAGE-r3 §2.3): the counter observes; GitHub's budget alerts
  python3 "$(dirname "$0")/actions_minutes.py" budget 2>/dev/null | sed -E 's/.*(Budget:.*)/\1/' || true
  if [ -n "$mins" ] && [ $((added + removed)) -lt 300 ] && { [ "$mins" -gt 45 ] || [ "${runs:-0}" -gt 2 ]; }; then
    echo "DRIFT: PR #$PR took $mins min and $runs tests runs for +$added/-$removed — say its cause in the next report"
  fi
}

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
  lane=$(delivery_lane "$head")
  [ "$(head_of)" = "$head" ] || continue
  fresh_or_refused "$lane"
  echo "round $round: waiting for the tests workflow on ${head:0:8}"
  #: THE NEWEST RUN OF THE HEAD, BY ITS SHA WHEREVER ITS BRANCH — the one identity `ci_ask.sh` asks by (Codex adversarial
  #: review of b1f2abc4: a branch-scoped wait never saw the run another branch had on the same commit); a re-run on the
  #: same head is the one judged, never the one before it
  newest() { gh run list --workflow tests.yml --commit "$head" --event pull_request --limit 10 --json status,databaseId \
               -q "[.[]][0] | \"\(.status) \(.databaseId)\""; }
  #: THE CI ASKED ON THE FINAL HEAD (CI budget, lot 2, CADRAGE-r3 §2.5): a push runs nothing — this head, updated from
  #: main or pushed, is asked once (`ci_ask.sh`: none when a run of its SHA exists)
  #: NONE IS `null null` AS gh's jq SAYS IT (Codex code review of 1c5765e6: tested as empty, it was never asked and the
  #: merge waited for ever), or empty
  last=$(newest)
  if [ -z "$last" ] || [ "${last%% *}" = null ]; then
    bash "$(dirname "$0")/ci_ask.sh" "$PR" || { echo "PR #$PR: the CI of ${head:0:8} could not be asked — not merged"; exit 1; }
  fi
  #: A RUN THAT NEVER APPEARS IS REFUSED, NEVER AWAITED FOR EVER (the merge window held): 20 reads, 10 minutes
  absent=0
  until [ "$(newest | cut -d' ' -f1)" = completed ]; do
    sleep 30
    [ "$(head_of)" != "$head" ] && continue 2          # the head moved under us: start the round again
    last=$(newest)
    if [ -z "$last" ] || [ "${last%% *}" = null ]; then
      absent=$((absent + 1))
      if [ "$absent" -ge 20 ]; then
        echo "PR #$PR: no run of tests.yml appeared on ${head:0:8} within 10 min of its request — not merged"; exit 1
      fi
    fi
  done
  run=$(newest | cut -d' ' -f2)
  checks=$(gh pr checks "$PR" 2>/dev/null)
  #: A SUITE STILL GOING IS AWAITED, NEVER JUDGED (#1483, 2026-11-21: `stop` removed then the draft made ready — the
  #: newest run read was the gate's refusal, the suite had just started): the round starts again
  if grep -qE "^(tests|journeys)\s+pending" <<<"$checks"; then
    echo "round $round: a suite still running on ${head:0:8} — awaited"; sleep 30; continue
  fi
  if ! grep -qE "^tests\s+pass" <<<"$checks"; then
    echo "PR #$PR: tests failed on ${head:0:8} — not merged"; echo "$checks"; exit 1
  fi
  if ! grep -qE "^journeys\s+(pass|skipping)" <<<"$checks"; then
    echo "PR #$PR: journeys failed on ${head:0:8} (run $run) — not merged"; echo "$checks"; exit 1
  fi
  #: THE DESCRIPTION SAYS WHAT WAS CHECKED (`scripts/pr_says.py`; Vincent, 2026-11-21: « déclencher les règles
  #: automatiquement »): never merged without it — what is missing is said. JUDGED HERE, on the description and the
  #: files of the head about to merge, NO BILLED JOB (CADRAGE-r3 §2.3: a workflow per edit billed ≈ 1 520 minutes a
  #: month); neither read: refused (an absence is proven, never inferred from a failure)
  body=$(mktemp "${TMPDIR:-/tmp}/oi-pr-body.XXXXXX"); files=$(mktemp "${TMPDIR:-/tmp}/oi-pr-files.XXXXXX")
  if ! gh pr view "$PR" --json body -q .body > "$body" 2>/dev/null \
     || ! gh pr diff "$PR" --name-only > "$files" 2>/dev/null || [ ! -s "$files" ]; then
    rm -f "$body" "$files"; echo "PR #$PR: its description or its files could not be read — not merged"; exit 1
  fi
  if [ "$(head_of)" != "$head" ]; then rm -f "$body" "$files"; continue; fi       # the head moved: judged again
  held_files=$(mktemp "${TMPDIR:-/tmp}/oi-pr-files.XXXXXX"); pr_files "$held_files"
  if [ "$(head_of)" != "$head" ]; then rm -f "$body" "$files" "$held_files"; continue; fi   # the head moved: judged again
  ( reserved_or_refused "$held_files" final ) || { rm -f "$body" "$files" "$held_files"; exit 1; }
  rm -f "$held_files"
  #: A FIX SAYS ITS CAUSE, A NEW SOURCE ITS FRAMING (Vincent, 2026-11-28: « Il faut aussi automatiser ces réflexes dans
  #: le process »): the PR's lineage — its head branch, its commits' first lines, every page (a lot merges its `fix/…`
  #: branches; GitHub's headlines are cut, the PR view's list is not paginated) — and its files with their status and
  #: patch; neither read: refused
  lineage=$(mktemp "${TMPDIR:-/tmp}/oi-pr-lineage.XXXXXX"); filesjson=$(mktemp "${TMPDIR:-/tmp}/oi-pr-files.XXXXXX")
  if ! { echo "$branch"; gh api "repos/{owner}/{repo}/pulls/$PR/commits" --paginate \
                          -q '.[].commit.message | split("\n")[0]'; } > "$lineage" 2>/dev/null \
     || [ "$(wc -l < "$lineage")" -lt 2 ] \
     || ! gh api "repos/{owner}/{repo}/pulls/$PR/files" --paginate \
            -q '.[] | {filename, status, previous_filename, patch: (.patch // "")} | tojson' > "$filesjson" 2>/dev/null \
     || [ ! -s "$filesjson" ]; then
    rm -f "$body" "$files" "$lineage" "$filesjson"
    echo "PR #$PR: its commits or its files could not be read — not merged"; exit 1
  fi
  if [ "$(head_of)" != "$head" ]; then rm -f "$body" "$files" "$lineage" "$filesjson"; continue; fi   # judged again
  if ! says=$(python3 "$(dirname "$0")/pr_says.py" "$body" "$files" --lineage "$lineage" --files-json "$filesjson"); then
    rm -f "$body" "$files" "$lineage" "$filesjson"
    echo "PR #$PR: its description does not say what was checked — not merged"; echo "$says"
    exit 1
  fi
  rm -f "$body" "$files" "$lineage" "$filesjson"
  alone_or_refused                                    # another may have turned ready while this one waited
  final_lane=$(delivery_lane "$head")
  [ "$final_lane" = "$lane" ] || continue
  fresh_or_refused "$final_lane"                      # main's proof may have turned red while this one waited
  held_or_refused                                     # `stop` or a draft may have come while this one waited
  #: PINNED TO THE HEAD JUDGED (Codex adversarial review of b1f2abc4): its CI, its description, its state — a push since,
  #: GitHub refuses, and the round starts again on the new head
  if gh pr merge "$PR" --merge --match-head-commit "$head" >/dev/null 2>&1; then
    echo "PR #$PR: merged at ${head:0:8}"; said; exit 0
  fi
  echo "round $round: merge refused ($(gh pr view "$PR" --json mergeStateStatus -q .mergeStateStatus)) — again"
done
echo "PR #$PR: not merged after $ROUNDS rounds"; exit 1
