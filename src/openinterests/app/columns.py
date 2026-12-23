"""MARKETS IN COLUMNS — manual trade process mandate, revision 6, §0quinquies.1 to .5 (UX-M1 validated by Vincent,
2026-11-02; mock-ups `openinterests-reviews/43-manual-trade-process/ux-m1/`).

A column, pump.fun's: a metric ranks it, highest or lowest first; its header names it with its unit (« Volume % »),
its window or unit beside (« 24h », « %/yr »), its filter, its order; then its rows — the asset, its state as a tag,
its price under it, the column's value large on the right, its level small under it. Every market of the latest
capture is read by one function (`facts`); a market whose value is not read is undetermined and never shown
(`status`), kept apart from one that fails a condition. The product's default set (`DEFAULT`): Open interest $
first, then Volume % · 24h, Open interest % · 24h, Funding rate %. The user's columns are kept on the server, in
`profile.json` beside the other settings (§0quinquies.5): one configuration, the phone's and the desktop's.
"""
from __future__ import annotations

import json
import pathlib
import re
from decimal import Decimal, InvalidOperation
from urllib.parse import urlencode

from openinterests.market import metrics as _registry
from openinterests.market import figures as _figures
from openinterests.app import ui
from openinterests.app.ui import h

D = Decimal

#: EACH METRIC, ITS NAME WITH ITS UNIT, ITS WINDOWS, ITS DESCRIPTION, ITS SOURCES — FROM THE METRICS' REGISTRY, the one
#: place they are described (metrics mandate §1.1, `metrics.REGISTRY`): Funding its display units instead of windows;
#: a source a column may name besides its default greyed in the menu when the metric is not read there
METRICS = _registry.columns()
DESC = {m: x["desc"] for m, x in METRICS.items()}
SOURCES_OF = {m: x["sources"] for m, x in METRICS.items() if x["sources"] != (x["source"],)}
#: THE VALUES THE HOURLY FACTS PASS GIVES (`strategies.markets_facts`, the Builder's judge); the others the capture's —
#: `price_change` too, except for a strategy's conditions (`facts`' `closed_price`)
FROM_FACTS = ("spot_cvd", "volume_change", "price_change", "cvd_perps", "spot_volume_change", "spot_cvd_pct", "rsi", "adx",
              "volume_usd", "volume_spot", "volatility", "volume_x", "cvd_perps_pct",
              #: DATA'S LEVELS AND THE VOLATILITY AGAINST ITS HISTORY (Trade Ideas mandate §5.5): in Data only
              "levels", "volatility_x",
              #: PRICE'S TREND ON 1D AND 4H (framing 61): each unit's last close, +DI, −DI, ATR 14 — in Data only
              "close", "di_plus", "di_minus", "atr",
              #: THE RSI'S REGULAR DIVERGENCE (framing 88, lot 2): 1 bullish, −1 bearish, 0 none — its 1h, 4h and 1D for a
              #: spotting alert (framing 95; `market_data.RSI_UNITS`)
              "rsi_div",
              #: THE LEVELS THEME'S HIGHS AND LOWS (framing 93-markets-levels, lot 2a): each period's, from the Daily
              "period_high", "period_low")
#: A FACTS PASS OLDER THAN THIS IS NOT READ: its values are absent, never shown as now
FACTS_FRESH_MS = 2 * 3_600_000
#: THE SOURCES A COLUMN NAMES (arbitrage J): each metric's own; Coinbase, read by no pass yet, never active
SOURCES = ("Hyperliquid", "Binance", "Coinbase")
WINDOW_MS = {"1h": 3_600_000, "4h": 4 * 3_600_000, "24h": 24 * 3_600_000, "7d": 168 * 3_600_000}
FUNDING_HOURS = {"%/h": 1, "%/8h": 8, "%/yr": 24 * 365}
#: HYPERLIQUID'S ASSET TYPES, its own words (`perpCategories`); a market of the first DEX unlisted there is Crypto
TYPES = ("All", "Crypto", "Stocks", "Commodities", "Indices", "FX", "Pre-IPO", "Rates")
from openinterests.market.capture import ADMITTED_MS, CATEGORY, category_of  # noqa: E402,F401 — one definition
#: THE BUILDER'S COMPARISONS, its words (Vincent: « autant d'options qu'il y en avait dans le Builder »)
OPS = {"above": "Above", "below": "Below", "at_least": "At least", "at_most": "At most", "between": "Between"}
#: THE PRODUCT'S DEFAULT SET (§0quinquies.1): every column without a filter — a filter is the user's choice
DEFAULT = ({"metric": "oi", "order": "highest", "type": "All"},
           {"metric": "volume_change", "order": "highest", "window": "24h"},
           {"metric": "oi_change", "order": "highest", "window": "24h"},
           {"metric": "funding", "order": "lowest", "window": "%/yr"})
#: MARKETS' THEMES (M2, validated by Vincent on 2026-12-01: « ok pour Markets »; `openinterests-reviews/77-trade-like-
#: a-machine/v2/build/M2/`): four themes, a question each — « What moved, and where is the activity? », « Which way does
#: each market trend, and where is it stretched on 4 hours? », « Where is leverage building, and who pays to hold it? »,
#: « Which way do market orders lean, on spot and on perps? » —, four columns each at most (Vincent, 2026-12-01: « restons
#: à 4 colonnes max »), each column a column's existing fields, changed as any column and reset to its own. « My columns »,
#: Explore and Price × open interest RETIRED (Vincent, 2026-11-30: « pas besoin de garder les colonnes enregsitrées »):
#: their columns are not kept, a profile that names them opens on Overview, its other themes kept (`clean_views`)
#: LEVELS FIRST, OVERVIEW RENAMED MOVERS (framing 93-markets-levels, lot 2b; Vincent, 2026-12-14: « Markets Levels puis
#: Movers »): Markets opens on Levels; a profile that kept « overview » reads it as Movers (`RENAMED_VIEWS`)
VIEWS = (("levels", "Levels"), ("movers", "Movers"), ("trend", "Trend"), ("positioning", "Positioning"),
         ("flows", "Flows"))
VIEW_IDS = tuple(v for v, _ in VIEWS)
FIRST_VIEW = "levels"
RENAMED_VIEWS = {"overview": "movers"}
RETIRED_VIEWS = ("explore", "pxoi", "mine")
#: A THEME'S COLUMNS AT MOST: « + Column » offered only under it (a column removed)
THEME_COLUMNS = 4
#: A LEVEL COLUMN'S CONDITION (framing 93-markets-levels; Vincent, 2026-12-14: « previous day high and low, previous week
#: high and low, previous months high and low […] previous quarter high and low, previous year high and low, current year,
#: current quarter »): the price within a percent of the nearest of its period's highs and lows
#: (`markets_facts.period_levels_of`). ONE PERCENT, EVERY PERIOD (Vincent, 2026-12-14, validation-2c-5/DECISION-2C.md:
#: « a mon avis on passe à 1% pluitot que 3,3% », then « oui »): half a Daily ATR kept xyz:NVDA at « 3.3% over Low », its
#: ATR 7.4 % of its price; measured on Mainnet's 45 markets from $20M, 22 / 11 / 2 / 6 kept. A column may set its own,
#: from `LEVEL_PCT_MIN` to `LEVEL_PCT_MAX`
LEVEL_GROUPS = {"day": ("day",), "week": ("week",), "month": ("month",),
                "qy": ("quarter", "quarter_prev", "year", "year_prev")}
LEVEL_NAMES = {"day": "Previous day", "week": "Previous week", "month": "Previous month", "qy": "Quarter · Year"}
LEVEL_PCT, LEVEL_PCT_MIN, LEVEL_PCT_MAX = "1", D("0.1"), D("10")
#: A LEVEL COLUMN RANKS BY THE SIZE OF ITS MOVE, WHATEVER ITS SIGN (Vincent, 2026-12-14: the traders' « classement »):
#: « largest » first, or « smallest »
ORDERS = ("highest", "lowest", "largest", "smallest")
ORDER_WORDS = {"highest": "Highest first", "lowest": "Lowest first", "largest": "Largest move first",
               "smallest": "Smallest move first"}
FLIP = {"highest": "lowest", "lowest": "highest", "largest": "smallest", "smallest": "largest"}
#: TREND HAS NO TIMEFRAME (decided, Vincent 2026-11-30: « Trend sans choix de timeframe »): each column keeps its own
#: unit, said in its title (« Uptrend · 1D », « Overbought · 4H »); the bar's criteria are read on 24 hours there
FIXED_VIEWS = ("trend",)
#: A TREND COLUMN'S CONDITION (`readings.trend`, the Data tab's Price line): the Daily's trend, « up » or « down »
TREND_UNIT = "1D"
TRENDS = ("up", "down")


from openinterests.market.readings import SPOT_FLOOR  # THE SPOT FLOOR (metrics mandate §0quater.5): one definition
from openinterests.market import readings as _readings

#: A COLUMN OF IDEAS (Trade Ideas mandate §4.2), RETIRED FROM MARKETS (Strategies mandate §6, Vincent 2026-11-14: « le
#: retrait de Trade Ideas de Markets »): neither proposed, offered nor drawn; one a profile kept is read as it was saved —
#: never rewritten nor lost — and set aside, every other column in its place (`view_columns`)
IDEAS, ALL = "ideas", "all"
IDEAS_ALL = {"kind": IDEAS, "strategies": ALL}
#: ITS NAME IN THE RETAIL'S WORD (Vincent, 2026-11-30, 21 h UTC: « Trade Signals » replaces « Trade Ideas »)
TRADE_IDEAS = "Trade Signals"
PLAYBOOK = "/portfolio/playbook/"


def is_ideas(spec: dict) -> bool:
    return (spec or {}).get("kind") == IDEAS


def _rc(words: str) -> dict:
    """AN ANSWER'S COLUMN (Vincent, 2026-11-12: « Spot bid en titre et les metrics en description »; lot 2, fourth
    review: the same synthesis as Data's): Data's words its title, its rule's measures under it."""
    return dict(_readings.answer_column(words), name=words, reading=words)


def _named(name: str, metric: str, order: str, *where, **k) -> dict:
    """A THEME'S COLUMN: its title, its ranked metric and order, its conditions (« Combined with »), its own fields."""
    return {"metric": metric, "order": order, "name": name, **({"where": [dict(c) for c in where]} if where else {}), **k}


def _cond(metric: str, op: str, v, window: "str | None" = None) -> dict:
    return {"metric": metric, "op": op, "v": [str(v)], **({"window": window} if window else {})}


#: FUNDING NOTABLE, THE PRODUCT'S ONE RULE (`readings.FUNDING_HOT_RATE`, Book & funding's): 0.0038 %/h as shown
_HOT = str((Decimal(_readings.FUNDING_HOT_RATE) * 100).quantize(Decimal("0.0001")))
_PROPOSED = {
    #: LEVELS — WHERE IS PRICE AT A LEVEL, AND IS LEVERAGE MOVING THERE? Each period's column, the markets from $20M of
    #: open interest within 1 % of its period's nearest high or low, the largest open interest move first (framing 93)
    "levels": tuple(_named(LEVEL_NAMES[g], "oi_change", "largest", _cond("oi", "at_least", "20M"), window="24h", level=g,
                           pct=LEVEL_PCT) for g in LEVEL_GROUPS),
    #: MOVERS (formerly Overview) — WHAT MOVED, AND WHERE IS THE ACTIVITY? Gainers and Losers, each its sign; the dollars
    #: traded; the product's « Heavy volume » answer (Rel. volume from 2×), its volume under it
    "movers": (_named("Gainers", "price_change", "highest", _cond("price_change", "above", 0)),
                 _named("Losers", "price_change", "lowest", _cond("price_change", "below", 0)),
                 _named("Most traded", "volume_usd", "highest"),
                 _rc("Heavy volume")),
    #: TREND — the Daily's trend of the Data tab (`readings.trend`), the strongest ADX first, its 4H state under it; the
    #: 4H RSI at Wilder's extremes (`readings.OVERBOUGHT`, `OVERSOLD`), the Daily's trend under it
    "trend": (_named("Uptrend · 1D", "adx", "highest", window="1D", trend="up"),
              _named("Downtrend · 1D", "adx", "highest", window="1D", trend="down"),
              _named("Overbought · 4H", "rsi", "highest", _cond("rsi", "at_least", _readings.OVERBOUGHT, "4h"), window="4h"),
              _named("Oversold · 4H", "rsi", "lowest", _cond("rsi", "at_most", _readings.OVERSOLD, "4h"), window="4h")),
    #: POSITIONING — the two answers where open interest rises 2 % and more, the price's change under them; who pays,
    #: from the notable rate, the open interest under it
    "positioning": (_rc("OI rising as price rises"), _rc("OI rising as price falls"),
                    _named("Longs pay", "funding", "highest", _cond("funding", "at_least", _HOT, "%/h"), window="%/yr"),
                    _named("Shorts pay", "funding", "lowest", _cond("funding", "at_most", "-" + _HOT, "%/h"),
                           window="%/yr")),
    #: FLOWS — each venue's CVD as a share of its own volume, from Spot / perps pressure's threshold (`readings.PRESSURE`),
    #: the spot's under its floor never read (`SPOT_FLOOR`); the other venue's share under it (Vincent, 2026-11-30:
    #: « Flows ne doit pas etre ecarte, meme s'il ne couvre pas la totalité »)
    "flows": (_named("Spot buying", "spot_cvd_pct", "highest", _cond("spot_cvd_pct", "at_least", _readings.PRESSURE),
                     SPOT_FLOOR),
              _named("Spot selling", "spot_cvd_pct", "lowest", _cond("spot_cvd_pct", "at_most", -_readings.PRESSURE),
                     SPOT_FLOOR),
              _named("Perps buying", "cvd_perps_pct", "highest", _cond("cvd_perps_pct", "at_least", _readings.PRESSURE)),
              _named("Perps selling", "cvd_perps_pct", "lowest", _cond("cvd_perps_pct", "at_most", -_readings.PRESSURE))),
}
#: A PROFILE THAT NEVER KEPT A FILTER (§0quater.4, A3): 24h and « Volume Perps $ ≥ $1M » — changed and removed as any
#: criterion; its removal kept like any save, never put back. EVERY TYPE (Vincent, 2026-11-21, on the validation page:
#: « pas en crypto, il faut que ce soit sur tous les markets. […] ici on fait une app de trading d'assets digitaux, pas
#: de crypto seulement »): « All », never « Crypto »
#: NO FILTER ACTIVE (Vincent, 2026-11-21, on the validation page: « Aucun filtre actif par défaut. »): « Volume Perps $ ≥
#: $1M » no longer set at the opening — offered, as every criterion, by its chip
#: THE FLOOR, ACTIVE FOR ALL (M2, decided by Vincent on 2026-11-30: « Markets s'ouvre par défaut sur les actifs
#: liquides », « Volume 24h from $5M », always on 24 hours): changed and removed as any criterion; a bar a former code
#: saved — whatever its date (code review of 417617ff) — takes it once (`load`); a bar this code saves is marked
#: (`scope_floor`, `save_scope`) and is the user's
FLOOR = {"metric": "volume_usd", "op": "at_least", "v": ["5M"]}
INITIAL_SCOPE = {"tf": "24h", "types": [], "where": [FLOOR]}
TOP = 50
#: A THEME WITHOUT « ALL » OPENS ON A LIST THAT HOLDS ENOUGH ROWS (M2: Trend opened on 2 rows; framing 107: five)
FILL = 5
MAX_COLUMNS, MAX_CONDITIONS, MAX_NAME = 8, 4, 32
#: MARKETS' GLOBAL FILTERS (cadrage `openinterests-reviews/50-markets-global-filters`, maquettes and D1 – D5 validated by
#: Vincent on 2026-11-09): one scope for every column — the columns' timeframe, the asset types (several at once), the
#: criteria, all to hold; each criterion keeps its own period, never the timeframe's
TIMEFRAMES = ("1h", "4h", "24h", "7d")
MAX_SCOPE = 6
#: AN INDICATOR'S PERIOD IS ITS CANDLES' (TradingView's convention): 24h = 1D, 7d = 1W
CANDLE_WORD = {"24h": "1D", "7d": "1W"}
INDICATORS = ("rsi", "adx", "volatility")
#: THE WINDOWS RETIRED (D1, validated 2026-11-09): a condition kept on one is never carried over to another period with
#: its threshold — it reads as not read until the migration removes it and says so (`scripts/machine/markets_migrate.py`)
RETIRED = ("12h", "30d", "72h")
#: A CAPTURE OLDER THAN THIS IS NOT SHOWN AS CURRENT (D4, validated 2026-11-09): three captures missed
CAPTURE_STALE_MS = 15 * 60_000


class Stale(ValueError):
    """A save naming a version older than the one kept: another page or device changed it since."""
#: A CAPTURE EVERY 5 MINUTES (deploy/openinterests-momentum-capture.timer)
CAPTURE_MS = 5 * 60_000
OI, MARK, FUNDING, DAY_NOTIONAL = 0, 1, 3, 4


# -- the facts ---------------------------------------------------------------------------------------------------

def _d(x) -> "Decimal | None":
    return None if x is None else D(str(x))


def bases(root, capture) -> dict:
    """THE CAPTURES EACH WINDOW BEFORE `capture` (`facts`' `bases`): anchored on the capture's own time, never on the
    render's (audit of 2026-11-21: Markets and the asset page read two open interest changes for one capture) — {}
    without a capture or its time."""
    from openinterests.market import capture as _capture
    t = (capture or {}).get("t_ms")
    return {} if not t else {w: _capture.ctx_at(root, int(t) - ms) for w, ms in WINDOW_MS.items()}


#: A CHANGE IN PERCENT (`figures.change`, one definition with the market reading of Trading Intelligence)
_change = _figures.change


def default_window(metric: str) -> "str | None":
    m = METRICS[metric]
    return m.get("default") or (m["windows"][-1] if m["windows"] else None)


def _price_change(mark, t_ms, prev, base, row: dict, step) -> dict:
    """THE PRICE'S CHANGE IS THE CHANGE OF THE PRICE SHOWN (the served defect of 2026-12-21: on closed hours, up to three
    hours behind the price beside it, xyz:INTC read −0.12 % while it was up): 24h against Hyperliquid's previous day
    price (`prev`), 1h, 4h and 7d against the mark of the capture that window earlier (`base`), the open interest's own.
    An earlier price not read: None, never the hourly pass's figure. NEVER ACROSS A SPLIT: None when the earlier price
    may be older than the split's hour the pass said (`split_ms` of its `row`), or than the price's step between two
    captures (`step`, `capture.STEP`) while the pass has not read that hour (`hours_to`). Neither ages with the row."""
    split, read = ((row.get(k) or {}).get("") for k in ("split_ms", "hours_to"))
    since = max(int(split) + WINDOW_MS["1h"] if split else 0, int(step) if step and int(read or 0) <= int(step) else 0)
    return {w: None if t_ms and int(t_ms) - WINDOW_MS[w] - ADMITTED_MS < since
            else _change(mark, _d(prev) if w == "24h" else base(w, MARK)) for w in METRICS["price_change"]["windows"]}


