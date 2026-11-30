"""THE INDEPENDENT ORACLE'S HAND CASES FOR THE HYPOTHESES ENGINE (`tests/fixtures/hypotheses/`, branch
`test/hypotheses-hand-cases` @ 79e138de; written from the specification only, never from the engine), run against
`ideas/hypotheses.py`.

This file maps each case to the engine and asserts only the keys the oracle wrote; a case is never edited. Where the
oracle left two readings, the one decided in `openinterests-reviews/81-trading-intelligence/DECISIONS-2026-11-30.md`
(« Précisions de lecture du constructeur ») is asserted (`DECIDED`). Keys that are words for a human reader — a source,
a note, a date in UTC letters — are not asserted (`WORDS`). A case the engine answers otherwise, with its line, is in
`DISAGREES`: it runs, and its difference is pinned, so that a change of either side shows.
"""
from __future__ import annotations

import json
from decimal import Decimal as D
from pathlib import Path

import pytest

from openinterests.ideas import hypotheses as hx, measures, system_rules
from openinterests.ideas.strategies import sweep
from openinterests.market import readings

FIXTURES = Path(__file__).parent / "fixtures" / "hypotheses"
RULES = system_rules.load("break-bounce", 1)
P = hx.parameters(RULES)
H, H4, DAY = hx.H, hx.H4, hx.DAY
TREND = {"Uptrend": "up", "Downtrend": "down", "No confirmed trend": "none", None: None}
SCENARIO = {hx.BREAK: "Break", hx.BOUNCE: "Bounce"}
VERDICT = {hx.NOT_READ: "not read"}
END_WORDS = {hx.INVALIDATED: "invalidated", hx.TREND_TURNED: "stale: trend reversed",
             hx.OUT_OF_WINDOW: "stale: level left the window", hx.MARKET_TAKEN: "plan refused: market taken",
             "plan refused: " + hx.STOP_TOO_FAR: "plan refused: stop too far",
             "plan refused: " + hx.TARGET_IN_ZONE: "plan refused: target too close",
             "plan refused: " + hx.RR_BELOW: "plan refused: target too close",
             "plan refused: " + hx.NO_TARGET: "plan refused: no target"}
#: THE READINGS DECIDED AFTER THE ORACLE (DECISIONS-2026-11-30.md, « Précisions de lecture du constructeur »): the key
#: asserted where a case gave both
DECIDED = {"LV-07": ("reading_b_every_member_within_half_atr_of_the_extreme", "levels_highs"),   # Q-GROUP, anchored
           "HY-15": ("reading_a_contact_after_the_birth", None),                               # Q-BOUNCE-CONTACT
           "PL-05": ("reading_mirrored_ladder", None),                                         # Q-LADDER-ABOVE
           "SR-04": ("reading_a_ready_first_inside_the_market_too", "in_view"),                # Q-READY-IN-VIEW
           "SR-02": ("C-bounce-short-110", "in_view"),                                         # Q-TIE: the Bounce
           "EX-12": ("late", "end_reason")}                                                    # Q-LATE-TARGET
#: THE RATIOS THE ORACLE ROUNDS (its decimals): every price is compared exactly, as the price grid writes it
ROUNDED = ("net_rr", "stop_distance", "distance")
#: WORDS FOR A HUMAN READER, never asserted
WORDS = ("_utc", "note", "stop_from", "target_source", "worst_entry_bound", "trap", "never_used", "hypotheses_note",
         "open_question", "reading_", "_candidates", "see")
