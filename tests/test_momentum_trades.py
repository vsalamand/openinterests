"""POSITIONS, JOURNAL, TRADE AND ORDER OF THE FROZEN UX (Vincent, 2026-10-05; reviews
09-screener-home, boards 03, 04, 04b, 05, 06), on AAVE #3's real Testnet fills
(`userFills` of 2026-10-05: in at 181.57, out at the stop at 177.82, fees 0.041 + 0.040)."""
from __future__ import annotations

import copy
import json
from decimal import Decimal as D
from pathlib import Path

from openinterests.research.momentum_breakout import trades
from openinterests.research.momentum_breakout.record import ms

DATA = Path(__file__).parent / "fixtures" / "momentum" / "web" / "data"
AAVE = json.loads((DATA / "mbs-AAVE-2026100308-2026100316.json").read_text())
FILLS = json.loads((DATA / "testnet-fills-AAVE.json").read_text())
SUN_1000 = ms("2026-10-04T08:00:00.000Z")
JOURNAL = [
    {"boundary": 3, "cloid": "0xca", "coin": "AAVE", "event": "target", "intent": "open", "qty": 0.5, "t": 1791093877},
    {"cloid": "0xca", "coin": "AAVE", "event": "ack", "oid": 61797978783, "t": 1791093878},
    {"cloid": "0xca", "coin": "AAVE", "event": "fill", "qty": 0.5, "t": 1791093878, "total": 0.5},
    {"boundary": 3001, "cloid": "0xda", "coin": "AAVE", "event": "target", "intent": "protect", "qty": 0.5,
     "t": 1791093880},
    {"cloid": "0xda", "coin": "AAVE", "event": "ack", "oid": 61797981097, "t": 1791093881},
    {"cloid": "0xda", "coin": "AAVE", "event": "stop", "t": 1791093881, "trigger_px": 177.91},
    {"boundary": 3500, "cloid": "0x72", "coin": "AAVE", "event": "target", "intent": "take_profit", "qty": 0.16,
     "t": 1791093881},
    {"cloid": "0x72", "coin": "AAVE", "event": "ack", "oid": 61797982549, "t": 1791093882},
    {"cloid": "0x72", "coin": "AAVE", "event": "reconciled", "t": 1791148826},
    {"cloid": "0xda", "coin": "AAVE", "event": "fill", "qty": 0.5, "t": 1791148826, "total": 0.5},
]
TRADES = [
    {"at_ms": 1791093878879, "event": "sent", "intention_id": AAVE["approval"]["intention_id"],
     "plan_id": AAVE["plan_id"], "coin": "AAVE", "number": 3},
    {"at_ms": 1791093880574, "event": "entry", "avg": "181.57", "fill_ms": 1791093878468, "filled": "0.5",
     "intention_id": AAVE["approval"]["intention_id"]},
    {"at_ms": 1791148828004, "event": "closed", "intention_id": AAVE["approval"]["intention_id"],
     "outcome": "stop", "pnl_usd": "-1.96", "r": "-1.07"},
]


def a_root(tmp_path):
    d = tmp_path / "testnet"
    d.mkdir()
    (d / "journal.jsonl").write_text("".join(json.dumps(e) + "\n" for e in JOURNAL))
    (d / "trades.jsonl").write_text("".join(json.dumps(e) + "\n" for e in TRADES))
    return tmp_path


def test_the_fills_are_read_once_and_kept(tmp_path):
    calls = []
    read = lambda address: calls.append(address) or FILLS
    known = trades.fills(tmp_path, "0xabc", JOURNAL, read=read)
    assert set(known) == {61797978783, 61797981097} and calls == ["0xabc"]
    assert trades.fills(tmp_path, "0xabc", JOURNAL, read=read) == known and calls == ["0xabc"]


def test_unreadable_fills_leave_the_figures_unknown_not_estimated(tmp_path):
    def broken(address):
        raise OSError("down")
    assert trades.fills(tmp_path, "0xabc", JOURNAL, read=broken) == {}


