"""THE HYPOTHESIS REGISTRY, READ BACK — what the Admin's registry and a hypothesis's page show (framing
`openinterests-reviews/77-trade-like-a-machine/v2/build/A1/README.md`, validated by Vincent on 2026-11-30, night:
« Registre Admin et page individuelle d'une hypothèse : GO »; `81-trading-intelligence/SPEC-HYPOTHESES.md` §4, « Mémoire
minimale »). The same folding as the mockups' (`A1/registry_a1.py`), on the system registry the passes write
(`ideas/registry.py`, `ideas/hypotheses_pass.py`), never on a replay.

Each hypothesis with the lines the engine wrote for it (born, ready, ended; its theoretical position's filled,
unfilled, exited and end), the version and sha256 they carry, and its state:
- `watching`: born, neither confirmed nor ended;
- `ready`: confirmed and not ended — with its execution state at the last close or hour the passes judged (the views'
  `execution`; constructor's reading Q-CURRENT-PRICE), « not read » when no view carries it, never « executable »;
- `ended`, with the reason the engine wrote.

TWO SELECTION STATUSES, NEVER ONE FOR THE OTHER (O71, Vincent, 2026-11-30, night; kept per 4h close by the pass,
`hypotheses_pass.selection_line`):
- RETAINED (`retained_closes`): the 4h closes at which the engine retained it for its market (`hypotheses.view`: the
  market's living Ready, else its trigger nearest the price) — a held universe's (Stocks, Indices) included;
- SHOWN ON THE HOME (`on_home_closes`): the 4h closes at which it was in the Home's selection (`hypotheses.home`:
  every Ready of a publishable universe, then the first five Watching of the one ranking). Shown implies retained at
  that close; retained never implies shown.
For each, `<status>_at_last_close`: whether it held at `last_alive_close` (None when that close has no line — left
incomplete — or a living one was born after the last line kept: unknown, never « not retained »), THE LAST 4h CLOSE THE HYPOTHESIS WAS ALIVE AT
— the last close kept for a living one; for an ended one the last 4h close strictly before its end line (the close
before a 4h close's end, the close of its block for an end written in an hour). Between two 4h closes the Home follows
the hourly pass (a Ready ended in an hour leaves it then); the history counts 4h closes only. A position: `pending`, `unfilled`, `open`, or `exited` with its kind and its net R from
`theoretical.evaluate`, or « not evaluable » with its reason. Reads files only; decides nothing.
"""
from __future__ import annotations

from . import hypotheses as hx
from . import hypotheses_pass as hp
from . import registry

H, H4 = hx.H, hx.H4
STATES = (hx.WATCHING, hx.READY, hx.ENDED)


