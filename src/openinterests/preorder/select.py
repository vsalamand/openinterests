"""THE SELECTION INTO THREE ROWS (epic-pre-order-review, PRD 4.4 « The selection », steps 1 to 9; technical design 2.0.0,
S1.3; contract `selection`; step 10 from round 29, PRD 4.7): from every fact computed for the order as typed, at most
three rows under « Place order », one per family, reds on top, then the families' fixed order, then the status rows in
the free slots, then a reading on the order's side (C1), last and never alone. Every fired fact
not shown is returned with the step that dropped it (PO-REQ-58). Pure.

Rank (PO-REQ-12): red before amber, then the lower effect (the costlier on his trades; every effect is zero until the
loop's first night, S3), then the earlier row of the catalogue. The rank chooses which families take the slots, never
where a row sits (step 6)."""
from __future__ import annotations

from openinterests.preorder import catalogue as cat_mod

SHOWN = ("red", "amber")
COMBINED, REPEAT, ALREADY, FAMILY, THREE = "combined", "repeat", "already said", "family", "three"
ROWS = 3
#: THE FAMILIES NEVER « ALREADY SAID »: their count is new each time (PO-REQ-111)
ALWAYS = ("Your day", "Rules")


def _row(catalogue, fact: dict) -> dict:
    return catalogue.row(fact["id"], fact["horizon"]) or catalogue.any_row(fact["id"])


def _drawn(catalogue, fact: dict, side: str) -> dict:
    row = _row(catalogue, fact)
    left, right = catalogue.words(row, side, fact.get("figures"), left_kind=fact.get("left_kind"),
                                  right_kind=fact.get("right_kind"))
    return {"id": fact["id"], "left": left, "right": right, "colour": fact["colour"], "horizon": fact.get("horizon"),
            "levels": list(fact.get("levels") or ()),
            #: THE TRADE JOURNAL'S FILTER ITS PROOF OPENS (S3.6), never in the state's hash
            **({"link": fact["link"]} if fact.get("link") and right else {})}


def _status(catalogue, fid: str, figures: "dict | None" = None, side: str = "long") -> dict:
    left, right = catalogue.status(fid, figures, side)
    return {"id": fid, "left": left, "right": right, "colour": "white"}


def said_key(row: dict) -> tuple:
    """A ROW'S IDENTITY FOR THE NOVELTY STEP, PO-REQ-111's « same market, side and level »: its fact and horizon (D7
    intraday's 4h trend is not D7 swing's daily one), the order's side and the levels its proof names (a pool's key: a
    key level's price holds for the day, a pivot's key is its candle). Never its words: live figures drift between two
    sends (I7's multiple each hour, T2's « % along » on a market entry), and a drifted figure is still already said
    (review of db3bb20f). The limit, accepted: an amber said today with another figure, a moved stop's I1 among them,
    is not said again; its red still is."""
    return (row["id"], row.get("horizon"), row["side"], tuple(row.get("levels") or ()))


