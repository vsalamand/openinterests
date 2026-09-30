"""WHY A PLAN RANKS WHERE IT DOES — the facts behind its score, pure.

Vincent, 2026-09-30: each plan of a scan is shown as « rank X/N by setup
quality », with its score and ONE fact taken from its six real factors —
the fact that best explains its place, never the same line on every card.
The ranking is the setup's quality under the rules; it does not forecast
the final R, and no text says otherwise. The points of each factor stay on
the Screener.

THE RULE. A factor's weight in the difference is its points minus the mean
of the other plans' points on that factor. The first plan shows its
largest lead; every other plan its largest lead when it has one, else its
largest gap. A plan alone shows its strongest factor, as a share of its
maximum. The fact reads the plan's own recorded value (`filters`,
`score`): « 📊 volume 2.8× ».
"""
from __future__ import annotations

import re
from decimal import ROUND_HALF_UP, Decimal

D = Decimal
#: The six factors of mandate §4 and their maximum points (`scan.score`).
MAX = {"relative_volume": 25, "cleanliness": 20, "outperformance": 20,
       "adx": 15, "open_interest": 10, "funding": 10}
#: One emoji per factor, so a fact is recognised before it is read.
EMOJI = {"relative_volume": "📊", "cleanliness": "🕯️", "outperformance": "🏁",
         "adx": "📈", "open_interest": "🧲", "funding": "💸"}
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
        return f"volume {v}×"
    if name == "cleanliness":
        body, wick = _CLEAN.match(_filter(fiche, "cleanliness")).groups()
        return f"clean candle, wick {_pct(D(wick))}"
    if name == "outperformance":
        return f"beats {s['comparator']}, +{_pct(D(_filter(fiche, '7-day change')))} in 7 d"
    if name == "adx":
        return f"trend ADX {D(_filter(fiche, 'ADX')).quantize(D('1'))}"
    if name == "open_interest":
        now, before = (D(x) for x in _OI.match(_filter(fiche, "open interest")).groups())
        return f"open interest +{_pct(now / before - 1)} in 3 d"
    return f"funding {(D(_filter(fiche, 'funding')) * 100).quantize(D('0.001'))} %/h"


def fact(fiche: dict, name: str) -> str:
    return f"{EMOJI[name]} {label(fiche, name)}"


def ranked(fiches: list) -> list:
    """The plans by score, as the scan ranked them (unrounded, then rank)."""
    return sorted(fiches, key=lambda f: (-D(f["score"]["total_unrounded"]), f["rank"]))


def explain(fiches: list) -> dict:
    """{plan_id: {"rank": x, "of": n, "facts": [text]}} for a scan's plans."""
    plans = ranked(fiches)
    n = len(plans)
    out = {}
    for x, f in enumerate(plans, start=1):
        if n == 1:
            name = max(MAX, key=lambda k: (_points(f, k) / MAX[k], -list(MAX).index(k)))
        else:
            others = [g for g in plans if g is not f]
            lead = {k: _points(f, k) - sum(_points(g, k) for g in others) / len(others)
                    for k in MAX}
            order = sorted(MAX, key=lambda k: (-lead[k], list(MAX).index(k)))
            name = order[0] if x == 1 or lead[order[0]] > 0 else order[-1]
        out[f["plan_id"]] = {"rank": x, "of": n, "facts": [fact(f, name)]}
    return out
