"""THE EFFECT OF EACH FACT ON HIS TRADES (epic-pre-order-review PO-REQ-88 to PO-REQ-90, « The learning loop »; technical
design 2.2.0, AD-77): for a fact and a horizon, the mean R of his trades where it fired at the press minus the mean R
of those where it ran and did not fire, shrunk toward 0 by the weight of its sample.

- A UNIT is a fact id and a horizon (`I1@swing`); I2 by its band (`I2:red@swing`, `I2:amber@swing`: the red band is
  fixed, the amber band a unit of its own, PO-REQ-92).
- THE FIRED GROUP: the reviewed trades (`coach.join` rows, *stop known*, their R the history's) whose reviews fired it,
  and the replayed originals that showed it (`coach.replay`: abandoned, or changed in a trade of a single entry — the
  original's replayed R, what that order would have made; PO-REQ-88); THE OTHERS: the reviewed trades where it ran
  (applied, read) without firing. A trade reviewed on several entries: its first entry's horizon, the facts of all.
- PER ACCOUNT, then combined over the accounts of one person (`deploy/person.json`, AD-57) weighted by each account's
  effective sample n = n₁n₀/(n₁+n₀); kept = n × diff ÷ (n + k), k = 15, the prior 0 (Mary's figures never a constant).
- Beside every effect, its trades fired and not fired (INV-5).
- K re-estimated by the method of moments once 10 units have 20 fires each, held in [10, 30] (PO-REQ-90).
Pure; Decimal throughout."""
from __future__ import annotations

from decimal import Decimal as D

K = D(15)
K_MIN, K_MAX = D(10), D(30)
#: K RE-ESTIMATED once this many units have this many fires each
K_UNITS, K_FIRES = 10, 20


def unit(fid: str, horizon: str, colour: "str | None" = None) -> str:
    """A fact's unit of the loop: its id and horizon; I2 by its band."""
    return f"{fid}:{colour}@{horizon}" if fid == "I2" and colour in ("red", "amber") else f"{fid}@{horizon}"


def base(u: str) -> str:
    """A unit's fact id."""
    return u.split("@")[0].split(":")[0]


def horizon_of(u: str) -> str:
    return u.rsplit("@", 1)[1]


def _r(x) -> "D | None":
    return None if x is None else D(str(x))


def _under(fired_ids, combined) -> set:
    """THE SIMPLE FACTS A COMBINED FACT FIRED IN THE SAME REVIEW COVERS (`preorder.select`'s step 2: never shown then)."""
    return {s for c, simple in (combined or {}).items() if c in fired_ids for s in simple}


def _groups(row, combined=None, *, need_r: bool = True) -> "tuple | None":
    """`(fired, ran)` units of one record trade, or None when it is no sample (not reviewed, no R). A trade reviewed on
    several entries: its first entry's horizon, the facts of all; a simple fact under a combined fact fired in the same
    review in neither group (technical design 2.6.0, AD-106: Mary's count on D4). `need_r` False: a trade without an R
    too (« Your last », `lasts`)."""
    if row.get("review") != "reviewed" or (need_r and row.get("r") is None) or not row.get("reviews"):
        return None
    its = row["reviews"]
    h = its[0].get("horizon") or "swing"
    fired, ran, fired_ids, under = set(), set(), set(), set()
    for it in its:
        colours = it.get("colours") or {}
        fired |= {unit(f, h, colours.get(f)) for f in it.get("fired") or ()}
        fired_ids |= set(it.get("fired") or ())
        under |= _under(set(it.get("fired") or ()), combined)
        for f in it.get("ran") or ():
            #: I2 RAN WITHOUT FIRING: the « not fired » group of both its bands
            ran |= {unit(f, h, c) for c in ("red", "amber")} if f == "I2" else {unit(f, h)}
    ran = {u for u in ran if base(u) not in fired_ids and base(u) not in under}
    return {u for u in fired if base(u) not in under}, ran


