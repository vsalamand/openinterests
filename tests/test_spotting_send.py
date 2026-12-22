"""THE SEND LOOP (epic-spotting-notifications, S1; technical design AD-9, AD-10): at most once, within 15 minutes of the
close, every fate logged before and after the call; a strict Telegram double that accepts the operator's chat only."""
from __future__ import annotations

import io
import json
import urllib.error

import pytest

from openinterests.spotting import detect as dt
from openinterests.spotting import send as sd
from openinterests.spotting import store

CLOSE = 1_765_897_200_000  # 2026-12-16 15:00 UTC
CHAT, TOKEN, BASE = 4242, "123:abc", "https://app.openinterests.trade"
MIN = 60_000


class Telegram:
    """A STRICT DOUBLE: the token and the operator's chat only, each answer scripted (`Refused`, `Uncertain` or a
    result), every payload kept."""

    def __init__(self, *answers):
        self.answers, self.calls = list(answers), []

    def __call__(self, token, payload, *, timeout=None):
        assert token == TOKEN and payload["chat_id"] == CHAT, payload
        assert payload["link_preview_options"] == {"is_disabled": True}
        self.calls.append(payload)
        got = self.answers.pop(0) if self.answers else {"message_id": len(self.calls)}
        if isinstance(got, Exception):
            raise got
        return got


def _lines(n=2):
    out = []
    for i in range(n):
        coin = f"C{i}"
        e = {"id": dt.event_id(coin, dt.RECLAIM, ["PDH"], CLOSE), "coin": coin, "kind": dt.RECLAIM,
             "levels": [{"name": "PDH", "price": "10"}], "close_ms": CLOSE, "close": "9.9", "mean_rate": None,
             "move": "down", "oi_usd": str(1000 * (i + 1))}
        out.append({"event": e, "readings": [], "agrees": i == 0})
    return out


def _go(tmp_path, tg, *, at=CLOSE + 5 * MIN, lines=None, clock=None):
    t = {"now": at}
    sleeps = []

    def sleep(s):
        sleeps.append(s)
        t["now"] += int(s * 1000)
    out = sd.deliver(tmp_path, CHAT, CLOSE, lines or _lines(), token=TOKEN, base=BASE,
                     now=clock or (lambda: t["now"]), call=tg, sleep=sleep)
    return out, sleeps


def _fates(out):
    return [(x["coin"], x["fate"], x["reason"]) for x in out]


def test_one_message_logged_sending_then_sent_and_never_sent_again(tmp_path):
    tg = Telegram({"message_id": 77})
    out, _ = _go(tmp_path, tg)
    assert len(tg.calls) == 1 and tg.calls[0]["parse_mode"] == "HTML"
    #: THE LINES IN THE ORDER GIVEN (the run sorts them, `ordered`)
    assert [b["text"] for b in tg.calls[0]["reply_markup"]["inline_keyboard"][0]] == ["Open C0", "Open C1"]
    assert _fates(out) == [("C0", "sending", None), ("C1", "sending", None), ("C0", "sent", None), ("C1", "sent", None)]
    assert out[-1]["msg_id"] == 77
    #: A RERUN IN THE WINDOW: nothing resent
    again, _ = _go(tmp_path, Telegram())
    assert again == []


def test_the_open_interest_orders_two_lines_tied_on_spot_and_spot_agreeing_comes_first():
    lines = _lines(3)
    for x in lines:
        x["agrees"] = False
    assert [x["event"]["coin"] for x in sd.ordered(lines)] == ["C2", "C1", "C0"]
    lines[0]["agrees"] = True
    assert [x["event"]["coin"] for x in sd.ordered(lines)] == ["C0", "C2", "C1"]


def test_a_run_past_15_minutes_drops_every_line_late_without_a_call(tmp_path):
    tg = Telegram()
    out, _ = _go(tmp_path, tg, at=CLOSE + 16 * MIN)
    assert tg.calls == [] and {(f, r) for _, f, r in _fates(out)} == {("dropped", "late")}


