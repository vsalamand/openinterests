"""QUIET AT THE LIMITS, THE SENDING SIDE (epic-spotting-notifications, S3; technical design AD-9, AD-14, AD-21): a limit
reached, one quiet notice that day and no event message until 00:00 UTC, each logged « quieted »; the counters unread
for 15 minutes, alerts held and each logged « dropped » counters_unread, never a message about it; the notice refused
sent again at the next run, uncertain never; the job reads nothing for an account without a limit, sends nothing on
Testnet; the next day, active again."""
from __future__ import annotations

import json
import sys
from decimal import Decimal as D
from pathlib import Path

import pytest

from openinterests.account import files as af
from openinterests.spotting import detect as dt
from openinterests.spotting import counters as ct
from openinterests.spotting import quiet as qt
from openinterests.spotting import send as sd
from openinterests.spotting import store
from tests.test_spotting_counters import ADDR, DAY, H, MIN, Info, _account, fill, funding

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "machine"))
import spotting_counters  # noqa: E402

CHAT, TOKEN = 4242, "123:abc"
LOSING = dict(fills=[fill("AVAX", "B", "10", "40", DAY + 2 * H, fee="0.2"),
                     fill("AVAX", "A", "10", "28.2", DAY + 5 * H, "10", fee="0.2")],
              funding=[funding("AVAX", "-1.6", DAY + 4 * H)])


class Telegram:
    def __init__(self, *fail):
        self.calls, self.fail = [], list(fail)

    def __call__(self, token, payload, *, timeout=None):
        assert token == TOKEN and payload["chat_id"] == CHAT, payload
        self.calls.append(payload)
        if self.fail:
            raise self.fail.pop(0)
        return {"message_id": len(self.calls)}


def _event_line(close):
    e = {"id": dt.event_id("SOL", dt.RECLAIM, ["PDH"], close), "coin": "SOL", "kind": dt.RECLAIM,
         "levels": [{"name": "PDH", "price": "10"}], "close_ms": close, "close": "9.9", "mean_rate": None,
         "move": "down", "oi_usd": "1000"}
    return {"event": e, "readings": [], "agrees": True}


def _read(folder, info, at):
    return ct.read(folder, ADDR, now_ms=at, info=info, mark_00=lambda c, s: D("100000"))


def _notice(folder, tg, at):
    return qt.notice(folder, CHAT, now_ms=at, token=TOKEN, call=tg, sleep=lambda s: None, now=lambda: at)


def test_the_limit_reached_sends_one_notice_and_quiets_the_day_until_00_00(tmp_path):
    """SP-UJ-3: 2.15 % of a 2 % limit; the quiet notice, once; then each event message logged « quieted »."""
    folder = _account(tmp_path)
    at = DAY + 11 * H + 20 * MIN
    assert _read(folder, Info(**LOSING), at)["reached"] == ct.DAY_LOSS
    tg = Telegram()
    got = _notice(folder, tg, at)
    assert got["fate"] == qt.NOTICE and got["reason"] == ct.DAY_LOSS
    assert tg.calls[0]["text"] == "<b>No alerts until 00:00 UTC</b>\nDaily loss 2.15% · limit 2%"
    assert tg.calls[0]["parse_mode"] == "HTML" and "reply_markup" not in tg.calls[0]
    assert [x["fate"] for x in store.fates(folder, "quiet-2026-12-17", at)] == [qt.NOTICE_SENDING, qt.NOTICE]
    #: THE NEXT RUNS: nothing sent again that day, whatever the reads say
    assert _notice(folder, tg, at + 5 * MIN) is None and len(tg.calls) == 1
    _read(folder, Info(**LOSING), at + 10 * MIN)
    assert ct.state(folder, at + 10 * MIN) == ct.QUIET
    #: AN EVENT AT THE NEXT CLOSE: quieted with its limit, never sent, never later (SP-REQ-44)
    close = DAY + 12 * H
    line = _event_line(close)
    out = sd.deliver(folder, CHAT, close, [line], token=TOKEN, base="b", now=lambda: close + 5 * MIN, call=tg,
                     sleep=lambda s: None, gate=lambda: qt.gate(folder, close + 5 * MIN))
    assert [(x["fate"], x["reason"]) for x in out] == [(qt.QUIETED, "quiet_day_loss")] and len(tg.calls) == 1
    #: 00:00 UTC: active again, the next day's notice its own
    assert ct.state(folder, DAY + 24 * H + MIN) != ct.QUIET


def test_the_trades_notice_says_the_count_and_the_limit(tmp_path):
    line = {"reached": ct.TRADES, "trades": 3, "limits_effective": {"trades_per_day": 3}}
    assert qt.notice_text(line) == "<b>No alerts until 00:00 UTC</b>\nTrades today 3 · limit 3"


