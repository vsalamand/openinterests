from __future__ import annotations

import json
import re
import urllib.error
import urllib.request
from pathlib import Path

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
    except urllib.error.HTTPError as e:
        # The response BODY carries Telegram's reason (e.g. "can't parse
        # entities") and never the token — safe to surface for diagnosis.
        try:
            desc = json.loads(e.read().decode("utf-8", "ignore")).get("description", "")
        except Exception:
            desc = ""
        raise TelegramError(f"telegram POST {e.code}: {desc}") from None
    except (urllib.error.URLError, OSError, ValueError) as e:
        # Deliberately omit the URL (it embeds the token) from the message.
        raise TelegramError(f"telegram POST failed: {type(e).__name__}") from None


def _split_chunks(text: str, limit: int = _MAX) -> list:
    """Split on paragraph (double-newline) boundaries into <=limit-char chunks.

    A single paragraph longer than the limit is hard-split into limit-sized
    pieces so no chunk ever exceeds the cap.
    """
    if len(text) <= limit:
        return [text]
    # Prefer the appendix boundary (reader 2026-08-06): when a brief must be
    # split, message 1 should be the complete DECISION and message 2 the
    # collapsed detail — not an arbitrary cut in the middle of the plan.
    head, sep, tail = text.partition("<blockquote expandable>")
    if sep and len(head.rstrip()) <= limit and len(sep + tail) <= limit:
        return _balance_tags([head.rstrip(), sep + tail])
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
    return _balance_tags(chunks)


_TAG = re.compile(r"<(/?)(b|i|blockquote(?: expandable)?)>")


def _balance_tags(chunks: list) -> list:
    """Close any <b>/<i> left open at a chunk boundary and reopen it in the next.

    _split_chunks can cut inside a tag pair; Telegram then rejects BOTH chunks'
    HTML and the plain-text fallback shows literal tags (seen in production:
    '<i>' printed raw). Balancing per chunk keeps every chunk valid HTML.
    """
    out, carry = [], []
    for chunk in chunks:
        prefix = "".join(f"<{t}>" for t in carry)
        chunk = prefix + chunk
        stack = []
        for m in _TAG.finditer(chunk):
            closing, tag = m.group(1), m.group(2)
            if closing:
                # A closing tag carries no attributes ("</blockquote>"), so
                # match on the base tag name.
                if stack and stack[-1].split()[0] == tag.split()[0]:
                    stack.pop()
            else:
                stack.append(tag)
        chunk += "".join(f"</{t.split()[0]}>" for t in reversed(stack))
        out.append(chunk)
        carry = stack
    return out


def _strip_html(text: str) -> str:
    """Drop our <b>/<i>/<pre> tags + unescape entities → safe plain text (never 400s)."""
    text = re.sub(r"</?(?:b|i|pre|blockquote(?: expandable)?)>", "", text)
    return text.replace("&lt;", "<").replace("&gt;", ">").replace("&amp;", "&")


def send_message(token: str, chat_id, text: str, *, poster=_post) -> dict:
    """Send `text` to `chat_id`, splitting over the length cap. Return last result.

    Delivery is the priority: if a chunk's HTML is rejected by Telegram (a stray
    entity, an unbalanced tag), retry that chunk as PLAIN text — which can never
    fail on parsing — so a brief always gets through, just without the bold.
    """
    url = f"{API}/bot{token}/sendMessage"
    result: dict = {}
    for chunk in _split_chunks(text):
        base = {"chat_id": chat_id, "disable_web_page_preview": True}
        try:
            result = poster(url, {**base, "text": chunk, "parse_mode": "HTML"})
        except TelegramError:
            # HTML rejected — fall back to plain text (no parse_mode).
            result = poster(url, {**base, "text": _strip_html(chunk)})
    return result


def send_photo(token: str, chat_id, png_path, caption: str = "",
               *, opener=None) -> dict:
    """sendPhoto via multipart/form-data (the plan chart, reader ask
    2026-08-02). Raises TelegramError WITHOUT the token on failure."""
    import urllib.request as _rq
    import uuid
    data = Path(png_path).read_bytes()
    boundary = uuid.uuid4().hex
    parts = []
    for name, value in (("chat_id", str(chat_id)), ("caption", caption[:1000])):
        parts.append(f"--{boundary}\r\nContent-Disposition: form-data; "
                     f"name=\"{name}\"\r\n\r\n{value}\r\n".encode())
    parts.append(f"--{boundary}\r\nContent-Disposition: form-data; "
                 f"name=\"photo\"; filename=\"plan.png\"\r\n"
                 f"Content-Type: image/png\r\n\r\n".encode())
    body = b"".join(parts) + data + f"\r\n--{boundary}--\r\n".encode()
    req = _rq.Request(
        f"{API}/bot{token}/sendPhoto", data=body,
        headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
        method="POST")
    open_fn = opener or _rq.urlopen
    try:
        with open_fn(req, timeout=60) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        try:
            desc = json.loads(e.read().decode("utf-8", "ignore")).get("description", "")
        except Exception:
            desc = ""
        raise TelegramError(f"telegram sendPhoto {e.code}: {desc}") from None
    except (urllib.error.URLError, OSError, ValueError) as e:
        raise TelegramError(f"telegram sendPhoto failed: {type(e).__name__}") from None


