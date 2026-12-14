"""TRADE IDEAS, LOT C (`docs/machine/IDEAS-MANDATE.md` §4): Markets — Explore, the view that opens; the columns of ideas
(« Trade Ideas » and one per strategy), their rows, order, filters, foot and states; the readings' columns by their
standard names; on a phone, the title as the columns' switcher and the bar on one line; a kept profile untouched."""
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from openinterests.app import columns, markets_filters
from openinterests.app import pages as mpages
from tests.test_markets_views import BASES, CAP, FACTS, NO_FILTER
from tests.account_scene import mine

H4 = 4 * 3_600_000
STRATS = [{"id": "spot-bid-breakout", "name": "Spot bid · Breakout", "sub": "Long · 4H"},
          {"id": "short-build-up-breakdown", "name": "Short build-up · Breakdown", "sub": "Short · 4H"}]


def _idea(coin, strategy, direction, close_ms, name=None):
    return {"id": f"{strategy}-{coin}-{close_ms}", "coin": coin, "strategy": strategy, "direction": direction,
            "close_ms": close_ms, "name": name or next(s["name"] for s in STRATS if s["id"] == strategy)}


IDEAS = [_idea("SOL", "spot-bid-breakout", "long", 2 * H4), _idea("BTC", "short-build-up-breakdown", "short", 3 * H4),
         _idea("SOL", "short-build-up-breakdown", "short", H4), _idea("xyz:NVDA", "short-build-up-breakdown", "short", H4)]


def _col(spec=columns.IDEAS_ALL, scope=NO_FILTER, ideas=IDEAS, strategies=STRATS, untraded=frozenset()):
    table = columns.facts(CAP, BASES, FACTS)
    return columns.ideas_column(ideas, table, dict(spec), strategies=strategies, states={}, scope=scope,
                                untraded=untraded)


def _rows(html):
    return re.findall(r'data-coin="([^"]+)" data-idea="[^"]+">.*?<div class="px cv (pos|neg)">(Long|Short)</div>', html)


def test_the_themes_open_on_levels_the_readings_among_them(tmp_path):
    #: LEVELS OPENS A PROFILE THAT KEPT NOTHING (framing 93-markets-levels, Vincent 2026-12-14: « Markets Levels puis
    #: Movers »); M2'S THEMES (validated on 2026-12-01), Overview renamed Movers
    got = columns.load(tmp_path)
    assert got["view"] == "levels"
    #: DATA'S ANSWERS, the same synthesis (lot 2, fourth review): « Heavy volume », the two « OI rising »
    assert [c.get("reading") for c in columns.view_columns(dict(got, view="movers"))][3] == "Heavy volume"
    assert [c.get("reading") for c in columns.view_columns(dict(got, view="positioning"))][:2] == [
        "OI rising as price rises", "OI rising as price falls"]
    assert [v for v, _ in columns.VIEWS] == ["levels", "movers", "trend", "positioning", "flows"]


def test_a_kept_profile_opens_byte_for_byte_as_before(tmp_path):
    """Preuve 10: a profile's theme, its columns and its scope kept are read as written — nothing added, reordered or
    renamed (M2: a retired view's are not kept, decided by Vincent on 2026-11-30)."""
    kept = {"columns": [{"metric": "oi_change", "order": "highest", "window": "24h"}], "phone": 0, "set_at_ms": 5,
            "views": {"view": "positioning", "custom": {"positioning": {"columns": [
                {"metric": "price_change", "order": "lowest", "window": "24h", "name": "Price ↓ · OI ↑",
                 "where": [{"metric": "price_change", "op": "below", "v": ["0"], "window": "24h"},
                           {"metric": "oi_change", "op": "above", "v": ["0"], "window": "24h"}]}]}}},
            "views_set_at_ms": 6, "scope": NO_FILTER, "scope_set_at_ms": 7, "scope_floor": True}
    (mine(tmp_path) / "profile.json").write_text(json.dumps({"markets": kept}))
    got = columns.load(tmp_path)
    assert got["view"] == "positioning" and got["scope"] == NO_FILTER
    assert got["custom"]["positioning"]["columns"] == kept["views"]["custom"]["positioning"]["columns"]


