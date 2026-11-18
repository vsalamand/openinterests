"""PRICES AND TAGS AS VINCENT DECIDED THEM (manual trade mandate §0septies.1 and .4, 2026-11-03): one format for every
price — $, the thousands' separator, Hyperliquid's precision for the market —, a typed price with its separator read;
Markets says Long or Short from the first fill, Order for an order resting without a position."""
from __future__ import annotations

from decimal import Decimal as D

import pytest

from openinterests.research import manual
from openinterests.research.momentum_breakout import ui


#: AND A DECIMAL COMMA (Vincent, 2026-11-18: « possible de gérer les , comme les . pour saisir les prix ? »): « 1,23 »
#: is 1.23; « 76,541 » alone could be either — refused; the display's « $76,541 » read (`research/typed.py`)
@pytest.mark.parametrize("typed, read", [("$76,541", "76541"), ("$76,541.5", "76541.5"), (" 0.003925 ", "0.003925"),
                                         ("1,234,567", "1234567"), ("76541", "76541"), ("1,23", "1.23"),
                                         ("1,2345", "1.2345")])
def test_a_typed_price_with_its_separator_is_read(typed, read):
    assert manual.read_price(typed) == D(read)


@pytest.mark.parametrize("typed", ["", "ten", "76.541,5", "76,541", "-5", "0", "1,2,3"])
def test_anything_else_is_no_price(typed):
    assert manual.read_price(typed) is None


def test_the_draft_takes_a_price_typed_with_its_separator(tmp_path):
    manual.save_draft(tmp_path, "BTC", {"kind": "limit", "entry": "$76,541", "stop": "$75,323", "target": "80001"},
                      now_ms=1_793_000_000_000)
    d = manual.draft(tmp_path, "BTC")
    assert (d["entry"], d["stop"], d["target"]) == ("76541", "75323", "80001")


def _plan(**over):
    return {"instrument": "BTC", "status": "active", "direction": "long", "approval": {"number": 323},
            "execution": {"state": "not entered"}, "limit_order": {"kind": "limit", "price": "76621"}, **over}


def test_markets_says_order_for_an_order_resting_without_a_position():
    assert ui.market_states([_plan(prepared_state="resting")])[0]["BTC"] == "Pending"


def test_markets_says_the_side_from_the_first_fill():
    """#323 at 19:58: partly filled, Markets said « Limit »."""
    assert ui.market_states([_plan(prepared_state="partly")])[0]["BTC"] == "Long"
    assert ui.market_states([_plan(prepared_state="partly", direction="short")])[0]["BTC"] == "Short"
    filled = _plan(execution={"state": "declared"}, partial={"px": "76621"})
    assert ui.market_states([filled])[0]["BTC"] == "Long"
