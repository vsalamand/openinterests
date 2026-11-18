#!/usr/bin/env bash
# THE SIGNER, BUILT ONCE (trading plan, lot L1; as scripts/wallet/build.sh): the pinned packages of package-lock.json,
# installed without their scripts, bundled by the pinned esbuild into orders/signer/signer.js — committed, its SHA-256
# checked by the fast suite (tests/test_orders_relay.py). Never run at a deployment nor on the VPS: the file served is
# the file committed. Every package version was published at least fourteen days before it was pinned (2026-11-17).
#   scripts/signer/build.sh            then commit signer.js and its new SHA-256
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
OUT="$HERE/../../src/openinterests/orders/signer/signer.js"
cd "$HERE"
npm ci --ignore-scripts --no-audit --no-fund
./node_modules/.bin/esbuild signer.src.js --bundle --minify --format=iife --target=es2020 --legal-comments=none \
  --log-level=warning --outfile="$OUT"
shasum -a 256 "$OUT"