def test_a_refused_notice_is_sent_at_the_next_run_an_uncertain_one_never(tmp_path):
    folder = _account(tmp_path)
    at = DAY + 11 * H
    _read(folder, Info(**LOSING), at)
    tg = Telegram(sd.Refused(403, "bot was blocked"))
    assert _notice(folder, tg, at)["fate"] == sd.REFUSED
    assert _notice(folder, tg, at + 5 * MIN)["fate"] == qt.NOTICE and len(tg.calls) == 2
    other = tmp_path / "other"
    other.mkdir()
    folder2 = _account(other)
    _read(folder2, Info(**LOSING), at)
    tg2 = Telegram(sd.Uncertain("timeout"))
    assert _notice(folder2, tg2, at)["reason"] == sd.UNCERTAIN
    assert _notice(folder2, tg2, at + 5 * MIN) is None and len(tg2.calls) == 1
    #: A 429 WHOSE WAIT LEAVES NO ROOM: its call never left, the notice is sent at the next run (adversarial review,
    #: finding 4)
    third = tmp_path / "third"
    third.mkdir()
    folder3 = _account(third)
    _read(folder3, Info(**LOSING), at)
    clock = {"t": at}
    tg3 = Telegram(sd.Refused(429, "Too Many Requests", retry_after=50))
    got = qt.notice(folder3, CHAT, now_ms=at, token=TOKEN, call=tg3,
                    sleep=lambda s: clock.update(t=clock["t"] + int(s * 1000)), now=lambda: clock["t"])
    assert (got["fate"], got["reason"]) == (sd.DROPPED, sd.LATE)
    assert _notice(folder3, tg3, at + 5 * MIN)["fate"] == qt.NOTICE and len(tg3.calls) == 2


def test_counters_unread_for_15_minutes_hold_the_alerts_without_a_word(tmp_path):
    """SP-REQ-48: the last successful read at 11:20, the reads failing since; at 11:36, the message dropped
    counters_unread — no message about it, no quiet notice."""
    folder = _account(tmp_path)
    ok = _read(folder, Info(dexes={"": {"assetPositions": [], "marginSummary": {"accountValue": "10000"}}}),
               DAY + 11 * H + 20 * MIN)
    assert ok["ok"] and ok["reached"] is None
    _read(folder, Info(broken={""}), DAY + 11 * H + 25 * MIN)
    assert ct.state(folder, DAY + 11 * H + 34 * MIN) == ct.ACTIVE
    v = ct.view(folder, DAY + 11 * H + 36 * MIN)
    assert v["state"] == ct.HELD and v["since"] == DAY + 11 * H + 35 * MIN
    tg = Telegram()
    close = DAY + 12 * H
    line = _event_line(close)
    out = sd.deliver(folder, CHAT, close, [line], token=TOKEN, base="b", now=lambda: close + MIN, call=tg,
                     sleep=lambda s: None, gate=lambda: qt.gate(folder, close + MIN))
    assert [(x["fate"], x["reason"]) for x in out] == [(sd.DROPPED, qt.UNREAD)] and tg.calls == []
    assert _notice(folder, tg, close + MIN) is None and tg.calls == []


def test_an_account_without_a_limit_reads_no_counters(tmp_path):
    folder = _account(tmp_path, limits=())
    info = Info()
    got = qt.run(tmp_path, address=ADDR, account_dir=folder, now_ms=DAY + H,
                 read=lambda d, a: _read(d, info, DAY + H))
    assert got["skipped"] == "no limit" and info.calls == []
    assert ct.state(folder, DAY + 23 * H) == ct.ACTIVE


def _environ(tmp_path, net):
    return {"OI_NETWORK": net, "OI_MOMENTUM_DIR": str(tmp_path), sd.OPERATOR_ENV: ADDR,
            sd.TOKEN_ENV: TOKEN, sd.CHAT_ENV: str(CHAT)}


@pytest.mark.parametrize("net", ["mainnet", "testnet"])
def test_the_job_reads_writes_and_sends_only_on_mainnet(tmp_path, net):
    folder = af.account_root(tmp_path, ADDR, net)
    folder.mkdir(parents=True)
    (folder / "profile.json").write_text(json.dumps({
        "allocated_usd": "10000", "allocated_history": [{"at_ms": DAY - 30 * H, "usd": "10000"}],
        "spotting": {"limits": [{"at_ms": DAY - H, "day_loss_pct": "2", "trades_per_day": None}]}}))
    info, tg = Info(**LOSING), Telegram()
    reads = lambda root, n, clock, sleep: (info, lambda c, s: D("100000"), lambda: {"weight": 0, "waited_s": 0})  # noqa
    code = spotting_counters.main(_environ(tmp_path, net), clock=lambda: (DAY + 11 * H) / 1000,
                                  sleep=lambda s: None, call=tg, reads=reads)
    assert code == 0
    [line] = ct.lines(folder, "2026-12-17")
    assert line["reached"] == ct.DAY_LOSS
    assert len(tg.calls) == (1 if net == "mainnet" else 0)
    #: THE S1 CHAT IN USE, WRITTEN FOR HIS CARD (story 7.4): the flag, never the chat
    assert json.loads((tmp_path / "spotting" / "followed.json").read_text()) == {"address": ADDR, "s1": True}
    [run] = store._lines(tmp_path / "spotting" / "counters-runs-2026-12-17.jsonl")
    assert run["ok"] and run["net"] == net and ("notice" in run) == (net == "mainnet")


