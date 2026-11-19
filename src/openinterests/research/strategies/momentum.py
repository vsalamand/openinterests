"""MOMENTUM BREAKOUT SWING, EXPORTED FROM THE CODE as the catalogue's first strategy
(mandate §4): its versions 1 to 4, their rules as text and as structure.

The thresholds are read from the engine's own constants, never retyped: a change of
the engine changes the export, and its test says so. The versions and their dates
(Vincent, 2026-10-07: « v3 avant, v4 aujourd'hui »):

- v1, 2026-09-29: Hyperliquid's own market, a market cap above $50 M (CoinGecko), the
  Daily breakout of the opening scans;
- v2, 2026-09-30: every Hyperliquid market, no market-cap criterion;
- v3, 2026-10-02 13:23 UTC: a confirmed 4h structure after each 4h close, the Target
  the nearest credible resistance above the buy zone, a third sold there, the rest
  trailing from +2R — as applied from 2026-10-03 13:54 UTC (#715: B for the structure
  only, the buy limit lowered to leave 2R). The plans of 2 Oct 13:23 → 3 Oct 13:54
  followed an earlier template that refused a stop beyond 10 % (Vincent, 2026-10-07:
  « garder v3 / v4, écart nommé »): HBAR #1, BTC #2 and WLD twice differ, named in the
  equivalence proof;
- v4, 2026-10-07 12:00 UTC: the Target at least 2 % above B (#753); since 15:17 UTC
  the whole position sold at the Target, no trailing stop (#757).

Plans keep `version` 3 for v3 and v4 until the engine's next natural delivery adds
the strategy's fingerprint to each fiche. Nothing here reads a file or the network.
"""
from __future__ import annotations

from openinterests.research.momentum_breakout import pivot4h, plans, scan, targets
from openinterests.account import risk

from . import document as doc

ID, NAME = "momentum-breakout-swing", "Momentum Breakout Swing"
DATES = {1: "2026-09-29T00:00:00.000Z", 2: "2026-09-30T11:06:00.000Z",
         3: "2026-10-02T13:23:00.000Z", 4: "2026-10-07T12:00:00.000Z",
         #: v5 is Vincent's own saved version in the store: the next export is v6
         6: "2026-10-08T21:00:00.000Z"}


def _c(element, comparison, *values, **params):
    return {"element": element, "params": params, "comparison": comparison,
            "values": [str(v) for v in values]}


def _daily_breakout() -> list:
    """Rules v2's Daily criteria, in the order `scan.judge_before_volume` judges them."""
    return [_c("daily.change_24h", "between", *scan.CHANGE_24H),
            _c("daily.change_7d", "between", *scan.CHANGE_7D),
            _c("daily.close_above_20d_high", "closes_above"),
            _c("daily.body", "at_least", scan.BODY_MIN),
            _c("daily.upper_wick", "at_most", scan.WICK_MAX),
            _c("daily.close_vs_ema", "closes_above", n="50"),
            _c("daily.rsi", "between", *scan.RSI_BAND, n="14"),
            _c("daily.adx", "above", scan.ADX_FLOOR, n="14"),
            _c("daily.relative_strength_24h_7d", "outperforms", vs="BTC or ETH"),
            _c("ctx.oi_vs_72h", "rising"),
            _c("ctx.funding", "below", scan.FUNDING_LIMIT),
            _c("retired.breakout_volume", "above", "1.8")]


def _structure() -> list:
    """Rules v3's criteria, in the order `pivot4h` judges them (its docstring)."""
    return [_c("daily.close_vs_ema", "closes_above", n="50"),
            _c("daily.rsi", "between", *pivot4h.RSI_BAND, n="14"),
            _c("daily.adx", "above", pivot4h.ADX_FLOOR, n="14"),
            _c("daily.relative_strength_7d", "outperforms", vs="BTC or ETH"),
            _c("4h.structure_abc", "confirmed"),
            _c("4h.change_24h", "at_most", pivot4h.CHANGE_24H[1]),
            _c("4h.change_7d", "at_most", pivot4h.CHANGE_7D[1]),
            _c("ctx.oi_vs_72h", "rising"),
            _c("ctx.funding", "below", pivot4h.FUNDING_LIMIT)]