#: WHERE THE ENGINE ANSWERS OTHERWISE, with the line that decides for it (reported, never fitted)
#: O65, DECIDED BY VINCENT (DECISIONS-2026-11-30.md, « Décisions de Vincent (2026-11-30, nuit) »): the oracle's
#: reading — a Bounce's contact band at the 4h ATR of the judged close, « not read » when it is not; the invalidation
#: frozen at birth (O56). No difference is pinned any more: every one of the oracle's 135 queries is asserted
DISAGREES = {}
#: WHERE A RULE VINCENT DECIDED AFTER THE ORACLE SUPERSEDES ITS EXPECTATION, with his words; the case file is never
#: edited, the superseded key is asserted at the decided value, written out here in full:
#: O67 (DECISIONS-2026-11-30.md, « Objections O67 à O72 »: « exclue cet élément du calcul du rang, y compris du
#: départage par nombre d'éléments non lus, pour tous les marchés en V1 ») — the relative strength, not read for every
#: market with a reference, no longer ranks ECHO after BTC, nor HOTEL and INDIA after GOLF: at their equal counts, the
#: distance decides (ECHO 0.4 before BTC 0.6; HOTEL and INDIA 0.3 before GOLF 0.9, then by name)
SUPERSEDED = {("SR-03", 0, "order"): ["MIKE", "NOVEMBER", "LIMA", "FOXTROT", "ECHO", "BTC", "HOTEL", "INDIA", "GOLF",
                                      "JULIET", "KILO"]}


def _doc(name):
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def _candles(rows):
    return [{"t": int(x["t"]), **{k: D(x[k]) for k in "ohlcv"}} for x in rows or []]


def _at(value, instant):
    """An input fixed, or `{before, changes: [[from instant, value]]}`."""
    if isinstance(value, dict) and "before" in value:
        out = value["before"]
        for t, v in value["changes"]:
            if instant >= t:
                out = v
        return out
    return value


class Run:
    """The engine run over a case's closes up to an instant: its lines, the last close's result."""

    def __init__(self, doc, case, instant):
        s = doc["series"][case["candles"]["series"]]
        self.k4, self.k1, self.kd = (_candles(s.get(u)) for u in ("candles_4h", "candles_1h", "candles_1d"))
        self.inp, self.coin, self.instant = case["inputs"], case["inputs"]["market"], instant
        self.costs = {"fee_rate": self.inp.get("taker_fee", "0.00045"), "entry_slip": "0", "stop_slip": "0"}
        self.lines, self.last = [], None
        closes = [k["t"] + H4 for k in self.k4 if k["t"] + H4 <= instant]
        for close in closes[P["window_candles"] - 1:]:
            r = hx.judge(self.coin, rules=RULES, close_ms=close, at_ms=close, four_hours=self.k4, daily=self.kd,
                         hourly=[x for x in self.k1 if x["t"] + H <= close], context=self.context(close),
                         costs=self.costs, funding={}, step_of=lambda _p: D(self.inp["price_step"]), lines=self.lines)
            self.lines += r["lines"]
            self.last, self.close = r, close

    def context(self, close):
        return {"trend_4h": TREND[_at(self.inp.get("trend_4h"), close)], "trend_1d": None, "reference": None,
                "universe": "Crypto",
                "atr_1d": _at(self.inp.get("atr_1d"), close), "atr_4h": _at(self.inp.get("atr_4h"), close)}

    def hours(self):
        return [x for x in self.k1 if x["t"] + H <= self.instant]

    def fours(self):
        return [x for x in self.k4 if x["t"] + H4 <= self.instant]

    def folded(self):
        return hx.fold(self.lines, self.coin)


# -- comparing ------------------------------------------------------------------------------------------------------

