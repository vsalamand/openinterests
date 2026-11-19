"""A RESTING ENTRY FILLED IN PARTS, AS VINCENT'S BTC TRADE OF 2026-11-03 WAS (#323, eight fills in two minutes): the Target
follows what the trader knows, never more; the stop attached to the entry never stays beside the trader's own; a price
under a dollar keeps the precision Hyperliquid allows."""
from __future__ import annotations

from decimal import Decimal as D

from tests.test_prepared_entry_trader_lifecycle import _prepared
from tests.test_wiring_frontier import sdk_types  # noqa: F401 - fixture


def _targets(s):
    return sorted(o["sz"] for o in s.tn.book.resting.values() if o["trigger"] is None and o["reduce_only"])


def test_a_fill_landing_between_the_trader_s_reads_never_asks_a_target_above_what_it_knows(
        tmp_path, sdk_types, monkeypatch):
    """#323 at 19:58 and 19:59: a fill landed after the executor's journal and before the trader read the position at
    Hyperliquid — the Target was asked for the position read (0.00142), above the one the executor knew (0.00072): refused,
    an alert, and the filled part without a Target until the order filled completely."""
    s = _prepared(tmp_path, monkeypatch)
    p = s.proposal()
    s.confirm()
    s.tn.cycle(dt=2)
    s.tn.book.fill_part(p["cloid"], 100)
    for _ in range(3):
        s.tn.cycle()
    assert _targets(s) == [100]
    #: THE NEXT FILL LANDS WHILE THE TRADER READS THE ORDERS RESTING: after the executor's journal, before the position
    tx, landed = s.tn.trader.tx, []
    read = tx._info
    def racing(body):
        if body.get("type") == "frontendOpenOrders" and not landed and s.tn.log("target_grow"):
            landed.append(1)
            s.tn.book.fill_part(p["cloid"], 150)
        return read(body)
    monkeypatch.setattr(tx, "_info", racing)
    s.tn.book.fill_part(p["cloid"], 50)                                       # the growth that cancels the Target
    for _ in range(6):
        s.tn.cycle()
    assert landed
    assert not any("NOT placed again" in m for m in s.tn.sent)               # never refused for asking too much
    assert _targets(s) == [300]                                               # the whole position, in the end


def test_once_the_entry_has_filled_one_stop_protects_the_position(tmp_path, sdk_types, monkeypatch):
    """#323 at 20:20: two « Stop Market » of the whole position at the same price — the one attached to the entry, and the
    trader's own. Beside a stop moved down on the page, the attached one, higher, would close the position first."""
    s = _prepared(tmp_path, monkeypatch)
    p = s.proposal()
    s.confirm()
    s.tn.cycle(dt=2)
    qty = D(str(p["quantity"]))
    s.tn.book.fill_part(p["cloid"], 100)
    for _ in range(3):
        s.tn.cycle()
    [bulk] = [c for c in s.tn.book.calls if c["verb"] == "bulk"]
    #: WHILE THE ENTRY RESTS, the attached stop stays: it protects the whole order at its complete fill
    assert any(o["cloid"] == bulk["child"]["cloid"] for o in s.tn.stops().values())
    s.tn.book.fill_part(p["cloid"], qty - 100)                              # the whole entry filled
    for _ in range(5):
        s.tn.cycle()
    stops = list(s.tn.stops().values())
    assert len(stops) == 1, stops
    assert stops[0]["sz"] == qty and stops[0]["reduce_only"]
    assert stops[0]["cloid"] != bulk["child"]["cloid"]                          # the trader's own stays, never the reverse


def test_a_price_under_a_dollar_keeps_hyperliquid_s_precision():
    """Five significant figures counted from the first digit that is not zero, and `6 − szDecimals` decimals at most
    (Hyperliquid's rule, `plans.price_step`): the zeros in front were counted as figures — 0.003925 left as 0.00392, and
    a stop « one price step beyond » a level 0.003850 fell back on the level itself."""
    from openinterests.research.machine.l4 import intention as I
    from openinterests.research.momentum_breakout import plans
    from openinterests.orders import sizing
    assert I.representable_price(0.003925, side="sell", sz_decimals=0, ecart=D(0)) == 0.003925
    assert I.representable_price(0.0039251, side="buy", sz_decimals=0, ecart=D(0)) == 0.003925
    assert I.representable_price(0.0039251, side="buy", sz_decimals=1, ecart=D(0)) == 0.00392       # 6 − 1 decimals
    assert I.representable_price(0.12345678, side="sell", sz_decimals=0, ecart=D(0)) == 0.12346
    level = D("0.003850")
    beyond = level - plans.price_step(level, 0)
    assert sizing.stop_price(beyond, 0) == 0.003849 and sizing.stop_price(beyond, 0) < float(level)
    #: unchanged above a dollar, an integer always admitted
    assert I.representable_price(2500.0, side="buy", sz_decimals=0) == 2512.5
    assert I.representable_price(123456, side="buy", sz_decimals=0) == 124073.0
