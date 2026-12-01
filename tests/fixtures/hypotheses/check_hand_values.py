"""RE-COMPUTE THE ARITHMETIC OF THE HAND CASES (the oracle's own check, not the engine's test).

Run from the repository root:  PYTHONPATH=src python3 tests/fixtures/hypotheses/check_hand_values.py

It re-reads every series and case of this folder and recomputes, with the product's own measures
(`ideas/measures.py`: pivots, require_closed; `ideas/pivot4h.py`: max_price; `ideas/plan_levels.py`: observed):
the candles' coherence (1h -> 4h -> 1d), the strong and fine pivots and the instants they are known, each level's
contacts, extreme, grouping and role, the stops, worst entries and net reward-to-risk of every plan, the instants
the Ready ideas end on the 1h candles, and the selection's elements, counts, distances and order.
It never decides an open question: those cases are checked only on the facts both readings share.
Exit status 0 when every value agrees; else the mismatches are printed and the status is 1."""
from __future__ import annotations

import json
import re
import sys
from decimal import Decimal as D, getcontext
from pathlib import Path

from openinterests.ideas import pivot4h, plan_levels
from openinterests.ideas.measures import Gap, NotEvaluable, pivots, require_closed

getcontext().prec = 40
HERE = Path(__file__).parent
H4, H1, DAY = 14_400_000, 3_600_000, 86_400_000
TD = 1790812800000
FEE = D("0.00045")
FAILS: list = []
CHECKS = [0]


def ok(cond, what):
    CHECKS[0] += 1
    if not cond:
        FAILS.append(what)


def t_of(r):
    return TD + r * H4


def I(r):
    return TD + (r + 1) * H4


def dec(cs):
    return [{"t": k["t"], **{f: D(k[f]) for f in "ohlcv"}} for k in cs]


def closed(cs, step, instant):
    return [k for k in cs if k["t"] + step <= instant]


def r_of(t):
    return (t - TD) // H4


# ---------------------------------------------------------------- series coherence
def check_series(name, s):
    four = dec(s["candles_4h"])
    for k in four + dec(s.get("candles_1h", [])) + dec(s["candles_1d"]):
        ok(k["l"] <= min(k["o"], k["c"]) and k["h"] >= max(k["o"], k["c"]), f"{name}: candle {k['t']} incoherent")
    holes = [b["t"] for a, b in zip(four, four[1:]) if b["t"] - a["t"] != H4]
    if name == "A_gap":
        ok(holes == [t_of(14)], f"A_gap: the only hole is r13 ({holes})")
    else:
        ok(not holes, f"{name}: 4h series not contiguous {holes}")
    by_t = {k["t"]: k for k in four}
    hours = dec(s.get("candles_1h", []))
    for i in range(0, len(hours) - len(hours) % 4, 4):
        g = hours[i:i + 4]
        k = by_t.get(g[0]["t"])
        ok(k is not None and k["o"] == g[0]["o"] and k["c"] == g[-1]["c"] and k["h"] == max(x["h"] for x in g)
           and k["l"] == min(x["l"] for x in g), f"{name}: 4h at {g[0]['t']} is not its hours' aggregate")
    for d in dec(s["candles_1d"]):
        g = [by_t.get(d["t"] + j * H4) for j in range(6)]
        ok(None not in g and d["h"] == max(x["h"] for x in g) and d["l"] == min(x["l"] for x in g)
           and d["o"] == g[0]["o"] and d["c"] == g[-1]["c"], f"{name}: day {d['t']} is not its 4h aggregate")


# ---------------------------------------------------------------- levels
def window(s, instant):
    return closed(dec(s["candles_4h"]), H4, instant)[-180:]


def strong(win, side):
    return {(win[i]["t"], p) for i, p in pivots(win, 5, side)}


def last_fine(cs, instant, side):
    """The last fine pivot of `side` known at `instant` (its r + 2 closed)."""
    cl = closed(cs, H4, instant)
    got = [(cl[i]["t"], p) for i, p in pivots(cl, 2, side) if i + 2 <= len(cl) - 1]
    return got[-1] if got else None


