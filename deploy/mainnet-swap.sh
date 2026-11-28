#!/usr/bin/env bash
# Mainnet: close trading, replace the served release by NEW, reopen trading under the same GO with its commit set to
# the release served — the agent's gesture for a commit of main whose full proof is green and recorded on the machine
# (Vincent, 2026-11-28; .claude/rules/mainnet.md, docs/machine/MAINNET-GO.md): only the GO's `commit` field changes,
# its scope, window and origin stay his. Run DETACHED on the machine (systemd-run), its log in
# /root/oi-swap-<stamp>.log, so a dropped SSH session never stops it half-way. First run: 041e683f → 1184537c,
# 2026-11-28 23:37–23:41 UTC, exit 0.
# Adversarial review of the first version (relecteur-adverse, 2026-11-28): 1. the GO must already hold for the release
# served, or nothing is done; 2. every unit must answer after the reopen, else exit non-zero; 3. the copies of go.json
# and trading.env are compared before anything is removed, and every write of reopen is checked; 4. detached, and the
# services' answer awaited instead of a fixed pause.
set -uo pipefail
NEW="${1:?usage: mainnet-swap.sh <40-hex sha>}"
[[ "$NEW" =~ ^[0-9a-f]{40}$ ]] || { echo "STOP: a full 40-hex sha"; exit 1; }
METC=/etc/openinterests-mainnet; SRV=/srv/openinterests-mainnet
TS=$(date -u +%Y%m%dT%H%M%SZ)
PERM=(openinterests-mainnet-approval.service openinterests-mainnet-strategy-editor.service openinterests-mainnet-dashboard.service)
ME=http://127.0.0.1:9787/api/account/me
cd /root/openinterests || { echo "STOP: no clone"; exit 1; }
OLD=$(basename "$(readlink "$SRV/current")")
echo "$(date -u +%T) served before: ${OLD:0:8}; new: ${NEW:0:8}; stamp $TS"

answers() {  # answers <seconds>: the permanent units active and the app answering
  local i
  for ((i = 0; i < $1; i += 3)); do
    if systemctl is-active --quiet "${PERM[@]}" && curl -fsS -m 3 -o /dev/null "$ME"; then return 0; fi
    sleep 3
  done
  return 1
}

# 1. THE GO MUST HOLD FOR THE RELEASE SERVED NOW, and the switch be there: otherwise nothing is done
test -f "$METC/go.json" && test -f "$METC/trading.env" || { echo "STOP: go.json or trading.env missing — nothing done"; exit 1; }
python3 - "$METC/go.json" "$OLD" <<'PY' || { echo "STOP: the GO does not name the release served — nothing done"; exit 1; }
import json, sys
d = json.load(open(sys.argv[1]))
sys.exit(0 if d.get("network") == "mainnet" and d.get("commit") == sys.argv[2] else 1)
PY
# 3. COPIES COMPARED BEFORE ANYTHING IS REMOVED
cp -p "$METC/go.json" "$METC/go.$TS.json" && cmp -s "$METC/go.json" "$METC/go.$TS.json" \
  && cp -p "$METC/trading.env" "$METC/trading.$TS.env" && cmp -s "$METC/trading.env" "$METC/trading.$TS.env" \
  || { echo "STOP: the copies could not be made — nothing done"; exit 1; }
answers 30 || { echo "STOP: the served release does not answer before anything is done"; exit 1; }

reopen() {  # reopen <commit served>: every write checked, the units' answer awaited
  local served="$1"
  python3 - "$METC/go.$TS.json" "$METC/go.json.next" "$served" <<'PY' || return 1
import json, sys
src, dst, commit = sys.argv[1:4]
d = json.load(open(src)); d["commit"] = commit
open(dst, "w").write(json.dumps(d))
PY
  chown root:root "$METC/go.json.next" && chmod 0644 "$METC/go.json.next" && mv "$METC/go.json.next" "$METC/go.json" || return 1
  install -o root -g root -m 0600 "$METC/trading.$TS.env" "$METC/trading.env" && cmp -s "$METC/trading.env" "$METC/trading.$TS.env" || return 1
  systemctl restart "${PERM[@]}" || return 1
  systemctl start openinterests-mainnet-signer.service || return 1
  answers 120 || return 1
  systemctl is-active --quiet openinterests-mainnet-signer.service || return 1
  echo "$(date -u +%T) reopened on ${served:0:8}: go.json commit set, scope and window unchanged; units answer"
}

echo "$(date -u +%T) == close trading"
rm -f "$METC/trading.env"
systemctl stop openinterests-mainnet-signer.service
systemctl restart "${PERM[@]}"
answers 120 || { echo "$(date -u +%T) units do not answer after closing — reopening on ${OLD:0:8}"; reopen "$OLD"; exit 1; }

echo "$(date -u +%T) == replace"
bash deploy/mainnet-env.sh replace "$NEW"; rc=$?
if [ "$rc" = 3 ]; then
  echo "$(date -u +%T) STOP: the replace says Mainnet is NO LONGER SERVED — trading stays closed; copies go.$TS.json trading.$TS.env"
  exit 3
fi
SERVED=$(basename "$(readlink "$SRV/current")")
[ "$rc" = 0 ] && echo "$(date -u +%T) replace ok: ${SERVED:0:8} served" || echo "$(date -u +%T) replace refused (rc=$rc): ${SERVED:0:8} still served"

echo "$(date -u +%T) == reopen"
if ! reopen "$SERVED"; then
  echo "$(date -u +%T) STOP: the reopen did not complete on ${SERVED:0:8} — read the units; copies go.$TS.json trading.$TS.env"
  exit 4
fi
echo "$(date -u +%T) == check"
bash deploy/mainnet-env.sh check; crc=$?
echo "check rc=$crc"
ls -la "$METC/ssh-keys.pin" 2>/dev/null | awk '{print "keys pin:", $1, $3}'
systemctl is-active openinterests-mainnet-ssh-keys.timer 2>/dev/null | sed 's/^/ssh-keys.timer: /'
[ "$rc" = 0 ] && [ "$crc" = 0 ] && echo "DONE: ${SERVED:0:8} served, trading open under its GO" && exit 0
exit 5
