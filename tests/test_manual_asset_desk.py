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
    #: max $50 a trade, |10.5 − 10| = 0.5 → 100 AVAX; the effective risk 100 × 0.5
    assert f["qty"] == "100" and f["risk"] == "$50.00" and f["rr"] == "3.0" and f["value"] == "$1,050"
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


def test_the_manual_tag_is_born_at_the_first_price():
    assert not manual.tagged(None) and not manual.tagged({"direction": "short", "kind": "market"})
    assert manual.tagged({"kind": "limit"}) and manual.tagged({"kind": "market", "stop": "1"})
    assert manual.tagged({"kind": "market", "target": "2"})


def test_one_preparation_per_asset_nothing_travels(tmp_path, sdk_types):
    s = Manual(tmp_path, mark="10.5")
    d = desk(s)
    d.prepare("AVAX", {"stop": "10", "target": "12"})
    assert desk(s).asset("SOL")["draft"] == {"coin": "SOL", "direction": "long", "kind": "market"}
    assert manual.draft(s.root, "AVAX")["stop"] == "10"
