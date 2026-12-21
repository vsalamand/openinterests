#!/usr/bin/env bash
# TESTNET'S PRODUCT STOPPED, NOW THAT MAINNET SERVES FROM ITS OWN MACHINE (2026-12-21). Everything the product reads runs
# on Mainnet's machine (`vps-mainnet`), the hl-flow collector included; the Testnet machine (`vps-annex`, the Annex since 2026-12-21, was `vps-fr`) keeps four roles
# only: the watch of Mainnet from outside, the receiving end of backup.yml's Testnet leg (sshd and python3, no unit of
# ours), occasional order trials without money, brought back by `restore` for the time of a trial, and the OI levels'
# collector (`openinterests-positions`, study 102-oi-levels: its reads spend this machine's IP, Mainnet's minute being
# spoken for; its aggregates served by the closed site, pulled by Mainnet). Its copy of the product would only spend
# Hyperliquid's reads and the machine for nobody. Prepared here, applied by hand on the Testnet machine only, never on
# Mainnet's.
#
#     bash deploy/testnet-stop.sh plan       # read only: what `stop` would stop and keep, and its preconditions
#     bash deploy/testnet-stop.sh stop       # Testnet's units stopped and disabled, its site answering « closed »
#     bash deploy/testnet-stop.sh check      # every Testnet unit stopped, the closed site served, the watch running
#     bash deploy/testnet-stop.sh site       # stopped: the repository's closed site served again, nothing started
#     bash deploy/testnet-stop.sh restore    # the site and every unit as `stop` found them (an order trial)
#
# THE PRECONDITION: Mainnet served from its own machine, seen from here as a visitor sees it — its app's address
# answering 200 with its page's marker (the outside watch's own check, scripts/machine/outside_watch.py). Testnet never
# stops while Mainnet does not answer.
# WHAT STOPS: every Testnet unit — each one `deploy/` describes and each one installed under /etc/systemd/system, so a
# unit retired from `deploy/` but still installed stops too —, timers and paths first, so that nothing starts a run once
# its service is stopped (openinterests-hl-flow, -spotting, -night among them). WHAT STAYS: the machine's heartbeat, the
# alert template, the admin (on the tunnel only, never public), the watch of Mainnet from outside
# (`openinterests-outside-watch`), and any `openinterests-mainnet-*` unit, never named here. Its data, settings and code
# are kept: `restore` puts back exactly what was active and enabled.
# WHILE STOPPED: `scripts/deploy_testnet.sh` fast-forwards the code, runs the outside watch once on it (`--dry-run`),
# rolls back if that fails, and installs, starts or restarts nothing; a `deploy/install-*.sh` would start its unit
# again: `restore` first. `restore` tries every unit, says each that did not come back and each that had failed before
# the stop (its failure reset by `stop` for the heartbeat), and exits 1 then.
set -euo pipefail

VERB="${1:-}"
REPO="${OI_REPO:-/root/openinterests}"
CADDY_ETC="${OI_CADDY_ETC:-/etc/caddy}"
STATE="${OI_TESTNET_STOP_STATE:-/var/lib/openinterests-testnet-stop}"
UNIT_DIR="${OI_UNIT_DIR:-/etc/systemd/system}"
MAINNET_URL="${OI_MAINNET_URL:-https://app.openinterests.trade/}"
MAINNET_MARKER="${OI_MAINNET_MARKER:-<title>Open Interests}"
SYSTEMCTL="${SYSTEMCTL:-systemctl}"
CADDY="${CADDY:-caddy}"
CURL="${CURL:-curl}"
SITE="$CADDY_ETC/oi/testnet.caddy"
CLOSED="$REPO/deploy/gate/testnet-closed.caddy"
BEFORE="$STATE/before"
WATCH=openinterests-outside-watch.timer

say() { echo "testnet-stop: $*"; }
refuse() { echo "testnet-stop: REFUSED — $*" >&2; exit 1; }
stopped() { [ -f "$BEFORE" ]; }

