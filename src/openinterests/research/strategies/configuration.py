"""CONFIGURATION → ENTRY (timeframe mandate, ratified by Vincent 2026-10-17): a version on its units' closes
(`document.last_closed`) reads its plan in three blocks.

- CONFIGURATION — a STRUCTURE (A–B–C, a short's A′–B′–C′) or a SIGNAL (the criteria of role *Setup* passing at a
  close), on its unit, 1h, 4h or Daily. Its INVALIDATION follows from its definition — a close of its unit beyond C
  (a long under C, a short above C′), or beyond the far side of the signal candle — and any other is written in
  `invalidation`, never implied: `{"close": "above" | "below", "of": "b" | "ema" | "level", …}`.
- ENTRY — at the CONFIRMATION by default; or a TRIGGER: the criteria of role *Entry*, on a unit equal or shorter,
  within a WAIT written in candles of the configuration (`wait`, proposed 10 for a structure, 3 for a signal —
  proposals, never the engine's constants). `max_over` bounds the worst entry above (a short: below) the close.
- PLAN — stop, Target, validity, rule after the fill, each with its unit: the validity in hours or in candles of the
  entry's unit, the exit on the configuration's.

`read` is THE COMPATIBILITY READER (§6): any version's configuration and entry — a version before reads as its
entry of then, a 4h structure or a signal on its candle's unit, at the confirmation, WITHOUT invalidation — never
written back, its fingerprint unchanged. `upgrade` turns a version's rules into this form, for the editor: only a
version written or applied after the mandate carries it. Nothing here reads a file or the network."""
from __future__ import annotations

import copy
from decimal import Decimal, InvalidOperation

from openinterests.research.momentum_breakout import ui

from . import composition as cp
from .levels import NAMES

UNITS = ("1h", "4h", "Daily")                                  # the shortest first
STEP = {"1h": 3_600_000, "4h": 14_400_000, "Daily": 86_400_000}
#: a unit's word on the page and the card
WORDS = ui.UNIT_WORDS
#: a criterion's unit, by its window (or a level's candle)
OF_WINDOW = {"1h": "1h", "1H": "1h", "4h": "4h", "4H": "4h", "1D": "Daily"}
KINDS = ("structure", "signal")
#: A VERSION IN THE NEW FORM (Builder cadrage 42, R1): its proposals and orders end by the contract's ends
CONTRACT = "contract"
#: R1 IN THE CONVERSION'S WORDS (Builder cadrage 42, § 4): what a version saved before gains at its first Save
R1_WORDS = "an order not filled ends on its Setup's or Confirmation's failure, or the Target or the stop first"
ENTRIES = ("confirmation", "trigger")
#: HOW TO ENTER (Mainnet readiness plan, M3): absent, at once — today's entry, unchanged; or a LIMIT that rests, its
#: price known and confirmed at Confirm, by one rule of the plan: at B (a structure), the trigger's level frozen at
#: Confirm (a trigger entry), N % beyond the confirmation close. Its rest is the plan's validity, from the placing.
PRICES = ("at_b", "breakout_level", "under_close")
#: THE PROPOSED WAITS (§3.3): prefilled in the Entry sheet, editable; never read by the engine
PROPOSED_WAIT = {"structure": "10", "signal": "3"}
DEFAULT_MAX_OVER = "0.01"
INVALIDATION_OF = ("b", "ema", "level", "definition")
#: THE CONVENTIONS WITHOUT A FIELD (Builder cadrage 42, § 3; § 7 « invalidation facultative, None par défaut »), for a
#: version in the contract's form: no wait counted in candles (its Watching ends on its Setup's failure, a newer Setup,
#: its invalidation or Dismiss), no time exit (R2), and its definition's invalidation — a close beyond C, or beyond the
#: signal candle — one choice among the others (`{"close", "of": "definition"}`), none by default
NO_WAIT_WORDS = "its wait no longer counted in candles: until its Setup fails, a newer Setup, its invalidation or Dismiss"
NO_TIME_EXIT_WORDS = "its exit after N candles removed: Stop · Target"
#: A NEW STRATEGY'S PLAN: a 4H signal entered at its confirmation — shown, editable, labelled; it decides nothing
DEFAULTS = {"direction": "long", "configuration": {"kind": "signal", "timeframe": "4h"},
            "entry": {"kind": "confirmation", "max_over": DEFAULT_MAX_OVER}, "stop": {"kind": "signal_extreme"},
            #: A NEW STRATEGY IS IN THE CONTRACT'S FORM (Builder cadrage 42): no invalidation until one is chosen (§ 7)
            "ends": CONTRACT,
            "target": {"kind": "r_multiple", "r": "2"}, "validity": {"kind": "candles", "n": "3"}}


