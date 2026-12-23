#!/usr/bin/env bash
# THE MAINNET ENVIRONMENT BESIDE TESTNET, ON THE SAME VPS — WITHOUT TRADING (beta Mainnet mandate §9.1, §9.2, §11.6).
# On the VPS, as root, AFTER VINCENT'S RATIFICATION, HIS DECISION ON THE MACHINE (§9.2), HIS FOUR DNS RECORDS (the bare
# name, www, app., sign.) AND THE MAINNET BOT'S SETTINGS FILE (PORTE-PUBLIQUE.md), with the public gate applied
# (deploy/public-gate.sh):
#
#     bash deploy/mainnet-env.sh prepare <sha>   # the frozen release built beside, every precondition read; no service
#     bash deploy/mainnet-env.sh apply <sha>     # its user, root, units, Caddy site, Testnet kept out; starts; check
#     bash deploy/mainnet-env.sh check           # the served environment, read; read without a defect, its release
#                                                # is marked « served here »
#     bash deploy/mainnet-env.sh inspect         # the served environment, read for a diagnosis: nothing written, no
#                                                # lock, no secret, no GO nor switch printed; judges nothing
#     bash deploy/mainnet-env.sh replace <sha>   # a machine already served: everything read first, then <sha> put in
#                                                # place of the served release (`switch`), the site never taken away;
#                                                # refused, the served release stays, untouched
#     bash deploy/mainnet-env.sh switch <sha>    # replace's own step, run as its child: see `switch` below
#     bash deploy/mainnet-env.sh site <sha>      # the Caddy site of a proven commit only, validated on a staged copy, put
#                                                # by a rename, Caddy reloaded — what the swap does before any restart
#     bash deploy/mainnet-env.sh rollback        # every Mainnet unit and site removed; its data, user and releases kept
#     bash deploy/mainnet-env.sh keys            # the SSH keys accepted here pinned again, after a deliberate change
#
# THE SSH KEYS THE MACHINE ACCEPTS (the 2026-11-26 incident: root's authorized_keys changed underneath us): `apply` pins
# their fingerprints once ($METC/ssh-keys.pin, root's, 0600 — never a key), a pin already there is kept, so that no
# installation accepts a change silently; `openinterests-mainnet-ssh-keys` compares them every five minutes and fails on
# a difference — Mainnet's alert records it and the heartbeat pings /fail. `keys` pins a change once it is understood.
#
# THE PROOF OF A COMMIT BEFORE IT IS SERVED (CI budget, CADRAGE-r3 §2.1): `apply` and `replace` require the commit's
# record — /etc/openinterests-mainnet/proofs/<sha>.json, written by `python3 scripts/full_suite_green.py <sha> --record`
# from a green run of the whole proof on that exact commit, put here by the operator — or the commit's mark « served
# here », written only by `check` on the environment read served without a defect; or, for a commit whose diff from the
# release served changes no capital path (deploy/capital-paths.txt, as the served commit has it), a LOCAL
# record (`"workflow": "local"`, its commit and tree, written by scripts/deliver.py) whose tree this clone reads for the
# commit (framing 89-livraison-continue, Vincent 2026-12-08; `local_holds`). Going back to a release really
# served is never blocked. The machine reads no GitHub (no token here): this refuses the omission, not a forgery by
# root, who can do anything on this machine already; the record names its run, readable afterwards.
#
# OR ALONE ON ITS MACHINE (the new host, 2026-11-25): with no Testnet unit installed, no gate is required — Mainnet's site
# joins the machine's own Caddyfile, validated with it; with Testnet's units there, the gate's checks hold as before.
#
# WHAT IT IS: the product of the frozen commit <sha> (a copy of its tree, /srv/openinterests-mainnet/releases/<sha>, with
# its own Python; `current` names it) — never the Testnet clone that receives every commit of `main`. Its units are the
# Testnet ones rendered by deploy/mainnet/units.py: `openinterests-mainnet-…`, OI_NETWORK=mainnet, ports + 1000, user
# `oi-mainnet`, root /var/lib/openinterests-mainnet, settings /etc/openinterests-mainnet, Testnet's paths inaccessible.
# THE APP AT https://app.openinterests.trade, WITHOUT A PASSWORD AT ANY MOMENT, before the opening included (mandate,
# amendment 3.7: « il ne doit jamais y avoir de mot de passe pour accéder à l'app mainnet ») — what keeps trading closed
# is the GO (docs/machine/MAINNET-GO.md), never a door. Its signer at https://sign.openinterests.trade, unchanged. THE
# LANDING AT https://openinterests.trade: web/landing/ of a commit, static, root's ($SRV/landing → landings/<sha>); every
# other path of that name redirects to the app; www redirects to it. Testnet's password is not this script's.
#
#     bash deploy/mainnet-env.sh landing <sha>  # the landing of commit <sha> only (the opening's text, its indexing):
#                                               # nothing of the release, the units or Caddy changes
#
# NO TRADING, NO KEY, NO SECRET WRITTEN: OI_TRADING is set nowhere; the switch that would set it,
# /etc/openinterests-mainnet/trading.env, is written by nothing in this script — Vincent's gesture, or put back from its
# own copy by deploy/mainnet-swap.sh under a GO in force (Vincent, 2026-11-29) — and the code refuses `mainnet` trading
# until it is built. Its absence is a precondition and a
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
#: CADDY'S LOG FOLDER AND USER: the access log the sites name (/var/log/caddy/openinterests.log) is opened by Caddy as
#: its own user at each reload — one root created stops the reload (the new host, 2026-11-25)
CADDY_LOG="${OI_CADDY_LOG:-/var/log/caddy}"
CADDY_USER="${OI_CADDY_USER:-caddy}"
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
PROC="${OI_PROC:-/proc}"
MUSER="${OI_MAINNET_USER:-oi-mainnet}"
#: THE MEMORY A START NEEDS, READ AS MemAvailable: Mainnet's permanent services and a render, ~200 MiB measured (A8 L1
#: and the VPS, 2026-11-17), plus the page cache the minute's work keeps
MEM_FLOOR_MIB="${OI_MAINNET_MEM_FLOOR_MIB:-300}"
#: A SWITCH'S WAITS (dossier 80, constat 6): the permanent services active and the app answering within UP_S, then the
#: same processes read again STEADY_S later
UP_S="${OI_MAINNET_UP_S:-120}"
STEADY_S="${OI_MAINNET_STEADY_S:-10}"
BEFORE="$BACKUP/before.txt"
PERMANENT=(approval strategy-editor dashboard)
#: NO BUILDER « SCAN NOW » (framing 91, lot 4): the Builder is out of the interface; a release that still carries the
#: scan's units has them installed, never started, and the next one's `install_release` disables and removes them
#: SPOTTING (epic-spotting-notifications, S1): its hourly run by its timer, to the operator's chat only; its day counters
#: (S3) every five minutes by theirs; THE OI LEVELS' AGGREGATES (study 102-oi-levels, slice 1) pulled every five minutes
#: by theirs, from the collecting machine — a source away never fails a run (scripts/machine/oi_levels_pull.py); THE SCAN
#: BEHIND THE HOME'S « TRENDING » (framing 109-spotting) five minutes after each close by its own
STARTED=(approval.service strategy-editor.service dashboard.service paper.timer markets-facts.timer
         momentum-capture.timer spot-trades.timer heartbeat.timer ssh-keys.timer disk-watch.timer
         spotting.timer spotting-counters.timer night.timer oi-levels-pull.timer spotting-scan.timer)
#: NO BREAK / BOUNCE ENGINE (Vincent, 2026-12-18: « Ok go » to stopping it on Mainnet, « il calcule pour personne »;
#: the deterministic ideas on standby since 2026-12-11): a release that does not carry its units has them disabled,
#: stopped and removed by `install_release`; one older than this script still carries them — installed, never started:
#: its pass's timer disabled as every trigger `STARTED` does not name, its pass run by that timer only, and its Admin,
#: a long service, disabled by name (RETIRED) so that no boot starts it again
RETIRED=(hypotheses-admin.service)
#: THE LONG COLLECTORS (AD-117, Hyperliquid's own flow, on Mainnet since 2026-12-21): stopped by a switch with every job
#: (their next start resumes the hour they were in), started again with the release once its permanent services are,
#: BEST EFFORT — never among the units `check` reads (STARTED), never a refusal: a collector failed, in its daily restart
#: or refusing to start stops no switch and never ends a swap with trading closed (the adversarial review of 3f0fea0a);
#: its failure alerted by its own OnFailure= (Mainnet's alert) and the heartbeat's /fail
#: AND THE STOP WATCH (framing 111-raise-stop, 2026-12-23), as they are: a long service no page depends on
COLLECTORS=(hl-flow.service stop-watch.service)
#: TESTNET'S LONG SERVICES, restarted so that the drop-in that keeps Mainnet out of their reach holds
TESTNET_LONG=(openinterests-approval openinterests-strategy-editor openinterests-dashboard openinterests-signer
              openinterests-admin)
APP=https://app.openinterests.trade
HOME_SITE=https://openinterests.trade
SIGNER=https://sign.openinterests.trade
HOSTS=(openinterests.trade www.openinterests.trade app.openinterests.trade sign.openinterests.trade)
#: THE LANDING, served by Caddy from $LANDING (mainnet.caddy, `oi_landing`): a link to one of its versions, each a folder
#: of $LANDINGS named by its commit — root's, read by all, written by this script only
LANDING="${OI_MAINNET_LANDING:-$SRV/landing}"
LANDINGS="$SRV/landings"
LOCAL_PORTS="9787 9789 9790 9791"

#: THIS SCRIPT, FOR `replace`: it runs its own `switch` as a child
SELF="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/$(basename "${BASH_SOURCE[0]}")"
#: THE PROOFS' RECORDS (the operator's, root's) AND THE MARKS « SERVED HERE » (written by `check` only)
PROOFS="$METC/proofs"
SERVED="$BACKUP/served"
#: A FAST DELIVERY ROLLED BACK HERE (review 1 of the lighter circuit, 2026-12-15): written by `rolled-back` before the
#: rollback's swap (`deploy/mainnet-swap.sh <sha> --rollback`); while it exists no local record holds (`local_holds`);
#: `check` removes it once the release served has a full proof recorded
ROLLED_BACK="$BACKUP/rolled-back"
#: THE SSH KEYS ACCEPTED HERE, PINNED (scripts/machine/ssh_keys.py)
SSH_PIN="$METC/ssh-keys.pin"

#: A LINE THAT CANNOT BE WRITTEN (a full disk under the swap's log) NEVER CHANGES AN OUTCOME (dossier 80, second
#: review, constat 3): under set -e it would end `replace` in 1, read « refused, the release in place intact »
say() { echo "mainnet: $*" || true; }
refuse() { echo "mainnet: REFUSED — $*" >&2; exit 1; }
applied() { [ -f "$BEFORE" ]; }
unit() { echo "openinterests-mainnet-$1"; }
#: carried <unit> [release]: the release (the served one by default) renders it (its .mainnet-units, written by
#: `prepare`). Only the SSH keys' check and spotting's units (its day counters' included, S3) may be absent — a
#: release older than them (041e683f; 534cb6b5, whose check refused the swap that brought spotting, 2026-12-17;
#: spotting S3's for its counters, the rollback's way back to S1; the pre-order review's night, S3.5; the disk's
#: watch, delta review of #1805; the OI levels' pull, study 102-oi-levels; the scan behind the Home's « Trending »,
#: framing 109-spotting) is applied, checked and replaced without them, `replace`'s way back never blocked; every other
#: unit, and any unit when the folder is unread, is required, never skipped (relecteur, second pass).
#: A list, never « whatever the release renders »: a release missing one of the first units (its approval service)
#: would then read as served
carried() {
  local rel="${2:-$SRV/current}"
  case "$1" in
    ssh-keys.*|spotting.*|spotting-counters.*|night.*|disk-watch.*|oi-levels-pull.*|spotting-scan.*) ;;
    *) return 0 ;;
  esac
  [ ! -d "$rel/.mainnet-units" ] || [ -f "$rel/.mainnet-units/$(unit "$1")" ]
}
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

