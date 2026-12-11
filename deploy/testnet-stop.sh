#!/usr/bin/env bash
# THE PUBLIC TESTNET COPY STOPPED AT MAINNET'S OPENING (beta Mainnet mandate, amendment 3.6 point 5: « la copie Testnet
# publique est arrêtée à l'ouverture, jusqu'à ce que ce budget partagé existe ou qu'elle ait sa propre adresse »):
# the two copies read Hyperliquid Mainnet from one IP under one ceiling of reads — rather than one budget shared
# between them, Testnet stops. Prepared, never applied here: `deploy/` is ratified by Vincent, and it runs at the
# opening only, by his GO.
#
#     bash deploy/testnet-stop.sh plan       # read only: what `stop` would stop, and its preconditions
#     bash deploy/testnet-stop.sh stop       # Testnet's units stopped and disabled, its site answering « closed »
#     bash deploy/testnet-stop.sh check      # every Testnet unit stopped, the closed site served, Mainnet untouched
#     bash deploy/testnet-stop.sh restore    # the site and every unit as `stop` found them
#
# WHAT STOPS: every Testnet unit `deploy/` describes — services, timers, path units —, timers and paths first, so that
# nothing starts a run once its service is stopped. WHAT STAYS: the machine's heartbeat, the alert template, the admin
# (on the tunnel only, never public), the watch of Mainnet from outside (`openinterests-outside-watch`), and every `openinterests-mainnet-*` unit, never named here. Its data, settings and
# code are kept: `restore` puts back exactly what was active and enabled.
set -euo pipefail

VERB="${1:-}"
REPO="${OI_REPO:-/root/openinterests}"
CADDY_ETC="${OI_CADDY_ETC:-/etc/caddy}"
STATE="${OI_TESTNET_STOP_STATE:-/var/lib/openinterests-testnet-stop}"
MAINNET_CURRENT="${OI_MAINNET_CURRENT:-/srv/openinterests-mainnet/current}"
SYSTEMCTL="${SYSTEMCTL:-systemctl}"
CADDY="${CADDY:-caddy}"
SITE="$CADDY_ETC/oi/testnet.caddy"
CLOSED="$REPO/deploy/gate/testnet-closed.caddy"
BEFORE="$STATE/before"

say() { echo "testnet-stop: $*"; }
refuse() { echo "testnet-stop: REFUSED — $*" >&2; exit 1; }
stopped() { [ -f "$BEFORE" ]; }

#: TESTNET'S UNITS, AS deploy/ DESCRIBES THEM: timers and paths first; the heartbeat, the alert template and the admin kept
units() {
  local f name kept
  for kind in timer path service; do
    for f in "$REPO"/deploy/openinterests-*."$kind"; do
      [ -e "$f" ] || continue
      name=$(basename "$f")
      case "$name" in
        openinterests-mainnet-*|openinterests-heartbeat.*|openinterests-alert@*|openinterests-admin.*) continue ;;
        openinterests-outside-watch.*) continue ;;    # it watches Mainnet from this machine, not Testnet
      esac
      echo "$name"
    done
  done
}

validate_caddy() {
  "$CADDY" validate --adapter caddyfile --config "$CADDY_ETC/Caddyfile" >/dev/null 2>&1
}

preconditions() {
  local bad=0
  [ -f "$SITE" ] || { echo "REFUSED  no Testnet site at $SITE (the public gate is not applied)"; bad=1; }
  [ -f "$CLOSED" ] || { echo "REFUSED  no closed site at $CLOSED"; bad=1; }
  [ -e "$MAINNET_CURRENT" ] || { echo "REFUSED  Mainnet's environment is not applied ($MAINNET_CURRENT): Testnet stops at its opening only"; bad=1; }
  stopped && { echo "REFUSED  already stopped ($BEFORE): \`restore\` first"; bad=1; }
  return $bad
}

