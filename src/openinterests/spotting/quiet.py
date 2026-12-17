"""QUIET AT THE LIMITS (epic-spotting-notifications, S3, technical design AD-9, AD-14): the counters job's one run, the
quiet notice it alone sends, and the gate the send loop asks before each message.

- THE JOB (`openinterests-spotting-counters`, every 5 minutes): the followed account read when a limit is in force; then,
  when the day holds a read that reached a limit and no « notice » line, the quiet notice (`tg.quiet.day_loss`,
  `tg.quiet.trades`) to the chat its resolver gives: « notice-sending » logged before the call, « notice » after Telegram
  accepts; refused, sent again at the next run; uncertain (no answer after the request left), never again.
- THE GATE (AD-9): quiet, the message's events logged « quieted » with the limit reached; held (a limit in force, no
  successful read for 15 minutes), « dropped » with « counters_unread », no message to the user about it."""
from __future__ import annotations

import time
from decimal import Decimal

from openinterests.spotting import counters as ct
from openinterests.spotting import limits as lm
from openinterests.spotting import send as sd
from openinterests.spotting import store

QUIETED, NOTICE_SENDING, NOTICE = "quieted", "notice-sending", "notice"
UNREAD = "counters_unread"
REASON = {ct.DAY_LOSS: "quiet_day_loss", ct.TRADES: "quiet_trades"}
#: THE NOTICE'S CALL, BOUNDED: no close's window applies to it
NOTICE_WINDOW_MS = 60_000


def gate(account_dir, now_ms: int) -> "tuple | None":
    """`(fate, reason)` that stops a message now, or None: quiet, `quieted` with its limit; held, `dropped` unread."""
    v = ct.view(account_dir, now_ms)
    if v["state"] == ct.QUIET:
        return QUIETED, REASON.get(v["reached"].get("reached"), "quiet")
    if v["state"] == ct.HELD:
        return sd.DROPPED, UNREAD
    return None


def watched(account_dir, now_ms: int) -> bool:
    """A limit in force now, or one waiting for the next 00:00: the account's counters are read (no account without a
    limit reads its counters, AD-21)."""
    limits, _capital, hist = lm.of_account(account_dir, now_ms)
    return bool(limits) or any(v is not None for v in lm.latest(hist).values())


def _pct(x) -> str:
    return f"{Decimal(str(x)).quantize(Decimal('0.01'))}"


def notice_text(line: dict) -> str:
    """`tg.quiet.day_loss` or `tg.quiet.trades` (COPY.md §1): the bold consequence and its end, then the counter and the
    limit, every figure the read's."""
    limits = line.get("limits_effective") or {}
    head = "<b>No alerts until 00:00 UTC</b>"
    if line.get("reached") == ct.DAY_LOSS:
        limit = f"{Decimal(str(limits['day_loss_pct'])).normalize():f}"
        return f"{head}\nDaily loss {_pct(line['day_loss_pct'])}% · limit {limit}%"
    return f"{head}\nTrades today {line['trades']} · limit {limits['trades_per_day']}"


def _id(day: str) -> str:
    return f"quiet-{day}"


def notice(account_dir, chat: int, *, now_ms: int, token: str, call=sd.call, sleep=time.sleep, now=None) -> "dict | None":
    """THE QUIET NOTICE, AT MOST ONCE A DAY (AD-14): the log line of its outcome, None when nothing was due."""
    day = lm.day_of(now_ms)
    reached = next((x for x in ct.lines(account_dir, day) if x.get("ok") and x.get("reached")), None)
    if reached is None:
        return None
    event = {"id": _id(day), "coin": None, "kind": "quiet"}
    done = [x for x in store.fates(account_dir, event["id"], lm.day_start(now_ms))]
    if any(x["fate"] == NOTICE for x in done):
        return None
    if done:
        last = done[-1]
        #: REFUSED (a code, a 429 the retry could not fit, or its call never left: late after a 429's wait —
        #: adversarial review of S3, finding 4), SENT AGAIN; UNCERTAIN OR CUT DURING ITS CALL, NEVER
        if not (last["fate"] == sd.REFUSED
                or (last["fate"] == sd.DROPPED and last.get("reason") in (sd.TELEGRAM, sd.LATE))):
            return None
    clock = now or (lambda: int(time.time() * 1000))
    reason = reached["reached"]
    store.log(account_dir, sd._line(clock(), event, NOTICE_SENDING, reason=reason))
    fate, why, msg_id = sd._attempt(token, chat, {"text": notice_text(reached), "buttons": []},
                                    deadline_ms=clock() + NOTICE_WINDOW_MS, now=clock, call=call, sleep=sleep)
    out = sd._line(clock(), event, NOTICE if fate == sd.SENT else fate,
                   reason=reason if fate == sd.SENT else why, msg_id=msg_id)
    store.log(account_dir, out)
    return out


def run(root, *, address, account_dir, now_ms: int, read, chat=None, token=None, call=sd.call, sleep=time.sleep,
        now=None) -> dict:
    """ONE RUN OF THE COUNTERS JOB: its line (the runs log's), the read's outcome and the notice's."""
    out = {"t_ms": int(now_ms), "address": address}
    if not address:
        return dict(out, skipped="no account followed")
    if not watched(account_dir, now_ms):
        return dict(out, skipped="no limit")
    with ct.reading(account_dir):
        line = read(account_dir, address)
    out.update(ok=line["ok"], reached=line.get("reached"), why=line.get("why"))
    if chat is not None and token:
        got = notice(account_dir, chat, now_ms=now_ms, token=token, call=call, sleep=sleep, now=now)
        if got is not None:
            out["notice"] = got["fate"] + (f" ({got['reason']})" if got["fate"] != NOTICE and got.get("reason") else "")
    return out


def note_run(root, line: dict) -> None:
    from pathlib import Path
    store.append(Path(root) / store.DIR / f"counters-runs-{lm.day_of(line['t_ms'])}.jsonl", line)
