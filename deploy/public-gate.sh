#!/usr/bin/env bash
# THE PUBLIC GATE — the Testnet copy on real names in HTTPS, closed by password (beta Mainnet mandate §9.1; §11.2 and
# lot L10: the signer's trials on real names, in Chrome, Firefox and Safari). On the VPS, as root, from the code deployed
# by scripts/deploy_testnet.sh, AFTER VINCENT'S RATIFICATION AND HIS TWO DNS RECORDS (PORTE-PUBLIQUE.md):
#
#     bash deploy/public-gate.sh prepare    # every precondition read — session mode, the August password, the settings,
#                                           # the Caddy configuration staged and validated, the DNS — nothing changed
#     bash deploy/public-gate.sh apply      # Caddy's sites, the two public origins, the firewall, restarts, then check
#     bash deploy/public-gate.sh check      # the served gate, read from the public names (after apply)
#     bash deploy/public-gate.sh refresh    # an applied gate's Caddy files from the repo, its cookie's token kept; reload
#                                           # and check — the firewall, the units, public.env, the password untouched
#     bash deploy/public-gate.sh rollback   # the previous Caddyfile, the tunnel's origins, the firewall as it was
#
# WHAT IT SERVES: https://testnet.openinterests.trade (the dashboard, 127.0.0.1:8787) and
# https://sign-testnet.openinterests.trade (the signer's page, 127.0.0.1:8791), names of deploy/gate/public.env. The
# admin (8788), the decisions service (8789), the editor (8790) and the hypotheses admin (8792) stay on 127.0.0.1, reached by the SSH tunnel only.
# THE APP'S HOST IS CLOSED BY THE AUGUST GATE'S PASSWORD (user `vincent`, OI_WEB_PASSWORD of /root/openinterests/.env,
# sent to Vincent on Telegram on 2026-08-08): read here to write its bcrypt hash for Caddy, and to check — never printed,
# never on a command line. Nothing here creates a key, a password or a secret; no file of secrets is printed.
# THE GATE'S COOKIE (deploy/gate/Caddyfile, `oi_app`): once the password is accepted, Caddy gives `oi_gate`, whose token
# lets the browser in without the password. The token is drawn here (32 bytes of /dev/urandom) into
# /etc/caddy/oi-gate.caddy, readable by Caddy only: never printed, never on a command line, never in the repo.
#
# THE SWITCH STAYS ONE FILE (deploy/switch-to-session.sh): this gate adds a second one, /etc/openinterests/public.env,
# read after it (zz-oi-public.conf) by the four units that read the switch. Its two origins replace the tunnel's:
# once applied, the app signs in on its public name only — the tunnel still reaches the admin.
set -euo pipefail
OI_HOME="${OI_HOME:-/root/openinterests}"
ETC="${OI_ETC:-/etc/openinterests}"
UNITS_DIR="${OI_SYSTEMD:-/etc/systemd/system}"
CADDY_ETC="${OI_CADDY_ETC:-/etc/caddy}"
GATE_DIR="${OI_GATE_DIR:-/var/backups/openinterests-gate}"
CADDY_LOG="${OI_CADDY_LOG:-/var/log/caddy}"
UFW_DEFAULTS="${OI_UFW_DEFAULTS:-/etc/default/ufw}"
SYSTEMCTL="${SYSTEMCTL:-systemctl}"
CURL="${CURL:-curl}"
CADDY="${CADDY:-caddy}"
UFW="${UFW:-ufw}"
GETENT="${GETENT:-getent}"
SS="${SS:-ss}"
IP_CMD="${IP_CMD:-ip}"
SSHD="${SSHD:-sshd}"
PY="${OI_PY:-$OI_HOME/.venv/bin/python}"
SECRETS="$OI_HOME/.env"
PUBLIC="$OI_HOME/deploy/gate"
#: THE FOUR UNITS THAT READ THE SWITCH'S SETTINGS, and so the gate's origins
UNITS=(openinterests-approval openinterests-strategy-editor openinterests-dashboard openinterests-signer)
#: THE PORTS THAT NEVER LISTEN OUTSIDE 127.0.0.1: dashboard, admin, decisions, editor, signer, hypotheses admin
LOCAL_PORTS="8787 8788 8789 8790 8791 8792"
BEFORE="$GATE_DIR/before.txt"