case "$VERB" in
  plan)
    say "would stop and disable:"; units | sed 's/^/  /'
    say "would answer « Testnet is closed. » on its two names ($CLOSED over $SITE)"
    if preconditions; then say "every precondition holds"; else exit 1; fi ;;
  stop)
    preconditions || refuse "a precondition fails above — nothing done"
    install -d -m 700 "$STATE"
    #: WHAT `restore` PUTS BACK: each unit's state, and the site — written before anything changes
    { for u in $(units); do
        echo "$u $("$SYSTEMCTL" is-enabled "$u" 2>/dev/null || true) $("$SYSTEMCTL" is-active "$u" 2>/dev/null || true)"
      done; } > "$BEFORE.tmp"
    cp -p "$SITE" "$STATE/testnet.caddy.before"
    mv "$BEFORE.tmp" "$BEFORE"
    #: THE SITE FIRST: validated in place, else put back and nothing stopped
    install -m 644 "$CLOSED" "$SITE"
    if ! validate_caddy; then
      install -m 644 "$STATE/testnet.caddy.before" "$SITE"; rm -f "$BEFORE"
      refuse "Caddy refuses the closed site — the Testnet site put back, nothing stopped"
    fi
    "$SYSTEMCTL" reload caddy
    #: MASKED UNTIL THE NEXT BOOT BEFORE ANY STOP (Codex on the second pass): a pass still running would start, by its
    #: `ExecStartPost`, a service already stopped — a masked unit refuses any start; disabled, none starts at the boot
    for u in $(units); do "$SYSTEMCTL" mask --runtime "$u" >/dev/null 2>&1 || true; done
    for u in $(units); do "$SYSTEMCTL" stop "$u" || true; "$SYSTEMCTL" disable "$u" >/dev/null 2>&1 || true; done
    "$0" check ;;
  check)
    stopped || refuse "not stopped: nothing to check"
    bad=0
    #: STOPPED AND DISABLED, CONFIRMED (Codex on 0dc87ee5): only `inactive` or `failed` is stopped — `deactivating`, an
    #: unanswered read, anything else is not; an enabled unit (a timer above all) would start again at the next boot
    for u in $(units); do
      st=$("$SYSTEMCTL" is-active "$u" 2>/dev/null || true)
      case "$st" in inactive|failed) ;; *) echo "  $u ${st:-unread}: not confirmed stopped"; bad=1 ;; esac
      en=$("$SYSTEMCTL" is-enabled "$u" 2>/dev/null || true)
      case "$en" in enabled|enabled-runtime|alias|linked|linked-runtime) echo "  $u $en: would start again"; bad=1 ;; esac
    done
    cmp -s "$CLOSED" "$SITE" || { echo "  the site is not the closed one"; bad=1; }
    if [ $bad = 0 ]; then say "Testnet stopped, its site closed; Mainnet's units untouched"; else refuse "a check fails above"; fi ;;
  restore)
    stopped || refuse "not stopped: nothing to restore"
    install -m 644 "$STATE/testnet.caddy.before" "$SITE"
    validate_caddy || refuse "Caddy refuses the Testnet site put back — read $SITE"
    "$SYSTEMCTL" reload caddy
    for u in $(units); do "$SYSTEMCTL" unmask --runtime "$u" >/dev/null 2>&1 || true; done
    while read -r u enabled active; do
      case "$enabled" in
        enabled) "$SYSTEMCTL" enable "$u" >/dev/null 2>&1 ;;
        enabled-runtime) "$SYSTEMCTL" enable --runtime "$u" >/dev/null 2>&1 ;;   # as it was (Codex on the second pass)
      esac
      [ "$active" = active ] && "$SYSTEMCTL" start "$u"
    done < "$BEFORE"
    mv "$BEFORE" "$BEFORE.restored-$(date -u +%Y%m%dT%H%M%SZ)"
    say "Testnet's site and units as they were" ;;
  *)
    echo "usage: testnet-stop.sh plan|stop|check|restore" >&2; exit 2 ;;
esac
