#!/usr/bin/env bash
# THE MAINNET ENVIRONMENT BESIDE TESTNET, ON THE SAME VPS — WITHOUT TRADING (beta Mainnet mandate §9.1, §9.2, §11.6).
# On the VPS, as root, AFTER VINCENT'S RATIFICATION, HIS DECISION ON THE MACHINE (§9.2), HIS THREE DNS RECORDS AND THE
# MAINNET BOT'S SETTINGS FILE (PORTE-PUBLIQUE.md), with the public gate applied (deploy/public-gate.sh):
#
#     bash deploy/mainnet-env.sh prepare <sha>   # the frozen release built beside, every precondition read; no service
#     bash deploy/mainnet-env.sh apply <sha>     # its user, root, units, Caddy site, Testnet kept out; starts; check
#     bash deploy/mainnet-env.sh check           # the served environment, read
#     bash deploy/mainnet-env.sh rollback        # every Mainnet unit and site removed; its data, user and releases kept
#
# WHAT IT IS: the product of the frozen commit <sha> (a copy of its tree, /srv/openinterests-mainnet/releases/<sha>, with
# its own Python; `current` names it) — never the Testnet clone that receives every commit of `main`. Its units are the
# Testnet ones rendered by deploy/mainnet/units.py: `openinterests-mainnet-…`, OI_NETWORK=mainnet, ports + 1000, user
# `oi-mainnet`, root /var/lib/openinterests-mainnet, settings /etc/openinterests-mainnet, Testnet's paths inaccessible.
# Served at https://openinterests.trade (www redirects), its signer at https://sign.openinterests.trade, closed by the
# gate's password like Testnet until Vincent's GO to open.
#
# NO TRADING, NO KEY, NO SECRET WRITTEN: OI_TRADING is set nowhere; the switch that would set it,
# /etc/openinterests-mainnet/trading.env, is written by nothing in this repository — the capital contract asks Vincent's
# explicit Mainnet GO, and the code refuses `mainnet` trading until it is built. Its absence is a precondition and a
# check; the signer's page does not start without it. The Mainnet bot's settings (approval.env: a Telegram token of its
# own — two pollers on one token take each other's updates) are Vincent's to put; read here by name and digest only.
#
# HOW IT IS REACHED: by its public name only (the wallet signs that origin). The SSH tunnel stays Testnet's and the
# admin's (deploy/dashboard-tunnel.sh); 127.0.0.1:9787 answers on the machine, for checks.
set -euo pipefail
#: NO PYTHON RUN BY THIS SCRIPT WRITES BYTECODE (Codex adversarial review of 1bb6f63e): the release is root's and the
#: Mainnet GO's check refuses a cache in it — the settings' check, run as root after the build, wrote some
export PYTHONDONTWRITEBYTECODE=1
OI_HOME="${OI_HOME:-/root/openinterests}"
SRV="${OI_MAINNET_SRV:-/srv/openinterests-mainnet}"
DATA="${OI_MAINNET_DATA:-/var/lib/openinterests-mainnet}"
METC="${OI_MAINNET_ETC:-/etc/openinterests-mainnet}"
TETC="${OI_ETC:-/etc/openinterests}"
UNITS_DIR="${OI_SYSTEMD:-/etc/systemd/system}"
CADDY_ETC="${OI_CADDY_ETC:-/etc/caddy}"
BACKUP="${OI_MAINNET_BACKUP:-/var/backups/openinterests-mainnet}"
SYSTEMCTL="${SYSTEMCTL:-systemctl}"
CURL="${CURL:-curl}"
CADDY="${CADDY:-caddy}"
GETENT="${GETENT:-getent}"
IP_CMD="${IP_CMD:-ip}"
SS="${SS:-ss}"
GIT="${GIT:-git}"
PYTHON3="${PYTHON3:-python3}"
USERADD="${USERADD:-useradd}"
CHOWN="${CHOWN:-chown}"
MEMINFO="${OI_MEMINFO:-/proc/meminfo}"
MUSER="${OI_MAINNET_USER:-oi-mainnet}"
#: THE MEMORY A START NEEDS, READ AS MemAvailable: Mainnet's permanent services and a render, ~200 MiB measured (A8 L1
#: and the VPS, 2026-11-17), plus the page cache the minute's work keeps
MEM_FLOOR_MIB="${OI_MAINNET_MEM_FLOOR_MIB:-300}"
SECRETS="$OI_HOME/.env"
BEFORE="$BACKUP/before.txt"
PERMANENT=(approval strategy-editor dashboard)
STARTED=(approval.service strategy-editor.service dashboard.service paper.timer markets-facts.timer
         momentum-capture.timer spot-trades.timer strategies-scan.path)
