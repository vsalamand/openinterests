"""MARKETS' VIEWS, THE INITIAL FILTER, FLOWS' SPOT FLOOR, THE PHONE'S TABS, VOLUME × (metrics mandate, revision 3,
§1.5, §0quater.2 to .5, §3): « My columns » the columns kept, byte for byte, and the view that opens; three proposed
views made of a column's fields, changed and reset without touching « My columns »; two devices never overwrite each
other; each proposed column lists only the markets its written rule holds; a profile that never kept a filter opens on
24h and « Volume Perps $ ≥ $1M », its removal kept."""
from __future__ import annotations

import json
import re
from decimal import Decimal as D

import pytest

from openinterests.app import columns, markets_filters
from tests import account_scene
from tests.price_scene import priced

T = 1_793_000_000_000
#: [open interest (contracts), mark, oracle, hourly funding, 24h notional volume]
CAP = {"t_ms": T, "ctx": {
    "BTC": ["30000", "100000", "100000", "0.0000125", "3000000000"],
    "SOL": ["9000000", "150", "150", "0.00001", "900000000"],
    "AERO": ["40000000", "0.55", "0.55", "0.00001", "40000000"],
    "TINY": ["1000000", "0.5", "0.5", "0.00001", "2000000"],
    "xyz:NVDA": ["2000000", "170", "170", "0.00002", "500000000"]},
    "categories": {"xyz:NVDA": "stocks"}}
BASES = {"24h": {"BTC": ["31000", "99000", "99000", "0", "1"], "SOL": ["8000000", "160", "160", "0", "1"],
                 "AERO": ["41000000", "0.5", "0.5", "0", "1"], "TINY": ["900000", "0.4", "0.4", "0", "1"],
                 "xyz:NVDA": ["1400000", "180", "180", "0", "1"]}}


def mk(price, vx, spot_pct=None, spot_cvd=None, perps=None, vol_spot=None, perps_pct=None):
    out = {"price_change": {"24h": str(price)}, "volume_x": {w: str(vx) for w in ("1h", "4h", "24h", "7d")}}
    if spot_pct is not None:
        out.update(spot_cvd_pct={"24h": str(spot_pct)}, spot_cvd={"24h": str(spot_cvd)}, volume_spot={"24h": str(vol_spot)})
    if perps is not None:
        out["cvd_perps"] = {"24h": str(perps)}
    if perps_pct is not None:
        out["cvd_perps_pct"] = {"24h": str(perps_pct)}
    return out


#: AERO: spot buying, perps selling, $3M of spot. TINY: +99 % of CVD Spot on $1 000 of spot — the floor's case.
#: BTC: both selling. NVDA: no Binance venue at all
FACTS = {"t_ms": T - 600_000, "markets": {
    "BTC": mk(-1.0, 1.4, -2.0, -40_000_000, -300_000_000, 2_000_000_000, -3.0),
    "SOL": mk(3.0, 0.9, 1.5, 6_000_000, 2_000_000, 400_000_000, 1.0),
    "AERO": mk(5.0, 7.5, 25.5, 800_000, -284_000, 3_000_000, -9.5),
    "TINY": mk(9.0, 40.0, 99.0, 990, -10_000, 1_000, -5.0),
    "xyz:NVDA": mk(-4.5, 3.8)}}
CAP, BASES = priced(CAP, BASES, FACTS["markets"])
NO_FILTER = {"tf": "24h", "types": [], "where": []}


def view(name, config=None, scope=NO_FILTER):
    cfg = dict(columns.default(), view=name, scope=scope, **(config or {}))
    table = columns.facts(CAP, BASES, FACTS)
    return [[c for c, _ in columns.ranked(table, s, scope=columns.scope_of(cfg))[0]] for s in columns.view_columns(cfg)]


def mine(cols, scope=NO_FILTER) -> dict:
    """A PROFILE'S MOVERS (formerly Overview) CHANGED BY THE USER (M2: « My columns » retired) to `cols`."""
    return dict(columns.default(), view="movers", custom={"movers": {"columns": [dict(c) for c in cols]}}, scope=scope)


