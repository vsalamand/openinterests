"""Session clock, levels and state — pure functions over 5m candles.

Every timestamp constant is UTC and FIXED (INTRADAY-V2-SPEC "Session
clock" + round-3 amendment: session specs ship as constants with unit
tests before the gate runs). The 13:30-14:30 IB tracks the NYSE first
hour during US daylight time; the spec deliberately pins UTC rather than
exchange time — the November DST shift moves the true NYSE open to
14:30 UTC and the pre-registered windows do NOT follow it. That drift is
a recorded limitation, not a bug: replay and live share one clock.

Candle dicts: {"t": epoch_s_open, "o","h","l","c","v","tb"} — "v" = base
volume, "tb" = taker-buy base volume (Binance klines field 9). The 5m CVD
delta of a candle is 2*tb - v (buy volume minus sell volume). HL candles
carry no "tb": CVD-gated logic degrades to unconfirmed (grade cap), never
to a guess.
"""
from __future__ import annotations

DAY_S = 86400
SPAN_5M = 300

#: Session windows, seconds from the UTC day open — the frozen clock.
ASIA = (0, 7 * 3600)             # 00:00-07:00  Asia high/low
LONDON = (7 * 3600, 12 * 3600)   # 07:00-12:00  London high/low
BRIEF_T = 13 * 3600              # 13:00        the brief frames the day
IB = (13 * 3600 + 1800, 14 * 3600 + 1800)   # 13:30-14:30  NYSE first hour
DETECT = (13 * 3600, 20 * 3600)  # setups detected 13:00-20:00 only
IB_RETEST_CUTOFF = 17 * 3600     # no retest by 17:00 -> no card
EXPIRY = 21 * 3600               # the session thesis dies with the session

#: Value-area share for the daily volume profile (auction convention).
VA_SHARE = 0.70
#: Profile bin: 0.05% of the day's close (price-proportional, like the
#: weekly profile's auto bucket — a fixed $ bin collapses on other scales).
PROFILE_BIN_PCT = 0.0005


def day_of(ts: int) -> int:
    return ts - (ts % DAY_S)