def _same(expected, got, where=""):
    """The differences on the keys the oracle wrote; a decimal compared at the places it wrote; a reason by its words
    before the oracle's design index in brackets (« (r13 missing) »: the engine names no design index)."""
    if where.endswith(".reason") and isinstance(expected, str) and isinstance(got, str):
        return [] if expected.split(" (")[0] == got else [f"{where}: expected {expected!r}, got {got!r}"]
    if isinstance(expected, dict):
        if not isinstance(got, dict):
            return [f"{where}: expected {expected!r}, got {got!r}"]
        return [d for k, v in expected.items() if not any(w in k for w in WORDS)
                for d in _same(v, got.get(k, "<absent>"), f"{where}.{k}")]
    if isinstance(expected, list):
        if not isinstance(got, list) or len(got) != len(expected):
            return [f"{where}: expected {expected!r}, got {got!r}"]
        return [d for i, (e, g) in enumerate(zip(expected, got)) for d in _same(e, g, f"{where}[{i}]")]
    if isinstance(expected, str) and isinstance(got, (str, int, D)) and not isinstance(got, bool):
        try:
            e, g = D(expected), D(str(got))
        except ArithmeticError:
            return [] if expected == got else [f"{where}: expected {expected!r}, got {got!r}"]
        if g == e:
            return []
        if any(r in where.rsplit(".", 1)[-1] for r in ROUNDED) or "distances" in where:
            places = max(0, -e.as_tuple().exponent)
            if g.quantize(D(1).scaleb(-places)) == e:
                return []
        return [f"{where}: expected {expected}, got {got}"]
    return [] if expected == got else [f"{where}: expected {expected!r}, got {got!r}"]


# -- levels and roles ------------------------------------------------------------------------------------------------

def _levels(doc, case, instant):
    run = Run(doc, case, instant)
    s = hx.SIDES.get(case["side"], 1)
    window = [k for k in run.k4 if k["t"] + H4 <= instant][-P["window_candles"]:]
    atr = _at(case["inputs"].get("atr_1d"), window[-1]["t"] + H4)
    out = {"hypotheses": _hypotheses(run)["hypotheses"]}
    try:
        measures.require_closed(window, H4, window[-1]["t"] + H4)
    except measures.Gap:
        return dict(out, levels="not read", reason="4h series not contiguous", hypotheses="not read")
    if atr is None:
        return dict(out, levels="not read", reason="daily ATR 14 not read", hypotheses="not read")
    close = window[-1]["c"]
    lv = hx.levels(window, D(atr), P)
    rows = [{"kind": "highs" if x["kind"] == hx.HIGH else "lows", "price": x["price"], "contacts_t": x["contacts"],
             "crossed_by_candle_t": x["crossed_ms"], "crossed_at": None if x["crossed_ms"] is None
             else x["crossed_ms"] + H4, "role": hx.role(x, close, s)} for x in lv]
    out["levels"] = rows
    out["levels_highs"] = [r for r in rows if r["kind"] == "highs"]
    out["levels_lows"] = [r for r in rows if r["kind"] == "lows"]
    for side in ("low", "high"):
        fine = sweep.pivots(window, P["fine_pivot"], side)
        out[f"last_confirmed_fine_{side}"] = None if not fine else {"candle_t": window[fine[-1][0]]["t"],
                                                                     "price": fine[-1][1]}
    ahead = sorted((r["price"] for r in rows if r["role"] == hx.RESISTANCE), key=lambda p: p)
    behind = sorted((r["price"] for r in rows if r["role"] == hx.SUPPORT), key=lambda p: -p)
    out["nearest_resistance_above"] = ahead[0] if ahead else None
    out["nearest_support_below"] = behind[0] if behind else None
    out["market_reading"] = "No trade" if not out["hypotheses"] else None
    return out


def _sorted_levels(rows):
    return sorted(rows, key=lambda r: (r["kind"], D(str(r["price"]))))


# -- the hypotheses' lives ------------------------------------------------------------------------------------------

