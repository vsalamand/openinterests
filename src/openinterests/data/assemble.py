from __future__ import annotations

import json
import time
from datetime import datetime, timezone
from pathlib import Path

from openinterests.data.http import get_json, post_json, HttpError
from openinterests.data.adapters import binance, coinbase, hyperliquid, deribit, yahoo, forexfactory, defillama
from openinterests.data.adapters import etf as etf_adapter
from openinterests.data.compute.etf import build_etf
from openinterests.data.compute.structure import build_structure
from openinterests.data.compute.swings import recent_swings
from openinterests.data.compute.avwap import avwap_from
from openinterests.data.compute.flow import (build_perps, build_spot, cvd_series,
                                             funding_pctile, oi_pctile)
from openinterests.data.compute.options import build_options
from openinterests.data.compute.context import build_macro, build_stablecoins
from openinterests.data.compute.positioning import build_positioning
from openinterests.data.compute.liquidations import build_liquidations, build_hl_liquidations
from openinterests.data.compute.orderflow import build_orderflow
from openinterests.data.compute.orderbook import build_orderbook_walls
from openinterests.data.levels import build_levels, build_derived, build_referentiels

_DAY = 86400
_REPO = Path(__file__).resolve().parents[3]
_ETF_MANUAL = _REPO / "data" / "etf_manual.json"


def _iso(now_ts: int) -> str:
    return datetime.fromtimestamp(now_ts, tz=timezone.utc).strftime("%Y-%m-%dT%H:%MZ")


def _read_etf_manual():
    """Return the operator's git-ignored ETF override dict, or None if absent."""
    if not _ETF_MANUAL.exists():
        return None
    return json.loads(_ETF_MANUAL.read_text(encoding="utf-8"))


