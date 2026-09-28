"""THE ADMIN PREVIEW — what a specialist would say now, and lately. Writes nothing.

Pure over candles already read: the verdict at the latest closed hour, the
latest setup the rule would have proposed (searched back through every
candle given, so an empty fortnight never means « wait for the market »),
and a census of the window — setups and silences by reason. Cards and
counts, never a result: no outcome is simulated here.

The census judges the RULE alone: whether a card was already pending or a
trade already followed at that hour is the pilot's knowledge, not the
family's, so a busy hour counts as a setup here.
"""
from __future__ import annotations

from decimal import Decimal

from .availability import decide

HOUR = 3600
CENSUS_H = 14 * 24


def from_market(read: dict) -> tuple:
    """`(candles, volumes)` from `Market.candles`: `[t, o, h, l, c, v]` strings."""
    bougies, volumes = {}, {}
    for t, o, h, l, c, v in read["closed"]:
        bougies[t] = tuple(Decimal(x) for x in (o, h, l, c))
        volumes[t] = Decimal(v)
    return bougies, volumes


def census(module, candles: dict, volumes: dict, params: dict, now_ts: int,
           window_h: int = CENSUS_H, funding=None) -> dict:
    """The preview of one parameter set. Raises `ValueError` on refused
    parameters, like the family: a preview of wrong settings is no preview."""
    if not candles:
        return {"now": None, "latest_setup": None, "setups": 0, "silences": {},
                "window": None}
    #: ONLY THE FAMILY'S DECISION HOURS: an hour it never decides at is not
    #: a silence, and never shows as a failed setup.
    pas = module.DECISION_H * HOUR
    dernier = now_ts - now_ts % pas
    premier = min(candles) + HOUR
    instants = range(dernier, premier - 1, -pas)
    maintenant = decide(module, dernier, candles, volumes, params, funding)
    compte, silences, dernier_setup = 0, {}, None
    for H in instants:
        verdict = maintenant if H == dernier else decide(
            module, H, candles, volumes, params, funding)
        dans_fenetre = H > dernier - window_h * HOUR
        if verdict["status"] == "setup":
            if dernier_setup is None:
                dernier_setup = {"t": H, "verdict": verdict}
            if dans_fenetre:
                compte += 1
        elif dans_fenetre:
            silences[verdict["why"]] = silences.get(verdict["why"], 0) + 1
        if not dans_fenetre and dernier_setup is not None:
            break
    return {"now": {"t": dernier, "verdict": maintenant},
            "latest_setup": dernier_setup, "setups": compte,
            "silences": dict(sorted(silences.items(), key=lambda kv: -kv[1])),
            "window": [max(dernier - window_h * HOUR, premier), dernier]}


def preview_at(module, params: dict, inputs: dict, T: int, *, withhold=()) -> dict:
    """THE FAMILY'S OWN VERDICT AT T (mandate T3 §3.4) on the inputs visible
    at T — a pass's kept inputs or a live read — through the one filter.
    `withhold=("funding",)` removes the series before evaluation: a family
    that reads it answers with its named silence."""
    bougies, volumes = from_market(inputs)
    taux = None if "funding" in withhold else {h: r for h, r in inputs.get("funding", [])}
    return decide(module, T, bougies, volumes, params, taux)