def samples(rows, replays=(), combined=None) -> list:
    """EVERY SAMPLE OF ONE ACCOUNT: `{fired: {units}, ran: {units}, r, closed_ms, source}` — each reviewed trade with an R
    (`rows` the store's, `coach.join`), then each replayed original (`replays`: `{horizon, shown: [ids], colours, r,
    t_ms}`, an R only). `combined` the catalogue's (`{combined fact: [simple facts]}`): a simple fact under its combined
    fact fired in the same review counts in neither group (AD-106); None, every fact as fired."""
    out = []
    for row in rows or ():
        got = _groups(row, combined)
        if got is None:
            continue
        out.append({"fired": got[0], "ran": got[1], "r": _r(row["r"]), "closed_ms": int(row.get("closed_ms") or 0),
                    "source": "trade"})
    for rp in replays or ():
        if rp.get("r") is None:
            continue
        h = rp.get("horizon") or "swing"
        colours = rp.get("colours") or {}
        under = _under(set(rp.get("shown") or ()), combined)
        out.append({"fired": {unit(f, h, colours.get(f)) for f in rp.get("shown") or () if f not in under},
                    "ran": set(), "r": _r(rp["r"]), "closed_ms": int(rp.get("t_ms") or 0), "source": "replay"})
    return out


def _last_of(row: dict, u: str) -> dict:
    """ONE TRADE AS THE WEEK'S QUESTION SAYS IT (« Your last: SOL long, Feb 25, −1.0R », 99-pre-order-review-s5
    `metric/rows.py`): its coin, side, close, R (None without a stop: its net in dollars), and what the fact read at its
    reviewed entry that fired it, the unit's horizon first: `values`, `figures`, `left_kind`, `ticket` and that
    review's `horizon` (absent from an item kept before them: the question then says its former line)."""
    fid, h = base(u), horizon_of(u)
    its = [it for it in row.get("reviews") or () if fid in (it.get("fired") or ())]
    it = next((x for x in its if x.get("horizon") == h), its[0] if its else {})
    fact = (it.get("facts") or {}).get(fid) or {}
    side = str(row.get("side") or "").lower()
    return {"coin": row.get("coin"), "side": side if side in ("long", "short") else None,
            "closed_ms": int(row.get("closed_ms") or 0), "r": row.get("r"), "net": row.get("net"),
            "horizon": it.get("horizon"), "values": fact.get("values"), "figures": fact.get("figures"),
            "left_kind": fact.get("left_kind"), "ticket": it.get("ticket")}


def lasts(rows, combined=None) -> dict:
    """EACH UNIT'S LAST REAL TRADE WITH IT (`{unit: _last_of}`): the reviewed trades of one account in which it fired, as
    `samples` counts « with it », a trade without an R included (its net in dollars); never a replayed original (an
    order never sent is no trade of his)."""
    out: dict = {}
    for row in rows or ():
        got = _groups(row, combined, need_r=False)
        if got is None:
            continue
        for u in got[0]:
            closed = int(row.get("closed_ms") or 0)
            if u not in out or closed >= out[u]["closed_ms"]:
                out[u] = _last_of(row, u)
    return out


def latest(per_account: dict) -> dict:
    """The person's last trade per unit over his accounts' `lasts`."""
    out: dict = {}
    for got in per_account.values():
        for u, x in got.items():
            if u not in out or x["closed_ms"] > out[u]["closed_ms"]:
                out[u] = x
    return out


def in_unit(row, u: str, combined=None) -> bool:
    """ONE RECORD TRADE IN `u`'S « WITH IT » GROUP, as `samples` counts it (the journal's « Open journal » filter, AD-109)."""
    got = _groups(row, combined)
    return got is not None and u in got[0]


def fires_after(sample_list, u: str, after_ms: int) -> int:
    """`u`'s fires closed after `after_ms`: « May ask again after 30 more orders » (AD-104)."""
    return sum(1 for s in sample_list if u in s["fired"] and s["closed_ms"] > after_ms)


