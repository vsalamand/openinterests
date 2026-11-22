"""A STRATEGY'S CONDITION IN ITS MEASURES' WORDS (Strategies, lot 4; framing 61 §2): « Price ↓ · OI ↑ · 24h », « Price % ·
7d < 0 », « Volume ≥ 2× usual · 24h », « Price vs EMA 20 · 1D > 0 % » — one wording for the library, the strategy's page,
the Builder's screener and an idea's card on an asset (lot 4 review, round 5: the card wrote « Spot bid », a setup's
name, as if it were a reading). The readings keep their names as theses, never shown as facts.

Here, beside `readings`, so that the asset page's idea card reads it without importing the strategies package (the order
path's guard, tests/test_strategies_guard.py); `strategies.picker` says the same. Pure: nothing read."""
from __future__ import annotations

from openinterests.market import readings

#: A READING SAID BY ITS MEASURES (`readings.READINGS`' conditions), never as a fact of the market
WORDS = {"Long build-up": "Price ↑ · OI ↑", "Short build-up": "Price ↓ · OI ↑", "Short covering": "Price ↑ · OI ↓",
         "Long unwinding": "Price ↓ · OI ↓", "Spot bid": "CVD spot > 0 · perps < 0",
         "Spot offer": "CVD spot < 0 · perps > 0", "Volume spike": "Volume ≥ 2× usual"}
SYMBOL = {"above": ">", "below": "<", "at_least": "≥", "at_most": "≤"}


def words(c: dict) -> str:
    """A criterion (`element`, `params`, `comparison`, `values`) in its measures' words."""
    from openinterests.app import columns
    p = c["params"]
    if c["element"] == "m.reading":
        return f"{WORDS.get(p['reading'], p['reading'])} · {p['window']}"
    #: THE COMPARISON KEPT WHOLE (lot 4 review: « > 0 / % » wrapped apart at 400 px): no break inside « > 0 % »
    if c["element"] == "m.level":
        return f"Price vs {p['level']} {SYMBOL[c['comparison']]} {c['values'][0]} %"
    if p["metric"] == "volume_x":
        #: ONE MEASURE, ONE LABEL (lot 4 review): « Volume ≥ 1.5× usual · 24h », as the reading « Volume ≥ 2× usual »
        return f"Volume {SYMBOL[c['comparison']]} {c['values'][0]}× usual · {p['window']}"
    unit = readings.unit_of(p["metric"], p["window"])
    return (f"{columns.METRICS[p['metric']]['name']}{' · ' + unit if unit else ''} "
            f"{SYMBOL[c['comparison']]} {c['values'][0]}")
