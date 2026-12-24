"""THE SEND LOOP (technical design AD-9, AD-10, AD-18): one way to a chat, each message at most once and within 15
minutes of its close, every fate in the account's log before and after the Telegram call.

Spotting sends through its own call rather than `notify.telegram.send_message`, which resends as plain text on any
error, timeouts included, and keeps neither the HTTP code nor `retry_after`: here only Telegram's parse error is resent
as plain text, a 429 waits once, and a call whose answer never came is never resent."""
from __future__ import annotations

import http.client
import json
import re
import time
import urllib.error
import urllib.request
from decimal import Decimal
from pathlib import Path

from openinterests.spotting import detect as dt
from openinterests.spotting import store
from openinterests.spotting import texts as tx

API = "https://api.telegram.org"
WINDOW_MS = 15 * 60_000
TIMEOUT_S = 20
TOKEN_ENV, CHAT_ENV = "OI_TG_TOKEN_AGENT", "OI_TG_CHAT_AGENT"
#: SPOTTING'S OPERATOR, ITS OWN SETTING (adversarial review of its Mainnet rendering, 2026-12-17): Mainnet names no
#: operator for the app (no `operator.json`: writing one would install the starting strategies under it and give it the
#: operator's pages); its spotting unit names the account it follows here, Testnet's operator (Vincent, 2026-12-17:
#: « Celui de Testnet »). Absent, the app's operator, as on Testnet
OPERATOR_ENV = "OI_SPOTTING_OPERATOR"
_ADDRESS = re.compile(r"0x[0-9a-fA-F]{40}")
SENDING, SENT, DROPPED, REFUSED = "sending", "sent", "dropped", "refused"
#: WHAT THE ACCOUNT DID WITH AN ALERT: its page opened (story 7.3, AD-17), a trade closed from it (`spotting.report`),
#: its ticket filled from the event (story 7.3, AD-8)
OPENED, TRADED, FILLED = "opened", "traded", "filled"
#: THE ACCOUNT'S OWN FATES, NEVER A SEND'S (adversarial review of 9034205d, D1): a ticket filled from the event before
#: its message left never stops the message
ACTED = (OPENED, TRADED, FILLED)
#: THE SCAN'S MESSAGES ALONE (`until_ms`): certainly not sent, and time left in its window for the next run to try again
WAITING = "waiting"


def _last(account_dir, event_id: str, close_ms: int) -> dict:
    """The last line of the send's own for `event_id`, never one of the account's (`ACTED`); {} when it has none."""
    return next((x for x in reversed(store.fates(account_dir, event_id, close_ms)) if x.get("fate") not in ACTED), {})


def decided(account_dir, event_id: str, close_ms: int) -> bool:
    """Whether the send of `event_id` to this account is already decided: a fate of the send's own in its log
    (sending, sent, dropped, refused, a gate's), one tried again apart (`WAITING`)."""
    return _last(account_dir, event_id, close_ms).get("fate") not in (None, WAITING)


def reached(account_dir, event_id: str, close_ms: int) -> bool:
    """Whether `event_id` arrived in this account's chat, or may have: sent, its answer never came, or cut in its call."""
    x = _last(account_dir, event_id, close_ms)
    return x.get("fate") in (SENT, SENDING) or (x.get("fate"), x.get("reason")) == (DROPPED, UNCERTAIN)


#: THE ACCOUNT'S HISTORY RECORD (`account.insights.FILE`), read here as a file
HISTORY_FILE = "history-insights.json"
LATE, TELEGRAM, UNCERTAIN = "late", "telegram", "uncertain"
#: WHY A MESSAGE WAITS FOR THE NEXT RUN
TOO_MANY, PASS_ENDED = "telegram 429", "pass ended"
#: THE LAST CALL LEAVES WITH THIS MUCH OF THE WINDOW LEFT: a name resolved, a connection and its TLS opened
LAST_CALL_MS = 15_000


class Refused(Exception):
    """Telegram answered with an error: its HTTP code, its description, its `retry_after` on a 429."""

    def __init__(self, code: int, description: str = "", retry_after: "float | None" = None):
        super().__init__(f"telegram {code}: {description}")
        self.code, self.description, self.retry_after = code, description, retry_after

    @property
    def parse_error(self) -> bool:
        return self.code == 400 and "parse" in self.description.lower()