#: TESTNET'S LONG SERVICES, restarted so that the drop-in that keeps Mainnet out of their reach holds
TESTNET_LONG=(openinterests-approval openinterests-strategy-editor openinterests-dashboard openinterests-signer
              openinterests-admin)
APP=https://openinterests.trade
SIGNER=https://sign.openinterests.trade
HOSTS=(openinterests.trade www.openinterests.trade sign.openinterests.trade)
LOCAL_PORTS="9787 9789 9790 9791"

say() { echo "mainnet: $*"; }
refuse() { echo "mainnet: REFUSED — $*" >&2; exit 1; }
applied() { [ -f "$BEFORE" ]; }
unit() { echo "openinterests-mainnet-$1"; }
PRE_REFUSED=0
ok() { echo "ok       $*"; }
no() { echo "REFUSED  $*"; PRE_REFUSED=$((PRE_REFUSED + 1)); }

release_of() {
  [[ "${1:-}" =~ ^[0-9a-f]{40}$ ]] || refuse "a full commit SHA, the one Vincent names: \`$0 ${VERB:-prepare} <sha>\`"
  SHA=$1
  REL="$SRV/releases/$SHA"
  MPY="${OI_MAINNET_PY:-$REL/.venv/bin/python}"
}

#: THE FROZEN RELEASE: the commit's tree (git archive, no .git), its own Python and pinned libraries, its units rendered
#: by its own deploy/mainnet/units.py. Built once per commit, beside everything; nothing running reads it before `apply`
build_release() {
  "$GIT" -C "$OI_HOME" cat-file -e "$SHA^{commit}" 2>/dev/null \
    || refuse "$SHA is not in $OI_HOME: deploy it to Testnet first (scripts/deploy_testnet.sh), or fetch it"
  if [ -x "$REL/.venv/bin/python" ] && [ -d "$REL/.mainnet-units" ]; then say "release $SHA already built"; return; fi
  local part="$SRV/releases/.$SHA.partial"
  rm -rf "$part"
  install -d -m 755 "$SRV" "$SRV/releases" "$part"
  #: A FILE, NOT A PIPE: an extraction that stops at the archive's end would fail the writer under pipefail
  "$GIT" -C "$OI_HOME" archive --format=tar -o "$part.tar" "$SHA"
  tar -x -f "$part.tar" -C "$part"
  rm -f "$part.tar"
  "$PYTHON3" -m venv "$part/.venv"
  #: --no-compile: no bytecode cache in the release — the Mainnet GO's check refuses one (orders/mainnet_go.py)
  "$part/.venv/bin/pip" install --quiet --no-compile --no-deps -r "$part/deploy/requirements.txt" -r "$part/deploy/desk-requirements.txt"
  "$PYTHON3" "$part/deploy/mainnet/units.py" --deploy "$part/deploy" --out "$part/.mainnet-units" >/dev/null
  #: NO BYTECODE CACHE LEFT (Codex adversarial review of d7fffeb4): `venv` installs pip compiled, and every Python run of
  #: this build may write some — the Mainnet GO's check refuses a release holding one
  find "$part" -name __pycache__ -type d -prune -exec rm -rf {} +
  find "$part" \( -name '*.pyc' -o -name '*.pyo' \) -type f -delete
  #: ITS MANIFEST (`orders/mainnet_go.py`): its commit and every file of src/ and scripts/ by its git blob id — what the
  #: code checks before any Mainnet trading. Written here by root from the commit's extracted tree, never by the service
  PYTHONPATH="$part/src" "$PYTHON3" -B -c 'import json, sys; from openinterests.orders import mainnet_go as G
print(json.dumps(G.manifest_of(sys.argv[1], sys.argv[2]), sort_keys=True))' "$part" "$SHA" > "$part/.release.json"
  chmod -R go-w "$part"
  mv "$part" "$REL"
  say "release $SHA built: $REL"
}