#: KEPT ON THE TESTNET MACHINE: the heartbeat, the alert template, the admin, the watch of Mainnet, any Mainnet unit
kept_name() {
  case "$1" in
    openinterests-mainnet-*|openinterests-heartbeat.*|openinterests-alert@*|openinterests-admin.*) return 0 ;;
    openinterests-outside-watch.*) return 0 ;;    # it watches Mainnet from this machine, not Testnet
    openinterests-positions.*) return 0 ;;        # the OI levels' collector reads on this machine's IP, for Mainnet
    openinterests-disk-watch.*) return 0 ;;       # this machine's own disk (incident of 2026-12-21)
    *@.*) return 0 ;;                             # a template is no unit to stop
  esac
  return 1
}

#: TESTNET'S UNITS, AS deploy/ DESCRIBES THEM AND AS THIS MACHINE HAS THEM INSTALLED: timers and paths first
units() {
  local f name kind
  for kind in timer path service; do
    for f in "$REPO"/deploy/openinterests-*."$kind" "$UNIT_DIR"/openinterests-*."$kind"; do
      [ -e "$f" ] || [ -L "$f" ] || continue
      name=$(basename "$f")
      kept_name "$name" || echo "$name"
    done | sort -u
  done
}

kept() {
  local f
  for f in "$REPO"/deploy/openinterests-*.*; do
    case "$f" in *.service|*.timer|*.path) ;; *) continue ;; esac
    kept_name "$(basename "$f")" && basename "$f"
  done | grep -v '^openinterests-mainnet-' || true
}

validate_caddy() {
  "$CADDY" validate --adapter caddyfile --config "$CADDY_ETC/Caddyfile" >/dev/null 2>&1
}

#: MAINNET ANSWERS AS A VISITOR SEES IT: 200 after redirects, its page holding its marker
mainnet_served() {
  local out
  out=$("$CURL" -sSL --max-time 20 -w '\n%{http_code}' "$MAINNET_URL" 2>/dev/null) || return 1
  [ "${out##*$'\n'}" = 200 ] || return 1
  case "${out%$'\n'*}" in *"$MAINNET_MARKER"*) return 0 ;; esac
  return 1
}

preconditions() {
  local bad=0
  [ -f "$SITE" ] || { echo "REFUSED  no Testnet site at $SITE (the public gate is not applied)"; bad=1; }
  [ -f "$CLOSED" ] || { echo "REFUSED  no closed site at $CLOSED"; bad=1; }
  mainnet_served || { echo "REFUSED  Mainnet is not served from its own machine: $MAINNET_URL did not answer 200 with « $MAINNET_MARKER »"; bad=1; }
  stopped && { echo "REFUSED  already stopped ($BEFORE): \`restore\` first"; bad=1; }
  return $bad
}

