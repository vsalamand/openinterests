#!/usr/bin/env bash
# THE TESTNET SWITCH TO THE BETA PRODUCT — session mode, wallet sign-in, signed trading, no trader
# (57-beta-mainnet-cadrage/BASCULE-TESTNET.md §3; Vincent, 2026-11-18: « tout faire d'un coup »). On the VPS, as root,
# from the code deployed by scripts/deploy_testnet.sh, AFTER VINCENT'S GO FOR HIS ACCOUNT:
#
#     bash deploy/switch-to-session.sh prepare     # the decisions service's signing libraries; no restart, no effect
#     bash deploy/switch-to-session.sh preflight   # a backup, then every precondition read (switch_preflight.py)
#     bash deploy/switch-to-session.sh apply       # the switch: preflight, trader stopped, settings installed, restarts
#     bash deploy/switch-to-session.sh check       # the served state, read (after apply or rollback)
#     bash deploy/switch-to-session.sh rollback    # every unit as before, the trader as it was on a flat account
#     bash deploy/switch-to-session.sh trader      # after a rollback on an account not flat: the trader, once it is
#
# THE SWITCH IS ONE FILE: /etc/openinterests/session.env (deploy/session/session.env, settings only, no secret), read
# through a drop-in (oi-session.conf) by the decisions service, the strategy editor and the dashboard, and by the signer's
# unit; while it exists the trader and its watch do not start (oi-no-trader.conf). The base units are never edited: an
# installer that copies them again changes nothing of the switch. NO DATA MIGRATION: the per-account layout exists since
# A2 L2 and the trader's files stay where they are, read by P2 for his history. Nothing here reads, writes or prints a
# secret, a key or an environment file of secrets; the trader's key file in /run is left as it is, unused.
set -euo pipefail
OI_HOME="${OI_HOME:-/root/openinterests}"
ETC="${OI_ETC:-/etc/openinterests}"
UNITS_DIR="${OI_SYSTEMD:-/etc/systemd/system}"
STATE="${OI_STATE:-/var/lib/openinterests}"
SWITCH_DIR="${OI_SWITCH_DIR:-/var/backups/openinterests-switch}"
SYSTEMCTL="${SYSTEMCTL:-systemctl}"
CURL="${CURL:-curl}"
PY="${OI_PY:-$OI_HOME/.venv/bin/python}"
PIP="${OI_PIP:-$OI_HOME/.venv/bin/pip}"
TRADER_KEY_FILE="${OI_TRADER_KEY_FILE:-/run/openinterests-momentum/testnet.env}"
SESSION="$OI_HOME/deploy/session"
MOMENTUM="$STATE/momentum-breakout"
#: THE SERVICES THAT READ THE SWITCH, and the two that stop for it
SESSION_UNITS=(openinterests-approval openinterests-strategy-editor openinterests-dashboard)
SIGNER=openinterests-signer
TRADER=openinterests-momentum-trader
WATCH=openinterests-momentum-watch
BEFORE="$SWITCH_DIR/before.txt"
APP=http://127.0.0.1:8787
SIGNER_AT=http://127.0.0.1:8791

say() { echo "switch: $*"; }
refuse() { echo "switch: REFUSED — $*" >&2; exit 1; }
switched() { [ -f "$ETC/session.env" ]; }
code_of() { "$CURL" -s -o /dev/null -w '%{http_code}' "$1" || echo 000; }

backup() {
  install -d -m 700 "$SWITCH_DIR"
  BACKUP="$SWITCH_DIR/state-$(date -u +%Y%m%dT%H%M%SZ).tar.gz"
  "$PY" "$OI_HOME/scripts/machine/state_backup.py" archive --root "$STATE" --out "$BACKUP" >/dev/null
  chmod 600 "$BACKUP"
  say "backup $BACKUP"
}

preflight() {
  backup
  "$PY" "$OI_HOME/scripts/machine/switch_preflight.py" --backup "$BACKUP" --root "$MOMENTUM" --deploy "$OI_HOME/deploy"
}

#: THE TRADER AND ITS WATCH, PUT BACK AS `before.txt` SAYS — after an apply that stopped short (`abort`: the trade the
#: trader may have just opened is its own, it takes it back), or at the rollback (`rollback`): ONLY ON A FLAT ACCOUNT —
#: a position or an order placed by signature while switched is not the trader's, and a trader started on it would judge
#: it by its rules (a rule deployed judges the positions before it, 2026-10-13); it then stays stopped, said
was() { grep -qx "$1" "$BEFORE"; }
restore_trader() {
  if was "watch_timer_enabled=enabled"; then "$SYSTEMCTL" enable --quiet "$WATCH.timer"; fi
  if was "watch_timer_active=active"; then "$SYSTEMCTL" start "$WATCH.timer"; fi
  if [ "$1" = rollback ] && { was "trader_enabled=enabled" || was "trader_active=active"; } \
     && ! "$PY" "$OI_HOME/scripts/machine/switch_preflight.py" --only flat --root "$MOMENTUM" --deploy "$OI_HOME/deploy"; then
    say "the account holds a position or an order placed by signature: the trader stays stopped and disabled; close them, then \`$0 trader\`"
    return 3
  fi
  if was "trader_enabled=enabled"; then "$SYSTEMCTL" enable --quiet "$TRADER.service"; fi
  if was "trader_active=active"; then
    if [ -f "$TRADER_KEY_FILE" ]; then
      "$SYSTEMCTL" start "$TRADER.service"
      say "trader started again"
    else
      say "the trader ran before and its key file is gone (a reboot empties /run): it starts again only at a checkpoint after Vincent's GO"
    fi
  fi
}

