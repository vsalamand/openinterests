"""THE FACTS A TRADER COMPARES — a plan's recorded values, pure.

Vincent, 2026-09-30, after four phone tests: the list shows only the plans
one can act on, each with the SAME comparable indicators and no score —
the three criteria that weigh most in the score (breakout volume 25 points,
candle cleanliness 20, outperformance 20) — and the card states the signal
in two facts, ADX and open interest among them. Every value is the plan's
own recorded one (`filters`, `score`); nothing here computes a forecast.
"""
from __future__ import annotations

import re
from decimal import ROUND_HALF_UP, Decimal

D = Decimal
_OI = re.compile(r"^(\S+) vs (\S+) at ")
_CLEAN = re.compile(r"^body (\S+), upper wick (\S+)$")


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


def body(fiche: dict) -> str:
    """The breakout candle's body over its range: the cleanliness criterion."""
    return _pct(D(_CLEAN.match(_filter(fiche, "cleanliness")).group(1)))


def week(fiche: dict) -> str:
    """The seven-day change the outperformance criterion rests on."""
    change = D(_filter(fiche, "7-day change"))
    return f"{'+' if change >= 0 else '−'}{_pct(abs(change))}"


#: THE LIST'S LEGEND, said once under its lines.
LEGEND = "vol: breakout volume vs 20-day avg · body: candle body / range · 7d: change"


def metrics(fiche: dict) -> str:
    """One line, the same three indicators for every plan of a list: the
    three heaviest criteria of the score."""
    return f"vol {volume(fiche)} · body {body(fiche)} · 7d {week(fiche)}"


def signal(fiche: dict) -> list:
    """The two facts that state the signal on the card."""
    return [f"Close above its 20-day high on {volume(fiche)} average volume",
            f"Trend ADX {adx(fiche)} · open interest {open_interest(fiche)} in 3 days"]


def ranked(fiches: list) -> list:
    """The plans in the scan's order (its internal score, never shown)."""
    return sorted(fiches, key=lambda f: (-D(f["score"]["total_unrounded"]), f["rank"]))