#: THE SIMPLE STRATEGY (Trade Ideas mandate §2, §3, ratified by Vincent 2026-11-12): four parts, the same words on the
#: card, the fiche and the Builder — CONTEXT and SETUP, conditions of Data (roles « context » and « precondition »),
#: judged at the trigger's close; the TRIGGER, one close beyond the high or the low of the N candles before (role
#: « setup », the engine's word for the event that confirms a signal); the PLAN — an entry up to `max_over` beyond the
#: trigger's close, the stop beyond the trigger candle, a Target in R, a validity in candles of its unit. Its ideas are
#: judged without a proposal; it has no risk of its own (« Size · Your risk settings ») and no invalidation: an idea
#: ends at its stop, its Target, its validity, its strategy switched off or its trade sent (§4.3)
SIMPLE = "simple"
SIMPLE_UNITS = ("4h", "Daily")
#: its trigger's element by direction: a close above the N-candle high (Breakout), below the N-candle low (Breakdown)
SIMPLE_TRIGGER = {"long": "m.breakout_high", "short": "m.breakdown_low"}


def is_simple(comp) -> bool:
    return isinstance(comp, dict) and comp.get("form") == SIMPLE


def _simple(comp: dict, criteria) -> list:
    """Every way a simple strategy's plan and parts depart from §2 — empty when it conforms."""
    p = "$.result.composition"
    if set(comp) != {"form", "direction", "configuration", "entry", "stop", "target", "validity"}:
        return [f"{p}: a simple strategy's plan is its direction, trigger unit, entry, stop, Target and validity"]
    errors = []
    d, cfg, e = comp["direction"], comp["configuration"], comp["entry"]
    if d not in cp.DIRECTIONS:
        errors.append(f"{p}.direction: long or short")
    if cfg != {"kind": "signal", "timeframe": cfg.get("timeframe")} or cfg.get("timeframe") not in SIMPLE_UNITS:
        errors.append(f"{p}.configuration: a signal on 4h or Daily")
    if set(e) != {"kind", "max_over"} or e["kind"] != "confirmation" or not _num(e["max_over"], Decimal(0), Decimal("0.2")):
        errors.append(f"{p}.entry: up to a share 0–20 % beyond the trigger's close")
    #: THE PLAN OF §6.4, IN THE COMPOSITION'S OWN KINDS (`composition.py`, the validated Builder's): the stop beyond the
    #: trigger candle, beyond the extreme of N candles, beyond a key level, or a share away — or, framing 61 §5.4, a
    #: multiple of the Daily ATR 14 beyond the entry bound; the Target in R or a level
    s, t = comp["stop"], comp["target"]
    from .composition import LEVEL_PERIODS
    from .levels import NAMES as LEVELS
    stops = {"signal_extreme": {"kind"}, "extreme_n": {"kind", "n"}, "level": {"kind", "level", "period"},
             "share": {"kind", "share"}, "atr": {"kind", "mult"}}
    if s.get("kind") not in stops or set(s) != stops[s["kind"]] \
            or (s["kind"] == "extreme_n" and not _num(s["n"], 1, 299, whole=True)) \
            or (s["kind"] == "level" and (s["level"] not in LEVELS or s["period"] not in LEVEL_PERIODS)) \
            or (s["kind"] == "share" and not _num(s["share"], Decimal("0.0001"), Decimal("0.99"))) \
            or (s["kind"] == "atr" and not _num(s["mult"], Decimal("0.5"), Decimal(5))):
        errors.append(f"{p}.stop: beyond the trigger candle, the extreme of N candles, a key level, a share away, or "
                      "0.5 to 5 × ATR 14 · 1D")
    if t.get("kind") == "r_multiple" and set(t) == {"kind", "r"}:
        if not _num(t["r"], Decimal("0.1"), Decimal(20)):
            errors.append(f"{p}.target: a multiple of R, 0.1 to 20")
    elif t.get("kind") != "level" or set(t) != {"kind", "level", "period"} or t["level"] not in LEVELS \
            or t["period"] not in LEVEL_PERIODS:
        errors.append(f"{p}.target: a multiple of R or a key level")
    v = comp["validity"]
    if set(v) != {"kind", "n"} or v["kind"] != "candles" or not _num(v["n"], 1, 500, whole=True):
        errors.append(f"{p}.validity: a whole number of candles of the trigger's unit, 1 to 500")
    on = [c for c in criteria if isinstance(c, dict) and c.get("enabled") is not False]
    triggers = [c for c in on if c.get("role") == "setup"]
    if errors:
        return errors
    if len(triggers) != 1 or triggers[0].get("element") != SIMPLE_TRIGGER[d] \
            or unit(triggers[0]) != cfg["timeframe"]:
        word = "high" if d == "long" else "low"
        errors.append(f"{p}: one trigger, a close {'above' if d == 'long' else 'below'} the N-candle {word} on "
                      f"{WORDS[cfg['timeframe']]}")
    if any(c.get("role") not in ("context", "precondition", "setup") for c in on):
        errors.append(f"{p}: Context, Setup and one Trigger — no other part")
    return errors