def hypotheses(root, *, system_id: str = hx.SYSTEM) -> dict:
    """`{identity: hypothesis}` in birth order, from the registry, the views written last and the in-view lines kept."""
    out = {}
    for x in registry.read(root, system_id):
        hid = x.get("hypothesis") if isinstance(x, dict) else None
        if hid is None:
            continue
        if x.get("kind") == hx.KIND and x.get("event") == hx.BORN:
            out[hid] = {"id": hid, "coin": x["coin"], "side": x["side"], "scenario": x["scenario"],
                        "configuration": x.get("configuration"), "level": x.get("level"),
                        "invalidation": x.get("invalidation"), "objective": x.get("objective"),
                        "objective_kind": x.get("objective_kind"), "contacts": x.get("contacts") or [],
                        "first_contact": x.get("first_contact_ms"), "born": x["close_ms"],
                        "system_id": x["system_id"], "version": x["version"], "sha256": x["sha256"], "lines": []}
        h = out.get(hid)
        if h is None:
            continue                                     # a line before its birth line: never shown alone
        h["lines"].append(x)
        if x.get("kind") == hx.KIND and x.get("event") == hx.CONFIRMED:
            h["ready"] = {"close_ms": x["close_ms"], "published_ms": x.get("published_ms"), "plan": x.get("plan"),
                          "publishable": x.get("publishable"), "held": x.get("held")}
        elif x.get("kind") == hx.KIND and x.get("event") == hx.END:
            h["ended"] = {"close_ms": x["close_ms"], "at": int(x.get("ended_ms") or x["close_ms"]),
                          "reason": x["reason"], "state": x.get("state"), "taken_by": x.get("taken_by")}
        elif x.get("kind") == "signal":
            h["universe"] = x.get("universe")
        elif x.get("kind") == "step" and x.get("event") == "filled":
            h["position"] = {"status": "open", "fill_price": x["fill_price"], "fill_hour_t": x["fill_hour_t"]}
        elif x.get("kind") == "unfilled":
            h["position"] = {"status": "unfilled"}
        elif x.get("kind") == "step" and x.get("event") == "exited" and "position" in h:
            h["position"].update(status="exited", exit_kind=x["exit_kind"], exit_price=x["exit_price"],
                                 exit_at=int(x["exit_hour_t"]) + H)
        elif x.get("kind") == "end" and "position" in h:
            h["position"].update(evaluated=x.get("event") == "end", net_r=x.get("net_r"), gross_r=x.get("gross_r"),
                                 fees_r=x.get("fees_r"), funding_r=x.get("funding_r"), not_evaluable=x.get("reason"))
    doc = hp.views_doc(root) or {}
    executions = {v.get("identity"): v.get("execution") for v in doc.get("views") or ()}
    kept = hp.selections(root)
    last_close = kept[-1]["close_ms"] if kept else None
    retained, shown = {}, {}
    recorded = {line["close_ms"] for line in kept}
    for line in kept:
        for _coin, ident, _state, _published in line.get("retained") or ():
            retained.setdefault(ident, []).append(line["close_ms"])
        for ident in line.get("on_home") or ():
            shown.setdefault(ident, []).append(line["close_ms"])
    for h in out.values():
        #: THE LAST 4h CLOSE IT WAS ALIVE AT: strictly before its end line — a 4h close's, or an hour's between two
        #: — for a living one the last close kept, unless it was born after it (then unknown, never a close before)
        if "ended" in h:
            last = (h["ended"]["close_ms"] - 1) // H4 * H4
        else:
            last = last_close if last_close is not None and last_close >= h["born"] else None
        h["last_alive_close"] = last
        h["retained_closes"] = [c for c in retained.get(h["id"], []) if last is None or c <= last]
        h["on_home_closes"] = [c for c in shown.get(h["id"], []) if last is None or c <= last]
        #: A CLOSE WITHOUT ITS LINE (left incomplete) IS UNKNOWN, NEVER « NOT RETAINED » (review of efd2bb49): None
        known = last is not None and last in recorded
        h["retained_at_last_close"] = (last in h["retained_closes"]) if known else None
        h["on_home_at_last_close"] = (last in h["on_home_closes"]) if known else None
        if "ready" in h and h["ready"]["publishable"] and h.get("universe") not in hp.PUBLISHED_UNIVERSES:
            #: O68: the V1 perimeter narrows what the rules file published, here as on the Home and at the send
            h["ready"] = dict(h["ready"], publishable=False,
                              held=f"{h.get('universe')}: outside the V1 published perimeter (O68)")
        if "ready" in h and "position" not in h:
            h["position"] = {"status": "pending"}
        if "ended" in h:
            h["state"] = hx.ENDED
        elif "ready" in h:
            h["state"] = hx.READY
            h["execution"] = executions.get(h["id"]) or {"state": hx.NOT_READ, "toward": None,
                                                         "why": "no view carries it"}
        else:
            h["state"] = hx.WATCHING
        h["last"] = max(int(x["close_ms"]) for x in h["lines"])
    return out


def counts(hyps: dict, *, since_ms: int) -> dict:
    """The explorer's cards (A1): Watching now; Ready living and how many in zone; ended since `since_ms`."""
    living = [h for h in hyps.values() if h["state"] == hx.READY]
    return {"watching": sum(h["state"] == hx.WATCHING for h in hyps.values()),
            "ready": len(living),
            "ready_in_zone": sum((h.get("execution") or {}).get("state") == hx.EXECUTABLE for h in living),
            "ended": sum(h["state"] == hx.ENDED and h["ended"]["at"] >= since_ms for h in hyps.values())}


def explorer(hyps: dict) -> list:
    """The explorer's rows, sorted by their last registry line, latest first (A1: « Last UTC ▾ », and nothing else)."""
    return sorted(hyps.values(), key=lambda h: (-h["last"], h["id"]))