def role_of(kind, price, contacts, cl):
    last = max(contacts)
    after = [k for k in cl if k["t"] > last]
    beyond = (lambda c: c > price) if kind == "highs" else (lambda c: c < price)
    back = (lambda c: c < price) if kind == "highs" else (lambda c: c > price)
    cross = next((k for k in after if beyond(k["c"])), None)
    if cross is None:
        return None, ("resistance" if kind == "highs" else "support")
    later = [k for k in after if k["t"] > cross["t"]]
    return cross["t"], (("former_resistance" if kind == "highs" else "former_support")
                        if not any(back(k["c"]) for k in later) else "none")


def check_levels_list(cid, s, instant, levels, half, kinds=("highs", "lows")):
    win = window(s, instant)
    cl = closed(dec(s["candles_4h"]), H4, instant)
    for kind in kinds:
        side = "high" if kind == "highs" else "low"
        piv = strong(win, side)
        mine = [lv for lv in levels if lv["kind"] == kind]
        got = {(t, None) for lv in mine for t in lv["contacts_t"]}
        ok({t for t, _ in piv} == {t for t, _ in got}, f"{cid}@{instant}: {kind} pivots {sorted(piv)} vs contacts {sorted(got)}")
        price_at = dict(piv)
        for lv in mine:
            ps = [price_at.get(t) for t in lv["contacts_t"]]
            if None in ps:
                continue
            ext = max(ps) if kind == "highs" else min(ps)
            ok(D(lv["price"]) == ext, f"{cid}@{instant}: level {lv['price']} is not the extreme {ext}")
            for p in ps:
                ok(len(ps) == 1 or any(abs(p - x) < half for x in ps if x is not p), f"{cid}: {p} grouped beyond half ATR")
            cross, role = role_of(kind, D(lv["price"]), lv["contacts_t"], cl)
            ok(cross == lv["crossed_by_candle_t"], f"{cid}@{instant}: crossing of {lv['price']} {cross} vs {lv['crossed_by_candle_t']}")
            ok(role == lv["role"], f"{cid}@{instant}: role of {lv['price']} {role} vs {lv['role']}")
            ok(lv["crossed_at"] is None if cross is None else lv["crossed_at"] == cross + H4, f"{cid}: crossed_at")
        for a in mine:
            for b in mine:
                if a is not b:
                    for ta in a["contacts_t"]:
                        for tb in b["contacts_t"]:
                            if ta in price_at and tb in price_at:
                                ok(abs(price_at[ta] - price_at[tb]) >= half, f"{cid}: two levels within half ATR")


def check_levels(doc):
    for c in doc["cases"]:
        s = doc["series"][c["candles"]["series"]]
        atr = c["inputs"]["atr_1d"]
        for qq in c["queries"]:
            e, inst = qq["expected"], qq["instant"]
            if e.get("levels") == "not read":
                cs = closed(dec(s["candles_4h"]), H4, inst)
                gap = False
                try:
                    require_closed(cs[-180:], H4, inst)
                except Gap:
                    gap = True
                ok(atr is None or gap, f"{c['id']}: « not read » without a missing input")
                continue
            half = D(atr) / 2
            if isinstance(e.get("levels"), list):
                check_levels_list(c["id"], s, inst, e["levels"], half)
                require_closed(window(s, inst), H4, inst)
            if "levels_lows" in e:
                check_levels_list(c["id"], s, inst, e["levels_lows"], half, kinds=("lows",))
                highs = strong(window(s, inst), "high")
                ok({t for t, _ in highs} == {t_of(5), t_of(17), t_of(29)}, f"{c['id']}: the three highs")
            for key, side in (("last_confirmed_fine_low", "low"), ("last_confirmed_fine_high", "high")):
                if key in e:
                    got = last_fine(dec(s["candles_4h"]), inst, side)
                    want = e[key]
                    ok((got is None and want is None) or (want and got == (want["candle_t"], D(want["price"]))),
                       f"{c['id']}@{inst}: {key} {got} vs {want}")
            if "nearest_resistance_above" in e:
                cl = closed(dec(s["candles_4h"]), H4, inst)
                px = cl[-1]["c"]
                ups = [D(lv["price"]) for lv in e["levels"] if lv["role"] == "resistance" and D(lv["price"]) > px]
                downs = [D(lv["price"]) for lv in e["levels"] if lv["role"] == "support" and D(lv["price"]) < px]
                ok(min(ups) == D(e["nearest_resistance_above"]) and max(downs) == D(e["nearest_support_below"]),
                   f"{c['id']}: nearest levels")


