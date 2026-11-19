"""THE ACCOUNT'S HISTORY READS (Portfolio mandate, lot B, §1.4 and §1.12). Written before the module: `portfolio` at
most once a minute, its last answer kept with its instant when a read fails and never a zero; every fill of the
account past `userFills`' 2 000 rows, once each; the ledger read on from its last row; each network's caches in its
own folder, never at the root."""
from __future__ import annotations

import json

import pytest

from openinterests.account import history as ah
from openinterests.research.momentum_breakout import network
from tests.account_scene import mine

PERIOD = {"accountValueHistory": [[1, "10.0"]], "pnlHistory": [[1, "0.0"]], "vlm": "0.0"}
ANSWER = [[p, PERIOD] for p in ah.PERIODS]


class Reader:
    """A double of `network.reader`: answers by request type, records each request; `down` makes it fail."""

    def __init__(self, **answers):
        self.answers, self.asked, self.down = answers, [], False

    def __call__(self, body):
        self.asked.append(body)
        if self.down:
            raise OSError("down")
        got = self.answers[body["type"]]
        return got(body) if callable(got) else got


def test_portfolio_is_read_at_most_once_a_minute(tmp_path):
    read = Reader(portfolio=ANSWER)
    first = ah.portfolio(tmp_path, "testnet", "0xabc", now_ms=100_000, read=read)
    again = ah.portfolio(tmp_path, "testnet", "0xabc", now_ms=159_999, read=read)
    assert first == again == {"periods": dict(ANSWER), "at_ms": 100_000, "fresh": True} and len(read.asked) == 1
    ah.portfolio(tmp_path, "testnet", "0xabc", now_ms=160_000, read=read)
    assert len(read.asked) == 2


def test_a_failed_read_keeps_the_last_answer_with_its_instant(tmp_path):
    read = Reader(portfolio=ANSWER)
    ah.portfolio(tmp_path, "testnet", "0xabc", now_ms=100_000, read=read)
    read.down = True
    got = ah.portfolio(tmp_path, "testnet", "0xabc", now_ms=400_000, read=read)
    assert got == {"periods": dict(ANSWER), "at_ms": 100_000, "fresh": False}
    #: the failed read counts in the minute
    ah.portfolio(tmp_path, "testnet", "0xabc", now_ms=430_000, read=read)
    assert len(read.asked) == 2


def test_never_read_is_none_never_zero(tmp_path):
    read = Reader(portfolio=ANSWER)
    read.down = True
    assert ah.portfolio(tmp_path, "testnet", "0xabc", now_ms=1, read=read) is None
    assert ah.portfolio(tmp_path, "testnet", "0xabc", now_ms=2, read=Reader(portfolio=[["day", PERIOD]])) is None


def _fill(tid, time):
    return {"tid": tid, "time": time, "coin": "BTC", "closedPnl": "0", "fee": "0"}


