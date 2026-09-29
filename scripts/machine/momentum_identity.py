#!/usr/bin/env python3
"""REGENERATE THE IDENTITY MAP of Momentum Breakout Swing.

    python scripts/machine/momentum_identity.py      # rewrites identity.json

Reads CoinGecko's public Hyperliquid listing and Hyperliquid's list of
perpetuals, and writes `src/openinterests/research/momentum_breakout/
identity.json`: each listed perpetual's CoinGecko asset id, as the source
gives it, the perpetuals it does not establish, and the manual entries,
which it keeps untouched (only Vincent adds one). The diff is reviewed in
the pull request that versions it. No key.
"""
from __future__ import annotations

import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from openinterests.research.momentum_breakout import market_cap as mc  # noqa: E402
from openinterests.research.paper.market import post_json  # noqa: E402

PATH = Path(__file__).resolve().parents[2] / "src" / "openinterests" / "research" \
    / "momentum_breakout" / "identity.json"


def main() -> int:
    meta = post_json({"type": "meta"})
    coins = [u["name"] for u in meta["universe"] if not u.get("isDelisted")]
    found = mc.identity_from_listing(mc.read_listing(), coins)
    manual = json.loads(PATH.read_text()).get("manual", {}) if PATH.exists() else {}
    doc = {
        "source": mc.LISTING_URL,
        "rule": "the coin_id CoinGecko gives the ticker whose trade_url is "
                "https://app.hyperliquid.xyz/trade/<COIN>; manual entries by Vincent only",
        "read_at": datetime.fromtimestamp(time.time(), timezone.utc).isoformat(timespec="seconds"),
        "map": dict(sorted(found["map"].items())),
        "not_established": [c for c in found["not_established"] if c not in manual],
        "manual": manual,
    }
    PATH.write_text(json.dumps(doc, indent=1, ensure_ascii=False) + "\n")
    print(f"identity: {len(doc['map'])} from the source, {len(manual)} manual, "
          f"{len(doc['not_established'])} not established: {doc['not_established']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