# ---------------------------------------------------------------- plans
def net(side, C, P, T):
    s = 1 if side == "long" else -1
    R = abs(C - P)
    W = pivot4h.max_price(C, P)[0] if s == 1 else max(C - R / 2, P / D("1.1"))
    num = s * (T - W) - FEE * (W + T)
    den = s * (W - P) + FEE * (W + P)
    return R, W, num, den


FINE = re.compile(r"fine (low|high) r(-?\d+) ([\d.]+) ([+-]) ([\d.]+)")
CONTACT = re.compile(r"contact r(-?\d+) (low|high) ([\d.]+) ([+-]) ([\d.]+)")
STRONG = re.compile(r"next strong (?:resistance|support) \(r(-?\d+)\)")


def check_plan(cid, side, s, instant, p, *, decision=None):
    C, W, P, T = D(p["entry_zone"][0]), D(p["worst_entry"]), D(p["stop"]), D(p["target"])
    R, w, num, den = net(side, C, P, T)
    ok(D(p["entry_zone"][1]) == W == w, f"{cid}: W {w} vs {W}")
    ok(R == D(p["R"]), f"{cid}: R {R} vs {p['R']}")
    ok(num == D(p["net_rr_num"]) and den == D(p["net_rr_den"]), f"{cid}: net {num}/{den} vs {p['net_rr_num']}/{p['net_rr_den']}")
    ok(abs(num / den - D(p["net_rr"])) <= D("0.0000005"), f"{cid}: rr {num / den} vs {p['net_rr']}")
    if decision:
        ok((num / den >= 1) == (decision == "ready"), f"{cid}: decision {decision} vs rr {num / den}")
    ok(abs(C - P) / C <= D("0.10"), f"{cid}: stop beyond 10 % in an accepted plan")
    if "valid_until" in p:
        ok(p["valid_until"] == instant + 6 * H4, f"{cid}: validity")
    four = dec(s["candles_4h"])
    by_r = {r_of(k["t"]): k for k in four}
    ok(by_r[r_of(instant - H4)]["c"] == C, f"{cid}: the zone does not start at the event close")
    m = FINE.match(p["stop_from"])
    if m:
        kind, r, price, sign, step = m.groups()
        got = last_fine(four, instant, kind)
        ok(got == (t_of(int(r)), D(price)), f"{cid}: last confirmed fine {kind} at {instant} is {got}")
        ok(P == (D(price) - D(step) if sign == "-" else D(price) + D(step)), f"{cid}: stop arithmetic")
    m = CONTACT.match(p["stop_from"])
    if m:
        r, kind, price, sign, step = m.groups()
        ok(by_r[int(r)]["l" if kind == "low" else "h"] == D(price), f"{cid}: contact r{r} {kind}")
        ok(P == (D(price) - D(step) if sign == "-" else D(price) + D(step)), f"{cid}: stop arithmetic")
    m = STRONG.search(p["target_source"])
    if m:
        piv = dict(((r_of(four[i]["t"])), pr) for i, pr in pivots(closed(four, H4, instant), 5,
                                                                    "high" if side == "long" else "low"))
        ok(piv.get(int(m.group(1))) == T, f"{cid}: target {T} is not the strong pivot r{m.group(1)}")


def observed_at(s, instant):
    days = [k for k in dec(s["candles_1d"]) if k["t"] + DAY <= instant]
    return plan_levels.observed(days, instant), days