check_dns() {
  local here h v4 v6 a
  here=$(if [ -n "${OI_PUBLIC_IPV4:-}" ]; then echo "$OI_PUBLIC_IPV4"
         else "$IP_CMD" -4 -o addr show scope global | awk '{print $4}' | cut -d/ -f1; fi | tr '\n' ' ' || true)
  for h in "${HOSTS[@]}"; do
    v4=$("$GETENT" ahostsv4 "$h" 2>/dev/null | awk '{print $1}' | sort -u | tr '\n' ' ' || true)
    v6=$("$GETENT" ahostsv6 "$h" 2>/dev/null | awk '{print $1}' | grep -v '^::ffff:' | sort -u | tr '\n' ' ' || true)
    if [ -z "$v4" ]; then no "dns: $h does not resolve (its A record, DNS only)"; continue; fi
    if [ -n "$v6" ]; then no "dns: $h has an AAAA record ($v6): this VPS's IPv6 does not route"; continue; fi
    for a in $v4; do
      case " $here " in *" $a "*) ;; *) no "dns: $h points at $a, not this machine — it must be DNS only"; continue 2 ;; esac
    done
    ok "dns: $h → $v4(this machine, no AAAA)"
  done
}

digest_of_token() {  # the SHA-256 of a file's OI_TG_TOKEN_AGENT value — compared, never printed, nor the value
  grep -m1 '^OI_TG_TOKEN_AGENT=' "$1" 2>/dev/null | cut -d= -f2- \
    | "$PYTHON3" -c 'import hashlib, sys; print(hashlib.sha256(sys.stdin.buffer.read().strip()).hexdigest())'
}

check_bot() {
  local f="$METC/approval.env" mode
  if [ ! -f "$f" ]; then no "bot: no $f — the Mainnet bot's settings are Vincent's to put (its own token)"; return; fi
  mode=$("$PYTHON3" -c 'import os, stat, sys; print(oct(stat.S_IMODE(os.stat(sys.argv[1]).st_mode))[2:])' "$f")
  [ "$mode" = 600 ] || { no "bot: $f is $mode, not 600"; return; }
  if grep -qiE '^[A-Z_]*(PRIVATE|SECRET|_KEY|MNEMONIC|SEED)[A-Z_]*=' "$f"; then no "bot: $f names a key"; return; fi
  grep -q '^OI_TG_TOKEN_AGENT=.' "$f" && grep -q '^OI_TG_CHAT_AGENT=.' "$f" \
    || { no "bot: $f names no OI_TG_TOKEN_AGENT or OI_TG_CHAT_AGENT"; return; }
  if [ "$(digest_of_token "$f")" = "$(digest_of_token "$TETC/approval.env")" ]; then
    no "bot: the Mainnet token is Testnet's — two pollers on one token take each other's updates"; return
  fi
  ok "bot: $f, 600, a token of its own (not read out)"
}