def assemble_state(*, now_ts: int, getter=get_json, poster=post_json, sleeper=None,
                   trigger_profile="tactical", asset: str = "BTC") -> dict:
    _sleep = sleeper if sleeper is not None else time.sleep
    # One pipeline, N assets (2026-07-30): every adapter is symbol-
    # parametrized; only the ETF-flow block is BTC-only (farside table).
    sym = f"{asset}USDT"
    gaps: list = []
    state: dict = {"ts": _iso(now_ts), "asset": asset}

    def safe(label, fn):
        try:
            return fn()
        except (HttpError, ValueError, KeyError, IndexError, TypeError, StopIteration, AttributeError) as e:
            gaps.append(f"{label}: {type(e).__name__}: {e}")
            return None

    c1d = safe("candles_1d", lambda: binance.fetch_candles("1d", now_ts - 210 * _DAY, now_ts, symbol=sym, getter=getter))
    c4h = safe("candles_4h", lambda: binance.fetch_candles("4h", now_ts - 47 * _DAY, now_ts, symbol=sym, getter=getter))
    c1h = safe("candles_1h", lambda: binance.fetch_candles("1h", now_ts - 31 * _DAY, now_ts, symbol=sym, getter=getter))
    c1w = safe("candles_1w", lambda: binance.fetch_candles("1w", now_ts - 3 * 7 * _DAY, now_ts, symbol=sym, getter=getter))
    c1M = safe("candles_1M", lambda: binance.fetch_candles("1M", now_ts - 3 * 31 * _DAY, now_ts, symbol=sym, getter=getter))
    c1h_spot = safe("candles_spot_1h",
                    lambda: binance.fetch_candles("1h", now_ts - _DAY, now_ts, symbol=sym, market="spot", getter=getter))
    oi = safe("oi", lambda: binance.fetch_oi("1d", now_ts - 8 * _DAY, now_ts, symbol=sym, getter=getter))
    funding = safe("funding", lambda: binance.fetch_funding(now_ts - 3 * _DAY, now_ts, symbol=sym, getter=getter))
    # Baseline windows fetched SEPARATELY (reader panel 2026-07-30): the core
    # perps block must never depend on them — widening the shared window
    # aborted the 07:39Z run when the long-history call failed. Binance serves
    # ~30d of openInterestHist (ask for 29 to stay inside the boundary) and
    # 1000 rows of funding history (90d = 270 rows).
    oi_30d = safe("oi_30d", lambda: binance.fetch_oi("1d", now_ts - 29 * _DAY, now_ts, symbol=sym, getter=getter))
    funding_90d = safe("funding_90d", lambda: binance.fetch_funding(now_ts - 90 * _DAY, now_ts, symbol=sym, getter=getter))
    hl = safe("hyperliquid", lambda: hyperliquid.fetch_perp_ctx(coin=asset, poster=poster))
    chain = safe("options", lambda: deribit.fetch_option_chain(currency=asset, getter=getter))
    nq = safe("macro_nq", lambda: yahoo.fetch_closes("NQ=F", getter=getter))
    dxy = safe("macro_dxy", lambda: yahoo.fetch_closes("DX-Y.NYB", getter=getter))
    ff = safe("macro_events", lambda: forexfactory.fetch_calendar(getter=getter))
    stbl = safe("stablecoins", lambda: defillama.fetch_stablecoin_history(getter=getter))
    ls = safe("ls", lambda: binance.fetch_long_short(symbol=sym, getter=getter))
    fut = safe("futures_prices", lambda: binance.fetch_futures_prices(getter=getter))
    oi_1h = safe("oi_1h", lambda: binance.fetch_oi_hist("1h", now_ts - 7 * _DAY, now_ts, symbol=sym, getter=getter))

    spot = float(c4h[-1]["c"]) if c4h else (float(c1h[-1]["c"]) if c1h else None)

    if c4h:
        trimmed_4h = [
            {"t": c["t"], "o": float(c["o"]), "h": float(c["h"]), "l": float(c["l"]),
             "c": float(c["c"]), "v": float(c.get("vb", 0)) + float(c.get("vs", 0))}
            for c in c4h[-120:]
        ]
        state["series"] = safe("series", lambda: {"candles_4h": trimmed_4h}) or state.get("series")
        # Day-trade CHART timeframe (Vincent 2026-08-06: "pour du day trade,
        # en général on utilise le 15m, pas le 4h"). Display only: it lives
        # under `series`, which the lint strips and the narrative may never
        # cite. The TRIGGER rule stays the 4-hour candle close — that is
        # pre-registered protocol, frozen until the round-1 verdict.
        if trigger_profile == "tactical" and state.get("series") is not None:
            c15 = safe("candles_15m", lambda: binance.fetch_candles(
                "15m", now_ts - 2 * _DAY, now_ts, symbol=sym, getter=getter))
            if c15:
                state["series"]["candles_15m"] = [
                    {"t": c["t"], "o": float(c["o"]), "h": float(c["h"]),
                     "l": float(c["l"]), "c": float(c["c"])}
                    for c in c15[-96:]]
        if state.get("series"):
            sw = safe("swings", lambda: recent_swings(trimmed_4h))
            if sw:
                avwap = safe("avwap", lambda: {
                    "from_swing_low": avwap_from(trimmed_4h, sw["low"]["index"]),
                    "from_swing_high": avwap_from(trimmed_4h, sw["high"]["index"]),
                    "anchor_low_t": sw["low"]["t"], "anchor_low_price": sw["low"]["price"],
                    "anchor_high_t": sw["high"]["t"], "anchor_high_price": sw["high"]["price"],
                })
                if avwap:
                    state["series"]["avwap"] = avwap

            oi_4h = safe("oi_4h", lambda: binance.fetch_oi_hist("4h", now_ts - 20 * _DAY, now_ts, symbol=sym, getter=getter))
            if oi_4h:
                state["series"]["oi_4h"] = oi_4h

            funding_hist = safe("funding_hist", lambda: binance.fetch_funding(now_ts - 20 * _DAY, now_ts, symbol=sym, getter=getter))
            if funding_hist:
                state["series"]["funding_hist"] = funding_hist

            cvd_4h = safe("cvd_4h", lambda: cvd_series(c4h[-120:]))
            if cvd_4h:
                state["series"]["cvd_4h"] = cvd_4h

            # Orderflow proxies (absorption / delta divergence / OI flush):
            # block present only when a signal fires — the prompt's
            # conditional rule omits it otherwise.
            ofl = safe("orderflow", lambda: build_orderflow(c4h, oi_4h))
            if ofl:
                state["orderflow"] = ofl

    if c1d and c4h and c1h and spot is not None:
        state["structure"] = build_structure(spot, c1d, c4h, c1h, c1w, c1M, now_ts)
        # Current AVWAP values as scalars: the narrative cites them and the
        # ladder plots them, but only the raw series lived in state — the
        # audit table showed nothing (orphan numbers, panel catch 2026-08-01).
        av = (state.get("series") or {}).get("avwap") or {}
        for series_key, field in (("from_swing_low", "avwap_low_usd"),
                                  ("from_swing_high", "avwap_high_usd")):
            last = next((x for x in reversed(av.get(series_key) or [])
                         if isinstance(x, (int, float))), None)
            if last is not None:
                state["structure"][field] = round(last, 1)
    else:
        gaps.append("structure: insufficient candle data")

    if c4h and oi and funding and spot is not None:
        state["perps"] = build_perps(c4h, oi, funding, spot, hl=hl)
        # Baselines pulled straight from the fetched history — no local
        # accumulation needed (analytics APIs already serve it). None-safe:
        # a failed baseline fetch just omits the field.
        fp, op = funding_pctile(funding_90d or []), oi_pctile(oi_30d or [])
        if fp is not None:
            state["perps"]["funding_pctile_90d"] = fp
        if op is not None:
            state["perps"]["oi_pctile_30d"] = op
    else:
        gaps.append("perps: missing oi/funding/candles")

    if (c1h_spot or c1h) and spot is not None:
        # spot-block CVD prefers Binance spot-market klines; falls back to futures 1h only
        # if the spot fetch failed. The `spot` price for the ratio still comes from the
        # last futures close (unchanged).
        if c1h_spot:
            sp = c1h_spot
        else:
            sp = [c for c in c1h if c["t"] >= now_ts - _DAY] or c1h[-24:]
        cb = safe("coinbase", lambda: coinbase.fetch_candles(
            product=f"{asset}-USD", getter=getter))
        state["spot"] = build_spot(sp, spot, coinbase_candles_24h=cb)
        # Per-candle spot CVD deltas, last three 4h candles (panel ask,
        # recurring: a divergence claim needs a SERIES, and the narrative
        # may only cite numbers outside `series` — so the scalars live in
        # the spot block, citable and linted).
        seq = (state.get("series") or {}).get("cvd_4h") or []
        if len(seq) >= 4:
            state["spot"]["cvd_4h_delta_last3"] = [
                round(seq[i]["cvd"] - seq[i - 1]["cvd"], 1) for i in (-3, -2, -1)]

    if "perps" in state or "spot" in state:
        state["referentiels"] = build_referentiels(state.get("perps", {}), state.get("spot", {}))

    if chain and chain.get("options") and spot is not None:
        opt = safe("options_compute", lambda: build_options(chain, spot, now_ts))
        if opt:
            state["options"] = opt

    if c1d and (nq or dxy):
        asset_closes = [float(c["c"]) for c in c1d]
        macro = safe("macro_compute", lambda: build_macro(asset_closes, nq or [], dxy or [], ff or [], now_ts))
        if macro:
            state["macro"] = macro

    if stbl:
        stab = safe("stablecoins_compute", lambda: build_stablecoins(stbl))
        if stab:
            state["stablecoins"] = stab

    if ls:
        p = safe("positioning_compute", lambda: build_positioning(ls, fut or [], spot, now_ts, symbol_base=sym))
        if p:
            state["positioning"] = p
            # Positioning baseline (same pattern as funding/OI): percentile of
            # the current global L/S ratio within the ~30d the endpoint serves.
            ls_hist = safe("ls_hist", lambda: binance.fetch_long_short_hist(symbol=sym, getter=getter))
            if ls_hist and len(ls_hist) >= 20:
                cur = ls_hist[-1]
                state["positioning"]["ls_pctile_30d"] = round(
                    100 * sum(1 for v in ls_hist if v <= cur) / len(ls_hist))

    if oi_1h and c1h:
        liq = safe("liquidations_compute", lambda: build_liquidations(oi_1h, c1h, spot))
        if liq:
            state["liquidations"] = liq

    # Observed whale liquidation zones (HL clearinghouse): real engine
    # liquidationPx of the largest on-chain accounts — the one venue where a
    # liquidation map is data, not a model. ~top_n+1 requests; never blocks.
    whales = safe("hl_whales", lambda: hyperliquid.fetch_whale_positions(
        coin=asset, getter=getter, poster=poster, sleeper=_sleep))
    if whales and spot is not None:
        hl_liq = safe("hl_liq_compute", lambda: build_hl_liquidations(whales, spot))
        if hl_liq:
            state["liquidations_hl"] = hl_liq

    depth = safe("depth", lambda: binance.fetch_depth_samples(symbol=sym, getter=getter, sleeper=_sleep))
    if depth:
        ob = safe("orderbook_compute", lambda: build_orderbook_walls(depth))
        if ob:
            state["orderbook"] = ob

    # Triggers are position-aware (nearest shelf can be a wall or the gamma
    # flip), so build them AFTER options + orderbook exist.
    if "structure" in state:
        lv = build_levels(state["structure"], state.get("options"), state.get("orderbook"),
                          profile=trigger_profile)
        state["levels"] = lv
        state["derived"] = build_derived(state["structure"], lv)

    # ETF net flow: manual override is primary, best-effort auto is fallback,
    # honest `unavailable` when neither is present. Always set (never crashes).
    # Farside serves per-asset flow tables (BTC and ETH); the git-ignored
    # manual override stays a BTC file.
    manual = safe("etf_manual", lambda: _read_etf_manual()) if asset == "BTC" else None
    auto = safe("etf_auto",
                lambda: etf_adapter.fetch_etf_flow(getter=getter, asset=asset))
    state["etf"] = build_etf(manual, auto, now_ts)

    if gaps:
        state["_gaps"] = gaps
    return state
