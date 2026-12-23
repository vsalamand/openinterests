"""THE METRICS' REGISTRY — metrics mandate (`docs/machine/METRICS-MANDATE.md`, revision 3, ratified by Vincent on
2026-11-11), §1.1: every metric Markets ranks by and the asset page reads, described in ONE place — its name, its
family, its info sheet's text, its unit, its default venue and its other venues, its periods, its frequency (the
5-minute capture, the hourly facts pass, the browser's own read) and the periods it is estimated on. Markets' columns
(`columns.METRICS`), their page's script, the asset page's Data tab and the info sheets read it; a metric without a
complete sheet is refused (`check`, run at import).

Facts, never a reading: a sheet says what is measured, on which venue, how often. Possible readings exist only for the
Positioning and Flows families, for an asset of the « Crypto » type (`columns.TYPES`), each an observation then a
possible reading and what the data does not show (§1.7)."""
from __future__ import annotations

#: THE FIVE FAMILIES, in the column editor's order, each with the question its sheet opens on (§1.1)
FAMILIES = (
    {"id": "activity", "name": "Activity", "question": "Which markets are busy?",
     "metrics": ("oi", "volume_usd", "volume_spot", "volume_x", "volume_change", "spot_volume_change")},
    {"id": "price", "name": "Price", "question": "How is price moving?",
     "metrics": ("price_change", "rsi", "adx")},
    {"id": "positioning", "name": "Positioning", "question": "How is exposure changing, and at what cost?",
     "metrics": ("oi_change", "funding", "top_long", "whales_long", "retail_long"),
     #: OBSERVATION, THEN A POSSIBLE READING AND WHAT THE DATA DOES NOT SHOW (§1.7, `index.html` §5 the reference)
     "readings": (
         ("Price up, open interest up", "More contracts are open while price rose. May be read as positions added "
          "during the rise. The data does not show which side opened them."),
         ("Price up, open interest down", "Fewer contracts are open while price rose. May be read as positions closed "
          "during the rise, shorts among them. The data does not show who closed."),
         ("Price down, open interest up", "More contracts are open while price fell. May be read as positions added "
          "during the fall. The data does not show which side opened them."),
         ("Price down, open interest down", "Fewer contracts are open while price fell. May be read as positions closed "
          "during the fall, longs among them. The data does not show who closed."))},
    {"id": "flows", "name": "Flows", "question": "Which way do market orders lean, on spot and on perps?",
     "metrics": ("spot_cvd", "spot_cvd_pct", "cvd_perps", "cvd_perps_pct"),
     "readings": (
         ("Price and CVD in the same direction", "On the venues read, aggressive orders leaned the way price moved. "
          "The data does not show that they caused the move."),
         ("Price up, CVD negative", "Price rose while aggressive selling was larger on the venues read. May be read as "
          "resting buy orders taking that selling. The data does not show the orders, nor Hyperliquid's."),
         ("Price down, CVD positive", "Price fell while aggressive buying was larger on the venues read. May be read as "
          "resting sell orders taking that buying. The data does not show the orders, nor Hyperliquid's."),
         ("Spot and perps of opposite signs", "Aggressive orders leaned one way on spot and the other on Binance "
          "perps. The data does not show why, nor which market leads."))},
    {"id": "risk", "name": "Risk & liquidity", "question": "How much does it move, and can I get in?",
     "metrics": ("volatility", "ob_depth")},
)
FAMILY = {f["id"]: f for f in FAMILIES}

#: WHERE A VALUE COMES FROM AND HOW OFTEN (§1.1): the 5-minute capture, the hourly facts pass, the browser's own read
CAPTURE, HOURLY, LIVE = "every 5 min", "hourly", "live"

