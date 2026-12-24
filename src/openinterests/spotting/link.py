"""EVERY ACCOUNT'S OWN CHAT, LINKED THROUGH THE PRODUCT'S BOT (epic-spotting-notifications, story 7.4; technical design
AD-10, AD-11; contract `linking`, `chat_resolver`):

- `issue(account_dir, now_ms)`: the Notifications page's link token, 32 random bytes as base64url without padding (43
  characters); only its sha256 kept, in `<account>/spotting/link-token.json` with its time, beside the account's other
  tokens still within their 15 minutes (the newest five: a page drawn again keeps the first link alive).
- `bind(root, token, chat_id, now_ms)`: called by the approval service alone, the bot's one `getUpdates` reader, on a
  private chat's `/start <token>`: the one account whose pending hash matches within 15 minutes, all its tokens deleted
  (one use, one link), then INSIDE THAT ACCOUNT (`account_files.acting`), never the service loop's configured one, `profile.json`'s
  `notifications.telegram = {chat_id, linked_at_ms}` and `spotting.on` true (SP-REQ-52). Unknown, used or expired: None.
- `<root>/spotting/bot.json`, `{username}`: the bot's name from `getMe`, written by the approval service at its start;
  without it the page offers no link, never a guessed name.
- `chat(doc)`, `on(doc)`, `since(doc)`, `last_alert(...)`: what the send loop, the counters job and the page read of an
  account, from its own files only; the page never calls Telegram."""
from __future__ import annotations

import base64
import contextlib
import fcntl
import hashlib
import hmac
import json
import os
import re
import secrets
from pathlib import Path

from openinterests.spotting import store

TOKEN_FILE, TOKEN_LOCK, BOT_FILE = "link-token.json", "link-token.lock", "bot.json"
#: A LINK TOKEN HOLDS 15 MINUTES, ONCE (AD-11); AN ACCOUNT KEEPS ITS NEWEST FIVE STILL HOLDING (a page drawn again)
LIFE_MS, PENDING_MOST = 15 * 60_000, 5
#: TELEGRAM'S `start` PARAMETER: up to 64 characters of `A-Z a-z 0-9 _ -`; ours exactly 43 (32 bytes, base64url)
TOKEN = re.compile(r"[A-Za-z0-9_-]{43}")
#: A BOT'S USERNAME AS TELEGRAM ALLOWS ONE: 5 to 32 letters, digits and underscores
USERNAME = re.compile(r"[A-Za-z0-9_]{5,32}")
_ADDRESS = re.compile(r"0x[0-9a-f]{40}")
SENT, REFUSED = "sent", "refused"
#: `notif.refused`'s reason, from Telegram's own description (COPY.md §3)
REASONS = (("bot was blocked", "bot blocked"), ("chat not found", "chat not found"))
REFUSED_WORDS = "refused"