def check_plans(doc):
    side_of = {c["id"]: c["side"] for c in doc["cases"]}
    for c in doc["cases"]:
        s = doc["series"].get(c["candles"]["series"]) if c.get("candles") else None
        for qq in c["queries"]:
            e, inst = qq["expected"], qq["instant"]
            for key in ("plan", "reading_mirrored_ladder", "reading_ladder_long_only"):
                blob = e.get(key) if key != "plan" else e
                if isinstance(blob, dict) and isinstance(blob.get("plan"), dict) and "entry_zone" in blob["plan"]:
                    check_plan(c["id"], side_of[c["id"]], s, inst, blob["plan"], decision=blob.get("decision"))
            if c["id"].startswith(("PL-08", "PL-09")):
                four = dec(s["candles_4h"])
                C = closed(four, H4, inst)[-1]["c"]
                P = D(e["plan"]["stop"])
                ok(abs(C - P) / C > D("0.10") and abs(abs(C - P) / C - D(e["plan"]["stop_distance"])) < D("0.0000005"),
                   f"{c['id']}: stop distance")
                kind = "low" if c["side"] == "long" else "high"
                got = last_fine(four, inst, kind)
                ok(got[1] + (D("-0.01") if kind == "low" else D("0.01")) == P, f"{c['id']}: stop from the last fine pivot")
            if "trap" in e:
                R, W, num, den = net("long", D("110.61"), D("108.89"), D("116"))
                ok(abs(num / den - D(e["trap"]["wrong_net_rr"])) < D("0.0000005"), f"{c['id']}: trap arithmetic")
                four = dec(s["candles_4h"])
                ok(last_fine(four, I(21), "low") == (t_of(19), D("108.9")) and last_fine(four, I(20), "low")[0] == t_of(11),
                   f"{c['id']}: r19 known only at I(21)")
    # the scale (plan_levels.observed), PL-01 / PL-04 / PL-05
    sA, sL, sLs = doc["series"]["A"], doc["series"]["A_ladder"], doc["series"]["As_ladder"]
    obs, _ = observed_at(sA, I(20))
    ok(max(D(o["price"]) for o in obs if "high" in o["kind"]) == D("110"), "PL-01: the scale tops at the level 110")
    obs, days = observed_at(sL, I(20))
    kinds = {o["kind"]: D(o["price"]) for o in obs}
    ok(kinds.get("previous month high") == D("118") and kinds.get("Hyperliquid all-time high") == D("118"), f"PL-04: {kinds}")
    ok(not any(d["c"] > D("118") for d in days), "PL-04: 118 credible")
    ok(kinds.get("previous week high") == D("100"), "PL-04: previous week high")
    obs, days = observed_at(sLs, I(20))
    kinds = {o["kind"]: D(o["price"]) for o in obs}
    ok(kinds.get("previous month low") == D("82") and not any(d["c"] < D("82") for d in days), f"PL-05: {kinds}")
    # the projections
    ok(D("110") + (D("110") - D("104")) == D("116") and D("90") - (D("96") - D("90")) == D("84"), "projections")


# ---------------------------------------------------------------- the life of a Ready on 1h candles
EXEC = {  # case: (side, event r, C, W, stop, target, bounce level and margin or None)
    "EX-01": ("long", 20, "110.61", "111.42", "108.99", "116", None),
    "EX-02": ("short", 20, "89.39", "88.58", "91.01", "84", None),
    "EX-03": ("long", 20, "110.61", "111.42", "108.99", "116", None),
    "EX-04": ("short", 20, "89.39", "88.58", "91.01", "84", None),
    "EX-05": ("long", 22, "111.51", "112.12", "110.29", "116", ("110", "0.6")),
    "EX-06": ("short", 22, "88.49", "87.88", "89.71", "84", ("90", "0.6")),
    "EX-07": ("long", 20, "110.61", "111.42", "108.99", "116", None),
    "EX-08": ("short", 20, "89.39", "88.58", "91.01", "84", None),
    "EX-09": ("long", 22, "112.01", "113.52", "108.99", "120", ("110", "0.6")),
    "EX-10": ("long", 20, "110.61", "111.42", "108.99", "116", None),
    "EX-11": ("long", 22, "111.51", "112.12", "110.29", "116", ("110", "0.6")),
}