def observe(sample_list) -> dict:
    """`{unit: {n1, n0, mean1, mean0, diff, n, w1, w0, replays1, first_ms}}` of one account's samples; a unit without
    both groups has no diff. `w1`, `w0` each group's wins (R above 0: an unfilled replay, R 0, is never one), `replays1`
    the replayed originals in « with it », `first_ms` the earliest close of either group (AD-105)."""
    groups: dict = {}
    for s in sample_list:
        for u in s["fired"]:
            groups.setdefault(u, ([], []))[0].append(s)
        for u in s["ran"]:
            groups.setdefault(u, ([], []))[1].append(s)
    out = {}
    for u, (one, zero) in groups.items():
        n1, n0 = len(one), len(zero)
        m1 = sum((s["r"] for s in one), D(0)) / n1 if n1 else None
        m0 = sum((s["r"] for s in zero), D(0)) / n0 if n0 else None
        diff = m1 - m0 if n1 and n0 else None
        out[u] = {"n1": n1, "n0": n0, "mean1": m1, "mean0": m0, "diff": diff,
                  "n": D(n1 * n0) / D(n1 + n0) if n1 and n0 else D(0),
                  "w1": sum(1 for s in one if s["r"] > 0), "w0": sum(1 for s in zero if s["r"] > 0),
                  "replays1": sum(1 for s in one if s.get("source") == "replay"),
                  "first_ms": min(s["closed_ms"] for s in one + zero)}
    return out


def shrink(n: D, diff: "D | None", k: D = K) -> D:
    """(n × diff + k × 0) ÷ (n + k): the effect kept."""
    if diff is None or not n:
        return D(0)
    return n * diff / (n + k)


def combine(per_account: dict, k: D = K) -> dict:
    """THE PERSON'S EFFECTS from `{account: observe(...)}`: per unit the diffs weighted by each account's n, then shrunk;
    `{unit: {kept, diff, n, n1, n0, accounts: {account: {n1, n0, diff}}}}` (Decimals)."""
    units = {u for obs in per_account.values() for u in obs}
    out = {}
    for u in sorted(units):
        parts = {a: obs[u] for a, obs in per_account.items() if u in obs}
        n = sum((p["n"] for p in parts.values()), D(0))
        diff = sum((p["n"] * p["diff"] for p in parts.values() if p["diff"] is not None), D(0)) / n if n else None
        #: THE WINS, THE REPLAYS AND THE FIRST CLOSE ON THE SAME SAMPLES AS `n1` AND `n0` (every account), so that « Won
        #: w1/n1 with it, w0/n0 without » reads one sample (AD-105; review of 52cf52e9)
        firsts = [p["first_ms"] for p in parts.values() if p.get("first_ms") is not None]
        out[u] = {"kept": shrink(n, diff, k), "diff": diff, "n": n,
                  "n1": sum(p["n1"] for p in parts.values()), "n0": sum(p["n0"] for p in parts.values()),
                  "w1": sum(p.get("w1") or 0 for p in parts.values()), "w0": sum(p.get("w0") or 0 for p in parts.values()),
                  "replays1": sum(p.get("replays1") or 0 for p in parts.values()),
                  "first_ms": min(firsts) if firsts else None,
                  "accounts": {a: {"n1": p["n1"], "n0": p["n0"], "diff": p["diff"]} for a, p in parts.items()}}
    return out


def estimate_k(effects: dict, sigma2: D, current: D = K) -> D:
    """K BY EFRON AND MORRIS'S METHOD OF MOMENTS (PO-REQ-90): once `K_UNITS` units have `K_FIRES` fires each, τ² = the
    spread of their observed diffs less their mean sampling variance σ²/n, k = σ²/τ², held in [10, 30]; else `current`."""
    ready = [e for e in effects.values() if e["n1"] >= K_FIRES and e["diff"] is not None and e["n"]]
    if len(ready) < K_UNITS:
        return current
    mean = sum((e["diff"] for e in ready), D(0)) / len(ready)
    spread = sum(((e["diff"] - mean) ** 2 for e in ready), D(0)) / (len(ready) - 1)
    noise = sum((sigma2 / e["n"] for e in ready), D(0)) / len(ready)
    tau2 = spread - noise
    if tau2 <= 0:
        return K_MAX
    return min(K_MAX, max(K_MIN, sigma2 / tau2))


def plain(effects: dict) -> dict:
    """The effects as a version keeps them: strings to 0.0001 R, the counts as they are."""
    def s(x):
        return None if x is None else str(D(x).quantize(D("0.0001")))
    return {u: {"kept": s(e["kept"]), "diff": s(e["diff"]), "n": s(e["n"]), "n1": e["n1"], "n0": e["n0"],
                "w1": e.get("w1"), "w0": e.get("w0"), "replays1": e.get("replays1"), "first_ms": e.get("first_ms"),
                "accounts": {a: {"n1": p["n1"], "n0": p["n0"], "diff": s(p["diff"])} for a, p in e["accounts"].items()}}
            for u, e in effects.items()}
