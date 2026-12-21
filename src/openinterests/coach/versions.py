"""THE CATALOGUE'S VERSIONS WRITTEN BY THE NIGHT (epic-pre-order-review PO-REQ-91 to PO-REQ-94, PO-REQ-97; coach spine
AD-61; technical design 2.2.0, AD-78): the night moves weights, never words or rules.

A PERSON'S VERSION is the packaged version it is built on (`base`) with what his trades taught: `ranks` (each unit's
effect kept, the selection's order after the colour, PO-REQ-12), `colour` and `band_colours` on the Stop family's rows,
`thresholds` (the review's own, `<rule>@<horizon>`), `effects` (every unit with its samples), `k`, and `changes`, each
with its before, after, effect kept, samples and test. Named `<base>.<NNNN>`; written only when something changed.

WHAT IT NEVER DOES (PO-INV-3, PO-REQ-92, PO-REQ-94): remove a fact, change a word, move a row to or from trace, move a
tile's threshold, colour outside the Stop family, turn I2's red band amber, move the 0.25 ATR boundary. A shown fact
whose effect is 0 or above on 30 fires, or a trace row that costs, is a PROPOSAL for Vincent's words, never an act:
only his answer to the week's question moves that row, for its horizon (`decided`, technical design 2.6.0, AD-104).

THE COLOURS (PRD « What changes automatically »): the Stop family only; amber → red at 30 fires or more and −0.5 R or
lower; red → amber at 30 fires or more and above −0.35 R; I2 by its amber band only (`band_colours`), its red band fixed.

THE THRESHOLDS (PO-REQ-93): only `MOVABLE`, the review's own thresholds one recorded value of the fact compares alone;
one step a week per threshold and three a week at most, at most 4 steps from the packaged value; never to a value
firing on more than 40 % of the entries; kept only if the effect improves (its fired trades costlier) both before and
within the last 8 weeks (15 fires each), or on both accounts. Pure."""
from __future__ import annotations

import copy
from decimal import Decimal as D

from openinterests.coach import effects as fx
from openinterests.preorder import catalogue as cm

STOP_FAMILY = "Stop"
RED_FIRES, RED_AT, AMBER_ABOVE = 30, D("-0.5"), D("-0.35")
PROPOSE_FIRES = 30
#: THE REVIEW'S OWN THRESHOLDS THE NIGHT MAY MOVE: the rule's name (`preorder.rules`), the fact, the recorded value its
#: trigger compares alone (the drawn line's `values`), how it fires, its step
MOVABLE = {"I1_ATR_1H": {"fact": "I1", "value": "stop_atr_1h", "fires": "below", "step": D("0.25")}}
MAX_STEPS, STEPS_A_WEEK, MAX_FIRE_SHARE = 4, 3, D("0.4")
WEEK_MS = 7 * 86_400_000
PERIOD_MS, PERIOD_FIRES = 8 * WEEK_MS, 15
RANK_Q = D("0.01")


def write(person_dir, doc: dict) -> None:
    """THE VERSION WRITTEN, then served: `<person>/catalogue/<version>.json` (a record naming it is read again), then
    `current.json` replaced in one step. The only write of this module."""
    import json
    import os
    from pathlib import Path
    folder = Path(person_dir) / "catalogue"
    folder.mkdir(parents=True, exist_ok=True)
    #: A VERSION'S FILE IS NEVER REPLACED (records name it): its name taken already — a base served again after a
    #: rollback, a `current.json` unread one night —, the next free number of its base (adversarial review of b1193d08)
    while (folder / f"{doc['version']}.json").exists():
        doc["version"] = name(str(doc["version"]).rsplit(".", 1)[0], number(doc["version"]) + 1)
    text =json.dumps(doc, sort_keys=True, ensure_ascii=False, indent=1) + "\n"
    for target in (folder / f"{doc['version']}.json", folder / "current.json"):
        part = target.with_name(f".{target.name}.{os.getpid()}")
        part.write_text(text, encoding="utf-8")
        part.replace(target)


