from __future__ import annotations

import json
import urllib.error
import urllib.request

API = "https://api.telegram.org"
_MAX = 4000  # Telegram caps a message at 4096 chars; stay under with headroom.


class TelegramError(Exception):
    """Raised on a Telegram HTTP failure. NEVER carries the bot token."""


def _post(url: str, payload: dict, *, timeout: float = 25) -> dict:
    """POST a JSON body. On failure raise TelegramError WITHOUT the url/token."""
    data = json.dumps(payload).encode()
    req = urllib.request.Request(
        url, data=data,
        headers={"Content-Type": "application/json"}, method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.load(r)
    except (urllib.error.URLError, OSError, ValueError) as e:
        # Deliberately omit the URL (it embeds the token) from the message.
        raise TelegramError(f"telegram POST failed: {type(e).__name__}") from None


def _get(url: str, *, timeout: float = 25) -> dict:
    """GET JSON. On failure raise TelegramError WITHOUT the url/token."""
    req = urllib.request.Request(url)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.load(r)
    except (urllib.error.URLError, OSError, ValueError) as e:
        raise TelegramError(f"telegram GET failed: {type(e).__name__}") from None


def _split_chunks(text: str, limit: int = _MAX) -> list:
    """Split on paragraph (double-newline) boundaries into <=limit-char chunks.

    A single paragraph longer than the limit is hard-split into limit-sized
    pieces so no chunk ever exceeds the cap.
    """
    if len(text) <= limit:
        return [text]
    chunks: list = []
    cur = ""
    for para in text.split("\n\n"):
        candidate = (cur + "\n\n" + para) if cur else para
        if len(candidate) <= limit:
            cur = candidate
            continue
        if cur:
            chunks.append(cur)
            cur = ""
        if len(para) <= limit:
            cur = para
            continue
        for i in range(0, len(para), limit):
            piece = para[i:i + limit]
            if len(piece) == limit:
                chunks.append(piece)
            else:
                cur = piece
    if cur:
        chunks.append(cur)
    return chunks


def send_message(token: str, chat_id, text: str, *, poster=_post) -> dict:
    """Send `text` to `chat_id`, splitting over the length cap. Return last result."""
    url = f"{API}/bot{token}/sendMessage"
    result: dict = {}
    for chunk in _split_chunks(text):
        result = poster(url, {
            "chat_id": chat_id,
            "text": chunk,
            "parse_mode": "HTML",
            "disable_web_page_preview": True,
        })
    return result


def get_updates(token: str, offset=None, *, getter=_get) -> list:
    """Poll getUpdates (timeout=0) and return the `result` list (or [])."""
    url = f"{API}/bot{token}/getUpdates?timeout=0"
    if offset is not None:
        url += f"&offset={offset}"
    data = getter(url) or {}
    return data.get("result", []) or []


# Named seam so ratings_ingest can default to (token, offset=...) -> updates list.
get_updates_getter = get_updates