def facts(capture, bases=None, extra=None, now_ms: "int | None" = None, *, closed_price: bool = False) -> dict:
    """`{coin: {...}}` for every market of `capture`: its mark, its open interest in dollars (contracts × mark), its
    24h volume, its hourly funding, its type; and each window's change — the open interest's against the capture that
    window earlier (`bases`, `{"1h": {coin: values}, …}`, `capture.ctx_at`), the 24h volume's against the capture 24
    hours earlier, the price's as `_price_change` says. A value not read is None, never zero. `closed_price`: the
    price's change on the closed hours instead, the facts pass's (`trade_ideas.Rows`, the strategies' conditions).
    `now_ms` given (D4): a capture older than `CAPTURE_STALE_MS` gives no value at all — neither its own nor the facts
    pass's, its markets' prices being its —, never shown as current; else the facts pass is fresh against now, no
    longer against the capture."""
    ctx = (capture or {}).get("ctx", {})
    stale = is_stale(capture, now_ms)
    prev = (capture or {}).get("prev_day", {})
    cats = (capture or {}).get("categories", {})
    bases = bases or {}
    out, rows = {}, {}
    for coin, v in ctx.items():
        mark, oi_units, vol = _d(v[MARK]), _d(v[OI]), _d(v[DAY_NOTIONAL])
        def base(w, i):
            b = (bases.get(w) or {}).get(coin)
            return _d(b[i]) if b else None
        out[coin] = {
            "mark": mark, "oi": oi_units * mark, "volume": vol, "funding": _d(v[FUNDING]),
            "type": category_of(coin, cats),
            "oi_change": {w: _change(oi_units, base(w, OI)) for w in METRICS["oi_change"]["windows"]},
        }
        got = {} if stale else _facts_of(extra, capture, coin, now_ms)
        change = {} if stale or closed_price else _price_change(
            mark, (capture or {}).get("t_ms"), prev.get(coin), base, ((extra or {}).get("markets") or {}).get(coin) or {},
            ((capture or {}).get("steps") or {}).get(coin))
        rows[coin] = (got, change)
        if stale:
            out[coin].update(oi=None, volume=None, funding=None, type=None,
                             oi_change={w: None for w in METRICS["oi_change"]["windows"]})
    for coin, f in out.items():
        got, change = rows[coin]
        for m in FROM_FACTS:
            f[m] = {w: _d(v) for w, v in (got.get(m) or {}).items()}
        if not closed_price:
            f["price_change"] = change
        #: THE VENUES THE CVD SPOT SUMS, PER WINDOW (framing 83, O74): « Binance spot + Coinbase », « Binance spot »,
        #: « Coinbase » — the facts pass's words, never guessed
        f["spot_cvd_source"] = {w: str(v) for w, v in (got.get("spot_cvd_source") or {}).items()}
        f["spot_cvd_volume"] = {w: _d(v) for w, v in (got.get("spot_cvd_volume") or {}).items()}
        #: BINANCE USDⓈ-M'S VOLUME UNDER ITS CVD, its share's floor (framing 88, C19)
        f["cvd_perps_volume"] = {w: _d(v) for w, v in (got.get("cvd_perps_volume") or {}).items()}
        #: VOL SPOT AGAINST ITS USUAL (framing 88, C13), the Market data column's
        f["spot_volume_x"] = {w: _d(v) for w, v in (got.get("spot_volume_x") or {}).items()}
        #: VOLUME PERPS $ 24H IS HYPERLIQUID'S OWN (dayNtlVlm, every capture), never the candles' estimate
        f["volume_usd"]["24h"] = f["volume"]
        #: THE OTHER SOURCES A COLUMN ASKED (§0quinquies.12)
        f["src"] = {src: {m: {w: _d(v) for w, v in ws.items()} for m, ws in ms.items()}
                    for src, ms in (got.get("src") or {}).items()}
        #: THE SHARE EACH GROUP HOLDS LONG (`oi_levels.held`), never a line past its hour nor beside a price not current
        line = ((extra or {}).get("held") or {}).get(coin)
        at = now_ms if now_ms is not None else (capture or {}).get("t_ms")
        held = (line.get("held") or {}) if line and at and not stale \
            and _oi_levels.state(line, int(at))[0] != _oi_levels.NOT_READ else {}
        f.update({m: D(str(held[g]["long"])) * 100 if held.get(g) else None for m, g in HELD.items()})
        #: THE TREND ON EACH UNIT, THE DATA TAB'S (`readings.trend`): « up », « down », « none », None when not read
        f["trend"] = {u: _readings.trend(f, u) for u in ("1D", "4h")}
        #: EACH LEVEL GROUP'S NEAREST HIGH OR LOW (framing 93): its distance in percent and its words; only from
        #: periods counted on the capture's UTC day (review of 5e3cd4fc: between midnight and the pass at :20, last
        #: hour's « previous day » was the day before), a level the pass could not read leaving its group unknown
        t_cap = (capture or {}).get("t_ms")
        words = period_words(t_cap)
        if not t_cap or (got.get("period_of") or {}).get("") != str(int(t_cap) - int(t_cap) % 86_400_000):
            f["period_high"], f["period_low"] = {}, {}
        unread = tuple(got.get("period_unread") or ())
        f["lvl"] = {g: near_level(f, g, words, unread) for g in LEVEL_GROUPS}
        #: THE GROUPS WHOSE LEVELS ARE NOT KNOWN: a period of theirs unread, or no level read at all; a period the market was
        #: not listed in is no level, not an unread one (`markets_facts.period_levels_of`)
        f["lvl_unread"] = [g for g, ps in LEVEL_GROUPS.items() if not f["period_high"] or any(p in unread for p in ps)]
        #: THE PRICE'S CURVE OF EACH PERIOD (`curves`), none beside a price that is not current
        #: nor over a change not said (a split, a base not read): one rule for both (`_price_change`)
        drawn = {} if stale else ((extra or {}).get("curves") or {}).get(coin) or {}
        f["curve"] = {w: line for w, line in drawn.items() if f["price_change"].get(w) is not None}
    return out


def period_words(t_ms) -> dict:
    """THE WORD BEFORE A LEVEL (« Q4 High », « 2025 Low »): the quarter's and the year's at the capture's UTC day; none
    for yesterday's, last week's, last month's (« High »)."""
    import datetime as dt
    out = {"day": "", "week": "", "month": ""}
    if not t_ms:
        return out
    d = dt.datetime.fromtimestamp(int(t_ms) / 1000, dt.timezone.utc)
    q = (d.month - 1) // 3 + 1
    out.update(quarter=f"Q{q} ", quarter_prev=f"Q{4 if q == 1 else q - 1} ", year=f"{d.year} ", year_prev=f"{d.year - 1} ")
    return out


def near_level(f: dict, group: str, words: dict, unread=()) -> "dict | None":
    """THE NEAREST OF A GROUP'S HIGHS AND LOWS TO THE PRICE: `{"x": distance in percent of the level, as shown, "n":
    « 1.8% under », "l": « High », "p": the price's place in the period's range (`place`)}`; None when the price or every level of the group is not read, or when one of its
    periods is in `unread` (the facts pass's: a split inside it, its last candle not served yet) — the nearest of the
    others could be the farther (review of 5e3cd4fc), never a market said far on part of its levels. A period the market
    was not listed in has no level: the others judge. No ATR needed (Vincent, 2026-12-14: « on passe à 1% »)."""
    mark = f.get("mark")
    if mark is None or any(p in unread for p in LEVEL_GROUPS[group]):
        return None
    best = None
    #: THE LONGER PERIOD NAMES A LEVEL THEY SHARE (product review of 7c42d97a: this year's low made this quarter read
    #: « Q4 Low », the mock-ups « 2026 Low »): the group read from its longest, a tie kept by the first
    for p in reversed(LEVEL_GROUPS[group]):
        for side, key in (("High", "period_high"), ("Low", "period_low")):
            edge = (f.get(key) or {}).get(p)
            if edge is not None and edge > 0 and (best is None or abs(mark - edge) < best[0]):
                best = (abs(mark - edge), (words.get(p) or "") + side, edge, p)
    if best is None:
        return None
    _, label, edge, period = best
    #: THE THRESHOLD JUDGES THE DISTANCE AS SHOWN (`as_shown`'s rule): « 1.0% over » is within 1 %
    dist = abs((mark - edge) / edge * 100).quantize(D("0.1"))
    return {"x": dist, "n": f"{dist}% {'over' if mark >= edge else 'under'}", "l": label,
            "p": place(mark, (f.get("period_low") or {}).get(period), (f.get("period_high") or {}).get(period))}


#: THE RANGE'S DRAWING (framing 107, BUILD-NOTES « Range »): the low at 24 % of its width, the high at 76 %; outside, 24 %
#: of the width is 1 % of the price — one scale for every row
RANGE_END = D("0.24")


def place(mark, low, high) -> "float | None":
    """WHERE THE PRICE STANDS IN A PERIOD'S RANGE, from 0 to 1 of the drawing; None further out than 1 % — the words say it
    — or when either end is not read."""
    if low is None or high is None or not 0 < low < high:
        return None
    if mark > high:
        x = 1 - RANGE_END + (mark / high - 1) * 100 * RANGE_END
    elif mark < low:
        x = RANGE_END - (1 - mark / low) * 100 * RANGE_END
    else:
        x = RANGE_END + (mark - low) / (high - low) * (1 - 2 * RANGE_END)
    if not 0 <= x <= 1:
        #: 1 % JUDGED AS SHOWN, as the lists judge it: « 1.0% over » is in them, and drawn at the end
        edge = high if mark > high else low
        if abs((mark - edge) / edge * 100).quantize(D("0.1")) > 1:
            return None
        x = max(D(0), min(D(1), x))
    return float(x.quantize(D("0.001")))


def late_at(capture) -> "int | None":
    """The instant the capture stops being current (D4): its time plus `CAPTURE_STALE_MS`; None without a time."""
    t = (capture or {}).get("t_ms")
    return int(t) + CAPTURE_STALE_MS if t else None


def is_stale(capture, now_ms: "int | None") -> bool:
    """Is the capture older than `CAPTURE_STALE_MS` at `now_ms` (D4)? Never without a time to judge."""
    t = (capture or {}).get("t_ms")
    return bool(now_ms is not None and t and now_ms - int(t) > CAPTURE_STALE_MS)


#: THE CLOSED HOUR'S ROWS SPOTTING WRITES AND THE FACTS DOCUMENT WITH THEM: moved to Markets' facts pass
#: (`markets_facts`), imported back unchanged, so that the pre-order review's worker reads them without this page module
from openinterests.market import oi_levels as _oi_levels  # noqa: E402

HELD, HELD_FILE = _figures.HELD, _oi_levels.SUMMARY


def with_held(extra, root) -> dict:
    """THE FACTS PASS'S DOCUMENT WITH THE SIDE EACH GROUP OF ACCOUNTS HOLDS (`oi_levels.lines`, framing 110)."""
    return {**(extra or {}), "held": _oi_levels.lines(root)}


from openinterests.market.markets_facts import CLOSED_HOURS, _read, with_closed_hours  # noqa: E402,F401


def _facts_of(extra, capture, coin: str, now_ms: "int | None" = None) -> dict:
    """THE HOURLY FACTS PASS (`strategies.markets_facts`): the values of `coin`, when THEIR time — the market's own
    (`at`), else the document's — is fresh against now (D4), else against the capture; otherwise not read at all."""
    t = now_ms if now_ms is not None else (capture or {}).get("t_ms")
    if not extra or not t:
        return {}
    own = (extra.get("at") or {}).get(coin) if "at" in extra else extra.get("t_ms")
    if own is None or abs(int(t) - int(own)) > FACTS_FRESH_MS:
        return {}
    return (extra.get("markets") or {}).get(coin) or {}


def value(f: dict, metric: str, window: "str | None" = None, source: "str | None" = None) -> "Decimal | None":
    """A market's value for a column, in the column's unit: dollars, a %, Funding's rate in its display unit — on
    `source` when it is not the metric's default (§0quinquies.12): the facts pass's read of it, or None."""
    if source and source != METRICS[metric]["source"]:
        got = (((f.get("src") or {}).get(source) or {}).get(metric) or {})
        if metric == "funding":
            x = got.get("")
            return None if x is None else x * FUNDING_HOURS[window or "%/yr"] * 100
        return got.get("") if metric == "oi" else got.get(window or default_window(metric))
    if metric in ("oi", "volume") or metric in HELD:
        return f.get(metric)
    if metric == "funding":
        return None if f.get("funding") is None else f["funding"] * FUNDING_HOURS[window or "%/yr"] * 100
    return (f.get(metric) or {}).get(window or default_window(metric))


# -- the conditions ----------------------------------------------------------------------------------------------

def number(text) -> "Decimal | None":
    """A typed value: « 50 », « −2.5 », « 300M », « 1.2B », « 800K »; None when it is no number."""
    from openinterests.app.typed import plain
    s = re.fullmatch(r"(.*?)\s*([KMBkmb]?)", str(text or "").strip().replace("−", "-").replace("%", ""), re.S)
    #: THE ONE RULE OF A TYPED NUMBER (`typed.plain`): « 1,5M » is 1.5M, never 15M
    p = plain(s.group(1))
    if p is None:
        return None
    m = re.fullmatch(r"(-?\d+(?:\.\d+)?)\s*([KMBkmb]?)", p + s.group(2))
    if not m:
        return None
    try:
        x = D(m.group(1))
    except InvalidOperation:
        return None
    return x * {"": 1, "K": 10 ** 3, "M": 10 ** 6, "B": 10 ** 9}[m.group(2).upper()]


#: A VALUE AS IT IS SHOWN (lot 2, fifth review: « one rule for every threshold »): `figures.as_shown`, moved there so that
#: Data's questions run without this page module (Trading Intelligence, lot 1); its dollar measures and funding units
MONEY, RATE_UNITS, as_shown = _figures.MONEY, _figures.RATE_UNITS, _figures.as_shown


def holds(x: Decimal, op: str, v) -> bool:
    a = number(v[0])
    if op == "above":
        return x > a
    if op == "below":
        return x < a
    if op == "at_least":
        return x >= a
    if op == "at_most":
        return x <= a
    return a <= x <= number(v[1])


def conditions_of(spec: dict) -> list:
    """A column's conditions, all to hold (AND): its filter, on its own metric and window, then « Combined with »
    (§0quinquies.2) — `(metric, window, op, values)`."""
    out = []
    f = spec.get("filter")
    if f:
        out.append((spec["metric"], spec.get("filter_window", spec.get("window")), f["op"], f["v"]))
    for c in spec.get("where") or ():
        out.append((c["metric"], c.get("window"), c["op"], c["v"]))
    return out


def status(f: dict, spec: dict, *, shown: bool = True) -> str:
    """A MARKET AGAINST A COLUMN (§0quinquies.4): « in » (every condition read and held), « failed » (a condition
    read and not held, whatever is unread), « unknown » (none failed, one not read, or the ranking value not read).
    UNKNOWN is never FLAT, never shown. A column's asset type (« Asset type » among its conditions; formerly Open
    interest $'s alone) keeps only its markets; a type not read is unknown."""
    held = []
    if spec.get("type", "All") != "All":
        held.append(None if not f.get("type") else f["type"] == spec["type"])
    if spec.get("trend"):
        #: THE DAILY'S TREND (M2's Trend): not read is unknown — never « no trend »
        t = (f.get("trend") or {}).get(TREND_UNIT)
        held.append(None if t is None else t == spec["trend"])
    if spec.get("level"):
        #: NEAR ONE OF ITS PERIOD'S HIGHS AND LOWS (framing 93): not read is unknown
        got = (f.get("lvl") or {}).get(spec["level"])
        held.append(None if got is None else got["x"] <= number(spec.get("pct") or LEVEL_PCT))
    for metric, window, op, v in conditions_of(spec):
        #: AS SHOWN for Markets (`as_shown`); a strategy's own judge (`readings.judge`) reads the value itself
        x = as_shown(metric, value(f, metric, window), window) if shown else value(f, metric, window)
        held.append(None if x is None else holds(x, op, v))
    if False in held:
        return "failed"
    if value(f, spec["metric"], spec.get("window"), spec.get("source")) is None or None in held:
        return "unknown"
    return "in"


def tf_window(metric: str, tf: str) -> "str | None":
    """A metric's window at the columns' timeframe: the timeframe itself, an indicator's candles (24h = 1D); none for a
    metric without windows; Funding keeps its unit (its own selector)."""
    if metric == "funding" or not METRICS[metric]["windows"]:
        return None
    if metric == "volatility":
        return "1D"                                     # always on its Daily candles, the order size's measure
    return CANDLE_WORD.get(tf, tf) if metric in INDICATORS else tf


def effective(spec: dict, scope: "dict | None") -> dict:
    """A COLUMN AT THE SCOPE'S TIMEFRAME (D1, Vincent 2026-11-09: « partout pareil »): its window and its conditions'
    the timeframe's — Funding's unit its own; a condition kept on a retired window reads as not read, never at another
    period with its threshold."""
    tf = (scope or {}).get("tf") or "24h"
    out = dict(spec)
    if (scope or {}).get("fixed"):
        #: A THEME WITHOUT A TIMEFRAME (Trend): each column on its own unit, its conditions on theirs
        return out
    if spec["metric"] != "funding" and METRICS[spec["metric"]]["windows"]:
        out["window"] = tf_window(spec["metric"], tf)
        if spec.get("window") in RETIRED and spec.get("filter"):
            out["filter_window"] = "retired"
    if spec.get("where"):
        out["where"] = [c if c["metric"] == "funding" or not METRICS[c["metric"]]["windows"]
                        else dict(c, window="retired" if c.get("window") in RETIRED else tf_window(c["metric"], tf))
                        for c in spec["where"]]
    return out


def crit_window(c: dict, tf: str = "24h") -> "str | None":
    """A global criterion's window: Funding's unit; else the timeframe chosen above (Vincent, 2026-11-09: « ce qui est
    mesuré, c'est en fonction du time frame qui est choisi »), an indicator's in candles."""
    if c["metric"] == "volume_usd":
        #: THE FLOOR'S MEASURE IS ALWAYS 24 HOURS (M2, decided 2026-11-30: « toujours 24 h »; framing 50: « changer d'unité
        #: change ce qu'on lit, jamais quels marchés passent la barre ») — Hyperliquid's own 24h figure, every capture
        return "24h"
    if c["metric"] == "funding":
        #: ITS UNIT AS KEPT — a scope's criterion keeps it as « unit », a column's condition as « window » (lot 2, seventh
        #: review: a column of ideas judged « Funding %/h ≥ 0.01 » in APR)
        return c.get("unit") or c.get("window") or "%/yr"
    return tf_window(c["metric"], tf)


def admit(f: dict, scope: "dict | None", *, cats_read: bool = True) -> str:
    """A MARKET AGAINST THE SCOPE: « in », « failed » (a type or a criterion read and not held decides), « unknown » (none
    failed, one not read). A type is unknown when the market has none (`category_of`): a builder DEX's market Hyperliquid
    did not class, or whose categories were not read at this capture. CATEGORIES UNREAD (2026-11-21, the initial
    « Crypto » — before, no type was judged and a visitor's opening emptied): a market of Hyperliquid's first DEX is
    Crypto, the same rule as when the categories do not list it (`TYPES`), 179 of 179 first-DEX markets on 2026-11-21;
    `cats_read` kept for the callers."""
    unknown = False
    types = (scope or {}).get("types") or []
    if types:
        if not f.get("type"):
            unknown = True
        elif f["type"] not in types:
            return "failed"
    for c in (scope or {}).get("where") or ():
        w = crit_window(c, "24h" if (scope or {}).get("fixed") else (scope or {}).get("tf") or "24h")
        x = as_shown(c["metric"], value(f, c["metric"], w, c.get("source")), w)
        if x is None:
            unknown = True
        elif not holds(x, c["op"], c["v"]):
            return "failed"
    return "unknown" if unknown else "in"


def ranked(table: dict, spec: dict, *, scope: "dict | None" = None, cats_read: bool = True) -> tuple:
    """`(rows, unknown)`: the markets « in » — the scope's first, then the column's —, ranked by the column's metric and
    window (its order), then by name; and, apart, the markets left undetermined — never shown, never counted."""
    rows, unknown = [], []
    spec = effective(spec, scope)
    for coin, f in table.items():
        at = admit(f, scope, cats_read=cats_read)
        if at == "failed":
            continue
        st = status(f, spec)
        if at == "unknown" and st == "in":
            st = "unknown"
        if st == "in":
            rows.append((coin, f))
        elif st == "unknown":
            unknown.append(coin)
    order = spec.get("order", "highest")
    sign = -1 if order in ("highest", "largest") else 1
    size = abs if order in ("largest", "smallest") else (lambda x: x)
    rows.sort(key=lambda x: (sign * size(value(x[1], spec["metric"], spec.get("window"), spec.get("source"))), x[0]))
    return rows, sorted(unknown)


# -- the configuration, kept on the server ---------------------------------------------------------------------------

def _clean_cond(c, *, own: "str | None" = None) -> dict:
    metric = own or c.get("metric")
    if metric not in METRICS:
        raise ValueError(f"unknown metric {metric!r}")
    op = c.get("op")
    if op not in OPS:
        raise ValueError(f"unknown comparison {op!r}")
    v = [str(x).strip() for x in (c.get("v") or [])][: 2 if op == "between" else 1]
    if len(v) != (2 if op == "between" else 1) or any(number(x) is None for x in v):
        raise ValueError("a value is not a number")
    out = {"op": op, "v": v}
    if own is None:
        out["metric"] = metric
        w = c.get("window")
        if METRICS[metric]["windows"]:
            #: A RETIRED WINDOW KEPT AS IT IS (D1): never replaced by another period under the same threshold
            out["window"] = w if w in METRICS[metric]["windows"] or w in RETIRED else default_window(metric)
    return out


def clean(doc) -> dict:
    """The configuration as kept: the columns (`clean_columns`) and the scope (`clean_scope`)."""
    return dict(clean_columns(doc), scope=clean_scope((doc or {}).get("scope")))


def clean_scope(sc) -> dict:
    """THE SCOPE AS KEPT: a timeframe of `TIMEFRAMES`; the asset types, Hyperliquid's, each once, in its order; at most
    `MAX_SCOPE` criteria, each a known metric, a comparison and its numbers, its period for a metric that has windows
    (any of `TIMEFRAMES`, 24h by default), its unit for Funding. Anything else is refused."""
    if sc is None:
        sc = {}
    if not isinstance(sc, dict):
        raise ValueError("a scope is a mapping")
    tf = sc.get("tf") or "24h"
    if tf not in TIMEFRAMES:
        raise ValueError(f"unknown timeframe {tf!r}")
    types = sc.get("types") or []
    if not isinstance(types, list) or any(t not in TYPES[1:] for t in types):
        raise ValueError("unknown asset type")
    where = sc.get("where") or []
    if not isinstance(where, list) or len(where) > MAX_SCOPE:
        raise ValueError(f"at most {MAX_SCOPE} filters")
    out = []
    for c in where:
        if not isinstance(c, dict) or c.get("metric") not in METRICS:
            raise ValueError("a filter without a known metric")
        m = c["metric"]
        x = {"metric": m, **_clean_cond({"op": c.get("op"), "v": c.get("v")}, own=m)}
        if m == "funding":
            if (c.get("unit") or "%/yr") not in FUNDING_HOURS:
                raise ValueError("unknown unit")
            x["unit"] = c.get("unit") or "%/yr"
        #: NO PERIOD OF ITS OWN: the timeframe's (a former page's `win` is dropped)
        out.append(x)
    return {"tf": tf, "types": [t for t in TYPES[1:] if t in types], "where": out}


