"""The "Full data" audit table + coverage line (roadmap item A).

`render_coverage` gives a one-line summary of which state blocks are present
(and any fetch gaps). `render_full_data` renders every field the generator's
narrative is allowed to draw from, grouped by block, as label / value /
plain-English reading rows -- so a human can audit the numbers behind a brief
without re-deriving them from state.json by hand.

Labels and readings are restricted to `docs/LEXICON.md` vocabulary (see
scripts/brief_lint.py's out-of-lexicon acronym check): notably "dollar-index",
never "DXY".
"""
from __future__ import annotations

from typing import Any, Callable, Union

from openinterests.pointer_index import flatten_state

Reading = Union[None, str, Callable[[Any], str]]


def _num(v: Any) -> str:
    """Render a number the way it's stored in state: commas, original decimals."""
    if isinstance(v, bool):
        return str(v)
    if isinstance(v, int):
        return f"{v:,}"
    if isinstance(v, float):
        if v.is_integer():
            return f"{int(v):,}"
        # Render at the stored precision, but cap decimals so computed float
        # sums (e.g. a liq/wall BTC total = 1048.530399999996) don't leak
        # float-representation noise. Six decimals preserves legitimate
        # precision (funding rates like 0.005448) while killing the noise.
        s = repr(v)
        decimals = min(len(s.split(".")[1]), 6) if "." in s else 0
        return f"{v:,.{decimals}f}".rstrip("0").rstrip(".") if "." in s else f"{v:,}"
    return str(v)


def _usd(v: Any) -> str:
    return f"${_num(v)}"


def _usd_billions(v: Any) -> str:
    return f"${v / 1e9:,.1f}B"


def _btc(v: Any) -> str:
    return f"{_num(v)} BTC"


def _pct(v: Any) -> str:
    return f"{_num(v)}%"


def _pts(v: Any) -> str:
    return f"{_num(v)} pts"


def _gex(v: Any) -> str:
    return f"${_num(v)}M/1%"


def _plain(v: Any) -> str:
    return _num(v)


def _raw(v: Any) -> str:
    return str(v)


def _oi_delta_reading(v: float) -> str:
    if v > 0:
        return "positions building"
    if v < 0:
        return "positions closing"
    return "positions steady"


def _funding_reading(v: float) -> str:
    if v >= 0.01:
        return "longs paying up, rich"
    if v > 0:
        return "longs paying, mild"
    return "shorts paying"


def _taker_reading(v: float) -> str:
    if v > 1:
        return "buyers lifting the offer"
    if v < 1:
        return "sellers hitting the bid"
    return "balanced"


def _cvd_reading(v: float) -> str:
    if v > 0:
        return "spot buying"
    if v < 0:
        return "spot selling"
    return "balanced"


def _premium_reading(v: float) -> str:
    if v > 0:
        return "US bid"
    if v < 0:
        return "US discount"
    return "balanced"


def _gex_reading(v: float) -> str:
    if v > 0:
        return "dealers long gamma, pinning"
    if v < 0:
        return "short gamma, amplifying"
    return "neutral gamma"


def _skew_reading(v: float) -> str:
    if v > 0.5:
        return "puts bid"
    if v < -0.5:
        return "calls bid"
    return "neutral"


def _corr_nq_reading(v: float) -> str:
    return "decorrelated from equities" if abs(v) < 0.2 else "correlated to equities"


def _corr_dxy_reading(v: float) -> str:
    return "decorrelated from the dollar" if abs(v) < 0.2 else "tracking the dollar"


def _supply_delta_reading(v: float) -> str:
    if v > 0:
        return "dry powder building"
    if v < 0:
        return "dry powder shrinking"
    return "dry powder steady"


def _ls_reading(v: float) -> str:
    return "net long" if v > 1 else "net short"


def _divergence_reading(v: bool) -> str:
    return "accounts vs big capital split" if v else "aligned"


def _basis_reading(v: float) -> str:
    if v > 0:
        return "contango, carry positive"
    if v < 0:
        return "backwardation"
    return "flat"


def _wall_stable_reading(v: bool) -> str:
    return "stable across snapshots" if v else "unstable — possible spoofing"


def _etf_flow_reading(v: float) -> str:
    if v > 0:
        return "net inflow — institutional demand"
    if v < 0:
        return "net outflow — institutional supply"
    return "flat"


def _etf_status_reading(v: str) -> str:
    if v in ("confirmed", "manual"):
        return "scored"
    return f"not scored — {v}"


def _musd(v: Any) -> str:
    return f"${_num(v)}M"


