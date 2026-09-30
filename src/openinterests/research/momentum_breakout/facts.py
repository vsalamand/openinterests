"""THE FACTS A TRADER COMPARES — a plan's recorded values, pure.

Vincent, 2026-09-30, after four phone tests: the list shows only the plans
one can act on, each with the SAME comparable indicators — relative volume
of the breakout, ADX, change of open interest over three days — and no
score; the card states the signal in two facts. Every value is the plan's
own recorded one (`filters`, `score`); nothing here computes a forecast.
"""
from __future__ import annotations

import re
from decimal import ROUND_HALF_UP, Decimal

D = Decimal
_OI = re.compile(r"^(\S+) vs (\S+) at ")


def _filter(fiche: dict, name: str) -> str:
    return next(f["value"] for f in fiche["filters"] if f["name"] == name)


def _pct(x: Decimal) -> str:
    return f"{(x * 100).quantize(D('1'), rounding=ROUND_HALF_UP)} %"


def volume(fiche: dict) -> str:
    """The breakout day's volume over its 20-day average, as the scan estimated it."""
    return f"{D(fiche['score']['relative_volume_estimate']['value']).quantize(D('0.1'))}×"


def adx(fiche: dict) -> str:
    return f"{D(_filter(fiche, 'ADX')).quantize(D('1'), rounding=ROUND_HALF_UP)}"


def open_interest(fiche: dict) -> str:
    """The change of Hyperliquid open interest since three days before."""
    now, before = (D(x) for x in _OI.match(_filter(fiche, "open interest")).groups())
    change = now / before - 1
    return f"{'+' if change >= 0 else '−'}{_pct(abs(change))}"


def metrics(fiche: dict) -> str:
    """One line, the same three indicators for every plan of a list."""
    return f"vol {volume(fiche)} · ADX {adx(fiche)} · OI {open_interest(fiche)}"


def signal(fiche: dict) -> list:
    """The two facts that state the signal on the card."""
    return [f"Close above its 20-day high on {volume(fiche)} average volume",
            f"Trend ADX {adx(fiche)} · open interest {open_interest(fiche)} in 3 days"]


def ranked(fiches: list) -> list:
    """The plans in the scan's order (its internal score, never shown)."""
    return sorted(fiches, key=lambda f: (-D(f["score"]["total_unrounded"]), f["rank"]))
