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

IN VIEW (A1, §6, Q-TIE; the label is the page's to adjust): `in_view_last`, in view and published at the last close it
was alive (the last close kept for a living one, the close before its end for an ended one); `in_view_closes`, how many
closes it was. A position: `pending`, `unfilled`, `open`, or `exited` with its kind and its net R from
`theoretical.evaluate`, or « not evaluable » with its reason. Reads files only; decides nothing.
"""
from __future__ import annotations

from collections import Counter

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
    kept = hp.in_view(root)
    last_close = kept[-1]["close_ms"] if kept else None
    seen, at = Counter(), set()
    for line in kept:
        for coin, ident, _state, published in line.get("views") or ():
            if published:
                seen[ident] += 1
                at.add((ident, line["close_ms"]))
    for h in out.values():
        h["in_view_closes"] = seen.get(h["id"], 0)
        #: THE LAST 4h CLOSE IT WAS ALIVE AT: strictly before its end line — a 4h close's, or an hour's between two
        alive_last = (h["ended"]["close_ms"] - 1) // H4 * H4 if "ended" in h else last_close
        h["in_view_last"] = (h["id"], alive_last) in at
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