def test_the_hourly_run_reads_the_counters_before_its_message_and_is_quieted(tmp_path):
    """AD-9, SP-REQ-61: with a limit set, one read before the close's message; that read reaching the limit, the event
    is logged « quieted » and Telegram is never called — the notice is the counters job's alone."""
    from tests import test_spotting_run as tr
    folder = tmp_path / "mainnet" / "accounts" / tr.OP
    folder.mkdir(parents=True)
    (folder / "profile.json").write_text(json.dumps({
        "allocated_usd": "10000", "allocated_history": [{"at_ms": 0, "usd": "10000"}],
        "spotting": {"limits": [{"at_ms": tr.MONDAY - H, "day_loss_pct": None, "trades_per_day": 1}]}}))
    reads = []

    def counters(address, account_dir):
        reads.append(address)
        line = {"t_ms": tr.CLOSE + 4 * MIN, "ok": True, "day": "2026-12-14", "trades": 1, "reached": ct.TRADES,
                "limits_effective": {"trades_per_day": 1}}
        ct.write(account_dir, line)
        return line
    x, tg, _ = tr._inputs(tmp_path, counters=counters)
    got = tr.sr.run(tmp_path, x, net="mainnet", base=tr.BASE)
    assert reads == [tr.OP] and tg.calls == [] and got["sent"] == 0
    [e] = store.events_at(tmp_path, tr.CLOSE)
    assert [(x_["fate"], x_["reason"]) for x_ in store.fates(folder, e["id"], tr.CLOSE)] == [
        (qt.QUIETED, "quiet_trades")]
    #: A RERUN: THE CLOSE DECIDED, NO READ ASKED (review of S3, finding 4)
    x2, tg2, _ = tr._inputs(tmp_path, at=tr.CLOSE + 7 * MIN, counters=counters)
    tr.sr.run(tmp_path, x2, net="mainnet", base=tr.BASE)
    assert reads == [tr.OP] and tg2.calls == []


@pytest.mark.parametrize("limit", (True, False))
def test_a_ticket_filled_before_the_hourly_run_s_message_is_sent_once(tmp_path, limit):
    """Adversarial review of 9034205d, D1 (story 7.3): the account's `filled` logged before the run's message — with a
    limit, the counters still read before it (never « dropped counters_unread »); without, no read. Sent once either
    way; a rerun in the window sends nothing."""
    from tests import test_spotting_run as tr
    folder = tmp_path / "mainnet" / "accounts" / tr.OP
    folder.mkdir(parents=True)
    if limit:
        (folder / "profile.json").write_text(json.dumps({
            "allocated_usd": "10000", "allocated_history": [{"at_ms": 0, "usd": "10000"}],
            "spotting": {"limits": [{"at_ms": tr.MONDAY - H, "day_loss_pct": None, "trades_per_day": 3}]}}))
    reads = []

    def counters(address, account_dir):
        reads.append(address)
        line = {"t_ms": tr.CLOSE + 4 * MIN, "ok": True, "day": "2026-12-14", "trades": 0, "reached": None,
                "limits_effective": {"trades_per_day": 3}}
        ct.write(account_dir, line)
        return line

    def chat_after_a_press(x):
        chat = x.chat

        def pressed(address):
            #: THE PRESS AT :04, ITS LINE LOGGED BEFORE THE RUN'S MESSAGE (the events written, the send to come)
            if address == tr.OP:
                for e in store.events_at(tmp_path, tr.CLOSE):
                    if not store.fates(folder, e["id"], tr.CLOSE):
                        store.log(folder, {"t_ms": tr.CLOSE + 4 * MIN, "event_id": e["id"], "fate": sd.FILLED,
                                           "coin": e["coin"], "kind": e["kind"], "direction": "long"})
            return chat(address)
        x.chat = pressed
        return x
    x, tg, _ = tr._inputs(tmp_path, counters=counters)
    got = tr.sr.run(tmp_path, chat_after_a_press(x), net="mainnet", base=tr.BASE)
    assert len(tg.calls) == 1 and got["sent"] == 1 and reads == ([tr.OP] if limit else [])
    [e] = store.events_at(tmp_path, tr.CLOSE)
    assert [x_["fate"] for x_ in store.fates(folder, e["id"], tr.CLOSE)] == [sd.FILLED, sd.SENDING, sd.SENT]
    x2, tg2, _ = tr._inputs(tmp_path, at=tr.CLOSE + 7 * MIN, counters=counters)
    tr.sr.run(tmp_path, x2, net="mainnet", base=tr.BASE)
    assert tg2.calls == [] and reads == ([tr.OP] if limit else [])


def test_the_hourly_run_without_a_limit_reads_no_counters(tmp_path):
    from tests import test_spotting_run as tr
    reads = []
    x, tg, _ = tr._inputs(tmp_path, counters=lambda a, d: reads.append(a))
    tr.sr.run(tmp_path, x, net="mainnet", base=tr.BASE)
    assert reads == [] and len(tg.calls) == 1
