"""OPPORTUNITY RECAPS AT CHOSEN TIMES (Notifications framing, reviews 40-notifications rev 2.1; GO Vincent 2026-10-29).

The preference lives in `profile.json` beside the capital and the risk, under `notifications`:
`{"mode": "close" | "times", "times": ["08:00", …], "days": ["Mon", …], "set_at_ms"}`. WHICH STRATEGIES: those
followed, by Follow alone (Vincent, 2026-11-14: « un seul réglage Follow, qui inclut les récapitulatifs selon les
préférences globales ») — a former per-strategy « In recaps » list (`excluded`) is never read, and kept as written.
« At each close » (the default, none written) is today's behaviour, message for message. « At chosen times »: one recap
per slot — a Paris calendar day among `days`, a time among `times` — never twice (`telegram/slots.json`), never one
missed by more than `GRACE_MS`, the latest only when several are due, never one before the preference was saved. A slot
on a close waits for that close's engine pass, at most `WAIT_MS`. Orders, fills, protections, alerts and the Builder's
scans never pass here."""
from __future__ import annotations

import json
import re
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

PARIS = ZoneInfo("Europe/Paris")
DAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
MAX_TIMES, STEP_MIN = 12, 5
MINUTE, HOUR = 60_000, 3_600_000
#: A SLOT ON A CLOSE includes that close's recommendations produced within this window
WAIT_MS = 10 * MINUTE
#: A SLOT MISSED (the notifier down) by more than this is not sent: no catch-up
GRACE_MS = 30 * MINUTE
SLOTS = "telegram/slots.json"
KEEP_DAYS = 8
DEFAULT = {"mode": "close", "times": [], "days": list(DAYS)}
#: THE FORMER PER-STRATEGY SWITCH (« In recaps », retired 2026-11-14): a list written before is kept, never read
FORMER = "excluded"


def clean(doc: dict) -> dict:
    """The preference as stored, or ValueError in the page's words."""
    mode = doc.get("mode")
    if mode not in ("close", "times"):
        raise ValueError("recaps are At each close or At chosen times")
    times = sorted(set(doc.get("times") or []))
    for t in times:
        m = re.fullmatch(r"([01]\d|2[0-3]):([0-5]\d)", str(t))
        if not m or int(m[2]) % STEP_MIN:
            raise ValueError(f"{t} is not a time in 5-minute steps")
    days = [d for d in DAYS if d in set(doc.get("days") or DAYS)]
    if mode == "times" and not 1 <= len(times) <= MAX_TIMES:
        raise ValueError(f"from 1 to {MAX_TIMES} times")
    if not days:
        raise ValueError("at least one day")
    return {"mode": mode, "times": times, "days": days}


def read(root) -> dict:
    """The preference saved, else the default — an unreadable one is the default (today's behaviour)."""
    from openinterests.account import profile
    doc = profile._doc(root).get("notifications")
    try:
        return dict(clean(doc), set_at_ms=int(doc.get("set_at_ms") or 0)) if isinstance(doc, dict) else dict(DEFAULT)
    except (ValueError, TypeError):
        return dict(DEFAULT)


def write(root, doc: dict, *, at_ms: int) -> dict:
    """The preference saved; a former « In recaps » list already stored is kept as written (never erased, never read),
    none written anew."""
    from openinterests.account import profile
    n = dict(clean(doc), set_at_ms=int(at_ms))
    with profile.locked(root):                              # under `profile.json`'s one lock, every other key kept
        was = profile.to_write(root)                        # a profile not read refuses, nothing written
        kept = was.get("notifications") if isinstance(was.get("notifications"), dict) else {}
        #: THE LINKED CHAT (spotting story 7.4, AD-11: `notifications.telegram`, written by the approval service) KEPT
        profile._atomic(profile.profile_path(root),
                        {**was, "notifications": {**n, **{k: kept[k] for k in (FORMER, "telegram") if k in kept}}})
    return n


def instant(day: date, hm: str) -> int:
    """The slot's instant: `hm` on `day` in Paris. A time the clocks skip (spring) is the first minute after the gap;
    a time they repeat (autumn), its first occurrence."""
    h, m = map(int, hm.split(":"))
    naive = datetime(day.year, day.month, day.day, h, m)
    for _ in range(61):
        local = naive.replace(tzinfo=PARIS, fold=0)
        if local.astimezone(timezone.utc).astimezone(PARIS).replace(tzinfo=None) == naive:
            return int(local.astimezone(timezone.utc).timestamp() * 1000)
        naive += timedelta(minutes=1)
    raise ValueError(hm)


def summary(prefs: dict) -> str:
    """« Up to 3 recaps a day · Mon–Fri · 08:00, 13:00, 18:00 · Paris »; the days left out when all seven are."""
    if prefs["mode"] != "times":
        return "After each close · every day · Paris"
    n, idx = len(prefs["times"]), [DAYS.index(d) for d in prefs["days"]]
    days = ("" if len(idx) == 7 else f"{DAYS[idx[0]]}–{DAYS[idx[-1]]}" if len(idx) > 2 and idx == list(
        range(idx[0], idx[-1] + 1)) else ", ".join(prefs["days"]))
    return " · ".join(x for x in (f"Up to {n} recap{'s' if n != 1 else ''} a day", days, ", ".join(prefs["times"]),
                                  "Paris") if x)


def _slots_path(root) -> Path:
    from openinterests.ideas import recommendations as recs
    return Path(root) / recs.DIR / SLOTS


def done(root) -> dict:
    try:
        return json.loads(_slots_path(root).read_text())
    except (OSError, ValueError):
        return {}


def mark(root, keys, *, at_ms: int, slot_ms: int, sent: bool) -> None:
    """The slots `keys` done — the first one sent or found empty, the others skipped by it: never sent again."""
    from openinterests.account import profile
    got = done(root)
    got.update({k: {"at_ms": at_ms, "slot_ms": slot_ms, "sent": sent and i == 0} for i, k in enumerate(keys)})
    cut = at_ms - KEEP_DAYS * 24 * HOUR
    profile._atomic(_slots_path(root), {k: v for k, v in got.items() if v.get("at_ms", 0) >= cut})


def due(prefs: dict, *, now_ms: int, done_keys, pass_done) -> "dict | None":
    """The slot to send now — `{"key", "at_ms", "hm", "earlier": [keys due before it]}` — or None: the latest slot due
    within the grace, saved before it, not done; one on a close only once that close's pass is recorded
    (`pass_done(close_ms)`) or its window has passed."""
    if prefs.get("mode") != "times":
        return None
    today = datetime.fromtimestamp(now_ms / 1000, PARIS).date()
    cands = []
    for day in (today - timedelta(days=1), today):
        if DAYS[day.weekday()] not in prefs["days"]:
            continue
        for hm in prefs["times"]:
            t, key = instant(day, hm), f"{day.isoformat()} {hm}"
            if prefs.get("set_at_ms", 0) <= t <= now_ms and now_ms - t <= GRACE_MS and key not in done_keys:
                cands.append({"key": key, "at_ms": t, "hm": hm})
    if not cands:
        return None
    best = max(cands, key=lambda c: c["at_ms"])
    if best["at_ms"] % HOUR == 0 and now_ms < best["at_ms"] + WAIT_MS and not pass_done(best["at_ms"]):
        return None
    return dict(best, earlier=[c["key"] for c in cands if c is not best])


def last_sent_ms(root) -> int:
    """The slot of the last recap sent: what changed in Watching since is the next one's."""
    return max((v.get("slot_ms", 0) for v in done(root).values() if v.get("sent")), default=0)
