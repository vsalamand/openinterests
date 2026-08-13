"""THE APERTURE — how wide the detectors look.

Vincent, 2026-08-13, adopting all three of the panel's unanimous
recommendations (*« Ok pour les 3 choses »*), after the R chain measured
the binding constraint: **0.50 selected setups a day**, with stage 4's
pre-registered read at N=1 against a floor of 40, no journal anomaly
above its floor, and no portfolio policy in the stage-5 book refusing
anything because at that throughput the book is never full.

Every downstream stage is starved by the same number, and the panel's
four voices ranked the same fix first: widen detection, accept false
positives, *« sans règles de refus côté agent »* (Fable).

WHAT MAY WIDEN, AND WHAT MAY NOT
--------------------------------
This is the distinction that makes the change honest, and it is not the
one "lower all thresholds by 30%" would make (Grok's phrasing).

A **signal** threshold decides WHETHER WE LOOK at a candidate: a
percentile on taker delta, a minimum move, a reclaim window. Relaxing it
finds more candidates, some of them worse. That is the trade the panel
asked for and the trade a starved funnel should take.

A **geometry** constraint decides WHETHER THE TRADE IS FUNDABLE once the
candidate exists: `min_rr`, the stop floor and cap, the stop buffer, the
retracement band. Relaxing those does not find more setups — it emits
*worse* ones, at a lower R:R, on wider stops. It buys throughput by
lowering the quality of what is counted, which would corrupt the very
metric the throughput is supposed to feed. They are frozen here.

So the aperture opens on discovery and never on economics.

NOTHING IS LOST
---------------
The old, strict population stays fully recoverable: every card carries
`strict`, true when the setup ALSO fires at the pre-widening parameters.
The strict arm is therefore derived at READ time rather than duplicated
as cards — the same mechanism `sel_score` already uses for SELECT_MIN,
and for the same reason: one population read once cannot become two
verdicts by accident, and a threshold read forward as a RESPONSE CURVE
is worth more than a threshold chosen today by taste.

That is also finding R-10's lesson applied early: the question "was 30%
the right amount" is answerable from the journal instead of argued.

ONE CONSTANT
------------
`WIDEN` is the only number. It is deliberately a single knob so the
level at which discovery stops is one line to move, and the level is
Vincent's to set (CLAUDE.md, 2026-08-12) — the agent builds the
machinery and reports the curve.
"""
from __future__ import annotations

#: The aperture. 0.30 is the panel's own starting figure and it has NO
#: evidence behind it — which is exactly why the response curve exists.
#: `strict` on every card makes the pre-widening population recoverable,
#: so this number is a measurement to be revised, not a claim.
WIDEN = 0.30

#: Signal thresholds — a minimum the candidate must EXCEED. Relaxing
#: multiplies down, so more candidates clear.
_FLOORS = ("move_pct", "move_floor_pct", "break_min_pct",
           "reclaim_min_pct", "depth_atr_frac", "depth_floor_pct",
           "oi_drop_pct", "spread_pct")

#: Percentile thresholds — expressed as "top (100-p)% of the
#: distribution". Relaxing accepts a proportionally fatter tail rather
#: than subtracting percentage points, because at p=99 and p=95 the same
#: subtraction means two very different things.
_PERCENTILES = ("casc_pct", "delta_pct", "flow_pct",
                "funding_pct", "oi_pct")

#: CEILINGS — a maximum the candidate must stay UNDER (a compression
#: band's width, a maximum drawdown). Relaxing multiplies UP, not down.
#: The distinction matters and the first version of this file did not
#: make it: putting a ceiling in `_FLOORS` would TIGHTEN it while
#: claiming to widen, which is the worst kind of bug here — it would
#: reduce throughput under a change whose entire purpose is to raise it,
#: and the response curve would read as "widening does not help".
_CEILINGS = ("band_pct",)

#: Windows, in candles or minutes — more time to satisfy a condition is
#: more chances for it to be satisfied.
_WINDOWS = ("flip_window_n", "reclaim_window_n", "window_n", "reclaim_min",
            "win_n")

#: FROZEN. Fundability, not discovery. Listed explicitly rather than left
#: implicit so a future parameter is a deliberate choice on someone's
#: part instead of silently inheriting the aperture.
GEOMETRY = ("min_rr", "min_rr_gross", "min_stop_pct", "max_stop_pct",
            "stop_buffer_pct", "retr_lo", "retr_hi", "passive_frac",
            "move_n", "flip_window_n_min")


def widen(params: dict, factor: float = WIDEN) -> dict:
    """The widened overlay for one detector's parameter set.

    Returns ONLY the keys that changed, so it is an overlay over the
    detector's own defaults and never a second copy of them — a copied
    parameter set is the twin that drifts the day a default moves.
    """
    if factor <= 0:
        return {}
    out: dict = {}
    for key, value in params.items():
        if key in GEOMETRY or not isinstance(value, (int, float)):
            continue
        if key in _FLOORS:
            out[key] = round(value * (1 - factor), 4)
        elif key in _CEILINGS:
            out[key] = round(value * (1 + factor), 4)
        elif key in _PERCENTILES:
            # 95 -> 92.5, 99 -> 98.5: accept `factor` more of the tail.
            out[key] = round(100 - (100 - value) * (1 + factor), 4)
        elif key in _WINDOWS:
            out[key] = max(int(round(value * (1 + factor))), int(value) + 1)
    return out


def key(setup: dict) -> tuple:
    """Identity of a detected setup, for matching the strict pass against
    the wide one.

    Family, instant and direction — never the levels. A widened
    parameter can move an entry or a stop by a hair (a lower
    `stop_buffer_pct` would, if it were widenable), and matching on
    levels would then report every strict setup as a new discovery,
    which would silently inflate exactly the number this change is
    measured on.
    """
    return (setup.get("family"), setup.get("ts"), setup.get("direction"))
