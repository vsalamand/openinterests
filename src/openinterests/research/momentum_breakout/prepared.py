"""A PREPARED ENTRY'S STATE, READ (Mainnet readiness plan, M3, lot P4; restitution 35 §3): ONE reading for the trade
page's panel (`web_decide.Desk`) and Positions › Orders — each state from a fact read, never deduced from an absence:

- PREPARED — authorised, nothing sent (B and C before their trigger): nothing on the exchange;
- SENDING — sent, the exchange's acknowledgement not read yet;
- RESTING — the acknowledgement read, nothing filled (A from Confirm, C from its placing);
- PARTLY — fills read, the rest resting;
- CANCELLED — revoked before anything was sent, or the order read ended without a fill, its reason kept;
- None — not a prepared entry, not approved, or its entry ended filled: the position's own view.

Its one deadline: a wait's end before its trigger; once placed, A's validity, C's rest from its placing."""
from __future__ import annotations

import json
from decimal import Decimal as D
from pathlib import Path

PREPARED, SENDING, RESTING, PARTLY, CANCELLED = "prepared", "sending", "resting", "partly", "cancelled"


def _ms(iso) -> "int | None":
    from datetime import datetime
    try:
        return int(datetime.fromisoformat(str(iso).replace("Z", "+00:00")).timestamp() * 1000)
    except ValueError:
        return None


def approved(approval_dir, ident: str) -> bool:
    from ..machine.l4 import registry
    from . import trader
    lines = registry.read(Path(approval_dir) / trader.DECISIONS).get("lines") or ()
    last = [l for l in lines if l.get("intention_id") == ident and l.get("event") in ("approuvée", "refusée")]
    return bool(last) and last[-1]["event"] == "approuvée"


def state(root, approval_dir, f, proposition) -> "dict | None":
    from openinterests.research import recommendations as recs
    from openinterests.research import recommendations_telegram as rt
    from . import market, trader
    if not proposition or not proposition.get("tif") or not approved(approval_dir, proposition["intention_id"]):
        return None
    root, ident = Path(root), proposition["intention_id"]
    log = [l for l in market.read_lines(trader.paths(root)["trades"]) if l.get("intention_id") == ident]
    kinds = lambda k: [l for l in log if l.get("event") == k]              # noqa: E731
    sent, fills, ends = kinds("sent"), kinds("entry"), kinds("entry_cancel") + kinds("closed")
    rec_id = rt.rec_id_of(proposition) if rt.is_recommendation(proposition) else None
    revoked = recs.revoked(root, rec_id) if rec_id else None
    qty, px = D(str(proposition["quantity"])), D(str(proposition["limit_px"]))
    out = {"qty": qty, "px": px, "filled": D(0), "why": None, "cancelling": False, "until_ms": None,
           "send_after": proposition.get("send_after"), "rec_id": rec_id}
    if not sent:
        if revoked or kinds("no_trade"):
            return dict(out, state=CANCELLED, why=revoked or kinds("no_trade")[-1]["why"], placed=False)
        return dict(out, state=PREPARED, until_ms=_ms(f["signal_expires_at"]))
    filled = D(fills[-1]["filled"]) if fills else D(0)
    out["filled"], out["placed"] = filled, True
    if ends and filled == 0:
        return dict(out, state=CANCELLED, why=(kinds("entry_cancel") or [{}])[-1].get("why") or "not filled")
    if f["execution"]["state"] == "declared":
        return None
    until = _ms(proposition.get("not_after"))
    if proposition.get("send_after") and rec_id:
        try:
            until = int(sent[0]["at_ms"]) + int(json.loads(recs.path_of(root, rec_id).read_text())["order"]["rests_ms"])
        except (OSError, ValueError, KeyError, TypeError):
            until = None                                # unread: no deadline said, never a guessed one
    out.update(until_ms=until, cancelling=bool(revoked or kinds("entry_cancel")))
    if filled > 0:
        return dict(out, state=PARTLY)
    journal = market.read_lines(trader.paths(root)["journal"])
    acked = any(l.get("event") == "ack" and l.get("cloid") == proposition["cloid"] for l in journal)
    return dict(out, state=RESTING if acked else SENDING)


def orders(root, approval_dir, fiches) -> list:
    """POSITIONS › ORDERS (M3, lot P4): each prepared entry authorised and not ended — prepared, sending, resting,
    partly filled —, with its fiche and its confirmed figures' margin; in the trades' order."""
    from ..machine.l4 import registry
    from . import quotes
    if not approval_dir:
        return []
    lines = registry.read(Path(approval_dir) / "intentions.jsonl").get("lines") or ()
    props = {l["intention_id"]: l for l in lines if l.get("event") == "proposée"}
    out = []
    for f in fiches:
        ident = (f.get("approval") or {}).get("intention_id")
        s = state(root, approval_dir, f, props.get(ident)) if ident else None
        if s is None or s["state"] == CANCELLED:
            continue
        q = quotes.last(approval_dir, ident, quotes.CONFIRMED)
        margin = (D(str(q["notional_usd"])) / D(str(q["leverage"]))) if q and q.get("leverage") else None
        out.append(dict(s, fiche=f, margin=margin))
    return out