def _logged(folder, e, fate, reason=None):
    store.log(folder, {"t_ms": CLOSE + MIN, "event_id": e["id"], "fate": fate, "reason": reason, "coin": e["coin"],
                       "kind": e["kind"]})


def test_a_ticket_filled_from_the_event_before_its_message_never_stops_the_message(tmp_path):
    """Adversarial review of 9034205d, D1 (story 7.3): the account pressed « Set … stop & target » at :04, its `filled`
    logged before the send — the message still leaves, once; what the account did (`opened`, `filled`, `traded`) is no
    fate of the send."""
    e = _lines(1)[0]["event"]
    _logged(tmp_path, e, sd.FILLED)
    tg = Telegram({"message_id": 9})
    out, _ = _go(tmp_path, tg, lines=_lines(1))
    assert len(tg.calls) == 1 and _fates(out) == [("C0", "sending", None), ("C0", "sent", None)]
    assert _go(tmp_path, Telegram(), lines=_lines(1))[0] == []
    assert not sd.decided(tmp_path / "other", e["id"], CLOSE)
    for fate in sd.ACTED:
        _logged(tmp_path / fate, e, fate)
        assert not sd.decided(tmp_path / fate, e["id"], CLOSE), fate


@pytest.mark.parametrize("fate,reason", (("quieted", "quiet_trades"), ("refused", "403"), ("a-future-fate", None)))
def test_a_send_decided_then_a_ticket_filled_is_never_sent_again(tmp_path, fate, reason):
    """At most once stays the rule: any fate but the account's own decides the send — quieted, refused, one not known
    yet — and a `filled` after it changes nothing on a rerun within the window."""
    e = _lines(1)[0]["event"]
    _logged(tmp_path, e, fate, reason)
    _logged(tmp_path, e, sd.FILLED)
    tg = Telegram()
    out, _ = _go(tmp_path, tg, at=CLOSE + 7 * MIN, lines=_lines(1))
    assert tg.calls == [] and out == []


def test_a_line_already_sending_is_never_sent_again(tmp_path):
    e = _lines(1)[0]["event"]
    store.log(tmp_path, {"t_ms": CLOSE, "event_id": e["id"], "fate": "sending", "coin": e["coin"], "kind": e["kind"]})
    tg = Telegram()
    out, _ = _go(tmp_path, tg, lines=_lines(1))
    assert tg.calls == [] and out == []


def test_a_429_waits_once_then_drops_the_message(tmp_path):
    tg = Telegram(sd.Refused(429, "Too Many Requests", 3), sd.Refused(429, "Too Many Requests", 3))
    out, sleeps = _go(tmp_path, tg)
    assert len(tg.calls) == 2 and sleeps == [3.0]
    assert {(f, r) for _, f, r in _fates(out) if f != "sending"} == {("dropped", "telegram")}


def test_a_429_whose_wait_passes_the_window_drops_at_once(tmp_path):
    tg = Telegram(sd.Refused(429, "Too Many Requests", 120))
    out, sleeps = _go(tmp_path, tg, at=CLOSE + 14 * MIN)
    assert len(tg.calls) == 1 and sleeps == []


def test_a_timeout_after_the_request_left_drops_uncertain_and_never_resends(tmp_path):
    tg = Telegram(sd.Uncertain("TimeoutError"))
    out, _ = _go(tmp_path, tg)
    assert len(tg.calls) == 1
    assert {(f, r) for _, f, r in _fates(out) if f != "sending"} == {("dropped", "uncertain")}
    tg2 = Telegram()
    _go(tmp_path, tg2)
    assert tg2.calls == []


def test_a_parse_error_resends_once_as_plain_text(tmp_path):
    tg = Telegram(sd.Refused(400, "Bad Request: can't parse entities: unexpected end tag"), {"message_id": 9})
    out, _ = _go(tmp_path, tg)
    assert "parse_mode" in tg.calls[0] and "parse_mode" not in tg.calls[1]
    assert "<b>" not in tg.calls[1]["text"] and tg.calls[1]["reply_markup"] == tg.calls[0]["reply_markup"]
    assert {f for _, f, _ in _fates(out)} == {"sending", "sent"}


