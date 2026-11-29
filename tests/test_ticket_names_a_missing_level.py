"""A LEVEL NOT SET IS NAMED BY THE TICKET'S BUTTON (live on Testnet, 2026-11-19: ETH, Limit buy, Entry 1650, Stop 1600,
no Target — « Place order » greyed with no reason anywhere).

Manual-trade mandate §1.3: « Approve désactivé sans stop ou sans Target, motif court ». Every refusal is named on the
button (`asset_page.blocked`), never a silent greyed « Place order »: a Limit without its entry « Set an entry », a
trade without its stop « Set a stop » — the first row missing, in the ticket's order —, Market and Limit, on the signed
path. THE TARGET OPTIONAL SINCE LOT 4A OF FRAMING 74 (Vincent, 2026-11-27, « ok » on the decision page v3; R7 never
requires a Target): « Set a target » gone, a trade with its stop and no Target pressable. The stop stays mandatory
under R7, pinned here by the `r7` fixture (« Set a stop »; optional under R8, in force since 2026-11-29:
`tests/test_ticket_optional_levels.py`). The trader's path keeps its
validated references (`tests/fixtures/manual/web`, its greyed « Place order »), byte for byte."""
from __future__ import annotations

import re

import pytest

from tests.test_asset_page import scene
from tests.test_orders_desk import _as_b, _enabled, _signed_in
from tests.test_ticket_names_its_refusal import _go
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam

CASES = [
    ({"kind": "market", "target": "12"}, "Set a stop"),
    ({"kind": "market"}, "Set a stop"),
    ({"kind": "limit", "entry": "10.4", "target": "12"}, "Set a stop"),
    ({"kind": "limit", "stop": "10", "target": "12"}, "Set an entry"),
    ({"kind": "limit", "stop": "10"}, "Set an entry"),
]


def _signed_ticket(tmp_path, monkeypatch, changes) -> str:
    s = _signed_in(scene(tmp_path), monkeypatch)
    _enabled(s)
    _as_b(s, s.desk.prepare, "AVAX", changes)
    return _go(_as_b(s, s.desk.asset_view, "AVAX")["panel"])


@pytest.mark.parametrize("changes, said", CASES, ids=lambda x: x if isinstance(x, str) else "-".join(sorted(x)))
def test_a_missing_level_is_said_by_the_signed_button(tmp_path, monkeypatch, sdk_types, changes, said, r7):
    go = _signed_ticket(tmp_path, monkeypatch, changes)
    assert f'<button type="button" class="go" disabled>{said}</button>' in go, go
    assert 'class="why"' not in go and "data-quote" not in go


def test_every_level_set_the_signed_order_is_pressable_as_before(tmp_path, monkeypatch, sdk_types):
    go = _signed_ticket(tmp_path, monkeypatch, {"kind": "limit", "entry": "10.4", "stop": "10", "target": "12"})
    assert re.search(r'data-go="place" data-quote="[0-9a-f]{32}">Place order</button>', go), go


def test_before_its_agent_the_signed_button_still_says_enable_trading(tmp_path, monkeypatch, sdk_types):
    s = _signed_in(scene(tmp_path), monkeypatch)
    _as_b(s, s.desk.prepare, "AVAX", {"kind": "market", "stop": "10"})
    assert 'data-go="enable">Enable trading</button>' in _go(_as_b(s, s.desk.asset_view, "AVAX")["panel"])
