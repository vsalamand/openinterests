"""THE STARTING STRATEGIES (Trade Ideas mandate §2, ratified by Vincent 2026-11-12): three simple strategies, one per
family of Data — Flows, Positioning, Activity —, active at installation, NOT EVALUATED: their economic interest is not
established. Each reads in four lines, in the words of Markets' columns and Data:

- Spot bid · Breakout (Long 4H): Context Spot bid · 24h; Setup Price % · 24h > 0; Trigger a 4H close above the
  20-candle high;
- Short build-up · Breakdown (Short 4H): Context Short build-up · 24h; Setup Price % · 7d < 0; Trigger a 4H close
  below the 20-candle low;
- Volume spike · Breakout (Long Daily): Context Volume spike · 24h; Setup Price % · 7d > 0; Trigger a Daily close above
  the 20-candle high.

Their plan: an entry up to 1 % beyond the trigger's close, the stop beyond the trigger candle, a Target at 2 R, valid
6 candles of its unit; their markets, Hyperliquid's perps with at least $5M of 24h volume; their size, the Profile's.
Origin of the numbers: 20 candles, 2 R, 6 candles and 1 % are the Builder's named values or defaults; ≥ 2 for Volume ×
and $5M are chosen for legibility, without a source. Nothing here reads a file or the network."""
from __future__ import annotations

from . import document as doc

FLOOR_24H = "5000000"


def _reading(name: str, window: str = "24h") -> dict:
    return {"element": "m.reading", "params": {"reading": name, "window": window}, "comparison": "holds", "values": [],
            "role": "context"}


def _price(window: str, cmp: str) -> dict:
    return {"element": "m.data", "params": {"metric": "price_change", "window": window}, "comparison": cmp,
            "values": ["0"], "role": "precondition"}


def _trigger(direction: str, window: str) -> dict:
    long = direction == "long"
    return {"element": "m.breakout_high" if long else "m.breakdown_low", "params": {"n": "20", "window": window},
            "comparison": "closes_above" if long else "closes_below", "values": [], "role": "setup"}


def _rules(direction: str, unit: str, criteria: list) -> dict:
    return {"selection": {"universe": {"markets": "all", "notional_24h_floor": FLOOR_24H}, "criteria": criteria},
            "result": {"kind": "plan:composed", "template": {},
                       "composition": {"form": "simple", "direction": direction,
                                       "configuration": {"kind": "signal", "timeframe": unit},
                                       "entry": {"kind": "confirmation", "max_over": "0.01"},
                                       "stop": {"kind": "signal_extreme"}, "target": {"kind": "r_multiple", "r": "2"},
                                       "validity": {"kind": "candles", "n": "6"}}},
            "clock": doc.LAST_CLOSED}


#: (id, name, rules) — the name is the thesis: the reading, then the trigger (§2)
STARTING = (
    ("spot-bid-breakout", "Spot bid · Breakout",
     _rules("long", "4h", [_reading("Spot bid"), _price("24h", "above"), _trigger("long", "4h")])),
    ("short-build-up-breakdown", "Short build-up · Breakdown",
     _rules("short", "4h", [_reading("Short build-up"), _price("7d", "below"), _trigger("short", "4h")])),
    ("volume-spike-breakout", "Volume spike · Breakout",
     _rules("long", "Daily", [_reading("Volume spike"), _price("7d", "above"), _trigger("long", "1D")])),
)


#: INSTALLED ONCE (as the store's seed, activation mandate §2.1b): a starting strategy the user changed, renamed,
#: archived or removed is never written back
INSTALLED = ".starting-installed"


def install(root, *, now: str) -> list:
    """The starting strategies written once — each created and saved as its version 1, unless its id is taken —; the
    ids written. Switching them on is the register's (`activations`), never this function's."""
    from pathlib import Path
    from . import store
    mark = Path(root) / store.ROOT_NAME / INSTALLED
    if mark.exists():
        return []
    out = []
    for ident, name, rules in STARTING:
        if (Path(root) / store.ROOT_NAME / ident / "strategy.json").exists():
            continue                                    # its id already taken: never overwritten
        store.create(root, ident=ident, name=name, rules=rules, now=now)   # any other refusal is said, never skipped
        store.save(root, ident, now=now)
        out.append(ident)
    mark.parent.mkdir(parents=True, exist_ok=True)
    mark.write_text("the starting strategies' installation; never installed again\n")
    return out
