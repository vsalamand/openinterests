"""THE RECOMMENDATIONS' TELEGRAM CARDS (activation mandate lot 3): each open recommendation sent
once, as a message — no decision button, no order (a message is not an order, proof 7)."""
from __future__ import annotations

import json
from pathlib import Path

from openinterests.notify import telegram

from . import recommendations as recs


def _state(root) -> Path:
    return Path(root) / recs.DIR / recs.SENT


def send_new(root, *, token: str, chat, now_ms: int, url=None, sender=telegram.send_message) -> list:
    path = _state(root)
    sent = set(json.loads(path.read_text())) if path.exists() else set()
    out = []
    for r in reversed(recs.open_ones(root, now_ms)):              # oldest first
        if r["id"] in sent or r.get("telegram") is False:          # a scan without Telegram
            continue
        sender(token, chat, recs.card(r, url))
        sent.add(r["id"])
        out.append(r["id"])
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(sorted(sent)))                 # recorded after each: never twice
    return out