def write(tmp, markets):
    (account_scene.mine(tmp) / "profile.json").write_text(json.dumps({"risk": {"x": 1}, "markets": markets}))


VINCENT = {"columns": [{"metric": "oi", "order": "highest", "type": "All"},
                       {"metric": "funding", "order": "highest", "window": "%/yr"},
                       {"metric": "spot_cvd", "order": "highest", "window": "24h"},
                       {"metric": "volatility", "order": "highest", "window": "1D"},
                       {"metric": "rsi", "order": "lowest", "window": "1D"}],
           "phone": 1, "set_at_ms": 1794309759000,
           "scope": {"tf": "24h", "types": [], "where": [{"metric": "oi", "op": "at_least", "v": ["5M"]}]},
           "scope_set_at_ms": 1794333322000}


# -- My columns retired (M2), the themes kept ----------------------------------------------------------------------

def test_a_profile_that_kept_my_columns_opens_on_levels_its_filter_kept_the_floor_added(tmp_path):
    """VINCENT'S PROFILE AS SERVED ON 2026-11-11: « My columns » retired (M2, Vincent 2026-11-30: « pas besoin de garder
    les colonnes enregsitrées ») — it opens on the first theme, Levels (framing 93-markets-levels); its filter kept, the
    floor added once (kept before it)."""
    write(tmp_path, VINCENT)
    got = columns.load(tmp_path)
    assert got["view"] == "levels" and columns.view_columns(got) == list(columns.PROPOSED["levels"])
    assert got["scope"]["where"] == [columns.FLOOR] + VINCENT["scope"]["where"]
    assert got["scope_v"] == VINCENT["scope_set_at_ms"]
    page = columns.board(CAP, bases=BASES, extra=FACTS, config=got)
    assert 'class="on" data-view="levels"' in page
    assert page.split('<div class="board">')[1].split("<script")[0].count('<section class="rd') == 4


def test_changing_or_resetting_a_theme_never_touches_the_rest_of_the_profile(tmp_path):
    write(tmp_path, VINCENT)
    before = json.loads((account_scene.mine(tmp_path) / "profile.json").read_text())["markets"]
    kept = {k: before[k] for k in ("columns", "phone", "set_at_ms", "scope", "scope_set_at_ms")}
    #: SWITCH TO MOVERS, CHANGE ITS FIRST COLUMN'S ORDER, THEN RESET IT
    got = columns.save(tmp_path, {"view": "movers", "custom": {}}, at_ms=10)
    assert got["view"] == "movers" and got["views_v"] == 10
    cols = [dict(c) for c in columns.PROPOSED["movers"]]
    cols[0]["order"] = "lowest"
    got = columns.save(tmp_path, {"view": "movers", "custom": {"movers": {"columns": cols}}, "views_v": 10}, at_ms=11)
    assert columns.view_columns(got)[0]["order"] == "lowest"
    got = columns.save(tmp_path, {"view": "movers", "custom": {}, "views_v": got["views_v"]}, at_ms=12)
    assert columns.view_columns(got) == list(columns.PROPOSED["movers"])
    after = json.loads((account_scene.mine(tmp_path) / "profile.json").read_text())
    assert {k: after["markets"][k] for k in kept} == kept and after["risk"] == {"x": 1}


def test_two_devices_never_overwrite_each_other_s_views(tmp_path):
    write(tmp_path, VINCENT)
    columns.save(tmp_path, {"view": "flows", "custom": {}}, at_ms=20)
    #: a page still on the version before (none) — refused, the setting kept returned
    with pytest.raises(columns.Stale):
        columns.save(tmp_path, {"view": "trend", "custom": {}}, at_ms=21)
    with pytest.raises(columns.Stale):
        columns.save(tmp_path, {"view": "trend", "custom": {}, "views_v": 19}, at_ms=22)
    assert columns.load(tmp_path)["view"] == "flows"
    #: a columns' save on its own version is not refused by the views' version, nor the reverse
    columns.save(tmp_path, {"columns": VINCENT["columns"], "phone": 0, "v": VINCENT["set_at_ms"]}, at_ms=23)
    assert columns.load(tmp_path)["view"] == "flows"