def test_past_2000_fills_the_history_is_paged_forward_by_time(tmp_path):
    history = [_fill(i, 1000 + i // 3) for i in range(4500)]       # three fills a millisecond: pages split them

    def by_time(body):
        return [x for x in history if x["time"] >= body["startTime"]][:ah.FILLS_CAP]
    read = Reader(userFills=history[-ah.FILLS_CAP:], userFillsByTime=by_time)
    got = ah.account_fills(tmp_path, "testnet", "0xabc", now_ms=10_000, read=read)
    assert [x["tid"] for x in got["rows"]] == list(range(4500)) and got["complete_from_ms"] is None
    assert [b["type"] for b in read.asked] == ["userFills"] + ["userFillsByTime"] * 3
    #: a minute later, read on from the last fill kept: the new one only, never twice the same
    history.append(_fill(4500, 3000))
    got = ah.account_fills(tmp_path, "testnet", "0xabc", now_ms=70_000, read=read)
    assert [x["tid"] for x in got["rows"]] == list(range(4501)) and read.asked[-1]["startTime"] == 2499


def test_past_hyperliquid_s_10000_fills_the_reader_says_from_when_they_are_complete(tmp_path):
    #: the account made 12 000 fills; `userFillsByTime` serves the 10 000 most recent only
    served = [_fill(i, 1000 + i) for i in range(2000, 12_000)]

    def by_time(body):
        return [x for x in served if x["time"] >= body["startTime"]][:ah.FILLS_CAP]
    read = Reader(userFills=served[-ah.FILLS_CAP:], userFillsByTime=by_time)
    got = ah.account_fills(tmp_path, "testnet", "0xabc", now_ms=1, read=read)
    assert len(got["rows"]) == 10_000 and got["complete_from_ms"] == 3000
    served.append(_fill(12_000, 13_000))
    assert ah.account_fills(tmp_path, "testnet", "0xabc", now_ms=60_001, read=read)["complete_from_ms"] == 3000


def test_under_2000_fills_one_read_is_the_history(tmp_path):
    read = Reader(userFills=[_fill(2, 20), _fill(1, 10)])
    assert [x["tid"] for x in ah.account_fills(tmp_path, "testnet", "0xabc", now_ms=1, read=read)["rows"]] == [1, 2]
    assert len(read.asked) == 1


def test_an_unread_part_is_none_never_an_empty_history(tmp_path):
    read = Reader()
    read.down = True
    for reader in (ah.account_fills, ah.ledger, ah.funding):
        assert reader(tmp_path, "testnet", "0xabc", now_ms=1, read=read) is None, reader


DEPOSIT = {"time": 5, "hash": "0x1", "delta": {"type": "deposit", "usdc": "10.0"}}
SEND = {"time": 9, "hash": "0x2", "delta": {"type": "send", "amount": "3.0"}}


def test_the_ledger_is_read_on_from_its_last_row(tmp_path):
    rows = [DEPOSIT]
    read = Reader(userNonFundingLedgerUpdates=lambda b: [x for x in rows if x["time"] >= b["startTime"]])
    assert ah.ledger(tmp_path, "testnet", "0xabc", now_ms=100_000, read=read) == [DEPOSIT]
    assert ah.ledger(tmp_path, "testnet", "0xabc", now_ms=100_001, read=read) == [DEPOSIT]
    asked = len(read.asked)
    rows.append(SEND)
    assert ah.ledger(tmp_path, "testnet", "0xabc", now_ms=200_000, read=read) == [DEPOSIT, SEND]
    assert read.asked[asked]["startTime"] == 5


def test_funding_is_trades_pages_in_the_network_s_folder(tmp_path):
    row = {"time": 7, "delta": {"type": "funding", "coin": "BTC", "usdc": "-0.1"}}
    read = Reader(userFunding=[row])
    assert ah.funding(tmp_path, "testnet", "0xabc", now_ms=100_000, read=read) == [row]
    assert ah.funding(tmp_path, "testnet", "0xabc", now_ms=100_500, read=read) == [row] and len(read.asked) == 1


@pytest.mark.parametrize("net", network.NETWORKS)
def test_each_network_keeps_its_own_caches_never_at_the_root(tmp_path, net):
    read = Reader(portfolio=ANSWER, userFills=[_fill(1, 1)], userNonFundingLedgerUpdates=[DEPOSIT],
                  userFunding=[])
    for reader in (ah.portfolio, ah.account_fills, ah.ledger, ah.funding):
        reader(tmp_path, net, "0xabc", now_ms=100_000, read=read)
    #: AND THE ACCOUNT'S OWN, UNDER ITS ADDRESS (plan A2, lot L2)
    assert sorted(str(p.relative_to(mine(tmp_path, net))) for p in mine(tmp_path, net).rglob("*.json")) == sorted(
        [ah.PORTFOLIO_FILE, ah.FILLS_FILE, ah.LEDGER_FILE, "portfolio/web-funding.json"])
    assert [p.name for p in tmp_path.iterdir()] == [net] and [p.name for p in (tmp_path / net).iterdir()] == ["accounts"]
    assert json.loads((mine(tmp_path, net) / ah.FILLS_FILE).read_text())["rows"] == [_fill(1, 1)]


def test_the_default_reader_is_the_network_s(monkeypatch):
    seen = []
    monkeypatch.setattr(network, "reader", lambda net: seen.append(net) or (lambda body: ANSWER))
    ah._asker("mainnet")({"type": "portfolio"})
    assert seen == ["mainnet"]


def test_each_request_is_counted_in_the_shared_minute(tmp_path):
    counted = []

    class Pacer:
        def count(self, w):
            counted.append(w)
    ah.portfolio(tmp_path, "testnet", "0xabc", now_ms=1, read=Reader(portfolio=ANSWER), pacer=Pacer())
    assert counted == [20]