def _hypothesis(run, ident, x):
    b = x["born"]
    s = hx.SIDES[b["side"]]
    out = {"identity": {"market": run.coin, "side": b["side"], "scenario": SCENARIO[b["scenario"]],
                        "first_contact_t": b["first_contact_ms"]},
           "state": hx.ENDED if x["ended"] else hx.READY if x["ready"] else hx.WATCHING,
           "born_at": b["born_ms"], "level": b["level"], "level_contacts_t": b["contacts"],
           "invalidation": {"price": b["invalidation"],
                            "rule": "a 4h close strictly " + ("below" if s > 0 else "above")},
           "configuration": b["configuration"], "configuration_now": b["configuration"]}
    if x["ready"]:
        pl = x["ready"]["plan"]
        out["ready_at"] = x["ready"]["close_ms"]
        out["plan"] = {"entry_zone": [pl["close"], pl["worst"]], "stop": pl["stop"], "target": pl["target"],
                       "net_rr": pl["net_rr"]}
    if x["ended"]:
        e = x["ended"]
        out["ended_at"] = int(e.get("ended_ms") or e["close_ms"])
        out["end_reason"] = END_WORDS.get(e["reason"], e["reason"])
    return out


def _hypotheses(run):
    if run.last is None or (run.last["why"] and not run.lines):
        return {"hypotheses": "not read", "reason": None if run.last is None else run.last["why"]}
    got = [_hypothesis(run, i, x) for i, x in run.folded().items() if x["born"]]
    if not got and run.last.get("not_read"):
        return {"hypotheses": "not read", "reason": run.last["not_read"]}
    return {"hypotheses": got, "market_reading": None if any(h["state"] != hx.ENDED for h in got) else "No trade"}


def _key(h):
    i = h["identity"]
    return (i["side"], i["scenario"], i["first_contact_t"])


def _lifecycle(doc, case, instant):
    run = Run(doc, case, instant)
    out = _hypotheses(run)
    if run.last is not None and run.last["why"] and not run.lines:
        out["reason"] = run.last["why"]
    if isinstance(out["hypotheses"], list):
        window = [k for k in run.k4 if k["t"] + H4 <= instant][-P["window_candles"]:]
        atr = D(_at(case["inputs"]["atr_1d"], instant))
        lv = hx.levels(window, atr, P)
        for h in out["hypotheses"]:                       # the level re-read today, where it moved since the birth
            now = [x for x in lv if set(x["contacts"]) & set(h["level_contacts_t"])]
            if now and (now[0]["contacts"] != h["level_contacts_t"] or D(now[0]["price"]) != D(h["level"])):
                out["rederived_level"] = {"price": now[0]["price"], "contacts_t": now[0]["contacts"]}
        out["bounce_born"] = any(h["identity"]["scenario"] == "Bounce" and h["born_at"] > instant - H4
                                 for h in out["hypotheses"])
    #: A BOUNCE'S CONTACT, THE MARGIN ITS CONTACT RULE CHECKS (« sans clôture au-delà de cette marge ») AND ITS
    #: CONFIRMATION, as the engine reads them at the judged close (O65): the contact band its living Bounce carries at
    #: that close, « not read » when the 4h ATR is not — computed from the engine
    bounces = [h for h in ((run.last or {}).get("living") or []) if h["scenario"] == hx.BOUNCE]
    if bounces:
        word = "not read" if any(h.get("contact_band") is None for h in bounces) else "read"
        out.update(contact=word, invalidation_check=word, confirmation=word)
    return out


def _match_hypotheses(expected, got):
    if not isinstance(expected, list) or not isinstance(got, list):
        return _same(expected, got, ".hypotheses")
    by = {_key(h): h for h in got}
    diffs = [] if len(expected) == len(got) else [f".hypotheses: {len(expected)} expected, {len(got)} got: "
                                                  f"{sorted(by)}"]
    for e in expected:
        diffs += _same(e, by.get(_key(e), "<absent>"), f".hypotheses[{_key(e)}]")
    return diffs


# -- the plan and the Ready's life -----------------------------------------------------------------------------------

def _plan_words(pl):
    s = 1 if D(pl["stop"]) < D(pl["close"]) else -1
    return {"entry_zone": [pl["close"], pl.get("worst")], "worst_entry": pl.get("worst"), "stop": pl["stop"],
            "R": abs(D(pl["close"]) - D(pl["stop"])), "target": pl.get("target"), "net_rr": pl.get("net_rr"),
            "valid_until": int(pl["valid_until_ms"]), "side": s,
            "stop_distance": abs(D(pl["close"]) - D(pl["stop"])) / D(pl["close"])}