def _risk(fraction, *, r_at_limit, capped=True) -> dict:
    """v1–v4 issued six plans per detection at most — frozen, their fingerprints pinned; v6
    has no cap (Vincent, 2026-10-08) and stores no `plans_per_detection`."""
    out = {"capital_base": "reference", "risk_per_plan": str(fraction),
           "stop_max": str(plans.MAX_STOP_DISTANCE), "r_at_limit": r_at_limit,
           "validity_hours": plans.EXPIRY_MS // 3_600_000,
           "plans_per_detection": pivot4h.FORMER_PLANS_PER_DETECTION,
           "exposure": {"per_instrument": str(risk.INSTRUMENT_ALERT / 100),
                        "book": str(risk.PORTFOLIO_ALERT / 100), "mode": "alert"}}
    if not capped:
        out.pop("plans_per_detection")
    return out


BREAKOUT_TEMPLATE = {
    "entry": "at the scan price", "stop": "one price step under the breakout candle's low, within 10 %",
    "exit": "the stop, the trailing stop from +2R, or 14 days"}
STRUCTURE_TEMPLATE = {
    "entry": "a limit buy at Confirm, at or under the buy limit",
    "stop": "one price step under C",
    "buy_limit": "the lowest of the 10 % stop limit, one step under a credible resistance, "
                 "and the price leaving 2R to the Target",
    "target": "the nearest credible resistance above the buy zone; else the structure's "
              "projection C + k × (B − A)"}

TEXTS = {
    1: "A Daily breakout on Hyperliquid's own market, its market cap above $50 M, judged at "
       "the three session openings; a stop under the breakout candle, a trailing stop from "
       "+2R, out after 14 days.",
    2: "Rules v1 on every Hyperliquid market, without the market-cap criterion.",
    3: "After each 4h close: a liquid contract in a Daily uptrend that outperforms BTC or ETH "
       "over 7 days, with a confirmed 4h structure A–B–C and the close between C and B; a "
       "limit buy at Confirm, the stop under C, a third sold at the Target, the rest "
       "trailing from +2R. Its plan template is the one applied from 2026-10-03 13:54 UTC.",
    4: "Rules v3 with the Target at least 2 % above B (2026-10-07 12:00 UTC); since 15:17 "
       "UTC the whole position is sold at the Target, and no stop trails.",
    6: "Rules v4 without a limit on plans per detection: every eligible structure is a plan, "
       "in its listing order (Vincent, 2026-10-08).",
}


def version(n: int) -> dict:
    """Momentum's version `n` (1 to 4) as a strategy document."""
    if n not in DATES:
        raise ValueError(f"Momentum has no version {n}")
    if n <= 2:
        criteria = _daily_breakout()
        if n == 1:
            criteria.insert(0, _c("retired.market_cap", "above", "50000000"))
        result = {"kind": "plan:daily-breakout-long", "template": dict(BREAKOUT_TEMPLATE)}
        rk, clock = _risk(plans.RISK_FRACTION, r_at_limit=None), "session-openings"
    else:
        criteria = _structure()
        above_b = "none" if n == 3 else str(targets.ABOVE_B)
        template = dict(STRUCTURE_TEMPLATE, target_above_b=above_b,
                        sale_at_target="a third" if n == 3 else "the whole position",
                        trailing=("from +2R, the higher of the 4h EMA 10 and the lowest low "
                                  "of the last three closed 4h candles") if n == 3 else "none")
        result = {"kind": "plan:4h-structure-long", "template": template}
        rk, clock = _risk(plans.RISK_FRACTION_V3, r_at_limit=str(plans.MIN_R_AT_LIMIT), capped=n <= 4), "4h-close"
    return doc.check({
        "schema": doc.SCHEMA, "id": ID, "name": NAME, "version": n,
        "from_version": 4 if n == 6 else n - 1 if n > 1 else None, "created_at": DATES[n], "rules_text": TEXTS[n],
        "selection": {"universe": {"markets": "first" if n == 1 else "all",
                                   "notional_24h_floor": str(scan.LIQUIDITY_FLOOR)},
                      "criteria": criteria},
        "result": result, "risk": rk, "clock": clock})


def versions() -> list:
    return [version(n) for n in sorted(DATES)]