def _replace(path: Path, doc: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    tmp.write_text(json.dumps(doc))
    os.replace(tmp, path)


def _digest(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


@contextlib.contextmanager
def _locked(account_dir):
    """THE PAGE'S ISSUE AND THE SERVICE'S BIND, ONE AT A TIME on an account's token (`flock` beside it)."""
    path = Path(account_dir) / store.DIR / TOKEN_LOCK
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(f, fcntl.LOCK_UN)


# -- the page's side ---------------------------------------------------------------------------------------------------

def issue(account_dir, now_ms: int) -> str:
    """A NEW LINK TOKEN for the account whose folder is `account_dir`: 43 characters; its hash added to the pending ones
    still within their 15 minutes, the newest `PENDING_MOST` kept: a second render (a reload, a second tab) never kills
    the link a first one drew (adversarial review of 9a11eb6b, 3). The bind spends them all: one link per account."""
    token = base64.urlsafe_b64encode(secrets.token_bytes(32)).rstrip(b"=").decode()
    now_ms = int(now_ms)
    with _locked(account_dir):
        held = [p for p in _pending(account_dir) if 0 <= now_ms - p["at_ms"] < LIFE_MS]
        held.append({"sha256": _digest(token), "at_ms": now_ms})
        _replace(Path(account_dir) / store.DIR / TOKEN_FILE, {"pending": held[-PENDING_MOST:]})
    return token


def bot(root) -> "str | None":
    """The bot's username as the approval service wrote it; None without the file or with a name Telegram never gives."""
    try:
        got = json.loads((Path(root) / store.DIR / BOT_FILE).read_text()).get("username")
    except (OSError, ValueError, AttributeError):
        return None
    return got if isinstance(got, str) and USERNAME.fullmatch(got) else None


def note_bot(root, username) -> bool:
    """`bot.json` written from `getMe`'s answer (atomic replace); a name Telegram never gives writes nothing."""
    if not isinstance(username, str) or not USERNAME.fullmatch(username):
        return False
    _replace(Path(root) / store.DIR / BOT_FILE, {"username": username})
    return True


def url(username: str, token: str) -> str:
    """Telegram's deep link: one tap opens the bot, its Start the second gesture."""
    return f"https://t.me/{username}?start={token}"


# -- the service's side ------------------------------------------------------------------------------------------------

def _pending(account_dir) -> list:
    """The account's pending tokens, `[{sha256, at_ms}]`, oldest first; none when unread or malformed."""
    try:
        got = json.loads((Path(account_dir) / store.DIR / TOKEN_FILE).read_text())
    except (OSError, ValueError):
        return []
    held = got.get("pending") if isinstance(got, dict) else None
    return [p for p in held if isinstance(p, dict) and isinstance(p.get("sha256"), str) and type(p.get("at_ms")) is int] \
        if isinstance(held, list) else []


def bind(root, token, chat_id, now_ms: int, *, username=None, net: "str | None" = None) -> "str | None":
    """CONTRACT `linking`: the account whose pending token `token` is, linked to `chat_id`; its address, or None (a
    token unknown, used or past its 15 minutes: nothing written). Called by the approval service alone. Only the folders
    already holding a pending token are opened: an unknown token creates no file and takes no lock anywhere (adversarial
    review of 9a11eb6b, 2)."""
    from openinterests.account import files as account_files
    if not isinstance(token, str) or not TOKEN.fullmatch(token) or type(chat_id) is not int:
        return None
    digest = _digest(token)
    for folder in account_files.accounts_with_data(root, net):
        address = folder.name
        if not _ADDRESS.fullmatch(address) or not (folder / store.DIR / TOKEN_FILE).is_file():
            continue
        with _locked(folder):
            hit = next((p for p in _pending(folder) if hmac.compare_digest(p["sha256"], digest)), None)
            if hit is None:
                continue
            #: ONE USE: every pending token of the account is gone, linked or late (one link per account)
            (folder / store.DIR / TOKEN_FILE).unlink()
        if not 0 <= int(now_ms) - hit["at_ms"] < LIFE_MS:
            return None
        #: INSIDE THE TOKEN'S ACCOUNT, NEVER THE SERVICE LOOP'S CONFIGURED ONE (AD-11)
        with account_files.acting(root, address):
            _write(root, chat_id, int(now_ms), username)
        return address
    return None


def _write(root, chat_id: int, now_ms: int, username) -> None:
    """`notifications.telegram` and `spotting.on` written over the account's Profile, every other key kept, under its
    one lock (a Profile not read refuses, nothing written)."""
    from openinterests.account import profile
    with profile.locked(root):
        whole = profile.to_write(root)
        notes = dict(whole["notifications"]) if isinstance(whole.get("notifications"), dict) else {}
        spot = dict(whole["spotting"]) if isinstance(whole.get("spotting"), dict) else {}
        tg = {"chat_id": chat_id, "linked_at_ms": now_ms}
        if isinstance(username, str) and USERNAME.fullmatch(username):
            tg["username"] = username
        notes["telegram"] = tg
        spot.update(on=True, on_at_ms=now_ms)
        profile._atomic(profile.profile_path(root), {**whole, "notifications": notes, "spotting": spot})


def set_on(root, on: bool, *, at_ms: int, address: "str | None" = None) -> "dict | None":
    """THE WATCHLIST ALERTS SWITCH (SP-REQ-51), in the account the request names (`address`): `spotting.on` and its
    time; None when no chat is linked (the switch is disabled then), nothing written — the followed account's alerts
    going to the S1 chat count as linked."""
    from openinterests.account import profile
    with profile.locked(root):
        whole = profile.to_write(root)
        if linked(root, address, whole) is None:
            return None
        spot = dict(whole["spotting"]) if isinstance(whole.get("spotting"), dict) else {}
        spot.update(on=bool(on), on_at_ms=int(at_ms))
        profile._atomic(profile.profile_path(root), {**whole, "spotting": spot})
    return spot


def set_trades(root, on: bool, *, address: "str | None" = None) -> "dict | None":
    """THE TRADE ALERTS SWITCH (framing 114-trade-alerts; Vincent, 2026-12-24: « par défaut, tu l'actives, mais je veux
    qu'on puisse la désactiver »): `spotting.trades`, as `set_on`; the watchlist's alerts untouched."""
    from openinterests.account import profile
    with profile.locked(root):
        whole = profile.to_write(root)
        if linked(root, address, whole) is None:
            return None
        spot = dict(whole["spotting"]) if isinstance(whole.get("spotting"), dict) else {}
        spot.update(trades=bool(on))
        profile._atomic(profile.profile_path(root), {**whole, "spotting": spot})
    return spot


# -- what an account's files say ---------------------------------------------------------------------------------------

def telegram(doc: dict) -> "dict | None":
    """`notifications.telegram` of a Profile when it names a chat; None otherwise."""
    got = (doc.get("notifications") or {}).get("telegram") if isinstance(doc.get("notifications"), dict) else None
    return got if isinstance(got, dict) and type(got.get("chat_id")) is int else None


def linked(root, address: "str | None", doc: dict) -> "dict | None":
    """THE ACCOUNT'S LINK AS ITS CARD READS IT: its own chat (`telegram`); none, the followed account whose alerts go to
    the S1 chat (`limits.s1`, written by the jobs that hold it) is linked too, `{}` (no chat id, no name: « Connected »);
    None otherwise."""
    from openinterests.spotting import limits as lm
    own = telegram(doc)
    if own is not None:
        return own
    if address and str(address).lower() == (lm.followed(root) or "") and lm.s1(root):
        return {}
    return None


def chat(doc: dict) -> "int | None":
    """CONTRACT `chat_resolver`, S4: the chat linked in that account's own Profile."""
    got = telegram(doc)
    return got["chat_id"] if got else None


def on(doc: dict, *, followed: bool = False) -> bool:
    """THE ACCOUNT'S ALERTS ON: `spotting.on` as last written; never written, on for the account spotting followed
    before S4 alone (its alerts never stop at this release), off for any other."""
    got = (doc.get("spotting") or {}).get("on") if isinstance(doc.get("spotting"), dict) else None
    return got if isinstance(got, bool) else bool(followed)


def trades(doc: dict) -> bool:
    """THE ALERTS DURING A TRADE (`stop_watch`: no stop, risk above plan, +1R): on until switched off."""
    return (doc.get("spotting") or {}).get("trades") is not False if isinstance(doc.get("spotting"), dict) else True


def since(doc: dict) -> int:
    """SINCE WHEN THE ACCOUNT'S ALERTS LEAVE: the later of its link and its last switch; 0 when neither was written. An
    event whose window had closed by then was never this account's to send, nor to log."""
    spot = doc.get("spotting") if isinstance(doc.get("spotting"), dict) else {}
    tg = telegram(doc) or {}
    return max(int(x) for x in (tg.get("linked_at_ms"), spot.get("on_at_ms"), 0) if type(x) is int)


def last_of(account_dir, doc: dict, now_ms: int) -> "dict | None":
    """THE ALERT ITS PAGE SAYS: the latest since the last switch (`since`); none, the latest since the chat was linked when
    it was REFUSED: alerts off then on never hide a bot still blocked, nor its « Reconnect »."""
    got = last_alert(account_dir, since(doc), now_ms)
    if got is None:
        at = (telegram(doc) or {}).get("linked_at_ms")
        got = last_alert(account_dir, at if type(at) is int else 0, now_ms)
        got = got if got and got["fate"] == REFUSED else None
    return got


def reason_words(description) -> str:
    """`notif.refused`'s reason: « bot blocked », « chat not found », else « refused »."""
    low = str(description or "").lower()
    return next((words for found, words in REASONS if found in low), REFUSED_WORDS)


def last_alert(account_dir, since_ms: int, now_ms: int) -> "dict | None":
    """THE ACCOUNT'S LATEST ALERT SINCE ITS LINK: `{fate, t_ms, words}` of its last event line sent or refused (the
    quiet notice is no alert); None when none left since `since_ms` in this month or the one before."""
    folder = Path(account_dir) / store.DIR
    for m in reversed(store._months(int(now_ms))[:2]):
        lines = [x for x in store._lines(folder / f"log-{m}.jsonl")
                 if x.get("fate") in (SENT, REFUSED) and x.get("kind") != "quiet"
                 and type(x.get("t_ms")) is int and x["t_ms"] >= since_ms]
        if lines:
            got = max(lines, key=lambda x: x["t_ms"])
            return {"fate": got["fate"], "t_ms": got["t_ms"],
                    "words": reason_words(got.get("description")) if got["fate"] == REFUSED else None}
    return None
