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


def samples(rows, replays=()) -> list:
    """EVERY SAMPLE OF ONE ACCOUNT: `{fired: {units}, ran: {units}, r, closed_ms, source}` — each reviewed trade with an R
    (`rows` the store's, `coach.join`), then each replayed original (`replays`: `{horizon, shown: [ids], colours, r,
    t_ms}`, an R only)."""
    out = []
    for row in rows or ():
        if row.get("review") != "reviewed" or row.get("r") is None or not row.get("reviews"):
            continue
        its = row["reviews"]
        h = its[0].get("horizon") or "swing"
        fired, ran, fired_ids = set(), set(), set()
        for it in its:
            colours = it.get("colours") or {}
            fired |= {unit(f, h, colours.get(f)) for f in it.get("fired") or ()}
            fired_ids |= set(it.get("fired") or ())
            for f in it.get("ran") or ():
                #: I2 RAN WITHOUT FIRING: the « not fired » group of both its bands
                ran |= {unit(f, h, c) for c in ("red", "amber")} if f == "I2" else {unit(f, h)}
        ran = {u for u in ran if base(u) not in fired_ids}
        out.append({"fired": fired, "ran": ran, "r": _r(row["r"]), "closed_ms": int(row.get("closed_ms") or 0),
                    "source": "trade"})
    for rp in replays or ():
        if rp.get("r") is None:
            continue
        h = rp.get("horizon") or "swing"
        colours = rp.get("colours") or {}
        out.append({"fired": {unit(f, h, colours.get(f)) for f in rp.get("shown") or ()}, "ran": set(),
                    "r": _r(rp["r"]), "closed_ms": int(rp.get("t_ms") or 0), "source": "replay"})
    return out


def observe(sample_list) -> dict:
    """`{unit: {n1, n0, mean1, mean0, diff, n}}` of one account's samples; a unit without both groups has no diff."""
    groups: dict = {}
    for s in sample_list:
        for u in s["fired"]:
            groups.setdefault(u, ([], []))[0].append(s["r"])
        for u in s["ran"]:
            groups.setdefault(u, ([], []))[1].append(s["r"])
    out = {}
    for u, (one, zero) in groups.items():
        n1, n0 = len(one), len(zero)
        m1 = sum(one, D(0)) / n1 if n1 else None
        m0 = sum(zero, D(0)) / n0 if n0 else None
        diff = m1 - m0 if n1 and n0 else None
        out[u] = {"n1": n1, "n0": n0, "mean1": m1, "mean0": m0, "diff": diff,
                  "n": D(n1 * n0) / D(n1 + n0) if n1 and n0 else D(0)}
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
        out[u] = {"kept": shrink(n, diff, k), "diff": diff, "n": n,
                  "n1": sum(p["n1"] for p in parts.values()), "n0": sum(p["n0"] for p in parts.values()),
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
                "accounts": {a: {"n1": p["n1"], "n0": p["n0"], "diff": s(p["diff"])} for a, p in e["accounts"].items()}}
            for u, e in effects.items()}