class Uncertain(Exception):
    """No answer came after the request left (a timeout, the network): the message may have arrived."""


def sort_key(line: dict, stats: "dict | None" = None) -> tuple:
    """Contract `sort_key`, each key highest first: traded alerts of the same kind and agreement, net dollars on the
    coin, opened alerts on the coin (`learned`), spot agreeing, open interest in dollars."""
    stats = stats or {}
    e = line["event"]
    return ((stats.get("traded") or {}).get((e["kind"], bool(line.get("agrees"))), 0),
            Decimal(str((stats.get("net_usd") or {}).get(e["coin"], 0))),
            (stats.get("opened") or {}).get(e["coin"], 0),
            1 if line.get("agrees") else 0,
            Decimal(str(e.get("oi_usd") or 0)))


def learned(account_dir) -> dict:
    """THE THREE LEARNED KEYS OF AN ACCOUNT (S5: SP-REQ-18 to SP-REQ-20), from its files only: its alerts traded ever by
    `(kind, agrees)` and opened by coin, each alert once (its log), its trades' summed net by coin (its history record,
    `account.insights`). The record unread: no net for any coin, every line the same key. The scan's messages
    (`dt.TRENDING`) are no alert of its watchlist: not counted."""
    traded, opened, net = {}, {}, {}
    for x in store.log_lines(account_dir):
        if x.get("kind") == dt.TRENDING:
            continue
        if x.get("fate") == TRADED:
            traded.setdefault((x.get("kind"), bool(x.get("agrees"))), set()).add(x.get("event_id"))
        elif x.get("fate") == OPENED:
            opened.setdefault(x.get("coin"), set()).add(x.get("event_id"))
    try:
        for t in json.loads((Path(account_dir) / HISTORY_FILE).read_text(encoding="utf-8"))["trades"]:
            net[t["coin"]] = net.get(t["coin"], Decimal(0)) + Decimal(t["net"])
    except (OSError, ValueError, KeyError, TypeError, ArithmeticError):
        net = {}
    return {"traded": {k: len(v) for k, v in traded.items()}, "net_usd": net,
            "opened": {k: len(v) for k, v in opened.items()}}


def ordered(lines: list, stats: "dict | None" = None) -> list:
    """The lines in sort order; a full tie by coin, then id, so that one close always reads the same."""
    by_name = sorted(lines, key=lambda x: (x["event"]["coin"], x["event"]["id"]))
    return sorted(by_name, key=lambda x: sort_key(x, stats), reverse=True)


def operator(root, environ, net: "str | None" = None) -> "str | None":
    """The account spotting follows, lower-cased: its own setting when given (an address, or None when it names none),
    else the app's operator (`account_files.operator`), None when that cannot be read."""
    raw = (environ or {}).get(OPERATOR_ENV)
    if raw is not None:
        return raw.strip().lower() if _ADDRESS.fullmatch(raw.strip()) else None
    from openinterests.account import files as account_files
    try:
        found = account_files.operator(root, net)
    except ValueError:
        return None
    return found.lower() if found else None


def chat_of(root, address: str, environ, net: "str | None" = None) -> "int | None":
    """THE ONLY WAY TO A CHAT ID (AD-10). S4: the chat linked in that account's own Profile (`link.chat`), read from its
    own folder; none linked, the account spotting followed before S4 keeps the operator's chat (its alerts never stop at
    the release, story 7.4's Notes), every other None."""
    if not address:
        return None
    from openinterests.account import files as account_files
    from openinterests.spotting import limits as lm, link
    try:
        own = link.chat(lm.profile_doc(account_files.account_root(root, address, net)))
    except (OSError, ValueError):
        own = None
    if own is not None:
        return own
    operator_ = operator(root, environ, net)
    raw = (environ or {}).get(CHAT_ENV)
    if not operator_ or not raw or (address or "").lower() != operator_:
        return None
    try:
        return int(raw)
    except ValueError:
        return None