def test_a_column_of_ideas_is_kept_as_the_user_set_it_and_nothing_else():
    got = columns.clean_columns({"columns": [
        {"kind": "ideas", "strategies": "all"},
        {"kind": "ideas", "strategies": ["spot-bid-breakout"], "order": "oldest", "name": " Spot  bid ",
         "where": [{"metric": "price_change", "op": "above", "v": ["0"]}], "metric": "oi"}]})["columns"]
    assert got[0] == {"kind": "ideas", "strategies": "all", "order": "newest"}
    assert got[1] == {"kind": "ideas", "strategies": ["spot-bid-breakout"], "order": "oldest", "name": "Spot bid",
                      "where": [{"op": "above", "v": ["0"], "metric": "price_change", "window": "24h"}]}
    for bad in ({"kind": "ideas", "strategies": []}, {"kind": "ideas", "strategies": ["../x"]},
                {"kind": "ideas", "strategies": "some"}):
        with pytest.raises(ValueError):
            columns.clean_columns({"columns": [bad]})


def test_a_reading_s_column_keeps_its_reading_only_while_it_is_that_reading():
    spot = dict(columns.clean_columns({"columns": [columns._rc("Spot buying, perps selling")]})["columns"][0])
    assert columns.clean_columns({"columns": [spot]})["columns"][0]["reading"] == "Spot buying, perps selling"
    changed = dict(spot, where=spot["where"][:2])
    assert "reading" not in columns.clean_columns({"columns": [changed]})["columns"][0]
    #: SORTED, IT IS STILL THAT ANSWER (lot 2, sixth review): the order is not part of the reading
    assert columns.clean_columns({"columns": [dict(spot, order="lowest")]})["columns"][0]["reading"] == spot["reading"]


def test_trade_ideas_newest_first_each_with_its_side_and_its_strategy():
    html = _col()
    assert _rows(html) == [("BTC", "neg", "Short"), ("SOL", "pos", "Long"), ("SOL", "neg", "Short"),
                           ("xyz:NVDA", "neg", "Short")]
    assert '<div class="sub lv">Spot bid · Breakout</div>' in html and "From 2 active strategies" in html
    assert "4 ideas · " not in html and '<div class="rfoot">4 ideas</div>' in html
    assert 'href="/asset/sol/?from=0&amp;idea=spot-bid-breakout-SOL-28800000"' in html
    oldest = _col(dict(columns.IDEAS_ALL, order="oldest"))
    assert [c for c, _, _ in _rows(oldest)] == ["SOL", "xyz:NVDA", "SOL", "BTC"]


def test_a_strategy_s_column_shows_its_side_only():
    html = _col({"kind": "ideas", "strategies": ["short-build-up-breakdown"], "name": "Short build-up · Breakdown"})
    assert [c for c, _, _ in _rows(html)] == ["BTC", "SOL", "xyz:NVDA"] and 'class="sub lv"' not in html
    assert ">Short · 4H<" in html


def test_the_bar_s_filters_hide_ideas_and_the_foot_says_how_many():
    html = _col(scope={"tf": "24h", "types": ["Crypto"], "where": []})
    assert "xyz:NVDA" not in "".join(c for c, _, _ in _rows(html))
    assert '<div class="rfoot">3 ideas · 1 hidden by filters</div>' in html


def test_its_own_conditions_hide_ideas_too():
    html = _col(dict(columns.IDEAS_ALL, where=[{"metric": "price_change", "op": "above", "v": ["0"]}]))
    assert [c for c, _, _ in _rows(html)] == ["SOL", "SOL"] and "· Price % above 0" in html


def test_a_market_the_order_s_network_does_not_trade_is_counted_apart():
    html = _col(untraded=frozenset({"xyz:NVDA"}))
    assert '<div class="rfoot">3 ideas · 1 not traded on Testnet</div>' in html


@pytest.mark.parametrize("spec,strategies,ideas,says", [
    (columns.IDEAS_ALL, [], IDEAS, ["No active strategy", "<b>No ideas</b>", 'href="/portfolio/playbook/">Choose strategies<']),
    ({"kind": "ideas", "strategies": ["volume-spike-breakout"], "name": "Volume spike · Breakout"}, STRATS, IDEAS,
     [">Inactive<", "<b>No ideas</b>"]),
    #: NO IDEA: WHEN THE NEXT CAN COME, never « 0 ideas » under « No ideas » (review of the journeys, 2026-11-12)
    (columns.IDEAS_ALL, STRATS, [], ["From 2 active strategies", "<b>No ideas</b>", '<span class="sub">Next close <time data-at=']),
])
def test_its_states_without_a_sentence(spec, strategies, ideas, says):
    html = _col(spec, strategies=strategies, ideas=ideas)
    assert all(x in html for x in says), html
    assert "Choose strategies" not in html or not strategies
    assert "0 ideas" not in html


