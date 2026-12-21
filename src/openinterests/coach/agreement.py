"""THE REVIEW'S AGREEMENT WITH SPOTTING, OVER A WINDOW (epic-pre-order-review, PRD 4.5 « The spotting link »,
PO-REQ-98, PO-REQ-99, PO-REQ-102, PO-REQ-103; technical design 2.4.0, AD-89, AD-90; contract `agreement`).

From the window's spotted events and their typical orders' lines (`spotting.store.events_in`, `typical_in`, written by
spotting's run at each close, S4.1), never from his trades:
- per kind (`reclaim`, `break_hold`, and a funding flip's sides apart, `flip, long` and `flip, short`) and per fact,
  the typical orders reviewed, fired and shown, with their shares over the reviewed ones;
- each flagged typical order listed with its event and the facts it showed: a disagreement to correct;
- the digest's line, « Spotting: n alerts, m would have shown a row, k of them <title> »: n the events, m those with a
  reviewed typical order flagged, r those with one not reviewed.

No R, no net, no outcome, no price: the lines hold none and nothing here computes one (PO-REQ-101, PO-REQ-104). Pure."""
from __future__ import annotations

from collections import Counter

from openinterests.spotting import detect
from openinterests.spotting import typical

V = 1
FLAGS = ("red", "amber")
#: THE SIDES THE BUTTON'S TABLE GIVES NO ORDER: no order to review, never « not reviewed »
NO_ORDER = (typical.NO_STOP_LEVEL, typical.STOP_PASSED)
KINDS = (detect.RECLAIM, detect.BREAK_HOLD, "flip, long", "flip, short")


def kind_of(event: dict, side: str) -> str:
    """The table's kind: a level event's own; a funding flip's side apart, never merged (PO-REQ-99)."""
    return f"flip, {side}" if event["kind"] == detect.FUNDING_FLIP else event["kind"]


def _share(n: int, of: int) -> "float | None":
    return round(n / of, 3) if of else None


def shares(events, lines, start_ms: int, end_ms: int, catalogue) -> dict:
    """THE WINDOW'S AGREEMENT (AD-89, AD-90): the events whose close is in [start_ms, end_ms) and their typical orders'
    lines; `catalogue` gives the facts' order and titles (the tie between two facts, the line's title)."""
    from openinterests.coach import week
    by = {(x.get("event_id"), x.get("side")): x for x in lines}
    kinds = {k: {"orders": 0, "no_order": 0, "reviewed": 0, "not_reviewed": 0, "would_show": 0, "facts": {},
                 "unread": Counter()} for k in KINDS}
    doc = {"v": V, "start_ms": int(start_ms), "end_ms": int(end_ms), "events": 0, "orders": 0, "no_order": 0,
           "reviewed": 0, "not_reviewed": 0, "would_show": 0, "kinds": kinds, "disagreements": [], "top": None}
    on: Counter = Counter()
    for e in sorted(events, key=lambda x: (int(x["close_ms"]), x["id"])):
        if not start_ms <= int(e["close_ms"]) < end_ms:
            continue
        doc["events"] += 1
        flagged, unreviewed, showed = False, False, set()
        for side in typical.sides(e):
            k = kinds[kind_of(e, side)]
            x = by.get((e["id"], side))
            skipped = None if x is None else x.get("skipped")
            if skipped is not None and skipped.split(":")[0] in NO_ORDER:
                doc["no_order"] += 1
                k["no_order"] += 1
                continue
            doc["orders"] += 1
            k["orders"] += 1
            #: THE FACTS IT DID NOT READ (a series past the review's bound, adversarial review of #1801): A REVIEW THAT
            #: SHOWED NOTHING WITH ONE OF THEM UNREAD IS NOT REVIEWED — nothing says the unread fact would not have shown
            #: a row; one that showed a row is reviewed, the rows it showed read; each fact's shares only over the
            #: reviews that read it
            unread = {f["id"] for f in (x or {}).get("facts") or () if f.get("unread")}
            if x is None or skipped is not None or (unread and not x.get("flagged")):
                unreviewed = True
                k["not_reviewed"] += 1
                continue
            doc["reviewed"] += 1
            k["reviewed"] += 1
            k["unread"].update(unread)
            shown = [r["id"] for r in x.get("shown") or () if r.get("colour") in FLAGS]
            for fid in {f["id"] for f in x.get("facts") or () if f.get("fired")}:
                k["facts"].setdefault(fid, {"fired": 0, "shown": 0})["fired"] += 1
            for fid in set(shown):
                k["facts"].setdefault(fid, {"fired": 0, "shown": 0})["shown"] += 1
            if x.get("flagged"):
                flagged = True
                k["would_show"] += 1
                showed |= set(shown)
                doc["disagreements"].append({"event_id": e["id"], "coin": e["coin"], "kind": e["kind"],
                                             "close_ms": int(e["close_ms"]), "side": side, "shown": shown})
        doc["would_show"] += flagged
        doc["not_reviewed"] += unreviewed
        on.update(showed)
    for k in kinds.values():
        unread = k.pop("unread")
        k["facts"] = {fid: dict(f, fired_share=_share(f["fired"], k["reviewed"] - unread[fid]),
                                shown_share=_share(f["shown"], k["reviewed"] - unread[fid]))
                      for fid, f in sorted(k["facts"].items())}
    if on:
        order = {fid: i for i, fid in enumerate(catalogue.ids)}
        fid = min(on, key=lambda f: (-on[f], order.get(f, len(order)), f))
        rows = {r["id"]: r for r in catalogue.doc.get("rows") or ()}
        doc["top"] = {"id": fid, "title": week._title(rows[fid]) if fid in rows else fid, "events": on[fid]}
    doc["line"] = line(doc)
    return doc


def line(doc: dict) -> str:
    """THE DIGEST'S LINE (AD-90), the S3 team review's words: « Spotting: 71 alerts, 9 would have shown a row, 6 of
    them Shorts piling in »; « , r not reviewed » when some were not; no « of them » when none would have shown."""
    n, m, r = doc["events"], doc["would_show"], doc["not_reviewed"]
    out = f"Spotting: {n} alert{'' if n == 1 else 's'}, {m} would have shown a row"
    if m and doc.get("top"):
        out += f", {doc['top']['events']} of them {doc['top']['title']}"
    if r:
        out += f", {r} not reviewed"
    return out