# Each block: (state key, display title, [(pointer suffix, label, formatter, reading)]).
# `derived` and `referentiels` are internal rendering aids, intentionally skipped.
STRUCTURE = [
    ("spot_usd", "Spot", _usd, None),
    ("day_low", "Day low", _usd, None),
    ("day_high", "Day high", _usd, None),
    ("pdh", "Prior-day high", _usd, None),
    ("pdl", "Prior-day low", _usd, None),
    ("pwh", "Prior-week high", _usd, None),
    ("pwl", "Prior-week low", _usd, None),
    ("pmh", "Prior-month high", _usd, None),
    ("pml", "Prior-month low", _usd, None),
    ("vp_week.poc", "Weekly POC", _usd, "fairest price"),
    ("vp_week.val", "Weekly VAL", _usd, "value-area low"),
    ("vp_week.vah", "Weekly VAH", _usd, "value-area high"),
    ("vp_week.hvn", "Weekly HVN shelf", _usd, "volume shelf"),
    ("vp_week.lvn", "Weekly LVN gap", _usd, "low-volume gap"),
    ("ema_1d.20", "EMA20 1D", _usd, None),
    ("ema_1d.50", "EMA50 1D", _usd, None),
    ("ema_1d.200", "EMA200 1D", _usd, None),
    ("ema_4h.20", "EMA20 4h", _usd, None),
    ("ema_4h.50", "EMA50 4h", _usd, None),
    ("ema_4h.200", "EMA200 4h", _usd, None),
    ("vp_session.poc", "Session POC", _usd, "fairest price"),
    ("vp_session.val", "Session VAL", _usd, "value-area low"),
    ("vp_session.vah", "Session VAH", _usd, "value-area high"),
    ("vp_comp30.poc", "30d-composite POC", _usd, "fairest price"),
    ("vp_comp30.val", "30d-composite VAL", _usd, "value-area low"),
    ("vp_comp30.vah", "30d-composite VAH", _usd, "value-area high"),
    ("vp_comp30.hvn", "30d HVN shelf", _usd, "volume shelf"),
    ("vp_comp30.lvn", "30d LVN gap", _usd, "low-volume gap"),
    ("last_4h_closes.0", "Last 4h close #1", _usd, None),
    ("last_4h_closes.1", "Last 4h close #2", _usd, None),
    ("last_4h_closes.2", "Last 4h close #3", _usd, None),
]

PERPS = [
    ("oi_btc", "Open interest", _btc, None),
    ("oi_d24h_pct", "OI Δ24h", _pct, _oi_delta_reading),
    ("funding_8h_pct", "Funding 8h (Binance)", _pct, _funding_reading),
    ("funding_8h_pct_hl", "Funding 8h (Hyperliquid)", _pct, "DeFi venue"),
    ("funding_divergence_pts", "Funding divergence", _pts, "DeFi vs CeFi"),
    ("taker_4h", "Taker 4h", _plain, _taker_reading),
    ("cohort_7d.btc", "7d OI build", _btc, "fresh cohort"),
    ("oi_btc_hl", "OI (Hyperliquid)", _btc, None),
    ("oi_btc_total", "OI aggregate", _btc, "Binance + Hyperliquid"),
]

SPOT = [
    ("cvd_24h_btc", "CVD 24h", _btc, _cvd_reading),
    ("coinbase_premium_pct", "Coinbase premium", _pct, _premium_reading),
]

OPTIONS = [
    ("max_pain", "Max pain", _usd, "settlement magnet"),
    ("flip_display", "Gamma flip", _usd, "above = dealers long gamma"),
    ("gex_musd_1pct", "GEX", _gex, _gex_reading),
    ("oi_front_btc", "Front-expiry OI", _btc, None),
    ("iv_front_pct", "IV front", _pct, None),
    ("iv_30d_pct", "IV 30d", _pct, None),
    ("breakeven_1d_pct", "Straddle breakeven 1d", _pct, None),
    ("skew_7d_pts", "25d skew 7d", _pts, _skew_reading),
    ("skew_30d_pts", "25d skew 30d", _pts, None),
]

MACRO = [
    ("corr_nq", "Corr NQ", _plain, _corr_nq_reading),
    ("corr_dxy", "Corr dollar-index", _plain, _corr_dxy_reading),
    ("events", "Catalyst", _raw, None),
]

STABLECOINS = [
    ("total_usd", "Stablecoin supply", _usd_billions, None),
    ("change_7d_pct", "Supply Δ7d", _pct, _supply_delta_reading),
    ("change_30d_pct", "Supply Δ30d", _pct, None),
]

LEVELS = [
    ("bull_trigger_usd", "Breakout", _usd, "top of weekly value (VAH)"),
    ("bear_trigger_usd", "Breakdown", _usd, "bottom of weekly value (VAL)"),
    ("best_4h_candle_close", "Best 4h candle close", _usd, None),
]