def unit(c: dict) -> "str | None":
    """The unit whose closes judge the criterion `c`, or None (a window that is no candle: 24h, 7d, now…). The
    engine's elements by their group: Daily, 4h, the key level's 4H close, a divergence's timeframe."""
    e, p = c.get("element") or "", c.get("params") or {}
    if e.startswith("daily."):
        return "Daily"
    if e.startswith("4h.") or e == "level.key":
        return "4h"
    if e == "divergence":
        return {"1h": "1h", "4h": "4h", "Daily": "Daily"}.get(p.get("timeframe"))
    return OF_WINDOW.get(p.get("candle") if e == "level.condition" else p.get("window"))


def is_v2(comp: "dict | None") -> bool:
    return isinstance(comp, dict) and "configuration" in comp


def _num(x, lo, hi, *, whole=False) -> bool:
    try:
        v = Decimal(x)
    except (InvalidOperation, TypeError, ValueError):
        return False
    return lo <= v <= hi and (not whole or v == v.to_integral_value())


def _active(criteria, role) -> list:
    return [c for c in criteria if isinstance(c, dict) and c.get("enabled") is not False and c.get("role") == role]


def _invalidation(x, kind: str) -> "str | None":
    if not isinstance(x, dict) or not all(isinstance(v, str) for v in x.values()) or x.get("close") not in ("above", "below"):
        return "a close above or below a reference"
    shape = {"b": {"close", "of"}, "ema": {"close", "of", "n"}, "level": {"close", "of", "level", "period"},
             "definition": {"close", "of"}}.get(x.get("of"))
    if shape is None or set(x) != shape:
        return f"a close beyond {', '.join(INVALIDATION_OF)} with its parameter"
    if x["of"] == "b" and kind != "structure":
        return "« B » needs a structure configuration"
    if x["of"] == "ema" and not _num(x["n"], 2, 300, whole=True):
        return "the EMA's length, a whole number from 2 to 300"
    if x["of"] == "level" and (x["level"] not in NAMES or x["period"] not in cp.LEVEL_PERIODS):
        return "a level of the matrix"
    return None


