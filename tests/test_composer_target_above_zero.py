"""A TARGET AT OR UNDER ZERO IS NO TARGET (Vincent, 2026-11-20: `io:SNDK`'s chart, its Target drawn at −$1,260.9 — the
market repriced from ≈ $810 to ≈ $89 in a day, a short's stop read from the former prices, its 2 R Target far under
zero): refused with its reason, as a stop at or under zero already is, never drawn nor sized."""
from __future__ import annotations

from decimal import Decimal as D

from openinterests.research.strategies import composer


def test_a_short_s_target_in_r_under_zero_is_refused_with_its_reason():
    got = composer.target_of({"kind": "r_multiple", "r": "2"}, False, worst=D("89"), stop=D("800"), step=D("0.01"),
                             r=None)
    assert isinstance(got, str) and "at or under zero" in got


def test_a_target_above_zero_is_kept():
    got = composer.target_of({"kind": "r_multiple", "r": "2"}, False, worst=D("89"), stop=D("95"), step=D("0.01"),
                             r=None)
    assert got == {"price": "77.00", "kind": "2 R"}
