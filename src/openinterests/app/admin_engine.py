"""THE ADMIN'S ENGINE SETTINGS, READ ONLY — the Consultation of A2, revision 3 (`openinterests-reviews/77-trade-like-a-
machine/v2/build/A2/`, `setups-view`; Vincent, `81-trading-intelligence/DECISIONS-2026-11-30.md`: « Engine settings est
good »; 2026-12-02: « ok vas y » — the engine's settings page, first read only, then the versioned change under O72).

What the version in force of Break / Bounce runs with, grouped as A2 groups it: one line of what lives under it (living
hypotheses and their markets, open theoretical positions, the last close judged, the next close); the four parameters a
version may change (A2 CADRAGE §3.2), each with its value and unit; the three timeframes; the methodology in folding
sections — Conditions, Trigger, Plan rules, Ranking, and the eight values the method sets.

ONE SOURCE FOR EVERY VALUE: the version is the one the passes judge with (`hypotheses_pass.rules_in_force`, the
released file `ideas/systems/break-bounce/v<n>.json` read and checked against its pin by `system_rules`), its numbers
read by the engine's own `hypotheses.parameters`; the elements the ranking leaves out are the engine's
(`hypotheses.UNRANKED`), the universes held from publication the version's. This module writes no number of the system:
only the words around them.

No edit, no bound: the versioned change, its bounds and its activation are the next lot (O72 blocks activation until
the engine judges each hypothesis under its own version). Decides nothing, writes nothing.
"""
from __future__ import annotations

import re
from decimal import Decimal

from openinterests.app import admin_hypotheses as ah
from openinterests.app import ui
from openinterests.ideas import hypotheses as hx

D = Decimal
h = ui.h

#: WHERE THE ADMIN SERVES IT (`scripts/machine/hypotheses_admin.py`)
BASE = ah.ENGINE
TITLE = "Engine settings"
#: THE FOUR VALUES A VERSION MAY CHANGE (A2 CADRAGE §3.2: the three risk thresholds and the display), in A2's order:
#: the parameter's name in the version, its name, the word after its value, its ⓘ (A1's)
PARAMETERS = (
    ("entry_half_r", "Entry zone", "R", "How far past the event's close an entry is still taken"),
    ("max_stop_distance", "Stop distance", "maximum",
     "A stop farther than this from the event's close refuses the plan · the entry zone ends where the stop would be "
     "this far from the entry price"),
    ("min_net_rr", "Net RR from worst entry", "minimum", "Smallest reward over risk from the worst entry, fees included"),
    ("home_watching", "Watching on the Home", "shown", "Watching ideas on the Home before See all"),
)
#: THE VALUES THE METHOD SETS (A2 CADRAGE §3.2: no field; they change by a decision and a released version): the
#: parameter's name in the version, its name, its source
FIXED = (
    ("window_candles", "Level window", "Method"),
    ("ready_validity_4h", "Validity", "Method"),
    ("strong_pivot", "Strong pivot", "Method · measured"),
    ("level_group_atr_daily", "Level grouping", "Method"),
    ("range_min_contacts", "Range edge", "Method"),
    ("bounce_tolerance_atr_4h", "Bounce tolerance", "Method"),
    ("fine_pivot", "Fine pivot", "Convention · Williams"),
    ("atr_period", "ATR period", "Convention · Wilder"),
)
#: THE ENGINE'S TIMEFRAMES AND WHAT EACH JUDGES (A2 CADRAGE §3.1): none is a setting
TIMEFRAMES = (("4H", "Clock", "Levels · side · trigger · plan · invalidation"),
              ("1H", "Ends and fills", "Stop · target · late"),
              ("Daily", "Context", "Level grouping · trend context · higher scale"))
#: THE RANKING'S ELEMENTS, BY THE ENGINE'S NAMES (`hypotheses.elements`), as the Admin says them
ELEMENT_WORDS = {"daily_context": "Daily trend", "reference_market": "reference Daily trend", "maturity": "maturity",
                 "participation": "Volume × 4H", "positioning": "OI 4H", "relative_strength": "Relative strength"}
#: THE UNIVERSES THE ENGINE JUDGES
UNIVERSES = ("Crypto", "Commodities", "FX", "Stocks", "Indices")
CHEVRON = '<svg class="cv2" viewBox="0 0 24 24" aria-hidden="true"><path d="M6 9l6 6 6-6"/></svg>'


def num(v) -> str:
    """A version's number as written, never in exponent form (`0.10` → `0.1`, `180` → `180`)."""
    return f"{D(str(v)).normalize():f}"


