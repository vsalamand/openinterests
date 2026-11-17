#!/usr/bin/env bash
# THE WALLET LIBRARY, BUILT ONCE (plan A5 §3.3, variant (a)): the pinned packages of package-lock.json, installed without
# their scripts, bundled by the pinned esbuild into momentum_breakout/vendor/wagmi.js — committed, its SHA-256 written
# in vendor/README.md and checked by the fast suite (tests/test_wallet_window.py). Never run at a deployment nor on the
# VPS: the file served is the file committed.
#   scripts/wallet/build.sh            then commit vendor/wagmi.js and its new SHA-256
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
OUT="$HERE/../../src/openinterests/research/momentum_breakout/vendor/wagmi.js"
cd "$HERE"
npm ci --ignore-scripts --no-audit --no-fund
./node_modules/.bin/esbuild entry.js --bundle --minify --format=iife --target=es2020 --legal-comments=none \
  --log-level=warning --outfile="$OUT"
shasum -a 256 "$OUT"
