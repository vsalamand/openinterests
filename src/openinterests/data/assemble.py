from __future__ import annotations

from datetime import datetime, timezone

from openinterests.data.http import get_json, HttpError
from openinterests.data.adapters import mmt
from openinterests.data.compute.structure import build_structure
from openinterests.data.compute.flow import build_perps, build_spot
from openinterests.data.levels import build_levels, build_derived, build_referentiels

SYMBOL = "btc/usd"
_DAY = 86400


def _iso(now_ts: int) -> str:
    return datetime.fromtimestamp(now_ts, tz=timezone.utc).strftime("%Y-%m-%dT%H:%MZ")


def assemble_state(symbol: str = SYMBOL, *, now_ts: int, getter=get_json) -> dict:
    gaps: list = []
    state: dict = {"ts": _iso(now_ts)}

    # --- fetch windows (each guarded; a failure records a gap) ---
    def safe(label, fn):
        try:
            return fn()
        except HttpError as e:
            gaps.append(f"{label}: {e}")
            return None

    c1d = safe("candles_1d", lambda: mmt.fetch_candles(symbol, "1d", now_ts - 210 * _DAY, now_ts, getter=getter))
    c4h = safe("candles_4h", lambda: mmt.fetch_candles(symbol, "4h", now_ts - 3 * _DAY, now_ts, getter=getter))
    c1h = safe("candles_1h", lambda: mmt.fetch_candles(symbol, "1h", now_ts - 7 * _DAY, now_ts, getter=getter))
    oi = safe("oi", lambda: mmt.fetch_oi(symbol, "1d", now_ts - 8 * _DAY, now_ts, getter=getter))
    stats = safe("stats", lambda: mmt.fetch_stats(symbol, "8h", now_ts - 2 * _DAY, now_ts, getter=getter))

    spot = float(c4h[-1]["c"]) if c4h else (float(c1h[-1]["c"]) if c1h else None)

    # --- structure (needs candles) ---
    if c1d and c4h and c1h and spot is not None:
        state["structure"] = build_structure(spot, c1d, c4h, c1h)
    else:
        gaps.append("structure: insufficient candle data")

    # --- perps (needs 4h + oi + stats) ---
    if c4h and oi and stats and spot is not None:
        state["perps"] = build_perps(c4h, oi, stats, spot)
    else:
        gaps.append("perps: missing oi/stats/candles")

    # --- spot (needs 1h; coinbase candles give the premium, gap-tolerant) ---
    if c1h and spot is not None:
        c24 = [c for c in c1h if c["t"] >= now_ts - _DAY]
        cb = safe(
            "candles_coinbase",
            lambda: mmt.fetch_candles(symbol, "1h", now_ts - _DAY, now_ts, exchange="coinbase", getter=getter),
        )
        state["spot"] = build_spot(c24 or c1h[-24:], spot, coinbase_candles_24h=cb)

    # --- rules (need structure) ---
    if "structure" in state:
        lv = build_levels(state["structure"])
        state["levels"] = lv
        state["derived"] = build_derived(state["structure"], lv)
        state["referentiels"] = build_referentiels(state.get("perps", {}), state.get("spot", {}))

    if gaps:
        state["_gaps"] = gaps
    return state
