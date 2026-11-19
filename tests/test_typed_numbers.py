"""EVERY NUMBER THE USER TYPES, ONE RULE (Vincent, 2026-11-18: « possible de gérer les , comme les . pour saisir les prix
? » — « 6,94 » typed in Stop was « The stop is not a price »): a decimal comma read as the point; the display's own
groups (« $76,541 ») still read; anything that would need a guess (« 6,940 », « 1,2,3 ») refused, as today. The server's
parsers and the pages' scripts share it (`research/typed.py`)."""
from __future__ import annotations

from decimal import Decimal as D

import pytest

from openinterests.research import typed

CASES = {"6,94": "6.94", "6.94": "6.94", "0,4": "0.4", "$0,40": "0.40", " 7 ": "7", "-1,5": "-1.5",
         "$76,541": "76541", "76,541.5": "76541.5", "1,234,567": "1234567", "$1,234.56": "1234.56",
         "6,940": None, "76,541": None, "1,2,3": None, "6.9,4": None, "6,94,1": None, "1,23.4": None}


@pytest.mark.parametrize("typed_, read", sorted(CASES.items()))
def test_one_rule_for_a_typed_number(typed_, read):
    assert typed.plain(typed_) == read


def test_the_ticket_reads_a_decimal_comma_in_its_prices_and_its_risk(tmp_path):
    from openinterests.research import manual
    from openinterests.account import files as af
    assert manual.read_price("6,94") == D("6.94") and manual.read_price("$76,541") == D("76541")
    assert manual.read_price("6,940") is None and manual.read_price("76,541") is None
    with af.account("0x" + "b7" * 20):
        d = manual.save_draft(tmp_path, "AVAX", {"stop": "6,94", "target": "7,65", "risk": "0,40"}, now_ms=1)
    assert (d["stop"], d["target"], d["risk"]) == ("6.94", "7.65", "0.4")


def test_the_profile_and_markets_read_a_decimal_comma_and_refuse_a_guess(tmp_path):
    from openinterests.account import files as af, profile
    from openinterests.research.momentum_breakout import columns
    with af.account("0x" + "b7" * 20):
        assert profile.write_risk(tmp_path, "usd", "0,40", at_ms=1)["risk"]["value"] == "0.40"   # never $40
        assert profile.write_max_drawdown(tmp_path, "12,5", at_ms=1)["max_drawdown_pct"] == "12.5"
        assert profile.write_profile(tmp_path, "$10,000", at_ms=1)["allocated_usd"] == "10000"
        with pytest.raises(ValueError):
            profile.write_profile(tmp_path, "10,000", at_ms=1)                                  # ten, or ten thousand
    assert columns.number("1,5M") == D("1.5e6") and columns.number("-0,5") == D("-0.5")
    assert columns.number("1,500") is None


@pytest.mark.render
def test_the_pages_read_a_typed_number_as_the_server_does(browser):  # noqa: F811
    page = browser.new_page()
    page.set_content(f"<script>{typed.PLAIN_JS}</script>")
    for typed_, read in CASES.items():
        assert page.evaluate("t => oiPlain(t)", typed_) == read, typed_
    assert page.evaluate("oiNum('6,94')") == 6.94 and page.evaluate("isNaN(oiNum('6,940'))")
    page.close()


from tests.test_asset_page import browser  # noqa: E402,F401 — the render fixture