def _order(o, entry_kind, configuration_kind) -> "str | None":
    """HOW TO ENTER, a limit's rule (`PRICES`), or why not: « at B » needs a structure, the trigger's level a trigger
    entry, « N % beyond the close » a share 0–20 %. At once is the attribute's absence — never written."""
    if not isinstance(o, dict) or o.get("kind") != "limit":
        return "a limit — at once is the order's absence"
    price = o.get("price")
    if price not in PRICES or set(o) != ({"kind", "price", "pct"} if price == "under_close" else {"kind", "price"}):
        return f"a limit at B, at the trigger's level, or N % beyond the close ({', '.join(PRICES)})"
    if price == "at_b" and configuration_kind != "structure":
        return "« at B » needs a structure configuration"
    if price == "breakout_level" and entry_kind != "trigger":
        return "the trigger's level needs the trigger entry"
    if price == "under_close" and not _num(o.get("pct"), Decimal(0), Decimal("0.2")):
        return "N % beyond the close: a share 0–20 %"
    return None


def check(comp, criteria=()) -> list:
    """Every way the composition `comp` of a version on its units' closes departs from the model; empty when it
    conforms. `criteria` are the version's, their roles *Setup* and *Entry* read here."""
    p = "$.result.composition"
    if is_simple(comp):
        return _simple(comp, criteria)
    if not isinstance(comp, dict) or set(comp) - {"after_fill", "ends"} != {"direction", "configuration", "entry", "stop",
                                                                              "target", "validity"}:
        return [f"{p}: direction, configuration, entry, stop, target and validity"]
    cfg, e = comp["configuration"], comp["entry"]
    if not isinstance(cfg, dict) or not isinstance(e, dict):
        return [f"{p}: the configuration and the entry are objects"]
    errors = []
    #: THE CONTRACT'S ENDS (Builder cadrage 42, § 2, R1 ratified 2026-11-01): « contract », a version in the new form —
    #: its proposals and its orders not filled end on its Setup's or Confirmation's failure, the Target or the stop
    #: first; absent, a version saved before keeps its ends (§ 4)
    if "ends" in comp and comp["ends"] != CONTRACT:
        errors.append(f"{p}.ends: « {CONTRACT} » or absent")
    if comp["direction"] not in cp.DIRECTIONS:
        errors.append(f"{p}.direction: long or short")
    if set(cfg) - {"invalidation"} != {"kind", "timeframe"} or cfg["kind"] not in KINDS or cfg["timeframe"] not in UNITS:
        return errors + [f"{p}.configuration: a structure or a signal on 1h, 4h or Daily"]
    kind, tf = cfg["kind"], cfg["timeframe"]
    inv = cfg.get("invalidation", [])
    if not isinstance(inv, list):
        errors.append(f"{p}.configuration.invalidation: a list")
    else:
        errors += [f"{p}.configuration.invalidation[{i}]: {why}" for i, x in enumerate(inv)
                   if (why := _invalidation(x, kind)) is not None]
    setups = _active(criteria, "setup")
    if any(unit(c) != tf for c in setups):
        errors.append(f"{p}.configuration: every Setup criterion on the configuration's unit, {WORDS[tf]}")
    entries = _active(criteria, "entry")
    #: B OF THE CONFIRMED STRUCTURE (M3, revision 4): known at the Entry of a structure alone
    bs = [c for c in criteria if c.get("enabled") is not False and c.get("element") == "level.condition"
          and (c.get("params") or {}).get("kind") == "b"]
    if any(c.get("role") != "entry" for c in bs):
        errors.append(f"{p}: a close beyond B is an Entry criterion")
    if bs and kind != "structure":
        errors.append(f"{p}: a close beyond B needs a structure's configuration")
    if "order" in e:
        errors += [f"{p}.entry.order: {why}" for why in [_order(e["order"], e.get("kind"), kind)] if why]
        e = {k: v for k, v in e.items() if k != "order"}
    if e.get("kind") == "confirmation":
        if set(e) != {"kind", "max_over"} or not _num(e["max_over"], Decimal(0), Decimal("0.2")):
            errors.append(f"{p}.entry: at the confirmation, a share 0–20 %")
        if entries:
            errors.append(f"{p}.entry: an Entry criterion needs the trigger entry")
    elif e.get("kind") == "trigger":
        if (set(e) | ({"wait"} if comp.get("ends") == CONTRACT else set())) != {"kind", "timeframe", "wait", "max_over"} \
                or e["timeframe"] not in UNITS \
                or not _num(e["max_over"], Decimal(0), Decimal("0.2")):
            errors.append(f"{p}.entry: a trigger on 1h, 4h or Daily and a share 0–20 %")
        elif STEP[e["timeframe"]] > STEP[tf]:
            errors.append(f"{p}.entry: the entry's unit equal to or shorter than the configuration's, {WORDS[tf]}")
        elif any(unit(c) != e["timeframe"] for c in entries):
            errors.append(f"{p}.entry: every Entry criterion on the entry's unit, {WORDS[e['timeframe']]}")
        if comp.get("ends") == CONTRACT and "wait" not in e:
            pass                                        # no wait counted (§ 3): its events end its Watching
        elif not _num(e.get("wait"), 1, 500, whole=True):
            errors.append(f"{p}.entry.wait: a whole number of {WORDS[tf]} candles, 1 to 500 — written, never implied")
    else:
        errors.append(f"{p}.entry.kind: {' or '.join(ENTRIES)}")
    s, t, v = comp["stop"], comp["target"], comp["validity"]
    if not all(isinstance(m, dict) for m in (s, t, v)):
        return errors + [f"{p}: each module an object of strings"]
    if s.get("kind") == "c" and kind != "structure":
        errors.append(f"{p}.stop: « beyond C » needs a structure configuration")
    elif s.get("kind") == "signal_extreme" and kind != "signal":
        errors.append(f"{p}.stop: « beyond the signal candle » needs a signal configuration")
    #: THE STOP, THE TARGET AND THE VALIDITY of the composer's options, read through the shape it knows; candles of
    #: validity are the entry's, whatever the configuration
    candles = v.get("kind") == "candles"
    view = legacy_view(dict(comp, validity={"kind": "hours", "hours": "1"}) if candles else comp)
    errors += [x for x in cp.check(view, has_structure=True, has_short_structure=True)
               if not x.startswith((f"{p}.entry", f"{p}.stop: « beyond"))]
    if candles and (set(v) != {"kind", "n"} or not _num(v["n"], 1, 500, whole=True)):
        errors.append(f"{p}.validity: a whole number of candles of the entry's unit, 1 to 500")
    if "after_fill" in comp:
        from . import after_fill
        errors += after_fill.check(comp["after_fill"], comp, criteria)
        #: NO EXIT AFTER N CANDLES IN THE CONTRACT'S FORM (R2, ratified 2026-11-01): no duration of reference
        if comp.get("ends") == CONTRACT and comp["after_fill"].get("kind") == "time_exit":
            errors.append(f"{p}.after_fill: no exit after N candles in the contract's form (R2)")
    return errors