def clean_columns(doc) -> dict:
    """The columns as kept: each a known metric, a window it has, an order, an optional filter on its own metric, its
    conditions (at most four, AND) and its name — a name only with a condition (Vincent, 2026-11-02: a name only for a
    combined column); and the column the phone shows. Anything else is refused."""
    cols = (doc or {}).get("columns")
    if not isinstance(cols, list) or not 1 <= len(cols) <= MAX_COLUMNS:
        raise ValueError(f"between 1 and {MAX_COLUMNS} columns")
    out = []
    for c in cols:
        if is_ideas(c):
            out.append(_clean_ideas(c))
            continue
        if not isinstance(c, dict) or c.get("metric") not in METRICS:
            raise ValueError("a column without a known metric")
        m = c["metric"]
        col = {"metric": m, "order": c.get("order") if c.get("order") in ORDERS else "highest"}
        wins = METRICS[m]["windows"]
        if wins:
            #: A RETIRED WINDOW KEPT (D1): its filter never judged at another period with its threshold
            col["window"] = c.get("window") if c.get("window") in wins or c.get("window") in RETIRED else default_window(m)
        #: A COLUMN'S ASSET TYPE (« Asset type » among its conditions, any metric; formerly Open interest $'s)
        if c.get("type") in TYPES[1:]:
            col["type"] = c["type"]
        elif m == "oi":
            col["type"] = "All"
        #: A TREND COLUMN'S CONDITION (M2's Trend: « Uptrend · 1D »), any metric
        if c.get("trend") in TRENDS:
            col["trend"] = c["trend"]
        #: A LEVEL COLUMN'S CONDITION (framing 93): its group and its percent of the level, from 0.1 to 10, the comma a
        #: point; A COLUMN SAVED WITH THE FORMER SHARE OF THE DAILY ATR (`atr`) is read at 1 %, the share dropped, never
        #: refused (Vincent, 2026-12-14: « on passe à 1% »)
        if c.get("level") in LEVEL_GROUPS:
            said = str(c.get("pct") or LEVEL_PCT).strip().replace(",", ".").rstrip("%").strip()
            share = number(said)
            if share is None or not LEVEL_PCT_MIN <= share <= LEVEL_PCT_MAX:
                raise ValueError(f"a level's distance is {LEVEL_PCT_MIN}% to {LEVEL_PCT_MAX}%")
            col["level"], col["pct"] = c["level"], said
        src = c.get("source")
        if src and src != METRICS[m]["source"]:
            if src not in METRICS[m]["sources"]:
                raise ValueError(f"{METRICS[m]['name']} is not read on {src}")
            col["source"] = src
        if c.get("filter"):
            col["filter"] = _clean_cond(c["filter"], own=m)
        where = [_clean_cond(x) for x in (c.get("where") or [])]
        if len(where) > MAX_CONDITIONS:
            raise ValueError(f"at most {MAX_CONDITIONS} conditions")
        if where:
            col["where"] = where
        #: ANY COLUMN NAMED (Vincent's test, 2026-11-03: « on ne peut pas renommer cette colonne »), combined or not
        name = " ".join(str(c.get("name") or "").split())[:MAX_NAME]
        if name:
            col["name"] = name
        #: A READING'S COLUMN keeps its reading while it is that reading — its metric, its order, its conditions —: its
        #: measures said under its name (§4.1); changed, it is a column like any other
        r = c.get("reading")
        if r in _readings.FORMER and _same_reading(col, r, _readings.column(r)):
            #: A NAMED SETUP SAVED UNCHANGED opens as the answer that says it — its title the answer's only when the
            #: user kept the setup's name; a name of their own stays (lot 2, fifth review)
            own, saved = col.get("name"), col
            col = clean_columns({"columns": [_rc(_readings.FORMER[r])]})["columns"][0]
            if own and own != r:
                col["name"] = own
            #: ITS PERIOD AND ITS ORDER KEPT (Codex on a053415b: « Long build-up » saved on 7d, lowest, came back 24h,
            #: highest) — the user's settings, never reset by the migration
            for k in ("window", "order"):
                if saved.get(k) is not None:
                    col[k] = saved[k]
        elif r in _readings.ANSWERS and _same_reading(col, r, _readings.answer_column(r)):
            col["reading"] = r
        elif not _named_well(col, r):
            #: A PRODUCT'S NAME THAT NO LONGER SAYS THE LIST (code review of 417617ff: « Uptrend · 1D » listing downtrends;
            #: « Heavy volume » from 1×) gives way to its rule — ≤ 32 characters — or its metric's
            rule = rule_text(col)
            if rule and len(rule) <= MAX_NAME:
                col["name"] = rule
            else:
                del col["name"]
        out.append(col)
    phone = (doc or {}).get("phone", 0)
    return {"columns": out, "phone": phone if isinstance(phone, int) and 0 <= phone < len(out) else 0}


def _same_reading(col: dict, name: str, want: dict) -> bool:
    """Is the column still the reading: its metric and its conditions — THE ORDER IS NOT PART OF IT (lot 2, sixth
    review: sorting an answer's column kept it that answer)."""
    cond = lambda xs: [(x["metric"], x["op"], list(x["v"])) for x in xs]          # noqa: E731
    return col["metric"] == want["metric"] and not col.get("filter") and not col.get("trend") and not col.get("level") \
        and cond(col.get("where") or []) == cond(want["where"]) and col.get("type", "All") == "All"


def _strict(kept: dict, want: dict) -> bool:
    """Does a condition ask at least what `want` asks, on the same metric and window?"""
    def bounds(c):
        k = FUNDING_HOURS.get(c.get("window") or c.get("unit") or "%/yr", 1) if c["metric"] == "funding" else 1
        v, op = [number(x) / k for x in c["v"]], c["op"]
        return (v[0] if op in ("above", "at_least", "between") else None,
                v[-1] if op in ("below", "at_most", "between") else None)
    (lo, hi), (wlo, whi) = bounds(kept), bounds(want)
    #: A RATE SAID PER YEAR IS ROUNDED TO ITS TENTH (0.0038 %/h, « 33.3% »): the same threshold, never a looser one
    slack = D("0.00001") if want["metric"] == "funding" else D(0)
    return (kept["metric"] == want["metric"] and (wlo is None or (lo is not None and lo >= wlo - slack))
            and (whi is None or (hi is not None and hi <= whi + slack)))


def _named_well(col: dict, reading: "str | None" = None) -> bool:
    """DOES A PRODUCT'S NAME STILL SAY ITS LIST (framing 107: a condition changed from its pill never renames « Prev day »)?
    Its trend, its level and what the name asserts are held: a reading, every condition of it; another list, those on the
    metric it ranks; one without any, its metric. A name of the user's own is always theirs."""
    name = col.get("name")
    if not name:
        return True
    if name == reading and reading in _readings.FORMER:
        return False                                    # a setup's former name, said by no page now
    r = name if name in _readings.ANSWERS else None
    want = _readings.answer_column(r) if r else _THEME_COLUMNS.get(name)
    if want is None:
        return True
    if col.get("trend") != want.get("trend") or col.get("level") != want.get("level"):
        return bool(r) and not col.get("trend") and _asserts(col, want, True)
    return _asserts(col, want, bool(r))


def _asserts(col: dict, want: dict, whole: bool) -> bool:
    asked = [c for c in want.get("where") or () if whole or c["metric"] == want["metric"]]
    held = (col.get("where") or []) + ([dict(col["filter"], metric=col["metric"], window=col.get("window"))]
                                       if col.get("filter") else [])
    if not asked:
        return bool(want.get("level")) or col["metric"] == want["metric"]
    return all(any(_strict(c, w) for c in held) for w in asked)