say() { echo "gate: $*"; }
refuse() { echo "gate: REFUSED — $*" >&2; exit 1; }
applied() { [ -f "$ETC/public.env" ]; }
setting() { grep -m1 "^$1=" "$2" 2>/dev/null | cut -d= -f2- || true; }
APP=$(setting OI_PUBLIC_ORIGIN "$PUBLIC/public.env")
SIGNER=$(setting OI_SIGNER_ORIGIN "$PUBLIC/public.env")
APP_HOST=${APP#https://}
SIGNER_HOST=${SIGNER#https://}

#: THE AUGUST GATE'S PASSWORD, for Caddy's hash and the check's requests — into a pipe, never an argument or a line out
password() { grep -m1 '^OI_WEB_PASSWORD=' "$SECRETS" | cut -d= -f2-; }
hash_of_stdin() {
  local h
  h=$("$CADDY" hash-password 2>/dev/null) || return 1
  case "$h" in '$2a$'*|'$2b$'*) echo "$h" ;; *) return 1 ;; esac
}
users_file() {  # users_file <path> [throwaway]: `vincent <bcrypt>`, readable by Caddy only
  local h
  #: CADDY READS ONE LINE FROM A PIPE, ITS NEWLINE DROPPED
  if [ "${2:-}" = throwaway ]; then h=$({ head -c 24 /dev/urandom | od -An -tx1 | tr -d ' \n'; echo; } | hash_of_stdin)
  else h=$(password | hash_of_stdin); fi
  [ -n "$h" ] || return 1
  ( umask 077; printf 'vincent %s\n' "$h" > "$1" )
  if "$GETENT" group caddy >/dev/null 2>&1; then chgrp caddy "$1" && chmod 640 "$1"; fi
}
#: THE COOKIE'S TOKEN, READ FROM ITS FILE BY THE SHELL ITSELF — nothing when there is no file or no token in it
gate_token() {  # gate_token <path>
  local re='oi_gate=([0-9a-f]{64});' text
  [ -f "$1" ] || return 0
  text=$(<"$1")
  if [[ $text =~ $re ]]; then echo "${BASH_REMATCH[1]}"; fi
}
cookie_file() {  # cookie_file <path> [keep]: Caddy's two snippets of the gate's cookie, readable by Caddy only; with
                 # `keep`, the token of the file already there stays — the browsers let in are not asked again
  local t=""
  if [ "${2:-}" = keep ]; then t=$(gate_token "$1"); fi
  [ -n "$t" ] || t=$(head -c 32 /dev/urandom | od -An -tx1 | tr -d ' \n')
  [[ $t =~ ^[0-9a-f]{64}$ ]] || return 1
  #: PRINTF IS THE SHELL'S OWN: the token is written without ever being an argument of a program
  ( umask 077
    printf '%s\n' "# THE GATE'S COOKIE — written by deploy/public-gate.sh (cookie_file) on this machine, never in the repo." \
      "# Imported by /etc/caddy/Caddyfile; \`public-gate.sh refresh\` keeps its token, \`rollback\` removes it." > "$1"
    printf '(oi_gate_passed) {\n\t@oi_gate_passed header_regexp Cookie "(^|;\\s*)oi_gate=%s(;|$)"\n}\n' "$t" >> "$1"
    printf '(oi_gate_set) {\n\theader Set-Cookie "oi_gate=%s; Path=/; Max-Age=2592000; Secure; HttpOnly; SameSite=Lax"\n}\n' \
      "$t" >> "$1" )
  if "$GETENT" group caddy >/dev/null 2>&1; then chgrp caddy "$1" && chmod 640 "$1"; fi
}

ssh_port() { local p; p=$("$SSHD" -T 2>/dev/null | awk '$1=="port"{print $2; exit}') || true; echo "${p:-22}"; }
machine_ipv4() {
  if [ -n "${OI_PUBLIC_IPV4:-}" ]; then echo "$OI_PUBLIC_IPV4"; return; fi
  "$IP_CMD" -4 -o addr show scope global | awk '{print $4}' | cut -d/ -f1
}

