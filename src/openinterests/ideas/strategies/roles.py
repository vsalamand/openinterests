"""EVENT OR CONDITION — every criterion of the catalogue and of Momentum's plan filters, in one table (Vincent,
2026-10-13, on the designer's v5):

- an EVENT happened at a candle — a swing high or low swept, a divergence, an A-B-C structure confirmed, a close
  through a level or a high, the shape of the signal candle. It is the trigger: shown in the Signal line with its
  candle and drawn on the chart, NEVER read again (today's price against the swept level, or the divergence read
  anew, would give a false conclusion);
- a CONDITION can genuinely be read again now — the 24h volume, a range of RSI, the trend against its EMA, the ADX,
  the strength against BTC or ETH, a change in %, the open interest's change, the funding. The Checklist lists
  these alone, at detection and now. A condition failing now is information, never an exit.

`role(c)` reads a criterion (its element, and for a level its comparison: a crossing or a sweep is an event, a
close above or below a level a condition); an element missing from the table is an error, never a guess."""
from __future__ import annotations

EVENT, CONDITION, RETIRED = "event", "condition", "retired"

ELEMENTS = {
    # the engine's elements (Momentum's v6 and the kept versions)
    "universe": CONDITION,
    "daily.close_vs_ema": CONDITION, "daily.rsi": CONDITION, "daily.adx": CONDITION,
    "daily.relative_strength_7d": CONDITION, "daily.relative_strength_24h_7d": CONDITION,
    "daily.change_24h": CONDITION, "daily.change_7d": CONDITION,
    "4h.change_24h": CONDITION, "4h.change_7d": CONDITION,
    "ctx.funding": CONDITION, "ctx.oi_vs_72h": CONDITION, "ctx.oi_vs_24h": CONDITION,
    "daily.close_above_20d_high": EVENT, "daily.body": EVENT, "daily.upper_wick": EVENT,
    "4h.structure_abc": EVENT, "divergence": EVENT,
    # the Builder's catalogue
    "m.close_vs_ema": CONDITION, "m.ema_vs_ema": CONDITION, "m.rsi": CONDITION, "m.adx": CONDITION,
    "m.change": CONDITION, "m.volume": CONDITION, "m.volume_change": CONDITION, "m.oi_change": CONDITION,
    "m.spot_volume_change": CONDITION, "m.spot_cvd": CONDITION,
    "m.reading": CONDITION, "m.data": CONDITION, "m.level": CONDITION,                     # Data's readings and measures (Trade Ideas §3)
    "m.funding": CONDITION, "m.relative_strength": CONDITION, "m.range_width": CONDITION,
    "m.breakout_high": EVENT, "m.breakdown_low": EVENT, "m.structure_abc": EVENT, "m.structure_abc_short": EVENT,
    "m.body": EVENT, "m.upper_wick": EVENT,
    # a level: by its comparison (`LEVEL_EVENTS`)
    "level.key": CONDITION, "level.condition": CONDITION,
    "retired.market_cap": RETIRED, "retired.breakout_volume": RETIRED,
}
#: a level crossed or swept is an event; a close above, below or within a level is a condition
LEVEL_EVENTS = ("crossed_up", "crossed_down", "swept_above", "swept_below")

#: MOMENTUM'S PLAN FILTERS, as its fiches name them (`market.CRITERIA`)
MOMENTUM_FILTERS = {
    "24 h volume": CONDITION, "trend": CONDITION, "RSI": CONDITION, "ADX": CONDITION, "relative strength": CONDITION,
    "24 h change": CONDITION, "7-day change": CONDITION, "open interest": CONDITION, "funding": CONDITION,
    "structure": EVENT,
}


def role(c: dict) -> str:
    """`event`, `condition` or `retired` of a criterion; KeyError for an element not in the table."""
    e = c["element"]
    if e in ("level.key", "level.condition") and c.get("comparison") in LEVEL_EVENTS:
        return EVENT
    return ELEMENTS[e]


