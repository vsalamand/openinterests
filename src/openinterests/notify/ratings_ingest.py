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


#: Optional leading asset token ("eth 4 solid", "BTC held 3") — resolved
#: against the assets actually present in the metrics log.
_ASSET_PREFIX = re.compile(r"^([A-Za-z]{2,6})\s+(.+)$", re.DOTALL)


def ingest(token, *, since_offset, latest_run_id, prev_run_id,
           run_ids_by_asset=None, message_map=None,
           ts=None, getter=telegram.get_updates_getter) -> tuple:
    """Pull new replies and build rating records (pure; caller persists them).

    Returns (records, new_offset). One chat carries every asset's briefs
    (multi-asset, 2026-07-31), so attribution goes, in order:
    1. a Telegram REPLY to a specific brief -> that message's run_id
       (message_map: {message_id: run_id}, persisted at send time);
    2. an asset prefix ("eth 4 note") -> that asset's latest run_id
       (prev for held_up);
    3. otherwise the latest run overall (held_up -> the previous one).
    """
    offset = (since_offset + 1) if since_offset else None
    updates = getter(token, offset=offset) or []
    message_map = message_map or {}
    by_asset = {k.upper(): v for k, v in (run_ids_by_asset or {}).items()}

    records: list = []
    new_offset = since_offset or 0
    for upd in updates:
        uid = upd.get("update_id")
        if uid is not None:
            new_offset = max(new_offset, uid)
        msg = upd.get("message") or {}
        text = msg.get("text")

        asset_ids = None
        if isinstance(text, str):
            m = _ASSET_PREFIX.match(text.strip())
            if m and m.group(1).upper() in by_asset:
                asset_ids = by_asset[m.group(1).upper()]
                text = m.group(2)
        parsed = parse_rating(text)
        if parsed is None:
            continue

        reply_mid = ((msg.get("reply_to_message") or {}).get("message_id"))
        if reply_mid is not None and reply_mid in message_map:
            run_id = message_map[reply_mid]
        elif asset_ids is not None:
            run_id = asset_ids[1] if "held_up" in parsed else asset_ids[0]
        else:
            run_id = prev_run_id if "held_up" in parsed else latest_run_id
        records.append({**parsed, "run_id": run_id, "ts": _update_ts(upd, ts)})

    return records, new_offset