#: EACH PRECONDITION, SAID `ok` OR `REFUSED`; the count of those refused is the status
PRE_REFUSED=0
ok() { echo "ok       $*"; }
no() { echo "REFUSED  $*"; PRE_REFUSED=$((PRE_REFUSED + 1)); }

check_dns() {
  local here h v4 v6 a
  here=$(machine_ipv4 | tr '\n' ' ' || true)
  for h in "$APP_HOST" "$SIGNER_HOST"; do
    v4=$("$GETENT" ahostsv4 "$h" 2>/dev/null | awk '{print $1}' | sort -u | tr '\n' ' ' || true)
    #: glibc answers an IPv4 mapped (::ffff:a.b.c.d) for a name without AAAA: not an IPv6 record
    v6=$("$GETENT" ahostsv6 "$h" 2>/dev/null | awk '{print $1}' | grep -v '^::ffff:' | sort -u | tr '\n' ' ' || true)
    if [ -z "$v4" ]; then no "dns: $h does not resolve (its A record, DNS only, at Cloudflare)"; continue; fi
    if [ -n "$v6" ]; then no "dns: $h has an AAAA record ($v6): this VPS's IPv6 does not route — remove it"; continue; fi
    for a in $v4; do
      case " $here " in
        *" $a "*) ;;
        *) no "dns: $h points at $a, not this machine ($here) — proxied (orange cloud)? it must be DNS only"; continue 2 ;;
      esac
    done
    ok "dns: $h → $v4(this machine, no AAAA)"
  done
}

check_settings() {
  local net port
  net=$(grep -m1 '^Environment=OI_NETWORK=' "$OI_HOME/deploy/openinterests-signer.service" | cut -d= -f3 || true)
  port=$(sed -n 's/^ExecStart=.*--port \([0-9]*\)$/\1/p' "$OI_HOME/deploy/openinterests-signer.service")
  #: THE CODE'S OWN CHECKS (switch_preflight.check_settings: one mode, no trader, the signer apart — https on another
  #: host, M3 —, trading on the units' network, I4), on the switch's settings with the gate's over them
  local said
  said=$("$PY" - "$OI_HOME" "$ETC/session.env" "$PUBLIC/public.env" "$net" "$port" 2>/dev/null <<'PY'
import sys
from pathlib import Path
home, session, public, net, port = sys.argv[1:]
sys.path.insert(0, home + "/scripts/machine")
import switch_preflight as P
try:
    print("ok       settings:", P.check_settings({**P.read_settings(Path(session)), **P.read_settings(Path(public))},
                                                 net, port))
except P.Refused as exc:
    print("REFUSED  settings:", exc)
    raise SystemExit(1)
PY
) && { echo "$said"; return; }
  case "$said" in REFUSED*) echo "$said" ;; *) echo "REFUSED  settings: the code's check did not run ($PY)" ;; esac
  PRE_REFUSED=$((PRE_REFUSED + 1))
}

stage_and_validate() {
  local stage
  stage=$(mktemp -d "${TMPDIR:-/tmp}/oi-stage.XXXXXX")
  mkdir -p "$stage/oi"
  #: EVERY PATH STAGED, THE LOG INCLUDED: a validation run as root opens its log (Codex review of fce0f6c1)
  sed "s#/etc/caddy/#$stage/#g; s#/var/log/caddy/#$stage/#g" "$PUBLIC/Caddyfile" > "$stage/Caddyfile"
  cp "$PUBLIC/testnet.caddy" "$stage/oi/testnet.caddy"
  if ! users_file "$stage/oi-gate.users" throwaway; then no "caddy: cannot hash a password"; rm -rf "$stage"; return; fi
  if ! cookie_file "$stage/oi-gate.caddy"; then no "caddy: cannot write the gate's cookie"; rm -rf "$stage"; return; fi
  if "$CADDY" validate --adapter caddyfile --config "$stage/Caddyfile" >/dev/null 2>&1; then
    ok "caddy: $("$CADDY" version | head -n 1); the gate's configuration validates (staged)"
  else
    no "caddy: the gate's configuration does not validate on this Caddy (staged in $stage, kept)"; return
  fi
  rm -rf "$stage"
}

