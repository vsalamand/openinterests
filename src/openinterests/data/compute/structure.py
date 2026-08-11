from __future__ import annotations

import math
from collections import Counter
from datetime import datetime, timezone


#: Hours of completed session before a session value area means anything.
#: Under this the profile is one bucket wide and says only "the day just
#: started" (panel 2026-08-07).
SESSION_MIN_HOURS = 6


def auto_bucket(px: "float | None") -> float:
    """Price-proportional volume-profile bin (~0.16% of price, nice-number
    step). The historical $100 bin was calibrated for BTC around 64k; on the
    first ETH brief (2026-07-31) it swallowed the whole weekly range into one
    bin and collapsed the value area to a single price — zero-width no-trade
    zone, both triggers at the same level. BTC at current prices still
    resolves to 100, so BTC levels are unchanged."""
    if not px or px <= 0:
        return 100.0
    raw = px * 0.0016
    base = 10.0 ** math.floor(math.log10(raw))
    for m in (5.0, 2.5, 1.0):
        if base * m <= raw:
            return base * m
    return base


def ema(vals: list, n: int) -> list:
    """EMA seeded with the SMA of the first n values (ported from BTCEdge)."""
    if len(vals) < n:
        return []
    k = 2 / (n + 1)
    out = [sum(vals[:n]) / n]
    for v in vals[n:]:
        out.append(v * k + out[-1] * (1 - k))
    return out


def vprofile(candles: list, bucket: float = 100, va: float = 0.70) -> dict:
    """Volume profile POC + value-area boundaries. Typical price = (h+l+c)/3,
    weighted by total volume (buy+sell). Ported from BTCEdge structure.py."""
    buckets: Counter = Counter()
    for c in candles:
        tp = (float(c["h"]) + float(c["l"]) + float(c["c"])) / 3
        vol = float(c.get("vb", 0)) + float(c.get("vs", 0))
        buckets[round(tp / bucket) * bucket] += vol
    return _value_area(dict(buckets), va)


#: A single candle spanning more bins than this is a flash event, not a
#: profile: the loop below would spend its time smearing one bar across
#: hundreds of levels. Its volume falls back onto the typical-price bin,
#: and `spread_profile` counts the event so the fallback is never silent.
MAX_BINS_PER_CANDLE = 400


def spread_profile(candles: list, bucket: float = 100, va: float = 0.70) -> dict:
    """Volume profile with the candle's volume SPREAD across the price bins
    it actually traded through (docs/RESEARCH-INTEGRITY.md, chantier B).

    `vprofile` above puts a candle's entire volume on ONE price,
    (h+l+c)/3. On BTC 1h candles that is not a rounding detail: a bin is
    ~0.16% of price (~$180 at 115k) and an hourly range routinely spans
    five to ten of them, so an hour of trade is booked at a single level
    that may have seen a few seconds of it. Every level derived from the
    profile — POC, VAH, VAL, HVN, LVN — inherits the error, which is why
    Market Profile / TPO cannot be built on top of it: the whole grammar
    is about WHERE volume concentrated, and the input asserts it
    concentrated at one point per bar.

    What replaces it is deliberately modest. Without tick data the true
    intra-candle distribution is unknowable, so volume is spread
    UNIFORMLY across [low, high], each bin taking the share of the range
    it covers. That is still an approximation — but it is the one that
    stops claiming to know something it cannot, and it converges on the
    true profile as the candle interval shrinks, which is exactly what
    `tests/test_volume_profile.py` measures against a finer series.

    Same return shape as `vprofile` — plus `spread_from`, which names the
    approximation the caller got, and `point_fallbacks`, the count of
    candles too wide to spread. A silent fallback is the R-01 shape.
    """
    buckets: dict = {}
    fallbacks = 0
    for c in candles:
        lo, hi = float(c["l"]), float(c["h"])
        vol = float(c.get("vb", 0)) + float(c.get("vs", 0))
        if vol <= 0:
            continue
        if hi < lo:
            lo, hi = hi, lo
        lo_k, hi_k = round(lo / bucket), round(hi / bucket)
        if hi <= lo or hi_k - lo_k > MAX_BINS_PER_CANDLE:
            if hi_k - lo_k > MAX_BINS_PER_CANDLE:
                fallbacks += 1
            tp = (hi + lo + float(c["c"])) / 3
            key = round(tp / bucket) * bucket
            buckets[key] = buckets.get(key, 0.0) + vol
            continue
        span = hi - lo
        for k in range(lo_k, hi_k + 1):
            centre = k * bucket
            overlap = min(hi, centre + bucket / 2) - max(lo, centre - bucket / 2)
            if overlap > 0:
                buckets[centre] = buckets.get(centre, 0.0) + vol * overlap / span
    out = _value_area(buckets, va, tiebreak="centre")
    out["spread_from"] = "uniform over [low, high]"
    out["point_fallbacks"] = fallbacks
    return out