def test_markets_draws_explore_without_the_ideas():
    """Strategies mandate §6: the live ideas given, Markets draws none of them nor hands them to its script."""
    cfg = dict(columns.default(), view="positioning", scope=NO_FILTER)
    page = columns.board(CAP, bases=BASES, extra=FACTS, config=cfg, ideas=IDEAS, strategies=STRATS,
                         untraded=frozenset({"xyz:NVDA"}))
    head = page.split('<script id="oidata"')[0]
    assert 'class="rd ideas' not in page and head.count('<section class="rd') == 4
    data = json.loads(page.split('<script id="oidata" type="application/json">')[1].split("</script>")[0])
    assert not {"ideas", "strategies", "untraded"} & set(data)
    assert data["readings"]["OI rising as price falls"]["reading"] == "OI rising as price falls"
    #: IN WORDS, NO VENUE (Markets M2)
    assert data["rfacts"]["Spot buying, perps selling"] == "Spot 2% and above · perps −2% and below"
    assert "Short build-up" not in data["readings"]
    assert 'id="oitabs"' not in page


def test_the_phone_s_bar_holds_on_one_line():
    bar = markets_filters.bar({"tf": "24h", "types": [], "where": [{"metric": "volume_usd", "op": "at_least", "v": ["1M"]}]})
    phone = bar.split('<div class="gfm">')[1]
    assert "gtags" not in phone and 'aria-label="Filters"' in phone and "Filters" not in re.sub(r"<[^>]+>", "", phone)
    assert re.sub(r"<[^>]+>", "", phone) == "24h1"


def test_the_ideas_read_for_the_pages_outside_the_order_path(tmp_path, monkeypatch):
    from openinterests.ideas import trade_ideas as ideas
    ideas.install(tmp_path, now_iso="2026-11-12T12:00:00.000Z")
    book = {"ideas": {i["id"]: dict(i, end=None) for i in [
        _idea("SOL", "spot-bid-breakout", "long", 2 * H4), _idea("xyz:GOLD", "short-build-up-breakdown", "short", H4),
        dict(_idea("BTC", "spot-bid-breakout", "long", H4), id="ended")]}, "judged": {}}
    book["ideas"]["ended"]["end"] = {"reason": "stop", "at_ms": 1}
    ideas.save(tmp_path, book, now_ms=3 * H4)
    monkeypatch.setenv("OI_NETWORK", "testnet")
    live, strategies, untraded = mpages.trade_ideas(tmp_path, 3 * H4, listing=lambda root, now: frozenset({"SOL", "BTC"}))
    assert [i["coin"] for i in live] == ["SOL", "xyz:GOLD"] and untraded == {"xyz:GOLD"}
    assert {s["id"]: s["sub"] for s in strategies}["volume-spike-breakout"] == "Long · Daily"
    _, _, unknown = mpages.trade_ideas(tmp_path, 3 * H4, listing=lambda root, now: None)
    assert unknown == frozenset()                                    # unread is never « not traded »
    monkeypatch.setenv("OI_NETWORK", "mainnet")
    assert mpages.trade_ideas(tmp_path, 3 * H4, listing=lambda root, now: frozenset())[2] == frozenset()


def test_a_former_setup_saved_keeps_its_period_and_order_when_it_becomes_the_answer():
    """CODEX ON a053415b: « Long build-up » saved on 7d, lowest, came back 24h, highest — the user's settings reset."""
    from openinterests.app import columns
    from openinterests.market import readings
    saved = dict(readings.column("Long build-up"), name="Long build-up", reading="Long build-up", window="7d",
                 order="lowest")
    col = columns.clean_columns({"columns": [saved]})["columns"][0]
    assert col["reading"] == readings.FORMER["Long build-up"]
    assert (col.get("window"), col.get("order")) == ("7d", "lowest")
