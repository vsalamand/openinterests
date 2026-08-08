#!/usr/bin/env bash
# Serve the dashboard from the VPS that already runs the bots, over HTTPS,
# behind a password. Vincent, 2026-08-08: "je veux accéder au Dashboard par
# une url… peux-tu faire tout en autonomie ?"
#
# THE HOSTNAME IS DERIVED HERE, NOT PASSED IN. `sslip.io` is a wildcard DNS
# that resolves `1-2-3-4.sslip.io` to 1.2.3.4 — no account, no registration,
# nothing created in anyone's name on a third-party service (DuckDNS wanted
# an OAuth signup, which is not mine to do). Let's Encrypt signs those
# names. Switching to a real domain later is one line in the Caddyfile.
# Deriving it on the box also means the runner never learns the IP: VPS_HOST
# is a secret and GitHub masks it, so a hostname built upstream could not be
# printed anyway.
#
# THE PASSWORD NEVER TOUCHES GIT OR A JOB LOG. It is generated here, stored
# in the VPS .env, and delivered on the private Telegram chat that already
# carries this reader's positions.
#
# Idempotent: safe to re-run. Every step checks before it acts.
set -euo pipefail

cd ~/openinterests

SUDO=""
if [ "$(id -u)" -ne 0 ]; then
  if sudo -n true 2>/dev/null; then SUDO="sudo -n"; else
    echo "FATAL: not root and passwordless sudo is unavailable — cannot install a web server."
    exit 1
  fi
fi

# OUTSIDE $HOME. Serving from ~/openinterests/public meant chmod 755 on the
# home directory, which opens traversal to every local account and exposes
# the 644 data/*.jsonl journals the password exists to protect.
PUBLIC="/var/www/openinterests"

IP="$(curl -fsS --max-time 10 https://api.ipify.org)"
[ -n "$IP" ] || { echo "FATAL: could not determine the public IP"; exit 1; }
HOSTNAME_WEB="${IP//./-}.sslip.io"
echo "host: (derived from the public IP, not printed)"

# --- 1. Caddy --------------------------------------------------------------
# Chosen over nginx+certbot deliberately: one binary, automatic HTTPS, basic
# auth built in, ~30 MB resident — and this box has 961 MB total.
if ! command -v caddy >/dev/null 2>&1; then
  echo "installing caddy…"
  $SUDO apt-get update -qq
  $SUDO apt-get install -y -qq debian-keyring debian-archive-keyring apt-transport-https curl gnupg
  curl -1sLf 'https://dl.cloudsmith.io/public/caddy/stable/gpg.key' \
    | $SUDO gpg --batch --yes --dearmor -o /usr/share/keyrings/caddy-stable-archive-keyring.gpg
  curl -1sLf 'https://dl.cloudsmith.io/public/caddy/stable/debian.deb.txt' \
    | $SUDO tee /etc/apt/sources.list.d/caddy-stable.list >/dev/null
  $SUDO apt-get update -qq
  $SUDO apt-get install -y -qq caddy
else
  echo "caddy already installed"
fi

# --- 2. Credentials --------------------------------------------------------
# Generated ONCE and kept. A re-run must not lock the reader out of a URL
# they have already bookmarked.
touch .env && chmod 600 .env
if ! grep -q '^OI_WEB_PASSWORD=' .env 2>/dev/null; then
  PW="$(head -c 18 /dev/urandom | base64 | tr -d '/+=' | head -c 20)"
  printf 'OI_WEB_PASSWORD=%s\n' "$PW" >> .env
  echo "password: generated (not printed here)"
  NEW_PW=1
else
  echo "password: already set, kept"
  NEW_PW=0
fi
# THE RUNNER MUST WRITE WHERE CADDY READS. Moving the docroot out of $HOME
# left `_write_dashboard` defaulting to a sibling of briefs/ — so the page
# would have been generated every run into a directory nothing serves, and
# the URL would have kept returning the placeholder for ever. A green
# install serving a stale page is the same failure class as a green install
# serving nothing; the two halves have to name the same directory, and only
# one of them can be the source of truth.
if ! grep -q '^OI_PUBLIC_DIR=' .env 2>/dev/null; then
  printf 'OI_PUBLIC_DIR=%s\n' "$PUBLIC" >> .env
  echo "OI_PUBLIC_DIR set to the served directory"