preconditions() {
  PRE_REFUSED=0
  if [ -f "$ETC/session.env" ]; then ok "switch: session mode ($ETC/session.env)"
  else no "switch: not in session mode — the gate serves the switched product only (deploy/switch-to-session.sh)"; fi
  if [ -n "$APP_HOST" ] && [ -n "$SIGNER_HOST" ] && [ "$APP" = "https://$APP_HOST" ]; then
    ok "names: app $APP, signer $SIGNER"
  else no "names: $PUBLIC/public.env names no https origins"; fi
  if "$CADDY" version >/dev/null 2>&1; then :; else no "caddy: not installed"; fi
  if "$UFW" version >/dev/null 2>&1; then ok "firewall: ufw present"; else no "firewall: ufw not installed"; fi
  if grep -q '^OI_WEB_PASSWORD=.' "$SECRETS" 2>/dev/null; then ok "password: the August gate's (OI_WEB_PASSWORD, not read out)"
  else no "password: no OI_WEB_PASSWORD in $SECRETS — the gate's password is a decision of Vincent's, never made here"; fi
  if [ -L "$CADDY_LOG" ]; then no "caddy log: $CADDY_LOG is a link — refused, it would be given to Caddy's user"
  else ok "caddy log: $CADDY_LOG, a folder Caddy writes its log in"; fi
  check_settings
  stage_and_validate
  check_dns
  return "$PRE_REFUSED"
}

#: CADDY'S LOG FOLDER, GIVEN TO CADDY'S USER BEFORE ANY RELOAD (Codex review of fce0f6c1) — THE FOLDER ONLY: Caddy
#: creates its log itself, as its own user. Root never touches nor chowns a file in a folder Caddy can write: a link
#: planted there would hand its target over (security review of 905acf13). The folder itself is never a link
#: (a precondition), and lives in root's /var/log, where Caddy cannot put one
caddy_log() {
  install -d -m 755 "$CADDY_LOG"
  if "$GETENT" passwd caddy >/dev/null 2>&1; then chown -h caddy:caddy "$CADDY_LOG"; fi
}
#: THE INSTALLED CONFIGURATION VALIDATED AS IT IS — its imports resolved in place —, its log written in a scratch folder
validate_installed() {
  local scratch rc=0
  scratch=$(mktemp -d "${TMPDIR:-/tmp}/oi-validate.XXXXXX")
  sed "s#/var/log/caddy/#$scratch/#g" "$CADDY_ETC/Caddyfile" > "$CADDY_ETC/.oi-validate.Caddyfile"
  "$CADDY" validate --adapter caddyfile --config "$CADDY_ETC/.oi-validate.Caddyfile" >/dev/null 2>&1 || rc=1
  rm -rf "$scratch" "$CADDY_ETC/.oi-validate.Caddyfile"
  return $rc
}
#: UFW'S TWO DEFAULTS, AS ITS CONFIGURATION HOLDS THEM WHETHER IT IS ON OR NOT (Codex review of fce0f6c1)
ufw_default() {  # ufw_default INPUT|OUTPUT → deny | allow | reject
  case "$(sed -n "s/^DEFAULT_$1_POLICY=\"\{0,1\}\([A-Z]*\)\"\{0,1\}$/\1/p" "$UFW_DEFAULTS" 2>/dev/null)" in
    DROP) echo deny ;; ACCEPT) echo allow ;; REJECT) echo reject ;; *) echo "" ;;
  esac
}
ufw_on() { "$UFW" status | grep -q '^Status: active'; }
ufw_has() { "$UFW" show added 2>/dev/null | grep -qx "ufw allow $1"; }

#: A REQUEST AS ONE VISITOR: `auth` with the password, `cookie` with the gate's cookie — each into a pipe, never an
#: argument —, `forged` with a cookie of the gate's name and a wrong token, `anon` with neither
as_visitor() {  # as_visitor <auth|cookie|forged|anon> <curl arguments…>
  local who=$1; shift
  case "$who" in
    auth) printf 'user = "vincent:%s"\n' "$(password)" | "$CURL" -s --max-time 20 -K - "$@" ;;
    cookie) printf 'cookie = "oi_gate=%s"\n' "$(gate_token "$CADDY_ETC/oi-gate.caddy")" | "$CURL" -s --max-time 20 -K - "$@" ;;
    forged) "$CURL" -s --max-time 20 -b "oi_gate=$(printf '%064d' 0)" "$@" ;;
    *) "$CURL" -s --max-time 20 "$@" ;;
  esac
}
code_of() {  # code_of <visitor> <url> — the status, or 000 when nothing answers (curl prints 000 and fails)
  local c
  c=$(as_visitor "$1" -o /dev/null -w '%{http_code}' "$2" || true)
  echo "${c:-000}"
}
heads_of() { as_visitor "$1" -D - -o /dev/null "$2" | tr -d '\r' || true; }  # heads_of <visitor> <url>
body_of() { as_visitor auth "$1" || true; }

