"""A MANUAL TRADE (manual trade process mandate §1.1, ratified by Vincent 2026-11-01): a record of the recommendations'
schema written by the trader's own gesture — `origin: "manual"`, no strategy, no version, nothing in the activation
register — kept APART under `recommendations/manual/`, as a wait is under `waiting/`, so that no reader of the
recommendations takes it for one: the Notifier never proposes it, no list counts it, it is never « Not taken ».

Its order goes through the common circuit as a recommendation's does — proposed under `MANUAL_KEY`
(`recommendations_telegram`), sealed « manual <id> », re-read at Confirm and at the send — in the CONTRACT'S FORM
(`ends: {contract: true, fails: []}`, the « no end » mark for its validity): ended by its events alone — Cancel, its
Target or its stop reached before the fill, the GO over, a Profile that no longer gives its sealed size —, never by
time, a version, a signal or a filter. Its risk is the Profile's max (`profile.attach`), never a strategy's fraction."""
from __future__ import annotations

import json
import os
import re
from datetime import datetime, timezone
from decimal import Decimal as D
from decimal import InvalidOperation
from pathlib import Path

from openinterests.research import recommendations as recs

ORIGIN = recs.MANUAL
#: AN IMMEDIATE ENTRY'S CAP (mandate §1.3): the existing immediate entry, at most 1 % beyond the price the trader saw
MARKET_CAP = D("0.01")
KINDS = ("market", "limit")


class Refused(ValueError):
    """A manual trade not written, and why — in the product's words."""


def is_manual(r) -> bool:
    return isinstance(r, dict) and r.get("origin") == ORIGIN


def folder(root) -> Path:
    return Path(root) / recs.DIR / recs.MANUAL


def read(root) -> list:
    d = folder(root)
    return [json.loads(p.read_text()) for p in sorted(d.glob("*.json"))] if d.exists() else []


def live(root, coin: str, approval_dir=None) -> "dict | None":
    """THE ONE MANUAL TRADE OF A MARKET still under way (mandate §1.7: one preparation per asset), or None: not
    cancelled, and its last attempt not ended in the trader's log."""
    return next((m for m in read(root) if m["instrument"] == coin and m["status"] == "open"
                 and not ended(root, approval_dir, m)), None)


def ended(root, approval_dir, m: dict) -> bool:
    """A MANUAL TRADE OVER (mandate §1.4): cancelled; or its last attempt ended in the trader's log — no trade, not
    filled, or its position closed. A preparation not yet approved is under way; without the approval folder, or a
    register unread, it is under way too — UNKNOWN IS NEVER « ENDED »."""
    if recs.revoked(root, m["id"]):
        return True
    if approval_dir is None:
        return False
    from openinterests.research import recommendations_telegram as rt
    from openinterests.research.machine.l4 import registry
    from openinterests.research.machine.l4.lifecycle import PROPOSEE
    from openinterests.research.momentum_breakout import trader
    try:
        lines = registry.read(Path(approval_dir) / rt.INTENTIONS)
        trades = registry.read(trader.paths(root)["trades"])
        if lines["verdict"] not in (registry.INTACT, registry.ABSENT) \
                or trades["verdict"] not in (registry.INTACT, registry.ABSENT):
            return False
        tries = [l["intention_id"] for l in lines.get("lines") or () if l.get("event") == PROPOSEE
                 and rt.is_manual(l) and rt.rec_id_of(l) == m["id"]]
        return bool(tries) and any(l.get("intention_id") == tries[-1] and l.get("event") in ("closed", "no_trade")
                                   for l in trades.get("lines") or ())
    except Exception:                                   # noqa: BLE001 — unread: under way
        return False


def _price(text, what: str) -> D:
    try:
        x = D(str(text))
    except (InvalidOperation, TypeError, ValueError):
        x = None
    if x is None or not x.is_finite() or x <= 0:
        raise Refused(f"the {what} is not a price")
    return x


def _iso(ms: int) -> str:
    return datetime.fromtimestamp(ms / 1000, timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")


def _text(x: D) -> str:
    return format(x.normalize(), "f")


def create(root, *, coin: str, direction: str, entry: dict, stop, target, now_ms: int,
           approval_dir=None) -> dict:
    """THE RECORD OF A MANUAL TRADE, written once: Long or Short; `entry` `{"kind": "market", "price": <the price
    seen>}` — at once, at most 1 % beyond it — or `{"kind": "limit", "price"}` — a limit resting at that exact price,
    one crossing the price accepted (A3); its stop and its Target at prices, on their sides of the entry; its Target a
    price level, fixed when the entry changes. Refused, nothing written."""
    from openinterests.research.activations import DIRECTIONS
    if direction not in DIRECTIONS:
        raise Refused(f"{direction} orders are not delivered")
    kind = (entry or {}).get("kind")
    if kind not in KINDS:
        raise Refused("the entry is Market or Limit")
    px, sl, tp = _price(entry.get("price"), "entry"), _price(stop, "stop"), _price(target, "Target")
    short = direction == "short"
    if (sl <= px) if short else (sl >= px):
        raise Refused(f"the stop {_text(sl)} is not {'above' if short else 'under'} the entry {_text(px)}")
    if (tp >= px) if short else (tp <= px):
        raise Refused(f"the Target {_text(tp)} is not {'under' if short else 'above'} the entry {_text(px)}")
    if live(root, coin, approval_dir) is not None:
        raise Refused(f"a manual trade on {coin} is already prepared")
    worst = (px * (1 - MARKET_CAP) if short else px * (1 + MARKET_CAP)) if kind == "market" else px
    m = {"schema": recs.SCHEMA, "origin": ORIGIN, "id": f"manual-{re.sub(r'[^A-Za-z0-9.-]', '-', coin)}-{now_ms}",
         "instrument": coin, "direction": direction, "status": "open", "issued_at": _iso(now_ms),
         "valid_until": _iso(recs.NO_END_MS), "valid_until_ms": recs.NO_END_MS,
         "entry": {"worst_entry": _text(worst), "reference_price": _text(px),
                   "how": (f"at most 1 % {'under' if short else 'over'} {_text(px)}" if kind == "market"
                           else f"a limit at {_text(px)}")},
         **({"order": {"kind": "limit", "price": _text(px)}} if kind == "limit" else {}),
         "stop": _text(sl), "target": {"price": _text(tp), "kind": "price"},
         "ends": {"contract": True, "fails": []}, "verdicts": [], "events": []}
    d = folder(root)
    d.mkdir(parents=True, exist_ok=True)
    tmp = d / f".{m['id']}.tmp"
    tmp.write_text(json.dumps(m, sort_keys=True, indent=1) + "\n")
    os.replace(tmp, d / f"{m['id']}.json")
    return m