@pytest.mark.parametrize("code,description", [(403, "Forbidden: bot was blocked by the user"),
                                              (400, "Bad Request: chat not found")])
def test_a_refusal_is_logged_with_its_code(tmp_path, code, description):
    tg = Telegram(sd.Refused(code, description))
    out, _ = _go(tmp_path, tg)
    assert len(tg.calls) == 1
    assert {(f, r) for _, f, r in _fates(out) if f != "sending"} == {("refused", str(code))}


def test_the_chat_is_the_operator_s_for_the_operator_s_account_only(tmp_path):
    op, other = "0x" + "Ab" * 20, "0x" + "cd" * 20
    (tmp_path / "operator.json").write_text(json.dumps({"address": op}))
    env = {sd.CHAT_ENV: str(CHAT)}
    assert sd.chat_of(tmp_path, op.lower(), env, "mainnet") == CHAT
    assert sd.chat_of(tmp_path, other, env, "mainnet") is None
    assert sd.chat_of(tmp_path, op, {}, "mainnet") is None
    #: SPOTTING'S OWN SETTING NAMES THE ACCOUNT IT FOLLOWS (Mainnet has no operator.json), OVER THE APP'S OPERATOR;
    #: ONE THAT NAMES NO ADDRESS NAMES NONE, NEVER THE APP'S IN ITS PLACE
    own = {**env, sd.OPERATOR_ENV: other}
    assert sd.operator(tmp_path, own, "mainnet") == other
    assert sd.chat_of(tmp_path, other, own, "mainnet") == CHAT and sd.chat_of(tmp_path, op, own, "mainnet") is None
    assert sd.operator(tmp_path, {sd.OPERATOR_ENV: "vincent"}, "mainnet") is None
    assert sd.operator(tmp_path / "none", {sd.OPERATOR_ENV: other.upper().replace("0X", "0x")}, "mainnet") == other


def _http_error(code, body):
    return urllib.error.HTTPError("u", code, "x", {}, io.BytesIO(json.dumps(body).encode()))


def test_the_call_keeps_the_http_code_and_retry_after():
    def opener(err):
        def o(req, timeout):
            raise err
        return o
    with pytest.raises(sd.Refused) as got:
        sd.call(TOKEN, {}, opener=opener(_http_error(429, {"ok": False, "description": "Too Many Requests",
                                                            "parameters": {"retry_after": 7}})))
    assert got.value.code == 429 and got.value.retry_after == 7
    with pytest.raises(sd.Uncertain):
        sd.call(TOKEN, {}, opener=opener(TimeoutError()))
    with pytest.raises(sd.Refused) as got:
        sd.call(TOKEN, {}, opener=opener(_http_error(400, {"description": "Bad Request: can't parse entities"})))
    assert got.value.parse_error


def test_no_call_leaves_without_the_time_a_connection_takes_a_plain_resend_included(tmp_path):
    """Adversarial review: at :14:50 nothing leaves; a parse error answered at :14:50 is never resent past the window."""
    clock = {"now": CLOSE + 14 * 60_000 + 50_000}
    calls = []

    def tg(token, payload, *, timeout=None):
        calls.append(timeout)
        raise AssertionError("no call this late")
    got = sd._attempt(TOKEN, CHAT, {"text": "x", "buttons": []}, deadline_ms=CLOSE + 15 * 60_000,
                      now=lambda: clock["now"], call=tg, sleep=lambda s: None)
    assert got == (sd.DROPPED, sd.LATE, None) and calls == []

    def parse_then_late(token, payload, *, timeout=None):
        calls.append(timeout)
        clock["now"] = CLOSE + 14 * 60_000 + 50_000
        raise sd.Refused(400, "Bad Request: can't parse entities", None)
    clock["now"] = CLOSE + 14 * 60_000
    got = sd._attempt(TOKEN, CHAT, {"text": "x", "buttons": []}, deadline_ms=CLOSE + 15 * 60_000,
                      now=lambda: clock["now"], call=parse_then_late, sleep=lambda s: None)
    assert got == (sd.DROPPED, sd.LATE, None) and calls == [20]
