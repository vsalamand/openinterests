"""M1-C1 — the frozen candidate's ONE implementation (invariant 2).

Verbatim canonization of the rules evaluated in stage E and frozen in
docs/history/EXPERIMENT-3-CANDIDATE.md (sha 270bfba7..., prereg 339d2be0, T0 =
2026-08-31 22:57:11+02). The shadow collector, any future look and any
re-evaluation import THESE functions — never a copy. Constants are
FROZEN: changing any of them is a protocol violation, not a tuning.
"""
from __future__ import annotations

#: frozen constants — prereg experiment-3-candidate-M1C1
A_OI_WIN, A_OI_DD, A_PX_DD, A_FUND_MAX = 42, -0.10, -0.10, 0.0
B_OI_WIN, B_OI_FRAC, B_FUND_PCTILE, B_PX_UP, B_PX_WIN = 180, 0.999, 0.90, 0.10, 42
HOLD_BARS = 18          # 3 jours en 4h
ATR_MULT_SIZING = 2.5   # dénominateur de sizing uniquement — AUCUN stop


def _oi_series(cs: list, i: int, n: int) -> list:
    out = []
    for j in range(max(0, i - n + 1), i + 1):
        if "oi" in cs[j]:
            out.append(cs[j]["oi"])
    return out


def signal_a(cs: list, i: int) -> int:
    """Branche A — achat d'épuisement après purge. +1 ou 0."""
    ois = _oi_series(cs, i, A_OI_WIN)
    if len(ois) < 30:
        return 0
    px_max = max(b["h"] for b in cs[max(0, i - A_OI_WIN + 1):i + 1])
    if max(ois) <= 0 or px_max <= 0:
        return 0
    if (ois[-1] / max(ois) - 1) <= A_OI_DD \
            and (cs[i]["c"] / px_max - 1) <= A_PX_DD \
            and cs[i]["fund"] <= A_FUND_MAX:
        return 1
    return 0


def signal_b(cs: list, i: int) -> int:
    """Branche B — fade d'encombrement. -1 ou 0."""
    ois = _oi_series(cs, i, B_OI_WIN)
    if len(ois) < 120 or ois[-1] < max(ois) * B_OI_FRAC:
        return 0
    funds = sorted(b["fund"] for b in cs[max(0, i - B_OI_WIN + 1):i + 1])
    thr = funds[int(B_FUND_PCTILE * len(funds))]
    px_min = min(b["l"] for b in cs[max(0, i - B_PX_WIN + 1):i + 1])
    if px_min <= 0:
        return 0
    if cs[i]["fund"] > max(thr, 0.0) and (cs[i]["c"] / px_min - 1) >= B_PX_UP:
        return -1
    return 0


def signal(cs: list, i: int) -> int:
    """Le livre gelé : une position par coin, A évaluée avant B."""
    return signal_a(cs, i) or signal_b(cs, i)