stage_and_validate() {
  local stage
  stage=$(mktemp -d "${TMPDIR:-/tmp}/oi-stage.XXXXXX")
  mkdir -p "$stage/oi"
  sed "s#/etc/caddy/#$stage/#g; s#/var/log/caddy/#$stage/#g" "$CADDY_ETC/Caddyfile" > "$stage/Caddyfile"
  cp "$CADDY_ETC/oi/testnet.caddy" "$REL/deploy/mainnet/mainnet.caddy" "$stage/oi/"
  cp "$CADDY_ETC/oi-gate.users" "$stage/oi-gate.users"
  #: THE GATE'S COOKIE (#1460), IMPORTED BY ITS CADDYFILE (Codex adversarial review of fbd81596): staged too, its token
  #: kept to root as on the machine
  install -m 600 "$CADDY_ETC/oi-gate.caddy" "$stage/oi-gate.caddy"
  if "$CADDY" validate --adapter caddyfile --config "$stage/Caddyfile" >/dev/null 2>&1; then
    ok "caddy: the gate's configuration with mainnet.caddy validates (staged)"; rm -rf "$stage"
  else no "caddy: the gate's configuration with mainnet.caddy does not validate (staged in $stage, kept)"; fi
}

preconditions() {
  PRE_REFUSED=0
  local avail n
  if [ -f "$TETC/public.env" ] && [ -f "$CADDY_ETC/oi/testnet.caddy" ]; then ok "gate: applied (deploy/public-gate.sh)"
  else no "gate: not applied — Mainnet's site uses the gate's Caddyfile (deploy/public-gate.sh apply first)"; fi
  if [ -x "$MPY" ] && [ -d "$REL/.mainnet-units" ]; then ok "release: $REL"
  else no "release: $REL not built — \`$0 prepare $SHA\`"; return "$PRE_REFUSED"; fi
  if "$MPY" "$REL/scripts/machine/mainnet_settings_check.py" "$REL" "$REL/deploy/mainnet/mainnet.env" mainnet; then :
  else PRE_REFUSED=$((PRE_REFUSED + 1)); fi
  n=$(grep -h '^Environment=OI_NETWORK=' "$REL/.mainnet-units"/*.service | sort -u | tr '\n' ' ')
  [ "$n" = "Environment=OI_NETWORK=mainnet " ] && ok "units: every one declares mainnet" || no "units: $n"
  #: THE TRADING SWITCH, OFF: nothing here writes it; its presence is Vincent's GO, never this script's
  if [ -e "$METC/trading.env" ]; then no "trading: $METC/trading.env exists — trading is not this script's to start"
  else ok "trading: off ($METC/trading.env absent)"; fi
  check_bot
  [ -f "$CADDY_ETC/Caddyfile" ] && [ -f "$CADDY_ETC/oi-gate.users" ] && stage_and_validate || no "caddy: no gate to add to"
  check_dns
  avail=$(awk '/^MemAvailable:/ {print int($2 / 1024)}' "$MEMINFO")
  if [ "${avail:-0}" -ge "$MEM_FLOOR_MIB" ]; then ok "memory: ${avail} MiB available (floor $MEM_FLOOR_MIB)"
  else no "memory: ${avail:-?} MiB available, under $MEM_FLOOR_MIB — the machine is Vincent's decision (mandate §9.2)"; fi
  for p in $LOCAL_PORTS; do
    if "$SS" -Hltn | awk -v p=":$p" 'substr($4, length($4) - length(p) + 1) == p {f = 1} END {exit !f}'; then
      no "ports: $p already listens"
    fi
  done
  return "$PRE_REFUSED"
}

code_of() {  # code_of <auth|anon> <url>
  local c
  if [ "$1" = auth ]; then
    c=$(grep -m1 '^OI_WEB_PASSWORD=' "$SECRETS" | cut -d= -f2- | sed 's/^/user = "vincent:/; s/$/"/' \
        | "$CURL" -s --max-time 20 -K - -o /dev/null -w '%{http_code}' "$2" || true)
  else c=$("$CURL" -s --max-time 20 -o /dev/null -w '%{http_code}' "$2" || true); fi
  echo "${c:-000}"
}

check_env() {
  local bad=0 st u v h addr port
  for u in "${STARTED[@]}"; do
    st=$("$SYSTEMCTL" is-active "$(unit "$u")" || true); echo "  $(unit "$u") $st"; [ "$st" = active ] || bad=1
  done
  #: NO TRADING: the switch absent, the signer's page not started
  st=$("$SYSTEMCTL" is-active "$(unit signer).service" || true); echo "  $(unit signer).service $st (no trading)"
  [ "$st" != active ] && [ ! -e "$METC/trading.env" ] || bad=1
  for u in "${PERMANENT[@]}"; do
    v=$("$SYSTEMCTL" show -p User --value "$(unit "$u").service"); [ "$v" = "$MUSER" ] || { echo "  $u runs as ${v:-root}"; bad=1; }
    v=$("$SYSTEMCTL" show -p Environment --value "$(unit "$u").service")
    #: THE DASHBOARD RUNS NO TRADING CODE AND DECLARES NO NETWORK (tests/test_units_declare_the_network.py)
    [ "$u" = dashboard ] || case " $v " in *" OI_NETWORK=mainnet "*) ;; *) echo "  $u: OI_NETWORK not mainnet"; bad=1 ;; esac
    case "$v" in *OI_TRADING=*) echo "  $u: OI_TRADING set"; bad=1 ;; esac
  done
  echo "  user $MUSER; network mainnet; no OI_TRADING"
  while read -r addr; do
    port=${addr##*:}
    case " $LOCAL_PORTS " in *" $port "*) case "$addr" in 127.0.0.1:*|'[::1]':*) ;; *) echo "  EXPOSED $addr"; bad=1 ;; esac ;; esac
  done < <("$SS" -Hltn | awk '{print $4}')
  #: TESTNET OUT OF REACH, MAINNET'S ROOT ITS USER'S ALONE
  for f in "$UNITS_DIR"/openinterests-*.service; do
    case "$f" in */openinterests-mainnet-*) continue ;; esac
    [ -f "$f.d/zz-oi-not-mainnet.conf" ] || { echo "  $(basename "$f") reaches Mainnet's paths"; bad=1; }
  done
  v=$("$PYTHON3" -c 'import os, pwd, stat, sys; s = os.stat(sys.argv[1]); print(pwd.getpwuid(s.st_uid).pw_name,
oct(stat.S_IMODE(s.st_mode))[2:])' "$DATA")
  echo "  $DATA $v"; [ "$v" = "$MUSER 700" ] || bad=1
  #: THE APP, ON THE MACHINE AND ON ITS NAME
  h=$("$CURL" -s --max-time 20 "http://127.0.0.1:9787/api/account/me" || true); echo "  127.0.0.1:9787 /api/account/me $h"
  case "$h" in *'"address": null'*) ;; *) bad=1 ;; esac
  v=$(code_of anon "$APP/markets/"); echo "  $APP/markets/ $v without the password"; [ "$v" = 401 ] || bad=1
  v=$(code_of auth "$APP/markets/"); echo "  $APP/markets/ $v"; [ "$v" = 200 ] || bad=1
  v=$("$CURL" -s --max-time 20 -o /dev/null -w '%{http_code} %{redirect_url}' "https://www.openinterests.trade/x" || true)
  echo "  www $v"; [ "$v" = "308 $APP/x" ] || bad=1
  v=$(code_of anon "$SIGNER/"); echo "  $SIGNER/ $v (its certificate served; the page waits for trading)"
  [ "$v" != 000 ] || bad=1
  v=$(awk '/^MemAvailable:/ {print int($2 / 1024)}' "$MEMINFO")
  echo "  memory: $v MiB available; Mainnet's slice $("$SYSTEMCTL" show -p MemoryCurrent --value openinterests-mainnet.slice)"
  return $bad
}