check_listeners() {
  local bad=0 addr port
  while read -r addr; do
    port=${addr##*:}
    case " $LOCAL_PORTS " in
      *" $port "*) case "$addr" in 127.0.0.1:*|'[::1]':*) ;; *) echo "  EXPOSED $addr"; bad=1 ;; esac ;;
    esac
  done < <("$SS" -Hltn | awk '{print $4}')
  [ $bad = 0 ] && echo "  ports $LOCAL_PORTS on 127.0.0.1 only"
  return $bad
}

check_public() {
  local bad=0 st code h
  for u in caddy "${UNITS[@]}"; do
    st=$("$SYSTEMCTL" is-active "$u" || true); echo "  $u $st"; [ "$st" = active ] || bad=1
  done
  check_listeners || bad=1
  if ufw_on && ufw_has 80/tcp && ufw_has 443/tcp && ufw_has "$(ssh_port)/tcp"; then
    echo "  firewall on: ssh, 80, 443"
  else echo "  firewall NOT as applied"; bad=1; fi
  #: THE GATE CLOSED: no page without the password nor the gate's cookie, Caddy's own answer — and a refusal never
  #: gives the cookie, to a visitor with a wrong token neither
  for who in anon forged; do
    code=$(code_of "$who" "$APP/markets/"); h=$(heads_of "$who" "$APP/markets/")
    if grep -qi '^set-cookie:.*oi_gate=' <<<"$h"; then echo "  $APP/markets/ $code GIVES THE GATE'S COOKIE ($who)"; bad=1
    else echo "  $APP/markets/ $code without the password ($who), no cookie given"; fi
    [ "$code" = 401 ] && grep -qi '^www-authenticate: basic' <<<"$h" || bad=1
  done
  #: THE PASSWORD GIVES THE COOKIE, THE COOKIE PASSES WITHOUT THE PASSWORD (its value never printed)
  h=$(heads_of auth "$APP/markets/")
  if grep -qi '^set-cookie: oi_gate=[0-9a-f]\{64\}; .*HttpOnly' <<<"$h"; then echo "  the password gives the gate's cookie"
  else echo "  the password does not give the gate's cookie"; bad=1; fi
  code=$(code_of cookie "$APP/markets/"); h=$(heads_of cookie "$APP/markets/")
  echo "  markets/ $code with the gate's cookie, without the password"
  [ "$code" = 200 ] && ! grep -qi '^www-authenticate:' <<<"$h" || bad=1
  #: WITH IT, THE APP: Markets for anyone, the sign-in in session mode for nobody yet
  code=$(code_of auth "$APP/markets/"); echo "  markets/ $code"; [ "$code" = 200 ] || bad=1
  h=$(body_of "$APP/api/account/me"); echo "  /api/account/me $h"
  case "$h" in *'"address": null'*) ;; *) bad=1 ;; esac
  h=$(heads_of auth "$APP/markets/")
  grep -qi '^strict-transport-security: max-age=' <<<"$h" && grep -qi '^x-robots-tag: noindex' <<<"$h" \
    && grep -qi "^content-security-policy: frame-ancestors 'self'" <<<"$h" || { echo "  app headers incomplete"; bad=1; }
  #: THE SIGNER'S CALL PASSES THE GATE: the decisions service's own answer, never Caddy's 401
  code=$(code_of anon "$APP/api/orders/prepared?id=0"); h=$(heads_of anon "$APP/api/orders/prepared?id=0")
  echo "  prepared $code without the password"
  ! grep -qi '^www-authenticate: basic' <<<"$h" && [ "$code" != 000 ] || bad=1
  #: THE SIGNER, FRAMED BY THE PUBLIC APP ONLY
  h=$(heads_of anon "$SIGNER/")
  if grep -qi "^content-security-policy:.*frame-ancestors $APP;" <<<"$h" && grep -qi '^strict-transport-security:' <<<"$h"
  then echo "  signer framed by $APP"; else echo "  signer: $(grep -i '^content-security-policy:' <<<"$h" || echo no policy)"; bad=1; fi
  #: HTTP LEADS TO HTTPS
  code=$(code_of anon "http://$APP_HOST/"); echo "  http://$APP_HOST/ $code"; [ "$code" = 308 ] || bad=1
  return $bad
}

