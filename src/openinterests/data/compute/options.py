from __future__ import annotations

import math
from datetime import datetime, timezone

MONTHS = {m: i + 1 for i, m in enumerate(
    ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"])}

_FIELDS = (
    "max_pain", "flip_usd", "flip_display", "gex_musd_1pct", "oi_front_btc",
    "front_expiry_date", "front_expiry_days",
    "iv_front_pct", "iv_30d_pct", "breakeven_1d_pct", "skew_7d_pts", "skew_30d_pts",
)


def parse_expiry(s):
    d, mon, y = int(s[:-5]), s[-5:-2], 2000 + int(s[-2:])
    return datetime(y, MONTHS[mon], d, 8, tzinfo=timezone.utc)


def bs_gamma(S, K, T, iv):
    if T <= 0 or iv <= 0:
        return 0.0
    d1 = (math.log(S / K) + 0.5 * iv * iv * T) / (iv * math.sqrt(T))
    return math.exp(-0.5 * d1 * d1) / math.sqrt(2 * math.pi) / (S * iv * math.sqrt(T))


def bs_delta(S, K, T, iv, is_call):
    if T <= 0 or iv <= 0:
        return 0.0
    d1 = (math.log(S / K) + 0.5 * iv * iv * T) / (iv * math.sqrt(T))
    n = 0.5 * (1 + math.erf(d1 / math.sqrt(2)))
    return n if is_call else n - 1


def _r1(x):
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return None
    return round(x, 1)


def _r2(x):
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return None
    return round(x, 2)


def build_options(chain: dict, spot: float, now_ts: int) -> dict:
    now = datetime.fromtimestamp(now_ts, tz=timezone.utc)

    opts = []
    for o in chain.get("options") or []:
        T = (parse_expiry(o["exp"]) - now).total_seconds() / (365.25 * 86400)
        if T <= 0:
            continue
        opts.append({"K": o["K"], "T": T, "iv": o["iv"],
                     "oi": o["oi"] or 0, "call": o["call"], "exp": o["exp"]})

    if not opts:
        return {f: None for f in _FIELDS}

    def net_gex(S):
        tot = 0.0
        for o in opts:
            g = bs_gamma(S, o["K"], o["T"], o["iv"]) * o["oi"] * S * S * 0.01
            tot += g if o["call"] else -g
        return tot

    # gamma flip: scan +-15% around spot in 0.5% steps, interpolate the sign change
    flip, prev_s, prev_v = None, None, None
    for i in range(-30, 31):
        s = spot * (1 + i / 200)
        v = net_gex(s)
        if prev_v is not None and (v > 0) != (prev_v > 0):
            flip = prev_s + (s - prev_s) * abs(prev_v) / (abs(prev_v) + abs(v))
            break
        prev_s, prev_v = s, v

    expiries = sorted({o["exp"] for o in opts}, key=parse_expiry)
    front = expiries[0]

    # max pain + front OI on the nearest expiry
    nxt = [o for o in opts if o["exp"] == front]
    strikes = sorted({o["K"] for o in nxt})

    def payout(S):
        return (sum(o["oi"] * max(S - o["K"], 0) for o in nxt if o["call"])
                + sum(o["oi"] * max(o["K"] - S, 0) for o in nxt if not o["call"]))

    max_pain = min(strikes, key=payout) if strikes else None
    oi_front = sum(o["oi"] for o in nxt)

    def skew25(exp):
        sub = [o for o in opts if o["exp"] == exp and o["oi"] > 0]
        try:
            c = min((o for o in sub if o["call"]),
                    key=lambda o: abs(bs_delta(spot, o["K"], o["T"], o["iv"], True) - 0.25))
            p = min((o for o in sub if not o["call"]),
                    key=lambda o: abs(bs_delta(spot, o["K"], o["T"], o["iv"], False) + 0.25))
            return 100 * (p["iv"] - c["iv"])
        except ValueError:
            return float("nan")

    def atm_iv(exp):
        sub = [o for o in opts if o["exp"] == exp]
        if not sub:
            return float("nan")
        k = min({o["K"] for o in sub}, key=lambda k: abs(k - spot))
        ivs = [o["iv"] for o in sub if o["K"] == k]
        return 100 * sum(ivs) / len(ivs)

    def nearest_expiry(days):
        return min(expiries, key=lambda e: abs((parse_expiry(e) - now).days - days))

    e7, e30 = nearest_expiry(7), nearest_expiry(30)

    iv_front = atm_iv(front)
    breakeven = iv_front * math.sqrt(1 / 365) if not math.isnan(iv_front) else float("nan")

    return {
        "max_pain": int(max_pain) if max_pain is not None else None,
        "flip_usd": round(flip) if flip is not None else None,
        "flip_display": round(flip / 100) * 100 if flip is not None else None,
        "gex_musd_1pct": round(net_gex(spot) / 1e6, 1),
        "oi_front_btc": round(oi_front),
        # The front-expiry OI was shown without its settlement date — the
        # panel could not decide whether to wait for the pin (2026-08-01).
        "front_expiry_date": parse_expiry(front).strftime("%Y-%m-%d"),
        # Calendar days, not elapsed-seconds floor: a 08:00 UTC settlement
        # read at 13:00 the day before is "tomorrow", yet 19h//86400 printed
        # "0 days" against the prose (recurring panel catch, 2026-08-05).
        "front_expiry_days": max(0, (parse_expiry(front).date() - now.date()).days),
        "iv_front_pct": _r1(iv_front),
        "iv_30d_pct": _r1(atm_iv(e30)),
        "breakeven_1d_pct": _r2(breakeven),
        "skew_7d_pts": _r1(skew25(e7)),
        "skew_30d_pts": _r1(skew25(e30)),
    }