#: A CRITERION'S ROLE IN A VERSION (swing product mandate, lot 6a): what the trader reads it as, in this table's own
#: terms — the TRIGGER is the event (WHY's card, never read again); CONTEXT and ABSTAIN are conditions, read again in
#: the Conditions block. A version written before has no role: it reads exactly as before. One version's roles are
#: all or none (`check`); the evaluation never reads them — every criterion must pass, whatever its role.
CONTEXT, TRIGGER, ABSTAIN = "context", "trigger", "abstain"
ROLES = (CONTEXT, TRIGGER, ABSTAIN)
#: CONFIGURATION → ENTRY (timeframe mandate, 2026-10-17): a version on its units' closes names the trigger's events
#: SETUP — they confirm its configuration — and adds ENTRY: the criteria its entry's unit judges after the
#: confirmation. A version before keeps its words
SETUP, ENTRY = "setup", "entry"
ROLES_V2 = (CONTEXT, SETUP, ENTRY, ABSTAIN)
#: THE SIMPLE STRATEGY'S PARTS (Trade Ideas mandate §3): its Setup is CONDITIONS (« precondition »), judged with its
#: Context at the trigger's close; its trigger is the event the engine names « setup », shown « Trigger »
PRECONDITION = "precondition"
ROLES_SIMPLE = (CONTEXT, PRECONDITION, SETUP)
WORDS_SIMPLE = {CONTEXT: "Context", PRECONDITION: "Setup", SETUP: "Trigger"}
#: their words on the page, the card and the Builder
WORDS = {CONTEXT: "Context", TRIGGER: "Trigger", ABSTAIN: "Abstains when", SETUP: "Setup", ENTRY: "Entry"}
#: AN ABSTENTION (Vincent, 2026-10-14): the author sets the ABSTENTION CONDITION itself (« abstains when 24h change
#: > 30 % »); the version STORES its exact complement, the criterion that must pass (« ≤ 30 % »), so the evaluation
#: is unchanged and passing means « not in the abstention condition ». Only a comparison whose complement is another
#: comparison of the catalogue, exactly (strict against inclusive), takes the role — the map is its own inverse
COMPLEMENT = {"above": "at_most", "at_most": "above", "below": "at_least", "at_least": "below"}


def flip(c: dict) -> dict:
    """The criterion with its exact complement: the abstention as the author sets it ↔ the criterion stored."""
    return dict(c, comparison=COMPLEMENT[c["comparison"]])


def declared(c: dict) -> "str | None":
    """The role a version wrote on the criterion, or None (a version without roles)."""
    return c.get("role")


def allowed(c: dict, v2: bool = False, simple: bool = False) -> tuple:
    """The roles the criterion may take: an event is the trigger; a condition context, or abstain when its
    comparison has an exact complement (a level's close is not one); a retired element none. For a version on its
    units' closes (`v2`), an event on a unit is Setup or Entry, and a condition on a unit may be Entry too (a close
    above a level or an EMA, timeframe mandate §1)."""
    kind = role(c)
    if simple:                                          # the simple strategy's parts (Trade Ideas mandate §3)
        return (SETUP,) if kind == EVENT else (CONTEXT, PRECONDITION) if kind == CONDITION else ()
    exact = kind == CONDITION and c.get("comparison") in COMPLEMENT and not c["element"].startswith("level.")
    if v2:
        from .configuration import unit
        on = unit(c) is not None
        if kind == EVENT:
            return (SETUP, ENTRY) if on else ()
        if kind == CONDITION:
            return (CONTEXT,) + ((ENTRY,) if on else ()) + ((ABSTAIN,) if exact else ())
        return ()
    if kind == EVENT:
        return (TRIGGER,)
    if kind == CONDITION:
        return (CONTEXT, ABSTAIN) if exact else (CONTEXT,)
    return ()


def check(criteria: list, v2: bool = False, simple: bool = False) -> list:
    """`(index, error)` for each criterion whose role does not fit: an unknown role, a role its kind refuses, or a
    criterion without one in a version with roles."""
    if not any(isinstance(c, dict) and "role" in c for c in criteria):
        return []
    out = []
    for i, c in enumerate(criteria):
        if not isinstance(c, dict) or c.get("element") not in ELEMENTS:
            continue                                    # the criterion's own error says why
        if "role" not in c:
            out.append((i, "every criterion of a version with roles has one"))
        elif c["role"] not in allowed(c, v2, simple):
            out.append((i, f"{c['role']!r} not in {list(allowed(c, v2, simple))}"))
    return out


def fill(criteria: list, v2: bool = False) -> list:
    """Once one criterion has a role, each other without one — or with one its kind refuses — gets its default:
    an event the trigger (for a version on its units' closes, Setup), a condition context; a word that is no role is
    left for validation to refuse. Without any role, untouched — but for a version on its units' closes, whose
    configuration reads its Setup criteria: each gets its default. In place; returned."""
    if v2 or any("role" in c for c in criteria):
        for c in criteria:
            if c.get("element") in ELEMENTS and c.get("role", CONTEXT) in (ROLES_V2 if v2 else ROLES) \
                    and c.get("role") not in allowed(c, v2):
                c.pop("role", None)
                if allowed(c, v2):
                    c["role"] = allowed(c, v2)[0]
    return criteria