#: ONE GATE COMMAND THAT CHANGES THINGS AT A TIME (Codex review of 928474f9): apply, refresh and rollback take one lock
#: before they read any state and hold it to their end — two refreshes at once could snapshot each other's unchecked
#: configuration. `mkdir` is atomic (no flock on every machine); a lock held refuses at once, changing nothing, and a
#: stale one is never broken here: removed by hand, once no gate command runs. prepare and check take none
LOCK="$GATE_DIR/.lock"
lock() {
  [ -d "$GATE_DIR" ] || install -d -m 700 "$GATE_DIR"
  mkdir "$LOCK" 2>/dev/null || refuse "another gate command holds $LOCK — if none runs (a stale lock), remove it by hand: rmdir $LOCK"
  trap 'rmdir "${LOCK:?}" 2>/dev/null || true' EXIT
}
case "${1:-}" in apply|refresh|rollback) lock ;; esac

case "${1:-}" in
  prepare)
    if preconditions; then
      say "every precondition holds; \`apply\` would: Caddyfile + $CADDY_ETC/oi/testnet.caddy + the gate's cookie,"
      say "$ETC/public.env and its drop-in on ${UNITS[*]}; ufw allow $(ssh_port)/tcp, 80/tcp, 443/tcp, deny the rest in; restarts; caddy reload"
    else
      say "$PRE_REFUSED refused — no gate"; exit 1
    fi
    ;;
  apply)
    ! applied || refuse "already applied ($ETC/public.env exists)"
    preconditions || refuse "a precondition does not hold; nothing changed"
    install -d -m 700 "$GATE_DIR"
    SSH_PORT=$(ssh_port)
    #: WHAT A ROLLBACK PUTS BACK: the Caddyfile, the firewall's state, default and the rules the gate adds
    {
      ufw_on && echo "ufw=active" || echo "ufw=inactive"
      echo "incoming=$(ufw_default INPUT)"
      echo "outgoing=$(ufw_default OUTPUT)"
      [ "$("$SYSTEMCTL" is-active caddy || true)" = active ] && echo "caddy=active" || echo "caddy=inactive"
      for r in 80/tcp 443/tcp; do ufw_has "$r" && echo "rule $r=present" || echo "rule $r=absent"; done
      [ -f "$CADDY_ETC/Caddyfile" ] && echo "caddyfile=kept" || echo "caddyfile=none"
    } > "$BEFORE"
    [ ! -f "$CADDY_ETC/Caddyfile" ] || cp -p "$CADDY_ETC/Caddyfile" "$GATE_DIR/Caddyfile.before"
    put_caddy_back() {
      rm -f "$CADDY_ETC/oi/testnet.caddy" "$CADDY_ETC/oi-gate.users" "$CADDY_ETC/oi-gate.caddy"
      rmdir "$CADDY_ETC/oi" 2>/dev/null || true
      if grep -qx caddyfile=kept "$BEFORE"; then install -m 644 "$GATE_DIR/Caddyfile.before" "$CADDY_ETC/Caddyfile"
      else rm -f "$CADDY_ETC/Caddyfile"; fi
    }
    #: CADDY FIRST, VALIDATED IN PLACE: a configuration that does not validate puts the previous one back, nothing else
    caddy_log
    install -d -m 755 "$CADDY_ETC/oi"
    users_file "$CADDY_ETC/oi-gate.users" || { put_caddy_back; mv "$BEFORE" "$BEFORE.aborted-$(date -u +%Y%m%dT%H%M%SZ)"
                                               refuse "the password could not be hashed; the previous Caddyfile is back"; }
    cookie_file "$CADDY_ETC/oi-gate.caddy" || { put_caddy_back; mv "$BEFORE" "$BEFORE.aborted-$(date -u +%Y%m%dT%H%M%SZ)"
                                                refuse "the gate's cookie could not be written; the previous Caddyfile is back"; }
    install -m 644 "$PUBLIC/testnet.caddy" "$CADDY_ETC/oi/testnet.caddy"
    install -m 644 "$PUBLIC/Caddyfile" "$CADDY_ETC/Caddyfile"
    if ! validate_installed; then
      put_caddy_back
      mv "$BEFORE" "$BEFORE.aborted-$(date -u +%Y%m%dT%H%M%SZ)"
      refuse "the installed configuration does not validate; the previous Caddyfile is back, nothing else installed"
    fi
    #: THE TWO PUBLIC ORIGINS, READ AFTER THE SWITCH'S
    install -m 644 "$PUBLIC/public.env" "$ETC/public.env"
    for u in "${UNITS[@]}"; do
      install -d -m 755 "$UNITS_DIR/$u.service.d"
      install -m 644 "$PUBLIC/zz-oi-public.conf" "$UNITS_DIR/$u.service.d/zz-oi-public.conf"
    done
    #: THE FIREWALL: SSH FIRST — never a rule that closes this session —, then the web, then on
    "$UFW" allow "$SSH_PORT/tcp" >/dev/null
    "$UFW" allow 80/tcp >/dev/null
    "$UFW" allow 443/tcp >/dev/null
    "$UFW" default deny incoming >/dev/null
    "$UFW" default allow outgoing >/dev/null
    "$UFW" --force enable >/dev/null
    "$SYSTEMCTL" daemon-reload
    for u in "${UNITS[@]}"; do "$SYSTEMCTL" restart "$u.service"; done
    if [ "$("$SYSTEMCTL" is-active caddy || true)" = active ]; then "$SYSTEMCTL" reload caddy
    else "$SYSTEMCTL" enable --quiet --now caddy; fi
    #: THE CERTIFICATES: Caddy asks Let's Encrypt at its reload, within seconds once the names point here
    sleep "${OI_GATE_SETTLE_S:-30}"
    if check_public; then
      say "applied: $APP and $SIGNER, closed by password; the tunnel reaches the admin"
    else
      refuse "applied, but a check fails above — run \`$0 rollback\` unless it is understood"
    fi
    ;;
  refresh)
    applied || refuse "not applied ($ETC/public.env absent): \`apply\` installs the gate"
    install -d -m 700 "$GATE_DIR"
    #: WHAT A FAILED REFRESH PUTS BACK: the three files as they are now — a file absent stays absent
    PREV=$(mktemp -d "$GATE_DIR/refresh.XXXXXX")
    REFRESHED=("Caddyfile" "oi/testnet.caddy" "oi-gate.caddy")
    for f in "${REFRESHED[@]}"; do
      [ ! -f "$CADDY_ETC/$f" ] || cp -p "$CADDY_ETC/$f" "$PREV/${f##*/}"
    done
    files_back() {  # the three files as they were, the snapshot kept
      for f in "${REFRESHED[@]}"; do
        if [ -f "$PREV/${f##*/}" ]; then cp -p "$PREV/${f##*/}" "$CADDY_ETC/$f"; else rm -f "${CADDY_ETC:?}/${f:?}"; fi
      done
    }
    put_back() { files_back; rm -rf "${PREV:?}"; }
    #: THE COOKIE FIRST — the new Caddyfile imports it —, ITS TOKEN KEPT when there is one: no browser asked again
    cookie_file "$CADDY_ETC/oi-gate.caddy" keep || { put_back; refuse "the gate's cookie could not be written; nothing changed"; }
    install -m 644 "$PUBLIC/testnet.caddy" "$CADDY_ETC/oi/testnet.caddy" && install -m 644 "$PUBLIC/Caddyfile" \
      "$CADDY_ETC/Caddyfile" || { put_back; refuse "the repo's Caddy files could not be installed; the previous files are back"; }
    if ! validate_installed; then
      put_back; refuse "the repo's configuration does not validate here; the previous files are back, Caddy untouched"
    fi
    #: A RELOAD THAT FAILS LEAVES CADDY ON THE CONFIGURATION IT RUNS: the files it was read from are put back
    if ! "$SYSTEMCTL" reload caddy; then
      put_back; refuse "Caddy did not reload; the previous files are back, Caddy serves what it served"
    fi
    sleep "${OI_GATE_SETTLE_S:-30}"
    if check_public; then
      rm -rf "${PREV:?}"; say "refreshed: $APP's gate from the repo, its cookie's token kept"; exit 0
    fi
    #: A SERVED GATE THAT FAILS ITS CHECK IS NOT LEFT SERVING (Codex review of c232d5d7): the previous files back,
    #: reloaded, checked again — the snapshot removed only once that check passes, else kept and named
    echo "gate: the refreshed gate fails a check above — putting the previous files back"
    files_back
    if ! "$SYSTEMCTL" reload caddy; then
      refuse "the refreshed gate failed its check; the previous files are back but Caddy did not reload them — it may still serve the refreshed gate; they are kept in $PREV"
    fi
    sleep "${OI_GATE_SETTLE_S:-30}"
    if check_public; then
      rm -rf "${PREV:?}"
      refuse "the refreshed gate failed its check; the previous files are back, reloaded, and their check passes"
    fi
    refuse "the refreshed gate failed its check; the previous files are back and reloaded, but their check fails too; they are kept in $PREV"
    ;;
  check)
    if applied; then check_public
    else say "not applied: the app is read through the tunnel"; check_listeners; fi
    ;;
  rollback)
    [ -f "$BEFORE" ] || refuse "no $BEFORE: this gate was not applied by this script"
    was() { grep -qx "$1" "$BEFORE"; }
    rm -f "$ETC/public.env"
    for u in "${UNITS[@]}"; do rm -f "$UNITS_DIR/$u.service.d/zz-oi-public.conf"; done
    rm -f "$CADDY_ETC/oi/testnet.caddy" "$CADDY_ETC/oi-gate.users" "$CADDY_ETC/oi-gate.caddy"
    rmdir "$CADDY_ETC/oi" 2>/dev/null || true
    if was caddyfile=kept; then install -m 644 "$GATE_DIR/Caddyfile.before" "$CADDY_ETC/Caddyfile"
    else rm -f "$CADDY_ETC/Caddyfile"; fi
    #: THE FIREWALL AS IT WAS: the gate's rules removed, the SSH rule kept (removing it could close the session)
    for r in 80/tcp 443/tcp; do if was "rule $r=absent"; then "$UFW" delete allow "$r" >/dev/null || true; fi; done
    for d in incoming outgoing; do
      v=$(sed -n "s/^$d=//p" "$BEFORE")
      [ -z "$v" ] || "$UFW" default "$v" "$d" >/dev/null
    done
    if was ufw=inactive; then "$UFW" --force disable >/dev/null; fi
    "$SYSTEMCTL" daemon-reload
    for u in "${UNITS[@]}"; do "$SYSTEMCTL" restart "$u.service"; done
    #: CADDY NO LONGER SERVES THE GATE — never left serving it from memory (Codex review of fce0f6c1): stopped if it had
    #: no configuration or was not running, else its previous configuration reloaded, or the rollback stops here
    if was caddyfile=none || was caddy=inactive; then "$SYSTEMCTL" stop caddy
    elif ! "$SYSTEMCTL" reload caddy; then
      refuse "the previous Caddyfile is back but Caddy did not reload it — it may still serve the gate; \`systemctl restart caddy\`"
    fi
    mv "$BEFORE" "$BEFORE.rolled-back-$(date -u +%Y%m%dT%H%M%SZ)"
    sleep "${OI_GATE_SETTLE_S:-30}"
    code=$(code_of anon "$APP/markets/")
    echo "  $APP/markets/ ${code} (000: no longer served)"
    [ "$code" = 000 ] || refuse "rolled back, but $APP still answers $code"
    #: THE SWITCH'S OWN CHECK: session mode on the tunnel's origins again
    if bash "$OI_HOME/deploy/switch-to-session.sh" check; then say "rolled back: the tunnel's origins, the previous Caddyfile"
    else refuse "rolled back, but a check fails above"; fi
    ;;
  *)
    echo "usage: public-gate.sh prepare|apply|check|refresh|rollback" >&2
    exit 2
    ;;
esac