check_session() {
  local bad=0 st code csp me app
  for u in "${SESSION_UNITS[@]}" "$SIGNER"; do
    st=$("$SYSTEMCTL" is-active "$u.service" || true); echo "  $u $st"; [ "$st" = active ] || bad=1
  done
  for u in "$TRADER.service" "$WATCH.timer"; do
    st=$("$SYSTEMCTL" is-active "$u" || true); echo "  $u $st"; [ "$st" != active ] || bad=1
  done
  #: SESSION MODE, ITS SIGN-IN BUILT: the desk answers « who am I » for nobody (409 in « single » mode)
  me=$("$CURL" -s "$APP/api/account/me" || true); echo "  /api/account/me $me"
  case "$me" in *'"address": null'*) ;; *) bad=1 ;; esac
  #: THE SIGNER'S PAGE, FRAMED BY THE APP'S ORIGIN ONLY — the tunnel's, or the public gate's once applied
  #: (deploy/public-gate.sh: /etc/openinterests/public.env, read after this switch's file)
  app=$(grep -h -m1 '^OI_PUBLIC_ORIGIN=' "$ETC/public.env" 2>/dev/null || grep -h -m1 '^OI_PUBLIC_ORIGIN=' "$ETC/session.env")
  app=${app#OI_PUBLIC_ORIGIN=}
  csp=$("$CURL" -s -D - -o /dev/null "$SIGNER_AT/" | tr -d '\r' | grep -i '^content-security-policy:' || true)
  echo "  signer ${csp:-no policy}"
  case "$csp" in *"frame-ancestors $app;"*) ;; *) bad=1 ;; esac
  #: MARKETS FOR ANYONE; AN ACCOUNT'S PAGES ASK FOR THE CONNECTION (401 and the Connect window)
  for p in "markets/:200" "asset/btc/:200" "portfolio/:401" "portfolio/risk/:401" "profile/notifications/:401"; do
    code=$(code_of "$APP/${p%%:*}"); echo "  /${p%%:*} $code"; [ "$code" = "${p##*:}" ] || bad=1
  done
  return $bad
}

check_single() {
  local bad=0 st code
  for u in "${SESSION_UNITS[@]}"; do
    st=$("$SYSTEMCTL" is-active "$u.service" || true); echo "  $u $st"; [ "$st" = active ] || bad=1
  done
  code=$(code_of "$APP/api/account/me"); echo "  /api/account/me $code"; [ "$code" = 409 ] || bad=1
  for p in markets/ portfolio/; do
    code=$(code_of "$APP/$p"); echo "  /$p $code"; [ "$code" = 200 ] || bad=1
  done
  return $bad
}

