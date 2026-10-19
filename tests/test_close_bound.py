"""THE PROOF OF CLOSE (Mainnet readiness plan, M1; independent review 2026-10-19): each send of a market exit — a
Close, a Reduce, a margin close — reads its REFERENCE MID on the circuit's network before it leaves, the SDK takes
its limit at 1 % from that mid, and the journal names both beside the order's id; the fill is then read on the
exchange, at the limit or better. An unreadable mid never blocks the exit: it leaves at the SDK's own mid, and the
journal names no mid for it.
"""
from __future__ import annotations

from decimal import Decimal as D

import pytest

from openinterests.research.machine import hl_transport as HL
from tests.test_hl_transport import ACCOUNT, FakeSigner, fake_http
from tests.test_momentum_close_position import ask_close, closes, until_closed
from tests.test_momentum_testnet_trader import opened
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam


def test_each_close_send_names_its_mid_and_its_limit_and_fills_at_it_or_better(tmp_path, sdk_types):
    tn = opened(tmp_path)
    #: THE MID READ IS THE ONE THE LIMIT IS TAKEN ON: the transport's read differs from the book's own mark here
    mid = D(str(tn.book.marks["COINA"])) * D("1.001")
    plain = tn.trader.tx._http
    tn.trader.tx._http = lambda body: ({c: str(D(str(m)) * D("1.001")) for c, m in tn.book.marks.items()}
                                       if body["type"] == "allMids" else plain(body))
    ask_close(tn)
    tn.cycle()
    [sale] = closes(tn)
    until_closed(tn)
    journal = [l for l in __import__("json").loads("[" + ",".join(
        x for x in tn.p["journal"].read_text().splitlines() if x.strip()) + "]")]
    closing = {l["cloid"] for l in journal if l.get("event") == "target" and l.get("intent") == "close"}
    [ack] = [l for l in journal if l.get("event") == "ack" and l["cloid"] in closing]
    assert D(str(ack["reference_mid"])) == mid
    assert D(str(ack["limit_px"])) == mid * D("0.99") == D(str(sale["px"]))       # a sale: 1 % under the mid
    fills = [f for f in tn.book.fills if f["side"] == "A" and f["coin"] == "COINA"]
    assert fills and all(D(f["px"]) >= D(str(ack["limit_px"])) for f in fills)  # at the limit or better


def test_an_unreadable_mid_never_blocks_an_exit_and_names_no_mid():
    """Vincent, 2026-09-02: a guard that prevents going flat is a trap. The exit leaves at the SDK's own mid; the
    answer names no reference mid, so the journal names none."""
    signer = FakeSigner()
    tx = HL.HyperliquidTransport("testnet", account_address=ACCOUNT, signer=signer,
                                 http=fake_http({"allMids": {}}))
    out = tx.place({"cloid": "0x" + "1" * 32, "coin": "BTC", "side": -1, "qty": 1.0, "reduce_only": True})
    assert [c["m"] for c in signer.calls] == ["market_open"] and signer.calls[0]["px"] is None
    assert out["reference_mid"] is None                 # said: not read — never a price supposed


def test_a_close_whose_mid_does_not_read_still_leaves_and_the_journal_says_not_read(tmp_path, sdk_types):
    """Independent review, 2026-10-19: the exit stays possible, and the proof's limit is kept explicit."""
    tn = opened(tmp_path)
    plain = tn.trader.tx._http
    tn.trader.tx._http = lambda body: {} if body["type"] == "allMids" else plain(body)
    ask_close(tn)
    tn.cycle()
    [sale] = closes(tn)
    until_closed(tn)
    assert tn.held() == 0
    journal = [__import__("json").loads(x) for x in tn.p["journal"].read_text().splitlines() if x.strip()]
    closing = {l["cloid"] for l in journal if l.get("event") == "target" and l.get("intent") == "close"}
    [ack] = [l for l in journal if l.get("event") == "ack" and l["cloid"] in closing]
    assert "reference_mid" in ack and ack["reference_mid"] is None
    assert D(str(ack["limit_px"])) == D(str(sale["px"]))      # the limit really sent stays named


def test_an_opening_reads_no_mid():
    signer = FakeSigner()
    tx = HL.HyperliquidTransport("testnet", account_address=ACCOUNT, signer=signer,
                                 http=fake_http({"allMids": {"BTC": "100000"}}))
    out = tx.place({"cloid": "0x" + "2" * 32, "coin": "BTC", "side": 1, "qty": 1.0, "reduce_only": False})
    assert signer.calls[0]["px"] is None and "reference_mid" not in out