def value_text(name: str, v) -> str:
    """A parameter's value as the page says it: the stop distance in percent, the others as the version writes them."""
    return f"{num(D(str(v)) * 100)} %" if name == "max_stop_distance" else num(v)


def fixed_rule(name: str, p: dict) -> str:
    """A fixed value's rule, its numbers the version's."""
    atr = num(p["atr_period"])
    if name == "window_candles":
        return f'{num(p[name])} 4H candles · {num(D(p[name]) * hx.H4 / hx.DAY)} days'
    if name == "ready_validity_4h":
        return f'{num(p[name])} 4H candles · {num(D(p[name]) * hx.H4 / hx.H)} h'
    if name in ("strong_pivot", "fine_pivot"):
        return f"{num(p[name])} candles each side"
    if name == "level_group_atr_daily":
        return f"{num(p[name])} × ATR {atr} Daily"
    if name == "range_min_contacts":
        return f"{num(p[name])} contacts"
    if name == "bounce_tolerance_atr_4h":
        return f"{num(p[name])} × ATR {atr} 4H"
    return num(p[name])


def summary(rules: dict, hyps: "dict | None", views: "dict | None", *, now_ms: int) -> str:
    """THE ONE-LINE SYNTHESIS (A2: no KPI card): what lives under the version in force — its living hypotheses and their
    markets, its open theoretical positions —, the close the passes judged last and the next one. A registry not read
    is said, never zero."""
    if hyps is None:
        living, positions = "Not read", "Not read"
    else:
        mine = [x for x in hyps.values() if x["version"] == rules["version"] and x["state"] != hx.ENDED]
        markets = len({x["coin"] for x in mine})
        living = (f'{len(mine)} hypothes{"is" if len(mine) == 1 else "es"} · '
                  f'{markets} market{"" if markets == 1 else "s"}')
        positions = str(sum((x.get("position") or {}).get("status") == "open" for x in hyps.values()
                            if x["version"] == rules["version"]))
    #: THE 4H CLOCK READ ALONE (review of 765c88b4, finding 1, and its second pass): the 4h close the views say — the
    #: hourly pass rewrites its own instant each hour, even when the 4h close failed —; late once the next close is
    #: past the hour its block retries in (`scripts/machine/hypotheses_pass.py`), its delay said; judged in part past
    #: that hour, said
    close = (views or {}).get("close_ms")
    close = close if isinstance(close, int) and not isinstance(close, bool) else None
    if close is None:
        last, late = "Not read", True
    elif now_ms - close > hx.H4 + hx.H:
        last, late = f"{ah.when(close)} UTC · {(now_ms - close) // hx.H} h ago", True
    elif views.get("complete") is False and now_ms - close > hx.H:
        last, late = f"{ah.when(close)} UTC · incomplete", True
    else:
        last, late = f"{ah.when(close)} UTC", False
    parts = (("Living", living, False), ("Open positions", positions, False), ("Last close", last, late),
             ("Next close", f'{ah.when(ah.next_close(now_ms), "%H:%M")} UTC', False))
    mark = {True: ' class="late"', False: ""}
    return ('<div class="sum2">' + "".join(f"<span><em>{a}</em><b{mark[x]}>{h(b)}</b></span>" for a, b, x in parts)
            + "</div>")


def parameters_table(p: dict) -> str:
    rows = "".join(f'<div class="pm2"><b>{h(label)}{ah.info(tip)}</b>'
                   f'<span class="tn">{h(value_text(name, p[name]))} <i>{h(unit)}</i></span></div>'
                   for name, label, unit, tip in PARAMETERS)
    return ('<section class="mod"><div class="mhd"><h2>Parameters</h2></div><div class="tbl">'
            '<div class="pm2 th"><span>Parameter</span><span class="tn">Value</span></div>' + rows + "</div></section>")


def timeframes() -> str:
    return ('<section class="mod"><div class="mhd"><h2>Timeframes</h2></div><div class="tf3">'
            + "".join(f"<div><b>{a}</b><em>{b}</em><span>{c}</span></div>" for a, b, c in TIMEFRAMES)
            + "</div></section>")