else
  sed -i "s|^OI_PUBLIC_DIR=.*|OI_PUBLIC_DIR=${PUBLIC}|" .env
  echo "OI_PUBLIC_DIR refreshed"
fi

PW="$(grep '^OI_WEB_PASSWORD=' .env | cut -d= -f2-)"
# STDIN, not argv: `--plaintext "$PW"` put the password in the process
# table for anyone with `ps`.
HASH="$(printf '%s' "$PW" | caddy hash-password 2>/dev/null \
        || caddy hash-password --plaintext "$PW")"
# Renamed in Caddy 2.8; the old spelling survives as a deprecated alias, and
# relying on an alias is how a green install starts failing a year from now.
# VALIDATED against the real binary rather than guessed from a version
# string: the config either parses or it does not, and that is the only
# question that matters.
write_caddyfile() {  # $1 = directive, $2 = destination
  cat > "$2" <<CADDY
${HOSTNAME_WEB} {
	root * ${PUBLIC}
	file_server
	$1 {
		vincent ${HASH}
	}
	encode gzip
	header {
		# The journal is private during calibration: never let a cache or a
		# crawler keep a copy of it.
		Cache-Control "no-store"
		X-Robots-Tag "noindex, nofollow"
	}
	log {
		output file /var/log/caddy/access.log {
			roll_size 5MiB
			roll_keep 2
		}
	}
}
CADDY
}

TMP="$(mktemp)"
AUTH="basic_auth"
write_caddyfile "$AUTH" "$TMP"
if ! caddy validate --config "$TMP" --adapter caddyfile >/dev/null 2>&1; then
  AUTH="basicauth"
  write_caddyfile "$AUTH" "$TMP"
  caddy validate --config "$TMP" --adapter caddyfile >/dev/null 2>&1 \
    || { echo "FATAL: neither basic_auth nor basicauth parses on this caddy"; exit 1; }
fi
echo "auth directive: $AUTH"

# --- 3. Config -------------------------------------------------------------
# Nothing imported, no site beyond this one: the box exposed only SSH until
# now, and every extra route is extra surface.
$SUDO install -m 644 "$TMP" /etc/caddy/Caddyfile
rm -f "$TMP"

$SUDO mkdir -p "$PUBLIC" /var/log/caddy
$SUDO chown -R "$(id -un)":"$(id -gn)" "$PUBLIC"
$SUDO chmod 755 /var/www "$PUBLIC"
$SUDO mkdir -p /var/log/caddy
$SUDO chown -R caddy:caddy /var/log/caddy 2>/dev/null || true


if [ ! -f "$PUBLIC/index.html" ]; then
  cat > "$PUBLIC/index.html" <<'HTML'
<!doctype html><meta charset="utf-8"><title>OpenInterests</title>
<body style="background:#131517;color:#e8e6e1;font:16px/1.5 system-ui;padding:2rem">
<p>Dashboard not generated yet — the next run writes it here.</p>
HTML
fi

$SUDO systemctl enable caddy >/dev/null 2>&1 || true
$SUDO systemctl restart caddy
sleep 4
$SUDO systemctl is-active caddy || { echo "FATAL: caddy did not start"; $SUDO journalctl -u caddy -n 30 --no-pager; exit 1; }

# --- 4. Tell the reader, BEFORE anything can exit early -------------------
# Delivered after the effect check, a first install whose certificate was
# slow exited first — and every re-run then took the "already set" branch
# and never sent them. The reader could not have learned the password at
# all. It is generated here, so it is announced here.
if [ -f .env ]; then set -a; . ./.env; set +a; fi
TOKEN="${OI_TG_TOKEN_AGENT:-${TELEGRAM_BOT_TOKEN:-}}"
CHAT="${OI_TG_CHAT_AGENT:-${TELEGRAM_CHAT_ID:-}}"
if [ -n "$TOKEN" ] && [ -n "$CHAT" ] && [ "$NEW_PW" = "1" ]; then
  MSG="<b>Dashboard en ligne</b>