#: THE LANDING, PUT IN PLACE FROM A FOLDER OF ITS FILES (web/landing/ of commit <sha>), WITHOUT A MOMENT WITHOUT ONE
#: (Codex adversarial review of ce46a324): the version is copied whole into $LANDINGS/<sha>, then the link $LANDING is
#: replaced by a rename — one system call, so Caddy reads the old version or the new, never none; an interruption
#: before it leaves the old one served. The version replaced is kept (PREVIOUS_LANDING) until the caller has read the
#: new one served, and put back by restore_landing otherwise; older versions are pruned only then. One install at a
#: time (landing_lock). Outside the release's checked trees (orders/mainnet_go.TREES): its text changes at the
#: opening without changing the qualified files.
PREVIOUS_LANDING=""
#: ONE INSTALL AT A TIME, A LOCK THE KERNEL RELEASES (Codex adversarial review of f9a661c8): a lock folder outlives a
#: process killed, out of memory or a reboot, and would refuse every later install. flock(2) on a file this shell keeps
#: open (fd 9): taken by a child Python on the shared open file, held until this script ends, however it ends. Taken
#: before anything persistent changes (apply: before its first write)
landing_lock() {
  install -d -m 755 "$SRV"
  exec 9>>"$SRV/.landing.lock"
  "$PYTHON3" -c 'import fcntl; fcntl.flock(9, fcntl.LOCK_EX | fcntl.LOCK_NB)' 2>/dev/null \
    || refuse "another landing install or apply holds $SRV/.landing.lock"
}

#: ONE DEPLOYMENT AT A TIME, EVERY VERB (Codex adversarial review of b1f2abc4: two replacements both read A; the first
#: served B, the second rolled B back and, its candidate refused, restored A — undoing B in silence). flock(2) on fd 8,
#: taken before anything is read, held until this script ends however it ends (the kernel releases it). A replacement's
#: own steps (its rollback and apply, run as children) INHERIT it: fd 8 still that lock file's open description, on
#: which flock succeeds again; any other process — a second operator — is refused
DEPLOY_LOCK="$SRV/.deploy.lock"
deploy_lock() {
  install -d -m 755 "$SRV"
  if "$PYTHON3" -c 'import fcntl, os, sys
try:
    a, b = os.fstat(8), os.stat(sys.argv[1])
except OSError:
    sys.exit(1)
if (a.st_dev, a.st_ino) != (b.st_dev, b.st_ino):
    sys.exit(1)
fcntl.flock(8, fcntl.LOCK_EX | fcntl.LOCK_NB)' "$DEPLOY_LOCK" 2>/dev/null; then
    return 0
  fi
  exec 8>>"$DEPLOY_LOCK"
  "$PYTHON3" -c 'import fcntl; fcntl.flock(8, fcntl.LOCK_EX | fcntl.LOCK_NB)' 2>/dev/null \
    || refuse "another deployment (prepare, apply, check, replace, landing, site, rollback) holds $DEPLOY_LOCK — nothing read nor changed"
}

install_landing() {  # install_landing <folder> <sha>
  local from=$1 dest="$LANDINGS/$2"
  [ -f "$from/index.html" ] && [ -f "$from/beta/index.html" ] || refuse "no landing in $from (index.html, beta/index.html)"
  if [ -e "$LANDING" ] && [ ! -L "$LANDING" ]; then refuse "$LANDING is not a link: nothing replaced"; fi
  if [ -L "$LANDINGS" ] || { [ -e "$LANDINGS" ] && [ ! -d "$LANDINGS" ]; }; then refuse "$LANDINGS is a link or not a folder"; fi
  install -d -m 755 "$LANDINGS"
  PREVIOUS_LANDING=$(readlink "$LANDING" 2>/dev/null || true)
  if [ "$PREVIOUS_LANDING" != "$dest" ]; then
    rm -rf "$dest" "$dest.partial"
    cp -R "$from" "$dest.partial"
    "$CHOWN" -R -h root:root "$dest.partial"
    chmod -R u+rwX,go-w,go+rX "$dest.partial"
    mv "$dest.partial" "$dest"
  fi
  ln -sfn "$dest" "$LANDING.next"
  "$PYTHON3" -c 'import os, sys; os.replace(sys.argv[1], sys.argv[2])' "$LANDING.next" "$LANDING" \
    || { rm -f "$LANDING.next"; refuse "the landing's link was not replaced: ${PREVIOUS_LANDING:-none} still served"; }
}

restore_landing() {  # the version replaced, served again
  if [ -n "$PREVIOUS_LANDING" ] && [ -d "$PREVIOUS_LANDING" ]; then
    ln -sfn "$PREVIOUS_LANDING" "$LANDING.next"
    "$PYTHON3" -c 'import os, sys; os.replace(sys.argv[1], sys.argv[2])' "$LANDING.next" "$LANDING"
  fi
}

prune_landings() {  # every version but the one served and the one before it
  local keep v
  keep=$(readlink "$LANDING" 2>/dev/null || true)
  for v in "$LANDINGS"/*; do
    [ -e "$v" ] || continue
    [ "$v" = "$keep" ] || [ "$v" = "$PREVIOUS_LANDING" ] || rm -rf "$v"
  done
}

#: THE RELEASES KEPT (incident of 2026-12-21: 90 releases of about 250 MB each, 23 GB, filled Mainnet's 29 GB disk at
#: 15:29 UTC; Vincent, « Ne garde que le minimum. Ces backups ne servent pas à grand chose »): once a switch forward
#: reads its release served, every release is removed but three — the one served (`current`), the one before it (the
#: way back `replace` takes, and the fast lane's rollback of this delivery), and those its proof record names `keep`:
#: what `scripts/deliver.py --resume` could put back while it is served (`rollback_keeps`: the last proven release, and
#: the release a full proof still running would prove — adversarial review of #1805, C3). One named and not here is
#: said « absent »: a rollback to it builds it first (deploy/mainnet-swap.sh). Only a release's name (40 hex) and an
#: unfinished build of one are removed, never anything else; `current` unread, nothing. A release removed is renamed
#: first (`.<sha>.partial`, one rename), then removed: a removal interrupted never leaves a half release under its name,
#: read « already built » (C5); the next prune or build of it removes what is left.
kept_by_record() {  # kept_by_record <sha>: the full SHAs its proof record names `keep`, one a line, or nothing
  local f="$PROOFS/$1.json"
  [ -f "$f" ] && [ ! -L "$f" ] || return 0
  "$PYTHON3" -c 'import json, re, sys
try:
    r = json.load(open(sys.argv[1]))
except (OSError, ValueError):
    sys.exit(0)
k = r.get("keep") if isinstance(r, dict) else None
for t in k if isinstance(k, list) else ():
    if isinstance(t, str) and re.fullmatch("[0-9a-f]{40}", t):
        print(t)' "$f" 2>/dev/null || true
}

prune_releases() {  # prune_releases <the release before>: after a switch forward read served, never otherwise
  local served before=${1:-} v name k said="" keep=()
  served=$(readlink "$SRV/current" 2>/dev/null || true)
  served=${served##*/}
  if ! [[ "$served" =~ ^[0-9a-f]{40}$ ]] || [ ! -d "$SRV/releases/$served" ]; then
    say "releases kept: \`current\` names no release"; return 0
  fi
  while IFS= read -r k; do [ -n "$k" ] && keep+=("$k"); done < <(kept_by_record "$served")
  for v in "$SRV/releases"/* "$SRV/releases"/.*.partial "$SRV/releases"/.*.partial.tar; do
    [ -e "$v" ] || [ -L "$v" ] || continue
    name=${v##*/}
    if [[ "$name" =~ ^\.[0-9a-f]{40}\.partial(\.tar)?$ ]]; then rm -rf "$v"; continue; fi
    [[ "$name" =~ ^[0-9a-f]{40}$ ]] || continue
    [ "$name" = "$served" ] || [ "$name" = "$before" ] || [[ " ${keep[*]:-} " == *" $name "* ]] && continue
    [ ! -e "$SRV/releases/.$name.partial" ] || rm -rf "$SRV/releases/.$name.partial" || continue
    mv "$v" "$SRV/releases/.$name.partial" || continue
    rm -rf "$SRV/releases/.$name.partial" || true
  done
  for k in "${keep[@]:-}"; do
    [ -n "$k" ] || continue
    said+="${said:+, }${k:0:8}"
    [ -d "$SRV/releases/$k" ] || said+=" (absent)"
  done
  say "releases kept: ${served:0:8} served, ${before:0:8} before it${said:+, kept for a rollback: $said}"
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

#: A CADDY FILE STAGED: the sites (/etc/caddy/oi/) and the gate's two files the stage's — what it puts there —, any other
#: file under /etc/caddy/ read in place (a certificate, a snippet: Codex review of a6fa00e1), ITS LOGS IN THE STAGE — a
#: validation run as root opens every log a site names, creating it root's, and Caddy's user then cannot open it at its
#: reload (the new host, 2026-11-25: /var/log/caddy/openinterests.log root:root 0600, `systemctl reload caddy` failed)
staged() {  # staged <file> <stage>
  sed "s#/etc/caddy/oi/#$2/oi/#g; s#/etc/caddy/oi-gate\.#$2/oi-gate.#g; s#/var/log/caddy/#$2/#g" "$1"
}

