#!/usr/bin/env bash
# PUTS THE EXISTING TESTNET AGENT KEY AND ACCOUNT INTO THE VPS'S /run — for one
# campaign, or to resume after a reboot of the VPS (Vincent, 2026-10-02). It
# creates no secret: it carries the Testnet key and account already used by
# the Testnet campaigns (HL_AGENT_KEY_TESTNET, HL_ACCOUNT_ADDRESS_TESTNET in
# the operator's local .env) to /run/openinterests-momentum/testnet.env (600,
# root, in memory, gone at a reboot), under the names the transport reads.
#
# NO VALUE IS EVER PRINTED: the values travel through a pipe into ssh; the
# VPS answers only the number of lines written and the file's mode. Run from
# the repository, on the operator's machine, at the GO or at a resume:
#
#     bash scripts/machine/momentum_testnet_key.sh
set -euo pipefail
ENV_FILE="${OI_LOCAL_ENV:-$(git rev-parse --show-toplevel)/.env}"
VPS="${OI_VPS:-root@64.31.63.249}"
python3 - "$ENV_FILE" <<'PY' | ssh -o BatchMode=yes "$VPS" '
umask 077
install -d -m 700 /run/openinterests-momentum
cat > /run/openinterests-momentum/testnet.env.tmp
if [ "$(grep -c "=" /run/openinterests-momentum/testnet.env.tmp)" = 2 ]; then
  mv /run/openinterests-momentum/testnet.env.tmp /run/openinterests-momentum/testnet.env
  echo "written: 2 lines, mode $(stat -c %a /run/openinterests-momentum/testnet.env)"
else
  rm -f /run/openinterests-momentum/testnet.env.tmp
  echo "refused: the source did not give both values — nothing written" >&2
  exit 1
fi'
import sys
WANTED = {"HL_AGENT_KEY_TESTNET": "HL_AGENT_KEY",
          "HL_ACCOUNT_ADDRESS_TESTNET": "HL_ACCOUNT_ADDRESS"}
found = {}
for line in open(sys.argv[1], encoding="utf-8"):
    name, sep, value = line.strip().partition("=")
    name = name.removeprefix("export ").strip()
    if sep and name in WANTED:
        found[WANTED[name]] = value.strip().strip("\"'")
missing = sorted(set(WANTED.values()) - {k for k, v in found.items() if v})
if missing:
    sys.exit(f"the local .env lacks a Testnet value for {missing} (names only)")
for name, value in sorted(found.items()):
    print(f"{name}={value}")
PY
