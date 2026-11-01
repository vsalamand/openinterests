"""A MANUAL TRADE, FROM ITS RECORD TO THE ORDERS (manual trade process mandate §0bis point 7, §7 criterion 11): the
record the trader's gesture writes, its sheet, the quote confirmed and the orders the Testnet double receives carry the
same coin, side, price, quantity, stop and Target — for the four combinations, a partial fill included —, without
changing identity or parameters on the way."""
from __future__ import annotations

from decimal import Decimal as D

import pytest

from openinterests.research import recommendations as recs
from openinterests.research.machine.l4.approved_order import millisecondes
from tests.manual_scene import Manual
from tests.test_wiring_frontier import sdk_types  # noqa: F401 - fixture

#: (direction, kind, mark, entry, stop, target): a limit under (over, for a Short) the price, an entry at once
COMBINATIONS = [
    ("long", "limit", "10.5", "10", "9.5", "12"),
    ("long", "market", "10", "10", "9.5", "12"),
    ("short", "limit", "9.5", "10", "10.5", "8"),
    ("short", "market", "10", "10", "10.5", "8"),
]


@pytest.mark.parametrize("direction, kind, mark, entry, stop, target", COMBINATIONS)
def test_the_manual_record_is_the_order_sent_and_its_protection(tmp_path, sdk_types, direction, kind, mark, entry,
                                                                 stop, target):
    s = Manual(tmp_path, mark=mark)
    short = direction == "short"
    m = s.create(kind=kind, direction=direction, price=entry, stop=stop, target=target)
    line, q = s.confirm(m)
    #: THE SHEET IS THE RECORD'S: manual, its side, its exact limit (or its cap at once), its stop, no end of time
    assert line["strategy_id"] == "rec:manual" and line["objective"].startswith(f"manual {m['id']} · ")
    assert line["side"] == ("sell" if short else "buy") and m["id"] in line["objective"]
    assert millisecondes(line["not_after"]) == recs.NO_END_MS
    assert line["stop_rule"].startswith(f"{stop} · ") and D(q["stop"]) == D(stop)
    qty = D(q["qty"])
    #: THE RISK THE QUOTE SAYS IS THE EFFECTIVE ONE, AT MOST THE PROFILE'S MAX (mandate §1.2)
    assert D(q["risk_usd"]) == (qty * abs(D(q["limit_px"]) - D(stop))).quantize(D("0.01")) <= D("50")
    if kind == "limit":
        assert (line["order"], line["tif"], D(str(line["limit_px"])), D(q["limit_px"])) == ("limit", "Gtc", D(entry),
                                                                                           D(entry))
        assert D(str(line["quantity"])) == qty
    else:
        assert "tif" not in line and D(str(line["limit_px"])) == D(m["entry"]["worst_entry"])
    s.tn.cycle(dt=2)
    [sent] = s.entries()
    assert D(str(sent["sz"])) == qty and (sent["buy"] is not short)
    if kind == "limit":
        assert D(str(sent["px"])) == D(entry)
        s.fill_at(entry)
    else:
        #: THE BOUND HOLDS, never an equality with the fill: at most (at least) the cap
        assert (D(str(sent["px"])) >= D(m["entry"]["worst_entry"])) if short else \
            (D(str(sent["px"])) <= D(m["entry"]["worst_entry"]))
        s.tn.cycle()
    assert s.held() == (-qty if short else qty)
    stops, [sale] = s.resting(trigger=True), s.resting(trigger=False)
    assert stops and {D(str(o["trigger"])) for o in stops} == {D(stop)}
    assert (D(str(sale["limit"])), D(str(sale["sz"]))) == (D(target), qty)
    #: THE FILL IS THE MANUAL TRADE'S OWN EVENT: its record never rewritten
    assert [e["kind"] for e in recs.events_of(s.root, m["id"])] == ["filled"]


def test_the_review_s_case_five_units_and_five_cents_on_the_quote_and_the_order(tmp_path, sdk_types):
    """Capital 500 $, max 5 $, entry 100, stop 99.99: 5 units (the value cap), Risk 0.05 $ — on the quote and on the
    order the double receives."""
    s = Manual(tmp_path, mark="100.5", capital="500", max_usd="5")
    m = s.create(kind="limit", price="100", stop="99.99", target="101")
    line, q = s.confirm(m)
    assert (D(q["qty"]), D(q["risk_usd"])) == (D("5"), D("0.05"))
    s.tn.cycle(dt=2)
    [sent] = s.entries()
    assert (D(str(sent["px"])), D(str(sent["sz"]))) == (D("100"), D("5"))


def test_a_part_filled_is_protected_and_the_rest_cancelled_at_its_exit(tmp_path, sdk_types):
    s = Manual(tmp_path, mark="10.5")
    m = s.create(kind="limit", price="10", stop="9.5", target="12")
    line, q = s.confirm(m)
    s.tn.cycle(dt=2)
    s.tn.book.fill_part(line["cloid"], D(q["qty"]) / 2)
    for _ in range(2):
        s.tn.cycle()
    half = D(q["qty"]) / 2
    assert s.held() == half
    #: THE PART FILLED PROTECTED AT ITS SIZE — the stop attached to the order (`normalTpsl`) stays with what rests
    [stop] = [o for o in s.resting(trigger=True) if "parent" not in o]
    assert (D(str(stop["trigger"])), D(str(stop["sz"]))) == (D("9.5"), half)
    [sale] = s.resting(trigger=False)
    assert (D(str(sale["limit"])), D(str(sale["sz"]))) == (D("12"), half)
    [rest] = s.resting(trigger=False, reduce_only=False)
    assert D(str(rest["sz"])) == half
    #: THE STOP REACHED: the position exits, the rest is cancelled in the same cycle
    s.fill_at("9.4", cycles=2)
    assert s.held() == 0 and s.resting(trigger=False, reduce_only=False) == []