def _plan_and_life(doc, case, instant):
    run = Run(doc, case, instant)
    folded = run.folded()
    confirmed = [(i, x) for i, x in folded.items()
                 if x["ready"] or (x["ended"] and x["ended"].get("plan") is not None)]
    out = {}
    if confirmed:
        ident, x = confirmed[0]
        if x["ready"]:
            out.update(decision="ready", plan=_plan_words(x["ready"]["plan"]))
        else:
            out.update(decision="refused", plan=_plan_words(x["ended"]["plan"]),
                       refusal=END_WORDS.get(x["ended"]["reason"], x["ended"]["reason"]))
        if x["ready"]:
            hours = run.hours()
            #: the state at a close reads the last closed 1h candle (constructor's reading Q-CURRENT-PRICE); at the
            #: confirmation's own close, the event's close
            price = hours[-1]["c"] if hours else D(x["ready"]["plan"]["close"])
            chk = hx.send_check(run.lines, run.coin, ident, price, hourly=hours, four_hours=run.fours(),
                                now_ms=instant)
            idea = ("ended" if chk["ended"] else "executable" if chk["allowed"] else "alive_out_of_zone")
            out.update(idea=idea, price_now=price, copy_trade=chk["allowed"],
                       shown={"executable": "In zone", "alive_out_of_zone": "Out of zone"}.get(idea),
                       pre_send_check="allows" if chk["allowed"] else "refuses")
            if chk["ended"]:
                out.update(end_reason=chk["ended"], ended_at=chk["ended_at"])
            pos = hx.position_at(run.lines, run.coin, ident, hourly=hours, four_hours=run.fours(), costs=run.costs,
                                 now_ms=instant)
            out["position"] = pos["status"]
            if pos["status"] == "exited":
                out["position_exit_at"] = pos["exit_at"]
            out["market_taken"] = hx.taken_at(run.lines, run.coin, hourly=hours, four_hours=run.fours(), costs=run.costs,
                                              now_ms=instant) is not None
            out["ideas_ready"] = [i for i, y in folded.items()
                                  if y["ready"] and hx.idea_end_at(y, hourly=hours, four_hours=run.fours(),
                                                                   now_ms=instant)["why"] is None]
        for i, y in folded.items():
            if y["born"] and i != ident:
                key = f"{y['born']['scenario']}_{format(D(y['born']['level']).normalize(), 'f')}".lower()
                e = y["ended"]
                if e is not None and e.get("plan") is not None:
                    out[key] = {"confirmed": True, "decision": "refused",
                                "refusal": END_WORDS.get(e["reason"], e["reason"]),
                                "plan_if_free": {k: v for k, v in _plan_words(e["plan"]).items()
                                                 if k in ("entry_zone", "stop", "target", "net_rr")}}
    return out


def _life_compare(expected, got):
    diffs = []
    for k, v in expected.items():
        if any(w in k for w in WORDS) or k in ("net_rr_num", "net_rr_den"):
            continue
        if k == "position":
            word = v.split()[0]
            if word != got.get("position"):
                diffs.append(f".position: expected {v!r}, got {got.get('position')!r}")
            continue
        if k == "plan" or k == "plan_if_free":
            diffs += _same({kk: vv for kk, vv in v.items() if kk not in ("net_rr_num", "net_rr_den")},
                           got.get(k, "<absent>"), f".{k}")
            continue
        if isinstance(v, dict) and k.startswith(("bounce_", "break_")):
            sub = {kk: vv for kk, vv in v.items() if kk != "plan_if_free"}
            diffs += _same(sub, got.get(k, "<absent>"), f".{k}")
            pif = {kk: vv for kk, vv in v.get("plan_if_free", {}).items() if kk not in ("net_rr_num", "net_rr_den")}
            diffs += _same(pif, (got.get(k) or {}).get("plan_if_free", "<absent>"), f".{k}.plan_if_free")
            continue
        diffs += _same(v, got.get(k, "<absent>"), f".{k}")
    return diffs