def test_a_view_save_that_does_not_read_is_refused():
    for bad in ({"view": "mine2", "custom": {}}, {"view": "flows", "custom": {"mine": {"columns": []}}},
                {"view": "flows", "custom": {"pxoi": {"columns": []}}}, {"view": "pxoi", "custom": {}},
                {"view": "flows", "custom": {"flows": {"columns": []}}}):
        with pytest.raises(ValueError):
            columns.clean_views(bad, strict=True)


def test_the_desk_s_one_route_keeps_a_view(tmp_path):
    """THE DESK UNCHANGED: its columns' route carries a view's save (`custom`) and answers with the setting kept."""
    from openinterests.app.web_decide import Desk
    desk = Desk.__new__(Desk)
    desk.service = type("S", (), {"_momentum": tmp_path})()
    desk.clock = lambda: 7
    code, out = desk.set_columns({"view": "trend", "custom": {}})
    assert code == 200 and out["view"] == "trend" and out["views_v"] == 7000 and out["mine"] is False


# -- a profile that kept nothing -------------------------------------------------------------------------------------

def test_a_profile_that_never_kept_a_filter_opens_on_24h_and_the_floor(tmp_path):
    """M2 (decided by Vincent, 2026-11-30: « Markets s'ouvre par défaut sur les actifs liquides »): « Volume 24h from $5M »
    the one filter active at the opening — replacing « Aucun filtre actif par défaut » (2026-11-21)."""
    got = columns.load(tmp_path)
    assert got["scope"] == columns.INITIAL_SCOPE == dict(NO_FILTER, where=[columns.FLOOR]) and "scope_v" not in got
    assert got["view"] == "levels" and got["mine"] is False
    page = columns.board(CAP, bases=BASES, extra=FACTS, config=got)
    #: THE FLOOR'S CHIP ON, NO « CLEAR » — it would give the same bar back
    bar = page.split('id="oifilters"')[1].split("</div></div>")[0]
    assert '<button type="button" class="gch on" data-g="ed" data-m="volume_usd">Volume 24h from $5M' in bar
    assert "Clear" not in bar
    assert markets_filters.chip_text({"metric": "volume_usd", "op": "at_least", "v": ["1M"]}, "4h") == "Volume 24h from $1M"


def test_a_filter_kept_since_the_floor_is_never_touched_even_empty(tmp_path):
    write(tmp_path, {"scope": NO_FILTER, "scope_set_at_ms": 5, "scope_floor": True})
    assert columns.load(tmp_path)["scope"] == NO_FILTER
    write(tmp_path, dict(VINCENT, scope_set_at_ms=5, scope_floor=True))
    assert columns.load(tmp_path)["scope"] == VINCENT["scope"]


# -- the proposed views' rules ---------------------------------------------------------------------------------------

def test_each_proposed_column_lists_only_markets_that_hold_its_written_rule():
    t = columns.facts(CAP, BASES, FACTS)
    for name in columns.VIEW_IDS:
        sc = columns.scope_of(dict(columns.default(), view=name, scope=NO_FILTER))
        for spec in columns.PROPOSED[name]:
            e = columns.effective(spec, sc)
            for coin, f in columns.ranked(t, spec, scope=sc)[0]:
                for c in e.get("where") or ():
                    x = columns.value(f, c["metric"], c.get("window"))
                    assert x is not None and columns.holds(x, c["op"], c["v"]), (name, spec.get("name"), coin, c)
    up_up, down_up, _longs, _shorts = view("positioning")
    #: Price % and Open interest % (contracts) signs: SOL +3 % / +12.5 %; BTC −1 % / −3.2 %; NVDA −4.5 % / +42.9 %
    assert "SOL" in up_up and "xyz:NVDA" in down_up and "BTC" not in up_up + down_up