def methodology(rules: dict, p: dict) -> str:
    """THE METHOD IN FOLDING SECTIONS (A2): closed, each says what it holds; open, A1's rows. Its numbers the
    version's, its held universes the version's, its unranked elements the engine's."""
    held = list(rules["rules"]["publication"]["session_rule_pending"])
    published = [u for u in UNIVERSES if u not in held]
    atr = num(p["atr_period"])
    ranked = [ELEMENT_WORDS[k] for k in ELEMENT_WORDS if k not in hx.UNRANKED]
    unranked = "".join(ah.kv(ELEMENT_WORDS[k], "Not read · not in the rank") for k in hx.UNRANKED)
    kv = ah.kv
    groups = (
        ("Conditions", "Markets · side · level · Break · Bounce",
         kv("Markets", " · ".join(published)
            + (f'<br><span class="sub2">{" · ".join(held)} · judged, not published</span>' if held else ""))
         + kv("Side", "4H trend · Uptrend longs · Downtrend shorts · no trend both")
         + kv("Level", "Swing pivot · 4H · grouped within the level window")
         + kv("Break", "Nearest resistance above · a strong low since its last contact · "
                       f'no trend: {num(p["range_min_contacts"])} contacts')
         + kv("Bounce", "Trend: nearest former resistance below · range: support, then resistance, then back")),
        ("Trigger", "Break · Bounce",
         kv("Break", "4H close beyond the level")
         + kv("Bounce", f'Touch within {num(p["bounce_tolerance_atr_4h"])} × ATR {atr} 4H, '
                        "then a 4H close beyond the contact candle")),
        ("Plan rules", "Entry zone · stop · target · ends",
         kv("Entry zone", "From the trigger close to the worst entry")
         + kv("Stop", "Break: beyond the last fine pivot · Bounce: beyond the contact candle")
         + kv("Target", "Break: next strong level, else the nearest credible higher-scale level, else level + height to "
                        "the floor · Bounce: extreme since the last contact, or the range's other edge · short: the "
                        "mirror")
         + kv("Ends", "Stop · Target · Late · Invalidation · Validity")),
        ("Ranking", "Elements · order",
         kv("Elements", " · ".join(ranked)) + unranked
         + kv("Order", "Ready first, then elements, then distance in Daily ATR")),
    )
    out = "".join(f'<details class="md2"><summary><b>{t}</b><span>{g}</span>{CHEVRON}</summary>'
                  f'<div class="mdb"><div class="kvs">{body}</div></div></details>' for t, g, body in groups)
    fixed = "".join(f'<div class="fx2"><b>{h(label)}</b><span>{h(fixed_rule(name, p))}</span>'
                    f'<span class="hm2">{h(source)}</span></div>' for name, label, source in FIXED)
    out += (f'<details class="md2"><summary><b>Fixed values</b><span>{len(FIXED)} set by the method</span>{CHEVRON}'
            '</summary><div class="mdb"><div class="tbl"><div class="fx2 th"><span>Value</span><span>Rule</span>'
            f'<span class="hm2">Source</span></div>{fixed}</div></div></details>')
    return f'<section class="mod"><div class="mhd"><h2>Methodology</h2></div><div class="tbl mdl">{out}</div></section>'


def page(rules: dict, hyps: "dict | None", views: "dict | None", *, now_ms: int) -> str:
    """THE PAGE'S BODY. `rules`: the version in force (`hypotheses_pass.rules_in_force`); `hyps`:
    `hypothesis_registry.hypotheses`, None when the registry could not be read; `views`: the views written last."""
    p = hx.parameters(rules)
    name = ah.SYSTEM_NAMES.get(rules["id"], rules["id"])
    head = (f'<div class="whyh"><b>{h(name)}</b><span class="nst">Version {h(rules["version"])}</span>'
            f'<code>{h(rules["sha256"][:7])}</code><span class="st1 r">In force</span></div>')
    return head + summary(rules, hyps, views, now_ms=now_ms) + parameters_table(p) + timeframes() + methodology(rules, p)


#: WHY `system_rules` REFUSES A VERSION, by its own words (`system_rules.load`, `latest`), as the Admin says it
REFUSALS = (("was rewritten", "rewritten since its release"), ("is not pinned", "not released"),
            ("is not ", "rewritten since its release"))


def refused(exc: Exception) -> str:
    """THE VERSION IN FORCE REFUSED (review of 765c88b4, finding 2): the 4h pass reads the same version
    (`hypotheses_pass.four_hour_pass`, `rules_in_force`) and stops on the same refusal — said as the engine's state, the
    version and why, never as a page not read."""
    text = str(exc)
    m = re.search(r"\bv(\d+)\b", text)
    if m is None:
        return '<div class="cempty warn">No version · no 4H close judged</div>'
    why = next((w for k, w in REFUSALS if k in text), "not read")
    return f'<div class="cempty warn">Version {m.group(1)} refused · {why} · no 4H close judged</div>'
