#!/usr/bin/env bash
# Provision the ephemeral dev machine (Ubuntu 24.04, run as root). Idempotent.
#
# Installs what the suite and the mutation campaign need, exactly as CI:
# uv + Python 3.12, a real Chromium resolvable through OI_CHROMIUM (a render
# skip is a failure), and Claude Code. Reads no secret, writes no secret.
#
# The machine never talks to an exchange: Hyperliquid's hosts resolve to a
# dead address, so a test that would reach the network fails loudly instead
# of contacting the exchange.
set -euo pipefail
export DEBIAN_FRONTEND=noninteractive

apt-get update -qq
apt-get install -y -qq git curl ca-certificates build-essential jq tmux >/dev/null

# /tmp in RAM. The suites fsync their journals and the campaign builds its
# mutant trees under /tmp: on the 5K-IOPS network volume the campaign was
# IO-bound (33 % full IO pressure, workers in D state) and ran twelve times
# slower than on tmpfs. TMPDIR is unchanged.
mountpoint -q /tmp || mount -t tmpfs -o size=20G,mode=1777 tmpfs /tmp

for host in api.hyperliquid.xyz api.hyperliquid-testnet.xyz app.hyperliquid.xyz; do
  grep -q " $host\$" /etc/hosts || echo "127.0.0.9 $host" >> /etc/hosts
done

command -v uv >/dev/null \
  || curl -LsSf https://astral.sh/uv/install.sh | env UV_INSTALL_DIR=/usr/local/bin sh
uv python install 3.12

# The campaign's interpreter at a STABLE path: its resume key holds
# sys.executable, and `uv run --with` gives a new path on every launch, so an
# interrupted campaign could never resume. No exchange SDK in it, as required.
[ -x /root/venv-campagne/bin/python ] || uv venv -q --python 3.12 /root/venv-campagne
uv pip install -q --python /root/venv-campagne/bin/python pytest pyyaml

# The simulated load's interpreter (`scripts/load/charge.py`): the pinned exchange SDK and the signing libraries it
# needs, beside the test runner its scenes import — never the campaign's (2026-11-22: made by hand, then lost).
[ -x /root/venv-charge/bin/python ] || uv venv -q --python 3.12 /root/venv-charge
uv pip install -q --python /root/venv-charge/bin/python -r /root/openinterests/deploy/probe-requirements.txt \
  pytest pyyaml anthropic 'pydantic>=2'

# Ubuntu's `chromium` is a snap shim; Playwright's build, with its system
# libraries, is a real binary. The version is the one CI pins.
uv tool run --python 3.12 --from playwright==1.62.0 \
  playwright install --with-deps chromium >/dev/null
chrome=$(ls -d /root/.cache/ms-playwright/chromium-*/chrome-linux*/chrome | tail -1)
ln -sf "$chrome" /usr/local/bin/chromium
grep -q '^OI_CHROMIUM=' /etc/environment \
  || echo 'OI_CHROMIUM=/usr/local/bin/chromium' >> /etc/environment

# Claude Code, native installer. Login stays interactive: `claude` then /login.
command -v claude >/dev/null || curl -fsSL https://claude.ai/install.sh | bash
ln -sf /root/.local/bin/claude /usr/local/bin/claude

echo "provisioned: $(uv --version) | $(uv run --no-project --python 3.12 python -V)" \
     "| $(/usr/local/bin/chromium --version) | claude $(claude --version)"