def test_flows_spot_floor_keeps_a_tiny_spot_volume_out_of_every_column_ranked_by_cvd_spot_pct():
    """+99 % of CVD Spot on $1 000 of spot volume ranks nothing (§0quater.5); a stock with no Binance venue is in no
    Flows column."""
    spot_up, spot_down, perps_up, perps_down = view("flows")
    assert "TINY" not in spot_up + spot_down and "TINY" in perps_down
    assert spot_up == ["AERO"] and spot_down == ["BTC"]
    assert all("xyz:NVDA" not in col for col in (spot_up, spot_down, perps_up, perps_down))
    #: AN ANSWER'S COLUMN SAYS DATA'S WORDS AND ITS RULE UNDER THEM (lot 2, fourth review); its floor in « Combined with »
    e = columns.effective(columns.clean_columns({"columns": [columns._rc("Spot buying, perps selling")]})["columns"][0],
                          {"tf": "4h"})
    assert columns.title(e) == "Spot buying, perps selling"
    #: IN WORDS, NO VENUE (Markets M2: « jamais ≥ devant un chiffre », « sources derrière un ⓘ »)
    assert columns.rule_text(e) == "Spot 2% and above · perps −2% and below"
    assert columns.cond_text(e["where"][2]) == "Volume Spot $ 4h from $1M"


def test_a_combined_column_says_its_rule_and_its_second_measure():
    page = columns.board(CAP, bases=BASES, extra=FACTS, config=dict(columns.default(), view="flows", scope=NO_FILTER))
    #: A THEME COLUMN SAYS ITS CAPTION, ITS VENUES BEHIND AN ⓘ (M2)
    assert '<div class="cdsc">Spot CVD % · 2% and above<button type="button" class="pfi cdi"' in page
    aero = page.split('data-col="0"')[1].split('data-coin="AERO"')[1].split("</a>")[0]
    assert '+25.5%</div><div class="sub lv">Perps −9.5%</div>' in aero
    page = columns.board(CAP, bases=BASES, extra=FACTS, config=dict(columns.default(), view="positioning", scope=NO_FILTER))
    assert '<div class="cdsc">OI % · up 2% and more · price down</div>' in page
    nvda = page.split('data-col="1"')[1].split('data-coin="xyz:NVDA"')[1].split("</a>")[0]
    #: SIGNED, NEVER AN ARROW (Vincent, 2026-11-14: « les variations signées partout (« −3.2% », « +3.2% »), plutôt que les flèches »)
    assert "+42.9%</div><div class=\"sub lv\">Price −4.5%" in nvda
    #: A NAMED COLUMN WHOSE RULE DOES NOT SAY ITS METRIC keeps it under its name
    squeeze = {"metric": "volume_change", "order": "highest", "name": "Squeeze watch",
               "where": [{"metric": "funding", "window": "%/yr", "op": "below", "v": ["0"]}]}
    page = columns.board(CAP, bases=BASES, extra=FACTS, config=mine([squeeze]))
    assert '<div class="chd2"><span class="cmeta">Volume %</span></div>' in page
    #: A COLUMN OF ONE METRIC keeps its level: the 24h volume under Rel. volume
    rel = mine([{"metric": "volume_x", "order": "highest", "window": "24h"}])
    page = columns.board(CAP, bases=BASES, extra=FACTS, config=rel)
    assert '>7.5×</div><div class="sub lv">$40.0M</div>' in page.split('data-coin="AERO"')[1].split("</a>")[0]
    #: ITS PERIOD SAID WHEN THE BAR'S IS ANOTHER (UX-M2, Vincent 2026-11-11): the 24h volume never read as the 7 days'
    for tf in ("1h", "4h", "7d"):
        page = columns.board(CAP, bases=BASES, extra=FACTS, config=dict(rel, scope=dict(NO_FILTER, tf=tf)))
        aero = page.split('data-coin="AERO"')[1].split("</a>")[0]
        assert '<div class="sub lv">$40.0M · 24h</div>' in aero, tf
    #: …and under Volume %, the same level (its family); the open interest's, a level now, without a period
    for w, said in (("7d", "$40.0M · 24h"), ("1h", "$40.0M · 24h"), ("24h", "$40.0M"), (None, "$40.0M")):
        assert columns.level_text("volume_change", D("40000000"), w) == said
    assert columns.level_text("oi_change", D("9000000"), "7d") == "$9.0M"