def life(case, s, instant):
    side, r, C, W, P, T, bounce = EXEC[case]
    C, W, P, T = D(C), D(W), D(P), D(T)
    lo = side == "long"
    start = I(r)
    hours = [k for k in dec(s["candles_1h"]) if k["t"] >= start and k["t"] + H1 <= instant]
    four = closed(dec(s["candles_4h"]), H4, instant)
    for k in hours:
        end = k["t"] + H1
        if (k["l"] <= P) if lo else (k["h"] >= P):
            return "ended", "stop", end, hours[-1]["c"]
        if (k["c"] > W and k["h"] > W) if lo else (k["c"] < W and k["l"] < W):
            return "ended", "late", end, hours[-1]["c"]
        if bounce:
            lvl, m = D(bounce[0]), D(bounce[1])
            if end % H4 == TD % H4 and end > start:
                c4 = next(x for x in four if x["t"] + H4 == end)["c"]
                if (c4 < lvl - m) if lo else (c4 > lvl + m):
                    return "ended", "invalidated", end, hours[-1]["c"]
        if end >= start + 6 * H4:
            return "ended", "validity", start + 6 * H4, hours[-1]["c"]
    px = hours[-1]["c"]
    inside = (C <= px <= W) if lo else (W <= px <= C)
    return ("executable" if inside else "alive_out_of_zone"), None, None, px


def check_exec(doc):
    for c in doc["cases"]:
        key = c["id"][:5]
        if key not in EXEC:
            continue
        s = doc["series"][c["candles"]["series"]]
        for qq in c["queries"]:
            e = qq["expected"]
            if "idea" not in e:
                continue
            idea, reason, at, px = life(key, s, qq["instant"])
            ok(idea == e["idea"] and px == D(e["price_now"]), f"{c['id']}@{qq['instant']}: {idea} {px} vs {e['idea']} {e['price_now']}")
            if idea == "ended":
                ok(reason == e.get("end_reason") and at == e.get("ended_at"), f"{c['id']}@{qq['instant']}: {reason} {at}")
    # EX-07/08: the position's exit and the Bounce confirmed on a taken market
    for cid, sname, side, stop in (("EX-07", "A_validity", "long", "108.99"), ("EX-08", "As_validity", "short", "91.01")):
        s = doc["series"][sname]
        hours = [k for k in dec(s["candles_1h"]) if k["t"] >= I(20)]
        hit = next(k for k in hours if ((k["l"] <= D(stop)) if side == "long" else (k["h"] >= D(stop))))
        ok(hit["t"] + H1 == I(20) + 51 * H1, f"{cid}: position exit at {hit['t'] + H1}")
        four = {r_of(k["t"]): k for k in dec(s["candles_4h"])}
        lvl = D("110") if side == "long" else D("90")
        touch = [r for r in range(21, 33) if ((four[r]["l"] <= lvl + D("0.3")) if side == "long" else (four[r]["h"] >= lvl - D("0.3")))]
        ok(touch == [31], f"{cid}: the only contact is r31 ({touch})")
        ok((four[32]["c"] > four[31]["h"]) if side == "long" else (four[32]["c"] < four[31]["l"]), f"{cid}: confirmation at r32")
        tgt = max(four[r]["h"] for r in range(6, 33)) if side == "long" else min(four[r]["l"] for r in range(6, 33))
        e = next(qq["expected"] for qq in next(x for x in doc["cases"] if x["id"].startswith(cid))["queries"] if qq["instant"] == I(32))
        pf = next(v for k, v in e.items() if k.startswith("bounce"))["plan_if_free"]
        ok(tgt == D(pf["target"]), f"{cid}: bounce target {tgt}")
        R, W, num, den = net(side, D(pf["entry_zone"][0]), D(pf["stop"]), D(pf["target"]))
        ok(W == D(pf["entry_zone"][1]) and num == D(pf["net_rr_num"]) and den == D(pf["net_rr_den"]), f"{cid}: bounce plan")
    # EX-12: late and target in one hour
    s = doc["series"]["B_late_target"]
    h1 = [k for k in dec(s["candles_1h"]) if k["t"] >= I(22)][1]
    ok(h1["h"] >= D("116") and h1["c"] > D("112.12"), "EX-12: one hour passes W and touches the target")


