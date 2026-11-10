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


def test_a_closed_trade_is_the_trade_block_with_its_real_exit_and_fees(tmp_path):
    """A CLOSED TRADE IN THE ONE TEMPLATE (Vincent, 2026-10-07): the chart first, then the
    trade block — its outcome and its P&L at the top, the size, the entry and the exit as
    Testnet filled them, the TP and the SL on the reference capital, the fees, the period;
    no banner, no former risk card, no orders."""
    files = trades.pages([AAVE], root=a_root(tmp_path), capture=None, marks={}, account=D("99.92"),
                         address="0xabc", read=lambda a: FILLS)
    page = files["trade/3/index.html"]
    assert files[f"trade-{AAVE['plan_id']}.html"].count('url=/trade/3"') == 1      # its former address
    block = page[page.index('data-kind="closed"'):]
    assert '<div class="held off loss" data-kind="closed">' in page and '<span class="tag">Closed · stop</span>' in block
    assert "<b>−$1.96</b><em>−1.1R</em>" in block
    for k, v in (("Size", "0.5 AAVE · $91"), ("Entry → Exit", "$181.57 → $177.82"),
                 ("TP", "$207.77 · +$4.19 · +0.8%"), ("SL", "$177.91 · −$1.83 · −0.4%"),
                 ("Fees", "−$0.08"), ("Period", "4 Oct 08:04 → 23:20")):
        assert f"<span>{k}</span><b>{v}</b>" in block, k
    assert 'class="posblk' not in page and "RR" not in block and "Orders" not in page and "/orders/" not in page
    assert 'href="portfolio/journal/"' in page and 'id="oidecide"' not in page


def test_no_order_has_a_page_and_its_former_address_leads_to_the_trade(tmp_path):
    """« Retire les anciennes pages Orders » (Vincent, 2026-10-07)."""
    files = trades.pages([AAVE], root=a_root(tmp_path), capture=None, marks={}, account=None,
                         address="0xabc", read=lambda a: FILLS)
    assert not [k for k in files if "/orders" in k]
    assert 'url=/trade/3"' in files["order-61797978783.html"]


def test_the_journal_has_taken_by_default_and_not_taken_with_the_same_figures(tmp_path):
    brent = copy.deepcopy(AAVE)
    brent.update(plan_id="mbs-xyz:BRENTOIL-x", instrument="xyz:BRENTOIL", status="closed", size_ref="1.47",
                 initial_stop="102.03", approval={"number": 4, "intention_id": "i-4"})
    brent["execution"] = dict(brent["execution"], state="not entered", declared=None)
    brent["entry_window"] = dict(brent["entry_window"], triggered_price="102.34")
    brent["result"] = {"state": "incomplete", "exit": {"price": "102.26", "at": "2026-10-05T00:00:07.727Z"}}
    #: NET SINCE LOT 4 (swing product mandate): AAVE #3's real fills, no funding hour inside the trade
    files = trades.pages([AAVE, brent], root=a_root(tmp_path), capture=None, marks={}, account=None,
                         address="0xabc", read=lambda a: FILLS, read_funding=lambda a, s: [])
    page = files["portfolio/journal/index.html"]
    assert 'data-v="taken">Taken' in page and "All" not in page.split("jseg")[1][:200]
    taken, not_taken = page.split('data-view="taken"')[1], page.split('data-view="not" hidden')[1]
    assert "Net P&amp;L" in taken and "−$1.96" in taken and "1 trade · −1.1R" in taken
    assert "Close long · Stop · Momentum Breakout Swing v6</div><div class=\"sub\">15 h · Sun 4 Oct 23:20" in taken
    #: NET SINCE LOT 4 (Vincent, 2026-10-14): BRENT's follow is incomplete, so « — », counted unknown
    assert "Reference · net" in not_taken and "1 plan · outcome unknown" in not_taken and "incomplete" not in not_taken
    assert "Plan ended · Mon 5 Oct 02:00" in not_taken


def test_positions_list_the_open_trades_with_their_p_and_l():
    body = trades.positions_body([AAVE], marks={"AAVE": D("182.565")}, capture=None)
    assert "+$0.50" in body and "$91.28" in body and "TP/SL $207.77 / $177.91" in body
    held = copy.deepcopy(AAVE)
    held["status"] = "closed"
    assert '<div class="empty">No position</div>' in trades.positions_body([held], marks={}, capture=None)