def select(facts: "list | None", catalogue, ranks: "dict | None" = None, *, side: str = "long",
           said: "list | None" = None) -> dict:
    """`{rows: [{id, left, right, colour, horizon, levels}], dropped: [{id, step}]}`. `facts`: `facts.evaluate`'s, or None while
    nothing is computed for the order as typed (« Checking… » alone, step 9). `ranks`: each fact's effect kept (S3),
    lower is costlier; none, every effect zero. `side`: the order's (« long », « short »), whose words the rows take.
    `said`: the flag rows already SAID today (since 00:00 UTC, Y1's day) on this market: the rows of the settled
    reviews of orders SENT, never what flickered on screen while an order was typed (S1.4 keeps them from the record
    of each sent order); each `{id, horizon, side, levels, left, right}`, a drawn row with the order's side. None,
    nothing said yet."""
    if facts is None:
        return {"rows": [_status(catalogue, cat_mod.CHECKING)], "dropped": []}
    def rank(f):
        row = _row(catalogue, f)
        #: THE EFFECT KEPT: `ranks` given (by id), else the person's version's, by its unit (S3, `coach.effects`)
        effect = ranks.get(f["id"], 0) if ranks is not None else catalogue.rank(
            f["id"], f.get("horizon"), (f.get("values") or {}).get("band"))
        return (0 if f["colour"] == "red" else 1, effect, row["order"])

    def family(f):
        return _row(catalogue, f)["family"]

    #: STEP 1: every fired fact red or amber at this version (a trace row is recorded only, a status row is no flag)
    flagged = [f for f in facts if f["fired"] and f["colour"] in SHOWN]
    dropped = []
    #: STEP 2: a simple fact under a combined one that fired, WHATEVER THE COMBINED FACT'S STATE, shown or trace: his
    #: answer on a combined fact changes its own line only, never brings back nor hides a simple one (adversarial
    #: review of #1792 c7225082); `coach.effects._groups` counts the same way
    fired_ids = {f["id"] for f in facts if f["fired"]}
    under = {s for c, simple in catalogue.combined.items() if c in fired_ids for s in simple}
    dropped += [{"id": f["id"], "step": COMBINED} for f in flagged if f["id"] in under]
    keep = [f for f in flagged if f["id"] not in under]
    #: STEP 3: a fact whose proof a tile or a ticket row of the page already states
    dropped += [{"id": f["id"], "step": REPEAT} for f in keep if f["id"] in catalogue.repeats]
    left = [f for f in keep if f["id"] not in catalogue.repeats]
    #: STEP 4, NOVELTY (PO-REQ-111): an amber fact already shown today on this market, side and level is « already
    #: said »; reds, Your day and Rules always show
    seen = {said_key(s) for s in said or ()}
    novel = []
    for f in left:
        if f["colour"] == "amber" and family(f) not in ALWAYS and said_key(dict(_drawn(catalogue, f, side),
                                                                                side=side)) in seen:
            dropped.append({"id": f["id"], "step": ALREADY})
        else:
            novel.append(f)
    left = novel
    #: STEP 5: one fact per family, its first by rank
    heads = {}
    for f in sorted(left, key=rank):
        fam = family(f)
        if fam in heads:
            dropped.append({"id": f["id"], "step": FAMILY})
        else:
            heads[fam] = f
    #: STEP 6: the first three families by rank
    chosen = sorted(heads.values(), key=rank)
    for f in chosen[ROWS:]:
        dropped.append({"id": f["id"], "step": THREE})
    chosen = chosen[:ROWS]
    #: STEP 7: reds first, then the families' fixed order
    chosen.sort(key=lambda f: (0 if f["colour"] == "red" else 1, catalogue.family_rank(family(f))))
    rows = [_drawn(catalogue, f, side) for f in chosen]
    #: STEP 8: the free slots, « Not read | <series> » first, then « No target | Path not checked »
    #: OF THE FACTS THIS VERSION CAN SHOW ONLY (the team's review, 2026-12-23): a series only recorded facts lack (the
    #: profile on a swing order) could add no row; it neither says « Not read » nor withholds the tick, the record alone
    #: keeps it. A row his answer brings back to shown counts again
    unread = []
    for f in facts:
        if f["applicable"] and not _row(catalogue, f).get("trace_only"):
            unread += [u for u in f.get("unread") or () if u not in unread]
    no_target = any(f["id"] == cat_mod.NO_TARGET and f["fired"] for f in facts)
    if unread and len(rows) < ROWS:
        rows.append(_status(catalogue, cat_mod.NOT_READ, {"series": ", ".join(unread)}))
    if no_target and len(rows) < ROWS:
        row = next(f for f in facts if f["id"] == cat_mod.NO_TARGET)
        drawn = _drawn(catalogue, row, side)
        rows.append({"id": drawn["id"], "left": drawn["left"], "right": drawn["right"], "colour": "white"})
    #: STEP 9: the tick, only when nothing fired at step 1, every applicable series is read and a target is set; facts
    #: fired but all dropped as repeats or as already said show no flag and no tick (a series not read still says so)
    if not flagged and not unread and not no_target:
        rows = [_status(catalogue, cat_mod.NOTHING, side=side)]
    #: STEP 10, A READING ON THE ORDER'S SIDE (C1; round 29, PRD 4.7 rules 3 and 4): white, always last, in the slot
    #: left free after « Not read » and « No target », only beside a flag or the tick; with no flag and no tick shown
    #: (status rows alone, or every flag already said) or no slot left: recorded only, its fact kept, never in `dropped`
    #: (information, not a flag: History's « Not shown » lists cut flags only)
    readings = [f for f in facts if f["fired"] and f["colour"] == "white" and f["id"] not in cat_mod.STATUS_IDS]
    beside = any(r["colour"] in SHOWN or r["id"] == cat_mod.NOTHING for r in rows)
    for f in sorted(readings, key=lambda f: _row(catalogue, f)["order"]):
        if beside and len(rows) < ROWS:
            rows.append(dict(_drawn(catalogue, f, side), colour="white"))
    return {"rows": rows, "dropped": dropped}
