"""AN ASSET'S PREPARATION ON THE DESK (manual trade process mandate, revision 6, §0quinquies.8, lot 2): one preparation
per asset, kept as the page leaves it; its figures those of the record Approve would write — the effective risk on the
Profile's max (§1.2), the RR, the size, the leverage —, « — » until its prices are set (arbitrage C); a price refused
writes nothing; Markets' « Manual » tag born at the first price (arbitrage B). On the Testnet double."""
from __future__ import annotations

from decimal import Decimal as D

from openinterests.research import manual
from tests.manual_scene import Manual
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam


def desk(s):
    from openinterests.research.momentum_breakout.web_decide import Desk, Sessions
    return Desk(s.tn.sc.service, Sessions(s.root / "sessions.json", clock=lambda: s.tn.sc.t))


def test_a_fresh_asset_is_long_at_market_and_has_no_figure_yet(tmp_path, sdk_types):
    s = Manual(tmp_path, mark="10.5")
    got = desk(s).asset("AVAX")
    assert got["panel"] == "prepare" and got["draft"] == {"coin": "AVAX", "direction": "long", "kind": "market"}
    assert got["now"] == "10.5" and got["figures"] is None and got["why"] is None
    assert manual.draft(s.root, "AVAX") is None                     # looking at it writes nothing


def test_the_figures_are_the_record_s_on_the_profile_s_max(tmp_path, sdk_types):
    s = Manual(tmp_path, mark="10.5")
    d = desk(s)
    assert d.prepare("AVAX", {"stop": "10"})["state"]["figures"] is None          # no Target yet: « — »
    got = d.prepare("AVAX", {"target": "12"})["state"]
    f = got["figures"]
    #: THE BLOCK SHOWS ITS QUOTE (§0octies, 2026-11-05): max $50 a trade at the Market's ceiling, 0.2 % beyond the book
    #: ($10.521), |10.521 − 10| = 0.521 → 95.96 AVAX; the risk at the ceiling 95.96 × 0.521 ≈ $50.00; its value at the
    #: estimate, 95.96 × 10.5; the RR at the estimate
    assert f["qty"] == "95.96" and f["risk"] == "$50.00" and f["rr"] == "3.0" and f["value"] == "$1,008"
    assert f["quote"]["limit_px"] == "10.521" and f["quote"]["book"] == "10.5"
    assert isinstance(f["lev"], int) and f["lev"] >= 1 and got["why"] is None


def test_a_limit_is_figured_at_its_own_price_and_market_keeps_none(tmp_path, sdk_types):
    s = Manual(tmp_path, mark="10.5")
    d = desk(s)
    got = d.prepare("AVAX", {"kind": "limit", "entry": "10.2", "stop": "10", "target": "12"})["state"]
    assert got["figures"]["qty"] == "250" and got["figures"]["risk"] == "$50.00"
    assert d.prepare("AVAX", {"kind": "market"})["state"]["draft"].get("entry") is None


def test_a_stop_on_the_wrong_side_is_said_in_the_product_s_words(tmp_path, sdk_types):
    s = Manual(tmp_path, mark="10.5")
    got = desk(s).prepare("AVAX", {"direction": "short", "stop": "10", "target": "9"})["state"]
    assert got["figures"] is None and got["why"] == "The stop 10 is not above the entry 10.5"


def test_a_price_that_is_no_number_writes_nothing(tmp_path, sdk_types):
    s = Manual(tmp_path, mark="10.5")
    got = desk(s).prepare("AVAX", {"stop": "ten"})
    assert got["ok"] is False and manual.draft(s.root, "AVAX") is None


def test_one_preparation_per_asset_nothing_travels(tmp_path, sdk_types):
    s = Manual(tmp_path, mark="10.5")
    d = desk(s)
    d.prepare("AVAX", {"stop": "10", "target": "12"})
    assert desk(s).asset("SOL")["draft"] == {"coin": "SOL", "direction": "long", "kind": "market"}
    assert manual.draft(s.root, "AVAX")["stop"] == "10"


# -- Approve, then Confirm, on the asset's page (lot 2) ---------------------------------------------------------------

def _sent(s):
    return len(s.tn.sc.double.envoyes)


def test_approve_writes_the_record_and_shows_the_quote_without_any_telegram_message(tmp_path, sdk_types):
    s = Manual(tmp_path, mark="10.5")
    d = desk(s)
    d.prepare("AVAX", {"kind": "limit", "entry": "10.2", "stop": "10", "target": "12"})
    before = _sent(s)
    got = d.approve_asset("AVAX")
    assert got["ok"], got
    m = manual.live(s.root, "AVAX", s.tn.sc.approval)
    assert m and m["order"] == {"kind": "limit", "price": "10.2"} and manual.draft(s.root, "AVAX") is None
    st = got["state"]
    assert st["panel"] == "confirming" and st["plan_id"] == m["id"] and st["quote"]["qty"]
    assert _sent(s) == before                                       # arbitrage A: no card, no message


def test_confirm_places_the_limit_on_the_double_and_still_no_message(tmp_path, sdk_types):
    s = Manual(tmp_path, mark="10.5")
    d = desk(s)
    d.prepare("AVAX", {"kind": "limit", "entry": "10.2", "stop": "10", "target": "12"})
    st = d.approve_asset("AVAX")["state"]
    before = _sent(s)
    got = d.press(st["plan_id"], "confirm", quote_at=st["quote"]["id"])
    assert got["ok"], got
    s.tn.cycle(dt=2)
    [o] = s.entries()
    assert D(str(o["px"])) == D("10.2") and D(str(o["sz"])) == D("250") and o["buy"]
    assert _sent(s) == before


def test_approve_without_a_target_writes_nothing(tmp_path, sdk_types):
    s = Manual(tmp_path, mark="10.5")
    d = desk(s)
    d.prepare("AVAX", {"stop": "10"})
    got = d.approve_asset("AVAX")
    assert got["ok"] is False and manual.live(s.root, "AVAX", s.tn.sc.approval) is None
