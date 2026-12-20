"""CANDIDATE FLAGS AND PROFILE (epic-pre-order-review PO-REQ-43 to PO-REQ-48, PO-REQ-95, PO-REQ-96; technical design
2.3.0, AD-80): what his own trades say about a kind of order, never another account's, never a figure of Mary's.

PROFILE, AT THE ORDER (`profile`): the order's values on the history's dimensions known at order time, each computed
by the history's own functions where it needs no read (`order_values`: market, side, entry hour, weekend, the 1D and 4h
trend names from the map's states); size, prior level and funding are « not read » at the order, so a profile resting
on them never fires (a limit, said). Among the account's What costs profiles whose values all equal the order's
(`matched`), PROFILE fires for the one with the largest loss in dollars that meets the rule: 20 trades or more on an
account of 20 or more, its effect kept (`coach.effects.shrink`: the mean R of its *stop known* trades minus the mean R
of the account's others, shrunk with k = 15, prior 0) at −0.25 R or lower, of the same sign before and within the last
8 weeks. A matched profile under the rule is recorded, never shown (PO-REQ-47).

ITS WORDS (AD-80): the title What costs' name in the present (« Opening 13–21 UTC »), or the name he gave the profile
exactly as he wrote it; the proof « −xR on n trades », its *stop known* trades' summed R, only when that n is the
profile's n (the chip's « · n »), else What costs' dollars, « −$259.38 on 70 trades ».

CANDIDATES, AT NIGHT (`mine`): pairs of a term known at the order — a listed What costs profile of one value, known at
order time — and a fact unit whose kept effect is below zero; at most 50 tried, the largest samples first. Each pair's
fired group: his reviewed trades (*stop known*, `coach.join`) with the term's value on which the fact fired at the
press; the others: those where the fact could run (fired or ran) without the pair. One-sided test of the difference of
means on a normal approximation, Benjamini-Hochberg at 10 % over those tried. PROMOTED at 20 fires or more, kept at
−0.25 R or lower, the test passed, the same sign on both accounts or both periods (before and within the last 8 weeks);
a promoted pair whose trades showed the fact on more than half of them is that fact's COMBINED reading, not a flag of
its own. Never shown before promotion. Pure."""
from __future__ import annotations

import math
from datetime import datetime, timezone
from decimal import Decimal as D

from openinterests.coach import effects as fx

#: PROFILE'S RULE (PO-REQ-44, PO-REQ-48)
PROFILE_FROM = 20
#: PROMOTION (PO-REQ-96) AND PROFILE'S EVIDENCE: the effect kept at or below this
COSTS_AT = D("-0.25")
PROMOTE_FIRES = 20
#: THE FALSE-DISCOVERY RATE AND THE PAIRS TRIED A NIGHT (PO-REQ-95)
FDR_Q = 0.10
MAX_TRIED = 50
WEEK_MS = 7 * 86_400_000
PERIOD_MS = 8 * WEEK_MS
#: A CANDIDATE'S STATES: tried, its test passed, promoted, or the shown fact's combined reading
TRIED, PASSED, PROMOTED, COMBINED = "tried", "passed", "promoted", "combined"
#: THE ORDER'S DIMENSIONS « NOT READ » AT THE ORDER (AD-80): its size against the trades closed before, the prior
#: level's 1 %, the entry hour's paid funding need reads the ticket does not make
NOT_AT_ORDER = ("size", "prior", "funding")


# -- the order's values --------------------------------------------------------------------------------------------------

def order_values(coin: str, side: str, now_ms: "int | None", states: "dict | None") -> dict:
    """`{dim: short name | None}` of the order on the history's dimensions (PO-REQ-43): market, side, entry hour and
    weekend at `now_ms` (`account.context`'s functions), the 1D and 4h trend names against its side from the map's
    `state` (`preorder.map`: the history's `trend_name`); every other dimension None, not read at the order."""
    from openinterests.account import context
    out = {d: None for d in ("hold", "added") + NOT_AT_ORDER}
    out.update(market=coin, side="Longs" if side == "long" else "Shorts", hour=None, weekend=None)
    if now_ms is not None:
        at = datetime.fromtimestamp(int(now_ms) / 1000, timezone.utc)
        out.update(hour=context._hour(at.hour), weekend="Weekend" if at.weekday() >= 5 else "Weekday")
    st = states or {}
    out["daily"] = ((st.get("1d") or {}).get(side)) or None
    out["h4"] = ((st.get("4h") or {}).get(side)) or None
    return out


# -- PROFILE -------------------------------------------------------------------------------------------------------------

def _mean(xs: list) -> "D | None":
    return sum(xs, D(0)) / len(xs) if xs else None


def _diff(one: list, zero: list) -> "D | None":
    return None if not one or not zero else _mean(one) - _mean(zero)