def incomplete(doc: dict) -> "str | None":
    """What a version on its units' closes still lacks to be judged — its configuration's Setup criteria, a trigger's
    Entry criterion — or None. A draft may lack them; an activation may not (`store.cadence`)."""
    comp = (doc.get("result") or {}).get("composition")
    if not is_v2(comp):
        return None
    crit = doc["selection"]["criteria"]
    setups, kind = _active(crit, "setup"), comp["configuration"]["kind"]
    if kind == "structure":
        want = "m.structure_abc" if comp["direction"] == "long" else "m.structure_abc_short"
        if not any(c["element"] == want for c in setups):
            return (f"a structure needs the {'A–B–C' if want == 'm.structure_abc' else 'A′–B′–C′'} criterion as Setup "
                    f"on {WORDS[comp['configuration']['timeframe']]}")
    elif not setups:
        return "a signal needs at least one Setup criterion"
    if comp["entry"]["kind"] == "trigger" and not _active(crit, "entry"):
        return "a trigger needs at least one Entry criterion"
    return None


def legacy_view(comp: dict) -> dict:
    """The composition as the composer's options read it, without its rule after the fill: its configuration as the
    entry of then (a structure, or the signal candle on its unit), the stop, the Target and the validity as they are."""
    cfg, e = comp["configuration"], comp["entry"]
    entry = {"kind": "structure"} if cfg["kind"] == "structure" else {
        "kind": "signal_candle", "timeframe": cfg["timeframe"], "max_over": e.get("max_over", DEFAULT_MAX_OVER)}
    return {"direction": comp["direction"], "entry": entry, "stop": comp["stop"], "target": comp["target"],
            "validity": comp["validity"]}