def uses_s1(root, address: "str | None", environ, net: "str | None" = None) -> bool:
    """WHETHER THIS ACCOUNT'S ALERTS GO TO THE S1 CHAT (story 7.4): the operator with no chat of his own linked and
    `OI_TG_CHAT_AGENT` set — what `chat_of` resolves to; written by the jobs as `followed.json`'s `s1`."""
    from openinterests.account import files as account_files
    from openinterests.spotting import limits as lm, link
    if not address:
        return False
    try:
        own = link.chat(lm.profile_doc(account_files.account_root(root, address, net)))
    except (OSError, ValueError):
        own = None
    return own is None and chat_of(root, address, environ, net) is not None


def call(token: str, payload: dict, *, timeout: float = TIMEOUT_S, opener=urllib.request.urlopen,
         method: str = "sendMessage") -> dict:
    """`sendMessage` (or `method`): Telegram's `result`; `Refused` with its code, `Uncertain` when no answer came."""
    req = urllib.request.Request(f"{API}/bot{token}/{method}", data=json.dumps(payload).encode(),
                                 headers={"Content-Type": "application/json"})
    try:
        with opener(req, timeout=timeout) as r:
            body = json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        try:
            body = json.loads(exc.read().decode("utf-8"))
        except (OSError, ValueError):
            body = {}
        raise Refused(exc.code, str(body.get("description") or ""),
                      (body.get("parameters") or {}).get("retry_after")) from None
    except (urllib.error.URLError, OSError, ValueError, http.client.HTTPException) as exc:
        raise Uncertain(type(exc).__name__) from None
    if not isinstance(body, dict):
        raise Uncertain("body")
    if not body.get("ok"):
        raise Refused(int(body.get("error_code") or 0), str(body.get("description") or ""),
                      (body.get("parameters") or {}).get("retry_after"))
    return body.get("result") or {}


def markup(token: str, chat: int, message_id: int, reply_markup: "dict | None", *, call=call):
    """`editMessageReplyMarkup`: a message's keyboard replaced, or removed when `reply_markup` is None (the week's
    question asked again removes the old one's answers, technical design 2.6.0, AD-108) — by an EMPTY keyboard, never
    the field left out: the Bot API does not say its absence removes one, and `TransportTelegram` found it changes
    nothing (adversarial review of #1792 c7225082)."""
    body = {"chat_id": chat, "message_id": message_id,
            "reply_markup": reply_markup if reply_markup is not None else {"inline_keyboard": []}}
    return call(token, body, method="editMessageReplyMarkup")


def one(token: str, body: dict, *, call=call) -> tuple:
    """ONE `sendMessage`, no retry (an uncertain answer is never sent twice): `(fate, reason, message_id)`."""
    try:
        got = call(token, body)
    except Refused as exc:
        return REFUSED, f"telegram {exc.code}", None
    except Uncertain as exc:
        return DROPPED, f"{UNCERTAIN}: {exc}", None
    mid = got.get("message_id") if isinstance(got, dict) else None
    return (SENT, None, mid) if type(mid) is int else (DROPPED, UNCERTAIN, None)


def payload(chat: int, message: dict, *, html: bool = True) -> dict:
    out = {"chat_id": chat, "text": message["text"] if html else tx.plain(message["text"]),
           "link_preview_options": {"is_disabled": True}}
    if html:
        out["parse_mode"] = "HTML"
    if message["buttons"]:
        out["reply_markup"] = {"inline_keyboard": [[{"text": t, "url": u} for t, u in message["buttons"]]]}
    return out


def _line(t_ms, event, fate, *, reason=None, agrees=None, msg_id=None, description=None) -> dict:
    out = {"t_ms": t_ms, "event_id": event["id"], "fate": fate, "reason": reason, "coin": event["coin"],
           "kind": event["kind"], "agrees": agrees, "msg_id": msg_id}
    if description:
        #: SP-REQ-17: A REFUSAL KEEPS TELEGRAM'S OWN WORDS beside its code, the page's reason read from them
        out["description"] = str(description)[:200]
    return out


