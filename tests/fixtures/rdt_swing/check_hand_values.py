"""Re-computes the numbers written by hand in the C3 oracle cases (lot C3, trading system no. 1) — not a test.

Each case may carry `checks`: the intermediate values its `derivation` relies on (an SMA, an EMA, a Wilder ATR, a
Heikin-Ashi candle, a mean overlap, a relative strength). This script expands the case's candle series, keeps the
candles closed at the case's `instant_ms` (or up to `upto_t`, a candle's opening, inclusive) and recomputes each value
with the product's own measures (`ideas/indicators.py`; `ideas/measures.py` when present, lot C1), so that an
arithmetic slip of the hand author is caught. It checks the hand arithmetic only: the decisions in `expected` are
the oracle's reading of the specification and are not recomputed here.

    PYTHONPATH=src python3 tests/fixtures/rdt_swing/check_hand_values.py

`expand` is the reference reading of the compact series format (README.md, « Series »).
"""
from __future__ import annotations

import json
import sys
from decimal import Decimal
from pathlib import Path

from openinterests.ideas.indicators import atr_last, ema_last

try:  # lot C1 (PR #1580); the fallbacks below are the same formulas, written from the specification
    from openinterests.ideas.measures import heikin_ashi, overlap_mean, relative_strength, sma_last
except ImportError:  # pragma: no cover - before C1 is merged
    heikin_ashi = overlap_mean = relative_strength = sma_last = None

HERE = Path(__file__).parent
STEP_MS = {"1d": 86_400_000, "4h": 14_400_000, "1h": 3_600_000}
FILES = ("m1_market.json", "m2_selection.json", "m3_levels.json", "m4_ranking.json", "m5_planning.json",
         "m6_trigger.json", "m7_risk.json", "m8_policy.json", "m9_evaluation.json")


def expand(series: dict) -> list:
    """The compact series as candles {t, o, h, l, c, v} (Decimal), oldest first, the first opening at `start`, each
    next one `step` later. Each row is one candle; or `{"repeat": n, o, h, l, c, v}`: n identical candles; or
    `{"cycle": [candles], "times": n}`: that list of candles n times over; or `{"skip": n}`: n slots without a candle
    (a hole in the series)."""
    step, t, out = STEP_MS[series["step"]], series["start"], []
    for row in series["candles"]:
        if "skip" in row:
            t += step * row["skip"]
            continue
        rows = row["cycle"] * row["times"] if "cycle" in row else [row] * row.get("repeat", 1)
        for r in rows:
            out.append({"t": t, **{k: Decimal(r[k]) for k in "ohlcv"}})
            t += step
    return out


def closed(series: dict, instant: int) -> list:
    step = STEP_MS[series["step"]]
    return [k for k in expand(series) if k["t"] + step - 1 < instant]


def _sma(cs, n):
    return sum((k["c"] for k in cs[-n:]), Decimal(0)) / n


def _ha(cs):
    out, ho, hc = [], None, None
    for k in cs:
        ho = (k["o"] + k["c"]) / 2 if ho is None else (ho + hc) / 2
        hc = (k["o"] + k["h"] + k["l"] + k["c"]) / 4
        out.append({"t": k["t"], "o": ho, "c": hc, "h": max(k["h"], ho, hc), "l": min(k["l"], ho, hc)})
    return out


def _overlap(cs, n):
    last = cs[-1 - n:]
    tot = Decimal(0)
    for p, k in zip(last, last[1:]):
        rng = k["h"] - k["l"]
        tot += max(min(k["h"], p["h"]) - max(k["l"], p["l"]), Decimal(0)) / rng
    return tot / n


def _get(case: dict, path: str) -> dict:
    node = case["inputs"]
    for part in path.split("."):
        node = node[part]
    return node


def _candles(case, check) -> list:
    series = _get(case, check["series"])
    cs = closed(series, case["instant_ms"])
    if "upto_t" in check:
        cs = [k for k in cs if k["t"] <= check["upto_t"]]
    return cs


def _same(got: Decimal, want: str) -> bool:
    """Equal at the precision written: '96.8594' matches 96.859375 (rounded to 4 places)."""
    w = Decimal(want)
    places = -w.as_tuple().exponent if w.as_tuple().exponent < 0 else 0
    return got.quantize(Decimal(1).scaleb(-places)) == w if places else got == w


def compute(case: dict, check: dict):
    kind = check["kind"]
    if kind == "fr":
        a = closed(_get(case, check["asset"]), case["instant_ms"])
        r = closed(_get(case, check["reference"]), case["instant_ms"])
        if relative_strength:
            return relative_strength(a, r, check["d"], check["f"], check.get("n", 14))
        def move(cs):
            at = {k["t"]: i for i, k in enumerate(cs)}
            return (cs[at[check["f"]]]["c"] - cs[at[check["d"]]]["c"]) / atr_last(cs[:at[check["d"]] + 1], check.get("n", 14))
        return move(a) - move(r)
    cs = _candles(case, check)
    if kind == "sma":
        return (sma_last or _sma)(cs, check["n"])
    if kind == "ema":
        return ema_last(cs, check["n"])
    if kind == "atr":
        return atr_last(cs, check.get("n", 14))
    if kind == "overlap_mean":
        return (overlap_mean or _overlap)(cs, check["n"])
    if kind == "ha":
        ha = (heikin_ashi or _ha)(cs)
        k = next(x for x in ha if x["t"] == check["at_t"])
        return {f: k[f] for f in ("o", "c", "h", "l") if f in check}
    if kind == "count":
        return Decimal(len(cs))
    if kind == "close":
        return next(k["c"] for k in cs if k["t"] == check["at_t"])
    raise ValueError(f"unknown check kind {kind}")


def main() -> int:
    slips = total = 0
    for name in FILES:
        path = HERE / name
        if not path.exists():
            continue
        doc = json.loads(path.read_text())
        for case in doc["cases"] + [q["case"] for q in doc.get("open_questions", []) if "case" in q]:
            for check in case.get("checks", []):
                total += 1
                got = compute(case, check)
                if isinstance(got, dict):
                    bad = {f: str(v) for f, v in got.items() if not _same(v, check[f])}
                else:
                    bad = None if _same(got, check["value"]) else str(got)
                if bad:
                    slips += 1
                    print(f"SLIP {name} {case['id']} {check}: computed {bad}")
    print(f"{total} hand values checked, {slips} slip(s); measures from C1: {'yes' if sma_last else 'no (fallbacks)'}")
    return 1 if slips else 0


if __name__ == "__main__":
    sys.exit(main())