def current(person_dir) -> "dict | None":
    """The person's newest version, None before any (or unreadable)."""
    import json
    from pathlib import Path
    try:
        return json.loads((Path(person_dir) / "catalogue" / "current.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def name(base: str, n: int) -> str:
    return f"{base}.{n:04d}"


def number(version: "str | None") -> int:
    try:
        return int(str(version).rsplit(".", 1)[1])
    except (IndexError, ValueError):
        return 0


def _q(x) -> "str | None":
    return None if x is None else str(D(x).quantize(RANK_Q))


# -- the thresholds -------------------------------------------------------------------------------------------------------

def _fires(spec: dict, value: D, t: D) -> bool:
    return value < t if spec["fires"] == "below" else value >= t


def _kept(points, spec, t) -> "tuple[D, int]":
    one = [p["r"] for p in points if _fires(spec, p["value"], t)]
    zero = [p["r"] for p in points if not _fires(spec, p["value"], t)]
    if not one or not zero:
        return D(0), len(one)
    n = D(len(one) * len(zero)) / D(len(one) + len(zero))
    return fx.shrink(n, sum(one, D(0)) / len(one) - sum(zero, D(0)) / len(zero)), len(one)


def _better(halves, spec, now: D, new: D) -> bool:
    """`new` separates his trades better than `now` (its fired trades costlier) on each of two halves."""
    if len(halves) != 2:
        return False
    for half in halves:
        k_new, f_new = _kept(half, spec, new)
        k_now, _f = _kept(half, spec, now)
        if f_new < PERIOD_FIRES or not k_new < k_now:
            return False
    return True


def threshold_step(rule: str, horizon: str, points, *, now: D, packaged: D, now_ms: int,
                   moved_ms: "int | None") -> "dict | None":
    """ONE STEP OF `rule` FOR `horizon`, or None: `points` his reviewed trades with the fact's recorded value, `{value,
    r, closed_ms, account}`. A step is kept when it improves on both periods (before and within the last 8 weeks), else
    on both accounts; never beyond 4 steps from `packaged`, never past 40 % of the entries fired, once a week."""
    spec = MOVABLE[rule]
    if not points or (moved_ms is not None and now_ms - moved_ms < WEEK_MS):
        return None
    cut = now_ms - PERIOD_MS
    periods = [[p for p in points if p["closed_ms"] < cut], [p for p in points if p["closed_ms"] >= cut]]
    names = sorted({p["account"] for p in points})
    accounts = [[p for p in points if p["account"] == a] for a in names]
    best = None
    for new in (now - spec["step"], now + spec["step"]):
        if new <= 0 or abs(new - packaged) > MAX_STEPS * spec["step"]:
            continue
        if sum(1 for p in points if _fires(spec, p["value"], new)) > MAX_FIRE_SHARE * len(points):
            continue
        if not (_better(periods, spec, now, new) or _better(accounts, spec, now, new)):
            continue
        k_new, fires = _kept(points, spec, new)
        if best is None or k_new < best[1]:
            best = (new, k_new, fires)
    if best is None:
        return None
    return {"rule": rule, "horizon": horizon, "before": str(now), "after": str(best[0]), "kept": _q(best[1]),
            "n1": best[2], "of": len(points), "test": "both periods or both accounts"}


# -- the next version ------------------------------------------------------------------------------------------------------

def _carry(doc: dict, learned: dict) -> None:
    """What was learnt on this base carried onto the packaged rows: the Stop rows' colours and I2's band colours."""
    for row in doc["rows"]:
        if row.get("family") != STOP_FAMILY:
            continue
        old = next((r for r in learned.get("rows") or () if r["id"] == row["id"] and r["horizons"] == row["horizons"]),
                   None)
        if old is None:
            continue
        #: A COLOUR THE NIGHT MOVED, ONLY (amber or red): a row his answer put in trace carries nothing once the
        #: answer is changed (technical design 2.6.0, AD-104)
        if row["id"] != "I2" and not row.get("trace_only") and old.get("colour") in ("amber", "red"):
            row["colour"] = old["colour"]
        if old.get("band_colours"):
            row["band_colours"] = dict(old["band_colours"])


def _colour_moves(doc: dict, effects: dict) -> list:
    changes = []
    for row in doc["rows"]:
        if row.get("family") != STOP_FAMILY or row.get("trace_only") or row["colour"] not in ("amber", "red"):
            continue
        for h in list(row["horizons"]):
            i2 = row["id"] == "I2"
            u = fx.unit(row["id"], h, "amber") if i2 else fx.unit(row["id"], h)
            now = (row.get("band_colours") or {}).get("amber", "amber") if i2 else row["colour"]
            e = effects.get(u)
            if e is None or e["n1"] < RED_FIRES:
                continue
            new = "red" if now == "amber" and e["kept"] <= RED_AT else \
                "amber" if now == "red" and e["kept"] > AMBER_ABOVE else now
            if new == now:
                continue
            if i2:
                row.setdefault("band_colours", {})["amber"] = new
            else:
                row["colour"] = new
            changes.append({"kind": "colour", "unit": u, "before": now, "after": new, "kept": _q(e["kept"]),
                            "n1": e["n1"], "n0": e["n0"],
                            "test": f"{RED_FIRES} fires; red at {RED_AT}, amber above {AMBER_ABOVE}"})
    return changes


def _proposals(doc: dict, effects: dict, decided=None, fires_after=None, lasts=None) -> list:
    rows = {fx.unit(row["id"], h): row for row in doc["rows"] for h in row["horizons"]}
    out = []
    for u, e in sorted(effects.items()):
        row = rows.get(fx.unit(fx.base(u), fx.horizon_of(u)))
        #: AN EFFECT UNKNOWN (no trade where it ran without firing) is no proposal: never read as « does not cost »
        if row is None or e["n1"] < PROPOSE_FIRES or not e["n0"] or e["diff"] is None:
            continue
        #: A UNIT HIS ANSWER CAN MOVE ONLY (`catalogue.answerable`): I2's bands are fixed by design, never proposed
        if not cm.answerable(u):
            continue
        #: ANSWERED: ASKED AGAIN ONLY AFTER 30 MORE FIRES CLOSED SINCE HIS ANSWER (« May ask again after 30 more
        #: orders », technical design 2.6.0, AD-104), on the row as his answer left it
        if u in (decided or {}) and (fires_after or {}).get(u, 0) < PROPOSE_FIRES:
            continue
        #: WHAT THE QUESTION SAYS (technical design 2.6.0, AD-105): « Seen » the observed gap as served, never
        #: recomputed; the wins of each group; « since » the first sample's close
        said = {"diff": _q(e["diff"]), "w1": e.get("w1"), "w0": e.get("w0"), "since_ms": e.get("first_ms")}
        #: HIS LAST REAL TRADE WITH IT AND WHAT THE FACT READ ON IT (« Your last: SOL long, Feb 25, −1.0R »,
        #: 99-pre-order-review-s5 `metric/rows.py`, Vincent 2026-12-21: « oui je valide. »), when one is known
        if (lasts or {}).get(u):
            said["last"] = lasts[u]
        if row.get("trace_only") and e["kept"] < 0:
            out.append({"kind": "trace costs", "unit": u, "kept": _q(e["kept"]), "n1": e["n1"], "n0": e["n0"], **said})
        elif not row.get("trace_only") and row["colour"] in ("amber", "red") and e["kept"] >= 0:
            out.append({"kind": "to trace", "unit": u, "kept": _q(e["kept"]), "n1": e["n1"], "n0": e["n0"], **said})
    return out


#: A CANDIDATE'S STATES A VERSION CHANGES FOR (PO-REQ-97): promoted, or the shown fact's combined reading
#: (`coach.candidates`); one tried or passed is kept in the version, never a version of its own
CANDIDATE_MOVES = ("promoted", "combined")


def _candidate_moves(learned: dict, candidates) -> list:
    #: NO CANDIDATES GIVEN (the night's mining skipped or failed): none moved, the version's kept as they were — never
    #: « no longer tried » (review of 4d572ce1)
    if candidates is None:
        return []
    old ={c["id"]: c.get("state") for c in ((learned.get("candidates") or {}).get("candidates") or ())}
    out = []
    for c in (candidates or {}).get("candidates") or ():
        before = old.get(c["id"])
        if (c["state"] in CANDIDATE_MOVES or before in CANDIDATE_MOVES) and c["state"] != before:
            out.append({"kind": "candidate", "id": c["id"], "before": before, "after": c["state"], "kept": c["kept"],
                        "n1": c["n1"], "n0": c["n0"], "test": f"Benjamini-Hochberg at {candidates['q']} over "
                                                              f"{candidates['tried']} tried, p {c['p']}"})
    news = {c["id"] for c in (candidates or {}).get("candidates") or ()}
    for cid, before in old.items():
        if cid not in news and before in CANDIDATE_MOVES:
            out.append({"kind": "candidate", "id": cid, "before": before, "after": None, "kept": None, "n1": None,
                        "n0": None, "test": "no longer tried"})
    return out


def next_version(packaged: dict, current: "dict | None", effects: dict, *, now_ms: int, k: D = fx.K,
                 steps=(), candidates: "dict | None" = None, decided: "dict | None" = None,
                 fires_after: "dict | None" = None, lasts: "dict | None" = None) -> "tuple[dict | None, list]":
    """`(the next version, None when nothing changed; the proposals for Vincent's words)`. `packaged` the version the
    product serves (its document), `current` the person's newest (None: none yet; built on an older packaged version:
    a new base, nothing carried), `effects` the person's (`effects.combine`), `steps` the thresholds' (three at most),
    `candidates` the night's (`coach.candidates.mine`): kept in the version with `promoted`, a version when one is
    promoted or leaves that state. `decided` his answers to the week's question the night applies
    (`coach.decisions.applied`; None: the file unread, the version's own kept), `fires_after` each decided unit's
    fires closed since his answer (technical design 2.6.0, AD-104): a change of `decided` writes a version. `lasts`
    each unit's last real trade with it (`effects.lasts`), carried by its proposal as `last`."""
    base = packaged["version"]
    same_base = current is not None and current.get("base") == base
    learned = current if same_base else {}
    if decided is None:
        decided = dict((current or {}).get("decided") or {})
    doc = copy.deepcopy(packaged)
    cm.split_stop(doc)
    cm.split_decided(doc, decided)
    cm.apply_decided(doc, decided)
    _carry(doc, learned)
    changes = [] if same_base else [{"kind": "base", "before": (current or {}).get("base"), "after": base}]
    if decided != (learned.get("decided") or {}):
        changes.append({"kind": "decided", "before": learned.get("decided") or {}, "after": decided,
                        "test": "his answer to the week's question, recorded before the night's cut-off"})
    ranks = {u: _q(e["kept"]) for u, e in effects.items()}
    old_ranks = learned.get("ranks") or {}
    for u in sorted(set(ranks) | set(old_ranks)):
        if ranks.get(u) != old_ranks.get(u):
            e = effects.get(u) or {}
            changes.append({"kind": "rank", "unit": u, "before": old_ranks.get(u), "after": ranks.get(u),
                            "n1": e.get("n1"), "n0": e.get("n0")})
    changes += _colour_moves(doc, effects)
    thresholds = dict(learned.get("thresholds") or {})
    moved = dict(learned.get("thresholds_moved") or {})
    for s in list(steps or ())[:STEPS_A_WEEK]:
        key = f"{s['rule']}@{s['horizon']}"
        thresholds[key], moved[key] = s["after"], int(now_ms)
        changes.append(dict(s, kind="threshold"))
    changes += _candidate_moves(learned, candidates)
    proposals = _proposals(doc, effects, decided, fires_after, lasts)
    if not changes:
        return None, proposals
    n = number(current.get("version")) + 1 if same_base else 1
    kept = candidates if candidates is not None else learned.get("candidates")
    doc.update(version=name(base, n), base=base, at_ms=int(now_ms), k=str(k), ranks=ranks, thresholds=thresholds,
               decided=decided,
               thresholds_moved=moved, effects=fx.plain(effects), changes=changes, proposals=proposals,
               candidates=kept or {"tried": 0, "q": None, "candidates": []},
               promoted=[c["id"] for c in ((kept or {}).get("candidates") or ()) if c["state"] == "promoted"])
    return doc, proposals