#: EVERY METRIC. The order is the column editor's and the page's data (Markets' former `METRICS`, byte for byte);
#: `FAMILIES` groups them. `source` is the venue a column reads by default and `sources` those it may name
#: (`strategies.markets_sources`); `venue` is what a sheet says; `column` False for a value the asset page alone shows
REGISTRY = {
    "oi": {"name": "Open interest $", "family": "activity", "unit": "$", "windows": (), "source": "Hyperliquid",
           "sources": ("Hyperliquid", "Binance"), "venue": "Hyperliquid", "freq": CAPTURE,
           "desc": "Value of open contracts", "short": "OI $",
           "sheet": "Value of all open contracts: contracts × price."},
    #: THE VOLUMES IN DOLLARS, AS THE CVD (Vincent, 2026-11-09; lot L2): the perps' — Hyperliquid's own 24h, its 1h
    #: candles for the others, estimated (§1.2) — and the spot's, Binance's
    "volume_usd": {"name": "Volume Perps $", "family": "activity", "unit": "$", "windows": ("1h", "4h", "24h", "7d"),
                   "default": "24h", "source": "Hyperliquid", "venue": "Hyperliquid",
                   "freq": f"{CAPTURE} (24h), {HOURLY}", "estimated": ("1h", "4h", "7d"),
                   "desc": "Perps traded, in dollars", "short": "Vol",
                   "sheet": "Dollars traded on perps over the period. 24h is Hyperliquid's own figure; other periods "
                            "are estimated from hourly candles."},
    "volume_spot": {"name": "Volume Spot $", "family": "activity", "unit": "$", "windows": ("1h", "4h", "24h", "7d"),
                    "default": "24h", "source": "Binance", "venue": "Binance spot", "freq": HOURLY,
                    "desc": "Spot traded, in dollars", "short": "Spot vol",
                    "sheet": "Dollars traded on spot over the period."},
    #: VOLUME × (§1.3): the perps' volume of the period over its usual for this market, hour by hour against the same
    #: hours of days of the same kind; the 7d against twelve weeks — the depth said is the calculation's. « REL. VOLUME »
    #: (Vincent, 2026-11-21, overall review point 2: « 258× » was read as a leverage): its name says the multiple
    "volume_x": {"name": "Rel. volume", "family": "activity", "unit": "×", "windows": ("1h", "4h", "24h", "7d"),
                 "default": "24h", "source": "Hyperliquid", "venue": "Hyperliquid", "freq": HOURLY,
                 "estimated": ("1h", "4h", "24h", "7d"), "short": "Vol",
                 "desc": "Volume vs its usual",
                 "sheet": "Volume of the period divided by its usual. 1h, 4h, 24h: each hour against the same hour on "
                          "days of the same kind, weekday or weekend, over the last two weeks. 7d: against the twelve "
                          "weeks before."},
    #: BINANCE SPOT + COINBASE BY ONE RULE (framing 83 §6 step 2, O74: `spot.flow`); its venues behind the ⓘ only (Vincent,
    #: 2026-12-01): this sheet says the rule, the asset's Data each period's venues
    "spot_cvd": {"name": "CVD Spot $", "family": "flows", "unit": "$", "windows": ("1h", "4h", "24h", "7d"),
                 "default": "24h", "source": "Binance", "venue": "Binance spot, Coinbase", "freq": HOURLY,
                 "desc": "Spot buyers minus sellers", "short": "Spot",
                 "sheet": "Dollars bought by aggressive buyers (market orders lifting the offer) minus dollars sold by "
                          "aggressive sellers, summed over the period. Binance spot and Coinbase are added when both "
                          "hold every hour of the period; otherwise Binance spot alone, or Coinbase where Binance has "
                          "no pair. Each period's venues are in the asset's Data. The % is its share of the volume "
                          "traded on those venues."},
    #: FUNDING UNCHANGED (§1.4): its display units, the market's standards (%/h Hyperliquid's, %/8h Binance's, %/yr
    #: annualised), on the capture's rate
    "funding": {"name": "Funding rate %", "family": "positioning", "unit": "%", "windows": ("%/h", "%/8h", "%/yr"),
                "default": "%/yr", "source": "Hyperliquid", "sources": ("Hyperliquid", "Binance"),
                "venue": "Hyperliquid", "freq": CAPTURE,
                "desc": "Paid between longs and shorts", "short": "Funding",
                "sheet": "The current hourly rate between longs and shorts, shown per year. Positive: longs pay shorts. "
                         "Most crypto markets rest at a base rate near 11%/yr."},
    #: OPEN INTEREST %, THE NUMBER OF OPEN CONTRACTS on every venue (§1.2, D1): Open interest $ stays the dollars
    "oi_change": {"name": "Open interest %", "family": "positioning", "unit": "%", "windows": ("1h", "4h", "24h", "7d"),
                  "default": "24h", "source": "Hyperliquid", "sources": ("Hyperliquid", "Binance"),
                  "venue": "Hyperliquid", "freq": CAPTURE,
                  "desc": "Open contracts change", "short": "OI",
                  "sheet": "Change in the number of open contracts over the period."},
    #: WHO HOLDS EACH SIDE (framing 110, `oi_levels.held`): the share of a group's dollars held long, none under ten accounts
    "top_long": {"name": "Top traders", "family": "positioning", "unit": "%", "windows": (), "source": "Hyperliquid",
                 "venue": "Hyperliquid", "freq": CAPTURE, "desc": "$100K+ all-time closed PnL", "short": "Top traders",
                 "sheet": "The side held by accounts with $100K+ of all-time closed PnL, in % of their dollars in this "
                          "market. Excludes market makers, not hedges."},
    "whales_long": {"name": "Whales", "family": "positioning", "unit": "%", "windows": (), "source": "Hyperliquid",
                    "venue": "Hyperliquid", "freq": CAPTURE, "desc": "$1M+ in positions", "short": "Whales",
                    "sheet": "The side held by accounts with $1M+ in positions, in % of their dollars in this market. "
                             "Excludes market makers, not hedges."},
    "retail_long": {"name": "Retail", "family": "positioning", "unit": "%", "windows": (), "source": "Hyperliquid",
                    "venue": "Hyperliquid", "freq": CAPTURE, "desc": "$10K to $100K in positions", "short": "Retail",
                    "sheet": "The side held by accounts with $10K to $100K in positions, in % of their dollars in this "
                             "market."},
    "volume_change": {"name": "Volume %", "family": "activity", "unit": "%", "windows": ("1h", "4h", "24h", "7d"),
                      "default": "24h", "source": "Hyperliquid", "sources": ("Hyperliquid", "Binance"),
                      "venue": "Hyperliquid", "freq": HOURLY,
                      "desc": "Trading activity change", "short": "Vol",
                      "sheet": "Change against the period just before."},
    "price_change": {"name": "Price %", "family": "price", "unit": "%", "windows": ("1h", "4h", "24h", "7d"),
                     "default": "24h", "source": "Hyperliquid", "sources": ("Hyperliquid", "Binance", "Coinbase"),
                     "venue": "Hyperliquid", "freq": CAPTURE,
                     "desc": "Price change", "short": "Price",
                     "sheet": "Price change over the period."},
    "cvd_perps": {"name": "CVD Perps $", "family": "flows", "unit": "$", "windows": ("1h", "4h", "24h", "7d"),
                  "default": "24h", "source": "Binance", "venue": "Binance USDⓈ-M", "freq": HOURLY,
                  "desc": "Perps buyers minus sellers", "short": "Perps",
                  "sheet": "The same on Binance perps. It is not Hyperliquid's flow."},
    "spot_volume_change": {"name": "Spot volume %", "family": "activity", "unit": "%",
                           "windows": ("1h", "4h", "24h", "7d"), "default": "24h", "source": "Binance",
                           "sources": ("Binance", "Coinbase"), "venue": "Binance spot", "freq": HOURLY,
                           "desc": "Spot activity change", "short": "Spot vol",
                           "sheet": "Change against the period just before."},
    "spot_cvd_pct": {"name": "CVD Spot %", "family": "flows", "unit": "%", "windows": ("1h", "4h", "24h", "7d"),
                     "default": "24h", "source": "Binance", "venue": "Binance spot, Coinbase", "freq": HOURLY,
                     "desc": "Spot buying pressure", "short": "Spot",
                     "sheet": "CVD Spot $ as a share of the spot volume traded on the same venues over the period."},
    #: THE PERPS' SHARE, as the spot's (lot 2, fourth review: Markets' « Spot / perps pressure » answers read it)
    "cvd_perps_pct": {"name": "CVD Perps %", "family": "flows", "unit": "%", "windows": ("1h", "4h", "24h", "7d"),
                      "default": "24h", "source": "Binance", "venue": "Binance USDⓈ-M", "freq": HOURLY,
                      "desc": "Perps buying pressure", "short": "Perps",
                      "sheet": "CVD Perps $ as a share of the perps volume traded on Binance over the period."},
    #: THE INDICATOR'S LENGTH SAID, as TradingView says it (Vincent, 2026-11-09): 14 candles of the timeframe's unit
    "rsi": {"name": "RSI 14", "family": "price", "unit": "", "windows": ("1h", "4h", "1D", "1W"), "default": "1D",
            "source": "Hyperliquid", "venue": "Hyperliquid", "freq": HOURLY,
            "desc": "Overbought or oversold", "short": "RSI",
            "sheet": "Wilder's RSI on 14 candles of the period's unit, from 0 to 100."},
    "adx": {"name": "ADX 14", "family": "price", "unit": "", "windows": ("1h", "4h", "1D", "1W"), "default": "1D",
            "source": "Hyperliquid", "venue": "Hyperliquid", "freq": HOURLY,
            "desc": "Trend strength", "short": "ADX",
            "sheet": "Wilder's ADX on 14 candles, from 0 to 100. It measures the strength of a trend, not its "
                     "direction."},
    #: VOLATILITY (Portfolio mandate rev. 3 §1.7): ATR 14 ÷ last close — the order size's measure, ALWAYS ON 14 DAILY
    #: CANDLES whatever the bar
    "volatility": {"name": "Volatility", "family": "risk", "unit": "%", "windows": ("1D",), "default": "1D",
                   "source": "Hyperliquid", "venue": "Hyperliquid", "freq": HOURLY,
                   "desc": "Daily price swing, 14 days", "short": "Volatility",
                   "sheet": "Average daily range over 14 days, as a % of price (ATR 14). The order size uses it."},
    #: THE BOOK'S DEPTH, read by the browser from the public venues on the asset page alone
    "ob_depth": {"name": "OB depth ±5%", "family": "risk", "unit": "%", "windows": (), "source": "Binance",
                 "venue": "Binance spot, Coinbase", "freq": LIVE, "column": False,
                 "desc": "Book depth near the price",
                 "sheet": "Resting buy orders minus resting sell orders within 5% of the price, as a share of both."},
}
#: WHAT A SHEET MUST SAY for every metric (§1.1); a test refuses one without it
REQUIRED = ("name", "family", "unit", "windows", "source", "venue", "freq", "desc", "sheet")
#: A COMBINED COLUMN'S SECOND MEASURE IS SAID BY ITS SHORT NAME (« OI +38.7% », « Perps −$3.7M », §1.5)