https://${HOSTNAME_WEB}

Identifiant : vincent
Mot de passe : <code>${PW}</code>

À garder : ce message est le seul endroit où il apparaît."
  # Through the ENVIRONMENT, not argv: `--data-urlencode "text=${MSG}"`
  # carried the password in the process table, where any local `ps` reads
  # it. An environment is readable only by the same user and root.
  OI_TOK="$TOKEN" OI_CHAT="$CHAT" OI_MSG="$MSG" \
  python3 - <<'PY' && echo "credentials sent on Telegram"
import json, os, urllib.request
tok, chat, msg = os.environ["OI_TOK"], os.environ["OI_CHAT"], os.environ["OI_MSG"]
body = json.dumps({"chat_id": chat, "text": msg,
                   "parse_mode": "HTML"}).encode()
req = urllib.request.Request(
    f"https://api.telegram.org/bot{tok}/sendMessage", data=body,
    headers={"Content-Type": "application/json"})
urllib.request.urlopen(req, timeout=20).read()
PY
elif [ "$NEW_PW" = "0" ]; then
  echo "credentials unchanged — not re-sent"
else
  echo "WARNING: no Telegram token on this box; the password stays in .env only"
fi

# --- 5. Prove it from the outside -----------------------------------------
# A green install that serves nothing is the failure class the guardrails
# exist for: assert the EFFECT, not the absence of an error.
echo "=== effect check ==="
# WITH A WAIT. The first run asserted four seconds after the restart and got
# `000` — Let's Encrypt had not issued the certificate yet, and an effect
# check that fires before the effect can exist is worse than none: it says
# "broken" about something that is merely not ready. ACME normally settles
# in 10–30s; ninety is the honest ceiling.
probe_code() {  # $1 = a curl config on stdin (keeps credentials off argv)
  local c=""
  c="$(printf '%s\n' "$1" | curl -s -o /dev/null -w '%{http_code}' \
        --max-time 15 -K - "https://${HOSTNAME_WEB}/" 2>/dev/null)" || true
  # curl PRINTS `000` on a connection failure and exits non-zero. Appending
  # another `000` through `|| echo` made the value "000000", which is not
  # equal to "000" — so the retry loop broke on its first attempt and the
  # whole wait was dead code. It never fired because the certificate was
  # already issued by then; a fresh install would have failed.
  [ -n "$c" ] || c=000
  printf '%s' "$c"
}
CODE=000
for _ in 1 2 3 4 5 6 7 8 9; do
  CODE="$(probe_code "")"
  [ "$CODE" != "000" ] && break
  sleep 10
done
echo "unauthenticated GET -> HTTP ${CODE} (401 expected: the page is behind a password)"
OK="$(probe_code "user = \"vincent:${PW}\"")"
echo "authenticated GET   -> HTTP ${OK} (200 expected)"
if [ "$CODE" != "401" ] || [ "$OK" != "200" ]; then
  echo "EFFECT CHECK FAILED — the URL does not serve what it should."
  echo "--- dns ---"; getent hosts "${HOSTNAME_WEB}" || echo "(name does not resolve)"
  echo "--- caddy (last 25) ---"; $SUDO journalctl -u caddy -n 25 --no-pager 2>/dev/null || true
  exit 1
fi
echo "effect check PASSED"

# ONE MORE THING TO PROVE: that the page being served is the one the
# pipeline writes. A 200 on a placeholder is a 200.
if [ -f "$PUBLIC/index.html" ] && grep -q "OpenInterests" "$PUBLIC/index.html" \
   && ! grep -q "not generated yet" "$PUBLIC/index.html"; then
  echo "served page: written by the pipeline"
else
  echo "served page: still the placeholder — the next run fills it"
fi

echo "=== setup-web done ==="