# -- the selection -------------------------------------------------------------------------------------------------

def _confirmation(r):
    vx, oi = r.get("volume_x_4h_at_confirmation"), r.get("oi_change_pct_4h_at_confirmation")
    act = readings.activity({"volume_x": {"4h": None if vx is None else D(vx)}}, "4h")
    pos = readings.positioning({"oi_change": {"4h": None if oi is None else D(oi)}, "price_change": {"4h": None}}, "4h")
    return {"participation": hx._word(act, hx._PARTICIPATION), "positioning": hx._word(pos, hx._POSITIONING)}


def _selection(doc, case, instant):
    views, out = [], {"distances_atr_1d": {}, "elements": {}, "not_in_view_state": {}}
    for m in case["inputs"]["markets"]:
        sides = {h["side"] for h in m["hypotheses"]}
        living = []
        for h in m["hypotheses"]:
            r = h["readings"]
            ready = None if h["state"] != "ready" else {"at_confirmation": _confirmation(r), "plan": None}
            living.append({"identity": h["id"], "state": h["state"], "side": h["side"],
                           "scenario": hx.BREAK if h["scenario"] == "Break" else hx.BOUNCE,
                           "level": D(h["trigger"]), "invalidation": None, "configuration": None,
                           "contacts": list(range(h["level_contacts"])), "ready": ready})
            out["distances_atr_1d"][h["id"]] = abs(D(m["price"]) - D(h["trigger"])) / D(m["atr_1d"])
        context = {"trend_4h": "none" if len(sides) == 2 else None,
                   "trend_1d": TREND[m["hypotheses"][0]["readings"]["trend_1d"]], "reference": m["reference"],
                   "is_reference": m["is_reference"],
                   "reference_trend_1d": TREND[m["hypotheses"][0]["readings"]["reference_trend"]]}
        for h in living:
            e = hx.elements(h, context, at_confirmation=(h["ready"] or {}).get("at_confirmation"))
            n, unread = hx.count(e)
            names = ("daily_context", "reference_market", "maturity", "participation", "positioning",
                     "relative_strength")
            out["elements"][h["identity"]] = {
                "elements": {k: VERDICT.get(e[k], e[k]) if k in e else "not applicable" for k in names},
                "favorable": list(e.values()).count(hx.FAVORABLE),
                "unfavorable": list(e.values()).count(hx.UNFAVORABLE), "count": n, "not_read": unread,
                "distance_atr_1d": out["distances_atr_1d"][h["identity"]]}
        v = hx.view(m["market"], living, context, D(m["price"]), D(m["atr_1d"]))
        views.append(v)
        for h in living:
            if h["identity"] != v["identity"]:
                out["not_in_view_state"][h["identity"]] = h["state"]
    out["in_view"] = {v["coin"]: v["identity"] for v in views}
    out["order"] = [v["coin"] for v in hx.rank(views)]
    return out


def _selection_compare(case, expected, got):
    diffs = []
    for k, v in expected.items():
        if any(w in k for w in WORDS):
            continue
        if k == "never_in_view":
            if v in got["in_view"].values():
                diffs.append(f".never_in_view: {v} is in view")
            continue
        if k == "in_view" and isinstance(v, dict) and any("open question" in str(x) for x in v.values()):
            continue                                                    # asserted by its decided reading below
        diffs += _same(v, got.get(k, "<absent>"), f".{k}")
    return diffs


# -- the cases ------------------------------------------------------------------------------------------------------

FILES = {"levels_and_roles.json": _levels, "hypothesis_lifecycle.json": _lifecycle,
         "ready_plan_and_executability.json": _plan_and_life, "selection_and_ranking.json": _selection}