#: THE MACHINE'S OWN CONFIGURATION WITH MAINNET'S SITE, STAGED: its Caddyfile, its sites but a mainnet.caddy already
#: there, the release's mainnet.caddy, and the gate's two files when the machine has them — every path under /etc/caddy/
#: and every log moved into the stage; nothing of the machine's written or opened
stage_and_validate() {
  local stage f
  stage=$(mktemp -d "${TMPDIR:-/tmp}/oi-stage.XXXXXX")
  mkdir -p "$stage/oi"
  staged "$CADDY_ETC/Caddyfile" "$stage" > "$stage/Caddyfile"
  for f in "$CADDY_ETC"/oi/*.caddy; do
    if [ -f "$f" ] && [ "$(basename "$f")" != mainnet.caddy ]; then staged "$f" "$stage" > "$stage/oi/$(basename "$f")"; fi
  done
  staged "$REL/deploy/mainnet/mainnet.caddy" "$stage" > "$stage/oi/mainnet.caddy"
  #: THE GATE'S USERS AND COOKIE (#1460), IMPORTED BY ITS CADDYFILE (Codex adversarial review of fbd81596): staged too,
  #: kept to root as on the machine
  for f in oi-gate.users oi-gate.caddy; do
    if [ -f "$CADDY_ETC/$f" ]; then install -m 600 "$CADDY_ETC/$f" "$stage/$f"; fi
  done
  if "$CADDY" validate --adapter caddyfile --config "$stage/Caddyfile" >/dev/null 2>&1; then
    ok "caddy: the machine's configuration with mainnet.caddy validates (staged)"; rm -rf "$stage"
  else no "caddy: the machine's configuration with mainnet.caddy does not validate (staged in $stage, kept)"; fi
}

#: TESTNET ON THIS MACHINE, SAID BY ITS UNITS (the new host, 2026-11-25: Mainnet alone, its gate's four files faked to
#: pass): a unit of the Testnet clone installed — any openinterests-… unit but Mainnet's and the alert's template. With
#: Testnet, Mainnet's site joins the gate's Caddyfile, which must be applied; without it, the machine's own Caddyfile
TESTNET_UNITS=""
testnet_here() {
  local f
  TESTNET_UNITS=""
  for f in "$UNITS_DIR"/openinterests-*.service "$UNITS_DIR"/openinterests-*.timer "$UNITS_DIR"/openinterests-*.path; do
    [ -e "$f" ] || continue
    case "$(basename "$f")" in openinterests-mainnet-*|openinterests-alert@.service) continue ;; esac
    TESTNET_UNITS="$TESTNET_UNITS $(basename "$f")"
  done
  [ -n "$TESTNET_UNITS" ]
}

#: CADDY'S ACCESS LOG, CADDY'S: one another user owns (a validation run as root created it) stops Caddy's reload — said
#: before anything changes. Root never chowns a file in a folder Caddy writes (deploy/public-gate.sh: a link planted
#: there would hand its target over): the fix is said, by hand
check_caddy_log() {
  local f="$CADDY_LOG/openinterests.log" who
  if [ -L "$f" ]; then no "caddy log: $f is a link"; return; fi
  if [ ! -e "$f" ]; then ok "caddy log: $f not written yet — Caddy creates it as $CADDY_USER"; return; fi
  who=$("$PYTHON3" -c 'import os, pwd, sys
u = os.lstat(sys.argv[1]).st_uid
try:
    print(pwd.getpwuid(u).pw_name)
except KeyError:
    print(u)' "$f")
  if [ "$who" = "$CADDY_USER" ]; then ok "caddy log: $f, $CADDY_USER's"
  else no "caddy log: $f is $who's, not $CADDY_USER's — Caddy's reload cannot open it (chown $CADDY_USER: it by hand)"; fi
}

preconditions() {  # preconditions [served]: `served` while another release serves — its ports and memory read by apply
  PRE_REFUSED=0
  local avail n mode=${1:-}
  if proof_holds "$SHA"; then ok "proof: $PROOF_WHY"
  else no "proof: $SHA — $PROOF_WHY (\`python3 scripts/full_suite_green.py $SHA --record\`, its record put in $PROOFS/)"; fi
  if testnet_here; then
    ok "host: Testnet runs here (${TESTNET_UNITS# }) — Mainnet's site joins the gate"
    if [ -f "$TETC/public.env" ] && [ -f "$CADDY_ETC/oi/testnet.caddy" ]; then ok "gate: applied (deploy/public-gate.sh)"
    else no "gate: not applied — Mainnet's site uses the gate's Caddyfile (deploy/public-gate.sh apply first)"; fi
  else ok "host: Mainnet alone — no Testnet unit installed in $UNITS_DIR"; fi
  if [ -x "$MPY" ] && [ -d "$REL/.mainnet-units" ]; then ok "release: $REL"
  else no "release: $REL not built — \`$0 prepare $SHA\`"; return "$PRE_REFUSED"; fi
  if [ -f "$REL/web/landing/index.html" ] && [ -f "$REL/web/landing/beta/index.html" ]; then ok "landing: in the release"
  else no "landing: $REL/web/landing/ has no index.html or beta/index.html"; fi
  if "$MPY" "$REL/scripts/machine/mainnet_settings_check.py" "$REL" "$REL/deploy/mainnet/mainnet.env" mainnet; then :
  else PRE_REFUSED=$((PRE_REFUSED + 1)); fi
  n=$(grep -h '^Environment=OI_NETWORK=' "$REL/.mainnet-units"/*.service | sort -u | tr '\n' ' ')
  [ "$n" = "Environment=OI_NETWORK=mainnet " ] && ok "units: every one declares mainnet" || no "units: $n"
  #: THE TRADING SWITCH, OFF: nothing here writes it (Vincent's, or deploy/mainnet-swap.sh's under his GO in force)
  if [ -e "$METC/trading.env" ]; then no "trading: $METC/trading.env exists — trading is not this script's to start"
  else ok "trading: off ($METC/trading.env absent)"; fi
  check_bot
  if [ ! -f "$CADDY_ETC/Caddyfile" ]; then no "caddy: no $CADDY_ETC/Caddyfile to add Mainnet's site to"
  elif [ -n "$TESTNET_UNITS" ] && [ ! -f "$CADDY_ETC/oi-gate.users" ]; then no "caddy: no gate to add to"
  #: ITS SITE LOADED (Codex review of a9fe8972): a Caddyfile that never imports /etc/caddy/oi/ — a stock one — validates
  #: without reading mainnet.caddy, and `apply` would start services no host serves
  elif ! grep -qE '^[[:space:]]*import[[:space:]]+/etc/caddy/oi/\*\.caddy[[:space:]]*$' "$CADDY_ETC/Caddyfile" \
       || [ ! -d "$CADDY_ETC/oi" ]; then
    no "caddy: $CADDY_ETC/Caddyfile does not import /etc/caddy/oi/*.caddy, or $CADDY_ETC/oi/ is absent — Mainnet's site would never load"
  else stage_and_validate; fi
  check_caddy_log
  check_dns
  [ "$mode" = served ] && return "$PRE_REFUSED"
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

#: THE PROOF OF A COMMIT (CADRAGE-r3 §2.1): its record names it, from the proof's workflow, with jobs, every one a
#: success — or the commit carries the mark « served here ». PROOF_WHY says which, or why not
PROOF_WHY=""
proof_holds() {  # proof_holds <sha>
  local sha=${1:-}
  if ! [[ "$sha" =~ ^[0-9a-f]{40}$ ]]; then PROOF_WHY="not a full commit SHA"; return 1; fi
  if [ -f "$SERVED/$sha" ] && [ ! -L "$SERVED/$sha" ]; then
    PROOF_WHY="served here (read by check at $(head -c 40 "$SERVED/$sha"))"; return 0
  fi
  if [ ! -f "$PROOFS/$sha.json" ] || [ -L "$PROOFS/$sha.json" ]; then
    PROOF_WHY="no record $PROOFS/$sha.json and never read served here"; return 1
  fi
  PROOF_WHY=$("$PYTHON3" -c 'import json, sys
try:
    r = json.load(open(sys.argv[1]))
except (OSError, ValueError) as exc:
    print("its record is unreadable (%s)" % type(exc).__name__); sys.exit(1)
if not isinstance(r, dict) or r.get("commit") != sys.argv[2]:
    print("its record names another commit"); sys.exit(1)
if r.get("workflow") == "local":
    tree = r.get("tree")
    if not isinstance(tree, str) or len(tree) != 40 or any(c not in "0123456789abcdef" for c in tree):
        print("its local record names no tree"); sys.exit(1)
    print("LOCAL " + tree); sys.exit(0)
if r.get("workflow") != "browser-nightly.yml":
    print("its record is not of the proof (browser-nightly.yml)"); sys.exit(1)
jobs = r.get("jobs")
if not isinstance(jobs, dict) or not jobs:
    print("its record names no job"); sys.exit(1)
bad = sorted("%s=%s" % (k, v) for k, v in jobs.items() if v != "success")
if bad:
    print("its record has a job not green: " + ", ".join(bad)); sys.exit(1)
print("record of %s, run %s, %s green" % (sys.argv[2][:8], r.get("run"), ", ".join(sorted(jobs))))' "$PROOFS/$sha.json" "$sha") \
    || return 1
  case "$PROOF_WHY" in "LOCAL "*) local_holds "$sha" "${PROOF_WHY#LOCAL }" ;; esac
}

#: THE CAPITAL PATHS, AS THE SERVED COMMIT LISTS THEM (deploy/capital-paths.txt; lighter delivery circuit, Vincent
#: 2026-12-15: a short deny-list in place of the former list of the paths without capital): never the candidate's
CAPITAL_LIST="deploy/capital-paths.txt"
inside_list() {  # inside_list <list> <changed paths>: each changed path a line of the list matches, one per line
  local path entry pat
  while IFS= read -r path; do
    [ -n "$path" ] || continue
    while IFS= read -r entry; do
      case "$entry" in ""|"#"*) continue ;; esac
      pat=$entry
      case "$entry" in */) pat="$entry*" ;; esac
      # shellcheck disable=SC2254  # the line is a pattern
      case "$path" in $pat) echo "$path"; break ;; esac
    done <<< "$1"
  done <<< "$2"
}

#: A LOCAL RECORD (framing 89-livraison-continue; the fast lane of the lighter circuit, Vincent 2026-12-15):
#: `scripts/deliver.py` writes it for a merge commit of main whose tree carries the local receipt. It holds only if this
#: clone reads the same tree for the commit, if the commit descends from the commit served here (before.txt's sha=), AND
#: if no path of the diff between them is a capital path, as the SERVED commit lists them, nor a file added under src/,
#: and if no fast delivery was rolled back here since the last full proof (`rolled-back`); otherwise the full proof is
#: required. The full proof of a commit installed this way runs after; a red product test puts the served one back.
local_holds() {  # local_holds <sha> <tree>
  local sha=$1 tree=$2 got served list changed added hit
  if [ -e "$ROLLED_BACK" ]; then
    PROOF_WHY="a local record, but a fast delivery was rolled back here ($(tr '\n' ' ' < "$ROLLED_BACK" 2>/dev/null)): a full proof (browser-nightly.yml) is required until one is green on the release served"
    return 1
  fi
  got=$("$GIT" -C "$OI_HOME" rev-parse --verify -q "$sha^{tree}" 2>/dev/null || true)
  if [ "$got" != "$tree" ]; then
    PROOF_WHY="its local record names the tree ${tree:0:12}, $OI_HOME reads ${got:-nothing} for it: a full proof (browser-nightly.yml) is required"
    return 1
  fi
  served=$(sed -n 's/^sha=//p' "$BEFORE" 2>/dev/null || true)
  if ! [[ "$served" =~ ^[0-9a-f]{40}$ ]]; then
    PROOF_WHY="a local record, but no release served here to compare it with: a full proof (browser-nightly.yml) is required"
    return 1
  fi
  if ! "$GIT" -C "$OI_HOME" merge-base --is-ancestor "$served" "$sha" 2>/dev/null; then
    PROOF_WHY="a local record, but ${sha:0:8} does not descend from the served ${served:0:8}: a full proof (browser-nightly.yml) is required"
    return 1
  fi
  if ! list=$("$GIT" -C "$OI_HOME" show "$served:$CAPITAL_LIST" 2>/dev/null) \
      || ! grep -qv -e '^[[:space:]]*$' -e '^#' <<< "$list"; then
    PROOF_WHY="a local record, but the served release ${served:0:8} lists no capital path ($CAPITAL_LIST): a full proof (browser-nightly.yml) is required"
    return 1
  fi
  if ! changed=$("$GIT" -c core.quotepath=off -C "$OI_HOME" diff --no-renames --name-only "$served" "$sha" 2>/dev/null); then
    PROOF_WHY="a local record, but the diff from ${served:0:8} is unread: a full proof (browser-nightly.yml) is required"
    return 1
  fi
  #: A FILE ADDED UNDER src/: a new module no line lists yet (security review of the circuit, 2026-12-15)
  if ! added=$("$GIT" -c core.quotepath=off -C "$OI_HOME" diff --no-renames --diff-filter=A --name-only "$served" "$sha" -- src/ 2>/dev/null); then
    PROOF_WHY="a local record, but the files added since ${served:0:8} are unread: a full proof (browser-nightly.yml) is required"
    return 1
  fi
  if [ -n "$added" ]; then
    PROOF_WHY="a local record, but the diff from the served ${served:0:8} adds files under src/ ($(echo "$added" | head -5 | tr '\n' ' ')): a full proof (browser-nightly.yml) is required"
    return 1
  fi
  hit=$(inside_list "$list" "$changed")
  if [ -n "$hit" ]; then
    PROOF_WHY="a local record, but the diff from the served ${served:0:8} changes capital paths listed in $CAPITAL_LIST ($(echo "$hit" | head -5 | tr '\n' ' ')): a full proof (browser-nightly.yml) is required"
    return 1
  fi
  PROOF_WHY="local record of ${sha:0:8}, tree ${tree:0:12}; no path changed since the served ${served:0:8} is a capital path"
}