def _poc(buckets: dict, tiebreak: str) -> float:
    """The bucket holding the most volume, ties broken EXPLICITLY.

    `max(buckets, key=buckets.get)` returns whichever tied bucket the dict
    happened to yield first — insertion order standing in for a decision.
    With the point approximation ties were rare enough to ignore; spread
    over a range they are ordinary, because a flat stretch of tape puts
    the same volume in adjacent bins by construction. A level the brief
    STATES and a card HASHES may not depend on iteration order.

    - `first` reproduces the legacy behaviour exactly, and exists so
      `vprofile` keeps answering as it did for the recorded V1-V5
      backtest verdicts.
    - `centre` breaks a tie toward the middle of the TIED RUN, then
      toward the lower price. A flat plateau has no dominant level and
      its midpoint is the only defensible answer.

    The centre is the tied run's own median, not the profile's
    volume-weighted mean: a second, distant cluster drags the global
    mean and would pull the POC to the far edge of a plateau it has
    nothing to do with. That was the first version of this function, and
    a test fixture with two clusters caught it.
    """
    top = max(buckets.values())
    tied = sorted(k for k, v in buckets.items() if v == top)
    if len(tied) == 1 or tiebreak == "first":
        return max(buckets, key=buckets.get)
    mid = (tied[0] + tied[-1]) / 2
    return min(tied, key=lambda k: (abs(k - mid), k))


def _value_area(buckets: dict, va: float, tiebreak: str = "first") -> dict:
    """POC and the value area that contains `va` of the volume, expanding
    from the POC toward whichever neighbour holds more. Lifted verbatim out
    of `vprofile` when `spread_profile` arrived rather than copied into it:
    two implementations of one value-area rule is the stale-twin defect
    this project keeps paying for."""
    if not buckets:
        return {"poc": None, "val": None, "vah": None, "hvn": None,
                "lvn": None, "buckets": []}
    total = sum(buckets.values())
    poc = _poc(buckets, tiebreak)
    keys = sorted(buckets)
    i = keys.index(poc)
    lo = hi = i
    acc = buckets[poc]
    while acc < va * total:
        below = buckets[keys[lo - 1]] if lo > 0 else -1
        above = buckets[keys[hi + 1]] if hi < len(keys) - 1 else -1
        if above >= below and above >= 0:
            hi += 1; acc += buckets[keys[hi]]
        elif below >= 0:
            lo -= 1; acc += buckets[keys[lo]]
        else:
            break
    val, vah = keys[lo], keys[hi]
    outside = [k for k in keys if k < val or k > vah]
    inside = [k for k in keys if val <= k <= vah and k != poc]
    return {
        "poc": poc, "val": val, "vah": vah,
        "hvn": max(outside, key=buckets.get) if outside else None,
        "lvn": min(inside, key=buckets.get) if inside else None,
        "buckets": [{"price": p, "vol": v} for p, v in sorted(buckets.items())],
    }


def _ema_last(closes: list, n: int):
    e = ema(closes, n)
    return round(e[-1]) if e else None


def _start_of_utc_day(now_ts: int) -> int:
    """Epoch seconds for 00:00 UTC of the day containing `now_ts` (clock-free)."""
    dt = datetime.fromtimestamp(now_ts, tz=timezone.utc)
    floor = dt.replace(hour=0, minute=0, second=0, microsecond=0)
    return int(floor.timestamp())