def test_a_sum_without_a_known_outcome_is_unknown_not_zero():
    old = copy.deepcopy(AAVE)
    old.update(plan_id="old", status="closed", result={"state": "none"})
    old["execution"] = dict(old["execution"], state="not entered", declared=None)
    body = trades.journal_body([old], summary={}, closes={})
    assert "outcome unknown" in body and "$0.00" not in body


def not_taken(**window):
    """AAVE #3 as a plan not taken: its reference entered at 182.00, out at its stop."""
    f = copy.deepcopy(AAVE)
    f.update(status="closed")
    f["execution"] = dict(f["execution"], state="not entered", declared=None)
    f["entry_window"] = dict(f["entry_window"], **{"state": "triggered", "triggered_at": "2026-10-04T06:10:00.000Z",
                                                   "triggered_price": "182.00", **window})
    f["result"] = {"state": "final", "exit": {"reason": "initial stop", "at": "2026-10-04T21:19:00.000Z",
                                              "price": "177.91"}}
    return f


def test_a_plan_not_taken_keeps_its_page_in_the_one_template(tmp_path):
    """Vincent, 2026-10-07 (« fais les 3 »): an ended plan's address showed the market's
    « No plan now »; it is the plan, ended, as a closed trade is — its reference outcome."""
    files = trades.pages([not_taken()], root=a_root(tmp_path), capture=None, marks={}, account=None,
                         address=None, read=lambda a: [])
    page = files["trade/3/index.html"]
    block = page[page.index('data-kind="ended"'):]
    assert '<span class="tag">Not taken · stop</span>' in block
    #: the reference size 0.50 × (177.91 − 182.00) = −2.045 → −$2.05; −1.0R from 182.00 to the stop 177.91
    assert "<b>−$2.05</b><em>−1.0R</em>" in block
    for k, v in (("Buy limit", "$187.86"), ("Reference entry → exit", "$182.00 → $177.91"),
                 ("Period", "4 Oct 06:00 → 23:19")):
        assert f"<span>{k}</span><b>{v}</b>" in block, k
    assert "<span>TP</span>" in block and "<span>SL</span>" in block and 'href="portfolio/journal/"' in page


def test_a_plan_closed_by_its_target_before_any_entry_ends_then_not_at_its_expiry():
    """XMR #18 read « Plan ended · Thu 8 Oct 10:00 », its expiry, while its Target closed
    it on Tue 6 Oct 10:37 (Paris) — before any entry."""
    f = not_taken(state="target reached", triggered_at=None, triggered_price=None,
                  closed_at="2026-10-04T12:00:00.000Z", closed_price="207.80")
    f["result"] = {"state": "open", "exit": None}
    body = trades.journal_body([f], summary={}, closes={})
    assert "Plan ended · Sun 4 Oct 14:00" in body and "Tue 6 Oct" not in body
    assert f'<a class="row ledger" href="/trade/3" data-strategy="Momentum Breakout Swing">' in body
    files = trades.pages([f], root=None, capture=None, marks={}, account=None, address=None)
    page = files["trade/3/index.html"]
    assert '<span class="tag">Not taken · Target before entry</span><div class="pr"></div>' in page


def test_a_plan_not_taken_s_chart_is_framed_from_its_issuance_to_its_end(tmp_path):
    """Found on the VPS's real data (AVAX #25): with its candles kept, the ended plan's
    chart raised « a chart before the trade needs the moment it is sent »."""
    from openinterests.research.momentum_breakout import chart
    root = a_root(tmp_path)
    doc = json.loads((DATA / "candles-AAVE.json").read_text())
    chart.save_candles(root, {"AAVE": [{"t": t, "o": o, "h": hi, "l": lo, "c": c}
                                       for t, o, hi, lo, c in doc["candles"]]},
                       close_ms=doc["candles"][-1][0] + chart.H4_MS)
    files = trades.pages([not_taken()], root=root, capture=None, marks={}, account=None,
                         address=None, read=lambda a: [])
    page = files["trade/3/index.html"]
    assert 'class="chartbox"' in page and '"title":"Limit"' in page and 'data-kind="ended"' in page