def _params():
    out = []
    for name in FILES:
        doc = _doc(name)
        for case in doc["cases"]:
            for n, q in enumerate(case["queries"]):
                out.append(pytest.param(name, case["id"], n, id=f"{case['id'][:5]}-q{n}"))
    return out


def _expected(case, q):
    """The query's expected keys, the decided reading put where the case left two."""
    exp = dict(q["expected"])
    n = case["queries"].index(q)
    for (cid, qn, key), value in SUPERSEDED.items():
        if case["id"][:5] == cid and n == qn:
            assert key in exp, f"{cid} q{qn} has no {key}: SUPERSEDED is stale"
            exp[key] = value
    decided = DECIDED.get(case["id"][:5])
    if decided:
        reading, key = decided
        if reading in exp:
            if key is None:
                exp.update(exp[reading])
            elif isinstance(exp.get(key), dict) and isinstance(exp[reading], str):
                exp[key] = {m: exp[reading] for m in exp[key]}
            else:
                exp[key] = exp[reading]
        elif key in ("in_view",) and isinstance(exp.get(key), dict):
            exp[key] = {m: reading for m in exp[key]}
        elif key in ("end_reason", "ended_at") and key in exp or key == "end_reason":
            exp[key] = reading
    #: Q-CONFIG-NAME (decided): the configuration name fixed at birth
    for h in exp.get("hypotheses") if isinstance(exp.get("hypotheses"), list) else []:
        if "Q-CONFIG-NAME" in str(h.get("configuration_now")):
            h["configuration_now"] = h["configuration"]
        if "Q-WINDOW" in str(h.get("ended_at")):
            #: Q-WINDOW (decided): a level lives while one of its contacts is in the window — the last candidate
            h["ended_at"] = h["ended_at_candidates"][-1]
    return exp


def diffs_of(name, case_id, n):
    doc = _doc(name)
    case = next(c for c in doc["cases"] if c["id"] == case_id)
    q = case["queries"][n]
    exp = _expected(case, q)
    got = FILES[name](doc, case, q["instant"])
    if name == "levels_and_roles.json":
        diffs = []
        for k, v in exp.items():
            if any(w in k for w in WORDS):
                continue
            if k in ("levels", "levels_highs", "levels_lows") and isinstance(v, list):
                diffs += _same(_sorted_levels(v), _sorted_levels(got.get(k) or []), f".{k}")
            elif k == "hypotheses":
                diffs += _match_hypotheses(v, got.get(k))
            else:
                diffs += _same(v, got.get(k, "<absent>"), f".{k}")
        return diffs
    if name == "hypothesis_lifecycle.json":
        diffs = []
        for k, v in exp.items():
            if any(w in k for w in WORDS):
                continue
            diffs += (_match_hypotheses(v, got.get(k)) if k == "hypotheses"
                      else _same(v, got.get(k, "<absent>"), f".{k}"))
        return diffs
    if name == "ready_plan_and_executability.json":
        return _life_compare(exp, got)
    return _selection_compare(case, exp, got)


@pytest.mark.parametrize("name, case_id, n", _params())
def test_the_oracle_hand_case(name, case_id, n):
    diffs = diffs_of(name, case_id, n)
    if (case_id[:5], n) in DISAGREES:
        assert diffs, f"{case_id} now agrees: remove it from DISAGREES"
        pytest.xfail(DISAGREES[(case_id[:5], n)])
    assert diffs == []


def test_the_cases_are_the_oracles_unedited():
    counts = {name: len(_doc(name)["cases"]) for name in FILES}
    assert counts == {"levels_and_roles.json": 11, "hypothesis_lifecycle.json": 15,
                      "ready_plan_and_executability.json": 30, "selection_and_ranking.json": 4}
    assert sum(len(c["queries"]) for name in FILES for c in _doc(name)["cases"]) == 135
