#!/usr/bin/env bash
# Mainnet: close trading, replace the served release by NEW, reopen trading under the same GO with its `commit` field
# set to the release served — the agent's gesture for a commit of main whose full proof is green and recorded on the
# machine (Vincent, 2026-11-28 and 2026-11-29: « Oui » to « le champ commit du GO suit-il la version prouvée que
# j'installe ? »; .claude/rules/mainnet.md, docs/machine/MAINNET-GO.md). Scope, window, origin and every other field of
# the GO stay his. Run DETACHED on the machine (systemd-run), its log in /root/oi-swap-<stamp>.log, so a dropped SSH
# session never stops it half-way. First run: 041e683f → 1184537c, 2026-11-28 23:37–23:41 UTC, exit 0.
#
# Dossier 80, §11 (Vincent's objection on 4d093096): the Caddy site of NEW — its proxy holds a request while the app
# restarts — is put and Caddy reloaded (`mainnet-env.sh site`) before anything restarts, trading still open; refused,
# nothing is done. A close that does not settle or a replace refused: the site of the release still served put back.
#
# Exits: 0 served and reopened, checked · 1 NOTHING DONE (trading untouched) · 2 closed, then reopened on the release
# that was served (the close failed to settle) · 3 trading LEFT CLOSED (Mainnet not served, Vincent's GO changed during
# the swap, or a release not answering) · 4 the reopen failed, trading closed again: read the units · 5 reopened
# but the replace was refused or the check failed.
#
# Adversarial reviews (relecteur-adverse): of the first version, 2026-11-28 — the GO must hold for the release served;
# every unit must answer; copies compared before anything is removed; detached. Of the second, 2026-11-29 — a GO
# Vincent removes or changes during the swap is never restored; a GO out of its window or without scope or origin is
# refused; each unit is checked on its own; a replace that ends otherwise than ok or refused leaves trading closed; one
# swap at a time; NEW already served is refused before anything is done.
set -uo pipefail
NEW="${1:?usage: mainnet-swap.sh <40-hex sha> [--rollback]}"
[[ "$NEW" =~ ^[0-9a-f]{40}$ ]] || { echo "STOP: a full 40-hex sha — nothing done"; exit 1; }
#: --rollback (review 1 of the lighter circuit, 2026-12-15): the release served is undone after a red full proof; its
#: mark is written on the machine before anything is done, and no local record holds until a full proof is green there
ROLLBACK="${2:-}"
case "$ROLLBACK" in ""|--rollback) ;; *) echo "STOP: \`mainnet-swap.sh <sha> [--rollback]\` — nothing done"; exit 1 ;; esac
METC="${OI_SWAP_ETC:-/etc/openinterests-mainnet}"; SRV="${OI_SWAP_SRV:-/srv/openinterests-mainnet}"
CLONE="${OI_SWAP_CLONE:-/root/openinterests}"; LOCK="${OI_SWAP_LOCK:-/run/oi-mainnet-swap.lock}"
ME="${OI_SWAP_ME:-http://127.0.0.1:9787/api/account/me}"; PAUSE="${OI_SWAP_PAUSE:-3}"
TS=$(date -u +%Y%m%dT%H%M%SZ)
PERM=(openinterests-mainnet-approval.service openinterests-mainnet-strategy-editor.service openinterests-mainnet-dashboard.service)
SIGNER=openinterests-mainnet-signer.service

# 9. ONE SWAP AT A TIME: a second launch while one runs does nothing
exec 9>"$LOCK" || { echo "STOP: no lock $LOCK — nothing done"; exit 1; }
flock -n 9 || { echo "STOP: another swap runs — nothing done"; exit 1; }
cd "$CLONE" || { echo "STOP: no clone — nothing done"; exit 1; }
OLD=$(basename "$(readlink "$SRV/current")")
echo "$(date -u +%T) served before: ${OLD:0:8}; new: ${NEW:0:8}; stamp $TS"
[ "$NEW" != "$OLD" ] || { echo "STOP: ${NEW:0:8} is already served — nothing done"; exit 1; }
#: THE RELEASE BUILT BEFORE ANYTHING IS DONE (adversarial review of #1805, C4): the prune keeps three releases, so a
#: rollback's target may have been removed; built again from the clone here, before the rollback's mark and before
#: trading closes. Failed: nothing done — trading as it was, the release served still served — and
#: `scripts/deliver.py --resume` tries again. Already built: read so in a second
bash deploy/mainnet-env.sh build "$NEW" \
  || { echo "STOP: ${NEW:0:8} could not be built — nothing done, ${OLD:0:8} still served"; exit 1; }