#: THE MARK « SERVED HERE », WRITTEN BY `check` ALONE (Codex framing review r3-2: the history of attempts, before.txt*,
#: written before an installation and kept after a failure, proves nothing): the release `current` names, which is the
#: one applied, read served without a defect
#: THE MARK OF A ROLLBACK REMOVED once the release served has its FULL proof recorded (browser-nightly.yml, every job a
#: success, every test played: `"quarantine": "played"`, review 2 of the circuit) — never on a local record nor on the
#: mark « served here »
clear_rolled_back() {
  local sha
  [ -e "$ROLLED_BACK" ] || return 0
  sha=$(basename "$(readlink "$SRV/current" 2>/dev/null || true)")
  if [[ "$sha" =~ ^[0-9a-f]{40}$ ]] && [ -f "$PROOFS/$sha.json" ] && [ ! -L "$PROOFS/$sha.json" ] \
      && "$PYTHON3" -c 'import json, sys
r = json.load(open(sys.argv[1]))
jobs = r.get("jobs")
sys.exit(0 if r.get("commit") == sys.argv[2] and r.get("workflow") == "browser-nightly.yml" and isinstance(jobs, dict)
         and jobs and all(v == "success" for v in jobs.values()) and r.get("quarantine") == "played" else 1)' \
         "$PROOFS/$sha.json" "$sha" 2>/dev/null; then
    rm -f "$ROLLED_BACK"
    say "${sha:0:8} has its full proof: the mark of the rollback removed, local records hold again"
  else
    say "a fast delivery was rolled back ($ROLLED_BACK): local records refused until a full proof is green on the release served"
  fi
}

