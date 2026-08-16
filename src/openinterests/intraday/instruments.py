"""WHAT EACH INSTRUMENT IS — the class, declared and never inferred.

Vincent, 2026-08-13: *« Assure-toi que nous pourrons distinguer le type
d'instruments dans l'analyse et le tracking : crypto, stocks,
commodities… »*, opening the lab to Hyperliquid's HIP-3 real-world-asset
markets (~38% of the venue's open interest; `xyz:SP500` alone carries
more than SOL).

DECLARED, NOT INFERRED — and this file exists because of a specific
failure. A probe the same afternoon classified instruments as
real-world assets by matching substrings of their names, and returned
FARTCOIN (caught by "COIN"), PENGU and MOODENG ("NG") and HMSTR
("MSTR"). It reported 0.4% RWA on a book where the true figure was
0.5%, by accident, from four wrong rows. A ticker is a name, not a
taxonomy: `MSTR` is an equity and `HMSTR` is a hamster meme coin, and
no rule over strings tells them apart.

So every instrument is listed by hand with its class. Adding one to
`ASSETS` without listing it here fails a test — an unclassified
instrument would land in `unknown` and quietly pool with everything
else in exactly the aggregate this file exists to split.

A CLASS IS A SLICE, NEVER A COHORT
----------------------------------
This is the design decision that matters, and it goes the opposite way
to intuition. `asset_class` rides the card context, so
`strata.categorical_axes` discovers it and every readout reports it for
free. But the R chain keeps cohorting on the RULESET alone: splitting
cohorts by class would divide N by the number of classes, which is
precisely the constraint the whole instrument programme exists to
relieve. Pooled to accumulate, sliced to understand.

The anti-cherry-picking rule follows the same logic and gets HARDER,
not softer: a family that pays on commodities and nowhere else is one
slice of a pooled read, never a promotion on its own.
"""
from __future__ import annotations

#: The classes we actually list. Kept small on purpose — a taxonomy with
#: more buckets than instruments describes nothing, and `equity_index`
#: vs `equity_single` earns its split because an index and a single name
#: have different gap and news behaviour.
CLASSES = ("crypto", "equity_index", "equity_single", "commodity",
           "fx", "rate")

#: instrument -> class. The venue prefix is part of the name: `xyz:GOLD`
#: and a hypothetical native `GOLD` are different books with different
#: liquidity, and conflating them would pool two markets under one row.
ASSET_CLASS = {
    # --- native Hyperliquid / Binance crypto perps
    "BTC": "crypto",
    "ETH": "crypto",
    "SOL": "crypto",
    "XRP": "crypto",
    "DOGE": "crypto",
    "BNB": "crypto",
    "HYPE": "crypto",
    "ZEC": "crypto",
    # --- Hyperliquid HIP-3, TradeXYZ book (2026-08-13, Vincent's call).
    # ~38% of the venue's open interest sits in HIP-3 markets and this
    # deployer carries over 90% of it. Every one of these is CONTINUOUS:
    # 2017 candles over a 2016-candle week, zero gaps — measured, not
    # assumed, and it is what killed the session and gap objections.
    "xyz:SP500": "equity_index",
    # THE NASDAQ, under TradeXYZ's house name. Identified by its PRICE,
    # not by its ticker: SP500 closes at 7782.7 and XYZ100 at 30078.0, a
    # ratio of 3.87 that matches NDX/SPX. `xyz:NASDAQ` and `xyz:USTECH`
    # do not exist on this book, and `mkts:USTECH` is a differently
    # scaled contract carrying 3.1 M$ against this one's 304 M$.
    "xyz:XYZ100": "equity_index",
    "xyz:GOLD": "commodity",
    "xyz:SILVER": "commodity",
    "xyz:BRENTOIL": "commodity",
}

#: Where each instrument's candles come from. Absent = Binance.
#: Everything on a HIP-3 book is Hyperliquid, and the coin name carries
#: its deployer prefix — `xyz:SP500`, never `SP500`. Two deployers list
#: markets under the same symbol (SILVER exists on xyz, flx, km, mkts,
#: cash) with wildly different liquidity, so the prefix is not
#: decoration: it is the identity.
VENUE_OF = {name: "hyperliquid" for name in ASSET_CLASS if ":" in name}
VENUE_OF["HYPE"] = "hyperliquid"

#: Venues that serve a TAKER SPLIT. Hyperliquid's candleSnapshot returns
#: OHLCV with no buy/sell breakdown — on any book, native or HIP-3 — so
#: the flow families cannot run there. Declared here beside the classes
#: because both answer the same question: what can this instrument tell
#: us, and what can it not.
TAKER_SPLIT_VENUES = ("binance",)


def slug(instrument: str) -> str:
    """Filesystem-safe instrument name: `xyz:SP500` -> `xyz-SP500`.

    The colon of a HIP-3 name is legal on ext4 and a trap everywhere
    else — shell globs, log greps, anything that ever crosses a
    non-POSIX boundary. ONE authority on purpose (2026-08-16): the
    function lived in `intraday_scan.py` while `smoke.py` and
    `r_attribution.load_candles` rebuilt the path by hand WITHOUT it —
    so the smoke checked `scan_5m_xyz:SP500.jsonl`, a file the scan
    never writes, and reported the five RWA caches "absent" for three
    days while they were alive; the first diagnosis blamed the dex.
    A derived reading replays the production function, it never
    re-implements it — this is that clause, applied to a file name.
    """
    return instrument.replace(":", "-")


def asset_class(instrument: str) -> str:
    """The instrument's class, or `unknown`.

    `unknown` rather than a guess: an unclassified instrument must be
    visible in the populations block, not silently folded into crypto.
    A test refuses to let one reach `ASSETS`.
    """
    return ASSET_CLASS.get(instrument, "unknown")


def is_rwa(instrument: str) -> bool:
    """True for anything that is not a crypto asset.

    One question, one answer, so no caller has to re-derive it from a
    list of classes and get a different boundary than its neighbour.
    """
    return asset_class(instrument) not in ("crypto", "unknown")


def by_class() -> dict:
    """`{class: [instrument, ...]}` — for readouts that group."""
    out: dict = {}
    for name, klass in sorted(ASSET_CLASS.items()):
        out.setdefault(klass, []).append(name)
    return out
