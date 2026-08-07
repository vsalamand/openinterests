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
    # Sign-aware: -0.27 read as "correlated to equities" contradicted the
    # number one row over (panel catch 2026-08-01).
    if abs(v) < 0.2:
        return "decorrelated from equities"
    return "moving with equities" if v > 0 else "moving inverse to equities"


def _corr_dxy_reading(v: float) -> str:
    if abs(v) < 0.2:
        return "decorrelated from the dollar"
    return "tracking the dollar" if v > 0 else "moving inverse to the dollar"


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


def _btc_round(v: Any) -> str:
    """Estimates render as whole coins: four decimals on a projected size
    ("198,497.5447") is false precision that undermines the honest-estimate
    framing (panel catch 2026-08-01)."""
    return f"{round(v):,} BTC"


def _pctile_reading(v: float) -> str:
    # Mirrors the prompt's baseline rule: 30-70 is noise, never "elevated".
    if v >= 70:
        return "elevated vs baseline"
    if v <= 30:
        return "depressed vs baseline"
    return "mid-range — noise, not a signal"


def _z_reading(v: float) -> str:
    return "within normal variation" if abs(v) < 1 else "outside normal variation"


def _whale_net_reading(v: float) -> str:
    if v > 0:
        return "whales net long"
    if v < 0:
        return "whales net short"
    return "whales balanced"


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
    ("avwap_low_usd", "AVWAP (swing low)", _usd, "anchored vwap from the recent swing low"),
    ("avwap_high_usd", "AVWAP (swing high)", _usd, "anchored vwap from the recent swing high"),
]

PERPS = [
    ("oi_btc", "Open interest (Binance)", _btc, None),
    ("oi_d24h_pct", "OI Δ24h", _pct, _oi_delta_reading),
    ("funding_8h_pct", "Funding 8h (Binance)", _pct, _funding_reading),
    ("funding_8h_pct_hl", "Funding 8h (Hyperliquid)", _pct, "DeFi venue"),
    ("funding_divergence_pts", "Funding divergence", _pts, "DeFi vs CeFi"),
    ("taker_4h", "Taker 4h", _plain, _taker_reading),
    ("cohort_7d.btc", "7d OI build", _btc, "fresh cohort"),
    ("oi_btc_hl", "OI (Hyperliquid)", _btc, None),
    ("oi_btc_total", "OI aggregate", _btc, "Binance + Hyperliquid"),
    # Baselines the narrative cites ("85th of the 90-day range") were absent
    # from this table — orphan numbers (panel catch 2026-08-01).
    ("funding_pctile_90d", "Funding rank (90d)", _plain, _pctile_reading),
    ("oi_pctile_30d", "OI rank (30d)", _plain, _pctile_reading),
]

def _cvd_seq(v) -> str:
    return " \u2192 ".join(f"{x:+,.0f}" for x in v) if isinstance(v, list) else str(v)


SPOT = [
    ("cvd_24h_btc", "CVD 24h", _btc, _cvd_reading),
    ("cvd_4h_delta_last3", "CVD per 4h (last 3)", _cvd_seq,
     "spot taker delta per candle \u2014 the series a divergence claim needs"),
    ("coinbase_premium_pct", "Coinbase premium", _pct, _premium_reading),
]

OPTIONS = [
    ("max_pain", "Max pain", _usd, "settlement magnet"),
    ("flip_display", "Gamma flip", _usd, "above = dealers long gamma"),
    ("gex_musd_1pct", "GEX", _gex, _gex_reading),
    ("oi_front_btc", "Front-expiry OI", _btc, None),
    ("front_expiry_date", "Front expiry", _raw, "nearest settlement, 08:00 UTC"),
    ("front_expiry_days", "Front expiry in", _plain,
     "calendar days to settlement — 0 = settles today"),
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
    ("change_7d_z", "Supply Δ7d z-score", _plain, _z_reading),
    ("change_30d_pct", "Supply Δ30d", _pct, None),
]

#: Readings for the two triggers are resolved dynamically in
#: render_full_data (_trigger_reading): the old fixed "top of weekly value
#: (VAH)" string was wrong whenever the position-aware levels fold a reclaim
#: — the VAL printed labeled as the VAH (panel catch 2026-08-01).
LEVELS = [
    ("bull_trigger_usd", "Structure breakout (suggested)", _usd,
     "pre-read suggestion — the plan's own triggers rule"),
    ("bear_trigger_usd", "Structure breakdown (suggested)", _usd,
     "pre-read suggestion — the plan's own triggers rule"),
    ("best_4h_candle_close", "Best 4h candle close", _usd, None),
]