def check(registry: dict = REGISTRY, families=FAMILIES) -> None:
    """Refuse a metric without a complete sheet, a family that does not list it, or a family listing an unknown one."""
    ids = {f["id"] for f in families}
    for m, x in registry.items():
        missing = [k for k in REQUIRED if k not in x or (k != "windows" and k != "unit" and not x[k])]
        if missing:
            raise ValueError(f"{m}: its sheet lacks {', '.join(missing)}")
        if x["family"] not in ids:
            raise ValueError(f"{m}: unknown family {x['family']!r}")
        if x["source"] not in x.get("sources", (x["source"],)):
            raise ValueError(f"{m}: its default venue is not among its venues")
        if x.get("column", True) and not x.get("short"):
            raise ValueError(f"{m}: a column's metric needs its short name")
    for f in families:
        for m in f["metrics"]:
            if m not in registry or registry[m]["family"] != f["id"]:
                raise ValueError(f"{f['name']} lists {m!r}, which is not one of its metrics")
    listed = [m for f in families for m in f["metrics"]]
    if sorted(listed) != sorted(registry):
        raise ValueError("every metric belongs to exactly one family")


def sheet_body(family: str, *, crypto: bool) -> str:
    """A FAMILY'S SHEET (§1.7), the body of the app's sheet (`ui.sheet`): its question, then each metric — its name, its
    text, its venue and frequency —; « Common readings » for an asset of the « Crypto » type only (`crypto`), never on
    a sheet opened outside an asset."""
    from html import escape as h
    f = FAMILY[family]
    out = [f'<p class="fq">{h(f["question"])}</p>']
    for m in f["metrics"]:
        x = REGISTRY[m]
        out.append(f'<div class="fm"><b>{h(x["name"])}</b><p>{h(x["sheet"])}</p>'
                   f'<span>{h(x["venue"])} · {h(x["freq"])}</span></div>')
    if crypto and f.get("readings"):
        out.append('<div class="pl">Common readings</div>')
        out += [f'<div class="fr"><b>{h(t)}</b><p>{h(x)}</p></div>' for t, x in f["readings"]]
    return "".join(out)


def question_sheet(metrics) -> str:
    """A QUESTION'S SHEET in Markets' column editor (framing 61, lot 2): each of its metrics — its name, its text, its
    venue and frequency —, as a family's (`sheet_body`); facts only, no reading outside an asset."""
    from html import escape as h
    return "".join(f'<div class="fm"><b>{h(REGISTRY[m]["name"])}</b><p>{h(REGISTRY[m]["sheet"])}</p>'
                   f'<span>{h(REGISTRY[m]["venue"])} · {h(REGISTRY[m]["freq"])}</span></div>' for m in metrics)


def columns() -> dict:
    """Markets' column metrics, as `columns.METRICS` holds them: name, windows, default, venues, description."""
    out = {}
    for m, x in REGISTRY.items():
        if x.get("column", True) is False:
            continue
        out[m] = {"name": x["name"], "windows": x["windows"], **({"default": x["default"]} if "default" in x else {}),
                  "source": x["source"], "desc": x["desc"], "sources": x.get("sources", (x["source"],)),
                  "family": x["family"], "short": x["short"]}
    return out


check()