def evidence(keys, rows, now_ms: int) -> dict:
    """A SET OF HIS TRADES AGAINST THE ACCOUNT'S OTHERS (`rows` the record's `trades`, *stop known* with an R): `{n1, n0,
    diff, kept, before, within, steady}` — `kept` shrunk as the loop shrinks, `before` and `within` the diffs before
    and within the last 8 weeks, `steady` both of the kept effect's sign."""
    keys = set(keys)
    known = [r for r in rows or () if isinstance(r, dict) and r.get("r") is not None]
    one = [D(str(r["r"])) for r in known if r.get("k") in keys]
    zero = [D(str(r["r"])) for r in known if r.get("k") not in keys]
    n1, n0 = len(one), len(zero)
    diff = _diff(one, zero)
    n = D(n1 * n0) / D(n1 + n0) if n1 and n0 else D(0)
    kept = fx.shrink(n, diff)
    cut = int(now_ms) - PERIOD_MS
    halves = []
    for inside in (False, True):
        part = [r for r in known if (int(r.get("closed_ms") or 0) >= cut) == inside]
        halves.append(_diff([D(str(r["r"])) for r in part if r.get("k") in keys],
                            [D(str(r["r"])) for r in part if r.get("k") not in keys]))
    steady = kept != 0 and all(h is not None and (h < 0) == (kept < 0) and h != 0 for h in halves)
    return {"n1": n1, "n0": n0, "diff": diff, "kept": kept, "before": halves[0], "within": halves[1],
            "steady": steady}


def present(name: str) -> str:
    """What costs' name in the present, the ticket's tense (AD-80): « Opened 13–21 UTC » is « Opening 13–21 UTC »."""
    return name.replace("Opened ", "Opening ")


def _s(x) -> "str | None":
    return None if x is None else str(D(x).quantize(D("0.0001")))


def profile(record: "dict | None", values: dict, now_ms: int, names: "dict | None" = None) -> dict:
    """PROFILE ON AN ORDER of `values` (`order_values`) from the account's record (`insights.record`): `{fired: the
    profile's figures and values or None, matched: every matched profile with its evidence and why it is not shown}`."""
    from openinterests.account import insights
    rec = record or {}
    rows = rec.get("trades") or []
    costs = (rec.get("profiles") or {}).get("costs") or []
    matched = []
    for p in costs:
        key = [tuple(v) for v in p.get("key") or ()]
        if not key or any(values.get(d) is None or values.get(d) != v for d, v in key):
            continue
        ev = evidence(p.get("trades") or (), rows, now_ms)
        why = ("fewer than 20 trades on the account" if len(rows) < PROFILE_FROM else
               "fewer than 20 trades" if int(p.get("n") or 0) < PROFILE_FROM else
               "effect kept above −0.25 R" if ev["kept"] > COSTS_AT else
               "not the same sign before and within the last 8 weeks" if not ev["steady"] else None)
        matched.append({"p": p, "ev": ev, "why": why})
    said = [{"name": m["p"].get("name"), "n": m["p"].get("n"), "dollars": m["p"].get("dollars"),
             "kept": _s(m["ev"]["kept"]), "n1": m["ev"]["n1"], "n0": m["ev"]["n0"], "why": m["why"]} for m in matched]
    ok = [m for m in matched if m["why"] is None]
    if not ok:
        return {"fired": None, "matched": said}
    chosen = min(ok, key=lambda m: D(str(m["p"]["dollars"])))
    p, ev = chosen["p"], chosen["ev"]
    definition = insights.definition(p)
    own = (names or {}).get(definition)
    n = int(p["n"])
    in_r = p.get("r") is not None and p.get("r_trades") is not None and int(p["r_trades"]) == n
    import hashlib
    return {"fired": {"title": own if own else present(p["name"]), "named": bool(own), "n": n,
                      "dollars": str(p["dollars"]), "r": str(p["r"]) if in_r else None,
                      "filter": "p-" + hashlib.sha1(definition.encode()).hexdigest()[:12],
                      "key": [list(v) for v in p["key"]], "kept": _s(ev["kept"]), "n1": ev["n1"], "n0": ev["n0"]},
            "matched": said}


# -- the candidates, at night --------------------------------------------------------------------------------------------

def _phi(z: float) -> float:
    return 0.5 * (1 + math.erf(z / math.sqrt(2)))


def p_lower(one: list, zero: list) -> float:
    """THE ONE-SIDED P-VALUE that the fired group's mean R is below the others' (Welch's z, a normal approximation); 1
    when either group has fewer than two trades."""
    if len(one) < 2 or len(zero) < 2:
        return 1.0
    m1, m0 = float(_mean(one)), float(_mean(zero))
    v1 = sum((float(x) - m1) ** 2 for x in one) / (len(one) - 1)
    v0 = sum((float(x) - m0) ** 2 for x in zero) / (len(zero) - 1)
    se = math.sqrt(v1 / len(one) + v0 / len(zero))
    if se == 0:
        return 0.0 if m1 < m0 else 1.0
    return _phi((m1 - m0) / se)