VERB="${1:-}"
case "$VERB" in
  prepare)
    release_of "${2:-}"
    build_release
    if preconditions; then say "every precondition holds for $SHA; \`apply $SHA\` would start Mainnet, without trading"
    else say "$PRE_REFUSED refused — no Mainnet"; exit 1; fi
    ;;
  apply)
    release_of "${2:-}"
    ! applied || refuse "already applied ($BEFORE)"
    preconditions || refuse "a precondition does not hold; nothing changed"
    install -d -m 700 "$BACKUP"
    {
      "$GETENT" passwd "$MUSER" >/dev/null 2>&1 && echo "user=kept" || echo "user=created"
      echo "current=$(readlink "$SRV/current" 2>/dev/null || true)"
      echo "sha=$SHA"
    } > "$BEFORE"
    #: CADDY'S SITE FIRST, VALIDATED IN PLACE: refused, it is removed and nothing else is done
    install -m 644 "$REL/deploy/mainnet/mainnet.caddy" "$CADDY_ETC/oi/mainnet.caddy"
    scratch=$(mktemp -d "${TMPDIR:-/tmp}/oi-validate.XXXXXX")
    sed "s#/var/log/caddy/#$scratch/#g" "$CADDY_ETC/Caddyfile" > "$CADDY_ETC/.oi-validate.Caddyfile"
    if ! "$CADDY" validate --adapter caddyfile --config "$CADDY_ETC/.oi-validate.Caddyfile" >/dev/null 2>&1; then
      rm -rf "$scratch" "$CADDY_ETC/.oi-validate.Caddyfile" "$CADDY_ETC/oi/mainnet.caddy"
      mv "$BEFORE" "$BEFORE.aborted-$(date -u +%Y%m%dT%H%M%SZ)"
      refuse "the installed configuration does not validate; mainnet.caddy removed, nothing else done"
    fi
    rm -rf "$scratch" "$CADDY_ETC/.oi-validate.Caddyfile"
    #: ITS USER, WITHOUT A SHELL OR A HOME OF ITS OWN BUT ITS ROOT
    if grep -qx user=created "$BEFORE"; then
      "$USERADD" --system --user-group --home-dir "$DATA" --no-create-home --shell /usr/sbin/nologin "$MUSER"
    fi
    #: ITS ROOT, ITS USER'S ALONE — the folders it writes, created and given one by one, never recursively
    #: NEVER THROUGH A LINK (security review of 43ee711f): kept across a rollback, these folders are its user's — a link
    #: put in its place would have root set the mode of what it points to. Each one checked before root touches it, in
    #: order, so a parent is checked before its child
    for d in "" /momentum-breakout /approval /alerts /spot /paper /paper/site /agents; do
      if [ -L "$DATA$d" ] || { [ -e "$DATA$d" ] && [ ! -d "$DATA$d" ]; }; then
        refuse "$DATA$d is a link or not a folder: nothing under it is created or given"
      fi
      install -d -m 700 "$DATA$d"
      "$CHOWN" -h "$MUSER:$MUSER" "$DATA$d"
    done
    #: ITS SETTINGS, ROOT'S (read by systemd before the user is taken): the committed ones, and paper.env written once
    #: as install-paper.sh writes Testnet's — a folder and the public address of the account, never a key
    install -d -m 700 "$METC"
    install -m 644 "$REL/deploy/mainnet/mainnet.env" "$METC/mainnet.env"
    if [ ! -f "$METC/paper.env" ]; then
      address=$("$PYTHON3" -c 'import json, sys; print(json.load(open(sys.argv[1]))["account"])' \
                "$REL/data/canary/mainnet/2026-09-22/CANARY-PLAN-mn2.json")
      [[ "$address" =~ ^0x[0-9a-fA-F]{40}$ ]] || refuse "the account's public address is unread; settings left in $METC"
      ( umask 077; printf 'OI_PAPER_DIR=%s\nOI_PAPER_ACCOUNT=%s\nOI_AGENTS_DIR=%s\n' "$DATA/paper" "$address" \
          "$DATA/agents" > "$METC/paper.env" )
    fi
    ln -sfn "$REL" "$SRV/current"
    #: ITS UNITS, AND TESTNET'S KEPT OUT OF ITS REACH
    install -m 644 "$REL/.mainnet-units"/* "$UNITS_DIR/"
    for f in "$UNITS_DIR"/openinterests-*.service; do
      case "$f" in */openinterests-mainnet-*) continue ;; esac
      install -d -m 755 "$f.d"
      install -m 644 "$REL/deploy/mainnet/zz-oi-not-mainnet.conf" "$f.d/zz-oi-not-mainnet.conf"
      echo "isolated=$(basename "$f")" >> "$BEFORE"
    done
    "$SYSTEMCTL" daemon-reload
    for u in "${TESTNET_LONG[@]}"; do
      if [ "$("$SYSTEMCTL" is-active "$u.service" || true)" = active ]; then "$SYSTEMCTL" restart "$u.service"; fi
    done
    for u in "${STARTED[@]}"; do "$SYSTEMCTL" enable --quiet --now "$(unit "$u")"; done
    #: ENABLED, NOT STARTED: its condition is the trading switch, absent
    "$SYSTEMCTL" enable --quiet "$(unit signer).service"
    "$SYSTEMCTL" reload caddy
    sleep "${OI_MAINNET_SETTLE_S:-75}"
    if check_env; then say "applied: $APP on $SHA, without trading, closed by the gate's password"
    else refuse "applied, but a check fails above — run \`$0 rollback\` unless it is understood"; fi
    ;;
  check)
    if applied; then check_env; else say "not applied"; fi
    ;;
  rollback)
    applied || refuse "no $BEFORE: Mainnet was not applied by this script"
    for u in "${STARTED[@]}" signer.service; do "$SYSTEMCTL" disable --quiet --now "$(unit "$u")" || true; done
    #: THE RUNS THE TRIGGERS ALREADY STARTED (a render, a scan, a facts pass of up to 54 min): stopping a timer or a path
    #: does not stop them (Codex review of 40bbec66) — each rendered service stopped, then every unit read stopped,
    #: before anything is removed
    rendered="$SRV/releases/$(sed -n 's/^sha=//p' "$BEFORE")/.mainnet-units"
    for f in "$rendered"/*.service; do "$SYSTEMCTL" stop "$(basename "$f")" || true; done
    for f in "$rendered"/*.service "$rendered"/*.timer "$rendered"/*.path; do
      [ "$("$SYSTEMCTL" is-active "$(basename "$f")" || true)" != active ] \
        || refuse "$(basename "$f") did not stop — nothing removed; stop it, then rollback again"
    done
    for f in "$rendered"/*; do rm -f "$UNITS_DIR/$(basename "$f")"; done
    sed -n 's/^isolated=//p' "$BEFORE" | while read -r f; do rm -f "$UNITS_DIR/$f.d/zz-oi-not-mainnet.conf"; done
    rm -f "$CADDY_ETC/oi/mainnet.caddy"
    "$SYSTEMCTL" reload caddy || refuse "mainnet.caddy removed but Caddy did not reload — \`systemctl restart caddy\`"
    "$SYSTEMCTL" daemon-reload
    for u in "${TESTNET_LONG[@]}"; do
      if [ "$("$SYSTEMCTL" is-active "$u.service" || true)" = active ]; then "$SYSTEMCTL" restart "$u.service"; fi
    done
    previous=$(sed -n 's/^current=//p' "$BEFORE")
    if [ -n "$previous" ]; then ln -sfn "$previous" "$SRV/current"; else rm -f "$SRV/current"; fi
    mv "$BEFORE" "$BEFORE.rolled-back-$(date -u +%Y%m%dT%H%M%SZ)"
    sleep "${OI_MAINNET_SETTLE_S:-75}"
    v=$(code_of anon "$APP/markets/"); echo "  $APP/markets/ $v (000: no longer served)"
    [ "$v" = 000 ] || refuse "rolled back, but $APP still answers $v"
    say "rolled back: no Mainnet unit nor site; its data ($DATA), settings ($METC), user and releases kept"
    ;;
  *)
    echo "usage: mainnet-env.sh prepare <sha>|apply <sha>|check|rollback" >&2
    exit 2
    ;;
esac
