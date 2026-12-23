"""THE MESSAGES THE SCAN WROTE (`ring`, `scan`), SENT: to each account given, through `send.deliver` alone, its log before and
after the call, each at most once. A message not sent in `ring.WINDOW_MS` is logged dropped, late. One pass at a time, and a
pass ends by `until_ms`: what it did not reach is the next one's."""
from __future__ import annotations

from openinterests.spotting import quiet as qt
from openinterests.spotting import ring
from openinterests.spotting import send as sd
from openinterests.spotting import store

LOCK = "rings.lock"
#: A CALL IS STARTED WITH THIS MUCH OF THE PASS LEFT: Telegram's own timeout
ROOM_MS = sd.TIMEOUT_S * 1000


def run(root, accounts: list, *, token: str, base: str, now, call, sleep, until_ms: int) -> "tuple[list, list]":
    """`accounts`: `[(folder, chat, since)]`, `since` when its alerts began (`link.since`). `(the log lines written, the
    failures)`: one account's never costs the others."""
    out, failed = [], []
    messages = store.rings_in(root, now() - ring.DAY, now() + 1)
    if not messages or not accounts:
        return out, failed
    with store.run_lock(root, LOCK, retry_s=0) as mine:
        for folder, chat, since in accounts if mine else ():
            try:
                for m in messages:
                    if m["close_ms"] + ring.WINDOW_MS <= since or sd.decided(folder, m["id"], m["close_ms"]):
                        continue
                    if until_ms - now() < ROOM_MS:
                        return out, failed
                    #: QUIET AT THE LIMITS (AD-9), on the counters' last read
                    gate = (lambda f=folder: qt.gate(f, now())) if qt.watched(folder, now()) else None
                    out += sd.deliver(folder, chat, m["close_ms"], [{"event": m}], token=token, base=base, now=now,
                                      call=call, sleep=sleep, gate=gate, window_ms=ring.WINDOW_MS,
                                      compose=ring.messages, until_ms=until_ms)
            except Exception as exc:                    # noqa: BLE001 — said by the job, the next account served
                failed.append(f"{type(exc).__name__}: {exc}"[:300])
    return out, failed
