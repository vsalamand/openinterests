"""AN IDEA DEAD BEFORE THE SEND (framing 61 §5.3, « Idée morte avant l'envoi »; lot 5a part C, Vincent 2026-11-14).

A trade born from an idea (its origin recorded its end, its Stop and Target and its network, §5.2) is refused at Confirm,
and nothing is sent at the trader's last validation, when the idea has ended: its validity end passed, or the price
touched its ORIGINAL Stop or Target at any instant since the signal close. Seen on the idea's own prices: the 1h candles
closed up to the last closed hour, then the 1m candles closed since, then the mark now — one read of each per Confirm or
per send attempt, counted in the shared read budget, never waited on. A crossing seen is written once in the trade's
events and never revived. Unread, late, or a gap: refused, never assumed fine — Confirm asks again, the trader tries
again at its next cycle while the idea lasts. WRITTEN LIMIT: the minute not yet closed is
seen only through the mark. A free trade, and a record from before the rule (no levels), are never judged here."""
from __future__ import annotations

import re
import time
from decimal import Decimal as D

from openinterests.ideas import recommendations as recs
from openinterests.market import candles as cd
from openinterests.execution import network
from openinterests.app import ui

H, M = cd.INTERVAL_MS["1h"], cd.INTERVAL_MS["1m"]
DEAD = "idea_dead"
UNREAD = "the idea's prices could not be read in time — try again"
#: ONE READ'S TIMEOUT AND THE WHOLE GUARD'S DEADLINE, in seconds (Codex, 2026-11-14)
READ_S, DEADLINE_S = 3.0, 5.0


def _when(ms: int, now_ms: int) -> str:
    return re.sub(r"<[^>]+>", "", ui.until(ms, now_ms))


def _said(hit: dict, now_ms: int) -> str:
    return f"the idea's {'stop' if hit['reason'] == 'stop' else 'Target'} was touched at {_when(hit['at_ms'], now_ms)}"


def ended(plan: dict, now_ms: int) -> "str | None":
    """The idea's validity end passed at `now_ms`, said; None — and never for a plan without an idea's end."""
    end = plan.get("idea_end_ms")
    return f"the idea ended at {_when(end, now_ms)}" if end is not None and now_ms >= end else None


def why(root, plan: dict, coin: str, *, clock, mainnet, count=None) -> "str | None":
    """Why this trade's idea is dead now, or None — never for a plan without the idea's levels. `clock()`: the instant in
    ms, read again after the reads (Codex, 2026-11-14: an idea may end while its prices are read)."""
    lv, now_ms = plan.get("idea_levels"), clock()
    if not lv:
        return None
    if ended(plan, now_ms):
        return ended(plan, now_ms)
    seen = next((e for e in recs.events_of(root, plan["plan_id"]) if e.get("kind") == DEAD), None)
    if seen:
        return _said(seen, now_ms)
    read = mainnet if lv["network"] == network.MAINNET else \
        (lambda body, timeout: network.reader(lv["network"], timeout=timeout)(body))
    #: BOUNDED, ON THE TRADER'S LOOP (Codex, 2026-11-14): each read at most READ_S, all of them DEADLINE_S — in this
    #: thread, none left running; late is unread, and an unread send waits for the next cycle (`trader._send_one`)
    stop_at = time.monotonic() + DEADLINE_S

    def timed(body):
        left = stop_at - time.monotonic()
        if left <= 0:
            raise TimeoutError("the idea's prices are late")
        got = read(body, timeout=min(READ_S, left))
        if time.monotonic() > stop_at:
            raise TimeoutError("the idea's prices are late")
        return got
    try:
        hit = _crossing(lv, plan.get("direction") == "short", coin, now_ms, timed, count or (lambda w: None))
    except Exception:                                   # noqa: BLE001 — unread is never fine
        return UNREAD
    if hit is None:
        return ended(plan, clock())
    recs.note(root, plan["plan_id"], {"kind": DEAD, **hit, "seen_ms": now_ms})
    return _said(hit, now_ms)


def _crossing(lv, short, coin, now_ms, read, count) -> "dict | None":
    """The first instant its Stop or Target was touched since the close — both in one candle, the stop (cautious)."""
    stop, target = D(lv["stop"]), D(lv["target"])
    hour, minute = now_ms // H * H, now_ms // M * M
    seen = []
    for iv, start, end in (("1h", int(lv["close_ms"]), hour), ("1m", hour, minute)):
        step = cd.INTERVAL_MS[iv]
        if start >= end:
            continue
        count(cd.weight((end - start) // step))
        got = cd.read(coin, iv, start, end, post=read)
        if [k["t"] for k in got] != list(range(start, end, step)):
            raise cd.Gap(f"{iv} candles from {start} to {end}")
        seen += [(k["t"], k["l"], k["h"]) for k in got]
    count(20)
    meta, ctxs = read({"type": "metaAndAssetCtxs", **({"dex": coin.split(":")[0]} if ":" in coin else {})})
    mark = D(str(next(c for a, c in zip(meta["universe"], ctxs) if a["name"] == coin)["markPx"]))
    for t, lo, hi in seen + [(now_ms, mark, mark)]:
        if (lo <= stop) if not short else (hi >= stop):
            return {"reason": "stop", "at_ms": t}
        if (hi >= target) if not short else (lo <= target):
            return {"reason": "target", "at_ms": t}
    return None