def build_structure(spot: float, candles_1d: list, candles_4h: list,
                    candles_1h: list, candles_1w: list = None,
                    candles_1M: list = None, now_ts: int = None) -> dict:
    """Assemble the `structure` block from MMT candles."""
    prior_day = candles_1d[-2] if len(candles_1d) >= 2 else candles_1d[-1]
    latest_day = candles_1d[-1]
    closes_1d = [float(c["c"]) for c in candles_1d]
    closes_4h = [float(c["c"]) for c in candles_4h]
    # vp_week keeps its original semantics (the trailing 7d/168h of hourly candles)
    # even though candles_1h is now a longer (~31d) window feeding vp_comp30 too.
    bkt = auto_bucket(spot)
    # SPREAD, not point (ruleset swing-2.3, 2026-08-11, Vincent: "si les
    # briefs utilisent une donnee fausse ca ne vaut pas le coup
    # d'attendre"). `vprofile` booked a candle's whole volume at
    # (h+l+c)/3; on the 1h candles this block reads, an hourly range
    # spans five to ten bins, so the levels the brief states and the
    # cards hash were derived from a profile that collapsed a seven-bin
    # shape into two and misplaced the POC by four bins (measured, see
    # tests/test_volume_profile.py). vprofile survives for
    # analysis/backtest_structure.py, whose recorded verdicts must keep
    # reproducing off the primitive that produced them.
    vp = spread_profile(candles_1h[-168:], bucket=bkt, va=0.70)

    pwh = pwl = None
    if candles_1w and len(candles_1w) >= 2:
        prior_week = candles_1w[-2]
        pwh, pwl = float(prior_week["h"]), float(prior_week["l"])

    pmh = pml = None
    if candles_1M and len(candles_1M) >= 2:
        prior_month = candles_1M[-2]
        pmh, pml = float(prior_month["h"]), float(prior_month["l"])

    # A session value area needs a SESSION. Before ~6 hours of trade the
    # profile collapses onto one bucket and prints VAL = POC = VAH, which
    # the brief then narrated as if a 3-hour range were a value area
    # (panel 2026-08-07, ETH: "VAL = POC = 1,900 à 03:31 UTC"). An immature
    # profile is not a small signal, it is no signal — do not serve it.
    vp_session = None
    if now_ts is not None and candles_1h:
        day_start = _start_of_utc_day(now_ts)
        today = [c for c in candles_1h if c["t"] >= day_start]
        if len(today) >= SESSION_MIN_HOURS:
            prof = spread_profile(today, bucket=bkt, va=0.70)
            if prof and prof.get("vah") is not None \
                    and prof.get("val") is not None \
                    and float(prof["vah"]) - float(prof["val"]) >= bkt:
                vp_session = prof

    vp_comp30 = (spread_profile(candles_1h, bucket=bkt, va=0.70)
                 if candles_1h else None)

    return {
        "spot_usd": spot,
        "pdh": float(prior_day["h"]),
        "pdl": float(prior_day["l"]),
        "day_low": float(latest_day["l"]),
        "day_high": float(latest_day["h"]),
        # Completed candles ONLY (audit 2026-08-03): Binance returns the
        # currently-forming candle as the LAST row, so the raw [-3:] put a
        # live tick under a "close" label — the intraday integrity gate then
        # rejected briefs on a wick ("a wick doesn't count" is the product's
        # own rule), and the audit table printed a non-close to the reader.
        # Only the final row can be forming; drop it iff its 4h window is
        # still open at now_ts.
        "last_4h_closes": [round(float(c["c"])) for c in (
            candles_4h[:-1]
            if now_ts is not None and candles_4h
            and candles_4h[-1]["t"] + 4 * 3600 > now_ts
            else candles_4h)[-3:]],
        "vp_week": vp,
        "ema_1d": {"20": _ema_last(closes_1d, 20),
                   "50": _ema_last(closes_1d, 50),
                   "200": _ema_last(closes_1d, 200)},
        "pwh": pwh,
        "pwl": pwl,
        "pmh": pmh,
        "pml": pml,
        "ema_4h": {"20": _ema_last(closes_4h, 20),
                   "50": _ema_last(closes_4h, 50),
                   "200": _ema_last(closes_4h, 200)},
        "vp_session": vp_session,
        "vp_comp30": vp_comp30,
    }
