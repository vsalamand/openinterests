"""WHY A PLAN RANKS WHERE IT DOES — the facts behind its score, pure.

Vincent, 2026-09-30: each plan of a scan is shown as « rank X/N by setup
quality », with its score and one or two facts taken from its six real
factors — the facts that explain the difference in score, never the same
line on every card. The ranking is the setup's quality under the rules; it
does not forecast the final R, and no text says otherwise.

THE RULE. A factor's weight in the difference is its points minus the mean
of the other plans' points on that factor. The first plan shows its two
largest leads; every other plan its largest lead and its largest gap. A
plan alone shows its two strongest factors, as a share of their maximum.
Each fact reads the plan's own recorded value (`filters`, `score`) and
the points it earned: « ▲ breakout volume 2.6× · 23/25 pts ».
"""
from __future__ import annotations

import re
from decimal import ROUND_HALF_UP, Decimal

D = Decimal
#: The six factors of mandate §4 and their maximum points (`scan.score`).
MAX = {"relative_volume": 25, "cleanliness": 20, "outperformance": 20,
       "adx": 15, "open_interest": 10, "funding": 10}
UP, DOWN = "▲", "▼"
_OI = re.compile(r"^(\S+) vs (\S+) at ")
_CLEAN = re.compile(r"^body (\S+), upper wick (\S+)$")


def _filter(fiche: dict, name: str) -> str:
    return next(f["value"] for f in fiche["filters"] if f["name"] == name)


def _pct(x: Decimal) -> str:
    return f"{(x * 100).quantize(D('1'), rounding=ROUND_HALF_UP)} %"


def _points(fiche: dict, name: str) -> Decimal:
    return D(fiche["score"]["factors"][name])


def label(fiche: dict, name: str) -> str:
    """The factor's recorded value, in a few words."""
    s = fiche["score"]
    if name == "relative_volume":
        v = D(s["relative_volume_estimate"]["value"]).quantize(D("0.1"))
        return f"breakout volume {v}×"
    if name == "cleanliness":
        body, wick = _CLEAN.match(_filter(fiche, "cleanliness")).groups()
        return f"candle body {_pct(D(body))}, wick {_pct(D(wick))}"
    if name == "outperformance":
        return f"beats {s['comparator']}, up {_pct(D(_filter(fiche, '7-day change')))} in 7 d"
    if name == "adx":
        return f"trend ADX {D(_filter(fiche, 'ADX')).quantize(D('1'))}"
    if name == "open_interest":
        now, before = (D(x) for x in _OI.match(_filter(fiche, "open interest")).groups())
        return f"open interest +{_pct(now / before - 1)} in 3 d"
    return f"funding {(D(_filter(fiche, 'funding')) * 100).quantize(D('0.001'))} %/h"


def fact(fiche: dict, name: str, sign: str) -> str:
    pts = _points(fiche, name).quantize(D("1"), rounding=ROUND_HALF_UP)
    return f"{sign} {label(fiche, name)} · {pts}/{MAX[name]} pts"


def ranked(fiches: list) -> list:
    """The plans by score, as the scan ranked them (unrounded, then rank)."""
    return sorted(fiches, key=lambda f: (-D(f["score"]["total_unrounded"]), f["rank"]))


def explain(fiches: list) -> dict:
    """{plan_id: {"rank": x, "of": n, "facts": [text, …]}} for a scan's plans."""
    plans = ranked(fiches)
    n = len(plans)
    out = {}
    for x, f in enumerate(plans, start=1):
        if n == 1:
            best = sorted(MAX, key=lambda k: -_points(f, k) / MAX[k])[:2]
            facts = [fact(f, k, UP) for k in best]
        else:
            others = [g for g in plans if g is not f]
            lead = {k: _points(f, k) - sum(_points(g, k) for g in others) / len(others)
                    for k in MAX}
            order = sorted(MAX, key=lambda k: (-lead[k], list(MAX).index(k)))
            if x == 1:
                facts = [fact(f, k, UP) for k in order[:2] if lead[k] > 0] \
                    or [fact(f, order[0], UP)]
            else:
                facts = [fact(f, order[0], UP)] if lead[order[0]] > 0 else []
                if lead[order[-1]] < 0:
                    facts.append(fact(f, order[-1], DOWN))
        out[f["plan_id"]] = {"rank": x, "of": n, "facts": facts}
    return out