case "${1:-}" in
  prepare)
    "$PIP" install --quiet --no-deps -r "$OI_HOME/deploy/desk-requirements.txt"
    "$PY" -c "import eth_account, eth_utils, hyperliquid.utils.signing"
    say "the decisions service's Python imports its signing libraries; nothing restarted"
    ;;
  preflight)
    preflight
    ;;
  apply)
    ! switched || refuse "already switched ($ETC/session.env exists)"
    preflight || refuse "a precondition does not hold; nothing changed"
    #: WHAT IS PUT BACK BY A ROLLBACK: the trader's and its watch's states, and whether the operator file was ours
    {
      echo "trader_enabled=$("$SYSTEMCTL" is-enabled "$TRADER.service" || true)"
      echo "trader_active=$("$SYSTEMCTL" is-active "$TRADER.service" || true)"
      echo "watch_timer_enabled=$("$SYSTEMCTL" is-enabled "$WATCH.timer" || true)"
      echo "watch_timer_active=$("$SYSTEMCTL" is-active "$WATCH.timer" || true)"
      [ -f "$MOMENTUM/operator.json" ] && echo "operator=kept" || echo "operator=written"
    } > "$BEFORE"
    #: THE TRADER FIRST: no order of it leaves once the desk no longer knows it; then flat read once more — a trade
    #: opened between the preflight and this stop puts everything back
    "$SYSTEMCTL" disable --quiet --now "$WATCH.timer" || true
    "$SYSTEMCTL" disable --quiet --now "$TRADER.service" || true
    #: A STOP THAT FAILED LEAVES A PROCESS ABLE TO SEND AN ORDER once the desk opens the signed path (Codex review of
    #: a10e4ef7): both read stopped — inactive or failed, nothing else — or nothing is installed
    for u in "$WATCH.timer" "$TRADER.service"; do
      st=$("$SYSTEMCTL" is-active "$u" || true)
      case "$st" in
        inactive|failed) ;;
        *) restore_trader abort
           mv "$BEFORE" "$BEFORE.aborted-$(date -u +%Y%m%dT%H%M%SZ)"
           refuse "$u did not stop (reads ${st:-nothing}); the trader is as it was, nothing installed" ;;
      esac
    done
    if ! "$PY" "$OI_HOME/scripts/machine/switch_preflight.py" --only flat --root "$MOMENTUM" --deploy "$OI_HOME/deploy"; then
      restore_trader abort
      mv "$BEFORE" "$BEFORE.aborted-$(date -u +%Y%m%dT%H%M%SZ)"
      refuse "the account is no longer flat after the trader stopped; the trader is as it was, nothing installed"
    fi
    if was "operator=written"; then
      install -m 644 "$SESSION/operator.json" "$MOMENTUM/operator.json"
      say "operator.json written"
    fi
    install -d -m 755 "$ETC"
    for u in "${SESSION_UNITS[@]}"; do
      install -d -m 755 "$UNITS_DIR/$u.service.d"
      install -m 644 "$SESSION/oi-session.conf" "$UNITS_DIR/$u.service.d/oi-session.conf"
    done
    for u in "$TRADER" "$WATCH"; do
      install -d -m 755 "$UNITS_DIR/$u.service.d"
      install -m 644 "$SESSION/oi-no-trader.conf" "$UNITS_DIR/$u.service.d/oi-no-trader.conf"
    done
    install -m 644 "$OI_HOME/deploy/$SIGNER.service" "$UNITS_DIR/$SIGNER.service"
    #: LAST, THE FILE THAT IS THE SWITCH
    install -m 644 "$SESSION/session.env" "$ETC/session.env"
    "$SYSTEMCTL" daemon-reload
    "$SYSTEMCTL" enable --quiet --now "$SIGNER.service"
    for u in "${SESSION_UNITS[@]}"; do "$SYSTEMCTL" restart "$u.service"; done
    sleep "${OI_SWITCH_SETTLE_S:-20}"
    if check_session; then
      say "switched: session mode, signed trading on Testnet, no trader"
    else
      refuse "switched, but a check fails above — run \`$0 rollback\` unless it is understood"
    fi
    ;;
  check)
    if switched; then check_session; else check_single; fi
    ;;
  rollback)
    [ -f "$BEFORE" ] || refuse "no $BEFORE: this machine was not switched by this script"
    #: THE PUBLIC GATE SERVES THE SWITCHED PRODUCT ONLY: its own rollback first, or « single » mode would be public
    [ ! -f "$ETC/public.env" ] || refuse "the public gate is applied: \`bash deploy/public-gate.sh rollback\` first"
    rm -f "$ETC/session.env"
    for u in "${SESSION_UNITS[@]}"; do rm -f "$UNITS_DIR/$u.service.d/oi-session.conf"; done
    for u in "$TRADER" "$WATCH"; do rm -f "$UNITS_DIR/$u.service.d/oi-no-trader.conf"; done
    "$SYSTEMCTL" disable --quiet --now "$SIGNER.service" || true
    rm -f "$UNITS_DIR/$SIGNER.service"
    if was "operator=written"; then rm -f "$MOMENTUM/operator.json"; fi
    "$SYSTEMCTL" daemon-reload
    for u in "${SESSION_UNITS[@]}"; do "$SYSTEMCTL" restart "$u.service"; done
    restore_trader rollback || true
    mv "$BEFORE" "$BEFORE.rolled-back-$(date -u +%Y%m%dT%H%M%SZ)"
    sleep "${OI_SWITCH_SETTLE_S:-20}"
    if check_single; then say "rolled back: « single » mode"; else refuse "rolled back, but a check fails above"; fi
    ;;
  trader)
    #: AFTER A ROLLBACK THAT LEFT THE TRADER STOPPED (the account was not flat): once it is, the trader as it was
    ! switched || refuse "switched: no trader while $ETC/session.env exists"
    BEFORE=$(ls -1 "$SWITCH_DIR"/before.txt.rolled-back-* 2>/dev/null | tail -n 1)
    [ -n "$BEFORE" ] || refuse "no rollback recorded in $SWITCH_DIR"
    restore_trader rollback || refuse "not flat yet: the trader stays stopped"
    ;;
  *)
    echo "usage: switch-to-session.sh prepare|preflight|apply|check|rollback|trader" >&2
    exit 2
    ;;
esac