case "$VERB" in
  plan)
    say "would stop and disable:"; units | sed 's/^/  /'
    say "would keep:"; kept | sed 's/^/  /'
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
    #: THE CLOSED SITE AS SERVED, kept for `check`: a later edit of the repository's copy never fails a stop in place
    cp -p "$SITE" "$STATE/testnet.caddy.closed"
    #: MASKED UNTIL THE NEXT BOOT BEFORE ANY STOP (Codex on the second pass): a pass still running would start, by its
    #: `ExecStartPost`, a service already stopped. A runtime mask lives in /run/systemd/system, which systemd.unit(5)'s
    #: load path reads AFTER /etc/systemd/system: for a unit installed there, as ours are, the mask is shadowed and does
    #: not apply. What holds is the second pass below, which stops again whatever a pass started, and `check`.
    for u in $(units); do "$SYSTEMCTL" mask --runtime "$u" >/dev/null 2>&1 || true; done
    for u in $(units); do "$SYSTEMCTL" stop "$u" || true; "$SYSTEMCTL" disable "$u" >/dev/null 2>&1 || true; done
    for u in $(units); do
      case "$("$SYSTEMCTL" is-active "$u" 2>/dev/null || true)" in inactive|failed) ;; *) "$SYSTEMCTL" stop "$u" || true ;; esac
    done
    #: A UNIT LEFT FAILED IS RESET, the heartbeat would otherwise ping `/fail` for it every five minutes; ITS FAILURE IS
    #: SAID NOW AND AGAIN BY `restore` (recorded `failed` in $BEFORE): never silent across a stop and a restore
    was_failed=$(awk '$3 == "failed" { print $1 }' "$BEFORE" | tr '\n' ' ')
    for u in $(units); do "$SYSTEMCTL" reset-failed "$u" >/dev/null 2>&1 || true; done
    [ -z "$was_failed" ] || say "failed before the stop, reset, said again by \`restore\`: $was_failed"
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
    served="$STATE/testnet.caddy.closed"; [ -f "$served" ] || served="$CLOSED"
    cmp -s "$served" "$SITE" || { echo "  the site is not the closed one"; bad=1; }
    #: THE ROLE TESTNET KEEPS, CONFIRMED: the watch of Mainnet from outside still runs
    st=$("$SYSTEMCTL" is-active "$WATCH" 2>/dev/null || true)
    [ "$st" = active ] || { echo "  $WATCH ${st:-unread}: the watch of Mainnet is not running"; bad=1; }
    if [ $bad = 0 ]; then say "Testnet stopped, its site closed; the watch of Mainnet running"; else refuse "a check fails above"; fi ;;
  restore)
    stopped || refuse "not stopped: nothing to restore"
    #: EVERY UNIT TRIED, EVERY FAILURE COLLECTED: one unit that does not come back never leaves the others stopped
    missed=""
    install -m 644 "$STATE/testnet.caddy.before" "$SITE"
    if validate_caddy; then "$SYSTEMCTL" reload caddy || missed="$missed caddy(reload)"
    else missed="$missed site(Caddy refuses $SITE)"; fi
    while read -r u _; do "$SYSTEMCTL" unmask --runtime "$u" >/dev/null 2>&1 || true; done < "$BEFORE"
    while read -r u enabled active; do
      case "$enabled" in
        enabled) "$SYSTEMCTL" enable "$u" >/dev/null 2>&1 </dev/null || missed="$missed $u(enable)" ;;
        enabled-runtime) "$SYSTEMCTL" enable --runtime "$u" >/dev/null 2>&1 </dev/null || missed="$missed $u(enable)" ;;
      esac
      if [ "$active" = active ]; then "$SYSTEMCTL" start "$u" </dev/null || missed="$missed $u(start)"; fi
    done < "$BEFORE"
    was_failed=$(awk '$3 == "failed" { print $1 }' "$BEFORE" | tr '\n' ' ')
    #: SET ASIDE WHATEVER HAPPENED: `stop` works again, the record kept for reading
    mv "$BEFORE" "$BEFORE.restored-$(date -u +%Y%m%dT%H%M%SZ)"
    [ -z "$was_failed" ] || echo "testnet-stop: failed before the stop (reset by it, not started here): $was_failed" >&2
    [ -z "$missed" ] || refuse "restored but for:$missed"
    [ -z "$was_failed" ] || refuse "restored; read the units that had failed before the stop"
    say "Testnet's site and units as they were" ;;
  site)
    #: THE REPOSITORY'S CLOSED SITE ON A MACHINE ALREADY STOPPED (both reviews of #1808: the OI levels' public path
    #: added after the stop, `stop` refused and `restore` would have started Testnet's product for the time of it):
    #: validated in place, else the one served put back; then kept for `check`
    stopped || refuse "not stopped: \`stop\` installs the closed site"
    cp -p "$SITE" "$STATE/testnet.caddy.site-before"
    install -m 644 "$CLOSED" "$SITE"
    if ! validate_caddy; then
      install -m 644 "$STATE/testnet.caddy.site-before" "$SITE"
      refuse "Caddy refuses the repository's closed site — the one served put back"
    fi
    if ! "$SYSTEMCTL" reload caddy; then
      install -m 644 "$STATE/testnet.caddy.site-before" "$SITE"
      refuse "Caddy's reload failed — the one served put back"
    fi
    cp -p "$SITE" "$STATE/testnet.caddy.closed"
    "$0" check ;;
  *)
    echo "usage: testnet-stop.sh plan|stop|check|site|restore" >&2; exit 2 ;;
esac
