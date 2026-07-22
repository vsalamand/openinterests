from __future__ import annotations


def avwap_from(candles: list, anchor_index: int) -> list:
    """Anchored VWAP from `anchor_index` through the end of `candles`.

    For i < anchor_index: None. For i >= anchor_index: the cumulative
    volume-weighted typical price sum(tp_j * v_j) / sum(v_j) for j in
    [anchor_index..i], where tp = (h+l+c)/3 and v = vb+vs (or an already
    computed "v" field). Guards a zero cumulative volume with None. Returns a
    list the same length as `candles`, aligned 1:1.
    """
    out: list = [None] * len(candles)
    tpv_sum = 0.0
    v_sum = 0.0
    for i in range(anchor_index, len(candles)):
        c = candles[i]
        h, l, cl = float(c["h"]), float(c["l"]), float(c["c"])
        v = float(c["v"]) if "v" in c else float(c.get("vb", 0)) + float(c.get("vs", 0))
        tp = (h + l + cl) / 3
        tpv_sum += tp * v
        v_sum += v
        out[i] = (tpv_sum / v_sum) if v_sum != 0 else None
    return out