def is_weekday(day: int) -> bool:
    """Mon-Fri for a UTC day epoch (epoch day 0 = Thursday)."""
    return (day // DAY_S + 3) % 7 < 5


def window(candles: list, day: int, lo_s: int, hi_s: int) -> list:
    """Candles whose OPEN sits in [day+lo_s, day+hi_s)."""
    return [c for c in candles if day + lo_s <= c["t"] < day + hi_s]


def hi_lo(candles: list) -> "tuple | None":
    if not candles:
        return None
    return (max(float(c["h"]) for c in candles),
            min(float(c["l"]) for c in candles))


def session_vwap(candles: list, upto_ts: "int | None" = None) -> "float | None":
    """Volume-weighted typical price of the given candles, optionally only
    those CLOSED by `upto_ts` (a VWAP citing candles still open would let
    the replay see the future)."""
    pv = vol = 0.0
    for c in candles:
        if upto_ts is not None and c["t"] + SPAN_5M > upto_ts:
            continue
        v = float(c.get("v") or 0)
        pv += (float(c["h"]) + float(c["l"]) + float(c["c"])) / 3 * v
        vol += v
    return pv / vol if vol else None


def vwap_band(candles: list, upto_ts: "int | None" = None) -> "tuple | None":
    """(vwap, volume-weighted std of typical price) over closed candles —
    the ±1σ band F2 breaks out of. None without volume."""
    tps, vols = [], []
    for c in candles:
        if upto_ts is not None and c["t"] + SPAN_5M > upto_ts:
            continue
        v = float(c.get("v") or 0)
        if v:
            tps.append((float(c["h"]) + float(c["l"]) + float(c["c"])) / 3)
            vols.append(v)
    tot = sum(vols)
    if not tot:
        return None
    vwap = sum(t * v for t, v in zip(tps, vols)) / tot
    var = sum(v * (t - vwap) ** 2 for t, v in zip(tps, vols)) / tot
    return vwap, var ** 0.5


def pct_of(sorted_vals: list, q: float) -> "float | None":
    """q-th percentile (0-100) of a pre-sorted list — the deterministic
    threshold form every 2.1 family uses instead of absolute levels."""
    if not sorted_vals:
        return None
    i = max(0, min(len(sorted_vals) - 1,
                   round(q / 100 * (len(sorted_vals) - 1))))
    return sorted_vals[i]


def volume_profile(candles: list) -> "dict | None":
    """POC/VAH/VAL of a candle set: volume spread uniformly across each
    candle's high-low range into price-proportional bins, value area grown
    greedily around the POC to VA_SHARE (auction convention)."""
    if not candles:
        return None
    step = float(candles[-1]["c"]) * PROFILE_BIN_PCT
    if step <= 0:
        return None
    bins: dict = {}
    for c in candles:
        h, l, v = float(c["h"]), float(c["l"]), float(c.get("v") or 0)
        lo_b, hi_b = int(l // step), int(h // step)
        share = v / (hi_b - lo_b + 1)
        for b in range(lo_b, hi_b + 1):
            bins[b] = bins.get(b, 0.0) + share
    if not bins:
        return None
    poc_b = max(sorted(bins), key=lambda b: bins[b])
    total = sum(bins.values())
    covered, lo_b, hi_b = bins[poc_b], poc_b, poc_b
    while covered < VA_SHARE * total:
        up, dn = bins.get(hi_b + 1, 0.0), bins.get(lo_b - 1, 0.0)
        if up <= 0 and dn <= 0:
            break
        if up >= dn:
            hi_b += 1
            covered += up
        else:
            lo_b -= 1
            covered += dn
    mid = step / 2
    return {"poc": poc_b * step + mid, "vah": hi_b * step + mid,
            "val": lo_b * step + mid}


def atr_5m(candles: list, upto_ts: int, n: int = 14) -> "float | None":
    """ATR(n) over the last n closed 5m candles before `upto_ts`."""
    closed = [c for c in candles if c["t"] + SPAN_5M <= upto_ts]
    if len(closed) < n + 1:
        return None
    trs = []
    for i in range(len(closed) - n, len(closed)):
        pc = float(closed[i - 1]["c"])
        trs.append(max(float(closed[i]["h"]) - float(closed[i]["l"]),
                       abs(float(closed[i]["h"]) - pc),
                       abs(float(closed[i]["l"]) - pc)))
    return sum(trs) / n


def daily_atr(days: list, n: int = 14) -> "float | None":
    """ATR(n) over complete prior days, each given as its 5m candle list."""
    if len(days) < n + 1:
        return None
    daily = [{"h": max(float(c["h"]) for c in d),
              "l": min(float(c["l"]) for c in d),
              "c": float(d[-1]["c"])} for d in days if d]
    if len(daily) < n + 1:
        return None
    trs = [max(daily[i]["h"] - daily[i]["l"],
               abs(daily[i]["h"] - daily[i - 1]["c"]),
               abs(daily[i]["l"] - daily[i - 1]["c"]))
           for i in range(len(daily) - n, len(daily))]
    return sum(trs) / n


def cvd(candles: list) -> "float | None":
    """Net taker delta (buy vol - sell vol) over the candles; None when the
    taker field is absent — absence degrades the CONFIRMATION, never fakes
    one (true footprint honesty, same clause as the swing orderflow)."""
    if not candles or any(c.get("tb") is None for c in candles):
        return None
    return sum(2 * float(c["tb"]) - float(c.get("v") or 0) for c in candles)


#: Regime router constants (round-2 amendment: the router is deterministic
#: from 5m only and is backtested inside the gate). A session is TRENDING
#: when its IB is at least as wide as the 20-day median IB AND the session
#: VWAP moved more than VWAP_SLOPE_MIN_PCT between 12:00 and 14:30 —
#: directional participation, not just a wide opening auction. Everything
#: else is RANGING (Setup B forbidden there; B-in-range goes to the
#: witness arm).
VWAP_SLOPE_MIN_PCT = 0.10


def regime(ib_width: "float | None", ib_median_20d: "float | None",
           vwap_1200: "float | None", vwap_1430: "float | None") -> "str | None":
    if None in (ib_width, ib_median_20d, vwap_1200, vwap_1430) \
            or not vwap_1200 or not ib_median_20d:
        return None
    slope_pct = abs(vwap_1430 / vwap_1200 - 1) * 100
    return ("trending" if ib_width >= ib_median_20d
            and slope_pct >= VWAP_SLOPE_MIN_PCT else "ranging")


def day_state(candles: list, day: int, prior_days: "list | None" = None) -> dict:
    """Everything the detectors read for one session day, computed once:
    prior-day levels, Asia/London extremes, IB, the two VWAP anchors, the
    router inputs. `prior_days` = list of 5m candle lists, oldest first,
    ending with day-1, CALENDAR days (a Monday's prior day is Sunday —
    BTC trades it; code-review 2026-08-09). The IB median alone filters
    to weekday priors: a weekend 13:30-14:30 is not an NYSE first hour
    and would deflate the reference."""
    prior_days = prior_days or []
    prior = prior_days[-1] if prior_days else []
    out: dict = {"day": day}
    if prior:
        out["pdh"] = max(float(c["h"]) for c in prior)
        out["pdl"] = min(float(c["l"]) for c in prior)
        out["pdc"] = float(prior[-1]["c"])
        out["prior_profile"] = volume_profile(prior)
    out["asia"] = hi_lo(window(candles, day, *ASIA))
    out["london"] = hi_lo(window(candles, day, *LONDON))
    ib_candles = window(candles, day, *IB)
    out["ib"] = hi_lo(ib_candles)
    out["daily_atr"] = daily_atr(prior_days)
    ib_widths = []
    weekday_priors = [d for d in prior_days
                      if d and is_weekday(day_of(d[0]["t"]))]
    for d in weekday_priors[-20:]:
        w = hi_lo([c for c in d if IB[0] <= c["t"] % DAY_S < IB[1]])
        if w:
            ib_widths.append(w[0] - w[1])
    out["ib_median_20d"] = (sorted(ib_widths)[len(ib_widths) // 2]
                            if ib_widths else None)
    day_candles = window(candles, day, 0, EXPIRY)
    out["vwap_1200"] = session_vwap(day_candles, upto_ts=day + 12 * 3600)
    out["vwap_1430"] = session_vwap(day_candles, upto_ts=day + IB[1])
    if out["ib"]:
        out["regime"] = regime(out["ib"][0] - out["ib"][1],
                               out["ib_median_20d"],
                               out["vwap_1200"], out["vwap_1430"])
    else:
        out["regime"] = None
    return out
