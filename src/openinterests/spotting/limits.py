"""THE TWO DAY LIMITS AND THE DAY'S CAPITAL (epic-spotting-notifications, S3, technical design AD-12, AD-13; contract
`effective_limits`): pure functions of the Profile's dated history, never a value read from the clock.

- `profile.json` `spotting.limits`: `[{at_ms, day_loss_pct, trades_per_day}]`, appended at each change from Portfolio ›
  Risk (`account/profile.write_limit`), each entry the two limits as they stand after it (None: off);
- `profile.json` `allocated_history`: `[{at_ms, usd}]`, appended at each trading capital typed (`profile.write_profile`);
  a capital typed before it reads as one entry at its `allocated_at`.

A limit set or lowered applies at once; raised or removed, from the next 00:00 UTC (SP-REQ-46, SP-REQ-47): the value in
force at 00:00, tightened by each lower or new value set during the day. The capital the day loss is a share of follows
the same rule (AD-12): lowered at once, raised from the next 00:00 — raising either never lifts a quiet day (INV-11)."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

D = Decimal
DAY_MS = 86_400_000
KEYS = ("day_loss_pct", "trades_per_day")
#: THE ACCOUNT SPOTTING FOLLOWS, AS ITS SERVICES RESOLVE IT (`send.operator`): written by the hourly run and the counters
#: job, read by the pages — Mainnet's web has no operator of its own (`deploy/mainnet/units.py`, `OI_SPOTTING_OPERATOR`)
FOLLOWED = Path("spotting") / "followed.json"


def day_start(t_ms: int) -> int:
    return int(t_ms) // DAY_MS * DAY_MS


def day_of(t_ms: int) -> str:
    return datetime.fromtimestamp(int(t_ms) / 1000, timezone.utc).strftime("%Y-%m-%d")


def _value(key: str, raw):
    if raw is None:
        return None
    try:
        v = D(str(raw)) if key == "day_loss_pct" else int(raw)
    except (ArithmeticError, ValueError, TypeError):
        return None
    return v if v > 0 else None


def _entries(history) -> list:
    out = []
    for e in history or []:
        if isinstance(e, dict) and isinstance(e.get("at_ms"), int):
            out.append(e)
    return sorted(out, key=lambda e: e["at_ms"])


def _in_force(entries: list, key: str, start: int, until_ms: int):
    """The value of `key` in force at 00:00 (`start`), tightened by each lower or new value set from 00:00 to
    `until_ms`; a raise or a removal during the day waits for the next 00:00."""
    before = [e for e in entries if e["at_ms"] < start]
    cur = _value(key, before[-1].get(key)) if before else None
    for e in entries:
        if start <= e["at_ms"] <= until_ms:
            v = _value(key, e.get(key))
            if v is not None and (cur is None or v < cur):
                cur = v
    return cur


def effective(history, day_ms: int, until_ms: "int | None" = None) -> dict:
    """Contract `effective_limits`: `{day_loss_pct?: Decimal, trades_per_day?: int}` in force on the UTC day of `day_ms`,
    from the changes made up to `until_ms` (the day's end when None)."""
    start = day_start(day_ms)
    until = start + DAY_MS - 1 if until_ms is None else int(until_ms)
    entries = _entries(history)
    out = {}
    for key in KEYS:
        v = _in_force(entries, key, start, until)
        if v is not None:
            out[key] = v
    return out


def first_set(history, now_ms: int) -> int:
    """WHEN THE LIMITS NOW IN FORCE BEGAN TO HOLD: the time of the last change, up to `now_ms`, that set a limit while
    none was in force; 0 when none did."""
    out = 0
    for e in _entries(history):
        if e["at_ms"] > now_ms:
            break
        if not effective(history, e["at_ms"], e["at_ms"] - 1) and effective(history, e["at_ms"], e["at_ms"]):
            out = e["at_ms"]
    return out


def latest(history) -> dict:
    """The limits as last set: what applies from the next 00:00 (`{key: value or None}`)."""
    entries = _entries(history)
    last = entries[-1] if entries else {}
    return {key: _value(key, last.get(key)) for key in KEYS}


def waiting(history, now_ms: int) -> dict:
    """THE « FROM 00:00 UTC » ROW (SP-REQ-47): for each limit raised or removed today, its new value (None: Off)."""
    now = effective(history, now_ms, now_ms)
    nxt = latest(history)
    return {key: nxt[key] for key in KEYS if nxt[key] != now.get(key)}


def capital_entries(doc: dict) -> list:
    """The trading capital's dated history, the capital typed before it read as one entry at its date."""
    got = sorted((e for e in doc.get("allocated_history") or []
                  if isinstance(e, dict) and isinstance(e.get("at_ms"), int)), key=lambda e: e["at_ms"])
    usd, at = doc.get("allocated_usd"), doc.get("allocated_at") or doc.get("set_at")
    if usd is None:
        return got
    try:
        at_ms = int(datetime.fromisoformat(str(at).replace("Z", "+00:00")).timestamp() * 1000) if at else 0
    except ValueError:
        at_ms = 0
    #: THE CAPITAL IN FORCE IS `allocated_usd`: one typed by a writer that kept no history (a release before this one,
    #: served again by a rollback; adversarial review of S3, finding 1) is its last entry, at its own date
    if got and _money(got[-1].get("usd")) == _money(usd) and got[-1]["at_ms"] >= at_ms:
        return got
    return got + [{"at_ms": max([at_ms] + [e["at_ms"] for e in got]), "usd": str(usd)}]


def capital_of_day(entries: list, day_ms: int, until_ms: "int | None" = None) -> "D | None":
    """THE CAPITAL OF DAY D (AD-12): the trading capital at 00:00 of D, lowered at once by a lower one set during D; a
    higher one applies from the next 00:00. None: never set."""
    start = day_start(day_ms)
    until = start + DAY_MS - 1 if until_ms is None else int(until_ms)
    rows = [{"at_ms": e["at_ms"], "usd": e.get("usd")} for e in entries]
    before = [e for e in rows if e["at_ms"] < start]
    cur = _money(before[-1]["usd"]) if before else None
    for e in rows:
        if start <= e["at_ms"] <= until:
            v = _money(e["usd"])
            if v is not None and (cur is None or v < cur):
                cur = v
    return cur


def _money(raw) -> "D | None":
    try:
        v = D(str(raw))
    except (ArithmeticError, ValueError, TypeError):
        return None
    return v if v.is_finite() and v > 0 else None


def profile_doc(account_dir) -> dict:
    """The account's `profile.json` read from its folder (an unreadable one is empty: no limit, never a default)."""
    try:
        from openinterests.account.profile import PROFILE
        doc = json.loads((Path(account_dir) / PROFILE).read_text())
    except (OSError, ValueError):
        return {}
    return doc if isinstance(doc, dict) else {}


def style(account_dir) -> "str | None":
    """THE PROFILE'S STYLE OF AN ACCOUNT, from its folder (epic-pre-order-review S5, PO-REQ-82): « swing », « intraday »,
    or None while not set or not one of them (Swing then, `horizon.DEFAULT_STYLE`). Its alerts' readings are read on
    its window (`spotting.facts.readings_window`). The key Portfolio › Risk writes (`account.profile.write_style`)."""
    from openinterests.market import horizon
    got = profile_doc(account_dir).get("style")
    return got if got in horizon.STYLES else None


def history(doc: dict) -> list:
    got = (doc.get("spotting") or {}) if isinstance(doc.get("spotting"), dict) else {}
    return list(got.get("limits") or [])


def of_account(account_dir, now_ms: int) -> tuple:
    """`(limits in force now, the day's capital, the limits' history)` of an account, from its folder."""
    doc = profile_doc(account_dir)
    hist = history(doc)
    return effective(hist, now_ms, now_ms), capital_of_day(capital_entries(doc), now_ms, now_ms), hist


def followed(root) -> "str | None":
    """The account spotting follows, lower-cased, as its services last wrote it; None when not written."""
    try:
        got = json.loads((Path(root) / FOLLOWED).read_text()).get("address")
    except (OSError, ValueError, AttributeError):
        return None
    return str(got).lower() if isinstance(got, str) and got.startswith("0x") else None


def every(root) -> bool:
    """WHETHER THE HOURLY RUN READS EVERY ACCOUNT'S WATCHLIST (story 7.4, AD-1, AD-4), as it last wrote it: only while
    its 1h serving switch is on; else the followed account alone, as before."""
    try:
        return json.loads((Path(root) / FOLLOWED).read_text()).get("every") is True
    except (OSError, ValueError, AttributeError):
        return False


def s1(root) -> bool:
    """WHETHER THE FOLLOWED ACCOUNT'S ALERTS GO TO THE S1 CHAT (`OI_TG_CHAT_AGENT`, story 7.4), as the spotting jobs,
    which hold that chat, last wrote it: its card reads « Connected », its switch is live. Never the chat itself."""
    try:
        return json.loads((Path(root) / FOLLOWED).read_text()).get("s1") is True
    except (OSError, ValueError, AttributeError):
        return False


def note_followed(root, address: "str | None", *, every: "bool | None" = None, s1: "bool | None" = None) -> None:
    """Written by the run and the counters job when it changes (atomic replace). `every`: the run's own choice of
    watchlists (`every`), written by the run alone; `s1`: whether the followed account's alerts go to the S1 chat,
    written by the jobs that hold it; None keeps the one written."""
    import os
    path = Path(root) / FOLLOWED
    doc = {"address": address.lower() if address else None}
    try:
        was = json.loads(path.read_text())
    except (OSError, ValueError):
        was = None
    was_doc = was if isinstance(was, dict) else {}
    for key, given in (("every", every), ("s1", s1)):
        if (was_doc.get(key) is True) if given is None else bool(given):
            doc[key] = True
    if was == doc:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    tmp.write_text(json.dumps(doc))
    tmp.replace(path)