#: Structures a trigger can sit on, in naming priority (mirrors
#: data/levels.py's candidate shelves).
_TRIGGER_SOURCES = [
    ("structure.vp_week.vah", "top of weekly value (VAH)"),
    ("structure.vp_week.val", "bottom of weekly value (VAL)"),
    ("structure.vp_comp30.vah", "30d-composite VAH"),
    ("structure.vp_comp30.poc", "30d-composite POC"),
    ("structure.vp_comp30.val", "30d-composite VAL"),
    ("options.flip_usd", "gamma flip"),
    ("structure.pdh", "prior-day high"),
    ("structure.pdl", "prior-day low"),
    ("orderbook.top_bid_wall_price", "bid wall"),
    ("orderbook.top_ask_wall_price", "ask wall"),
]


def _trigger_reading(flat: dict, px: float, side: str) -> str:
    """Name the structure the trigger actually sits on, reclaim-aware."""
    name = next((n for ptr, n in _TRIGGER_SOURCES
                 if isinstance(flat.get(ptr), (int, float))
                 and abs(flat[ptr] - px) < 0.5), None)
    spot = flat.get("structure.spot_usd")
    if isinstance(spot, (int, float)):
        if side == "bull" and name == "bottom of weekly value (VAL)":
            return "weekly VAL reclaim — spot trades below value"
        if side == "bear" and name == "top of weekly value (VAH)":
            return "weekly VAH loss — spot trades above value"
    return name or "structural trigger"

POSITIONING = [
    ("ls_account", "Top L/S (accounts)", _plain, _ls_reading),
    ("ls_position", "Top L/S (positions)", _plain, _ls_reading),
    ("ls_global", "Global L/S", _plain, _ls_reading),
    ("ls_divergence", "L/S divergence", _plain, _divergence_reading),
    ("ls_pctile_30d", "Global L/S rank (30d)", _plain, _pctile_reading),
    ("basis_annualized_pct", "Quarterly basis", _pct, _basis_reading),
]

# CRITICAL HONESTY CONSTRAINT: liquidations is an ESTIMATE, not an observed
# feed (no free observed source exists). Every reading below must say
# "estimate" -- never present these clusters as observed liquidations.
LIQUIDATIONS = [
    ("top_long_price", "Largest long-liq cluster (est)", _usd,
     "longs liquidate below spot — estimate, not observed"),
    ("top_long_btc", "  ~size (est BTC)", _btc_round,
     "projected from OI builds — estimate"),
    ("top_short_price", "Largest short-liq cluster (est)", _usd,
     "shorts liquidate above spot — estimate, not observed"),
    ("long_clusters.1.price", "2nd long-liq cluster (est)", _usd, "estimate"),
    ("long_clusters.2.price", "3rd long-liq cluster (est)", _usd, "estimate"),
    ("short_clusters.1.price", "2nd short-liq cluster (est)", _usd, "estimate"),
    ("short_clusters.2.price", "3rd short-liq cluster (est)", _usd, "estimate"),
    ("top_short_btc", "  ~size (est BTC)", _btc_round,
     "projected from OI builds — estimate"),
]

# OBSERVED whale liquidation zones (Hyperliquid clearinghouse). The narrative
# may cite them as magnet context only; every zone it names must be visible
# here — the first ETH brief carried an "orphan" $3,018M zone that passed
# provenance but appeared nowhere in the table (panel catch 2026-08-01).
LIQUIDATIONS_HL = [
    ("long_zones.0.px", "Top whale long-liq zone", _usd,
     "observed — longs liquidate below spot"),
    ("long_zones.0.musd", "  zone notional", _musd, "at risk in the zone"),
    ("long_zones.1.px", "2nd whale long-liq zone", _usd, "observed"),
    ("long_zones.1.musd", "  zone notional", _musd, None),
    ("short_zones.0.px", "Top whale short-liq zone", _usd,
     "observed — shorts liquidate above spot"),
    ("short_zones.0.musd", "  zone notional", _musd, "at risk in the zone"),
    ("short_zones.1.px", "2nd whale short-liq zone", _usd, "observed"),
    ("short_zones.1.musd", "  zone notional", _musd, None),
    ("total_below_musd", "Whale liq notional below spot", _musd, "sum of observed zones"),
    ("total_above_musd", "Whale liq notional above spot", _musd, "sum of observed zones"),
    ("whale_long_musd", "Whale long exposure", _musd, "top leaderboard accounts"),
    ("whale_short_musd", "Whale short exposure", _musd, "top leaderboard accounts"),
    ("whale_net_musd", "Whale net exposure", _musd, _whale_net_reading),
    ("n_positions", "Whale positions sampled", _plain, "hyperliquid clearinghouse"),
]

