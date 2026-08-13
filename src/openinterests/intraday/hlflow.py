"""TAKER FLOW ON HYPERLIQUID — collected, and its COVERAGE measured.

Vincent, 2026-08-13: *« Oui lance l'agrégateur de flux HL »*. Six of the
lab's thirteen instruments sit on Hyperliquid — HYPE and the five HIP-3
real-world assets — and Hyperliquid's `candleSnapshot` serves OHLCV with
no buy/sell split. So four of the eight families cannot run there, which
is most of what the instrument programme bought.

`recentTrades` does serve the split: each trade carries `side` ("B" when
the buyer was the aggressor), `sz`, `time` and a `tid`. The `tid` is what
makes polling safe — two calls overlapping in time deduplicate exactly,
with no reliance on clocks.

THE HONEST PROBLEM, AND WHY COVERAGE IS THE WHOLE DESIGN
--------------------------------------------------------
The endpoint returned TEN trades where BTC prints ~145 in a five-minute
candle. A poller therefore sees a SAMPLE, and not a random one: the most
recent trades at the moment of the call. A delta percentile built on
that is not comparable to Binance's, which is computed from every trade
— and T6's entire mechanism is a comparison between CVD and open
interest, so a mis-scaled CVD would not be a weaker signal but a
different quantity wearing the same name. That is the R-01 defect class.

So this module does NOT pretend. Every bucket records how many trades it
actually saw against how many the venue's own candle says printed
(`n`), and the ratio is the bucket's COVERAGE. Below `MIN_COVERAGE` the
taker split is simply NOT WRITTEN — the field is absent, exactly as it
is for a venue that serves none, because absent is a missing
measurement and a number built from 7% of the tape is a wrong one.

Coverage is therefore the gate, and it is MEASURED per bucket rather
than assumed once. If a WebSocket feed is added later it does not change
this file: it raises coverage, and the same gate opens on its own.

WHAT IS DELIBERATELY NOT DONE
-----------------------------
No backfill. Trades are not served historically, so collection starts
when the collector starts — the shadow-cohort argument applied to flow.
Every day of delay is a day of taker flow lost for good on six
instruments.
"""
from __future__ import annotations

#: Seconds per bucket. The lab's candle everywhere else.
SPAN = 300

#: Below this share of the venue's own trade count, the taker split is
#: not written at all. 0.80 is a starting point with no evidence behind
#: it — like `aperture.WIDEN`, it is a knob whose right value the data
#: will show, and every bucket stores its coverage so the curve exists.
#:
#: It is deliberately HIGH. The failure this guards against is not a
#: noisy signal, it is a signal on a different scale silently entering a
#: percentile computed from a venue that measures everything.
MIN_COVERAGE = 0.80


def bucket_of(ts_ms: int) -> int:
    """The 5m bucket a trade belongs to, in seconds."""
    return (int(ts_ms) // 1000) // SPAN * SPAN


def fold(trades: list, into: "dict | None" = None) -> dict:
    """Fold raw `recentTrades` rows into `{bucket_ts: totals}`.

    Deduplicates on `tid`, so overlapping polls are safe and a caller
    never has to reason about clock skew. Totals carry `seen` (trade
    count) beside the volumes, because coverage needs the count and a
    volume alone cannot produce it.
    """
    out = into if into is not None else {}
    for t in trades or []:
        tid = t.get("tid")
        if tid is None:
            continue
        try:
            size = float(t.get("sz") or 0)
            when = bucket_of(t["time"])
        except (TypeError, ValueError, KeyError):
            continue
        row = out.setdefault(when, {"v": 0.0, "tb": 0.0, "seen": 0,
                                    "tids": set()})
        if tid in row["tids"]:
            continue
        row["tids"].add(tid)
        row["seen"] += 1
        row["v"] += size
        # "B" means the BUYER was the aggressor — the taker bought. That
        # is the same convention Binance's `vb` carries, which is what
        # makes the two comparable at all.
        if t.get("side") == "B":
            row["tb"] += size
    return out


def coverage(row: dict, candle_trades: "int | None") -> "float | None":
    """Share of the venue's own trade count this bucket actually saw.

    None when the candle's count is unknown: an unmeasured coverage is
    not a full one, and defaulting it to 1.0 would be the single change
    that turns this whole module into a lie.
    """
    if not candle_trades:
        return None
    return min(row.get("seen", 0) / float(candle_trades), 1.0)


def row_for(when: int, row: dict, candle_trades: "int | None",
            min_coverage: float = MIN_COVERAGE) -> dict:
    """The journal row for one closed bucket.

    Carries `tb` ONLY when coverage clears the bar. Below it the field is
    absent — never zero, which `detect22` would read as delta = −volume
    and put the instrument in permanent fabricated selling.
    """
    cov = coverage(row, candle_trades)
    out = {"t": when, "v": round(row.get("v", 0.0), 8),
           "seen": row.get("seen", 0), "venue_trades": candle_trades,
           "coverage": None if cov is None else round(cov, 4)}
    if cov is not None and cov >= min_coverage:
        out["tb"] = round(row.get("tb", 0.0), 8)
    return out


def usable(rows: list) -> dict:
    """`{bucket_ts: tb}` for the buckets whose split may be trusted.

    The one function the scan calls. Everything else here exists so that
    this one can refuse.
    """
    return {r["t"]: r["tb"] for r in rows or [] if r.get("tb") is not None}


def report(rows: list) -> str:
    """What the collector actually captured — coverage first.

    The number that decides whether this instrument's flow families may
    run at all, so it leads. A collector that printed volumes and hid
    its coverage would be reporting confidence it has not earned.
    """
    if not rows:
        return "Aucun bucket collecté — la collecte n'a pas commencé."
    covs = [r["coverage"] for r in rows if r.get("coverage") is not None]
    usable_n = sum(1 for r in rows if r.get("tb") is not None)
    if not covs:
        return (f"{len(rows)} bucket(s), couverture INCONNUE : le compte "
                "de trades de la vénue manque, donc rien n'est utilisable. "
                "Une couverture non mesurée n'est pas une couverture "
                "complète.")
    covs.sort()
    med = covs[len(covs) // 2]
    return (f"{len(rows)} bucket(s) · couverture médiane {100*med:.0f}% "
            f"(min {100*covs[0]:.0f}%, max {100*covs[-1]:.0f}%) · "
            f"**{usable_n} exploitable(s)** au seuil de "
            f"{100*MIN_COVERAGE:.0f}%. Sous ce seuil le split n'est pas "
            "écrit du tout : un delta calculé sur une fraction du tape "
            "n'est pas un signal faible, c'est une autre quantité portant "
            "le même nom.")