def test_a_closed_trade_is_frozen_with_its_real_exit_and_fees(tmp_path):
    files = trades.pages([AAVE], root=a_root(tmp_path), capture=None, marks={}, account=D("99.92"),
                         address="0xabc", read=lambda a: FILLS)
    page = files["momentum-breakout/aave/trade/3/index.html"]
    assert files[f"trade-{AAVE['plan_id']}.html"].count('url=/momentum-breakout/aave/trade/3"') == 1      # its former address
    assert "Closed · stop" in page and "Sun 4 Oct 08:04 → 23:20" in page and "Fees −$0.08" in page
    assert "−$1.96" in page and "−1.1R" in page
    assert "Long · closed" in page and "0.9×" not in page and "Exit · stop<b>$177.82</b>" in page
    assert 'href="/momentum-breakout/aave/trade/3/orders/61797978783"' in page and 'href="/momentum-breakout/aave/trade/3/orders/61797981097"' in page
    assert "Take profit · sell 0.16" in page and "Cancelled" in page and 'href="journal.html"' in page


def test_an_order_shows_what_testnet_filled_and_nothing_of_the_trade(tmp_path):
    files = trades.pages([AAVE], root=a_root(tmp_path), capture=None, marks={}, account=None,
                         address="0xabc", read=lambda a: FILLS)
    page = files["momentum-breakout/aave/trade/3/orders/61797978783/index.html"]
    assert 'url=/momentum-breakout/aave/trade/3/orders/61797978783"' in files["order-61797978783.html"]
    assert "Buy · filled" in page and "$90.79" in page and "0.5 AAVE at $181.57" in page
    assert "Fee −$0.04" in page and "−$0.04 · taker" in page and "61797978783" in page
    assert "Limit IOC · buy" in page and "0.5 of 0.5 AAVE" in page
    assert "−$1.96" not in page and "Closed" not in page
    assert files["momentum-breakout/aave/trade/3/orders/61797982549/index.html"].count("—") >= 3


def test_the_journal_has_taken_by_default_and_not_taken_with_the_same_figures(tmp_path):
    brent = copy.deepcopy(AAVE)
    brent.update(plan_id="mbs-xyz:BRENTOIL-x", instrument="xyz:BRENTOIL", status="closed", size_ref="1.47",
                 initial_stop="102.03", approval={"number": 4, "intention_id": "i-4"})
    brent["execution"] = dict(brent["execution"], state="not entered", declared=None)
    brent["entry_window"] = dict(brent["entry_window"], triggered_price="102.34")
    brent["result"] = {"state": "incomplete", "exit": {"price": "102.26", "at": "2026-10-05T00:00:07.727Z"}}
    files = trades.pages([AAVE, brent], root=a_root(tmp_path), capture=None, marks={}, account=None,
                         address=None)
    page = files["journal.html"]
    assert 'data-v="taken">Taken' in page and "All" not in page.split("jseg")[1][:200]
    taken, not_taken = page.split('data-view="taken"')[1], page.split('data-view="not" hidden')[1]
    assert "Realized P&amp;L" in taken and "−$1.96" in taken and "1 trade · −1.1R" in taken
    assert "Close long · Sun 4 Oct 23:20" in taken
    assert "Reference P&amp;L" in not_taken and "−$0.12" in not_taken and "−0.3R · incomplete" in not_taken
    assert "Plan ended · Mon 5 Oct 02:00" in not_taken


def test_positions_list_the_open_trades_with_their_p_and_l():
    body = trades.positions_body([AAVE], marks={"AAVE": D("182.565")}, capture=None)
    assert "Positions" in body and "Price · PnL" in body and "● Open" in body and "+0.55 %" in body
    held = copy.deepcopy(AAVE)
    held["status"] = "closed"
    assert "No position open." in trades.positions_body([held], marks={}, capture=None)


def test_a_sum_without_a_known_outcome_is_unknown_not_zero():
    old = copy.deepcopy(AAVE)
    old.update(plan_id="old", status="closed", result={"state": "none"})
    old["execution"] = dict(old["execution"], state="not entered", declared=None)
    body = trades.journal_body([old], summary={}, closes={})
    assert "outcome unknown" in body and "$0.00" not in body