# Persistence (`stable`) is the anti-spoofing signal: a wall present in every
# sampled snapshot is real liquidity; one seen in only some snapshots is
# probable spoofing. Never present an unstable wall as firm liquidity.
ORDERBOOK = [
    # The (support)/(resistance) parenthetical is resolved against spot at
    # render time (_wall_label): a bid wall printed ABOVE spot labeled
    # "support" reads wrong — spot crossed the level between snapshots
    # (panel catch 2026-08-05, bid wall 64,300 vs spot 64,286).
    ("top_bid_wall_price", "Largest bid wall", _usd, None),
    ("top_bid_wall_btc", "  ~size (BTC, time-weighted)", _btc, None),
    ("top_bid_wall_stable", "  bid-wall persistence", _plain, _wall_stable_reading),
    ("top_ask_wall_price", "Largest ask wall", _usd, None),
    ("top_ask_wall_btc", "  ~size (BTC, time-weighted)", _btc, None),
    ("top_ask_wall_stable", "  ask-wall persistence", _plain, _wall_stable_reading),
    # The RUNNER-UP walls. Only the largest per side used to render, while
    # the prose may legitimately cite any wall in the book — so a real wall
    # read as an invented number: "ask wall 65,500 cited, absent from the
    # table", twice in two days (panel 2026-08-06→07). The number was never
    # invented; it was unverifiable, which for a reader is worse.
    ("bid_walls.1.price", "2nd bid wall", _usd, None),
    ("bid_walls.1.btc", "  ~size", _btc, None),
    ("bid_walls.2.price", "3rd bid wall", _usd, None),
    ("bid_walls.2.btc", "  ~size", _btc, None),
    ("ask_walls.1.price", "2nd ask wall", _usd, None),
    ("ask_walls.1.btc", "  ~size", _btc, None),
    ("ask_walls.2.price", "3rd ask wall", _usd, None),
    ("ask_walls.2.btc", "  ~size", _btc, None),
]

_WALL_ROLE = {"orderbook.top_bid_wall_price": ("support", -1),
              "orderbook.top_ask_wall_price": ("resistance", +1)}


def _wall_label(pointer: str, label: str, px, spot) -> tuple:
    """(label, reading) for a wall row, side-checked against spot."""
    role, sign = _WALL_ROLE[pointer]
    if not isinstance(spot, (int, float)) or not isinstance(px, (int, float)):
        return label, ""
    if (px - spot) * sign >= 0:
        return f"{label} ({role})", ""
    return label, f"prints through spot — crossed since snapshot, not {role} here"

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
    ("liquidations_hl", "Whale liquidations (observed)", LIQUIDATIONS_HL),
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
            value = flat.get(pointer)
            if value is None:
                # Flat-list fields (cvd_4h_delta_last3) flatten to indexed
                # children (pointer.0, .1, …), so the exact pointer never
                # exists — the CVD-per-4h row silently never rendered and
                # the narrative's deltas looked orphaned (panel catch
                # 2026-08-05). Rebuild the list from its children.
                kids = []
                while f"{pointer}.{len(kids)}" in flat:
                    kids.append(flat[f"{pointer}.{len(kids)}"])
                value = kids or None
            if value is None:
                continue
            display = fmt(value)
            if coin != "BTC":
                display = display.replace(" BTC", f" {coin}")
                label = label.replace("BTC", coin)
            if pointer == "levels.bull_trigger_usd":
                read_txt = _trigger_reading(flat, value, "bull")
            elif pointer == "levels.bear_trigger_usd":
                read_txt = _trigger_reading(flat, value, "bear")
            elif pointer in _WALL_ROLE:
                label, read_txt = _wall_label(
                    pointer, label, value, flat.get("structure.spot_usd"))
            elif reading is None:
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
