"""APPROVE AND CONFIRM, RELIABLE — LOT 1B (swing trader experience mandate §2): the quote's free margin read on the
order's DEX; the web panel names the real exit (Target, Thesis exit, Time exit, Stop, By you), never « Closed by the
stop » for them all; « stop kept at » a price; a rule closing the position says so, its Close button gone."""
from __future__ import annotations

from decimal import Decimal as D

from openinterests.research import exit_rules as xr
from tests.test_after_fill_trader import TIME, fill_ms, scene, until
from tests.test_momentum_web_decide import desk
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam


def test_a_time_exit_under_way_is_said_and_offers_no_close_button(tmp_path, monkeypatch, sdk_types):
    s = scene(tmp_path, monkeypatch, TIME)
    s.tn.book.ioc_fraction = D(0)                                  # no buyer: the rule's close goes on
    until(s, xr.time_due_ms(TIME, fill_ms(s)))
    s.tn.cycle(dt=11)
    st = desk(s.tn).state(s.r["id"])
    assert (st["close"], st["say"]) == ("closing", "Closing · Time exit")
    s.tn.book.ioc_fraction = D(1)
    for _ in range(4):
        s.tn.cycle(dt=11)
    st = desk(s.tn).state(s.r["id"])
    assert (st["close"], st["say"]) == ("closed", "Closed · Time exit")


def test_the_quote_reads_the_free_margin_on_the_order_s_dex():
    from openinterests.research.momentum_breakout import margin as mg
    assert mg.state_query("0xa", "xyz:HOOD") == {"type": "clearinghouseState", "user": "0xa", "dex": "xyz"}
    assert mg.state_query("0xa", "COINA") == {"type": "clearinghouseState", "user": "0xa"}
    from pathlib import Path
    text = (Path(__file__).resolve().parents[1] / "src" / "openinterests" / "research" / "machine" / "l4" /
            "service.py").read_text()
    assert "mb_margin.state_query(account, coin)" in text and '{"type": "clearinghouseState", "user": account}' not in text
