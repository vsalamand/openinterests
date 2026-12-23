"""ONE NETWORK PER DEPLOYMENT, DECLARED BY ITS UNITS (Mainnet readiness plan, M1; ratified by Vincent 2026-10-19).

Every unit that runs the trading code reads `OI_NETWORK`, and the code has no default (`network.current`): each such
unit declares it, and all declare the same network — a deployment never mixes Testnet and Mainnet.
"""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
#: the units running the momentum, strategies, approval and dashboard code, and spotting (epic-spotting-notifications, S1);
#: Hyperliquid's own taker flow (epic-pre-order-review, S7, design 2.8.0, AD-117); the OI levels' collector and pull
#: (study 102-oi-levels, slice 1); the scan behind the Home's « Trending » (framing 109-spotting)
UNITS = ("approval", "paper", "admin", "momentum-capture", "momentum-charts", "momentum-follow", "momentum-trader",
         "momentum-watch", "recommendations-notify", "strategies-engine", "strategies-scan", "strategy-editor",
         "markets-facts", "signer", "markets-ws", "hypotheses", "hypotheses-admin", "spotting", "spotting-counters",
         "night", "hl-flow", "positions", "oi-levels-pull", "spotting-scan", "stop-watch")
#: a unit that reads the approval's environment for its Telegram token only, and runs no trading code
NOT_TRADING = ("alert@", "outside-watch", "disk-watch")


def test_every_trading_unit_declares_one_and_the_same_network():
    declared = {}
    for u in UNITS:
        text = (ROOT / "deploy" / f"openinterests-{u}.service").read_text()
        got = re.findall(r"^Environment=OI_NETWORK=(\S+)$", text, re.M)
        assert len(got) == 1, (u, got)
        declared[u] = got[0]
    assert set(declared.values()) <= {"testnet", "mainnet"} and len(set(declared.values())) == 1, declared


def test_every_unit_reading_the_momentum_data_is_listed():
    for f in sorted((ROOT / "deploy").glob("openinterests-*.service")):
        text = f.read_text()
        if "OI_MOMENTUM_DIR" in text or "approval.env" in text:
            assert f.stem.removeprefix("openinterests-") in UNITS + NOT_TRADING, f.name