# ---------------------------------------------------------------- lifecycle facts
FACTS = [  # (series, r, strength, side, price): a strict pivot, known at I(r + strength)
    ("A", 5, 5, "high", "110"), ("A", 11, 5, "low", "104"), ("A", 17, 2, "low", "109"),
    ("As", 5, 5, "low", "90"), ("As", 11, 5, "high", "96"), ("As", 17, 2, "high", "91"),
    ("A_inv", 15, 5, "high", "109.8"), ("A_inv", 19, 5, "low", "103.5"),
    ("B", 5, 5, "high", "110"), ("B", 10, 5, "low", "104.8"), ("B", 16, 5, "high", "116"),
    ("Bs", 5, 5, "low", "90"), ("Bs", 10, 5, "high", "95.2"), ("Bs", 16, 5, "low", "84"),
    ("C", 5, 5, "high", "110"), ("C", 17, 5, "high", "109.4"), ("C", 11, 5, "low", "101"), ("C", 23, 5, "low", "101.6"),
    ("W", 5, 5, "high", "110"), ("W", 15, 5, "high", "109.8"), ("W", 21, 5, "low", "104"),
    ("D_frz", -8, 5, "high", "120"), ("D_frz", -2, 5, "low", "99"), ("D_frz", 17, 5, "high", "110.4"),
    ("D_frz", 21, 2, "low", "108.6"),
]
CLOSES = [  # (series, r, op, value)
    ("A", 19, "<=", "110"), ("A", 20, ">", "110"), ("A_inv", 18, "==", "104"), ("A_inv", 19, "<", "104"),
    ("A_inv", 27, ">", "110"), ("A_inv", 28, "<", "109.7"), ("B", 13, ">", "110"), ("B", 12, "<=", "110"),
    ("B", 22, ">", "111.3"), ("B_inv", 21, "==", "109.4"), ("B_inv", 22, "<", "109.4"), ("Bs", 13, "<", "90"),
    ("Bs", 22, "<", "88.7"), ("D_frz", 24, ">", "110"), ("D_frz", 24, "<", "110.4"), ("A", 16, "<", "110"),
]
OPS = {"<": lambda a, b: a < b, "<=": lambda a, b: a <= b, ">": lambda a, b: a > b, "==": lambda a, b: a == b}


def check_lifecycle(doc):
    series = dict(doc["series"])
    for name, r, n, side, price in FACTS:
        cs = dec(series[name]["candles_4h"])
        at = {r_of(cs[i]["t"]): p for i, p in pivots(closed(cs, H4, I(r + n)), n, side)}
        before = {r_of(cs[i]["t"]) for i, _ in pivots(closed(cs, H4, I(r + n - 1)), n, side)}
        ok(at.get(r) == D(price) and r not in before, f"lifecycle: {name} r{r} {side} {price} known at I({r + n})")
    for name, r, op, v in CLOSES:
        k = next(x for x in dec(series[name]["candles_4h"]) if x["t"] == t_of(r))
        ok(OPS[op](k["c"], D(v)), f"lifecycle: {name} r{r} close {k['c']} {op} {v}")
    # births at the pivot that completes the structure; identities on existing pivots
    for c in doc["cases"]:
        for qq in c["queries"]:
            hs = qq["expected"].get("hypotheses")
            if not isinstance(hs, list):
                continue
            for h in hs:
                ok(h["identity"]["first_contact_t"] == h["level_contacts_t"][0], f"{c['id']}: identity = first contact")
                ok(h["born_at"] <= qq["instant"], f"{c['id']}: born after the instant")
                if h["state"] == "ready":
                    p = h["plan"]
                    side = h["identity"]["side"]
                    s = 1 if side == "long" else -1
                    C, P, T = D(p["entry_zone"][0]), D(p["stop"]), D(p["target"])
                    R, W, num, den = net(side, C, P, T)
                    ok(W == D(p["entry_zone"][1]) and abs(num / den - D(p["net_rr"])) < D("0.00005"), f"{c['id']}: ready plan")