# -- Volume × -------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("tf", ["1h", "4h", "24h", "7d"])
def test_volume_x_ranks_and_filters_markets_at_each_period(tf):
    scope = {"tf": tf, "types": [], "where": [{"metric": "volume_x", "op": "at_least", "v": ["2"]}]}
    first = view("movers", config={"custom": mine([{"metric": "volume_x", "order": "highest", "window": "24h"}])["custom"]},
                 scope=scope)[0]
    assert first == ["TINY", "AERO", "xyz:NVDA"]
    assert columns.value_text("volume_x", D("7.54")) == "7.5×" and columns.value_text("volume_x", D("434.2")) == "434×"


# -- the phone ------------------------------------------------------------------------------------------------------

def test_columns_with_names_of_32_characters_each_named_whole_in_the_phones_chips():
    """ON A PHONE THE THEME'S COLUMNS ARE CHIPS (M2): each title whole, its count; no tab bar that runs off the screen."""
    names = [f"Spot + · Perps − watch list no {i}"[:32] for i in range(4)]
    assert all(len(n) == 32 for n in names)
    page = columns.board(CAP, bases=BASES, extra=FACTS,
                         config=mine([{"metric": "price_change", "order": "highest", "name": n} for n in names]))
    assert 'id="oitabs"' not in page
    chips = page.split('<div class="csw" id="oichips">')[1].split("</div>")[0]
    assert re.findall(r"<span>([^<]+)</span><b>(\d+)</b>", chips) == [(n, "5") for n in names]


# -- independent review, before presenting ----------------------------------------------------------------------------

def test_the_view_chosen_is_navigation_never_refused_nor_overwriting_a_changed_view(tmp_path):
    """Independent review, objection 2: a view chosen on a second device was refused as « changed elsewhere ». The view
    a page shows is its own; the last one chosen is kept for the next opening, last chosen wins, never a version
    conflict, never touching the proposed views changed."""
    write(tmp_path, VINCENT)
    cols = [dict(c) for c in columns.PROPOSED["movers"]]
    cols[0]["order"] = "lowest"
    kept = columns.save(tmp_path, {"view": "movers", "custom": {"movers": {"columns": cols}}}, at_ms=40)
    #: another device, which never saw version 40, chooses Flows: kept, the change to Movers untouched
    got = columns.save(tmp_path, {"view": "flows"}, at_ms=41)
    assert got["view"] == "flows" and got["custom"] == kept["custom"] and got["views_v"] == kept["views_v"]
    with pytest.raises(ValueError):
        columns.save(tmp_path, {"view": "nowhere"}, at_ms=42)


def test_a_change_too_small_for_one_decimal_keeps_its_sign():
    """Independent review, objection 3: « OI 0.0% » under a rule « Open interest % > 0 »."""
    #: SIGNED, NEVER AN ARROW (Vincent, 2026-11-14: « les variations signées partout (« −3.2% », « +3.2% »), plutôt que les flèches »)
    assert columns.value_text("oi_change", D("0.03")) == "+0.03%"
    assert columns.value_text("price_change", D("-0.04")) == "−0.04%"
    assert columns.value_text("oi_change", D("0")) == "0.0%" and columns.value_text("oi_change", D("0.06")) == "+0.1%"
    #: ROUNDED TO 0.00 %, NO DIRECTION (lot 2, sixth review): judged and shown as displayed, Markets and Data alike
    assert columns.value_text("oi_change", D("0.003")) == "0.00%" and columns.as_shown("price_change", D("0.004")) == 0
    assert columns.value_text("spot_cvd_pct", D("-0.02")) == "−0.02%" and columns.value_text("spot_cvd_pct", D("2.5")) == "+2.5%"
    assert columns.value_text("spot_cvd_pct", D("-2.5")) == "−2.5%" and columns.value_text("spot_cvd_pct", D("-0.004")) == "0.00%"