def benjamini_hochberg(ps: list, q: float = FDR_Q) -> list:
    """Which of `ps` pass at a false-discovery rate `q` over all of them (the tried): the largest rank i with p(i) ≤ i/m ×
    q, and every p at or below it."""
    m = len(ps)
    order = sorted(range(m), key=lambda i: ps[i])
    cut = -1
    for rank, i in enumerate(order, start=1):
        if ps[i] <= rank / m * q:
            cut = rank
    passed = [False] * m
    for rank, i in enumerate(order, start=1):
        passed[i] = rank <= cut
    return passed


def _terms(accounts: dict) -> list:
    """The listed What costs profiles of one value known at order time, of any of the person's accounts, once each."""
    from openinterests.account import profiles as P
    out = []
    for acc in accounts.values():
        for p in ((acc.get("profiles") or {}).get("costs") or ()):
            key = [tuple(v) for v in p.get("key") or ()]
            if len(key) == 1 and P.KNOWN_AT_ORDER.get(key[0][0]) and key[0] not in out:
                out.append(key[0])
    return sorted(out)


def _samples(acc: dict) -> list:
    """An account's reviewed trades with an R: `{k, r, closed_ms, fired, ran, shown, values}`."""
    per = (acc.get("profiles") or {}).get("per_trade") or {}
    out = []
    for row in acc.get("rows") or ():
        got = fx.samples([row])
        if not got:
            continue
        s = got[0]
        h = (row["reviews"][0].get("horizon") or "swing")
        #: SHOWN BY ITS UNIT AS THE EFFECTS NAME IT: I2 with its band (review of 4d572ce1: « I2@swing » never met
        #: « I2:amber@swing », a combined reading taken for a promotion)
        shown = {fx.unit(f, h, (it.get("colours") or {}).get(f)) for it in row["reviews"] for f in it.get("shown") or ()}
        out.append(dict(s, k=row["k"], shown=shown, values=(per.get(row["k"]) or {}).get("values") or {}))
    return out


def mine(accounts: dict, effects: dict, *, now_ms: int) -> dict:
    """THE NIGHT'S CANDIDATES (PO-REQ-95, PO-REQ-96): `accounts` `{address: {rows: the record's trades, profiles: its
    profiles}}` of one person, `effects` the person's (`coach.effects.combine`). `{tried: n, q, candidates: [{id, term,
    unit, n1, n0, diff, kept, p, passed, steady, shared, state}]}`, every one tried, its state."""
    terms = _terms(accounts)
    units = sorted(u for u, e in (effects or {}).items() if e.get("kept") is not None and D(str(e["kept"])) < 0)
    per = {a: _samples(acc) for a, acc in accounts.items()}
    pairs = []
    for term in terms:
        for u in units:
            ones, zeros = {}, {}
            for a, ss in per.items():
                for s in ss:
                    hit = u in s["fired"] and s["values"].get(term[0]) == term[1]
                    if hit:
                        ones.setdefault(a, []).append(s)
                    elif u in s["fired"] or u in s["ran"]:
                        zeros.setdefault(a, []).append(s)
            n1 = sum(len(x) for x in ones.values())
            if n1:
                pairs.append((term, u, ones, zeros, n1))
    pairs = sorted(pairs, key=lambda x: (-x[4], x[0], x[1]))[:MAX_TRIED]
    rows = []
    for term, u, ones, zeros, n1 in pairs:
        one = [s["r"] for ss in ones.values() for s in ss]
        zero = [s["r"] for ss in zeros.values() for s in ss]
        diff = _diff(one, zero)
        n = D(len(one) * len(zero)) / D(len(one) + len(zero)) if one and zero else D(0)
        kept = fx.shrink(n, diff)
        by_account = [_diff([s["r"] for s in ones.get(a, ())], [s["r"] for s in zeros.get(a, ())]) for a in per]
        cut = int(now_ms) - PERIOD_MS
        everything = [(s, True) for ss in ones.values() for s in ss] + [(s, False) for ss in zeros.values() for s in ss]
        by_period = [_diff([s["r"] for s, hit in everything if hit and (s["closed_ms"] >= cut) == inside],
                           [s["r"] for s, hit in everything if not hit and (s["closed_ms"] >= cut) == inside])
                     for inside in (False, True)]

        def same(ds):
            return len(ds) == 2 and all(d is not None and d < 0 for d in ds)
        shared = sum(1 for ss in ones.values() for s in ss if u in s["shown"])
        rows.append({"id": f"{term[0]}={term[1]}|{u}", "term": list(term), "unit": u, "n1": len(one),
                     "n0": len(zero), "diff": _s(diff), "kept": _s(kept), "p": round(p_lower(one, zero), 6),
                     "steady": same(by_account) or same(by_period), "shared": shared})
    passed = benjamini_hochberg([r["p"] for r in rows])
    for r, ok in zip(rows, passed):
        r["passed"] = ok
        promoted = ok and r["n1"] >= PROMOTE_FIRES and D(r["kept"]) <= COSTS_AT and r["steady"]
        r["state"] = (COMBINED if promoted and r["shared"] * 2 > r["n1"] else PROMOTED if promoted
                      else PASSED if ok else TRIED)
    return {"tried": len(rows), "q": FDR_Q, "candidates": rows}