def read(doc: dict) -> "dict | None":
    """THE COMPATIBILITY READER: `{"configuration", "entry", "invalidates"}` of any version, or None (a watch, an
    alert, the kept Daily breakout). A version before reads as its entry of then, at the confirmation, and
    `invalidates` False: it has no invalidation, by definition or written (§6)."""
    comp = cp.read(doc)
    if comp is None:
        return None
    if is_v2(comp):
        cfg = dict(comp["configuration"], invalidation=list(comp["configuration"].get("invalidation", [])))
        e = comp["entry"]
        entry = dict(e) if e["kind"] == "trigger" else dict(e, timeframe=cfg["timeframe"])
        #: AN INVALIDATION ONLY WHEN ONE IS CHOSEN, in the contract's form (§ 7); a version before keeps its definition's
        return {"configuration": cfg, "entry": entry,
                "invalidates": not is_simple(comp) and (comp.get("ends") != CONTRACT or bool(cfg["invalidation"]))}
    e = comp["entry"]
    if e["kind"] == "structure":
        cfg = {"kind": "structure", "timeframe": "4h", "invalidation": []}
        entry = {"kind": "confirmation", "timeframe": "4h"}
    else:
        cfg = {"kind": "signal", "timeframe": e["timeframe"], "invalidation": []}
        entry = {"kind": "confirmation", "timeframe": e["timeframe"], "max_over": e["max_over"]}
    return {"configuration": cfg, "entry": entry, "invalidates": False}


def upgrade_effects(rules: dict) -> list:
    """WHAT THE CONVERSION OF A VERSION BEFORE CHANGES IN ITS BEHAVIOUR (Playbook v15 review, 2026-10-27: never
    silent) — in the page's words, empty for a version already on its units' closes. `upgrade` rewrites its clock, its
    plan and its roles; these are the consequences a trader would see: when it is judged, what invalidates it, whether
    its plans can be sent, how its A–B–C and its criteria are read."""
    from . import roles
    from .document import last_closed
    res = rules.get("result") or {}
    #: THE CONTRACT'S ENDS ADOPTED AT SAVE (Builder cadrage 42, § 4; R1 ratified 2026-11-01): a plan saved before them
    #: gains them — said before Save, as every conversion
    comp0 = res.get("composition") or {}
    ends = ([R1_WORDS] if res.get("kind") in ("plan:composed", "plan:4h-structure-long")
            and comp0.get("ends") != CONTRACT else [])
    if ends and (comp0.get("entry") or {}).get("wait"):
        ends.append(NO_WAIT_WORDS)
    if ends and (comp0.get("after_fill") or {}).get("kind") == "time_exit":
        ends.append(NO_TIME_EXIT_WORDS)
    if last_closed(rules):
        return ends
    seen = read({"result": rules["result"], "risk": rules["risk"]}) if rules.get("result") else None
    out = []
    if seen is not None:
        g = seen["configuration"]
        unit = WORDS[g["timeframe"]]
        if g["timeframe"] != "4h":
            out.append(f"judged at each {unit} close, no longer at each 4H close")
        long_ = (cp.read({"result": rules["result"], "risk": rules["risk"]}) or {}).get("direction", "long") == "long"
        beyond = ("C" if long_ else "C′") if g["kind"] == "structure" else "the signal candle"
        out.append(f"invalidated by a {unit} close {'under' if long_ else 'above'} {beyond}")
    crit = rules["selection"]["criteria"]
    if any(c.get("element") == "4h.structure_abc" for c in crit):
        out.append("its A–B–C read on 4H by the Builder's rule")
    if any(c.get("element") in roles.ELEMENTS and not c.get("role") for c in crit):
        out.append("its events judged at the setup's close, its conditions at their last close")
    return out + ends