if [ -n "$ROLLBACK" ]; then
  bash deploy/mainnet-env.sh rolled-back "$OLD" \
    || { echo "STOP: the mark of the rollback of ${OLD:0:8} was not written — nothing done"; exit 1; }
fi

#: 11 (incident of 2026-12-17, 13:17 UTC). EACH START THE SWAP MAKES IS ITS OWN GESTURE, NEVER REFUSED FOR THE COUNT:
#: systemd counts every start of a unit, a manual restart included, against its StartLimitBurst= (the approval
#: service's is 3 in 600 s) and refuses the one past it, the unit then failed (`start-limit-hit`); a swap starts the
#: permanent services three times (close, switch, reopen), so two deliveries minutes apart left trading closed and the
#: site down. `reset-failed` sets the count back to zero — « use this command to make it startable again »
#: (https://www.freedesktop.org/software/systemd/man/latest/systemctl.html#reset-failed%20%5BPATTERN%E2%80%A6%5D) —
#: before each of the swap's own starts; the limit still stops a unit that crashes in a loop on its own, and a release
#: whose service does not stay up is still caught by `answers` and the switch's steady check
fresh() { systemctl reset-failed "${PERM[@]}" "$SIGNER" 2>/dev/null || true; }

answers() {  # answers <seconds>: EACH permanent unit active and the app answering
  local i u ok
  for ((i = 0; i < $1; i += PAUSE)); do
    ok=1
    for u in "${PERM[@]}"; do systemctl is-active --quiet "$u" || ok=0; done
    [ "$ok" = 1 ] && curl -fsS -m 3 -o /dev/null "$ME" 2>/dev/null && return 0
    sleep "$PAUSE"
  done
  return 1
}

# 1 and 5. THE GO MUST HOLD NOW FOR THE RELEASE SERVED, and the switch be there: otherwise nothing is done
test -f "$METC/go.json" && test -f "$METC/trading.env" || { echo "STOP: go.json or trading.env missing — nothing done"; exit 1; }
python3 - "$METC/go.json" "$OLD" <<'PY' || { echo "STOP: the GO does not hold for the release served — nothing done"; exit 1; }
import datetime as dt, json, sys
d = json.load(open(sys.argv[1]))
t = lambda k: dt.datetime.fromisoformat(d[k].replace("Z", "+00:00"))
now = dt.datetime.now(dt.timezone.utc)
sys.exit(0 if d.get("network") == "mainnet" and d.get("commit") == sys.argv[2] and d.get("scope") and d.get("origin")
         and t("not_before") <= now <= t("not_after") else 1)
PY
# 3. COPIES COMPARED BEFORE ANYTHING IS REMOVED
cp -p "$METC/go.json" "$METC/go.$TS.json" && cmp -s "$METC/go.json" "$METC/go.$TS.json" \
  && cp -p "$METC/trading.env" "$METC/trading.$TS.env" && cmp -s "$METC/trading.env" "$METC/trading.$TS.env" \
  || { echo "STOP: the copies could not be made — nothing done"; exit 1; }
answers 30 || { echo "STOP: the served release does not answer before anything is done — nothing done"; exit 1; }
# 10 (dossier 80, §11). THE SITE OF NEW BEFORE ANYTHING RESTARTS: validated on a copy, put by a rename, Caddy reloaded —
# refused, the site in place is kept and nothing is done
bash deploy/mainnet-env.sh site "$NEW" || { echo "STOP: the site of ${NEW:0:8} was refused (above) — nothing done"; exit 1; }
site_back() {  # the site of the release still served; not put back, it is said and never stops a reopen
  bash deploy/mainnet-env.sh site "$OLD" \
    || echo "$(date -u +%T) the site of ${OLD:0:8} was not put back (above): the site of ${NEW:0:8} stays in place"
}