POSITIONING = [
    ("ls_account", "Top L/S (accounts)", _plain, _ls_reading),
    ("ls_position", "Top L/S (positions)", _plain, _ls_reading),
    ("ls_global", "Global L/S", _plain, _ls_reading),
    ("ls_divergence", "L/S divergence", _plain, _divergence_reading),
    ("basis_annualized_pct", "Quarterly basis", _pct, _basis_reading),
]

# CRITICAL HONESTY CONSTRAINT: liquidations is an ESTIMATE, not an observed
# feed (no free observed source exists). Every reading below must say
# "estimate" -- never present these clusters as observed liquidations.
LIQUIDATIONS = [
    ("top_long_price", "Largest long-liq cluster (est)", _usd,
     "longs liquidate below spot — estimate, not observed"),
    ("top_long_btc", "  ~size (est BTC)", _btc,
     "projected from OI builds — estimate"),
    ("top_short_price", "Largest short-liq cluster (est)", _usd,
     "shorts liquidate above spot — estimate, not observed"),
    ("top_short_btc", "  ~size (est BTC)", _btc,
     "projected from OI builds — estimate"),
]

# Persistence (`stable`) is the anti-spoofing signal: a wall present in every
# sampled snapshot is real liquidity; one seen in only some snapshots is
# probable spoofing. Never present an unstable wall as firm liquidity.
ORDERBOOK = [
    ("top_bid_wall_price", "Largest bid wall (support)", _usd, None),
    ("top_bid_wall_btc", "  ~size (BTC, time-weighted)", _btc, None),
    ("top_bid_wall_stable", "  bid-wall persistence", _plain, _wall_stable_reading),
    ("top_ask_wall_price", "Largest ask wall (resistance)", _usd, None),
    ("top_ask_wall_btc", "  ~size (BTC, time-weighted)", _btc, None),
    ("top_ask_wall_stable", "  ask-wall persistence", _plain, _wall_stable_reading),
]

# ETF net flow. `net_musd` renders only when scored (confirmed/manual); when
# not scored it is absent/None (audit skips None fields) so no fake number
# shows -- only `status` renders, honestly echoing "not scored — <reason>".
ETF = [
    ("net_musd", "ETF net flow", _musd, _etf_flow_reading),
    ("status", "ETF status", _raw, _etf_status_reading),
]

READINGS = [
    ("structure", "Structure", STRUCTURE),
    ("etf", "ETF", ETF),
    ("perps", "Perps", PERPS),
    ("spot", "Spot", SPOT),
    ("options", "Options", OPTIONS),
    ("macro", "Macro", MACRO),
    ("stablecoins", "Stablecoins", STABLECOINS),
    ("levels", "Levels", LEVELS),
    ("positioning", "Positioning", POSITIONING),
    ("liquidations", "Liquidations", LIQUIDATIONS),
    ("orderbook", "Order book", ORDERBOOK),
]

# Coverage line only surveys the primary data blocks (matches the roadmap's
# worked example); `levels` is derived from `structure` so it's not a
# fetch-coverage concern of its own.
_COVERAGE_BLOCKS = ["structure", "perps", "spot", "options", "macro", "stablecoins"]


def render_coverage(state: dict) -> str:
    """One line: which data blocks are present, and any fetch gaps."""
    present = [b for b in _COVERAGE_BLOCKS if b in state]
    missing = [b for b in _COVERAGE_BLOCKS if b not in state]
    line = f"Coverage: {' · '.join(present)}"
    if missing:
        line += f" — missing: {', '.join(missing)}."
    else:
        line += " — all present."
    gaps = state.get("_gaps")
    if gaps:
        line += " Gaps: " + "; ".join(gaps)
    return line


def render_full_data(state: dict) -> str:
    """Grouped label / value / reading rows for every field present in state.

    Coin-denominated quantities render in the STATE'S asset — the `_btc`
    field-name suffix is historical; on the first ETH brief the appendix
    printed "2,303,264 BTC" for ETH open interest (panel catch, 2026-08-01).
    """
    coin = state.get("asset") or "BTC"
    flat = flatten_state(state)
    lines = ["### Full data"]
    for block_key, title, fields in READINGS:
        rows = []
        for suffix, label, fmt, reading in fields:
            pointer = f"{block_key}.{suffix}"
            if pointer not in flat or flat[pointer] is None:
                continue
            value = flat[pointer]
            display = fmt(value)
            if coin != "BTC":
                display = display.replace(" BTC", f" {coin}")
                label = label.replace("BTC", coin)
            if reading is None:
                read_txt = ""
            elif callable(reading):
                read_txt = reading(value)
            else:
                read_txt = reading
            rows.append((label, display, read_txt))
        if not rows:
            continue
        lines.append("")
        lines.append(f"#### {title}")
        lines.append("| Label | Value | Reading |")
        lines.append("|---|---|---|")
        for label, display, read_txt in rows:
            lines.append(f"| {label} | {display} | {read_txt} |")
    return "\n".join(lines)