# ---------------------------------------------------------------- selection
def element(trend, side):
    if trend is None:
        return "not read"
    want = "Uptrend" if side == "long" else "Downtrend"
    against = "Downtrend" if side == "long" else "Uptrend"
    return "favorable" if trend == want else "unfavorable" if trend == against else "neutral"


def elements(m, h):
    rd = h["readings"]
    ready = h["state"] == "ready"
    no_ref = m["is_reference"] or m["reference"] is None
    out = {"daily_context": element(rd["trend_1d"], h["side"]),
           "reference_market": "not applicable" if no_ref else element(rd["reference_trend"], h["side"]),
           "maturity": "favorable" if h["level_contacts"] >= 2 else "neutral"}
    v = rd["volume_x_4h_at_confirmation"]
    out["participation"] = ("not applicable" if not ready else "not read" if v is None else
                            "favorable" if D(v) >= 2 else "unfavorable" if D(v) <= D("0.5") else "neutral")
    o = rd["oi_change_pct_4h_at_confirmation"]
    out["positioning"] = ("not applicable" if not ready or h["scenario"] != "Break" else "not read" if o is None else
                          "favorable" if D(o) >= 2 else "unfavorable" if D(o) <= -2 else "neutral")
    out["relative_strength"] = "not applicable" if no_ref else ("not read" if rd["relative_strength"] is None else rd["relative_strength"])
    return out


def check_selection(doc):
    for c in doc["cases"]:
        e = c["queries"][0]["expected"]
        rows = []
        for m in c["inputs"]["markets"]:
            dist = {h["id"]: abs(D(m["price"]) - D(h["trigger"])) / D(m["atr_1d"]) for h in m["hypotheses"]}
            for hid, dv in dist.items():
                want = (e.get("distances_atr_1d") or {}).get(hid) or e.get("elements", {}).get(hid, {}).get("distance_atr_1d")
                ok(want is None or dv == D(want), f"{c['id']}: distance {hid} {dv} vs {want}")
            best = min(dist.values())
            nearest = [k for k, v in dist.items() if v == best]
            iv = (e.get("in_view") or {}).get(m["market"])
            if iv is not None:
                ok((len(nearest) == 1 and iv == nearest[0]) or (len(nearest) > 1 and "Q-TIE" in iv) or "Q-READY" in iv,
                   f"{c['id']}: in view {nearest} vs {iv}")
            for h in m["hypotheses"]:
                if h["id"] in e.get("elements", {}):
                    want = e["elements"][h["id"]]
                    got = elements(m, h)
                    fav = sum(v == "favorable" for v in got.values())
                    unf = sum(v == "unfavorable" for v in got.values())
                    nr = sum(v == "not read" for v in got.values())
                    ok(got == want["elements"] and (fav, unf, fav - unf, nr) ==
                       (want["favorable"], want["unfavorable"], want["count"], want["not_read"]), f"{c['id']}: elements {h['id']} {got}")
                    rows.append((0 if h["state"] == "ready" else 1, -(fav - unf), nr, dist[h["id"]], m["market"]))
        if "order" in e:
            ok([r[-1] for r in sorted(rows)] == e["order"], f"{c['id']}: order {[r[-1] for r in sorted(rows)]}")


def main():
    docs = {p.name: json.loads(p.read_text()) for p in sorted(HERE.glob("*.json"))}
    for doc in docs.values():
        for name, s in doc["series"].items():
            check_series(name, s)
    check_levels(docs["levels_and_roles.json"])
    lc = docs["hypothesis_lifecycle.json"]
    check_lifecycle(lc)
    pl = docs["ready_plan_and_executability.json"]
    check_plans(pl)
    check_exec(pl)
    check_selection(docs["selection_and_ranking.json"])
    counts = {k: len(v["cases"]) for k, v in docs.items()}
    print(f"{CHECKS[0]} checks, {len(FAILS)} mismatches; cases {counts}")
    for f in FAILS:
        print("  MISMATCH", f)
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
