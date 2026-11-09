"""WHAT WAS KNOWABLE AT T — one contract for every series (mandate MVP 2 T3 §4).

A decision at instant T sees a row only if that row was effectively
available at T, and no older than the freshness its family declares for
that series. The same function serves the replay, `preview_at(T)`, the live
preview, the pilot, the scenario and the admin's examples: `decide` is the
only way a family is asked for a verdict, so a family never receives
unfiltered inputs and cannot read a row published after T.

AVAILABILITY, PER SERIES
------------------------
- A 1h candle opening at t is available at its close, t + 3600.
- A funding rate keyed h (the top of the hour it is paid for) is available
  at h + FUNDING_MARGIN_S: the publication lag of Hyperliquid's
  `fundingHistory`. Until the lag is measured, the conservative margin of
  one hour applies (§4).
- Gaps stay gaps: nothing is interpolated.

FRESHNESS
---------
A family declares `SERIES = {name: max_age_s}`: the series it reads, and
the largest age (T minus the newest visible row's own instant: a candle's
opening, a rate's hour) it accepts. A declared series that is withheld,
unavailable, or older than that yields the silence naming it —
`a series needed by the rule is missing: funding` — and the family is not
asked. A family that does not declare a series never receives it.
"""
from __future__ import annotations

from collections.abc import Mapping
from decimal import Decimal

HOUR = 3600
#: The conservative margin of §4. The lag was measured on 2026-09-28 (under
#: 2.5 s; docs/history/machine/MVP2-T3-FUNDING-LAG.md): on full-hour decisions any
#: margin from that lag to one hour admits the same rows, so the hour stays.
FUNDING_MARGIN_S = HOUR
CANDLES, FUNDING = "candles", "funding"
MISSING_SERIES = "a series needed by the rule is missing: {}"


class _Upto(Mapping):
    """A read-only view of a series holding only the rows available at T:
    a lookup of a later row is a miss, exactly as if it had not been read."""

    __slots__ = ("_rows", "_last", "_conv")

    def __init__(self, rows: Mapping, last_key: int, conv=None):
        self._rows, self._last, self._conv = rows, last_key, conv

    def __getitem__(self, key):
        if key > self._last:
            raise KeyError(key)
        valeur = self._rows[key]
        return self._conv(valeur) if self._conv else valeur

    def __contains__(self, key):
        return key <= self._last and key in self._rows

    def __iter__(self):
        return (k for k in self._rows if k <= self._last)

    def __len__(self):
        return sum(1 for _ in self)


def last_available(series: str, T: int) -> int:
    """The latest key of `series` a decision at T may see."""
    if series == CANDLES:
        return T - HOUR
    if series == FUNDING:
        return T - FUNDING_MARGIN_S
    raise ValueError(f"no availability rule for the series {series!r}")


def _newest(rows: Mapping, last_key: int):
    if not rows:
        return None
    if last_key in rows:
        return last_key
    anterieures = [k for k in rows if k <= last_key]
    return max(anterieures) if anterieures else None


def visible(module, T: int, candles: Mapping, volumes: Mapping, funding=None) -> tuple:
    """`(candles, volumes, funding, missing)` as a decision at T sees them.

    `funding` is `{hour: rate}` (strings or Decimals) or `None` when the
    series was withheld or could not be read; `missing` names the first
    declared series that is absent or too old, or is `None`."""
    declare = getattr(module, "SERIES", {CANDLES: HOUR})
    fin = last_available(CANDLES, T)
    vues = {CANDLES: _Upto(candles, fin)}
    volumes_vus = _Upto(volumes, fin)
    taux = None
    if FUNDING in declare:
        if funding is not None:
            taux = _Upto(funding, last_available(FUNDING, T), lambda r: Decimal(str(r)))
        vues[FUNDING] = taux
    for nom, age_max in declare.items():
        vue = vues.get(nom)
        if vue is None:
            return vues[CANDLES], volumes_vus, taux, nom
        recent = _newest(vue._rows, vue._last)
        if recent is None or T - recent > age_max:
            return vues[CANDLES], volumes_vus, taux, nom
    return vues[CANDLES], volumes_vus, taux, None


def decide(module, T: int, candles: Mapping, volumes: Mapping, values: dict,
           funding=None) -> dict:
    """The family's verdict at T on what was knowable at T — the only way a
    family is asked. A declared series missing or stale is the family's
    missing-data silence, naming the series; the family is not called."""
    bougies, vols, taux, manque = visible(module, T, candles, volumes, funding)
    if manque is not None:
        #: THE PARAMETERS ARE STILL JUDGED: wrong settings have no verdict,
        #: whatever the data.
        refus = module.check(values)
        if refus:
            raise ValueError("; ".join(refus))
        return {"status": "silent", "why": module.MISSING,
                "text": MISSING_SERIES.format(manque), "facts": {"series": manque}}
    if FUNDING in getattr(module, "SERIES", {}):
        return module.evaluate(bougies, vols, T, values, funding=taux)
    return module.evaluate(bougies, vols, T, values)
