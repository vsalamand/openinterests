"""REFUSE TO ACT ON STALE DATA — the reference's `DataTooOld`, ported.

`tradingstrategy-ai/trade-executor` carries a `check_data_age` that
raises `DataTooOld` and **declines to trade** rather than trading on a
cache that stopped updating. We had the measurement and not the refusal:
the smoke has reported cache freshness since 2026-08-13, and the scan
did nothing with it — a three-hour-old cache produced cards on dead
tape, silently.

That is the R-10 class again. A check wired to no decision is a check
that watches a defect happen.

TOLERANCES DIFFER BY DATA TYPE, and that is the reference's other
lesson: its liquidity data carries a two-day window while its candles
carry a tight one, because *"liquidity data is not as critical as candle
data"*. Ours splits the same way.

WHY A SKIPPED INSTRUMENT IS NOT A FAILURE
-----------------------------------------
A stale venue is normal — an exchange goes quiet, a poll fails, a
market delists. So a stale instrument is SKIPPED and NAMED, never
raised: one instrument's silence must not stop the other twelve, which
is the rule the asset loop already follows. What must never happen is
the third option, the one we had: emitting anyway.
"""
from __future__ import annotations

#: Seconds beyond which a 5m candle cache is too old to detect on. Three
#: missed candles: one is a poll that failed, two is bad luck, three is
#: a feed that stopped. Deliberately tight — this data decides whether a
#: card is emitted at all.
CANDLES_MAX_AGE_S = 15 * 60

#: Open interest and funding move on their own clock (OI is polled
#: hourly-ish, funding settles every eight hours), so the same window
#: would reject them permanently. They only ever CONDITION a setup that
#: the candles already produced, which is why they get a wider one —
#: the reference's split, applied to our data.
POSITIONING_MAX_AGE_S = 3 * 3600


class DataTooOld(Exception):
    """Raised only where a caller has asked for a hard failure. The scan
    catches its own staleness and skips; this exists for callers that
    would rather stop than proceed on a guess."""


def age_of(rows: list, now_ts: int, key: str = "t") -> "int | None":
    """Seconds since the last row, or None when there are no rows.

    None rather than a huge number: "no data at all" and "data that
    stopped an hour ago" are different facts, and a caller may want to
    treat a cold start differently from a dead feed.
    """
    stamps = [r.get(key) for r in rows or [] if r.get(key) is not None]
    return None if not stamps else max(0, now_ts - int(max(stamps)))


def is_stale(rows: list, now_ts: int, max_age_s: int = CANDLES_MAX_AGE_S,
             key: str = "t") -> bool:
    """True when the data is too old to act on — INCLUDING when there is
    none. An empty cache is the most stale a cache can be, and treating
    it as fresh is exactly how the HYPE defect emitted nothing for two
    days while looking healthy."""
    age = age_of(rows, now_ts, key)
    return age is None or age > max_age_s


def reason(asset: str, rows: list, now_ts: int,
           max_age_s: int = CANDLES_MAX_AGE_S,
           key: str = "t") -> "str | None":
    """The refusal, said out loud, or None when the data is usable.

    A skipped instrument that says nothing is indistinguishable from an
    instrument with no setups — which is the difference between "the
    feed died" and "the market was quiet", and the whole reason this
    module exists.
    """
    age = age_of(rows, now_ts, key)
    if age is None:
        return f"{asset}: aucune donnée en cache — pas de détection"
    if age > max_age_s:
        return (f"{asset}: cache périmé ({age // 60} min, limite "
                f"{max_age_s // 60}) — pas de détection")
    return None
