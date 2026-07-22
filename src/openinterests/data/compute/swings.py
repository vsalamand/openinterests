from __future__ import annotations


def recent_swings(candles: list, k: int = 5) -> dict | None:
    """Find the most recent confirmed pivot high and pivot low.

    A pivot high at index i (k <= i <= len-1-k) is one where candles[i]["h"]
    equals the max high over the window [i-k, i+k] (strict-or-equal, so ties
    count). A pivot low at index i is the analogous min over lows in the same
    window. Returns the pivot with the LARGEST index for each kind.

    None-safe: returns None if the series is too short (len < 2*k+1) or if no
    pivot of either kind is found.
    """
    n = len(candles)
    if n < 2 * k + 1:
        return None

    pivot_high = None
    pivot_low = None
    for i in range(k, n - k):
        window = candles[i - k:i + k + 1]
        h = float(candles[i]["h"])
        l = float(candles[i]["l"])
        if h == max(float(c["h"]) for c in window):
            pivot_high = i
        if l == min(float(c["l"]) for c in window):
            pivot_low = i

    if pivot_high is None or pivot_low is None:
        return None

    hc = candles[pivot_high]
    lc = candles[pivot_low]
    return {
        "high": {"index": pivot_high, "t": hc["t"], "price": float(hc["h"])},
        "low": {"index": pivot_low, "t": lc["t"], "price": float(lc["l"])},
    }
