"""THE SELECTION INTO THREE ROWS (epic-pre-order-review, PRD 4.3 « The selection », steps 1 to 8; technical design 2.0.0,
S1.3; contract `selection`): from every fact computed for the order as typed, at most three rows under « Place order »,
one per family, reds on top, then the families' fixed order, then the status rows in the free slots. Every fired fact
not shown is returned with the step that dropped it (PO-REQ-58). Pure.

Rank (PO-REQ-12): red before amber, then the lower effect (the costlier on his trades; every effect is zero until the
loop's first night, S3), then the earlier row of the catalogue. The rank chooses which families take the slots, never
where a row sits (step 6)."""
from __future__ import annotations

from openinterests.preorder import catalogue as cat_mod

SHOWN = ("red", "amber")
COMBINED, REPEAT, FAMILY, THREE = "combined", "repeat", "family", "three"
ROWS = 3


def _row(catalogue, fact: dict) -> dict:
    return catalogue.row(fact["id"], fact["horizon"]) or catalogue.any_row(fact["id"])


def _drawn(catalogue, fact: dict, side: str) -> dict:
    row = _row(catalogue, fact)
    left, right = catalogue.words(row, side, fact.get("figures"), left_kind=fact.get("left_kind"))
    return {"id": fact["id"], "left": left, "right": right, "colour": fact["colour"]}


def _status(catalogue, fid: str, figures: "dict | None" = None) -> dict:
    left, right = catalogue.status(fid, figures)
    return {"id": fid, "left": left, "right": right, "colour": "white"}


def select(facts: "list | None", catalogue, ranks: "dict | None" = None, *, side: str = "long") -> dict:
    """`{rows: [{id, left, right, colour}], dropped: [{id, step}]}`. `facts`: `facts.evaluate`'s, or None while nothing
    is computed for the order as typed (« Checking… » alone, step 8). `ranks`: each fact's effect kept (S3), lower is
    costlier; none, every effect zero. `side`: the order's (« long », « short »), whose words the rows take."""
    if facts is None:
        return {"rows": [_status(catalogue, cat_mod.CHECKING)], "dropped": []}
    ranks = ranks or {}

    def rank(f):
        row = _row(catalogue, f)
        return (0 if f["colour"] == "red" else 1, ranks.get(f["id"], 0), row["order"])

    def family(f):
        return _row(catalogue, f)["family"]

    #: STEP 1: every fired fact red or amber at this version (a trace row is recorded only, a status row is no flag)
    flagged = [f for f in facts if f["fired"] and f["colour"] in SHOWN]
    dropped = []
    #: STEP 2: a simple fact under a combined one that fired
    fired_ids = {f["id"] for f in flagged}
    under = {s for c, simple in catalogue.combined.items() if c in fired_ids for s in simple}
    dropped += [{"id": f["id"], "step": COMBINED} for f in flagged if f["id"] in under]
    keep = [f for f in flagged if f["id"] not in under]
    #: STEP 3: a fact whose proof a tile or a ticket row of the page already states
    dropped += [{"id": f["id"], "step": REPEAT} for f in keep if f["id"] in catalogue.repeats]
    left = [f for f in keep if f["id"] not in catalogue.repeats]
    #: STEP 4: one fact per family, its first by rank
    heads = {}
    for f in sorted(left, key=rank):
        fam = family(f)
        if fam in heads:
            dropped.append({"id": f["id"], "step": FAMILY})
        else:
            heads[fam] = f
    #: STEP 5: the first three families by rank
    chosen = sorted(heads.values(), key=rank)
    for f in chosen[ROWS:]:
        dropped.append({"id": f["id"], "step": THREE})
    chosen = chosen[:ROWS]
    #: STEP 6: reds first, then the families' fixed order
    chosen.sort(key=lambda f: (0 if f["colour"] == "red" else 1, catalogue.family_rank(family(f))))
    rows = [_drawn(catalogue, f, side) for f in chosen]
    #: STEP 7: the free slots, « Not read | <series> » first, then « No target | Path not checked »
    unread = []
    for f in facts:
        if f["applicable"]:
            unread += [u for u in f.get("unread") or () if u not in unread]
    no_target = any(f["id"] == cat_mod.NO_TARGET and f["fired"] for f in facts)
    if unread and len(rows) < ROWS:
        rows.append(_status(catalogue, cat_mod.NOT_READ, {"series": ", ".join(unread)}))
    if no_target and len(rows) < ROWS:
        row = next(f for f in facts if f["id"] == cat_mod.NO_TARGET)
        rows.append(dict(_drawn(catalogue, row, side), colour="white"))
    #: STEP 8: the tick, only when nothing fired at step 1, every applicable series is read and a target is set; facts
    #: fired but all dropped as repeats show nothing at all
    if not flagged and not unread and not no_target:
        rows = [_status(catalogue, cat_mod.NOTHING)]
    return {"rows": rows, "dropped": dropped}