def _clean_ideas(c: dict) -> dict:
    """A COLUMN OF IDEAS AS KEPT (§4.2): every active strategy's or the strategies named (ids), newest or oldest first,
    its conditions (« Combined with », AND) and its name."""
    st = c.get("strategies", ALL)
    if st != ALL and not (isinstance(st, list) and st and len(st) <= MAX_COLUMNS
                          and all(isinstance(x, str) and re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", x) for x in st)):
        raise ValueError("a column of ideas names its strategies")
    col = {"kind": IDEAS, "strategies": ALL if st == ALL else list(dict.fromkeys(st)),
           "order": "oldest" if c.get("order") == "oldest" else "newest"}
    where = [_clean_cond(x) for x in (c.get("where") or [])]
    if len(where) > MAX_CONDITIONS:
        raise ValueError(f"at most {MAX_CONDITIONS} conditions")
    if where:
        col["where"] = where
    name = " ".join(str(c.get("name") or "").split())[:MAX_NAME]
    if name:
        col["name"] = name
    return col


#: THE THEMES' OWN LISTS, by the name each is saved under (not the readings')
_THEME_COLUMNS: dict = {}
#: THE PROPOSED VIEWS AS A COLUMN IS KEPT: each column's window its metric's default, a condition's its metric's
PROPOSED = {k: tuple(clean_columns({"columns": list(v)})["columns"]) for k, v in _PROPOSED.items()}


_THEME_COLUMNS.update({c["name"]: c for cols in PROPOSED.values() for c in cols if c.get("name") and not c.get("reading")})


def default() -> dict:
    """A PROFILE THAT KEPT NOTHING, A VISITOR INCLUDED: Overview, the floor (`INITIAL_SCOPE`); `columns`, the former default
    set, kept for the callers that read one — « My columns » is retired (M2)."""
    return {"columns": [dict(c) for c in DEFAULT], "phone": 0, "mine": False, "view": FIRST_VIEW, "custom": {},
            "scope": json.loads(json.dumps(INITIAL_SCOPE))}


def clean_views(doc, *, strict: bool = False) -> dict:
    """THE THEMES AS KEPT: the active one, one of `VIEWS` — a retired view's (`RETIRED_VIEWS`) opens Overview —; the themes
    the user changed, each its columns as a column is kept (`clean_columns`). A RETIRED VIEW'S COLUMNS ARE NOT KEPT
    (Vincent, 2026-11-30: « pas besoin de garder les colonnes enregsitrées »), never a refusal of the others; a theme's
    columns that no longer read are set aside alone. Anything else is refused. `strict` (a save, `save_views`): a retired
    view or a column that does not read is refused, never kept."""
    if isinstance(doc, dict):
        #: OVERVIEW IS MOVERS (framing 93): its choice and its columns kept under the new name
        doc = dict(doc, view=RENAMED_VIEWS.get(doc.get("view"), doc.get("view")),
                   custom={RENAMED_VIEWS.get(k, k): v for k, v in (doc.get("custom") or {}).items()}
                   if isinstance(doc.get("custom") or {}, dict) else doc.get("custom"))
    if not isinstance(doc, dict) or doc.get("view") not in VIEW_IDS + (() if strict else RETIRED_VIEWS):
        raise ValueError("unknown view")
    custom = doc.get("custom") or {}
    if not isinstance(custom, dict) or any(k not in PROPOSED and (strict or k not in RETIRED_VIEWS) for k in custom):
        raise ValueError("unknown view")
    kept = {}
    for k, v in custom.items():
        if k not in PROPOSED:
            continue
        try:
            kept[k] = {"columns": clean_columns(v)["columns"]}
        except (ValueError, TypeError, AttributeError):
            if strict:
                raise
            continue
    return {"view": doc["view"] if doc["view"] in VIEW_IDS else FIRST_VIEW, "custom": kept}


def saved_columns(config: dict) -> list:
    """THE ACTIVE THEME'S COLUMNS AS SAVED: as the user changed them, else as the product proposes them."""
    view = (config or {}).get("view")
    view = view if view in VIEW_IDS else FIRST_VIEW
    got = ((config or {}).get("custom") or {}).get(view)
    return [dict(c) for c in (got["columns"] if got else PROPOSED[view])]


def view_columns(config: dict) -> list:
    """THE ACTIVE THEME'S COLUMNS, each at its saved place — a kept `?from=<n>` names the column it named —; a column of
    ideas set aside (Strategies mandate §6), the theme's first other column read at its place; ideas alone, none."""
    cols = saved_columns(config)
    first = next((c for c in cols if not is_ideas(c)), None)
    return [] if first is None else [dict(first) if is_ideas(c) else c for c in cols]


def scope_of(config: dict) -> dict:
    """THE SCOPE THE ACTIVE THEME RANKS IN: the bar's; in a theme without a timeframe (`FIXED_VIEWS`), its columns on
    their own units and its criteria on 24 hours (`effective`, `admit`)."""
    sc = dict((config or {}).get("scope") or INITIAL_SCOPE)
    if (config or {}).get("view") in FIXED_VIEWS:
        sc["fixed"] = True
    return sc


def market_visit(query: dict) -> "tuple | None":
    """The Markets context carried to an asset: a known theme and a canonical list of types, empty for Overall."""
    view = (query.get("theme") or [None])[0]
    if view not in VIEW_IDS:
        return None
    requested = query.get("type", [])
    return view, tuple(t for t in TYPES[1:] if t in requested)


def visit_query(visit: "tuple | None") -> str:
    if visit is None:
        return ""
    view, types = visit
    return "&" + urlencode([("theme", view), *(("type", t) for t in types)])


def _kept(root) -> "dict | None":
    from openinterests.account import profile
    try:
        m = (profile._doc(root) or {}).get("markets")
    except (ValueError, TypeError, AttributeError, OSError):
        return None
    return m if isinstance(m, dict) else None


def load(root) -> dict:
    """The user's themes and scope as kept in `profile.json`, each with its version (`views_v`, `scope_v`) when one is
    kept; the product's default where nothing is kept or what is kept no longer reads — each part on its own. « My
    columns » kept (`columns`) is no longer read (M2): the profile opens on its theme."""
    out, m = default(), _kept(root)
    if m is None:
        return out
    if m.get("set_at_ms") is not None:
        out["v"] = m["set_at_ms"]
    #: A FILTER EVER KEPT IS NEVER TOUCHED (§0quater.4) — but the floor, decided for all (M2), joins a bar kept before it,
    #: once: a bar saved since is the user's
    try:
        if m.get("scope_set_at_ms") is not None or m.get("scope") is not None:
            out["scope"] = clean_scope(m.get("scope"))
            if not m.get("scope_floor") and not any(
                    c["metric"] == FLOOR["metric"] for c in out["scope"]["where"]) \
                    and len(out["scope"]["where"]) < MAX_SCOPE:
                out["scope"]["where"].insert(0, dict(FLOOR, v=list(FLOOR["v"])))
        if m.get("scope_set_at_ms") is not None:
            out["scope_v"] = m["scope_set_at_ms"]
    except (ValueError, TypeError, AttributeError):
        pass
    try:
        if m.get("views") is not None:
            out.update(clean_views(m["views"]))
        if m.get("views_set_at_ms") is not None:
            out["views_v"] = m["views_set_at_ms"]
    except (ValueError, TypeError, AttributeError):
        pass
    return out


def _write(root, change, *, version_key: str, base) -> dict:
    """ONE SAVE AT A TIME (verification-contradictoire): the desk serves requests in threads — two saves reading the
    same version at once would both pass the check, the second erasing the first; `profile.json`'s one lock
    (Portfolio mandate §1.5), the capital's, the risk's and Notifications' writes held off too."""
    from openinterests.account import profile
    with profile.locked(root):
        return _write_locked(root, change, version_key=version_key, base=base)


def _write_locked(root, change, *, version_key: str, base) -> dict:
    """One part of `profile.json`'s `markets` written, the rest kept: refused (`Stale`) when the version it was built
    on (`base`) is not the one kept — another page or device changed it since (independent review of v1); a kept block
    that no longer reads is set aside (`markets_unreadable`), never overwritten silently; a profile that is not read
    refuses (`profile.Unread`), nothing written."""
    from pathlib import Path
    from openinterests.account import profile
    whole = profile.to_write(root)
    m = whole.get("markets") if isinstance(whole.get("markets"), dict) else None
    kept = (m or {}).get(version_key)
    if kept is not None and base != kept:
        raise Stale("changed elsewhere")
    new, block = dict(whole), {}
    if m is not None:
        #: EACH PART KEPT AS IT IS, ONE ABSENT NEVER « UNREADABLE » (a profile that kept views before any column)
        for keys, check in ((("columns", "phone", "set_at_ms"), clean_columns), (("scope", "scope_set_at_ms", "scope_floor"),
                            lambda x: clean_scope(x.get("scope"))), (("views", "views_set_at_ms"),
                                                                     lambda x: clean_views(x.get("views")))):
            if keys[0] not in m:
                continue
            try:
                check(m)
                block.update({k: m[k] for k in keys if k in m})
            except (ValueError, TypeError, AttributeError):
                new["markets_unreadable"] = m
    #: A VERSION ALWAYS NEWER than the one kept, two saves in the same millisecond included
    change = dict(change, **{version_key: max(int(change[version_key]), int(kept or 0) + 1)})
    new["markets"] = {**block, **change}
    profile._atomic(profile.profile_path(root), new)
    return load(root)


def migrate(doc: dict) -> tuple:
    """THE COLUMNS TO THE ONE TIMEFRAME (D1, lot L3): `(columns, report)`. A column's or a condition's threshold set on
    another period than the timeframe's (24h, the default) is removed and said — never carried over to another period;
    a column's own period becomes the timeframe's, said too; Open interest $'s type stays, as its « Asset type »
    condition. Pure: `scripts/machine/markets_migrate.py` reads it dry first, then writes it with its version."""
    tf = ((doc or {}).get("scope") or {}).get("tf") or "24h"
    cols, said = [], []
    for c in (doc or {}).get("columns") or []:
        c, m = dict(c), c["metric"]
        name = c.get("name") or METRICS[m]["name"]
        at = tf_window(m, tf)
        if at is not None and c.get("window") != at:
            if c.get("filter"):
                said.append(f"{name}: filter {OPS[c['filter']['op']].lower()} {' – '.join(c['filter']['v'])} "
                            f"on {c.get('window')} removed")
                del c["filter"]
            said.append(f"{name}: {c.get('window')} → {at}, the timeframe's")
            c["window"] = at
        #: A COLUMN'S ASSET TYPE SAID (independent review of L3): no longer in its header, now among its conditions
        if c.get("type") in TYPES[1:]:
            said.append(f"{name}: asset type {c['type']} kept, now among its conditions")
        kept = []
        for w in c.get("where") or []:
            wat = tf_window(w["metric"], tf)
            if wat is not None and w.get("window") != wat:
                said.append(f"{name}: condition {METRICS[w['metric']]['name']} {OPS[w['op']].lower()} {' – '.join(w['v'])} "
                            f"on {w.get('window')} removed")
                continue
            kept.append(w)
        if kept:
            c["where"] = kept
        else:
            c.pop("where", None)
        cols.append(c)
    return {"columns": cols, "phone": (doc or {}).get("phone", 0)}, said


def save(root, doc, *, at_ms: int) -> dict:
    """Keep the columns in `profile.json`, beside the scope and the other settings, nowhere else; refused unread, or
    built on an older version (`doc["v"]`). A save naming views (`custom`) keeps them instead (`save_views`): one route,
    the desk's, unchanged."""
    if isinstance(doc, dict) and "custom" in doc:
        return save_views(root, doc, at_ms=at_ms)
    if isinstance(doc, dict) and "view" in doc and "columns" not in doc:
        return save_view(root, doc["view"])
    got = clean_columns(doc)
    return _write(root, dict(got, set_at_ms=int(at_ms)), version_key="set_at_ms", base=(doc or {}).get("v"))


def save_views(root, doc, *, at_ms: int) -> dict:
    """Keep the active view and the proposed views changed, beside the columns, never touching them; refused unread, or
    built on an older version (`doc["views_v"]`) — two devices never overwrite each other."""
    got = clean_views(doc, strict=True)
    return _write(root, {"views": got, "views_set_at_ms": int(at_ms)}, version_key="views_set_at_ms",
                  base=doc.get("views_v"))


def save_view(root, view) -> dict:
    """THE VIEW CHOSEN, NAVIGATION (independent review before UX-M2): kept for the next opening, the last chosen on any
    device winning — never refused as older, never bumping the version of the proposed views changed, never touching
    them nor « My columns »; an open page keeps the view it shows (`SCRIPT`, `adopt`)."""
    view = RENAMED_VIEWS.get(view, view)
    if view not in VIEW_IDS:
        raise ValueError("unknown view")
    from pathlib import Path
    from openinterests.account import profile
    with profile.locked(root):
        whole = profile.to_write(root)                      # a profile not read refuses, nothing written
        m = whole.get("markets") if isinstance(whole.get("markets"), dict) else {}
        try:
            got = clean_views(m["views"]) if m.get("views") is not None else {"custom": {}}
        except (ValueError, TypeError, AttributeError):
            got = {"custom": {}}
        new = dict(whole, markets=dict(m, views=dict(got, view=view)))
        profile._atomic(profile.profile_path(root), new)
    return load(root)


def save_scope(root, sc, *, at_ms: int) -> dict:
    """Keep the scope in `profile.json`, beside the columns; refused unread, or built on an older version (`sc["v"]`)."""
    got = clean_scope({k: v for k, v in (sc or {}).items() if k != "v"} if isinstance(sc, dict) else sc)
    return _write(root, {"scope": got, "scope_set_at_ms": int(at_ms), "scope_floor": True}, version_key="scope_set_at_ms",
                  base=(sc or {}).get("v") if isinstance(sc, dict) else None)


# -- the page ------------------------------------------------------------------------------------------------------

#: « 7.8% », « −13.1% » (`figures.pct`)
pct = _figures.pct


def value_text(metric: str, x, window: "str | None" = None) -> str:
    if metric in HELD:
        return _figures.side_text(x)
    if metric == "volume_x":
        #: « 1.4× », « 434× »: a ratio, one decimal under 100 (`figures.ratio_text`, Data's « N× the usual » too)
        return _figures.ratio_text(x)
    if metric in ("oi", "volume", "volume_usd", "volume_spot"):
        return ui.money_short(x)
    if metric in ("spot_cvd", "cvd_perps"):
        return ("+" if x > 0 else "−" if x < 0 else "") + ui.money_short(abs(x))
    if metric in ("rsi", "adx"):
        return f"{D(str(x)).quantize(D('0.1'))}"
    if metric == "funding" and window in RATE_UNITS:
        q = as_shown(metric, x, window)
        return f'{"−" if q < 0 else ""}{abs(q)}%'
    #: A VALUE TOO SMALL FOR ONE DECIMAL KEEPS ITS SIGN (independent review: « OI 0.0% » under « Open interest % > 0 »):
    #: two decimals; ROUNDED TO 0.00 %, NO DIRECTION (lot 2, sixth review): « 0.00% », as the thresholds judge it
    q = D(str(x)).quantize(D("0.1"))
    small = q == 0 and x != 0
    if small:
        q = D(str(x)).quantize(D("0.01"))
        if q == 0:
            return "0.00%"
    said = f"{abs(q)}%"
    if metric in ("spot_cvd_pct", "cvd_perps_pct"):
        return ("+" if x > 0 else "−" if x < 0 else "") + said if small else ("+" if x > 0 else "") + pct(x)
    if metric in ("funding", "volatility"):
        return pct(x)
    #: SIGNED, NEVER AN ARROW (Vincent, 2026-11-14: « les variations signées partout (« −3.2% », « +3.2% »), plutôt que
    #: les flèches »): « −3.2% », « +0.04% », « 0.0% » — the product's own signed percent, `q` already at its places
    return ui.signed_pct(q, "0.01" if small else "0.1")


#: THE BIG FIGURE ALONE (Vincent, 2026-12-01, on « Spot CVD +3.0% » under CVD Spot %: « pourquoi tu affiche le metric
#: ici ? on le sait puisque c'est le nom de la colonne. On veut juste le chiffre. C'est un basique de l'ergonomie » —
#: replacing his 2026-11-21 « OI +38.7% »): no measure's word before any column's figure, the column's title says it, nor
#: Funding's unit after it, its header's chip says it (« %/yr »). A combined column's second line, another measure, keeps
#: its word
FIGURE_WORD: dict = {}


def figure_text(metric: str, x, window: "str | None" = None) -> str:
    """A COLUMN'S BIG FIGURE: « +12.5% », « +25.5% », « 8.8% », « 258× » — the figure alone (`FIGURE_WORD`)."""
    return value_text(metric, x, window)


def tone(metric: str, x) -> str:
    if metric in ("oi", "volume", "volume_usd", "volume_spot", "volume_x", *INDICATORS) or x is None or x == 0:
        return ""
    return " pos" if x > 0 else " neg"


def title(spec: dict) -> str:
    """A column's title: its name if it has one, else its metric's (§0quinquies.3); a column of ideas « Trade Ideas »."""
    if is_ideas(spec):
        return spec.get("name") or TRADE_IDEAS
    return spec.get("name") or METRICS[spec["metric"]]["name"]


#: A CONDITION'S SIGN, as the bar's chips write it
#: A TREND IN A RULE
TREND_WORDS = {"up": "Uptrend 1D", "down": "Downtrend 1D"}
#: IN WORDS (« chiffre exact ou rien », M2: never « ≥ » before a figure), as the bar's chips
SYMBOL = {"above": "above", "below": "below", "at_least": "from", "at_most": "up to"}
#: THE METRICS A PERIOD CHANGES THE SIZE OF: their threshold says its period (« Volume Spot $ 24h ≥ $1M », §1.5)
SUMS = ("volume_usd", "volume_spot", "spot_cvd", "cvd_perps")


def cond_text(c: dict) -> str:
    """A condition in clear: « Price % < 0 », « Volume Spot $ 24h ≥ $1M » — a sum's threshold with its period."""
    from . import markets_filters as mf
    m = c["metric"]
    amt = (lambda t: "0" if number(t) == 0 else mf.amount(m, t))
    said = (f"{amt(c['v'][0])}–{amt(c['v'][1])}" if c["op"] == "between" else f"{SYMBOL[c['op']]} {amt(c['v'][0])}")
    w = c.get("window") if m in SUMS and any(number(x) for x in c["v"]) else None
    if m == "funding":
        #: FUNDING'S UNIT SAID, as the filter bar says it (« Funding rate %/h ≥ 0.01% »; seventh review)
        return f"Funding rate {c.get('window') or c.get('unit') or '%/yr'} {said}"
    return f"{METRICS[m]['name']}{' ' + w if w else ''} {said}"


def rule_text(spec: dict) -> "str | None":
    """A LIST'S RULE, its name when a change made the product's untrue (§1.5): its asset type, its
    conditions in clear — never its venue, behind the ⓘ (Vincent, 2026-12-01); None for a column of one metric. A READING'S COLUMN, its measures
    (« Price ↓ · OI ↑ », Trade Ideas mandate §4.1); a column of ideas, its conditions alone."""
    if spec.get("reading"):
        return _readings.ANSWER_FACTS[spec["reading"]]
    if is_ideas(spec):
        return " · ".join(cond_text(c) for c in spec.get("where") or ()) or None
    parts = (([spec["type"]] if spec.get("type", "All") != "All" else [])
             + ([TREND_WORDS[spec["trend"]]] if spec.get("trend") in TRENDS else [])
             + ([level_rule(spec)] if spec.get("level") in LEVEL_GROUPS else [])
             + [cond_text(c) for c in spec.get("where") or ()])
    if not parts:
        return None
    #: NO VENUE IN CLEAR (Vincent, 2026-12-01: « cache les toujours derrière des i »): the editor and the ⓘ say it
    return " · ".join(parts)


def level_rule(spec: dict) -> str:
    """« Previous day within 1% »: a level column's condition in clear (framing 93)."""
    return f'{LEVEL_NAMES[spec["level"]]} within {spec.get("pct") or LEVEL_PCT}%'


def tag(words: str) -> str:
    """A MARKET'S STATE AS A TAG beside its name (« Long », « Short », « On the book »); a short's in red, an order's
    grey, as on Positions."""
    #: ONE PILL FOR A SIDE IN THE APP (Vincent, 2026-11-10: Markets' tag as Positions'): Positions' own
    words = ui.said(words)
    cls = {"Short": "pill side short"}.get(words, "pill side")
    return f'<span class="{cls}">{h(words)}</span>' if words else ""


# -- the table (framing 107, `openinterests-reviews/107-app-pages`, validated by Vincent on 2026-12-22) ---------------

#: ONE NAME PER FIGURE, everywhere (BUILD-NOTES, « Names of figures »)
FIGURES = {"price_change": "Change", "rsi": "RSI", "adx": "ADX", "volatility": "Volatility", "volume_usd": "Volume",
           "volume_x": "Rel. volume", "volume_change": "Volume %", "volume_spot": "Volume spot",
           "spot_volume_change": "Volume spot %", "oi": "Open interest", "oi_change": "OI %", "funding": "Funding APR",
           "spot_cvd": "CVD spot $", "cvd_perps": "CVD perps $", "spot_cvd_pct": "CVD spot %", "cvd_perps_pct": "CVD perps %",
           "top_long": "Top traders", "whales_long": "Whales", "retail_long": "Retail", "level": "Level"}
#: ITS WORD ON A PHONE'S SECOND LINE
SHORT = {"volume_usd": "Vol", "oi": "OI", "oi_change": "OI", "funding": "APR", "volume_x": "Rel. vol",
         "spot_cvd_pct": "CVD spot", "cvd_perps_pct": "CVD perps"}
#: THE LISTS' NAMES AS SHOWN: the saved name never changes (BUILD-NOTES: « Renamed lists are display names »), a name the
#: user typed is his
SAY = {"Previous day": "Prev day", "Previous week": "Prev week", "Previous month": "Prev month",
       "Quarter · Year": "Quarter, year", "Uptrend · 1D": "Uptrend 1d", "Downtrend · 1D": "Downtrend 1d",
       "Overbought · 4H": "Overbought 4h", "Oversold · 4H": "Oversold 4h", "OI rising as price rises": "New longs",
       "OI rising as price falls": "New shorts", "OI falling as price rises": "Short covering",
       "OI falling as price falls": "Long liquidation"}
#: A LEVEL'S PERIOD IN WORDS, a quarter's and a year's said by the level itself (`period_words`)
PERIODS = {"day": "Prev day", "week": "Prev week", "month": "Prev month"}
#: « ALL », A VIEW OF THE THEME'S LISTS, never a saved one: Levels' every list, Movers' every market
ALL_LISTS = {"levels": {"metric": "oi_change", "order": "largest"}, "movers": {"metric": "price_change", "order": "largest"}}
#: THE FIGURES WRITTEN IN GREEN AND RED
TONED = ("price_change", "oi_change", "spot_cvd", "cvd_perps", "spot_cvd_pct", "cvd_perps_pct", "spot_volume_change")
#: THE TABLE'S COLUMNS, `(class, head, metric, what it draws)`: both ends the same for every list, the middle the theme's
ENDS = ((("m-mk", "Market", None, "market"), ("m-px", "Price", None, "price"), ("m-ch", "", "price_change", "")),
        (("m-vo", "", "volume_usd", ""), ("m-oi", "", "oi", ""), ("m-oc", "", "oi_change", ""), ("m-fd", "", "funding", "")))
ZONES = {
    "levels": (("m-lv", "Level", "level", "level"), ("m-dr m-rg", "", None, "range")),
    "movers": (("m-dr m-cv", "", None, "curve"), ("m-rv", "", "volume_x", "")),
    "trend": (("m-t1", "Trend 1d", None, "1D"), ("m-ax", "", "adx", ""), ("m-t4", "Trend 4h", None, "4h"),
              ("m-rs", "", "rsi", ""), ("m-dr m-ga", "", None, "gauge")),
    "positioning": (("m-sd m-tt", "", "top_long", "split"), ("m-sd m-rt", "", "retail_long", "split"),
                    ("m-dr m-cv mo", "", None, "curve")),
    "flows": (("m-cs", "", "spot_cvd_pct", ""), ("m-dr m-fs", "", "spot_cvd_pct", "flow"), ("m-cp", "", "cvd_perps_pct", ""),
              ("m-dr m-fp", "", "cvd_perps_pct", "flow"),
              ("m-dr m-cv mo", "", None, "curve"))}
#: A TREND'S OWN CANDLES (`FIXED_VIEWS`): the RSI's four hours, the ADX's day
FIXED_UNITS = {"rsi": "4h", "adx": "1D"}
#: A PLACEHOLDER'S ROWS while nothing is read
WAIT_ROWS = 14
NA = '<span class="na">N/A</span>'
NO_MATCH = 'No market matches<button type="button" class="mbtn" data-g="clear">Clear filters</button>'


def _icon(path: str) -> str:
    return f'<svg class="mi" viewBox="0 0 24 24" aria-hidden="true"><path d="{path}"/></svg>'


ICONS = {"chev": _icon("M7 10l5 5 5-5"), "chevr": _icon("M10 7l5 5-5 5"), "chevl": _icon("M14 7l-5 5 5 5"),
         "plus": _icon("M12 5.5v13M5.5 12h13"), "x": _icon("M7 7l10 10M17 7L7 17"), "check": _icon("M5.5 12.5l4.2 4.2L18.5 8"),
         "filter": _icon("M4 7h16M7 12h10M10 17h4"), "sort": _icon("M12 5v14M6 13l6 6 6-6"),
         "info": '<svg class="mi" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="8.5"/>'
                 '<path d="M12 11v5.2M12 7.8v.1"/></svg>',
         "pencil": _icon("M4.5 19.5l1-4.5L16 4.5l3.5 3.5L9 18.5zM13.5 7l3.5 3.5"), "undo": _icon("M8.5 5L4.5 9l4 4M4.5 9H14a5 5 0 010 10H9"),
         "trash": _icon("M4.5 7h15M9.5 7V4.5h5V7M6.5 7l1 12.5h9l1-12.5M10 10.5v6M14 10.5v6")}


def list_name(spec: dict) -> str:
    """A list's name as shown: its saved name in the product's words (`SAY`), else its figure's."""
    return SAY.get(spec.get("name"), spec.get("name")) or FIGURES[spec["metric"]]


def figure_window(metric: str, scope: dict, spec: "dict | None" = None) -> "str | None":
    """THE WINDOW A FIGURE IS READ ON in the table: funding per year; the page's period; in a theme without one, its own
    candles — the open list's where the list ranks by it."""
    if metric == "funding":
        return "%/yr"
    if scope.get("fixed"):
        return (spec and spec["metric"] == metric and spec.get("window")) or FIXED_UNITS.get(metric) or tf_window(metric, "24h")
    return tf_window(metric, scope.get("tf") or "24h")


def figure_name(metric: str, scope: dict, spec: "dict | None" = None) -> str:
    """« Change », « RSI 4h »: an indicator with its candles."""
    w = figure_window(metric, scope, spec) if metric in ("rsi", "adx") else None
    return FIGURES[metric] + (f" {w.lower()}" if w else "")


def _key(metric: str, window: "str | None", source: "str | None" = None) -> str:
    return f"{metric}|{window or ''}" + (f"|{source}" if source and source != METRICS[metric]["source"] else "")


def _shown(f: dict, k: str):
    return f.get("s", {}).get(k, f["v"].get(k))


def _figure_key(metric: str, scope: dict, spec: dict) -> str:
    return _key(metric, figure_window(metric, scope, spec), spec.get("source") if metric == spec["metric"] else None)


def figure(f: dict, metric: str, scope: dict, spec: dict) -> tuple:
    """`(html, tone)` of a market's figure (`per_market`): « N/A » when not read; nothing where a market has no spot."""
    k = _figure_key(metric, scope, spec)
    t = f["t"].get(k)
    if t is None:
        return ("" if "spot" in metric and f["type"] != "Crypto" else NA), ""
    x = _shown(f, k)
    return h(t), ("pos" if x > 0 else "neg" if x < 0 else "") if metric in TONED and x else ""


def level_words(lv: "dict | None", group: "str | None", name: str = "") -> str:
    """« 0.1% under Prev day High »; under a list that carries the period's name, « 0.1% under High »; a distance written
    0.0 % is « At Prev day Low »."""
    if not lv:
        return ""
    w = lv["l"] if group not in PERIODS or name == PERIODS[group] else f'{PERIODS[group]} {lv["l"]}'
    return f'<span class="lab">{h("At" if lv["x"] == 0 else lv["n"])}</span> {h(w)}'


def _per(x: float) -> str:
    """A place of a drawing, « 24% », « 62.5% »: tenths, as the script writes them."""
    n = int(x * 1000 + 0.5)
    return f"{n // 10}{f'.{n % 10}' if n % 10 else ''}%"


def range_drawing(lv: "dict | None") -> str:
    """THE PRICE IN ITS LEVEL'S PERIOD: the low and the high, the level's own marked, the stretch between it and the price."""
    if not lv or lv.get("p") is None:
        return ""
    x, high = lv["p"], lv["l"].endswith("High")
    e = 0.76 if high else 0.24
    return (f'<span class="oigauge"><s style="left:{_per(min(x, e))};width:{_per(abs(x - e))}"></s><i{"" if high else " class=on"}></i>'
            f'<i class="hi{" on" if high else ""}"></i><b style="left:{_per(x)}"></b></span>')


def gauge(x) -> str:
    """AN RSI BETWEEN 0 AND 100, its two extremes marked."""
    if x is None:
        return ""
    return (f'<span class="oigauge rs"><i{" class=on" if x <= 30 else ""}></i><i class="hi{" on" if x >= 70 else ""}"></i>'
            f'<b style="left:{_per(x / 100)}"></b></span>')


def flow_bar(x) -> str:
    """A FLOW'S SHARE from the middle: to the right bought, to the left sold; full at 16 %."""
    if x is None:
        return ""
    return f'<span class="flw"><i class="{"neg" if x < 0 else "pos"}" style="width:{_per(max(0.015, min(0.48, abs(x) / 16 * 0.48)))}"></i></span>'


CURVE_ALPHABET = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"
#: A CURVE'S POINTS (framing 107): `(its period, the step between two, a step of the clock)` — its first the change's own
#: base, its last the price shown: a curve and its figure cannot disagree
CURVE_STEPS = {"1h": CAPTURE_MS, "4h": 3 * CAPTURE_MS, "24h": 3_600_000, "7d": 6 * 3_600_000}
#: THE MARKETS THAT CARRY ONE: from $5M of 24h volume (BUILD-NOTES)
CURVE_VOLUME = D("5000000")


def curves(root, capture, bases: dict) -> dict:
    """EACH LIQUID MARKET'S CURVE PER PERIOD, `{coin: {"24h": "0Kz…"}}`: the marks this app captured (`kept_series.marks`),
    never a read of Hyperliquid. A market without its period's base has no curve — its change says N/A too —; one whose
    change is not said, a split's, is not drawn (`facts`). Kept in one file while the capture is the same."""
    from openinterests.market import kept_series
    t = (capture or {}).get("t_ms")
    if not t:
        return {}
    path = pathlib.Path(root) / kept_series.DIR / "curves.json"
    done = kept_series._load(path, {})
    if isinstance(done, dict) and done.get("t") == int(t) and done.get("whole"):
        return done["curves"]
    kept = kept_series.marks(root, capture)
    ctx, prev = capture["ctx"], capture.get("prev_day") or {}
    out: dict = {}
    for c, v in ctx.items():
        if D(str(v[DAY_NOTIONAL])) < CURVE_VOLUME:
            continue
        for w, step in CURVE_STEPS.items():
            first, since = prev.get(c) if w == "24h" else ((bases.get(w) or {}).get(c) or [None, None])[MARK], int(t) - WINDOW_MS[w]
            if first is None:
                continue
            line = [m[c] for at, m in kept.items() if since + step / 2 < at < int(t) and at % step < 6 * 60_000 and c in m]
            out.setdefault(c, {})[w] = curve_code([float(first), *line, float(v[MARK])])
    kept_series._save(path, {"t": int(t), "whole": kept_series.whole(root), "curves": out})
    return out


def curve_code(line: list) -> str:
    """A curve as one letter a point, its lowest 0 and its highest z: the drawing's 61 steps, 25 characters a day."""
    lo, hi = min(line), max(line)
    return "".join(CURVE_ALPHABET[int((x - lo) / (hi - lo) * 61 + 0.5) if hi > lo else 30] for x in line)


def curve_drawing(code: "str | None", tone_: str) -> str:
    if not code:
        return ""
    n = len(code) - 1
    pts = " ".join(f"{int(i * 1200 / n + 0.5) / 10:g},{(20 + int((61 - CURVE_ALPHABET.index(c)) * 180 / 61 + 0.5)) / 10:g}"
                   for i, c in enumerate(code))
    return f'<svg class="crv {tone_}" viewBox="0 0 120 22" preserveAspectRatio="none"><polyline points="{pts}"/></svg>'


def nearest(table: dict, lists: list, scope: dict, cats_read: bool = True) -> dict:
    """WHICH LEVEL A ROW OF LEVELS SPEAKS OF in « All »: the nearest among the lists that hold the market, the longer period
    on a tie."""
    out: dict = {}
    for g in reversed(list(LEVEL_GROUPS)):
        for s in lists:
            if s.get("level") != g:
                continue
            for c, f in ranked(table, s, scope=scope, cats_read=cats_read)[0]:
                x = f["lvl"][g]["x"]
                if c not in out or x < out[c][0]:
                    out[c] = (x, g)
    return {c: g for c, (_x, g) in out.items()}


def in_all(table: dict, view: str, lists: list, scope: dict, cats_read: bool = True) -> list:
    """« ALL »'S MARKETS, ranked: Levels', those of its lists; Movers', every one the page's filters admit."""
    spec = effective(ALL_LISTS[view], scope)
    if view == "levels":
        got = {c for s in lists for c, _f in ranked(table, s, scope=scope, cats_read=cats_read)[0]}
    else:
        got = {c for c, f in table.items() if admit(f, scope, cats_read=cats_read) == "in"}
    rows = [(c, value(table[c], spec["metric"], spec["window"])) for c in got]
    return [c for c, _x in sorted(rows, key=lambda r: (r[1] is None, -abs(r[1] or 0), r[0]))]


def table_columns(view: str, spec: dict) -> list:
    """THE TABLE'S COLUMNS for a list: a figure it ranks by that no column holds takes the place after the change."""
    zone = [c for c in ZONES[view] if not (c[3] == "1D" and spec.get("trend"))]
    if spec["metric"] not in [c[2] for c in (*ENDS[0], *zone, *ENDS[1])]:
        zone.insert(0, ("m-ex", "", spec["metric"], ""))
    return [*ENDS[0], *zone, *ENDS[1]]


def phone_figures(view: str, metric: str) -> tuple:
    """`(the figure at the right of a phone's row, the one under it)`: the first the sorted one, the head says its name."""
    if view == "levels":
        return None, "oi_change" if metric in ("level", "price_change") else metric
    other = {"trend": "adx" if metric == "rsi" else "rsi", "movers": "volume_x" if metric == "volume_usd" else "volume_usd",
             "positioning": {"top_long": "retail_long", "funding": "oi_change"}.get(metric, "funding"),
             "flows": "funding" if metric == "oi_change" else "oi_change"}[view]
    return metric, other


def arrow(order: str) -> str:
    size, up = order in ("largest", "smallest"), order in ("lowest", "smallest")
    return (('<span class="pms" title="Largest move, up or down">±</span>' if size else "")
            + f'<span class="mar{" asc" if up else ""}">{ICONS["sort"]}</span>')


def split(x, words: str) -> str:
    """A GROUP'S SIDE (framing 110): its longs and shorts drawn, then said; « N/A » alone."""
    return f'<i class="lsb" style="--l:{x:.0f}%"></i><b>{words}</b>' if x is not None else f"<b>{words}</b>"


#: THE LISTS WHOSE PHONE ROW KEEPS THE PRICE'S CURVE: those not ranked by the figure their theme draws
DRAWN = {"flows": ("spot_cvd_pct", "cvd_perps_pct"), "positioning": ("top_long",)}


def _table_row(c: str, f: dict, cols: list, *, view: str, spec: dict, scope: dict, name: str, group: "str | None",
               state: str, href: str) -> str:
    main, second_ = phone_figures(view, spec["metric"])
    lv, tds = f["lv"].get(group) if group else None, []
    for cls, _head, metric, kind in cols:
        extra, tone_ = "", ""
        if kind == "market":
            dex = f'<span class="dex">{h(c.split(":")[0])}</span>' if ":" in c else ""
            body = (f'<a class="lk" href="{h(href)}"{f" data-lv={group}" if group else ""}>{ui.logo(c)}'
                    f'<span class="tk">{h(ui.short(c))}</span>{dex}{tag(state)}</a>')
        elif kind == "price":
            body, extra = h(f["px"]), " data-px"
        elif kind == "level":
            body = level_words(lv, group, name)
        elif kind == "range":
            body = range_drawing(lv)
        elif kind == "curve":
            pc = _figure_key("price_change", scope, spec)
            x = _shown(f, pc)
            body = curve_drawing(f.get("c", {}).get("24h" if scope.get("fixed") else scope.get("tf") or "24h"),
                                 "" if not x else "pos" if x > 0 else "neg")
        elif kind == "gauge":
            body = gauge(f["v"].get("rsi|4h"))
        elif kind == "flow":
            body = flow_bar(f["v"].get(_figure_key(metric, scope, spec)))
            cls += "" if metric == spec["metric"] else " po"
        elif kind in ("1D", "4h"):
            t = f["tr"].get(kind)
            body = {"up": "Up", "down": "Down", "none": '<span class="lab">None</span>'}.get(t, NA)
        else:
            body, tone_ = figure(f, metric, scope, spec)
            if kind == "split":
                body = split(_shown(f, _figure_key(metric, scope, spec)), body)
            if metric == main:
                cls += " fa"
            elif metric == second_:
                cls, extra = cls + " fb", f' data-n="{h(SHORT.get(metric, FIGURES[metric]))}"'
        tds.append(f'<td class="{cls}{" " + tone_ if tone_ else ""}"{extra}>{body}</td>')
    label = h(ui.short(c))
    return (f'<tr data-net="main" data-coin="{h(c)}"><td class="m-st"><button type="button" class="mstar" data-star="{h(c)}" '
            f'aria-pressed="false" aria-label="Add {label} to watchlist"></button></td>{"".join(tds)}</tr>')


def _wait_rows(cols: list) -> str:
    """NOTHING READ YET, OR LATE: the table's shape, blurred, never a figure."""
    cells = "".join(f'<td class="{cls}">' + (f'<span class="wt">{"MARKET" if kind == "market" else "00.0%"}</span>'
                                            if not cls.startswith("m-dr") else "") + "</td>" for cls, _h, _m, kind in cols)
    return f'<tr class="wait"><td class="m-st"></td>{cells}</tr>' * WAIT_ROWS


def coverage(per: dict, admitted: list, scope: dict) -> dict:
    """EACH FLOW'S COVERAGE AMONG THE MARKETS THE PAGE'S FILTERS ADMIT: `none`, not read; `thin`, its spot volume under the
    floor (`readings.spot_floor`); `flat`, read and leaning neither way (`readings.PRESSURE`). A market not read is never
    counted neutral."""
    out, tf, floor_ = {}, scope.get("tf") or "24h", float(_readings.spot_floor())
    for m in ("spot_cvd_pct", "cvd_perps_pct"):
        read = [per[c] for c in admitted if per[c]["v"].get(f"{m}|{tf}") is not None]
        thin = [f for f in read if m == "spot_cvd_pct" and (lambda v: v is not None and v < floor_)(_shown(f, f"volume_spot|{tf}"))]
        flat = [f for f in read if not any(f is x for x in thin) and abs(_shown(f, f"{m}|{tf}")) < _readings.PRESSURE]
        out[m] = {"none": len(admitted) - len(read), "flat": len(flat), "thin": len(thin)}
    return out


def table_foot(view: str, per: dict, admitted: list, scope: dict) -> str:
    """ONE FOOT PER THEME, whichever list is open: for how many of the page's markets a figure is missing."""
    if view == "flows":
        return "".join(f'<span><b>{FIGURES[m]}</b> No data for {x["none"]}' + (f', no clear pressure {x["flat"]}' if x["flat"] else "")
                       + (f', too thin {x["thin"]}' if x["thin"] else "") + "</span>"
                       for m, x in coverage(per, admitted, scope).items())
    tf = scope.get("tf") or "24h"
    has = {"levels": lambda f: all(g in f["lv"] for g in LEVEL_GROUPS),
           "trend": lambda f: f["tr"].get("1D") and f["v"].get("adx|1D") is not None and f["v"].get("rsi|4h") is not None,
           "movers": lambda f: f["v"].get(f"volume_x|{tf}") is not None}.get(view)
    n = sum(1 for c in admitted if not has(per[c])) if has else 0
    return f'<span>{"<b>Rel. volume</b> " if view == "movers" else ""}No data for {n}</span>' if n else ""


def nothing_read(table: dict, spec: dict, scope: "dict | None") -> bool:
    """IS NOTHING READ FOR THIS LIST IN THE SCOPE? Every market the scope admits left undetermined, none failing: its pill
    then shows no count — UNKNOWN is never FLAT, never « 0 »."""
    rows, unknown = ranked(table, spec, scope=scope)
    admitted = sum(1 for f in table.values() if admit(f, scope) != "failed")
    return not rows and bool(unknown) and len(unknown) == admitted


def landing(sizes: list) -> int:
    """THE LIST A THEME WITHOUT « ALL » OPENS ON WITHOUT A CHOICE MADE: the first that holds enough rows (`FILL`), else the
    fullest, the first of equals."""
    if not sizes:
        return 0
    return next((i for i, n in enumerate(sizes) if n >= FILL), max(range(len(sizes)), key=lambda i: (sizes[i], -i)))


def periods(tf: str) -> str:
    return '<span class="mpl mtf" role="group" aria-label="Period">' + "".join(
        f'<button type="button" data-tf="{t}" aria-pressed="{"true" if t == tf else "false"}">{t}</button>' for t in TIMEFRAMES) + "</span>"


def source_button(metric: "str | None") -> str:
    """A FLOW'S VENUES BEHIND ITS ⓘ (Vincent, 2026-12-01: « cache les toujours derrière des i »)."""
    return (f'<button type="button" class="mii" data-g="source" data-m="{metric}" aria-label="Sources of {FIGURES[metric]}">'
            f'{ICONS["info"]}</button>' if metric in ("spot_cvd_pct", "cvd_perps_pct", "top_long") else "")


def board(capture, *, bases=None, states=None, hrefs=None, config=None, now_ms: "int | None" = None,
          extra=None, common: bool = False) -> str:
    """MARKETS' BODY (framing 107): the themes as tabs with the period, the open theme's lists as pills with their counts,
    every condition that narrows the open list, then ONE TABLE; under 900 px the same rows on two lines (`CSS`). The page's
    script draws the same words from the same facts (`SCRIPT`). `common` (plan A3, lot 2): inert, its figures blurred, until
    the account's part redraws them at its setting (`ui.LIVE_JS`)."""
    from . import markets_filters as mf
    wait = ' oi-part" aria-busy="true" inert="' if common else ""
    config = config or default()
    view = RENAMED_VIEWS.get(config.get("view"), config.get("view"))
    view = view if view in VIEW_IDS else FIRST_VIEW
    config = dict(config, view=view)
    stale, scope, cats = is_stale(capture, now_ms), scope_of(config), categories_read(capture)
    table = facts(capture, bases, extra, now_ms=now_ms)
    per = {} if stale else per_market(table)
    if stale:
        table = {}
    lists = saved_columns(config)
    drawn = [i for i, s in enumerate(lists) if not is_ideas(s)]
    real = [lists[i] for i in drawn]
    blank = not table
    rows = {i: [c for c, _f in ranked(table, lists[i], scope=scope, cats_read=cats)[0]] for i in drawn}
    if view in ALL_LISTS:
        rows[-1] = in_all(table, view, real, scope, cats)
    at = -1 if view in ALL_LISTS else drawn[landing([len(rows[i]) for i in drawn])] if drawn else 0
    #: A THEME WHOSE EVERY LIST IS SET ASIDE (ideas alone, Strategies mandate §6) keeps the table's shape, no row
    spec = dict(ALL_LISTS[view], window=None) if at < 0 else lists[at] if drawn else dict(PROPOSED[view][0])
    order, tf = spec.get("order", "highest"), "24h" if scope.get("fixed") else scope.get("tf") or "24h"
    late = '<span class="mlate">Data delayed</span>' if stale else ""
    name = "All" if at < 0 else list_name(spec)

    def pill(i: int) -> str:
        on, n = i == at, len(rows[i])
        cnt = "" if blank or (i >= 0 and not n and nothing_read(table, lists[i], scope)) else f"<b>{n}</b>"
        return (f'<button type="button" data-l="{i}" aria-pressed="{"true" if on else "false"}"{"" if on or n or blank else " class=zero"}>'
                f'<span>{h("All" if i < 0 else list_name(lists[i]))}</span>{cnt}{ICONS["chev"] if on and i >= 0 else ""}</button>')
    tabs = "".join(f'<button type="button" class="{"on" if v == view else ""}" data-view="{v}" role="tab" '
                   f'aria-selected="{"true" if v == view else "false"}">{h(n)}</button>' for v, n in VIEWS)
    fixed = bool(scope.get("fixed"))
    pills = "".join(pill(i) for i in ([-1] if view in ALL_LISTS else []) + drawn)
    new = (f'<button type="button" class="micb" data-g="new" aria-label="New list">{ICONS["plus"]}</button>'
           if len(lists) < THEME_COLUMNS else "")
    conds = mf.conditions(real, at if at < 0 or not drawn else drawn.index(at), config.get("scope"), view=view, fixed=fixed)
    n = len(conds) + (1 if (config.get("scope") or {}).get("types") else 0)
    bars = (f'<div class="mtop{wait}"><div class="mtabs" id="oithemes" role="tablist">{tabs}</div><span class="grow"></span>'
            f'<div class="mctl" id="oictl">{late}{"" if fixed else periods(tf)}</div></div>'
            f'<div class="mlb{wait}"><div class="mls" id="oilists"><span class="mpl">{pills}</span>{new}</div>'
            f'<div class="mfs" id="oifilters">{mf.pills(conds, config.get("scope"), full=len((config.get("scope") or {}).get("where") or []) >= MAX_SCOPE)}</div></div>'
            f'<div class="mcb{wait}" id="oicbar">{"<span class=m24>Change 24h</span>" if fixed else periods(tf)}<span class="grow"></span>{late}'
            f'{source_button(spec["metric"])}<button type="button" class="micb" data-g="sort" aria-haspopup="dialog">'
            f'{h(figure_name(spec["metric"], scope, spec))}{arrow(order)}</button><button type="button" class="micb" data-g="sheet" '
            f'aria-label="Filters">{ICONS["filter"]}<span>{n or ""}</span></button></div>')
    cols = table_columns(view, spec)

    def head(col) -> str:
        cls, words, metric, kind = col
        if kind == "flow" or metric is None:
            return f'<th class="{cls}" scope="col">{words}</th>'
        on = metric == spec["metric"]
        words = words or figure_name(metric, scope, spec)
        if fixed and metric in ("price_change", "oi_change"):
            words += " 24h"
        said = "other" if order in ("largest", "smallest") else "ascending" if order == "lowest" else "descending"
        return (f'<th class="{cls}{" sorted" if on else ""}" scope="col"{f" aria-sort={said}" if on else ""}>'
                f'<button type="button" data-sort="{metric}">{h(words)}{arrow(order) if on else ""}</button>{source_button(metric)}</th>')
    heads = "".join(map(head, cols))
    near = nearest(table, real, scope, cats) if view == "levels" else {}
    admitted = [c for c, f in table.items() if admit(f, scope, cats_read=cats) == "in"]
    foot_ = "" if blank else table_foot(view, per, admitted, scope)
    shown = rows.get(at) or []
    if blank:
        body = _wait_rows(cols)
    elif shown:
        body = "".join(_table_row(c, per[c], cols, view=view, spec=spec, scope=scope, name=name,
                                  group=(spec.get("level") or near.get(c)) if view == "levels" else None,
                                  state=(states or {}).get(c, ""), href=(hrefs or {}).get(c) or ui.asset_href(c, None if at < 0 else at))
                       for c in shown[:TOP])
    else:
        free = {"tf": scope.get("tf"), "types": [], "where": [FLOOR], **({"fixed": True} if fixed else {})}
        got = in_all(table, view, real, free, cats) if at < 0 else ranked(table, spec, scope=free, cats_read=cats)[0]
        said = (NO_MATCH if mf.narrowed(config.get("scope")) and got
                else foot_ if foot_ and view != "movers" else "None right now")
        body = f'<tr class="no"><td colspan="{len(cols) + 1}"><div class="mnone">{said}</div></td></tr>'
    more = (f'<button type="button" class="mmore" data-g="more">Show {min(TOP, len(shown) - TOP)} more</button>'
            if len(shown) > TOP else "")
    cls = view + (" ex" if any(c[0] == "m-ex" for c in cols) else "") + (" one" if spec.get("trend") else "") \
        + (" nc" if view in DRAWN and spec["metric"] not in DRAWN[view] else "")
    return (f'<div class="oi-markets">{bars}<div class="mtw{wait}" id="oitable"><table class="mt {cls}"><thead><tr><th class="m-st"></th>{heads}'
            f'</tr></thead><tbody>{body}</tbody></table>{more}{f"<div class=mfoot>{foot_}</div>" if foot_ and shown else ""}</div></div>'
            + data(per, config, states=states or {}, hrefs=hrefs or {}, stale=stale, late_at=late_at(capture), at=at)
            + f'<script>{mf.SCRIPT}</script>')


#: DATA LATE, SAID AS EVERY STATE THAT HOLDS THE USER BACK (Vincent, 2026-11-10: « l'espace de tag comme quand les
#: ordres sont en pause ou les stratégies sont en pause »): the grey pill of « New orders paused », never a card
DELAYED = '<div class="ppill"><i></i>Data delayed</div>'


def categories_read(capture) -> bool:
    """Were Hyperliquid's categories read at this capture? An empty list is not read (`capture.categories`)."""
    return bool((capture or {}).get("categories"))


#: THE TABLE'S STYLE (framing 107); before it, the columns' rules the ideas' lists still wear (`idea_list`, `ideas_page`)
CSS = """
.wrap:has(.page.wide){max-width:none}.page.wide{max-width:none}
.rhead{display:flex;align-items:center;gap:10px;margin:12px 16px 0}.rhead .cap{font-size:var(--oi-fs-sm);color:var(--oi-sub)}
.board{display:grid;grid-template-columns:minmax(0,1fr);margin-top:6px}
.board>.rd{display:none}
@media(max-width:899px){.board>.rd.ph{display:block}}
.rd{min-width:0;position:relative}
.chd{display:flex;align-items:center;gap:4px;min-width:0;padding:10px 12px 10px 16px;border-bottom:1px solid var(--oi-line)}
.chd.named{border-bottom:0;padding-bottom:2px}.chd.named .ctitle{max-width:78%}
.ctitle{display:inline-flex;align-items:center;gap:6px;min-width:0;flex:1 1 auto;max-width:none;padding:0;border:0;background:none;
 color:var(--oi-text);font:600 var(--oi-fs-md) var(--oi-font);cursor:pointer;white-space:nowrap}
.ctn{overflow:hidden;text-overflow:ellipsis;min-width:0}
.cdsc{margin-top:-8px;padding:0 12px 9px 16px;border-bottom:1px solid var(--oi-line);font-size:var(--oi-fs-xs);color:var(--oi-sub);
 white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.chd:has(+.cdsc){border-bottom:0}
.chev{width:14px;height:14px;flex:none;stroke:var(--oi-sub);fill:none;stroke-width:2}
.chd .dd{display:inline-flex;align-items:center;gap:2px;flex:none;margin-left:2px;padding:3px 4px 3px 7px;
 border:1px solid var(--oi-line2);border-radius:9px;background:var(--oi-raise);color:var(--oi-soft);font:500 var(--oi-fs-sm) var(--oi-font);
 cursor:pointer}
.row.cr .sub,.row.cr .end{display:block}.row.cr .sub.cp{color:var(--oi-sub)}
.row.cr .px.cv{font-size:var(--oi-fs-lg);font-weight:600}.row.cr .sub.lv{text-align:right;color:var(--oi-sub);font-size:var(--oi-fs-sm)}
.row.cr .name .pill{white-space:nowrap}
.rfoot{padding:10px 16px 0;font-size:var(--oi-fs-sm);color:var(--oi-dim)}
@media(min-width:900px){
 .page.wide{padding:0 12px}
 .board{grid-template-columns:repeat(3,minmax(0,1fr));gap:12px}
 .board>.rd:nth-child(-n+3){display:block}
}
@media(min-width:1180px){.board{grid-template-columns:repeat(4,minmax(0,1fr))}.board>.rd:nth-child(4){display:block}}
@media(min-width:1500px){.board{grid-template-columns:repeat(5,minmax(0,1fr))}.board>.rd:nth-child(5){display:block}}
.cdsc.rule{white-space:normal}.chd.named+.cdsc{margin-top:0;padding-top:2px}
/* M2: THE THEMES AS THE DESIGN SYSTEM'S TABS (.btabs), the phone's column chips (.pchips' style), Flows' coverage */
.mtabs .grow{flex:1}
.rfoot span+span::before{content:" · "}
.row.cr .sub.lv.pos{color:var(--oi-up)}.row.cr .sub.lv.neg{color:var(--oi-down)}
/* A LEVEL COLUMN'S ROW (framing 93, mock-ups v24): the nearest level in ink, its distance in grey, on one line; the
   column's figure under it and the price's move beside the price, a rise green, a fall red (Vincent, 2026-12-14: « tu
   remets les plus en vert et les moins en rouge ») — the level and its distance never coloured */
.row.cr.lvr .end{flex:none;text-align:right}.row.cr.lvr .mid{min-width:0;flex:1}
.row.cr.lvr .sub.lvo{color:var(--oi-sub);font-size:var(--oi-fs-sm)}
.row.cr.lvr .sub.lvo.pos{color:var(--oi-up)}
.row.cr.lvr .sub.lvo.neg{color:var(--oi-down)}
.logo.lt{font-size:var(--oi-fs-sm)}
.nth{display:none}.cempty{display:flex;flex-direction:column;align-items:flex-start;gap:10px;padding:18px 16px;color:var(--oi-sub)}
.cempty b{font-weight:600;color:var(--oi-text)}
@media(max-width:899px){.nth{display:inline;margin-left:2px;font-size:var(--oi-fs-xs);color:var(--oi-soft);font-weight:400}}
@media(max-width:899px){
 .mtabs .grow{display:none}
 .rd.ph .chd{position:sticky;top:var(--oihd,104px);z-index:30;background:var(--oi-bg);padding:8px 12px 8px 16px;border-bottom:1px solid var(--oi-line)}
 .rd.ph .chd .ctitle,.rd.ph .cdsc{display:none}
 .rfoot .fn{display:none}.rfoot .fn+span::before{content:none}
 .board{margin-top:0}
}
"""
#: THE PRICE IN A RANGE AND THE RSI BETWEEN ITS EXTREMES (`range_drawing`, `gauge`): the one drawing Markets and the Home share
GAUGE_CSS = """.oigauge{position:relative;display:block;width:100%;max-width:260px;height:12px}.m-ga .oigauge{max-width:130px}
.oigauge{--a:24%;--b:76%}.oigauge.rs{--a:30%;--b:70%}
.oigauge::before{content:"";position:absolute;left:var(--a);right:var(--a);top:5px;height:2px;background:var(--oi-field)}.oigauge.rs::before{left:0;right:0}
.oigauge s{position:absolute;top:5px;height:2px;background:var(--oi-sub)}.oigauge i{position:absolute;left:var(--a);top:0;width:2px;height:12px;margin-left:-1px;border-radius:1px;background:var(--oi-dim)}
.oigauge .hi{left:var(--b)}.oigauge i.on{background:var(--oi-text)}
.oigauge b{position:absolute;top:2px;width:8px;height:8px;margin-left:-4px;border-radius:50%;background:var(--oi-text);box-shadow:0 0 0 2px var(--oi-bg)}
"""


def scoped(css: str, *roots: str) -> str:
    """A PAGE'S RULES UNDER ITS OWN ROOTS (review of 19065e315): the common sheet goes to every page, and a short class of
    Markets (`.mk`, `.rng`) moved the journal's rows and the asset page's range. A selector that names no root holds from a
    root itself down (`.cpop .mmm`: the menu is its own root), at no weight (`:where`), so that the rules keep their order
    among themselves."""
    under = ":where(" + ",".join(f"{r},{r} *" for r in roots) + ")"

    def one(x):
        first = re.match(r"\*|[.#]?[\w-]+", x)
        at = first.end() if first else 0
        return x if any(r in x for r in roots) else x[:at] + under + x[at:]

    def rule(m):
        return ",".join(one(x.strip()) for x in re.split(r",(?![^(]*\))", m[1].strip())) + m[2]
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    frames = re.findall(r"@keyframes[^{]*\{(?:[^{}]*\{[^{}]*\})*\}", css)
    css = re.sub(r"@keyframes[^{]*\{(?:[^{}]*\{[^{}]*\})*\}", "", css)
    return "".join(frames) + re.sub(r"([^{}@;]+)(\{[^{}]*\})", rule, css)


#: MARKETS' ROOTS: its page, its menus, its toast
ROOTS = (".oi-markets", ".mpop", ".mtoast")
CSS += GAUGE_CSS + scoped("""
/* MARKETS, ONE TABLE (framing 107, validated by Vincent on 2026-12-22): the themes, the open theme's lists, the conditions,
   then the table; its widths follow the window up to 1440 px, the drawings take what is left */
.page.wide:has(>.oi-markets){padding:0}
.oi-markets{max-width:1440px;margin:0 auto;padding-top:16px;font-size:var(--oi-fs-xs);--u:clamp(1px,calc(100vw/1280),1.125px)}
.oi-markets button{border:0;background:none;color:inherit;font:inherit;cursor:pointer}
.mi{width:16px;height:16px;flex:none;fill:none;stroke:currentColor;stroke-width:1.5;stroke-linecap:round;stroke-linejoin:round}
.oi-markets .lab{color:var(--oi-sub)}.oi-markets .na{color:var(--oi-dim)}.oi-markets .grow{flex:1}
.mlb.oi-part,.mtop.oi-part,.mcb.oi-part,.mtw.oi-part{filter:none}.mtw.oi-part tbody,.mtw.oi-part .mfoot{filter:blur(4px)}.mlb.oi-part b{visibility:hidden}
.mtop{height:40px;display:flex;align-items:stretch;padding:0 12px 0 20px;border-bottom:1px solid var(--oi-line)}
.mtabs{display:flex;gap:20px}
.mtabs button{position:relative;padding:0;color:var(--oi-sub);white-space:nowrap;font-feature-settings:"tnum" 0,"ss01" 1}
.mtabs .on{color:var(--oi-text)}.mtabs .on::after{content:"";position:absolute;left:0;right:0;bottom:-1px;height:2px;background:var(--oi-text)}
.mctl{display:flex;align-items:center;gap:12px}.mlate{color:var(--oi-amber);white-space:nowrap}
.mpl{display:inline-flex;align-items:center;gap:2px}
.mpl button{display:inline-flex;align-items:center;gap:6px;height:28px;padding:0 9px;border-radius:var(--oi-r-sm);color:var(--oi-sub);white-space:nowrap}
.mtf button{height:24px;padding:0 7px}
.mpl button:hover{background:var(--oi-raise);color:var(--oi-text)}.mpl [aria-pressed=true],.mpl [aria-pressed=true]:hover{background:var(--oi-chip);color:var(--oi-text)}
.mpl b{font-weight:500;color:var(--oi-dim)}.mpl [aria-pressed=true] b{color:var(--oi-sub)}.mpl .zero{color:var(--oi-dim)}
.mpl .mi{width:14px;height:14px;margin:0 -3px;color:var(--oi-sub)}
.mlb{min-height:44px;display:flex;align-items:center;flex-wrap:wrap;gap:0 16px;margin:16px 0 24px;padding:0 12px}
.mls,.mfs{display:inline-flex;align-items:center;gap:2px;min-height:43px}.mfs{gap:6px;flex-wrap:wrap;margin-left:auto}
.oi-markets .micb{height:28px;min-width:28px;display:inline-flex;align-items:center;justify-content:center;gap:4px;padding:0 6px;border-radius:var(--oi-r-sm);color:var(--oi-sub);white-space:nowrap}
.oi-markets .micb:hover{background:var(--oi-raise);color:var(--oi-text)}
.oi-markets .mf{display:inline-flex;align-items:center;gap:4px;height:28px;padding:0 8px 0 10px;border:1px solid var(--oi-line2);border-radius:var(--oi-r-sm);color:var(--oi-sub);white-space:nowrap}
.mf .mi{width:14px;height:14px}.oi-markets .mf:hover{color:var(--oi-text);background:var(--oi-raise)}
.oi-markets .mf.set{color:var(--oi-text);background:var(--oi-chip);border-color:var(--oi-chip)}.oi-markets .mf.add{padding:0 10px 0 7px}
.oi-markets span.mf.set{gap:2px;padding:0 3px 0 10px}.mf.set>[data-edit]{height:100%;padding:0}.mf.set>[data-edit]:last-child{padding-right:7px}
.mf .cx,.mtwo .cx{width:20px;height:20px;padding:0;display:inline-flex;align-items:center;justify-content:center;color:var(--oi-sub);border-radius:var(--oi-r-tag)}
.mf .cx:hover,.mtwo .cx:hover{color:var(--oi-text)}
.mcb{display:none}
.mt{width:100%;table-layout:fixed;border-collapse:collapse}
.mt th{position:sticky;top:var(--oi-nav);z-index:2;height:28px;padding:0 12px 0 0;background:var(--oi-bg);color:var(--oi-sub);font-size:var(--oi-fs-xxs);font-weight:500;text-align:right;white-space:nowrap;width:calc(var(--n)*var(--u))}
.mt th:has(.mii){z-index:3}.mt th button{height:28px;padding:0}.mt th button:hover,.mt th.sorted{color:var(--oi-text)}
.mt td{height:36px;padding:0 12px 0 0;border-top:1px solid var(--oi-line);text-align:right;white-space:nowrap}
.mt th.m-st{width:48px}.mt td.m-st{padding:0 0 0 12px;text-align:left}.mt td:last-child,.mt th:last-child{padding-right:20px}
.mt tbody tr{position:relative}.mt tbody tr[data-coin]:hover td{background:var(--oi-raise)}
.m-mk{--n:176}.m-px{--n:80}.m-ch,.m-oc{--n:86}.m-vo{--n:82}.m-oi{--n:102}.m-fd{--n:114}.m-rv{--n:90}.m-ex{--n:104}
.m-ax,.m-rs,.m-t1,.m-t4{--n:74}.m-cs{--n:88}.m-cp{--n:94}.mt th.m-lv{width:186px}.mt th.m-dr{width:auto}
.mt .m-mk,.mt .m-lv,.mt .m-dr{text-align:left}.mt .m-lv{padding-left:20px}
.m-mk .lk{display:flex;align-items:center;min-width:0;line-height:34px}.m-mk .tk{overflow:hidden;text-overflow:ellipsis;font-feature-settings:"tnum" 0,"ss01" 1}
.m-mk .logo{width:18px;height:18px;margin-right:8px}.m-mk .dex,.m-mk .pill{flex:none;margin-left:6px}
.lk::after{content:"";position:absolute;inset:0}.lk:focus-visible{outline:none}.lk:focus-visible::after{outline:1px solid var(--oi-text);outline-offset:-1px}
.oi-markets .mstar{position:relative;z-index:1;display:block;width:28px;height:28px;padding:6px;border-radius:var(--oi-r-sm);color:var(--oi-dim)}
.mstar::before{content:"";display:block;width:16px;height:16px;background:currentColor;-webkit-mask:var(--st);mask:var(--st);
 --st:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='%23000' stroke-width='1.5' stroke-linejoin='round'%3E%3Cpath d='M12 3.8l2.5 5.1 5.6.8-4.05 3.95.96 5.6L12 16.6l-5.01 2.65.96-5.6L3.9 9.7l5.6-.8z'/%3E%3C/svg%3E")}
.mstar[aria-pressed=true]{color:var(--oi-sub)}.mstar[aria-pressed=true]::before{--st:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' stroke='%23000' stroke-width='1.5' stroke-linejoin='round'%3E%3Cpath d='M12 3.8l2.5 5.1 5.6.8-4.05 3.95.96 5.6L12 16.6l-5.01 2.65.96-5.6L3.9 9.7l5.6-.8z'/%3E%3C/svg%3E")}
.oi-markets .mstar:hover,.mt tr:hover .mstar{color:var(--oi-text)}
.oi-markets .mii{position:absolute;right:-10px;top:0;height:28px;padding:0 4px;color:var(--oi-dim)}.mii:hover{color:var(--oi-text)}.mii .mi{width:12px;height:12px;vertical-align:-2px}
.pms{margin-left:3px}.mar{display:inline-flex;margin-left:2px;vertical-align:-1px}.mar .mi{width:11px;height:11px}.mar.asc{transform:rotate(180deg)}
.mt .m-dr{padding:0 12px 0 28px}.mt td.m-rg{padding-left:8px}.mt .m-ga,.mt .m-fs,.mt .m-fp{padding-left:14px}.mt .mo{display:none}
.mt .m-sd{width:auto;padding:0 0 0 28px;text-align:left}.m-sd b{font-weight:400}.m-sd .lsb{display:inline-block;width:calc(100% - 90px);max-width:88px;margin-right:12px;vertical-align:middle}
.oi-markets th.m-sd button{vertical-align:middle}.oi-markets th.m-sd .mii{position:static}
.crv{display:block;width:100%;max-width:120px;height:22px}.crv polyline{fill:none;stroke:var(--oi-sub);stroke-width:1.5;stroke-linecap:round;stroke-linejoin:round;vector-effect:non-scaling-stroke}
.crv.pos polyline{stroke:var(--oi-up)}.crv.neg polyline{stroke:var(--oi-down)}
.flw{position:relative;display:block;width:100%;max-width:130px;height:12px}.m-ga .oigauge{max-width:130px}
.mt tr:hover .oigauge s{background:var(--oi-text)}.mt tr:hover .oigauge b{box-shadow:0 0 0 2px var(--oi-raise)}
.flw::before{content:"";position:absolute;left:50%;top:1px;width:1px;height:10px;background:var(--oi-check)}
.flw i{position:absolute;top:4px;height:4px;border-radius:1px}.flw .pos{left:calc(50% + 2px);background:var(--oi-up)}.flw .neg{right:calc(50% + 1px);background:var(--oi-down)}
.wt{filter:blur(4px);opacity:.5;user-select:none}.mt .no td{height:44px;padding-left:48px;border-top:0;text-align:left;color:var(--oi-sub)}
.mnone{display:flex;align-items:center;gap:0 28px}.mnone b,.mfoot b{font-weight:500;color:var(--oi-text);margin-right:4px}
.oi-markets .mbtn{height:32px;margin-left:-16px;padding:0 14px;border:1px solid var(--oi-line2);border-radius:var(--oi-r-sm);color:var(--oi-text)}
.oi-markets .mmore{display:block;width:100%;height:44px;border-top:1px solid var(--oi-line)}.oi-markets .mmore:hover{background:var(--oi-raise)}
.mfoot{display:flex;gap:28px;padding:14px 20px 24px 48px;border-top:1px solid var(--oi-line);color:var(--oi-sub)}
.oi-markets button,.mt td,.mpop button{transition:background-color 80ms}
@media(min-width:900px){
 .mt.trend:not(.one) .m-ga{display:none}
 .mt.levels.ex .m-rg{display:none}
}
@media(min-width:900px) and (max-width:1023px){.mt .m-sd{padding-left:18px}.m-mk{--n:154}.m-px,.m-oc{--n:74}.m-ch{--n:78}.m-oi{--n:92}.m-fd{--n:104}}
@media(min-width:900px) and (max-width:1099px){.mt .m-vo{display:none}}
@media(min-width:900px) and (max-width:1179px){.mt.flows.ex .m-fs,.mt.flows.ex .m-fp,.mt.trend.one.ex .m-ga{display:none}}
@media(min-width:900px) and (max-width:909px){.mt.trend.one .m-ga{display:none}}
@media(min-width:1130px){.mt.trend:not(.one) .m-ga{display:table-cell}}
@media(min-width:900px) and (max-width:1233px){.mt.trend.ex:not(.one) .m-ga{display:none}}
@media(min-width:1124px){.mt.levels.ex .m-rg{display:table-cell}}
@media(max-width:899px){
 .oi-markets{padding-top:0;font-size:var(--oi-fs-phsm)}
 .mtop{padding:0 16px;overflow-x:auto;scrollbar-width:none}.mtabs{gap:20px}.mtop .grow,.mctl,.mfs{display:none}
 .mlb{flex-wrap:nowrap;margin:0;padding:0 8px;overflow-x:auto;scrollbar-width:none}.mtop::-webkit-scrollbar,.mlb::-webkit-scrollbar{display:none}
 .mpl button,.mtf button{position:relative;isolation:isolate;height:44px;padding:0 10px}.mpl [aria-pressed=true],.mpl button:hover,.mpl [aria-pressed=true]:hover{background:none}
 .mpl [aria-pressed=true]::before{content:"";position:absolute;inset:6px 0;border-radius:var(--oi-r-sm);background:var(--oi-chip);z-index:-1}
 .mcb{height:44px;display:flex;align-items:center;padding:0 8px 0 6px;border-bottom:1px solid var(--oi-line)}.m24{padding-left:10px;color:var(--oi-sub);font-size:var(--oi-fs-xs)}
 .oi-markets .micb{height:44px;min-width:40px;color:var(--oi-text)}.mcb [data-g=sort]{gap:0}.micb>.mi{width:18px;height:18px}
 .mcb .mii{position:static;width:32px;height:44px}.mcb .mii .mi{width:14px;height:14px}.mcb .mlate{margin-right:6px;font-size:var(--oi-fs-xs)}
 .mcb:has(.mlate) .mtf button{padding:0 8px}.mcb:has(.mlate) .micb{min-width:32px;padding:0 4px}.mcb .mlate~.mii,.mcb .mlate~[data-g=sheet] span{display:none}
 .mt,.mt tbody{display:block}.mt thead,.mt td{display:none}
 .mt tr{display:grid;grid-template-columns:auto auto minmax(0,1fr) 60px 108px;height:60px;padding:9px 16px 9px 52px;border-bottom:1px solid var(--oi-line);align-items:center}
 .mt.levels tr{grid-template-columns:auto auto minmax(0,1fr) 90px 76px}
 .mt td.m-mk,.mt td.m-px,.mt td.m-ch,.mt td.fa,.mt td.fb,.mt td.m-dr:not(.po):not(.mo),.mt td.m-lv,.mt.nc td.mo{display:block;height:auto;padding:0;border:0;line-height:20px}
 .mt td.m-sd.fa{display:contents}.mt td.m-sd.fa .lsb{grid-area:1/4/3/5;width:48px;margin:0}.mt td.m-sd.fa b{grid-area:1/5/2/6;text-align:right;line-height:20px}.mt td.m-sd.fb .lsb{display:none}
 .mt:not(.nc):has(td.m-sd.fa) tr{grid-template-columns:auto auto minmax(0,1fr) 48px 130px}
 .mt.nc td.m-fs,.mt.nc td.m-fp{display:none}
 .mt tbody tr[data-coin]:hover td{background:none}.mt tbody tr[data-coin]:active{background:var(--oi-raise)}
 .mt td.m-mk{grid-area:1/1/2/4;min-width:0}.m-mk .lk{font-size:var(--oi-fs-ph);line-height:20px}.m-mk .logo{position:absolute;left:16px;top:18px;width:24px;height:24px;margin:0}
 .mt.levels td.m-mk{grid-area:1/1/2/6;max-width:calc(100% - 192px)}.mt td.m-lv{grid-area:1/1/2/6;justify-self:end}
 .mt td.m-px{grid-area:2/1/3/2}.mt td.m-ch{grid-area:2/2/3/3;margin-left:5px}.mt td.m-px,.mt td.m-ch,.mt td.fb{line-height:17px}
 .mt td.m-dr{grid-area:1/4/3/5}.mt.levels td.m-rg:not(.po):not(.mo){grid-area:2/4/3/5;padding-right:14px}
 .mt td.fa{grid-area:1/5/2/6;margin:0;font-size:var(--oi-fs-ph);line-height:20px}.mt td.fb{grid-area:2/5/3/6;margin:0}.mt td.fb::before{content:attr(data-n) " ";color:var(--oi-sub)}
 .mt td.fa,.mt td.fb,.mt td.m-lv{text-align:right}.mt .wait td.m-oc{display:block;grid-area:1/5/2/6;height:auto;border:0;padding:0}
 .mt tr.no{display:block;height:auto;min-height:60px;padding:12px 16px}.mt .no td{display:block;height:auto;padding:0}.mnone{flex-wrap:wrap;gap:6px 12px}.mnone span{width:100%}.mnone b,.mfoot b{display:block}
 .oi-markets .mbtn{height:36px;margin:0}.oi-markets .mmore{border-top:0;border-bottom:1px solid var(--oi-line)}.mfoot{flex-direction:column;gap:6px;padding:14px 16px 24px;border-top:0}
}
@media(max-width:374px){.mcb{overflow-x:auto;scrollbar-width:none}.mcb .mtf button{padding:0 6px}.mcb .micb{min-width:28px;padding:0 5px}}
""", *ROOTS)


#: WHAT THE SCRIPT DRAWS WITH, THE SERVER'S OWN: the names, the columns, the icons
_K = {"say": SAY, "changed": "Changed on another page", "fn": FIGURES, "short": SHORT, "icons": ICONS, "all": ALL_LISTS, "groups": list(LEVEL_GROUPS), "periods": PERIODS,
      "zones": ZONES, "ends": ENDS, "toned": TONED, "units": FIXED_UNITS, "ab": CURVE_ALPHABET, "wait": WAIT_ROWS, "na": NA,
      "nomatch": NO_MATCH, "drawn": DRAWN}
#: THE PAGE'S SCRIPT (framing 107): it draws the table from the page's facts exactly as `board` writes it — the same ranking,
#: statuses and texts —, keeps the theme, the list and its place, and the lists on the server (`/api/markets/columns`)
SCRIPT = r"""(function(){
var E=document.getElementById("oidata");if(!E)return;var D=JSON.parse(E.textContent),C=null,F=D.facts,M=D.metrics,K=@K@,I=K.icons;
function el(i){return document.getElementById(i);}
var PG=document.querySelector(".oi-markets"),B=el("oitable");if(!PG||!B)return;
//: THE THEMES (M2): a theme as the user changed it, else as the product proposes it; Overview is Movers (framing 93), a
//: retired view's name the first theme. « ALL » (framing 107) is a view of the theme's lists, its place −1, never saved
function vid(v){v=D.renamed[v]||v;return D.proposed[v]?v:D.first;}
function cp(x){return JSON.parse(JSON.stringify(x));}
function viewCols(o){var g=(o.custom||{})[o.view];return cp(g?g.columns:D.proposed[o.view]);}
//: A COLUMN OF IDEAS KEPT IS SET ASIDE (Strategies mandate §6): kept in the setting as saved, never drawn
function real(s){return !!s&&s.kind!=="ideas";}
function has(o,i){return i===-1?!!K.all[o.view]:real(o.columns[i]);}
//: THE LIST OPEN IN EACH THEME: a phone keeps it on the device (D3: « conserve-le »), a computer for the visit
var TAB={},SORT=null,N=D.top;
function tabOf(o){var t=TAB[o.view];if(t==null&&innerWidth<900){try{var x=localStorage.getItem("oiTab."+o.view);if(x!=null)t=+x;}catch(e){}}
  return t!=null&&!isNaN(t)&&has(o,t)?t:null;}
function pick(i){C.phone=TAB[C.view]=i;SORT=null;N=D.top;if(innerWidth<900)try{localStorage.setItem("oiTab."+C.view,String(i));}catch(x){}}
//: WITHOUT A CHOICE (`columns.landing`): « All », else the first list that holds enough rows, else the fullest
function landing(){if(K.all[C.view])return -1;var best=0,bn=-1;for(var i=0;i<C.columns.length;i++){if(!real(C.columns[i]))continue;
  var n=ranked(C.columns[i]).length;if(n>=D.fill)return i;if(n>bn){bn=n;best=i;}}return best;}
//: AN ADDRESS'S TYPES AND PERIOD, FOR THE VISIT: null, the saved setting's (`C.base`, the setting as kept)
var VT=null,VP=null;
function visitScope(sc){return VT===null&&VP===null?sc:Object.assign({},sc||{},VT===null?{}:{types:VT.slice()},VP===null?{}:{tf:VP});}
//: AN OPEN PAGE KEEPS THE THEME AND THE LIST IT SHOWS (independent review before UX-M2): another device's choice opens
//: next time
function adopt(j){var o={v:j.v,base:j.scope,scope:visitScope(j.scope),scope_v:j.scope_v,views_v:j.views_v,view:vid(C?C.view:j.view),custom:cp(j.custom||{})},was=C&&C.phone;
  o.columns=viewCols(o);o.phone=tabOf(o);if(o.phone==null&&was!=null&&has(o,was))o.phone=was;C=o;if(C.phone==null)C.phone=landing();}
function esc(s){return String(s).replace(/[&<>"']/g,function(c){return {"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#x27;"}[c];});}
function key(m,w,src){return m+"|"+(w||"")+(src&&src!==M[m].source?"|"+src:"");}
function num(t){var s=String(t==null?"":t).trim().replace(/−/g,"-").replace(/[,$%×]/g,"");
  var m=/^(-?\d+(?:\.\d+)?)\s*([KMBkmb]?)$/.exec(s);if(!m)return null;return +m[1]*({"":1,K:1e3,M:1e6,B:1e9})[m[2].toUpperCase()];}
function holds(x,op,v){var a=num(v[0]);if(op==="above")return x>a;if(op==="below")return x<a;if(op==="at_least")return x>=a;
  if(op==="at_most")return x<=a;return a<=x&&x<=num(v[1]);}
function conds(s){var o=[];if(s.filter)o.push([s.metric,s.filter_window||s.window,s.filter.op,s.filter.v]);
  (s.where||[]).forEach(function(c){o.push([c.metric,c.window,c.op,c.v]);});return o;}
//: A THRESHOLD JUDGES THE VALUE AS SHOWN (`columns.as_shown`): its rounded figure where it differs
function sv(f,k){var s=f.s&&f.s[k];return s!=null?s:f.v[k];}
//: NOT READ IS UNKNOWN (`columns.status`), never « no », never shown
function status(f,s){var held=conds(s).map(function(c){var x=sv(f,key(c[0],c[1]));return x==null?null:holds(x,c[2],c[3]);});
  if((s.type||"All")!=="All")held.push(f.type?f.type===s.type:null);
  if(s.trend){var tr=(f.tr||{})[D.tunit];held.push(tr==null?null:tr===s.trend);}
  if(s.level){var lv=(f.lv||{})[s.level];held.push(lv==null?null:lv.x<=num(s.pct||D.lpct));}
  if(held.indexOf(false)>=0)return "failed";if(f.v[key(s.metric,s.window,s.source)]==null||held.indexOf(null)>=0)return "unknown";return "in";}
//: THE PAGE'S FILTERS (`columns.admit`): the 24h volume always over 24 hours, funding in its unit, the rest on the period
function fixed(){return D.fixed.indexOf(C.view)>=0;}
function period(){return fixed()?"24h":(C.scope||{}).tf||"24h";}
function cwin(c,tf){return c.metric==="funding"?(c.unit||c.window||"%/yr"):c.metric==="volume_usd"?"24h":tfw(c.metric,tf||"24h");}
function admit(f,scope){var sc=scope||C.scope||{},u=false,ty=sc.types||[],wh=sc.where||[];
  if(ty.length){if(!f.type)u=true;else if(ty.indexOf(f.type)<0)return "failed";}
  for(var i=0;i<wh.length;i++){var c=wh[i],x=sv(f,key(c.metric,cwin(c,fixed()?"24h":sc.tf),c.source));if(x==null){u=true;continue;}
    if(!holds(x,c.op,c.v))return "failed";}return u?"unknown":"in";}
//: A LIST AT THE PAGE'S PERIOD (`columns.effective`): funding's unit its own; a condition on a retired window not read
var RETIRED={"12h":1,"30d":1,"72h":1};
function tfw(m,tf){if(m==="funding"||!M[m].windows.length)return null;if(m==="volatility")return "1D";
  return (m==="rsi"||m==="adx")?({"24h":"1D","7d":"1W"}[tf]||tf):tf;}
function effective(s){var tf=(C.scope||{}).tf||"24h",o=cp(s);if(fixed())return o;
  if(s.metric!=="funding"&&M[s.metric].windows.length){o.window=tfw(s.metric,tf);if(RETIRED[s.window]&&s.filter)o.filter_window="retired";}
  if(o.where)o.where=o.where.map(function(c){return c.metric==="funding"||!M[c.metric].windows.length?c
    :Object.assign({},c,{window:RETIRED[c.window]?"retired":tfw(c.metric,tf)});});return o;}
function sorted(r,o,z){var ab=o==="largest"||o==="smallest",sg=o==="highest"||o==="largest"?-1:1,v={};
  r.forEach(function(c){var x=z(c);v[c]=x==null?null:ab?Math.abs(x):x;});
  return r.sort(function(a,b){var x=v[a],y=v[b];if(x==null||y==null)return x==null?(y==null?(a<b?-1:1):1):-1;return sg*(x-y)||(a<b?-1:a>b?1:0);});}
function ranked(s,scope){s=effective(s);var k=key(s.metric,s.window,s.source);
  return sorted(Object.keys(F).filter(function(c){return admit(F[c],scope)==="in"&&status(F[c],s)==="in";}),s.order||"highest",function(c){return F[c].v[k];});}
//: « ALL »'S MARKETS (`columns.in_all`): Levels', those of its lists; Movers', every one the page's filters admit
function inAll(scope){var a=K.all[C.view],got={},k=key(a.metric,tfw(a.metric,period()));
  if(C.view==="levels")C.columns.filter(real).forEach(function(s){ranked(s,scope).forEach(function(c){got[c]=1;});});
  else Object.keys(F).forEach(function(c){if(admit(F[c],scope)==="in")got[c]=1;});
  return sorted(Object.keys(got),a.order,function(c){return F[c].v[k];});}
function rowsIn(i,scope){return i===-1?inAll(scope):real(C.columns[i])?ranked(C.columns[i],scope):[];}
//: WHICH LEVEL A ROW SPEAKS OF (`columns.nearest`): its list's, else the nearest among the lists that hold it
var NEAR={};
function nearest(){var out={};if(C.view!=="levels")return out;K.groups.slice().reverse().forEach(function(g){C.columns.forEach(function(s){
  if(!real(s)||s.level!==g)return;ranked(s).forEach(function(c){var x=F[c].lv[g].x;if(!out[c]||x<out[c][0])out[c]=[x,g];});});});return out;}
function spec(){var s=C.columns[C.phone];return C.phone===-1?K.all[C.view]:real(s)?s:D.proposed[C.view][0];}
function group(c){return C.view!=="levels"?null:spec().level||(NEAR[c]||[])[1]||null;}
function order(){var s=spec();return SORT||{m:s.metric,o:s.order||"highest"};}
function sort(r){if(!SORT)return r;var m=SORT.m,k=m==="level"?null:fkey(m);return sorted(r.slice(),SORT.o,function(c){
  if(k)return F[c].v[k];var g=group(c),l=g&&F[c].lv[g];return l?l.x:null;});}
//: A LIST'S NAME AS SHOWN (`columns.list_name`), a figure's with its candles (`figure_name`)
function name(s){return K.say[s.name]||s.name||K.fn[s.metric];}
function win(m){var s=spec();if(m==="funding")return "%/yr";if(fixed())return s.metric===m&&s.window||K.units[m]||tfw(m,"24h");return tfw(m,(C.scope||{}).tf||"24h");}
function named(m){return K.fn[m]+(m==="rsi"||m==="adx"?" "+win(m).toLowerCase():"");}
function fkey(m){return key(m,win(m),m===spec().metric?spec().source:null);}
function slug(c){return c.toLowerCase().replace(/[^a-z0-9]+/g,"-").replace(/^-+|-+$/g,"");}
function href(c){var i=C.phone,h="/asset/"+slug(c)+"/"+(i>=0?"?from="+i:"");
  return VT===null?h:h+(i>=0?"&":"?")+"theme="+encodeURIComponent(C.view)+VT.map(function(t){return "&type="+encodeURIComponent(t);}).join("");}
//: THE DRAWINGS, as `columns.range_drawing`, `gauge`, `flow_bar`, `curve_drawing` write them
function per(x){var n=Math.floor(x*1000+.5);return Math.floor(n/10)+(n%10?"."+n%10:"")+"%";}
function range(l){if(!l||l.p==null)return "";var x=l.p,hi=/High$/.test(l.l),e=hi?.76:.24;
  return '<span class="oigauge"><s style="left:'+per(Math.min(x,e))+";width:"+per(Math.abs(x-e))+'"></s><i'+(hi?"":" class=on")+'></i><i class="hi'+(hi?" on":"")+'"></i><b style="left:'+per(x)+'"></b></span>';}
function gauge(x){return x==null?"":'<span class="oigauge rs"><i'+(x<=30?" class=on":"")+'></i><i class="hi'+(x>=70?" on":"")+'"></i><b style="left:'+per(x/100)+'"></b></span>';}
function flow(x){return x==null?"":'<span class="flw"><i class="'+(x<0?"neg":"pos")+'" style="width:'+per(Math.max(.015,Math.min(.48,Math.abs(x)/16*.48)))+'"></i></span>';}
function curve(t,cl){if(!t)return "";var n=t.length-1,p=[];for(var i=0;i<=n;i++)p.push(Math.floor(i*1200/n+.5)/10+","
  +(20+Math.floor((61-K.ab.indexOf(t.charAt(i)))*180/61+.5))/10);
  return '<svg class="crv '+cl+'" viewBox="0 0 120 22" preserveAspectRatio="none"><polyline points="'+p.join(" ")+'"/></svg>';}
function sign(x){return !x?"":x>0?"pos":"neg";}
function level(l,g,nm){if(!l)return "";var w=!K.periods[g]||nm===K.periods[g]?l.l:K.periods[g]+" "+l.l;
  return '<span class="lab">'+esc(l.x===0?"At":l.n)+"</span> "+esc(w);}
function tagOf(st){return st&&st!=="On the book"?'<span class="'+(st==="Short"?"pill side short":"pill side")+'">'+esc(st)+"</span>":"";}
//: THE COLUMNS (`columns.table_columns`), a phone's two figures (`phone_figures`)
function cols(){var s=spec(),z=K.zones[C.view].filter(function(c){return !(c[3]==="1D"&&s.trend);}),all=K.ends[0].concat(z,K.ends[1]);
  if(!all.some(function(c){return c[2]===s.metric;}))z.unshift(["m-ex","",s.metric,""]);return K.ends[0].concat(z,K.ends[1]);}
function pair(m){var v=C.view;if(v==="levels")return [null,m==="level"||m==="price_change"?"oi_change":m];
  return [m,v==="trend"?(m==="rsi"?"adx":"rsi"):v==="movers"?(m==="volume_usd"?"volume_x":"volume_usd"):v==="positioning"?(m==="top_long"?"retail_long":m==="funding"?"oi_change":"funding")
    :m==="oi_change"?"funding":"oi_change"];}
function arrow(o){var z=o==="largest"||o==="smallest",up=o==="lowest"||o==="smallest";
  return (z?'<span class="pms" title="Largest move, up or down">±</span>':"")+'<span class="mar'+(up?" asc":"")+'">'+I.sort+"</span>";}
function row(c,cs,pr,m){var f=F[c],g=group(c),l=g&&f.lv[g],nm=C.phone===-1?"All":name(spec()),i=c.indexOf(":"),sh=esc(i<0?c:c.split(":").pop()),on=!!STARS[c];
  return '<tr data-net="main" data-coin="'+esc(c)+'"><td class="m-st"><button type="button" class="mstar" data-star="'+esc(c)+'" aria-pressed="'+on+'" aria-label="'
    +(on?"Remove ":"Add ")+sh+(on?" from":" to")+' watchlist"></button></td>'+cs.map(function(x){var cl=x[0],k=x[3],mt=x[2],b="",ex="",tn="",t;
    if(k==="market")b='<a class="lk" href="'+esc(D.hrefs[c]||href(c))+'"'+(g?" data-lv="+g:"")+'><img class="logo" src="'+esc("https://app.hyperliquid.xyz/coins/"+c+".svg")
      +'" alt="" loading="lazy" onerror="this.style.visibility=\'hidden\'"><span class="tk">'+sh+"</span>"+(i<0?"":'<span class="dex">'+esc(c.slice(0,i))+"</span>")+tagOf(D.states[c])+"</a>";
    else if(k==="price"){b=esc(f.px);ex=" data-px";}
    else if(k==="level")b=level(l,g,nm);
    else if(k==="range")b=range(l);
    else if(k==="curve")b=curve((f.c||{})[period()],sign(sv(f,fkey("price_change"))));
    else if(k==="gauge")b=gauge(f.v["rsi|4h"]);
    else if(k==="flow"){b=flow(f.v[fkey(mt)]);cl+=mt===m?"":" po";}
    else if(k==="1D"||k==="4h"){t=(f.tr||{})[k];b=t==="up"?"Up":t==="down"?"Down":t==="none"?'<span class="lab">None</span>':K.na;}
    else{var fk=fkey(mt);t=f.t[fk];b=t==null?(mt.indexOf("spot")>=0&&f.type!=="Crypto"?"":K.na):esc(t);if(t!=null&&K.toned.indexOf(mt)>=0)tn=sign(sv(f,fk));
      if(k==="split")b=(t==null?"":'<i class="lsb" style="--l:'+sv(f,fk).toFixed(0)+'%"></i>')+"<b>"+b+"</b>";
      if(mt===pr[0])cl+=" fa";else if(mt===pr[1]){cl+=" fb";ex=' data-n="'+esc(K.short[mt]||K.fn[mt])+'"';}}
    return '<td class="'+cl+(tn?" "+tn:"")+'"'+ex+">"+b+"</td>";}).join("")+"</tr>";}
function none(){return !!D.stale||!Object.keys(F).length;}
//: NOTHING READ FOR A LIST (`columns.nothing_read`): no count on its pill, never « 0 »
function nothingRead(s){var e=effective(s),a=0,u=0;Object.keys(F).forEach(function(c){var ad=admit(F[c]);if(ad==="failed")return;a++;
  var st=status(F[c],e);if(st==="unknown"||(st==="in"&&ad==="unknown"))u++;});return a>0&&u===a;}
//: ONE FOOT PER THEME (`columns.table_foot`): for how many of the page's markets a figure is missing
function foot(){var cs=Object.keys(F).filter(function(c){return admit(F[c])==="in";}).map(function(c){return F[c];}),tf=period(),v=C.view,h;
  if(v==="flows")return ["spot_cvd_pct","cvd_perps_pct"].map(function(m){var k=key(m,tf),no=0,thin=0,flat=0;cs.forEach(function(f){
    if(f.v[k]==null)return no++;var vs=sv(f,key("volume_spot",tf));if(m==="spot_cvd_pct"&&vs!=null&&vs<D.sfloor)return thin++;if(Math.abs(sv(f,k))<D.pressure)flat++;});
    return "<span><b>"+K.fn[m]+"</b> No data for "+no+(flat?", no clear pressure "+flat:"")+(thin?", too thin "+thin:"")+"</span>";}).join("");
  h={levels:function(f){return K.groups.every(function(g){return f.lv[g];});},trend:function(f){return f.tr["1D"]&&f.v["adx|1D"]!=null&&f.v["rsi|4h"]!=null;},
    movers:function(f){return f.v[key("volume_x",tf)]!=null;}}[v];var n=h?cs.filter(function(f){return !h(f);}).length:0;
  return n?"<span>"+(v==="movers"?"<b>Rel. volume</b> ":"")+"No data for "+n+"</span>":"";}
function narrowed(){var sc=C.scope||{},w=sc.where||[],f=D.floor;return !!(sc.types||[]).length||w.length!==1||w[0].metric!==f.metric||w[0].op!==f.op||JSON.stringify(w[0].v)!==JSON.stringify(f.v);}
function empty(ft){if(narrowed()&&rowsIn(C.phone,{tf:(C.scope||{}).tf,types:[],where:[D.floor]}).length)return K.nomatch;return ft&&C.view!=="movers"?ft:"None right now";}
function src(m){return m==="spot_cvd_pct"||m==="cvd_perps_pct"||m==="top_long"?'<button type="button" class="mii" data-g="source" data-m="'+m+'" aria-label="Sources of '+K.fn[m]+'">'+I.info+"</button>":"";}
function periods(){var t=(C.scope||{}).tf||"24h";return '<span class="mpl mtf" role="group" aria-label="Period">'+D.tfs.map(function(x){
  return '<button type="button" data-tf="'+x+'" aria-pressed="'+(x===t)+'">'+x+"</button>";}).join("")+"</span>";}
function set(e,html){if(e&&e.innerHTML!==html)e.innerHTML=html;}
function pill(i,n){var on=i===C.phone,s=C.columns[i],b=none();return '<button type="button" data-l="'+i+'" aria-pressed="'+on+'"'+(on||n||b?"":" class=zero")+"><span>"+esc(i<0?"All":name(s))+"</span>"
  +(b||(i>=0&&!n&&nothingRead(s))?"":"<b>"+n+"</b>")+(on&&i>=0?I.chev:"")+"</button>";}
//: DRAWN AS `columns.board` WRITES IT. THE KEYBOARD STAYS WHERE IT WAS: the control drawn again takes the focus back
function draw(){if(!has(C,C.phone))C.phone=landing();var a=document.activeElement,back=null,late=D.stale?'<span class="mlate">Data delayed</span>':"",s=spec(),o=order(),b=none();
  if(a&&PG.contains(a)){["view","l","tf","sort","g","star"].some(function(k){if(a.dataset[k]==null)return false;
      back="[data-"+k+'="'+CSS.escape(a.dataset[k])+'"]'+(a.dataset.m?'[data-m="'+a.dataset.m+'"]':"");return true;});
    if(!back&&a.matches(".lk"))back='tr[data-coin="'+CSS.escape(a.closest("tr").dataset.coin)+'"] .lk';if(back&&a.closest(".mcb"))back=".mcb "+back;}
  NEAR=nearest();
  set(el("oithemes"),D.views.map(function(v){var on=v[0]===C.view;return '<button type="button" class="'+(on?"on":"")+'" data-view="'+v[0]+'" role="tab" aria-selected="'+on+'">'+esc(v[1])+"</button>";}).join(""));
  set(el("oictl"),late+(fixed()?"":periods()));
  var open=rowsIn(C.phone),at=[];if(K.all[C.view])at.push(-1);C.columns.forEach(function(x,i){if(real(x))at.push(i);});
  set(el("oilists"),'<span class="mpl">'+at.map(function(i){return pill(i,(i===C.phone?open:rowsIn(i)).length);}).join("")+"</span>"
    +(C.columns.length<D.tcols?'<button type="button" class="micb" data-g="new" aria-label="New list">'+I.plus+"</button>":""));
  var X=window.oiFilters,n=X&&X.count?X.count():0;
  set(el("oicbar"),(fixed()?'<span class="m24">Change 24h</span>':periods())+'<span class="grow"></span>'+late+src(o.m)
    +'<button type="button" class="micb" data-g="sort" aria-haspopup="dialog">'+esc(named(o.m))+arrow(o.o)+'</button><button type="button" class="micb" data-g="sheet" aria-label="Filters">'+I.filter+"<span>"+(n||"")+"</span></button>");
  var cs=cols(),r=b?[]:held(sort(open)),pr=pair(o.m),ft=b?"":foot(),body;
  if(b)body=new Array(K.wait+1).join('<tr class="wait"><td class="m-st"></td>'+cs.map(function(x){return '<td class="'+x[0]+'">'+(x[0].indexOf("m-dr")===0?"":'<span class="wt">'+(x[3]==="market"?"MARKET":"00.0%")+"</span>")+"</td>";}).join("")+"</tr>");
  else body=r.slice(0,N).map(function(c){return row(c,cs,pr,o.m);}).join("")||'<tr class="no"><td colspan="'+(cs.length+1)+'"><div class="mnone">'+empty(ft)+"</div></td></tr>";
  var ex=cs.some(function(x){return x[0]==="m-ex";});
  set(B,'<table class="mt '+C.view+(ex?" ex":"")+(s.trend?" one":"")+(K.drawn[C.view]&&K.drawn[C.view].indexOf(o.m)<0?" nc":"")+'"><thead><tr><th class="m-st"></th>'+cs.map(function(x){var m=x[2];
      if(m==null||x[3]==="flow")return '<th class="'+x[0]+'" scope="col">'+x[1]+"</th>";var on=m===o.m,w=x[1]||named(m);if(fixed()&&(m==="price_change"||m==="oi_change"))w+=" 24h";
      return '<th class="'+x[0]+(on?" sorted":"")+'" scope="col"'+(on?" aria-sort="+(/largest|smallest/.test(o.o)?"other":o.o==="lowest"?"ascending":"descending"):"")
        +'><button type="button" data-sort="'+m+'">'+esc(w)+(on?arrow(o.o):"")+"</button>"+src(m)+"</th>";}).join("")+"</tr></thead><tbody>"+body+"</tbody></table>"
    +(r.length>N?'<button type="button" class="mmore" data-g="more">Show '+Math.min(D.top,r.length-N)+" more</button>":"")+(ft&&r.length?"<div class=mfoot>"+ft+"</div>":""));
  if(X)X.draw();
  if(back&&!document.activeElement.closest(".cpop")){var t=PG.querySelector(back);if(t&&t!==document.activeElement)t.focus({preventScroll:true});}
  if(window.oiRepaint)window.oiRepaint();}
//: THE OPEN LIST IN SIGHT ON A PHONE, its pills scrolled to it when it is chosen
function show(){var a=PG.querySelector(".mls [aria-pressed=true]"),b=PG.querySelector(".mlb");if(a&&b&&innerWidth<900)b.scrollLeft=Math.max(0,a.offsetLeft+a.offsetWidth/2-innerWidth/2);}
function count(sc){var n=0;Object.keys(F).forEach(function(c){if(admit(F[c],sc)==="in")n++;});return n;}
//: A HEAD (BUILD-NOTES, « ± »): its first order, the other way, then the list's own; for the visit
function turn(m){var s=spec(),o=order(),f=m==="level"?"lowest":"highest",g=f==="highest"?"lowest":"highest";
  SORT=o.m!==m||/largest|smallest/.test(o.o)?{m:m,o:f}:o.o===f?{m:m,o:g}:SORT&&(s.metric!==m||s.order!==f)?null:{m:m,o:f};N=D.top;draw();kept();}
//: THE MINUTE'S FIGURES DRAWN IN PLACE (2026-11-03): never a reload. A RENDER OLDER THAN THE SETTING THIS PAGE HOLDS NEVER
//: REPLACES IT (lot L1): the versions decide; nor one being saved here
function newer(a,b){return (a.v||0)>=(b.v||0)&&(a.scope_v||0)>=(b.scope_v||0)&&(a.views_v||0)>=(b.views_v||0);}
function same(a,b){return (a.v||0)===(b.v||0)&&(a.scope_v||0)===(b.scope_v||0)&&(a.views_v||0)===(b.views_v||0);}
function refresh(nd){F=nd.facts;D.states=nd.states;D.hrefs=nd.hrefs;D.stale=nd.stale;D.late_at=nd.late_at;
  var busy=saving()||(window.oiFilters&&window.oiFilters.busy()),was=C.view,at=C.phone;if(newer(nd.config,C)&&!busy)adopt(nd.config);
  //: UNDER THE FINGER, THE ORDER SHOWN KEPT (M2), the new one at the first calm instant
  if(busyHand()&&C.view===was&&C.phone===at){HOLD=orders();draw();HOLD=null;calm();}else draw();}
//: A CAPTURE THAT AGES PAST `late_at` WHILE THE PAGE IS OPEN is no longer shown as current (D4)
function age(){if(D.stale||!D.late_at||Date.now()<=D.late_at)return;D.stale=true;F={};draw();}
setInterval(age,15000);document.addEventListener("visibilitychange",age);
//: THE SETTING KEPT, AT THE PAGE'S OPENING AND ON ITS RETURN (Vincent, 2026-11-09): the server's adopted when newer
function fresh(){fetch("/api/markets/columns",{cache:"no-store"}).then(function(r){return r.json();}).then(function(j){
  if(!j||!j.ok||!j.columns||saving()||(window.oiFilters&&window.oiFilters.busy()))return;
  if(!newer(j,C)||same(j,C))return;adopt(j);N=D.top;draw();}).catch(function(){});}
//: THE SETTING (`sc`) UNDER WHAT IS VISITED: `t`, `p` say the visit's types and period, else they stay
function setScope(sc,v,t,p){if(t!==undefined)VT=t;if(p!==undefined)VP=p;C.base=sc;C.scope=visitScope(sc);if(v!=null)C.scope_v=v;N=D.top;draw();}
//: BACK FROM AN ASSET, THE THEME, THE LIST, ITS ORDER, ITS FILTERS, ITS ROWS AND THE SCROLL AS THEY WERE (M2): the
//: session's. EACH ACCOUNT'S, NEVER ANOTHER'S: the record names its account; on a common page that is known with its part
function who(){return document.documentElement.getAttribute("data-account")||"";}
var GONE=false,PEND=null,T0=Date.now();
function kept(){if(GONE)return;try{sessionStorage.setItem("oiBack",JSON.stringify({a:who(),v:C.view,y:window.scrollY,n:N,t:VT,p:VP,i:C.phone,s:SORT}));}catch(x){}}
function apply(g){if(!g||!D.proposed[g.v])return false;
  if(Array.isArray(g.t))VT=g.t.filter(function(t){return D.types.indexOf(t)>0;});if(D.tfs.indexOf(g.p)>=0)VP=g.p;C.scope=visitScope(C.base);
  if(g.v!==C.view){C.view=g.v;C.columns=viewCols(C);C.phone=tabOf(C);if(C.phone==null)C.phone=landing();}
  if(Number.isInteger(g.i)&&has(C,g.i))C.phone=TAB[C.view]=g.i;
  if(g.s&&(K.fn[g.s.m]||0)&&D.flip[g.s.o]&&cols().some(function(c){return c[2]===g.s.m;}))SORT={m:g.s.m,o:g.s.o};
  N=g.n>D.top?Math.min(+g.n||0,2000):D.top;return {y:+g.y||0};}
function restore(){var g=null;try{g=JSON.parse(sessionStorage.getItem("oiBack")||"null");}catch(x){}
  if(!g)return false;if(document.querySelector(".oi-part")||(g.a||"")!==who()){PEND=g;return false;}return apply(g);}
//: ONLY WHILE THE PAGE OPENS (code review of 8f8ee15a): a part answered after a gesture never moves it
function pended(a){var g=PEND,b;PEND=null;if(!g||Date.now()-T0>3000||(g.a||"")!==a||!(b=apply(g)))return false;draw();if(b.y)window.scrollTo(0,b.y);return true;}
var KT=0,LS=0;window.addEventListener("scroll",function(){LS=Date.now();if(!KT)KT=setTimeout(function(){KT=0;kept();},150);},{passive:true});
window.addEventListener("pagehide",kept);
//: THE LIST NEVER REORDERS UNDER THE FINGER (M2): while a finger or the pointer is on the table, or it scrolled in the last
//: 3 seconds, the minute's figures replace the shown ones in place; the new order at the first calm instant, the row at the
//: top of the screen kept at its height
var TOUCH=false,OVER=false,HOLD=null,CALM=0;
B.addEventListener("pointerdown",function(e){if(e.pointerType!=="mouse")TOUCH=true;},{passive:true});
B.addEventListener("touchstart",function(){TOUCH=true;},{passive:true});
["pointerup","pointercancel","touchend","touchcancel"].forEach(function(k){document.addEventListener(k,function(e){
  if(!e.pointerType||e.pointerType!=="mouse")TOUCH=false;},{passive:true});});
B.addEventListener("pointerover",function(e){if(e.pointerType==="mouse")OVER=true;});
B.addEventListener("pointerleave",function(e){if(e.pointerType==="mouse")OVER=false;});
function busyHand(){return TOUCH||OVER||Date.now()-LS<3000;}
function orders(){var m={};B.querySelectorAll("[data-coin]").forEach(function(r,k){m[r.dataset.coin]=k;});return m;}
function held(r){var m=HOLD;return m?r.slice().sort(function(a,b){return (a in m?m[a]:1e9)-(b in m?m[b]:1e9);}):r;}
function calm(){if(CALM)return;CALM=setInterval(function(){if(busyHand())return;clearInterval(CALM);CALM=0;var a=null,r;
  [].some.call(B.querySelectorAll("tbody [data-coin]"),function(e){var b=e.getBoundingClientRect();if(b.bottom>60){a={c:e.dataset.coin,y:b.top};return true;}});draw();
  if(a&&window.scrollY>0&&(r=B.querySelector('[data-coin="'+CSS.escape(a.c)+'"]')))window.scrollBy(0,r.getBoundingClientRect().top-a.y);},500);}
//: AN ADDRESS'S THEME, LIST, TYPES AND PERIOD (`?theme=&col=&type=&tf=`), FOR THE VISIT, nothing saved; only known words.
//: A LIST NAMED BY ITS SAVED NAME'S FIRST WORDS (« downtrend », « most-traded »), never its display name; its place too
function origin(s){var ps=D.proposed[C.view]||[],sig=function(p){return [p.metric,p.level,p.trend,(p.where||[]).map(function(c){return c.metric+(num(c.v[0])<0?"-":"");}).slice(0,2)].join("|");},f=function(t){return ps.filter(t)[0];};
  return f(function(p){return p.name===s.name;})||(s.reading&&f(function(p){return p.reading===s.reading;}))||f(function(p){return sig(p)===sig(s)&&!C.columns.some(function(x){return x!==s&&x.name===p.name;});})||null;}
function colOf(col){var cs=C.columns,i,w=function(s){return s&&slug((s.name||M[s.metric].name).split(" · ")[0]);};if(col==null)return null;
  if(col==="all")return has(C,-1)?-1:null;if(/^\d+$/.test(col))return has(C,+col)?+col:null;
  for(i=0;i<cs.length;i++)if(real(cs[i])&&w(cs[i])===col)return i;for(i=0;i<cs.length;i++)if(real(cs[i])&&w(origin(cs[i]))===col)return i;return null;}
function entry(){var q=new URLSearchParams(location.search),th=q.get("theme"),ty=[].concat.apply([],q.getAll("type").map(function(x){return x.split(",");})).filter(function(x){return D.types.indexOf(x)>0;}),
    col=q.get("col"),tf=q.get("tf"),theme=D.views.some(function(v){return v[0]===th;});tf=D.tfs.indexOf(tf)>=0?tf:null;
  if(!theme&&!ty.length&&col==null&&!tf)return false;
  if(ty.length||(theme&&col!=null))VT=ty;VP=tf;C.scope=visitScope(C.base);
  if(theme&&th!==C.view){C.view=th;C.columns=viewCols(C);C.phone=tabOf(C);}
  var k=colOf(col);if(k!=null)C.phone=TAB[C.view]=k;if(C.phone==null)C.phone=landing();
  try{["theme","type","col","tf"].forEach(function(x){q.delete(x);});var rest=q.toString();
    history.replaceState(history.state,"",location.pathname+(rest?"?"+rest:"")+location.hash);}catch(x){}return true;}
//: ONE SAVE AT A TIME, THE LATEST WINS (independent review of L3): the change shown at once; one request in flight, the
//: next sent with the version the previous one returned; refused or failed, what is saved comes back, and it is said —
//: « Try again » asks for the change again, only on the setting it was made on: another page's is never written over
var CK=null,WV=false,CB=false;
function saving(){return CB||WV;}
function save(columns,at){if(!saving())CK=cp(C);var p=D.proposed[C.view];
  if(JSON.stringify(columns)===JSON.stringify(p))delete C.custom[C.view];else C.custom[C.view]={columns:cp(columns)};
  C.columns=columns;if(at!=null){TAB[C.view]=C.phone=at;SORT=null;}WV=true;draw();if(!CB)cflush();}
function connect(){if(window.oiFilters&&window.oiFilters.close)window.oiFilters.close();return window.oiWalletLoad(function(){window.oiWallet.open();});}
function post(u,b){return fetch(u,{method:"POST",headers:{"Content-Type":"application/json","X-OI-Decide":"1"},body:JSON.stringify(b)});}
//: THE THEME CHOSEN IS NAVIGATION: shown at once, kept for the next opening, never refused
function setView(id){PEND=null;C.view=vid(id);C.columns=viewCols(C);C.phone=tabOf(C);SORT=null;N=D.top;if(C.phone==null)C.phone=landing();
  draw();kept();post("/api/markets/columns",{view:id}).catch(function(){});}
function cflush(){var tried=cp(C.custom),view=C.view,at=C.phone;CB=true;WV=false;
  function undone(j,line){WV=CB=false;if(j&&j.stale)adopt(j);else if(CK){var v=C.view,ph=C.phone;C.custom=CK.custom;C.v=CK.v;C.views_v=CK.views_v;C.columns=viewCols(C);C.view=v;C.phone=has(C,ph)?ph:landing();}
    draw();if(j&&j.stale)return toast(line);var on=C.views_v;toast(line,function(){if(C.views_v!==on)return toast(K.changed);
      if(C.view!==view)setView(view);var g=tried[view];save(g?g.columns:cp(D.proposed[view]),has(C,at)?at:null);});}
  post("/api/markets/columns",{view:C.view,custom:C.custom,views_v:C.views_v}).then(function(r){return r.status===401?null:r.json();}).then(function(j){
    //: A VISITOR'S CHANGE ASKS « CONNECT » (UX-B1 decision 14): the setting kept back; AN ACCOUNT WHOSE SESSION ENDED, the
    //: page read anew, nothing of the account kept
    if(!j&&document.documentElement.hasAttribute("data-account"))return location.reload();
    if(!j){WV=CB=false;if(CK){CK.phone=has(CK,CK.phone)?CK.phone:0;C=CK;}draw();return connect();}
    //: WHAT A LATER FAILURE GIVES BACK is what the server just kept, never the setting before it
    if(j.ok){C.v=j.v;C.views_v=j.views_v;CB=false;if(WV){CK.v=j.v;CK.views_v=j.views_v;CK.custom=cp(j.custom||{});CK.columns=viewCols(CK);return cflush();}adopt(j);draw();return;}
    undone(j,j.stale?K.changed:"Not saved");})
  .catch(function(){undone(null,"Not saved");});}
function toast(line,again){var o=document.querySelector(".mtoast"),t=document.createElement("div");if(o)o.remove();t.className="mtoast";t.setAttribute("role","status");
  t.innerHTML="<span>"+esc(line)+"</span>"+(again?'<button type="button">Try again</button>':"");document.body.appendChild(t);
  if(again)t.querySelector("button").onclick=function(){t.remove();again();};setTimeout(function(){t.remove();},8000);}
//: THE WATCHLIST'S STARS (framing 90, the asset page's): the account's list, read once it is known; a tap stars at once and
//: is written on the version read, again on the list kept when another page changed it since; those tapped meanwhile (`SQ`)
//: are written next, one at a time; a visitor's opens Connect
var STARS={},WL={coins:[],v:null},WB=false,SQ=[];
function stars(w){if(w)WL=w;STARS={};(WL.coins||[]).forEach(function(c){STARS[c]=1;});SQ.forEach(function(x){if(x[1])STARS[x[0]]=1;else delete STARS[x[0]];});B.querySelectorAll(".mstar").forEach(function(b){var c=b.dataset.star,on=!!STARS[c],n=c.split(":").pop();
  b.setAttribute("aria-pressed",on);b.setAttribute("aria-label",(on?"Remove ":"Add ")+n+(on?" from":" to")+" watchlist");});}
function readStars(){fetch("/api/watchlist",{cache:"no-store"}).then(function(r){return r.ok?r.json():null;}).then(function(w){if(w&&Array.isArray(w.coins)&&!WB)stars(w);}).catch(function(){});}
function star(c,on){SQ.push([c,on]);stars();if(!WB)write();}
function write(again){if(!SQ.length){WB=false;return;}WB=true;var x=SQ[0];
  function undone(w){var q=SQ;SQ=[];WB=false;stars(w);toast("Not saved",function(){q.forEach(function(y){star(y[0],y[1]);});});}
  post("/api/watchlist",{coin:x[0],on:x[1],v:WL.v}).then(function(r){if(r.status===401){SQ=[];WB=false;stars({coins:[],v:null});return connect();}
    return r.json().then(function(j){if(j.ok){SQ.shift();stars(j);return write();}if(j.stale&&!again){stars(j);return write(true);}undone(j.stale?j:null);});}).catch(function(){undone(null);});}
PG.addEventListener("click",function(e){var b=e.target.closest("button");if(!b)return;var d=b.dataset;
  if(d.view!=null){if(d.view!==C.view)setView(d.view);show();}
  else if(d.star!=null){if(document.documentElement.classList.contains("oi-visitor"))connect();else star(d.star,b.getAttribute("aria-pressed")!=="true");}
  else if(d.sort!=null)turn(d.sort);
  else if(d.g==="more"){N+=D.top;draw();kept();}
  else if(d.l!=null&&+d.l!==C.phone){pick(+d.l);draw();show();kept();}});
adopt(D.config);
window.oiColumns={K:K,visitor:function(){pended("");},forget:function(){GONE=true;PEND=null;stars({coins:[],v:null});try{sessionStorage.removeItem("oiBack");}catch(x){}},
  owner:function(a){readStars();if(PEND&&(PEND.v===C.view||Array.isArray(PEND.t)))pended(a);else PEND=null;},draw:draw,refresh:refresh,
  ranked:ranked,rows:rowsIn,status:status,admit:admit,config:function(){return C;},count:count,saving:saving,setView:setView,setScope:setScope,save:save,
  visiting:function(){return VT!==null||VP!==null;},visit:function(){return [VT,VP];},unsort:function(){SORT=null;},ctx:function(){return {M:M,F:F,D:D};},spec:spec,order:order,turn:turn,named:named,name:name,win:win,origin:origin,
  num:num,esc:esc,post:post,connect:connect,toast:toast,fixed:fixed,arrow:arrow,real:real,cp:cp};
fresh();window.addEventListener("pageshow",function(e){if(e.persisted)fresh();});
if(!document.querySelector(".oi-part"))readStars();
var P0=C.phone,ENT=entry(),BACK=ENT?false:restore();if(ENT||BACK||P0!==D.at||C.view!==D.config.view)draw();
//: THE PLACE IS THE PAGE'S OWN, never the browser's guess on a shorter first render
try{history.scrollRestoration="manual";}catch(x){}
if(BACK){var back=function(){window.scrollTo(0,BACK.y);};back();requestAnimationFrame(back);window.addEventListener("load",back);}show();
})();""".replace("@K@", json.dumps(_K, separators=(",", ":"), ensure_ascii=False))

#: THE MENUS' STYLE: anchored under their control on a desktop, a sheet from the bottom on a phone
POP_CSS = """
.cpop{position:absolute;z-index:40;width:340px;max-width:calc(100vw - 16px);padding:14px;border-radius:var(--oi-r-md);background:var(--oi-panel);
 border:1px solid var(--oi-line2);box-shadow:var(--oi-shadow);font-size:var(--oi-fs-md);color:var(--oi-text)}
.cpop:has(.cond){width:380px}
.cpop.sheet{position:fixed;left:0;right:0;bottom:0;top:auto;width:auto;max-width:none;max-height:86vh;overflow:auto;
 border-radius:var(--oi-r-xl) var(--oi-r-xl) 0 0;padding:16px 16px calc(16px + env(safe-area-inset-bottom))}
.cscrim{position:fixed;inset:0;z-index:39;background:var(--oi-scrim)}
.cpop .ph3{font-size:var(--oi-fs-lg);font-weight:600;padding-bottom:10px;border-bottom:1px solid var(--oi-chip);margin-bottom:6px}
.cpop .pl{color:var(--oi-sub);font-size:var(--oi-fs-sm);margin:12px 0 8px}
.plist button{min-height:38px;padding:0 12px;border-radius:10px;border:1px solid var(--oi-line2);background:none;
 color:var(--oi-text);font:500 var(--oi-fs-md) var(--oi-font);cursor:pointer}
.plist button.on{border-color:var(--oi-up);color:var(--oi-up);background:rgba(61,214,140,.08)}
.plist{display:flex;flex-direction:column;gap:6px}.plist button{text-align:left}
.plist.sw button{display:flex;justify-content:space-between;align-items:center}.plist.sw .ed{color:var(--oi-sub)}
.cpop input,.cpop select{min-height:40px;border-radius:10px;border:1px solid var(--oi-line2);background:var(--oi-bg);color:var(--oi-text);
 font:500 var(--oi-fs-md) var(--oi-font);padding:0 10px}
.cpop .pv{flex:1;min-width:0;width:100%}
.cond{display:flex;flex-direction:column;gap:8px}
.cond .cx{margin-left:auto;width:32px;height:32px;border:0;background:none;color:var(--oi-sub);font-size:var(--oi-fs-xl);cursor:pointer}
.psay{color:var(--oi-down);font-size:var(--oi-fs-sm);min-height:0;margin-top:8px}.psay:empty{display:none}
.pfoot{display:flex;justify-content:space-between;align-items:center;margin-top:14px;padding-top:12px;border-top:1px solid var(--oi-chip)}
.pfoot .pno{min-height:44px;padding:0 12px;border:0;background:none;color:var(--oi-text);font:500 var(--oi-fs-md) var(--oi-font);cursor:pointer}
.pfoot .pgo{min-height:44px;padding:0 22px;border:0;border-radius:12px;background:var(--oi-up);color:#06210F;font:600 var(--oi-fs-md) var(--oi-font);cursor:pointer}
.prm{display:flex;justify-content:space-between;margin-top:8px}.prm:empty{display:none}
.prm button{min-height:40px;border:0;background:none;color:var(--oi-sub);font:500 var(--oi-fs-md) var(--oi-font);cursor:pointer}
.cpop .fq{margin:0 0 4px;color:var(--oi-sub)}
.cpop .fm,.cpop .fr{margin-top:12px}.cpop .fm b,.cpop .fr b{font-weight:600}
.cpop .fm p,.cpop .fr p{margin:2px 0 0;color:var(--oi-sub)}
.cpop .fm span{display:block;margin-top:2px;color:var(--oi-dim);font-size:var(--oi-fs-xs)}
.cpop .fm+.pl{margin-top:16px;padding-top:12px;border-top:1px solid var(--oi-chip);color:var(--oi-text);font-weight:600}
"""


#: THE READINGS AS COLUMNS, once: a hypothesis or an asset opens Markets on one
_READING_COLUMNS = {n: clean_columns({"columns": [_rc(n)]})["columns"][0] for n in _readings.ANSWERS}


def data(per: dict, config: dict, *, states: dict, hrefs: dict, stale: bool = False, late_at: "int | None" = None,
         at: "int | None" = None) -> str:
    """WHAT THE PAGE'S SCRIPT REDRAWS FROM: for every market (`per_market`), each value of each metric and window as a
    number — to rank and to filter — and as its text, written here once, so that the script shows exactly what this module
    shows; the configuration; the states and their pages; the list the server drew (`at`). JSON in the page."""
    doc = json.dumps({"facts": per, "config": config, "states": states, "hrefs": hrefs, "at": at,
                      "metrics": {m: {"name": x["name"], "windows": list(x["windows"]), "source": x["source"],
                                      "sources": list(x["sources"]), "desc": x["desc"]} for m, x in METRICS.items()},
                      "views": [list(v) for v in VIEWS], "proposed": PROPOSED, "first": FIRST_VIEW, "renamed": RENAMED_VIEWS,
                      "fixed": list(FIXED_VIEWS), "tfs": list(TIMEFRAMES), "types": list(TYPES), "tcols": THEME_COLUMNS, "fill": FILL,
                      "top": TOP, "max": [MAX_COLUMNS, MAX_CONDITIONS, MAX_NAME], "tunit": TREND_UNIT, "lpct": LEVEL_PCT,
                      "ordw": ORDER_WORDS, "flip": FLIP, "floor": FLOOR, "sfloor": float(_readings.spot_floor()),
                      "pressure": _readings.PRESSURE,
                      "readings": _READING_COLUMNS,
                      **({"stale": True} if stale else {}),
                      #: WHEN THE CAPTURE STOPS BEING CURRENT (D4), for the page's own clock
                      **({"late_at": int(late_at)} if late_at is not None else {})}, separators=(",", ":"))
    safe = doc.replace("</", "<\\/")
    return f'<script id="oidata" type="application/json">{safe}</script><script>{SCRIPT}</script>'


def per_market(table: dict) -> dict:
    """Every market's values as numbers, their texts, its levels, its curves and its price text: the heavy part of `data`,
    the same for every page while its table holds (2026-11-04: 0.12 s of a warm asset page)."""
    out = {}
    for coin, f in table.items():
        vals, texts, sh = {}, {}, {}
        for m, spec in METRICS.items():
            for w in spec["windows"] or (None,):
                x = value(f, m, w)
                key = f"{m}|{w or ''}"
                vals[key] = None if x is None else float(x)
                #: THE VALUE AS SHOWN, where it differs, for the script's thresholds (`as_shown`); ranking keeps the value
                if x is not None and as_shown(m, x, w) != x:
                    sh[key] = float(as_shown(m, x, w))
                if x is not None:
                    texts[key] = value_text(m, x, w)
                for src in spec["sources"][1:] if spec["sources"][0] == spec["source"] else ():
                    y = value(f, m, w, src)
                    if y is not None:
                        vals[f"{key}|{src}"], texts[f"{key}|{src}"] = float(y), value_text(m, y, w)
                        if as_shown(m, y, w) != y:
                            sh[f"{key}|{src}"] = float(as_shown(m, y, w))
        out[coin] = {"v": vals, "t": texts, "type": f["type"],
                     #: THE TREND ON EACH UNIT (`readings.trend`, M2's Trend)
                     "tr": f.get("trend") or {},
                     #: EACH LEVEL GROUP'S NEAREST HIGH OR LOW (framing 93), as `near_level`
                     "lv": {g: {"x": float(x["x"]), "n": x["n"], "l": x["l"], **({"p": x["p"]} if x.get("p") is not None else {})} for g, x in (f.get("lvl") or {}).items() if x},
                     "px": ui.price_text(f["mark"]), **({"c": f["curve"]} if f.get("curve") else {}), **({"s": sh} if sh else {})}
    return out