mark_served() {
  local cur sha
  cur=$(readlink "$SRV/current" 2>/dev/null || true)
  sha=${cur##*/}
  if ! [[ "$sha" =~ ^[0-9a-f]{40}$ ]] || [ "$cur" != "$SRV/releases/$sha" ]; then say "no mark: \`current\` names no release"; return 1; fi
  if [ "$(sed -n 's/^sha=//p' "$BEFORE")" != "$sha" ]; then say "no mark: \`current\` ($sha) is not the release applied"; return 1; fi
  if [ -n "$(switching_to)" ]; then say "no mark: a switch to $(switching_to) was interrupted"; return 1; fi
  install -d -m 700 "$SERVED"
  if [ -L "$SERVED/$sha" ]; then say "no mark: $SERVED/$sha is a link"; return 1; fi
  date -u +%Y-%m-%dT%H:%M:%SZ > "$SERVED/$sha"
  say "$sha read served: marked « served here »"
}

code_of() {  # code_of <url>: its HTTP status, as anyone gets it — no password anywhere on Mainnet (amendment 3.7)
  local c
  c=$("$CURL" -s --max-time 20 -o /dev/null -w '%{http_code}' "$1" || true)
  echo "${c:-000}"
}

moved_of() {  # moved_of <url>: « status target » of a redirect
  local v
  v=$("$CURL" -s --max-time 20 -o /dev/null -w '%{http_code} %{redirect_url}' "$1" || true)
  echo "${v:-000}"
}

check_env() {
  local bad=0 st u v h addr port pid
  for u in "${STARTED[@]}"; do
    #: A UNIT THE SERVED RELEASE DOES NOT CARRY (one older than it, as the SSH keys' check): said, not required — the
    #: release served before it still reads as served, so that `replace` can leave it
    if ! carried "$u"; then echo "  $(unit "$u") not carried by the served release"; continue; fi
    st=$("$SYSTEMCTL" is-active "$(unit "$u")" || true); echo "  $(unit "$u") $st"; [ "$st" = active ] || bad=1
  done
  #: ITS COLLECTORS SAID, NEVER A FAILURE (COLLECTORS; adversarial review of b4bb2335: one left stopped was unsaid)
  for u in "${COLLECTORS[@]}"; do
    [ -f "$SRV/current/.mainnet-units/$(unit "$u")" ] || continue
    st=$("$SYSTEMCTL" is-active "$(unit "$u")" || true)
    if [ "$st" = active ]; then echo "  $(unit "$u") active"
    else echo "  warning: $(unit "$u") $st — its data stops; the release served all the same (journalctl -u $(unit "$u"))"; fi
  done
  #: TRADING OFF OR OPEN, NEVER BETWEEN (Mainnet's check, 2026-11-27: written before the opening, it read every running
  #: process's OI_TRADING as a defect and the release served was never marked « served here »). Off: the switch absent,
  #: the signer stopped, OI_TRADING in no process. Open — Vincent's gestures (docs/machine/MAINNET-GO.md, « Turning it
  #: on and off »): the switch, the signer started, OI_TRADING=mainnet in every running process, and a GO file for
  #: mainnet naming THE COMMIT SERVED. Anything else is a defect.
  local open=0 want served_sha go
  [ -e "$METC/trading.env" ] && open=1
  st=$("$SYSTEMCTL" is-active "$(unit signer).service" || true)
  if [ "$open" = 1 ]; then
    echo "  $(unit signer).service $st (trading open)"; [ "$st" = active ] || bad=1
    served_sha=$(basename "$(readlink "$SRV/current" 2>/dev/null || true)")
    go=$("$PYTHON3" -c 'import json, sys
try:
    d = json.load(open(sys.argv[1]))
except Exception:
    sys.exit(1)
print("ok" if d.get("network") == "mainnet" and d.get("commit") == sys.argv[2] else "other")' "$METC/go.json" "$served_sha" 2>/dev/null || echo none)
    case "$go" in
      #: THE FILE READ, NOT JUDGED: its window, origin and fields are the service's to judge (orders/mainnet_go.py) — an
      #: expired GO refuses new entries, the release served stays healthy (Codex code review of e119d4e9)
      ok) echo "  trading open, a GO for the commit served (${served_sha:0:8}); its window and fields judged by the service" ;;
      other) echo "  trading open, but the GO names another commit or network than ${served_sha:0:8}"; bad=1 ;;
      *) echo "  trading open without a readable GO file ($METC/go.json)"; bad=1 ;;
    esac
  else
    echo "  $(unit signer).service $st (no trading)"; [ "$st" != active ] || bad=1
  fi
  local procs=("${PERMANENT[@]}")
  #: TRADING OPEN, THE SIGNER READ AS THE OTHERS: its user, its network, its running environment (Codex code review of
  #: e119d4e9 — only its state was read)
  [ "$open" = 1 ] && procs+=(signer)
  for u in "${procs[@]}"; do
    v=$("$SYSTEMCTL" show -p User --value "$(unit "$u").service"); [ "$v" = "$MUSER" ] || { echo "  $u runs as ${v:-root}"; bad=1; }
    v=$("$SYSTEMCTL" show -p Environment --value "$(unit "$u").service")
    #: THE DASHBOARD RUNS NO TRADING CODE AND DECLARES NO NETWORK (tests/test_units_declare_the_network.py)
    [ "$u" = dashboard ] || case " $v " in *" OI_NETWORK=mainnet "*) ;; *) echo "  $u: OI_NETWORK not mainnet"; bad=1 ;; esac
    case "$v" in *OI_TRADING=*) echo "  $u: OI_TRADING set"; bad=1 ;; esac
    #: THE SWITCH READ WHERE IT RUNS (Mainnet's opening, 2026-11-25): `show -p Environment` lists the unit's
    #: Environment= lines, never its EnvironmentFile= — it said « no OI_TRADING » over four processes holding
    #: OI_TRADING=mainnet. Each running process's own environment, as the kernel keeps it
    pid=$("$SYSTEMCTL" show -p MainPID --value "$(unit "$u").service" || true)
    if [ -n "$pid" ] && [ "$pid" != 0 ] && [ -r "$PROC/$pid/environ" ]; then
      want=$(tr '\0' '\n' < "$PROC/$pid/environ" | grep '^OI_TRADING=' || true)
      if [ "$open" = 1 ]; then
        [ "$want" = "OI_TRADING=mainnet" ] || { echo "  $u: ${want:-no OI_TRADING} in its running environment, trading open"; bad=1; }
      elif [ -n "$want" ]; then
        echo "  $u: OI_TRADING in its running environment"; bad=1
      fi
    else echo "  $u: its running environment unread (pid ${pid:-none})"; bad=1; fi
  done
  if [ "$open" = 1 ]; then echo "  user $MUSER; network mainnet; OI_TRADING=mainnet in every running process"
  else echo "  user $MUSER; network mainnet; no OI_TRADING in any running process"; fi
  while read -r addr; do
    port=${addr##*:}
    case " $LOCAL_PORTS " in *" $port "*) case "$addr" in 127.0.0.1:*|'[::1]':*) ;; *) echo "  EXPOSED $addr"; bad=1 ;; esac ;; esac
  done < <("$SS" -Hltn | awk '{print $4}')
  #: TESTNET OUT OF REACH, MAINNET'S ROOT ITS USER'S ALONE
  for f in "$UNITS_DIR"/openinterests-*.service; do
    case "$f" in */openinterests-mainnet-*) continue ;; esac
    [ -f "$f.d/zz-oi-not-mainnet.conf" ] || { echo "  $(basename "$f") reaches Mainnet's paths"; bad=1; }
  done
  #: A MAINNET FAILURE ALERTS THROUGH MAINNET'S OWN ALERT — its bot, its release — never Testnet's (the new host,
  #: 2026-11-25: nine services named a template whose bot and venv were not there)
  [ -f "$UNITS_DIR/$(unit alert@.service)" ] || { echo "  $(unit alert@.service) not installed"; bad=1; }
  for f in "$UNITS_DIR"/openinterests-mainnet-*.service; do
    [ -f "$f" ] || continue
    v=$(awk -v ok="OnFailure=$(unit alert@)%n.service" '/^OnFailure=/ && $0 != ok' "$f")
    [ -z "$v" ] || { echo "  $(basename "$f") alerts through $v"; bad=1; }
  done
  v=$("$PYTHON3" -c 'import os, pwd, stat, sys; s = os.stat(sys.argv[1]); print(pwd.getpwuid(s.st_uid).pw_name,
oct(stat.S_IMODE(s.st_mode))[2:])' "$DATA")
  echo "  $DATA $v"; [ "$v" = "$MUSER 700" ] || bad=1
  #: THE APP, ON THE MACHINE AND ON ITS NAME
  h=$("$CURL" -s --max-time 20 "http://127.0.0.1:9787/api/account/me" || true); echo "  127.0.0.1:9787 /api/account/me $h"
  case "$h" in *'"address": null'*) ;; *) bad=1 ;; esac
  #: OPEN TO READ, WITHOUT A PASSWORD; ITS PROFILER NOT A VISITOR'S
  v=$(code_of "$APP/markets/"); echo "  $APP/markets/ $v, no password"; [ "$v" = 200 ] || bad=1
  v=$(code_of "$APP/api/page/asset?slug=btc&profile=1"); echo "  $APP/…?profile=1 $v"; [ "$v" = 404 ] || bad=1
  #: THE LANDING, ITS SUB-PAGE AND IMAGE; ANY OTHER PATH TO THE SAME PATH ON THE APP; www TO THE LANDING
  for u in / /beta/ /assets/share.png; do
    v=$(code_of "$HOME_SITE$u"); echo "  $HOME_SITE$u $v"; [ "$v" = 200 ] || bad=1
  done
  v=$(moved_of "$HOME_SITE/markets/?x=1"); echo "  $HOME_SITE/markets/?x=1 $v"; [ "$v" = "301 $APP/markets/?x=1" ] || bad=1
  v=$(moved_of "https://www.openinterests.trade/x"); echo "  www $v"; [ "$v" = "301 $HOME_SITE/x" ] || bad=1
  v=$(code_of "$SIGNER/"); echo "  $SIGNER/ $v (its certificate served; the page waits for trading)"
  [ "$v" != 000 ] || bad=1
  #: THE SSH KEYS ACCEPTED HERE, AS PINNED: the pin there, its check not failed — once the served release carries it
  if ! carried ssh-keys.service; then echo "  SSH keys: no check in the served release"
  elif [ ! -f "$SSH_PIN" ]; then echo "  no SSH keys pinned ($SSH_PIN)"; bad=1
  elif [ "$("$SYSTEMCTL" is-active "$(unit ssh-keys.service)" || true)" = failed ]; then
    echo "  SSH keys changed since their pin: journalctl -u $(unit ssh-keys.service)"; bad=1
  else echo "  SSH keys as pinned (last check not failed)"; fi
  #: THE UNITS INSTALLED ARE THE SERVED RELEASE'S (dossier 80, constat 3): byte for byte those of `current`, and none
  #: it does not carry — a unit of another release left installed is a defect
  local rendered="$SRV/current/.mainnet-units"
  if [ ! -d "$rendered" ]; then echo "  no units rendered in $rendered"; bad=1; fi
  for f in "$rendered"/*; do
    [ -f "$f" ] || continue
    cmp -s "$f" "$UNITS_DIR/$(basename "$f")" || { echo "  $(basename "$f") installed is not the served release's"; bad=1; }
  done
  for f in "$UNITS_DIR"/openinterests-mainnet-* "$UNITS_DIR"/openinterests-mainnet.slice; do
    [ -f "$f" ] || continue
    [ -f "$rendered/$(basename "$f")" ] || { echo "  $(basename "$f") installed, not carried by the served release"; bad=1; }
  done
  v=$(awk '/^MemAvailable:/ {print int($2 / 1024)}' "$MEMINFO")
  echo "  memory: $v MiB available; Mainnet's slice $("$SYSTEMCTL" show -p MemoryCurrent --value openinterests-mainnet.slice)"
  return $bad
}

#: BEFORE.TXT, REWRITTEN WHOLE BY A RENAME: switching_to says the release a switch started towards and did not finish
switching_to() { sed -n 's/^switching=//p' "$BEFORE"; }
before_set() {  # before_set <key> [value]: its line <key>= replaced, or removed without a value
  grep -v "^$1=" "$BEFORE" > "$BEFORE.next" || true
  if [ $# -ge 2 ]; then echo "$1=$2" >> "$BEFORE.next"; fi
  mv "$BEFORE.next" "$BEFORE"
}
before_served() {  # before_served <sha>: <sha> the release applied, no switch pending — one rename
  grep -v -e '^sha=' -e '^switching=' "$BEFORE" > "$BEFORE.next" || true
  echo "sha=$1" >> "$BEFORE.next"
  mv "$BEFORE.next" "$BEFORE"
}

#: A FILE OR A LINK PUT IN PLACE BY A RENAME — one system call: a reader finds the old one or the new, never none
#: (dossier 80, §3: never `ln -sfn`, which removes then creates)
put_file() {  # put_file <from> <to>
  cp "$1" "$2.next"
  chmod 644 "$2.next"
  "$PYTHON3" -c 'import os, sys; os.replace(sys.argv[1], sys.argv[2])' "$2.next" "$2" || { rm -f "$2.next"; return 1; }
}
point_current() {  # point_current <release>: `current` names it
  "$PYTHON3" -c 'import os, sys
nxt = sys.argv[2] + ".next"
if os.path.lexists(nxt):
    os.unlink(nxt)
os.symlink(sys.argv[1], nxt)
os.replace(nxt, sys.argv[2])' "$1" "$SRV/current"
}

permanent() {  # permanent <unit file name>: one of the three permanent services
  local u
  for u in "${PERMANENT[@]}"; do [ "$1" = "$(unit "$u").service" ] && return 0; done
  return 1
}

#: THE SSH KEYS PINNED BEFORE ANYTHING CHANGES, ONCE: a pin already there is kept (a change since is never accepted by an
#: installation — `keys` is the deliberate gesture)
pin_keys_once() {
  if carried ssh-keys.service "$REL" && [ ! -f "$SSH_PIN" ]; then
    "$PYTHON3" "$REL/scripts/machine/ssh_keys.py" pin "$SSH_PIN" \
      || refuse "the SSH keys accepted here are unread, not pinned; nothing changed"
  fi
}

#: THE GESTURES `apply` AND `switch` SHARE, ON $REL (dossier 80: one function, so that they never diverge) — run with the
#: release's services stopped: its data folders and settings, its units (one it does not carry disabled and removed),
#: Testnet kept out of its reach, `current` renamed to it, systemd reloaded, its permanent services started, its Caddy
#: site put and reloaded, its landing, its triggers started, its signer enabled (not started: the trading switch)
install_release() {
  local d f u name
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
  #: TRAVERSABLE BY THE SERVICE, NOT LISTABLE (Mainnet's opening, 2026-11-25: at 0700 its user could not even stat
  #: go.json — a PermissionError the relay does not read as « not open », every entry would have failed); its secrets
  #: stay 0600 (approval.env, paper.env, trading.env), root's
  install -d -m 711 "$METC"
  chmod 711 "$METC"
  install -m 644 "$REL/deploy/mainnet/mainnet.env" "$METC/mainnet.env"
  if [ ! -f "$METC/paper.env" ]; then
    address=$("$PYTHON3" -c 'import json, sys; print(json.load(open(sys.argv[1]))["account"])' \
              "$REL/data/canary/mainnet/2026-09-22/CANARY-PLAN-mn2.json")
    [[ "$address" =~ ^0x[0-9a-fA-F]{40}$ ]] || refuse "the account's public address is unread; settings left in $METC"
    ( umask 077; printf 'OI_PAPER_DIR=%s\nOI_PAPER_ACCOUNT=%s\nOI_AGENTS_DIR=%s\n' "$DATA/paper" "$address" \
        "$DATA/agents" > "$METC/paper.env" )
  fi
  #: ITS UNITS: one installed that it does not carry (the SSH keys' check, going back to a release older than it)
  #: disabled and removed; its own installed; TESTNET'S KEPT OUT OF ITS REACH
  for f in "$UNITS_DIR"/openinterests-mainnet-* "$UNITS_DIR"/openinterests-mainnet.slice; do
    [ -f "$f" ] || continue
    name=$(basename "$f")
    [ ! -f "$REL/.mainnet-units/$name" ] || continue
    case "$name" in *@.service) ;; *) "$SYSTEMCTL" disable --quiet --now "$name" ;; esac
    "$SYSTEMCTL" reset-failed "$name" 2>/dev/null || true
    rm -f "$f"
  done
  install -m 644 "$REL/.mainnet-units"/* "$UNITS_DIR/"
  for f in "$UNITS_DIR"/openinterests-*.service; do
    [ -f "$f" ] || continue
    case "$f" in */openinterests-mainnet-*) continue ;; esac
    if ! cmp -s "$REL/deploy/mainnet/zz-oi-not-mainnet.conf" "$f.d/zz-oi-not-mainnet.conf"; then
      install -d -m 755 "$f.d"
      install -m 644 "$REL/deploy/mainnet/zz-oi-not-mainnet.conf" "$f.d/zz-oi-not-mainnet.conf"
    fi
    grep -qx "isolated=$(basename "$f")" "$BEFORE" || echo "isolated=$(basename "$f")" >> "$BEFORE"
  done
  point_current "$REL"
  "$SYSTEMCTL" daemon-reload
  #: TESTNET'S LONG SERVICES RESTARTED, THOSE RUNNING, AT EACH INSTALLATION, so that the drop-in that keeps Mainnet out
  #: of their reach holds as installed (second review, constat 4: restarted only when it changed during the call, a way
  #: back left one running without its restriction reloaded)
  for u in "${TESTNET_LONG[@]}"; do
    if [ "$("$SYSTEMCTL" is-active "$u.service" || true)" = active ]; then "$SYSTEMCTL" restart "$u.service"; fi
  done
  #: EACH START HERE IS THE SWITCH'S OWN GESTURE (incident of 2026-12-17, 13:17 UTC: the way back to the release kept
  #: refused by the approval service's start limit, 3 in 600 s, the swap's restarts counted): its count set back to zero
  #: first (systemctl(1), reset-failed: « use this command to make it startable again ») — `wait_steady` still reads a
  #: service that falls and restarts
  for u in "${PERMANENT[@]}"; do
    "$SYSTEMCTL" reset-failed "$(unit "$u").service" 2>/dev/null || true
    "$SYSTEMCTL" enable --quiet --now "$(unit "$u").service"
  done
  put_file "$REL/deploy/mainnet/mainnet.caddy" "$CADDY_ETC/oi/mainnet.caddy"
  "$SYSTEMCTL" reload caddy
  install_landing "$REL/web/landing" "$SHA"
  #: THE SAME FOR EVERY UNIT IT STARTS (adversarial review, 2026-12-17: the hypotheses admin, 5 starts in 600 s, would be
  #: the next to refuse a burst of switches and their ways back)
  for u in "${STARTED[@]}"; do
    permanent "$(unit "$u")" && continue
    if carried "$u" "$REL"; then
      "$SYSTEMCTL" reset-failed "$(unit "$u")" 2>/dev/null || true
      "$SYSTEMCTL" enable --quiet --now "$(unit "$u")"
    fi
  done
  #: ITS COLLECTORS, BEST EFFORT: a start refused is said, never an exit (COLLECTORS)
  for u in "${COLLECTORS[@]}"; do
    [ -f "$REL/.mainnet-units/$(unit "$u")" ] || continue
    "$SYSTEMCTL" reset-failed "$(unit "$u")" 2>/dev/null || true
    "$SYSTEMCTL" enable --quiet --now "$(unit "$u")" \
      || say "$(unit "$u") not started (its failure alerts; the release is served without it)"
  done
  #: A TRIGGER IT CARRIES THAT `STARTED` DOES NOT NAME (a release older than this script: the Builder's scan path) IS
  #: INSTALLED, NEVER STARTED — disabled too (adversarial review of bcdd23cb: a forward switch that ends before this
  #: function only stops it; its enablement left, the way back to that release would have it start at the next boot)
  local wanted=" ${STARTED[*]} "
  for f in "$REL/.mainnet-units"/*.timer "$REL/.mainnet-units"/*.path; do
    [ -f "$f" ] || continue
    name=$(basename "$f")
    case "$wanted" in *" ${name#openinterests-mainnet-} "*) continue ;; esac
    "$SYSTEMCTL" disable --quiet --now "$name"
  done
  #: A LONG SERVICE RETIRED THAT IT STILL CARRIES (a release older than this script: the Break / Bounce engine's Admin)
  #: IS INSTALLED, NEVER STARTED — disabled too, as the triggers above
  for u in "${RETIRED[@]}"; do
    [ -f "$REL/.mainnet-units/$(unit "$u")" ] || continue
    "$SYSTEMCTL" disable --quiet --now "$(unit "$u")"
  done
  #: ENABLED, NOT STARTED: its condition is the trading switch, absent
  "$SYSTEMCTL" enable --quiet "$(unit signer).service"
}

#: THE JOBS OF MAINNET RUNNING: every service installed but the three permanent ones and the alert's template — the
#: signer included, trading closed — read otherwise than `inactive` or `failed`: one line each, « <unit> (<state>) »
#: THE COLLECTORS INSTALLED, STARTED AGAIN BEST EFFORT AT ANY EXIT OF A SWITCH PAST ITS JOBS STOPPED (adversarial review of
#: b4bb2335: a refused switch started its triggers again, never the collector it had stopped with the jobs): never a
#: failure, never an exit code changed
collectors_again() {
  local u
  for u in "${COLLECTORS[@]}"; do
    [ -f "$UNITS_DIR/$(unit "$u")" ] || continue
    "$SYSTEMCTL" reset-failed "$(unit "$u")" 2>/dev/null || true
    "$SYSTEMCTL" start "$(unit "$u")" 2>/dev/null || say "$(unit "$u") not started again (its failure alerts)"
  done
  return 0
}

running_jobs() {
  local f name st
  for f in "$UNITS_DIR"/openinterests-mainnet-*.service; do
    [ -f "$f" ] || continue
    name=$(basename "$f")
    case "$name" in *@.service) continue ;; esac
    permanent "$name" && continue
    st=$("$SYSTEMCTL" is-active "$name" || true)
    case "$st" in inactive|failed) ;; *) echo "$name ($st)" ;; esac
  done
}

#: THE PERMANENT SERVICES UP AND STAYING UP (dossier 80, constat 6): each active and the app answering on the machine,
#: within UP_S; then the same process (MainPID, NRestarts) read again STEADY_S later — a service that fell and was
#: restarted meanwhile is not read served
processes() {
  local u
  for u in "${PERMANENT[@]}"; do
    printf '%s %s %s; ' "$u" "$("$SYSTEMCTL" show -p MainPID --value "$(unit "$u").service" || true)" \
      "$("$SYSTEMCTL" show -p NRestarts --value "$(unit "$u").service" || true)"
  done
}
wait_steady() {
  local until=$((SECONDS + UP_S)) u up first second
  while :; do
    up=1
    for u in "${PERMANENT[@]}"; do [ "$("$SYSTEMCTL" is-active "$(unit "$u").service" || true)" = active ] || up=0; done
    if [ "$up" = 1 ] && [ "$("$CURL" -s --max-time 5 -o /dev/null -w '%{http_code}' http://127.0.0.1:9787/api/account/me \
                             || true)" = 200 ]; then
      break
    fi
    if [ "$SECONDS" -ge "$until" ]; then echo "  the permanent services not all active and answering within ${UP_S} s"; return 1; fi
    sleep 2
  done
  first=$(processes)
  case "$first" in *" 0 "*|*"  "*) echo "  a permanent service without its process: $first"; return 1 ;; esac
  sleep "$STEADY_S"
  second=$(processes)
  if [ "$first" != "$second" ]; then echo "  a permanent service restarted within ${STEADY_S} s: ${first}→ ${second}"; return 1; fi
  echo "  the permanent services up, the same processes ${STEADY_S} s later: $second"
}

#: `inspect`: THE SERVED ENVIRONMENT READ FOR A DIAGNOSIS, NOTHING WRITTEN ANYWHERE (dossier 79, lot 2 B: each read of
#: /etc, each journalctl or systemctl loop, incidents.py run as another user, asked Vincent's click). No file, no mark,
#: no lock — never deploy_lock, which creates its file and would refuse a deployment starting meanwhile —; systemctl for
#: `is-active` and `show` only; the trading switch said present or absent, never read; the GO, approval.env and
#: paper.env never opened; the Caddy site's retry rule counted, never printed. It judges nothing (that is `check`'s):
#: it says, and ends 0. ITS RELEASE NAMED ONCE (adversarial review of ecabb3c4, constat 3): `current` read once, every
#: line then read from that release — a switch renaming it meanwhile never mixes two in one report —, and a deployment
#: holding the lock said first, read in /proc/locks, never by a lock of its own: `deploy_lock` does not wait, so even a
#: shared lock held an instant would refuse the swap's `replace` or `check` starting then. NO TEMPORARY FILE (constat
#: 2: a here-string may be one, under $TMPDIR). ITS PYTHON ISOLATED (constat 1: -I, the PYTHON* variables and the
#: script's folder ignored — a PYTHONPATH put before the gesture never imports a module of its own as root)
ALERTS="${OI_MAINNET_ALERTS:-/var/lib/openinterests-mainnet-alerts}"
lines_of() {  # lines_of <n>: « 1 line », « 0 lines »
  if [ "$1" = 1 ]; then echo "1 line"; else echo "$1 lines"; fi
}
seconds_of() {  # seconds_of <µs>: « 42.5 s »
  echo "$(($1 / 1000000)).$((($1 % 1000000) / 100000)) s"
}
#: deploying: a process holds the deploy lock or the swap's (deploy/mainnet-swap.sh holds its own for its whole run,
#: this script's only while one of its verbs runs) — their device and inode in the kernel's table of locks, read only
SWAP_LOCK="${OI_SWAP_LOCK:-/run/oi-mainnet-swap.lock}"
deploying() {
  [ -r "$PROC/locks" ] || return 1
  "$PYTHON3" -I -B -c 'import os, sys
held = set()
for f in sys.argv[2:]:
    try:
        s = os.stat(f)
    except OSError:
        continue
    held.add("%02x:%02x:%d" % (os.major(s.st_dev), os.minor(s.st_dev), s.st_ino))
for line in open(sys.argv[1]):
    w = line.split()
    if "FLOCK" in w and held & set(w):
        sys.exit(0)
sys.exit(1)' "$PROC/locks" "$DEPLOY_LOCK" "$SWAP_LOCK" 2>/dev/null
}
inspect_env() {
  local cur rel sha rendered f name same=0 n d i st start end result when line out rc py
  if deploying; then echo "a deployment runs: this reading may mix two releases"; fi
  cur=$(readlink "$SRV/current" 2>/dev/null || true)
  case "$cur" in /*|"") rel=$cur ;; *) rel="$SRV/$cur" ;; esac
  sha=${cur##*/}
  #: THE VERSION SERVED AND ITS MARK
  if [ -z "$cur" ]; then echo "served: none ($SRV/current absent)"
  else
    echo "served: $sha ($SRV/current → $cur)"
    if [[ "$sha" =~ ^[0-9a-f]{40}$ ]] && [ -f "$SERVED/$sha" ] && [ ! -L "$SERVED/$sha" ]; then
      echo "mark: « served here » since $(head -c 40 "$SERVED/$sha")"
    else echo "mark: not marked « served here »"; fi
  fi
  if applied; then
    line=$(switching_to || true)
    if [ -n "$line" ]; then line="a switch to $line pending"; else line="no switch pending"; fi
    echo "applied: $(sed -n 's/^sha=//p' "$BEFORE"); $line"
  else echo "applied: no ($BEFORE absent)"; fi
  line=""
  for f in "${PERMANENT[@]}"; do
    line="$line${line:+, }$(unit "$f").service $("$SYSTEMCTL" is-active "$(unit "$f").service" || true)"
  done
  echo "permanent: $line"
  #: THE UNITS INSTALLED, BYTE FOR BYTE, AGAINST THE SERVED RELEASE'S: the count, then each one missing, different or
  #: foreign named under it
  rendered="$rel/.mainnet-units"
  if [ -z "$cur" ] || [ ! -d "$rendered" ]; then echo "units: none rendered (no served release)"
  else
    out=""
    for f in "$rendered"/*; do
      [ -f "$f" ] || continue
      name=$(basename "$f")
      if [ ! -f "$UNITS_DIR/$name" ]; then out="$out  MISSING    $name"$'\n'
      elif cmp -s "$f" "$UNITS_DIR/$name"; then same=$((same + 1))
      else out="$out  DIFFERENT  $name"$'\n'; fi
    done
    for f in "$UNITS_DIR"/openinterests-mainnet-* "$UNITS_DIR"/openinterests-mainnet.slice; do
      [ -f "$f" ] || continue
      [ -f "$rendered/$(basename "$f")" ] || out="$out  FOREIGN    $(basename "$f")"$'\n'
    done
    echo "units: $same identical, byte for byte, to the served release's"
    printf '%s' "$out"
  fi
  #: THE PROXY'S RETRY RULE IN PLACE (dossier 80, §11): its directives counted, the file never printed
  f="$CADDY_ETC/oi/mainnet.caddy"
  if [ -f "$f" ]; then
    d=$(grep -cE '^[[:space:]]*lb_try_duration[[:space:]]' "$f" || true)
    i=$(grep -cE '^[[:space:]]*lb_try_interval[[:space:]]' "$f" || true)
    echo "caddy: lb_try_duration on $(lines_of "${d:-0}"), lb_try_interval on $(lines_of "${i:-0}") (mainnet.caddy, not printed)"
  else echo "caddy: no mainnet.caddy in $CADDY_ETC/oi"; fi
  #: EACH JOB'S LAST RUN: every service installed but the three permanent ones, the signer and the alert's template
  for f in "$UNITS_DIR"/openinterests-mainnet-*.service; do
    [ -f "$f" ] || continue
    name=$(basename "$f")
    case "$name" in *@.service|"$(unit signer).service") continue ;; esac
    permanent "$name" && continue
    st=$("$SYSTEMCTL" is-active "$name" || true)
    start=$("$SYSTEMCTL" show -p ExecMainStartTimestampMonotonic --value "$name" || true)
    end=$("$SYSTEMCTL" show -p ExecMainExitTimestampMonotonic --value "$name" || true)
    result=$("$SYSTEMCTL" show -p Result --value "$name" || true)
    when=$("$SYSTEMCTL" show -p ExecMainStartTimestamp --value "$name" || true)
    if ! [[ "$start" =~ ^[0-9]+$ ]] || [ "$start" = 0 ]; then line="never run"
    elif ! [[ "$end" =~ ^[0-9]+$ ]] || [ "$end" -lt "$start" ]; then line="running · started ${when:-?}"
    else line="last run $(seconds_of $((end - start))) · result ${result:-?} · started ${when:-?}"; fi
    echo "job: $name ${st:-unknown} · $line"
  done
  #: THE INCIDENT REGISTER OF MAINNET'S ALERT (its state, root's), EXAMINED BY THE SERVED RELEASE'S OWN SCRIPT — a read
  py="$rel/.venv/bin/python"
  if [ -z "$cur" ] || [ ! -x "$py" ] || [ ! -f "$rel/scripts/machine/incidents.py" ]; then
    echo "incidents: unread, no served release"
  else
    rc=0
    out=$(OI_ALERT_STATE="$ALERTS" "$py" -I -B "$rel/scripts/machine/incidents.py" check 2>&1) || rc=$?
    printf '%s\n' "$out" | sed 's/^/incidents: /'
    echo "incidents: check exit $rc by ${sha:0:8}'s incidents.py ($ALERTS/incidents.jsonl)"
  fi
  #: TRADING: THE SWITCH PRESENT OR ABSENT, NEVER READ; THE SIGNER'S STATE
  st=$("$SYSTEMCTL" is-active "$(unit signer).service" || true)
  if [ -e "$METC/trading.env" ]; then echo "trading: open — trading.env present (not read); $(unit signer).service $st"
  else echo "trading: closed — trading.env absent; $(unit signer).service $st"; fi
}

VERB="${1:-}"
case "$VERB" in build|prepare|apply|check|replace|switch|landing|site|rollback|rolled-back|keys) deploy_lock ;; esac
case "$VERB" in
  build)
    #: THE RELEASE PUT IN PLACE, NOTHING THAT RUNS CHANGED (adversarial review of #1805, C4): the swap builds the release
    #: it installs before it marks a rollback or closes trading — a rollback's target, removed by the prune, built again
    #: from the clone; failed, nothing done. Its proof first, as `prepare`; trading open or closed, never read further
    release_of "${2:-}"
    proof_holds "$SHA" || refuse "no proof for $SHA: $PROOF_WHY — nothing built"
    build_release
    ;;
  prepare)
    release_of "${2:-}"
    #: THE PROOF BEFORE ANY BUILD (Vincent's objection on 6f1bc041, 2026-11-30: « La preuve doit toujours précéder
    #: l'exécution du candidat sur Mainnet ») — the build runs the candidate's own pip and units.py as root
    proof_holds "$SHA" || refuse "no proof for $SHA: $PROOF_WHY — nothing built"
    build_release
    if preconditions; then say "every precondition holds for $SHA; \`apply $SHA\` would start Mainnet, without trading"
    else say "$PRE_REFUSED refused — no Mainnet"; exit 1; fi
    ;;
  apply)
    release_of "${2:-}"
    ! applied || refuse "already applied ($BEFORE)"
    preconditions || refuse "a precondition does not hold; nothing changed"
    pin_keys_once
    landing_lock
    install -d -m 700 "$BACKUP"
    {
      "$GETENT" passwd "$MUSER" >/dev/null 2>&1 && echo "user=kept" || echo "user=created"
      echo "current=$(readlink "$SRV/current" 2>/dev/null || true)"
      echo "sha=$SHA"
    } > "$BEFORE"
    #: CADDY'S SITE FIRST, VALIDATED IN PLACE: refused, it is removed and nothing else is done. The sites installed are
    #: read through copies whose logs go to a scratch folder (`staged`'s reason: a validation as root opens each log a
    #: site names — mainnet.caddy's, imported in place, created the machine's log root's on the new host)
    install -m 644 "$REL/deploy/mainnet/mainnet.caddy" "$CADDY_ETC/oi/mainnet.caddy"
    scratch=$(mktemp -d "${TMPDIR:-/tmp}/oi-validate.XXXXXX")
    mkdir -p "$scratch/oi"
    for f in "$CADDY_ETC"/oi/*.caddy; do
      if [ -f "$f" ]; then sed "s#/var/log/caddy/#$scratch/#g" "$f" > "$scratch/oi/$(basename "$f")"; fi
    done
    sed "s#/etc/caddy/oi/#$scratch/oi/#g; s#/var/log/caddy/#$scratch/#g" "$CADDY_ETC/Caddyfile" \
      > "$CADDY_ETC/.oi-validate.Caddyfile"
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
    install_release
    sleep "${OI_MAINNET_SETTLE_S:-75}"
    if check_env; then say "applied: $APP on $SHA, open to read, without trading; the landing at $HOME_SITE"
    else refuse "applied, but a check fails above — run \`$0 rollback\` unless it is understood"; fi
    ;;
  inspect)
    #: NO ARGUMENT: anything after the verb is a usage error, nothing read
    [ $# -eq 1 ] || { echo "usage: mainnet-env.sh inspect (no argument)" >&2; exit 2; }
    say "inspect — read only, nothing written, no secret printed"
    inspect_env
    ;;
  check)
    #: READ WITHOUT A DEFECT: the release served is marked « served here » — the one proof `apply` accepts for it again
    #: A SWITCH INTERRUPTED (dossier 80, constat 3) IS NEVER READ SERVED: `replace` takes it back first
    if applied && [ -n "$(switching_to)" ]; then
      check_env || true
      refuse "a switch to $(switching_to) was interrupted (switching= in $BEFORE): not served as checked — \`replace\` takes it back to the release kept"
    fi
    if applied; then
      check_env
      mark_served
      clear_rolled_back
    else say "not applied"; fi
    ;;
  rolled-back)
    #: THE MARK OF A ROLLBACK, written by `deploy/mainnet-swap.sh <sha> --rollback` before anything is done: the release
    #: undone, and when — never removed here but by `check` (a full proof green on the release served)
    [[ "${2:-}" =~ ^[0-9a-f]{40}$ ]] || refuse "\`rolled-back <40-hex sha of the release undone>\`"
    install -d -m 700 "$BACKUP"
    [ ! -L "$ROLLED_BACK" ] || refuse "$ROLLED_BACK is a link"
    printf 'sha=%s\nat=%s\n' "$2" "$(date -u +%Y-%m-%dT%H:%M:%SZ)" > "$ROLLED_BACK" || refuse "$ROLLED_BACK not written"
    say "rolled back from ${2:0:8}: no local record holds until a full proof is green on the release served"
    ;;
  replace)
    #: A MACHINE ALREADY SERVED, A TO B (CADRAGE-r3 §2.1): EVERYTHING READ BEFORE ANYTHING IS TOUCHED — each refusal
    #: leaves A served, intact. Only then B PUT IN PLACE OF A, the site never taken away (dossier 80): `switch B`, a
    #: child; failed past its first gesture, `switch A`
    release_of "${2:-}"
    NEW=$SHA
    #: 1. TRADING CLOSED: a switch stops and starts the services the switch would reopen trading in. Under a GO in force
    #: the swap closes and reopens it (deploy/mainnet-swap.sh, the agent's since 2026-11-29); otherwise it is Vincent's
    #: (docs/machine/MAINNET-GO.md, « Turning it on and off »); this script never writes, removes or moves the switch
    #: nor the GO
    if [ -e "$METC/trading.env" ]; then
      refuse "trading is open ($METC/trading.env present): \`deploy/mainnet-swap.sh $NEW\` closes it, replaces and reopens under the GO in force (docs/machine/MAINNET-GO.md) — nothing read nor stopped, the served release kept"
    fi
    applied || refuse "Mainnet is not applied here: \`apply $NEW\` installs a first release"
    OLD=$(sed -n 's/^sha=//p' "$BEFORE")
    #: THE RULE OF THE EXITS, HELD BY `replace` ITSELF (dossier 80, §10.3): while the release `current` names may not be
    #: the one checked (a switch interrupted, B failed past its first gesture), any exit but those written below is 3
    UNCHECKED=0
    trap 'rc=$?; if [ "$UNCHECKED" = 1 ] && [ "$rc" != 3 ]; then echo "mainnet: ERROR — replace ended (exit $rc) with Mainnet NO LONGER SERVED as checked" >&2; exit 3; fi' EXIT
    #: A SWITCH INTERRUPTED (killed, the machine rebooted, a way back that failed — dossier 80, constat 3 and §10.2), or
    #: `current` not the release applied: A, the release kept and marked, put back first — the jobs of the release
    #: abandoned stopped. It does not come back: Mainnet is not served as checked. Never « already served »
    pending=$(switching_to)
    if [ -n "$pending" ] || [ "$(readlink "$SRV/current" 2>/dev/null || true)" != "$SRV/releases/$OLD" ]; then
      UNCHECKED=1
      say "a switch to ${pending:-another release} was not finished: ${OLD:0:8}, the release kept, put back first"
      if ! bash "$SELF" switch "$OLD" back; then
        echo "mainnet: ERROR — ${OLD:0:8} did not come back: Mainnet is NO LONGER SERVED as checked" >&2
        exit 3
      fi
      UNCHECKED=0
      if [ "$OLD" = "$NEW" ]; then say "taken back: ${OLD:0:8} served, checked"; exit 0; fi
    fi
    [ "$OLD" != "$NEW" ] || refuse "$NEW is already the served release"
    #: 2. A REALLY SERVED, AND MARKED SO: the way back to it is never blocked
    check_env || refuse "the served release (${OLD:0:8}) does not read as served — nothing stopped; understand it first"
    mark_served || refuse "the served release (${OLD:0:8}) could not be marked — nothing stopped"
    #: 3. B PROVEN
    proof_holds "$NEW" || refuse "no proof for $NEW: $PROOF_WHY — nothing stopped, ${OLD:0:8} still served"
    #: 4. B BUILT, ITS PRECONDITIONS READABLE WHILE A SERVES
    build_release
    preconditions served || refuse "a precondition of $NEW does not hold — nothing stopped, ${OLD:0:8} still served"
    say "every precondition read: ${OLD:0:8} → ${NEW:0:8}, trading closed"
    #: THE RULE OF THE EXITS (dossier 80, §4; revue adverse, constat 1): past the first gesture of B, never 0 nor 1
    #: without a check passed on the release `current` names — 0 B checked, 1 A untouched or A checked again, else 3
    rc=0
    bash "$SELF" switch "$NEW" || rc=$?
    case "$rc" in
      0) say "replaced: ${OLD:0:8} → ${NEW:0:8}"; exit 0 ;;
      1) refuse "$NEW refused before any of its gestures — nothing stopped, ${OLD:0:8} still served" ;;
    esac
    UNCHECKED=1
    say "the switch to ${NEW:0:8} stopped past its first gesture (exit $rc) — ${OLD:0:8} put back (trading closed)"
    if bash "$SELF" switch "$OLD" back; then UNCHECKED=0; refuse "$NEW refused; ${OLD:0:8} served again"; fi
    echo "mainnet: ERROR — $NEW refused and ${OLD:0:8} did not come back: Mainnet is NO LONGER SERVED" >&2
    exit 3
    ;;
  switch)
    #: REPLACE'S OWN STEP, RUN AS ITS CHILD (dossier 80, §4): the release served replaced IN PLACE by <sha>, proven and
    #: built — nothing that is the same for both (the site, the user, the folders, the landing) ever removed. Exits:
    #: 0 switched, checked · 1 refused before any gesture, nothing changed · any other: stopped past its first gesture,
    #: `current` and the units maybe of either release — `replace` switches back to the release kept.
    #: FORWARD (`switch <sha>`), only from the release served and marked; BACK (`switch <sha> back`), only to the release
    #: kept (before.txt's sha=). Both stop the jobs of the release `current` names before anything else — a job that does
    #: not stop refuses forward, before any gesture of <sha> (1, its triggers started again), and ends back past its
    #: first gesture, its marker kept
    release_of "${2:-}"
    MODE=${3:-forward}
    case "$MODE" in forward|back) ;; *) refuse "\`switch <sha>\` or \`switch <sha> back\`" ;; esac
    applied || refuse "Mainnet is not applied: nothing to switch"
    [ ! -e "$METC/trading.env" ] || refuse "trading is open ($METC/trading.env present) — nothing stopped"
    KEPT=$(sed -n 's/^sha=//p' "$BEFORE")
    if [ "$MODE" = forward ]; then
      [ -z "$(switching_to)" ] || refuse "a switch to $(switching_to) is not finished: \`replace\` takes it back first — nothing stopped"
      [ "$(readlink "$SRV/current" 2>/dev/null || true)" = "$SRV/releases/$KEPT" ] \
        || refuse "\`current\` is not the release applied (${KEPT:0:8}) — nothing stopped"
      [ -f "$SERVED/$KEPT" ] || refuse "the release served (${KEPT:0:8}) is not marked « served here » — nothing stopped"
    else
      [ "$SHA" = "$KEPT" ] || refuse "back: only to the release kept (${KEPT:0:8}) — nothing stopped"
    fi
    proof_holds "$SHA" || refuse "no proof for $SHA: $PROOF_WHY — nothing stopped"
    if [ ! -x "$MPY" ] || [ ! -d "$REL/.mainnet-units" ]; then refuse "release $REL not built — nothing stopped"; fi
    landing_lock
    #: 1. ITS SITE VALIDATED ON A STAGED COPY, NEVER IN PLACE (constat 5): refused, the site in place stays its own
    PRE_REFUSED=0
    stage_and_validate
    [ "$PRE_REFUSED" = 0 ] || refuse "the site of ${SHA:0:8} does not validate (staged) — nothing stopped, the site in place kept"
    pin_keys_once
    #: FROM HERE, ANY EXIT BUT THE TWO BELOW (refused with everything put back, switched and checked) IS NEITHER 0 NOR 1
    TOUCHED=1
    #: ITS COLLECTORS STARTED AGAIN THEN, best effort, the exit unchanged (collectors_again)
    trap 'rc=$?; if [ "$TOUCHED" = 1 ] && [ "$rc" != 0 ]; then echo "mainnet: ERROR — the switch to ${SHA:0:8} stopped past its first gesture (exit $rc)" >&2; collectors_again || true; exit 4; fi' EXIT
    #: 3 (first). BEFORE.TXT SAYS THE SWITCH BEFORE ANY GESTURE: interrupted, `check` never reads it served
    before_set switching "$SHA"
    #: 2. THE TRIGGERS STOPPED, THEN EVERY JOB STOPPED (constat 4): a job running (a facts pass, from :50 to about :43
    #: the next hour on the machine, 2026-11-30; a capture of 71 s every 5 min; a paper run each minute) runs the code
    #: `current` names — stopped as `rollback` always stopped them (systemd's stop, bounded by its TimeoutStopSec, then
    #: SIGKILL), never a refusal for running: no process of it runs once `current` names <sha>
    stopped=""
    for f in "$UNITS_DIR"/openinterests-mainnet-*.timer "$UNITS_DIR"/openinterests-mainnet-*.path; do
      [ -f "$f" ] || continue
      name=$(basename "$f")
      if [ "$("$SYSTEMCTL" is-active "$name" || true)" = active ]; then stopped="$stopped $name"; fi
      "$SYSTEMCTL" stop "$name"
    done
    busy=$(running_jobs)
    if [ -n "$busy" ]; then
      say "jobs running, stopped: $(echo $busy)"
      for name in $(echo "$busy" | awk '{print $1}'); do "$SYSTEMCTL" stop "$name" || true; done
      busy=$(running_jobs)
    fi
    if [ -n "$busy" ] && [ "$MODE" = forward ]; then
      for name in $stopped; do "$SYSTEMCTL" start "$name"; done
      collectors_again
      before_set switching
      TOUCHED=0
      refuse "a job of the served release did not stop: $(echo $busy) — its triggers and collectors started again, nothing of ${SHA:0:8} done"
    fi
    if [ -n "$busy" ]; then echo "mainnet: a job of the release abandoned did not stop: $(echo $busy)" >&2; exit 4; fi
    #: ITS SITE, WHAT CADDY RUNS BEFORE THE THREE STOP (dossier 80, §11): the proxy that holds a request through a
    #: restart (`lb_try_duration`) must be loaded before the restart it covers — the release left may not carry it
    put_file "$REL/deploy/mainnet/mainnet.caddy" "$CADDY_ETC/oi/mainnet.caddy"
    "$SYSTEMCTL" reload caddy
    #: 4. THE THREE PERMANENT SERVICES STOPPED: no process of the release served runs when `current` names <sha>, none
    #: starts on the other's definitions (constats 2 and 4) — then the gestures `apply` makes, the same function
    for u in "${PERMANENT[@]}"; do "$SYSTEMCTL" stop "$(unit "$u").service"; done
    for u in "${PERMANENT[@]}"; do
      case "$("$SYSTEMCTL" is-active "$(unit "$u").service" || true)" in
        inactive|failed) ;;
        *) echo "mainnet: $(unit "$u").service did not stop" >&2; exit 4 ;;
      esac
    done
    install_release
    #: 5. UP, STAYING UP, THEN CHECKED — the units installed compared to the release's
    wait_steady || exit 4
    check_env || { echo "mainnet: ${SHA:0:8} installed, but a check fails above" >&2; exit 4; }
    #: 6. SERVED: before.txt names it, the switch over — only now
    before_served "$SHA"
    TOUCHED=0
    prune_landings || true
    #: FORWARD ONLY: back, the release kept is served again and nothing is removed (the next switch forward prunes)
    if [ "$MODE" = forward ]; then prune_releases "$KEPT" || true; fi
    say "switched: ${SHA:0:8} served, checked"
    ;;
  landing)
    #: THE LANDING ONLY, FROM A COMMIT OF THE TESTNET CLONE: its web/landing/, nothing else read or changed
    [[ "${2:-}" =~ ^[0-9a-f]{40}$ ]] || refuse "a full commit SHA: \`$0 landing <sha>\`"
    applied || refuse "Mainnet is not applied: \`apply\` installs the release's landing"
    "$GIT" -C "$OI_HOME" cat-file -e "$2^{commit}" 2>/dev/null || refuse "$2 is not in $OI_HOME"
    landing_lock
    scratch=$(mktemp -d "${TMPDIR:-/tmp}/oi-landing.XXXXXX")
    "$GIT" -C "$OI_HOME" archive --format=tar -o "$scratch/landing.tar" "$2" web/landing
    tar -x -f "$scratch/landing.tar" -C "$scratch"
    install_landing "$scratch/web/landing" "$2"
    rm -rf "$scratch"
    #: READ SERVED BEFORE THE VERSION REPLACED IS LET GO; otherwise it is served again
    for u in / /beta/; do
      v=$(code_of "$HOME_SITE$u"); echo "  $HOME_SITE$u $v"
      if [ "$v" != 200 ]; then
        restore_landing
        refuse "$u answered $v: the previous landing (${PREVIOUS_LANDING:-none}) is served again"
      fi
    done
    prune_landings
    say "landing of $2 in place at $HOME_SITE"
    ;;
  site)
    #: THE CADDY SITE ONLY, OF A COMMIT PROVEN, FROM THE CLONE (dossier 80, §11; Vincent's objection on 4d093096): the
    #: swap restarts the three permanent services when it closes trading — under the site in place, which holds no
    #: request if the served release's has no `lb_try_duration`. The site of the release to come is put first, trading
    #: still open. Validated on a staged copy, put by a rename, Caddy reloaded; refused, the file served stays as it
    #: was and nothing else is touched (1)
    [[ "${2:-}" =~ ^[0-9a-f]{40}$ ]] || refuse "a full commit SHA: \`$0 site <sha>\`"
    applied || refuse "Mainnet is not applied: \`apply\` installs the release's site"
    IN_PLACE="$CADDY_ETC/oi/mainnet.caddy"
    [ -f "$IN_PLACE" ] && [ ! -L "$IN_PLACE" ] || refuse "$IN_PLACE is not a file: nothing replaced"
    proof_holds "$2" || refuse "no proof for $2: $PROOF_WHY — the site in place kept"
    "$GIT" -C "$OI_HOME" cat-file -e "$2^{commit}" 2>/dev/null || refuse "$2 is not in $OI_HOME"
    scratch=$(mktemp -d "${TMPDIR:-/tmp}/oi-site.XXXXXX")
    if ! { "$GIT" -C "$OI_HOME" archive --format=tar -o "$scratch/site.tar" "$2" deploy/mainnet/mainnet.caddy \
           && tar -x -f "$scratch/site.tar" -C "$scratch" && [ -f "$scratch/deploy/mainnet/mainnet.caddy" ]; }; then
      rm -rf "$scratch"
      refuse "the site of ${2:0:8} is unread in $OI_HOME — the site in place kept"
    fi
    REL=$scratch
    PRE_REFUSED=0
    stage_and_validate
    if [ "$PRE_REFUSED" != 0 ]; then
      rm -rf "$scratch"
      refuse "the site of ${2:0:8} does not validate (staged) — the site in place kept, nothing else touched"
    fi
    cp -p "$IN_PLACE" "$scratch/in-place.caddy" || { rm -rf "$scratch"; refuse "the site in place is unread — kept"; }
    if ! put_file "$scratch/deploy/mainnet/mainnet.caddy" "$IN_PLACE"; then
      rm -rf "$scratch"
      refuse "the site of ${2:0:8} was not put — the site in place kept"
    fi
    #: CADDY KEEPS THE CONFIGURATION IT RUNS WHEN A RELOAD FAILS: the file it loaded is put back
    if ! "$SYSTEMCTL" reload caddy; then
      put_file "$scratch/in-place.caddy" "$IN_PLACE" || echo "mainnet: the site in place before could not be put back" >&2
      rm -rf "$scratch"
      refuse "Caddy did not reload with the site of ${2:0:8} — the file it runs put back, nothing else touched"
    fi
    rm -rf "$scratch"
    say "site of ${2:0:8} in place, Caddy reloaded"
    ;;
  rollback)
    applied || refuse "no $BEFORE: Mainnet was not applied by this script"
    for u in "${STARTED[@]}" "${COLLECTORS[@]}" signer.service; do "$SYSTEMCTL" disable --quiet --now "$(unit "$u")" || true; done
    rendered="$SRV/releases/$(sed -n 's/^sha=//p' "$BEFORE")/.mainnet-units"
    #: EVERY TRIGGER THE RELEASE REMOVED CARRIES, WHATEVER `STARTED` SAYS (adversarial review of bcdd23cb: a release
    #: older than this script carries the Builder's scan path, enabled and active, which `STARTED` no longer names —
    #: left running, the check below refused every rollback after the permanent services were stopped)
    for f in "$rendered"/*.timer "$rendered"/*.path; do
      [ -f "$f" ] || continue
      "$SYSTEMCTL" disable --quiet --now "$(basename "$f")" || true
    done
    #: THE RUNS THE TRIGGERS ALREADY STARTED (a render, a scan, a facts pass of up to 54 min): stopping a timer or a path
    #: does not stop them (Codex review of 40bbec66) — each rendered service stopped, then every unit read stopped,
    #: before anything is removed
    #: A TEMPLATE (the alert's) IS NO UNIT TO STOP: its instances, if any run, are oneshots that end by themselves
    for f in "$rendered"/*.service; do
      case "$f" in *@.service) continue ;; esac
      "$SYSTEMCTL" stop "$(basename "$f")" || true
      #: A FAILED STATE DOES NOT OUTLIVE ITS UNIT (relecteur, second pass): `stop` keeps it, and a failed keys check
      #: would come back failed with the next release that installs it — and the heartbeat ping /fail meanwhile
      "$SYSTEMCTL" reset-failed "$(basename "$f")" 2>/dev/null || true
    done
    for f in "$rendered"/*.service "$rendered"/*.timer "$rendered"/*.path; do
      #: A KIND THE RELEASE CARRIES NONE OF (no .path since the Builder's scan left, framing 91): its pattern left
      #: unexpanded is no unit — `systemctl is-active '*.path'` would read every path unit of the machine
      [ -f "$f" ] || continue
      case "$f" in *@.service) continue ;; esac
      [ "$("$SYSTEMCTL" is-active "$(basename "$f")" || true)" != active ] \
        || refuse "$(basename "$f") did not stop — nothing removed; stop it, then rollback again"
    done
    for f in "$rendered"/*; do rm -f "$UNITS_DIR/$(basename "$f")"; done
    sed -n 's/^isolated=//p' "$BEFORE" | while read -r f; do rm -f "$UNITS_DIR/$f.d/zz-oi-not-mainnet.conf"; done
    rm -f "$CADDY_ETC/oi/mainnet.caddy"
    rm -rf "$LANDING" "$LANDINGS"
    "$SYSTEMCTL" reload caddy || refuse "mainnet.caddy removed but Caddy did not reload — \`systemctl restart caddy\`"
    "$SYSTEMCTL" daemon-reload
    for u in "${TESTNET_LONG[@]}"; do
      if [ "$("$SYSTEMCTL" is-active "$u.service" || true)" = active ]; then "$SYSTEMCTL" restart "$u.service"; fi
    done
    previous=$(sed -n 's/^current=//p' "$BEFORE")
    if [ -n "$previous" ]; then ln -sfn "$previous" "$SRV/current"; else rm -f "$SRV/current"; fi
    mv "$BEFORE" "$BEFORE.rolled-back-$(date -u +%Y%m%dT%H%M%SZ)"
    sleep "${OI_MAINNET_SETTLE_S:-75}"
    v=$(code_of "$APP/markets/"); echo "  $APP/markets/ $v (000: no longer served)"
    [ "$v" = 000 ] || refuse "rolled back, but $APP still answers $v"
    say "rolled back: no Mainnet unit nor site; its data ($DATA), settings ($METC), user and releases kept"
    ;;
  keys)
    #: A DELIBERATE CHANGE OF THE SSH KEYS (a key retired, the second door's renewed), PINNED ONCE UNDERSTOOD: the
    #: release's own script, then the check run again — its failure cleared only by a check that passes
    applied || refuse "Mainnet is not applied: \`apply\` pins the SSH keys"
    #: THE SERVED RELEASE WITHOUT THE CHECK (041e683f): pinned by this script's own tree, so that the release bringing
    #: the check does not fail on a pin older than a deliberate change (relecteur, second pass); nothing to run here
    if ! carried ssh-keys.service; then
      "$PYTHON3" "$(dirname "$SELF")/../scripts/machine/ssh_keys.py" pin "$SSH_PIN" \
        || refuse "a file watched is unread; pin kept"
      say "SSH keys pinned again; the served release runs no check — the next release that carries it reads this pin"
      exit 0
    fi
    "$PYTHON3" "$SRV/current/scripts/machine/ssh_keys.py" pin "$SSH_PIN" || refuse "a file watched is unread; pin kept"
    "$SYSTEMCTL" reset-failed "$(unit ssh-keys.service)" || true
    "$SYSTEMCTL" start "$(unit ssh-keys.service)" || refuse "pinned, but the check still fails: journalctl -u $(unit ssh-keys.service)"
    say "SSH keys pinned again; the check passes"
    ;;
  *)
    echo "usage: mainnet-env.sh prepare <sha>|apply <sha>|check|inspect|replace <sha>|switch <sha> [back]|landing <sha>|site <sha>|rollback|keys" >&2
    exit 2
    ;;
esac
