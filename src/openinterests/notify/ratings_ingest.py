from __future__ import annotations

import re

from openinterests.notify import telegram

_HELD = re.compile(r"^held(?:\s+up)?\s+([1-5])\b", re.IGNORECASE)
_RATE = re.compile(r"^([1-5](?:\.5)?)\b\s*(.*)$", re.DOTALL)
# Legacy "A B [note]" format: a second lone 1-5 at the start of the note is
# the old trust score — drop it so old-habit replies still parse cleanly.
_LEGACY_TRUST = re.compile(r"^[1-5]\b\s*")


def parse_rating(text) -> "dict | None":
    """Parse a Telegram reply into a rating record, or None if it isn't one.

    - "held N" / "held up N"  -> {"held_up": N}          (N in 1..5)
    - "N [note]"              -> {"rating": N, "note": note|None}
    - legacy "A B [note]"     -> {"rating": A, "note": note|None} (B ignored)
    """
    if not isinstance(text, str):
        return None
    s = text.strip()
    if not s:
        return None

    m = _HELD.match(s)
    if m:
        return {"held_up": int(m.group(1))}

    m = _RATE.match(s)
    if m:
        note = _LEGACY_TRUST.sub("", m.group(2).strip()).strip()
        return {"rating": float(m.group(1)) if "." in m.group(1)
                else int(m.group(1)), "note": note or None}

    return None


def _update_ts(update, fallback):
    msg = (update or {}).get("message") or {}
    ts = msg.get("date")
    return ts if ts is not None else fallback


def ingest(token, *, since_offset, latest_run_id, prev_run_id,
           ts=None, getter=telegram.get_updates_getter) -> tuple:
    """Pull new replies and build rating records (pure; caller persists them).

    Returns (records, new_offset). `held_up` replies attach the prior run_id
    (they rate yesterday's read); worth/trust replies attach the latest run_id.
    new_offset is the max update_id seen (or since_offset if nothing new).
    """
    offset = (since_offset + 1) if since_offset else None
    updates = getter(token, offset=offset) or []

    records: list = []
    new_offset = since_offset or 0
    for upd in updates:
        uid = upd.get("update_id")
        if uid is not None:
            new_offset = max(new_offset, uid)
        msg = upd.get("message") or {}
        parsed = parse_rating(msg.get("text"))
        if parsed is None:
            continue
        run_id = prev_run_id if "held_up" in parsed else latest_run_id
        records.append({**parsed, "run_id": run_id, "ts": _update_ts(upd, ts)})

    return records, new_offset
