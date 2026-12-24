"""THE MESSAGES THE SCAN WROTE (`ring`, `scan`), SENT: to each account given, through `send.deliver` alone, its log before and
after the call, each at most once to a chat. Judged again as it leaves on the newest capture kept (`ring.current`), nothing
read outside: dropped, logged « no longer true »; without a capture of the last 15 minutes, left for the next run. Refused
for the number of messages, or not reached before the pass's end (`until_ms`), it is tried again too. Not sent in
`ring.WINDOW_MS`, it is logged dropped, late. One pass at a time."""
from __future__ import annotations

from datetime import datetime, timezone

from openinterests.market import capture as cap
from openinterests.spotting import quiet as qt
from openinterests.spotting import ring, scan
from openinterests.spotting import send as sd
from openinterests.spotting import store

LOCK = "rings.lock"
#: A CALL IS STARTED WITH THIS MUCH OF THE PASS LEFT: Telegram's own timeout
ROOM_MS = sd.TIMEOUT_S * 1000
#: WHY A MESSAGE IS NOT SENT TO AN ACCOUNT, in its log; the second names no chat: it arrived there for another account
UNTRUE, SAME_CHAT = "no longer true", "sent to its chat already"


def prices(root, now_ms: int) -> "dict | None":
    """`{coin: its mark}` as last captured; None without a capture of the last 15 minutes."""
    got = scan.capture_now(root, now_ms)
    if got is None:
        return None
    out = {}
    for coin, values in got["ctx"].items():
        try:
            out[coin] = float(values[cap.MARK])
        except (TypeError, ValueError, IndexError):
            continue
    return out


def named(m: dict) -> str:
    return f"{m['coin']} at {datetime.fromtimestamp(m['close_ms'] / 1000, timezone.utc):%d %b %H:%M} UTC"


def run(root, accounts: list, chats: list, *, token: str, base: str, now, call, sleep, until_ms: int) -> "tuple[list, list]":
    """`accounts`: `[(folder, chat, since)]`, those of this pass, `since` when their alerts began (`link.since`); `chats`:
    `[(folder, chat)]`, every account's, in this pass or not. `(the log lines written, the failures)`: one account's never
    costs the others."""
    out, failed, marks = [], [], {}
    messages = store.rings_in(root, now() - ring.DAY, now() + 1)
    if not messages or not accounts:
        return out, failed

    def dropped(folder, m, why):
        out.append(sd._line(now(), m, sd.DROPPED, reason=why))
        store.log(folder, out[-1])

    def one(folder, chat, m) -> bool:
        """`m` to one account; False when the pass is over."""
        close = m["close_ms"]
        if any(c == chat and f != folder and sd.reached(f, m["id"], close) for f, c in chats):
            dropped(folder, m, SAME_CHAT)
            return True
        if now() < close + ring.WINDOW_MS:
            if until_ms - now() < ROOM_MS:
                return False
            if "now" not in marks:
                marks["now"] = prices(root, now())
            if marks["now"] is None or m["coin"] not in marks["now"]:
                return True                             # not known: neither sent nor decided
            still = ring.current(m, marks["now"], now())
            if still is None:
                dropped(folder, m, UNTRUE)
                return True
            m = still
        #: QUIET AT THE LIMITS (AD-9), on the counters' last read
        gate = (lambda: qt.gate(folder, now())) if qt.watched(folder, now()) else None
        out.extend(sd.deliver(folder, chat, close, [{"event": m}], token=token, base=base, now=now, call=call,
                              sleep=sleep, gate=gate, window_ms=ring.WINDOW_MS, compose=ring.messages, until_ms=until_ms))
        return True
    with store.run_lock(root, LOCK, retry_s=0) as mine:
        for folder, chat, since in accounts if mine else ():
            for m in messages:
                try:
                    if m["close_ms"] + ring.WINDOW_MS <= since or sd.decided(folder, m["id"], m["close_ms"]):
                        continue
                    if not one(folder, chat, m):
                        return out, failed
                except Exception as exc:                # noqa: BLE001 — said by the job, the others served
                    failed.append(f"{named(m)}: {type(exc).__name__}: {exc}"[:300])
    return out, failed
