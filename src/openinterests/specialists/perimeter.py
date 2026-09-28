"""THE DATA PERIMETER OF A SESSION — by construction, not by prompt (mandate
MVP 2 T3 §7, R2).

The admin's mandate names at most three instruments; only their extracts
are copied into a computation's workspace, so a computation cannot sweep
the archive: it does not have it. Every extract carries the availability
instant of each row (§4).

What is held here, and what is not: the catalogue lists the series this
delivery integrates and names the known series it does not integrate,
with their venue — a venue's open interest describes that venue only.
Hyperliquid is the execution venue and the first data source, not the only
source by principle.
"""
from __future__ import annotations

import gzip
import hashlib
import json
from pathlib import Path

from .availability import FUNDING_MARGIN_S

HOUR = 3600
MAX_INSTRUMENTS = 3
ARCHIVE = Path(__file__).resolve().parents[3] / "data" / "hl"

HELD = {
    "candles_1h": {"venue": "Hyperliquid", "source": "candleSnapshot, read at request time",
                   "depth": "the last 5 000 hours (about 208 days)",
                   "available": "at the candle's close, t + 1 h"},
    "funding_1h": {"venue": "Hyperliquid", "source": "fundingHistory, read at request time",
                   "depth": "the same window", "available":
                   f"a rate keyed h from h + {FUNDING_MARGIN_S // 60} min"},
    "candles_4h_archive": {"venue": "Hyperliquid", "source": "the archive on disk, read-only",
                           "depth": "about two years, to the archive's last day",
                           "available": "at the candle's close, t + 4 h"},
    "funding_archive": {"venue": "Hyperliquid", "source": "the archive on disk, read-only",
                        "depth": "since May 2023; eight hours apart at first",
                        "available": f"a rate keyed h from h + {FUNDING_MARGIN_S // 60} min"},
}
NOT_INTEGRATED = (
    {"series": "open interest history",
     "where": "Hyperliquid serves its current open interest, not its history; Binance "
              "publishes its own open-interest history, which describes Binance, not "
              "Hyperliquid. Neither is integrated in this delivery."},
    {"series": "liquidations", "where": "not integrated in this delivery, on any venue"},
    {"series": "order-book depth",
     "where": "Hyperliquid serves the current book only; not integrated in this delivery"},
)


class OutsidePerimeter(Exception):
    """A request for data this session does not hold, named."""


def catalogue(instruments=()) -> dict:
    return {"held": HELD, "not_integrated": list(NOT_INTEGRATED),
            "instruments": list(instruments), "max_instruments": MAX_INSTRUMENTS}


def check_mandate(instruments) -> list:
    coins = [c.strip().upper() for c in instruments if c and c.strip()]
    if not coins or len(coins) > MAX_INSTRUMENTS or len(set(coins)) != len(coins):
        raise OutsidePerimeter(f"a mandate names one to {MAX_INSTRUMENTS} distinct instruments")
    return coins


def _sha(obj) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True, separators=(",", ":"))
                          .encode()).hexdigest()


def _archive(name: str, coin: str, archive: Path) -> list:
    """The coin's rows of one archive file, read-only; a quick text filter
    before parsing keeps a two-year file cheap."""
    chemin = archive / name
    if not chemin.exists():
        return []
    motif, lignes = f'"{coin}"', []
    with gzip.open(chemin, "rt") as f:
        for ligne in f:
            if motif in ligne:
                r = json.loads(ligne)
                if r.get("coin") == coin:
                    lignes.append(r)
    return lignes


def extract(market_for, instruments, now: int, *, archive: Path = ARCHIVE,
            with_archive: bool = True) -> dict:
    """The session's extracts: per instrument, the served 1h candles and
    funding, and the archive's 4h candles and funding. `market_for(coin)`
    gives the market reader of that instrument. Each series carries its
    rows' availability instants and its hash."""
    from .replay import funding_since
    coins = check_mandate(instruments)
    sortie = {}
    for coin in coins:
        m = market_for(coin)
        lu = m.candles(now, 5000)
        series = {"candles_1h": {"rows": lu["closed"], "available": "t + 3600"}}
        taux = funding_since(m, lu["closed"][0][0]) if lu["closed"] else {}
        series["funding_1h"] = {"rows": sorted([h, r] for h, r in taux.items()),
                                "available": f"h + {FUNDING_MARGIN_S}"}
        if with_archive:
            b4 = _archive("candles_4h.jsonl.gz", coin, archive)
            series["candles_4h_archive"] = {
                "rows": sorted([r["t"], r["o"], r["h"], r["l"], r["c"], r["v"]] for r in b4),
                "available": "t + 14400"}
            fa = _archive("funding.jsonl.gz", coin, archive)
            series["funding_archive"] = {
                "rows": sorted([r["t"] - r["t"] % HOUR, r["rate"]] for r in fa),
                "available": f"h + {FUNDING_MARGIN_S}"}
        for s in series.values():
            s["sha256"] = _sha(s["rows"])
            s["first"] = s["rows"][0][0] if s["rows"] else None
            s["last"] = s["rows"][-1][0] if s["rows"] else None
        sortie[coin] = series
    return sortie


def files_for(extracts: dict, wanted: dict) -> dict:
    """The workspace files of a computation: only the asked series of the
    mandate's instruments, as `data/<COIN>/<series>.json`. Asking for an
    instrument or a series outside the extracts fails for absence of data."""
    fichiers = {}
    for coin, series in wanted.items():
        if coin not in extracts:
            raise OutsidePerimeter(f"no data for {coin} in this session's mandate")
        for nom in series:
            if nom not in extracts[coin]:
                raise OutsidePerimeter(f"no series {nom!r} for {coin} here; "
                                       f"held: {', '.join(sorted(extracts[coin]))}")
            fichiers[f"data/{coin}/{nom}.json"] = json.dumps(extracts[coin][nom]["rows"])
    return fichiers