class Outcome(tuple):
    """`(fate, reason, msg_id)`, with Telegram's description of a refusal as `.description` (SP-REQ-17)."""

    def __new__(cls, fate, reason, msg_id, description=None):
        got = super().__new__(cls, (fate, reason, msg_id))
        got.description = description
        return got


def _attempt(token, chat, message, *, deadline_ms, now, call, sleep) -> tuple:
    """`(fate, reason, msg_id)` of one message: sent; refused with its code, Telegram's words as `.description`;
    dropped (telegram, uncertain, late)."""
    html, retried = True, False
    while True:
        #: NEVER PAST THE WINDOW (adversarial review): a call, a plain-text resend included, leaves only with the time
        #: a connection takes still left; its own wait bounded by what is left
        if deadline_ms - now() < LAST_CALL_MS:
            return DROPPED, LATE, None
        try:
            left = min(TIMEOUT_S, (deadline_ms - now()) / 1000)
            got = call(token, payload(chat, message, html=html), timeout=left)
            return SENT, None, got.get("message_id")
        except Uncertain:
            return DROPPED, UNCERTAIN, None
        except Refused as exc:
            if exc.parse_error and html:
                html = False
                continue
            if exc.code == 429:
                wait = float(exc.retry_after or 1)
                if retried or now() + wait * 1000 >= deadline_ms:
                    return DROPPED, TELEGRAM, None
                retried = True
                sleep(wait)
                continue
            if exc.code >= 500:
                return DROPPED, UNCERTAIN, None
            return Outcome(REFUSED, str(exc.code), None, exc.description)


def deliver(account_dir, chat: int, close_ms: int, lines: list, *, token: str, base: str, now, call=call,
            sleep=time.sleep, gate=None, window_ms: int = WINDOW_MS, compose=tx.messages,
            until_ms: "int | None" = None) -> list:
    """ONE CLOSE'S LINES TO ONE ACCOUNT'S CHAT. The lines with a send's fate already logged for this account (`decided`)
    are never sent again (at most once); past the close's 15 minutes each line is dropped late; a message the account's limits stop
    (`gate() -> (fate, reason)`: quiet, or the counters unread; S3, AD-9) has its events logged with that fate and is
    never sent, nor later (SP-REQ-44); else each message is logged « sending » for its events before the call and its
    outcome after. The log lines written.

    The scan's messages (`ring`) come the same way, with their own `window_ms`, their own text (`compose`, `texts.messages`'
    shape) and an instant their pass ends (`until_ms`), past which no wait of Telegram's goes: certainly not sent by then (a
    429, or no time left to call), a message still in its window is logged `WAITING`, not decided."""
    pending = [x for x in lines if not decided(account_dir, x["event"]["id"], close_ms)]
    deadline = close_ms + window_ms
    last = deadline if until_ms is None else min(deadline, until_ms)
    out = []

    def log(line):
        store.log(account_dir, line)
        out.append(line)
    if now() >= deadline:
        for x in pending:
            log(_line(now(), x["event"], DROPPED, reason=LATE, agrees=x.get("agrees")))
        return out
    by_id = {x["event"]["id"]: x for x in pending}
    for message in compose(close_ms, pending, base):
        group = [by_id[i] for i in message["events"]]
        if now() >= deadline:
            for x in group:
                log(_line(now(), x["event"], DROPPED, reason=LATE, agrees=x.get("agrees")))
            continue
        stopped = gate() if gate is not None else None
        if stopped is not None:
            for x in group:
                log(_line(now(), x["event"], stopped[0], reason=stopped[1], agrees=x.get("agrees")))
            continue
        for x in group:
            log(_line(now(), x["event"], SENDING, agrees=x.get("agrees")))
        got = _attempt(token, chat, message, deadline_ms=last, now=now, call=call, sleep=sleep)
        fate, reason, msg_id = got
        if until_ms is not None and fate == DROPPED and reason in (TELEGRAM, LATE) and deadline - now() >= LAST_CALL_MS:
            fate, reason = WAITING, TOO_MANY if reason == TELEGRAM else PASS_ENDED
        for x in group:
            log(_line(now(), x["event"], fate, reason=reason, agrees=x.get("agrees"), msg_id=msg_id,
                      description=getattr(got, "description", None)))
    return out
