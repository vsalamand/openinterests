#!/usr/bin/env bash
# Provision the ephemeral dev machine (Ubuntu 24.04, run as root). Idempotent.
#
# Installs what the suite and the mutation campaign need, exactly as CI:
# uv + Python 3.12, a real Chromium resolvable through OI_CHROMIUM (a render
# skip is a failure), and Claude Code. Reads no secret, writes no secret.
#
# The mutation campaign runs as the unprivileged user `oi` (`oi-dev.sh
# campagne <nom> --oi`): `orders/mainnet_go.py` refuses a release under a
# folder its service can write, and as root every folder is writable — the
# order path's baseline was red on 26 tests (dev box, ad5f2dfc, 2026-11-24).
# So the interpreters and the browsers live where `oi` can read them.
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
# slower than on tmpfs. TMPDIR is unchanged. Sized on the machine's memory, not
# a fixed 20 G: at 24 workers the baselines held 12.6 G there (2026-11-24),
# and a 32 G machine keeps about the 20 G it had.
mountpoint -q /tmp || mount -t tmpfs -o size=60%,mode=1777 tmpfs /tmp

for host in api.hyperliquid.xyz api.hyperliquid-testnet.xyz app.hyperliquid.xyz; do
  grep -q " $host\$" /etc/hosts || echo "127.0.0.9 $host" >> /etc/hosts
done

command -v uv >/dev/null \
  || curl -LsSf https://astral.sh/uv/install.sh | env UV_INSTALL_DIR=/usr/local/bin sh
# Python where `oi` can run it (uv's default is under /root, which `oi` cannot traverse)
export UV_PYTHON_INSTALL_DIR=/opt/uv-python
uv python install 3.12
chmod -R a+rX /opt/uv-python

# The browsers where `oi` can run them; root's former path kept as a link, since
# the load bench replays `deploy/` units that name it.
PLAYWRIGHT=1.62.0         # the browsers below are this version's; the campaign's interpreter uses the same
export PLAYWRIGHT_BROWSERS_PATH=/opt/ms-playwright
mkdir -p /root/.cache
[ -L /root/.cache/ms-playwright ] || { rm -rf /root/.cache/ms-playwright; ln -s /opt/ms-playwright /root/.cache/ms-playwright; }
grep -q '^PLAYWRIGHT_BROWSERS_PATH=' /etc/environment \
  || echo "PLAYWRIGHT_BROWSERS_PATH=$PLAYWRIGHT_BROWSERS_PATH" >> /etc/environment

# The campaign's user, and its interpreter at a STABLE path: the resume key
# holds sys.executable, and `uv run --with` gives a new path on every launch,
# so an interrupted campaign could never resume. No exchange SDK in it, as
# required; Playwright and Pillow in it, as in CI's browser lane: a render test
# skipped for want of a browser let a mutation of the chart's JavaScript survive
# though its render test kills it (dev box, ad5f2dfc, 2026-11-24).
id oi >/dev/null 2>&1 || useradd -m -s /bin/bash oi
[ -x /home/oi/venv-campagne/bin/python ] || uv venv -q --python 3.12 /home/oi/venv-campagne
uv pip install -q --link-mode copy --python /home/oi/venv-campagne/bin/python \
  pytest pyyaml "playwright==$PLAYWRIGHT" pillow
chown -R oi:oi /home/oi

# The simulated load's interpreter (`scripts/load/charge.py`): the pinned exchange SDK and the signing libraries it
# needs, beside the test runner its scenes import — never the campaign's (2026-11-22: made by hand, then lost).
[ -x /root/venv-charge/bin/python ] || uv venv -q --python 3.12 /root/venv-charge
uv pip install -q --python /root/venv-charge/bin/python -r /root/openinterests/deploy/probe-requirements.txt \
  pytest pyyaml anthropic 'pydantic>=2'

# Ubuntu's `chromium` is a snap shim; Playwright's build, with its system
# libraries, is a real binary.
uv tool run --python 3.12 --from "playwright==$PLAYWRIGHT" \
  playwright install --with-deps chromium >/dev/null
chmod -R a+rX /opt/ms-playwright
chrome=$(ls -d /opt/ms-playwright/chromium-*/chrome-linux*/chrome | tail -1)
ln -sf "$chrome" /usr/local/bin/chromium
grep -q '^OI_CHROMIUM=' /etc/environment \
  || echo 'OI_CHROMIUM=/usr/local/bin/chromium' >> /etc/environment

# Claude Code, native installer. Login stays interactive: `claude` then /login.
command -v claude >/dev/null || curl -fsSL https://claude.ai/install.sh | bash
ln -sf /root/.local/bin/claude /usr/local/bin/claude

echo "provisioned: $(uv --version) | $(uv run --no-project --python 3.12 python -V)" \
     "| $(/usr/local/bin/chromium --version) | claude $(claude --version)"