def _contract_form(comp: dict) -> None:
    """A composition put in the contract's form, in place: its ends; no wait counted; no time exit (R2); a version
    converted keeps its definition's invalidation as a choice, written — a new one has none (§ 7)."""
    if comp.get("ends") != CONTRACT:
        _convert(comp)
    comp["entry"].pop("wait", None)
    #: ITS SENSE FOLLOWS THE DIRECTION (§ 7): a Long's definition is a close below, a Short's above
    for x in comp["configuration"].get("invalidation", []):
        if x.get("of") == "definition":
            x["close"] = "below" if comp.get("direction", "long") == "long" else "above"


def _convert(comp: dict) -> None:
    """A version saved before, converted: its ends; no time exit (R2); its definition's invalidation kept, written."""
    comp["ends"] = CONTRACT
    comp["entry"].pop("wait", None)
    if (comp.get("after_fill") or {}).get("kind") == "time_exit":
        comp["after_fill"] = {"kind": "hold"}
    cfg = comp["configuration"]
    inv = list(cfg.get("invalidation", []))
    if not any(x.get("of") == "definition" for x in inv):
        cfg["invalidation"] = [{"close": "below" if comp.get("direction", "long") == "long" else "above",
                                "of": "definition"}] + inv


def keep_definition(rules: dict) -> None:
    """A version converted keeps its definition's invalidation, in place (`_convert`), even after an operation that
    rewrote its configuration from the version before's view."""
    comp = (rules.get("result") or {}).get("composition")
    if not is_v2(comp):
        return
    inv = list(comp["configuration"].get("invalidation", []))
    if not any(x.get("of") == "definition" for x in inv):
        comp["configuration"]["invalidation"] = [{"close": "below" if comp.get("direction", "long") == "long" else "above",
                                                  "of": "definition"}] + inv


def upgrade(rules: dict) -> dict:
    """A version's rules in this form, for a version written after the mandate: the clock of its units' closes; a
    plan composed of its configuration — its entry of then — entered at the confirmation, its other modules kept;
    the roles *Trigger* read as *Setup*. A watch keeps no plan. Already in this form: returned as it is."""
    from . import roles
    from .document import LAST_CLOSED
    out = copy.deepcopy(rules)
    out["clock"] = LAST_CLOSED
    crit = out["selection"]["criteria"]
    for c in crit:
        if c.get("role") == roles.TRIGGER:
            c["role"] = roles.SETUP
    roles.fill(crit, v2=True)
    res = out["result"]
    if res["kind"] == "plan:composed" and is_v2(res.get("composition")):
        #: EVERY VERSION SAVED FROM NOW ON IS IN THE NEW FORM (Builder cadrage 42, § 4; R1): its contract's ends — and its
        #: conventions without a field (§ 3), a version converted keeping its definition's invalidation, said
        _contract_form(res["composition"])
    if res["kind"] not in ("plan:composed", "plan:4h-structure-long") or is_v2(res.get("composition")):
        return out
    doc = {"result": res, "risk": out["risk"]}
    comp, seen = cp.read(doc), read(doc)
    cfg = {"kind": seen["configuration"]["kind"], "timeframe": seen["configuration"]["timeframe"]}
    new = dict(comp, configuration=cfg, entry={"kind": "confirmation", "max_over": comp["entry"].get("max_over", DEFAULT_MAX_OVER)})
    _contract_form(new)
    #: THE STRUCTURE CRITERION ON ITS UNIT: the engine's 4h one read as the Builder's
    for i, c in enumerate(crit):
        if c.get("element") == "4h.structure_abc":
            crit[i] = dict({"element": "m.structure_abc", "params": {"window": "4h"}, "comparison": "confirmed",
                            "values": []}, **{k: c[k] for k in ("enabled", "role") if k in c})
    out["result"] = {"kind": "plan:composed", "template": {}, "composition": new}
    return out


def span(n, tf: str) -> str:
    """A number of candles of `tf` as a duration: « 10 days », « 6 h »."""
    ms = int(n) * STEP[tf]
    return f"{ms // STEP['Daily']} day{'s' if ms // STEP['Daily'] != 1 else ''}" if ms % STEP["Daily"] == 0 else f"{ms // 3_600_000} h"
