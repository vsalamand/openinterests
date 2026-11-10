"""THE TRADE JOURNAL'S TRADES (Portfolio mandate rev. 3 §1.4): one line per trade closed on the account — a market's
fills from the position at zero to its return to zero —, its prices the size-weighted ones of its opening and closing
parts, its net Σ closedPnl − Σ fee. Fills of one instant are chained by their starting positions; a flip closes one
trade and opens the next; a position older than the fills kept counts nothing; spot fills are no trades."""
from __future__ import annotations

import json
from decimal import Decimal as D
from pathlib import Path

from openinterests.research.momentum_breakout import history_figures as hf

T = 1_793_000_000_000


def fill(t, side, sz, start, px, pnl="0", fee="0.01", d=None, coin="BTC", tid=0):
    signed = D(sz) if side == "B" else -D(sz)
    end = D(start) + signed
    if d is None:
        d = (("Open " if D(start) == 0 or (D(start) > 0) == (signed > 0) else "Close ")
             + ("Long" if (D(start) or signed) > 0 else "Short"))
    return {"coin": coin, "time": t, "side": side, "sz": sz, "startPosition": start, "px": px, "closedPnl": pnl,
            "fee": fee, "dir": d, "tid": tid, "oid": 1}


def test_open_in_two_fills_close_in_two_one_trade_its_weighted_prices_and_net():
    fills = [fill(T, "B", "1", "0", "100"), fill(T + 1, "B", "3", "1", "104"),
             fill(T + 9, "A", "2", "4", "110", pnl="13"), fill(T + 10, "A", "2", "2", "112", pnl="17")]
    [g] = hf.round_trips(fills)
    assert (g["coin"], g["side"], g["size"]) == ("BTC", "Long", D(4))
    assert g["entry"] == D("103") and g["exit"] == D("111")                 # (100 + 312) / 4 · (220 + 224) / 4
    assert g["net"] == D("30") - D("0.04") and g["fees"] == D("0.04") and g["closed_ms"] == T + 10


def test_a_flip_closes_one_trade_and_opens_the_next_its_fee_shared():
    fills = [fill(T, "B", "2", "0", "100"), fill(T + 5, "A", "5", "2", "90", pnl="-20", fee="0.05", d="Long > Short"),
             fill(T + 9, "B", "3", "-3", "80", pnl="30")]
    short, long_ = hf.round_trips(fills)
    assert long_["side"] == "Long" and long_["exit"] == D("90") and long_["fees"] == D("0.01") + D("0.02")
    assert long_["net"] == D("-20") - D("0.03")
    assert short["side"] == "Short" and short["entry"] == D("90") and short["size"] == D(3)
    assert short["net"] == D("30") - D("0.03") - D("0.01")


def test_fills_of_one_instant_are_chained_by_their_starting_position():
    """Testnet, NIL (2026-10-14): one order closing 2 422 listed its 1 647 from 2 422 after its 775 from 775."""
    fills = [fill(T, "B", "212", "2210", "0.083304", coin="NIL", tid=1),
             fill(T, "B", "2210", "0", "0.083301", coin="NIL", tid=2),
             fill(T + 9, "A", "775", "775", "0.081312", pnl="-1.541475", coin="NIL", tid=3),
             fill(T + 9, "A", "1647", "2422", "0.081312", pnl="-3.275883", coin="NIL", tid=4)]
    [g] = hf.round_trips(fills)
    assert g["size"] == D(2422) and g["net"] == D("-4.817358") - D("0.04")


def test_a_position_older_than_the_fills_kept_counts_nothing_until_it_is_flat():
    fills = [fill(T, "A", "1", "3", "100", pnl="5"), fill(T + 1, "A", "2", "2", "101", pnl="9"),
             fill(T + 5, "B", "1", "0", "102"), fill(T + 6, "A", "1", "1", "103", pnl="1")]
    [g] = hf.round_trips(fills)
    assert g["opened_ms"] == T + 5 and g["net"] == D("1") - D("0.02")


def test_spot_fills_are_no_trade_and_an_open_position_none_yet():
    fills = [fill(T, "B", "10", "0", "1", d="Buy", coin="@107"), fill(T + 1, "B", "1", "0", "100")]
    assert hf.round_trips(fills) == []


def test_the_testnet_account_s_fills():
    doc = json.loads((Path(__file__).parent / "fixtures" / "portfolio" / "testnet-2026-11-09.json").read_text())
    trades = hf.round_trips(doc["fills"])
    assert len(trades) == 23
    first = trades[0]
    assert (first["coin"], first["side"], first["entry"], first["exit"]) == ("BTC", "Long", D("76621"), D("80001"))
    #: 13.013 realized − 0.0462 (its close) − 0.0442 (its four opening fills): every fee of the trade (the v9 mockup's
    #: +$12.97 left three opening fees out)
    assert first["net"].quantize(D("0.01")) == D("12.92") and first["fees"].quantize(D("0.0001")) == D("0.0904")