reopen() {  # reopen <commit served>: 0 reopened · 3 left closed (GO changed by Vincent) · 4 a step failed
  local served="$1"
  # 3 (second review). VINCENT'S GO AS IT IS NOW: removed or changed during the swap, it is his gesture — never restored
  cmp -s "$METC/go.json" "$METC/go.$TS.json" || { echo "$(date -u +%T) the GO changed during the swap — Vincent's gesture; trading stays closed"; return 3; }
  python3 - "$METC/go.$TS.json" "$METC/go.json.next" "$served" <<'PY' || return 4
import json, sys
src, dst, commit = sys.argv[1:4]
d = json.load(open(src)); d["commit"] = commit
open(dst, "w").write(json.dumps(d))
PY
  chown root:root "$METC/go.json.next" && chmod 0644 "$METC/go.json.next" && mv "$METC/go.json.next" "$METC/go.json" || return 4
  # 1 (third pass). FROM THE SWITCH PUT BACK ON, A STEP THAT FAILS CLOSES AGAIN: never left neither closed nor open
  if ! { install -o root -g root -m 0600 "$METC/trading.$TS.env" "$METC/trading.env" \
         && cmp -s "$METC/trading.env" "$METC/trading.$TS.env" && fresh && systemctl restart "${PERM[@]}" \
         && systemctl start "$SIGNER" && answers 120 && systemctl is-active --quiet "$SIGNER"; }; then
    rm -f "$METC/trading.env"; systemctl stop "$SIGNER"; fresh; systemctl restart "${PERM[@]}"
    echo "$(date -u +%T) a step of the reopen failed — trading closed again"
    return 4
  fi
  echo "$(date -u +%T) reopened on ${served:0:8}: go.json commit set, scope and window unchanged; each unit answers"
}

echo "$(date -u +%T) == close trading"
rm -f "$METC/trading.env"
systemctl stop "$SIGNER"
fresh
systemctl restart "${PERM[@]}"
if ! answers 120; then
  echo "$(date -u +%T) the units do not answer after closing — reopening on ${OLD:0:8}"
  site_back
  reopen "$OLD"; r=$?
  [ "$r" = 0 ] && exit 2
  echo "$(date -u +%T) STOP: the reopen on ${OLD:0:8} did not complete (rc=$r) — trading closed; copies go.$TS.json trading.$TS.env"
  exit "$([ "$r" = 3 ] && echo 3 || echo 4)"
fi

echo "$(date -u +%T) == replace"
bash deploy/mainnet-env.sh replace "$NEW"; rc=$?
SERVED=$(basename "$(readlink "$SRV/current" 2>/dev/null)" 2>/dev/null)
if [ "$rc" != 0 ] && [ "$rc" != 1 ]; then
  # 8 (second review). ONLY « replaced » (0) and « refused, the release in place untouched » (1) reopen: Mainnet not
  # served (3), a killed or crashed replace (137, 143, …) leaves trading closed
  echo "$(date -u +%T) STOP: the replace ended with rc=$rc — trading stays closed; served: '${SERVED:0:8}'; copies go.$TS.json trading.$TS.env"
  exit 3
fi
[ "$rc" = 0 ] && echo "$(date -u +%T) replace ok: ${SERVED:0:8} served" || echo "$(date -u +%T) replace refused (rc=$rc): ${SERVED:0:8} still served"
[ "$rc" = 0 ] || site_back
[[ "$SERVED" =~ ^[0-9a-f]{40}$ ]] && answers 30 || { echo "$(date -u +%T) STOP: '${SERVED:0:8}' does not answer — trading stays closed"; exit 3; }

echo "$(date -u +%T) == reopen"
reopen "$SERVED"; r=$?
if [ "$r" != 0 ]; then
  echo "$(date -u +%T) STOP: the reopen did not complete on ${SERVED:0:8} (rc=$r) — read the units; copies go.$TS.json trading.$TS.env"
  exit "$r"
fi
echo "$(date -u +%T) == check"
bash deploy/mainnet-env.sh check; crc=$?
echo "check rc=$crc"
ls -la "$METC/ssh-keys.pin" 2>/dev/null | awk '{print "keys pin:", $1, $3}'
systemctl is-active openinterests-mainnet-ssh-keys.timer 2>/dev/null | sed 's/^/ssh-keys.timer: /'
[ "$rc" = 0 ] && [ "$crc" = 0 ] && echo "DONE: ${SERVED:0:8} served, trading open under its GO" && exit 0
exit 5
