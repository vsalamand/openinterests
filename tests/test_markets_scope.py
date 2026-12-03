"""MARKETS' GLOBAL FILTERS, THE MODEL (cadrage `openinterests-reviews/50-markets-global-filters`, maquettes and D1 – D5
validated by Vincent on 2026-11-09; lot L1, no interface): one scope for every column — the asset types, the timeframe,
the criteria, all to hold (AND), each criterion with its own period. It filters the whole universe before any column
ranks it; a value not read never passes; it is kept apart from the columns, each with its version, so that neither an
old page nor another device erases what was set since; an unreadable setting is never overwritten."""
from __future__ import annotations

import json
import re

import pytest

from openinterests.app import columns

from tests.test_markets_columns import BASES, CAP, FACTS
from tests.account_scene import mine

CRYPTO_BIG = {"tf": "24h", "types": ["Crypto"],
              "where": [{"metric": "oi", "op": "at_least", "v": ["50M"]}]}


#: THE BAR LEFT EMPTY, AND « MY COLUMNS » KEPT WITH THE FORMER DEFAULT SET (metrics mandate §1.5, 2da1addd): a profile
#: that kept nothing opens on Explore with the initial filter instead
EMPTY = {"tf": "24h", "types": [], "where": []}
#: « MY COLUMNS » RETIRED (M2): the same set kept as the user's own Overview
MINE = dict(columns.default(), view="overview", custom={"overview": {"columns": [dict(c) for c in columns.DEFAULT]}},
            scope=EMPTY)


def coins(rows):
    return [c for c, _ in rows]


# -- the universe, before any column ----------------------------------------------------------------------------------

def test_the_scope_filters_every_column_before_it_ranks():
    t = columns.facts(CAP, BASES, FACTS)
    spec = {"metric": "funding", "order": "lowest", "window": "%/h"}
    assert coins(columns.ranked(t, spec)[0]) == ["WIF", "SUI", "JUP", "xyz:GOLD", "BTC"]
    rows, _ = columns.ranked(t, spec, scope=CRYPTO_BIG)
    #: Crypto and open interest ≥ $50M: BTC $3B, SUI $310M, WIF $77M in; JUP $25M and the gold out
    assert coins(rows) == ["WIF", "SUI", "BTC"]
    rows, _ = columns.ranked(t, spec, scope={"tf": "24h", "types": ["Commodities"], "where": []})
    assert coins(rows) == ["xyz:GOLD"]
    rows, _ = columns.ranked(t, spec, scope={"tf": "24h", "types": ["Crypto", "Commodities"], "where": []})
    assert set(coins(rows)) == {"WIF", "SUI", "JUP", "xyz:GOLD", "BTC"}


def test_a_criterion_is_measured_on_the_timeframe_chosen_above():
    """Vincent, 2026-11-09: « ce qui est mesuré, c'est en fonction du time frame qui est choisi » — no period of its own."""
    t = columns.facts(CAP, BASES, FACTS)
    spec = {"metric": "oi", "order": "highest"}
    crit = {"metric": "oi_change", "op": "at_least", "v": ["1"]}
    #: OI % 24h: SUI +4.65 %, WIF +5.6 %, BTC +3.4 % ; JUP unread
    on_24h = coins(columns.ranked(t, spec, scope={"tf": "24h", "types": [], "where": [crit]})[0])
    assert on_24h == ["BTC", "SUI", "WIF"]
    #: the same criterion, the timeframe on 1h: SUI alone has a capture an hour before
    on_1h = coins(columns.ranked(t, spec, scope={"tf": "1h", "types": [], "where": [crit]})[0])
    assert on_1h == ["SUI"]
    #: a former page's own period is not kept
    assert "win" not in columns.clean_scope({"where": [dict(crit, win="7d")]})["where"][0]


def test_a_value_not_read_never_passes_and_a_failure_decides():
    t = columns.facts(CAP, BASES, FACTS)
    sc = {"tf": "24h", "types": [], "where": [{"metric": "volume_change", "op": "at_least", "v": ["10"], "win": "24h"}]}
    assert columns.admit(t["BTC"], sc) == "in"            # +20 %
    assert columns.admit(t["SUI"], sc) == "failed"        # 0 %
    assert columns.admit(t["JUP"], sc) == "unknown"       # not read
    #: a type not read is unknown under a type, never « another type »
    assert columns.admit(dict(t["BTC"], type=None), {"tf": "24h", "types": ["Crypto"], "where": []}) == "unknown"
    #: CATEGORIES NOT READ AT THIS CAPTURE (2026-11-21, the initial « Crypto »): a market of Hyperliquid's first DEX is
    #: Crypto, as when the categories do not list it; a builder DEX's market has no type — unknown under a type, in « All »
    t = columns.facts(dict(CAP, categories={}), BASES, FACTS)
    crypto, every = {"tf": "24h", "types": ["Crypto"], "where": []}, {"tf": "24h", "types": [], "where": []}
    assert columns.admit(t["BTC"], crypto, cats_read=False) == "in"
    assert columns.admit(t["xyz:GOLD"], crypto, cats_read=False) == "unknown"
    assert columns.admit(t["xyz:GOLD"], {"tf": "24h", "types": ["Commodities"], "where": []}, cats_read=False) == "unknown"
    assert columns.admit(t["BTC"], every, cats_read=False) == "in" and columns.admit(t["xyz:GOLD"], every, cats_read=False) == "in"


def test_funding_criterion_in_its_unit():
    t = columns.facts(CAP, BASES, FACTS)
    sc = {"tf": "24h", "types": [], "where": [{"metric": "funding", "op": "at_most", "v": ["0"], "unit": "%/8h"}]}
    assert columns.admit(t["WIF"], sc) == "in" and columns.admit(t["BTC"], sc) == "failed"


def test_the_board_ranks_within_the_scope_and_the_page_carries_it():
    cfg = dict(MINE, scope={"tf": "24h", "types": ["Commodities"], "where": []})
    page = columns.board(CAP, bases=BASES, extra=FACTS, config=cfg)
    head = page.split('<script id="oidata"')[0]
    assert head.count('data-coin="xyz:GOLD"') == 2 and 'data-coin="BTC"' not in head
    doc = json.loads(page.split('<script id="oidata" type="application/json">')[1].split("</script>")[0])
    assert doc["config"]["scope"]["types"] == ["Commodities"] and "nocats" not in doc
    #: WITHOUT A SETTING KEPT, the page carries the profile that kept nothing — its initial filter (metrics mandate §1.5,
    #: 2da1addd) — and no flag
    plain = columns.board(CAP, bases=BASES, extra=FACTS)
    data = json.loads(plain.split('<script id="oidata" type="application/json">')[1].split("</script>")[0])
    assert data["config"]["scope"] == columns.default()["scope"] and '"nocats"' not in plain
    assert '"nocats":true' in columns.board(dict(CAP, categories={}), bases=BASES, extra=FACTS,
                                            config=dict(columns.default(), scope={"tf": "24h", "types": ["Crypto"], "where": []}))


def test_no_scope_changes_nothing():
    #: the profile that kept nothing opens on every type (Vincent, 2026-11-21: « il faut que ce soit sur tous les
    #: markets »), the floor its one filter (M2, decided 2026-11-30: « Volume 24h from $5M »)
    assert columns.default()["scope"] == {"tf": "24h", "types": [], "where": [columns.FLOOR]}
    t = columns.facts(CAP, BASES, FACTS)
    for spec in columns.DEFAULT:
        assert columns.ranked(t, spec) == columns.ranked(t, spec, scope=EMPTY)


# -- the scope, cleaned and kept ----------------------------------------------------------------------------------------

def test_a_scope_is_cleaned_and_anything_else_refused():
    got = columns.clean_scope({"tf": "7d", "types": ["Stocks", "Crypto", "Crypto"],
                               "where": [{"metric": "price_change", "op": "at_most", "v": ["-2"], "win": "4h"},
                                         {"metric": "funding", "op": "below", "v": ["0"], "unit": "%/8h"},
                                         {"metric": "oi", "op": "at_least", "v": ["20M"], "win": "4h"}]})
    assert got == {"tf": "7d", "types": ["Crypto", "Stocks"],
                   "where": [{"metric": "price_change", "op": "at_most", "v": ["-2"]},
                             {"metric": "funding", "op": "below", "v": ["0"], "unit": "%/8h"},
                             {"metric": "oi", "op": "at_least", "v": ["20M"]}]}
    assert columns.clean_scope(None) == {"tf": "24h", "types": [], "where": []}
    for bad in ({"tf": "12h"}, {"types": ["Gold"]}, {"where": [{"metric": "macd", "op": "above", "v": ["1"]}]},
                {"where": [{"metric": "oi", "op": "above", "v": ["many"]}]},
                {"where": [{"metric": "oi", "op": "above", "v": ["1"]}] * 7}):
        with pytest.raises(ValueError):
            columns.clean_scope(bad)


def test_the_scope_and_the_themes_are_kept_apart_neither_erases_the_other(tmp_path):
    columns.save(tmp_path, {"view": "overview", "custom": {"overview": {"columns": [columns.DEFAULT[0]]}}}, at_ms=5)
    columns.save_scope(tmp_path, CRYPTO_BIG, at_ms=6)
    got = columns.load(tmp_path)
    assert got["scope"]["types"] == ["Crypto"] and len(columns.view_columns(got)) == 1
    #: saving the themes keeps the scope; saving the scope keeps the themes
    columns.save(tmp_path, {"view": "overview", "custom": {"overview": {"columns": list(columns.DEFAULT)}},
                            "views_v": got["views_v"]}, at_ms=7)
    assert columns.load(tmp_path)["scope"]["types"] == ["Crypto"]
    columns.save_scope(tmp_path, {"tf": "4h", "types": [], "where": [], "v": columns.load(tmp_path)["scope_v"]}, at_ms=8)
    assert len(columns.view_columns(columns.load(tmp_path))) == 4


def test_an_older_version_is_refused_never_written(tmp_path):
    """The other device left open (independent review of v1): its save names the version it changed — an older one is
    refused and the setting written since stays."""
    columns.save_scope(tmp_path, CRYPTO_BIG, at_ms=10)
    seen = columns.load(tmp_path)["scope_v"]
    columns.save_scope(tmp_path, {"tf": "4h", "types": [], "where": [], "v": seen}, at_ms=11)      # the desktop
    with pytest.raises(columns.Stale):
        columns.save_scope(tmp_path, {"tf": "1h", "types": ["Stocks"], "where": [], "v": seen}, at_ms=12)   # the phone
    assert columns.load(tmp_path)["scope"]["tf"] == "4h"
    #: the themes the same way: kept at 13, a page that saw nothing — or an older version — is refused
    one = {"view": "overview", "custom": {"overview": {"columns": [columns.DEFAULT[0]]}}}
    columns.save(tmp_path, one, at_ms=13)
    for old in (None, 1):
        with pytest.raises(columns.Stale):
            columns.save(tmp_path, {"view": "overview", "custom": {"overview": {"columns": list(columns.DEFAULT)}},
                                    "views_v": old}, at_ms=14)
    assert len(columns.view_columns(columns.load(tmp_path))) == 1


def test_an_unreadable_setting_is_never_overwritten_silently(tmp_path):
    (mine(tmp_path) / "profile.json").write_text(json.dumps({"markets": {"columns": "?"}, "risk": {"pct": "1"}}))
    assert columns.load(tmp_path)["columns"] == columns.default()["columns"]
    columns.save(tmp_path, {"columns": [columns.DEFAULT[0]], "phone": 0}, at_ms=9)
    doc = json.loads((mine(tmp_path) / "profile.json").read_text())
    assert doc["markets_unreadable"] == {"columns": "?"} and doc["risk"] == {"pct": "1"}


def test_the_desk_keeps_the_scope_and_refuses_an_older_one(tmp_path):
    from openinterests.app.web_decide import Desk
    desk = Desk.__new__(Desk)
    desk.service = type("S", (), {"_momentum": tmp_path})()
    desk.clock = lambda: 7
    code, out = desk.set_scope(dict(CRYPTO_BIG))
    assert code == 200 and out["scope"]["types"] == ["Crypto"]
    v = out["scope_v"]
    desk.clock = lambda: 8
    assert desk.set_scope({"tf": "4h", "types": [], "where": [], "v": v})[0] == 200
    code, out = desk.set_scope({"tf": "1h", "types": [], "where": [], "v": v})
    assert code == 409 and out["ok"] is False and out["scope"]["tf"] == "4h"
    assert desk.set_scope({"tf": "12h"})[0] == 400


# -- in a real browser: the page ranks within the scope as the server does; an older version never wins -------------

from tests.test_markets_columns_browser import Scene, _board, _open, _same_as_the_server, _settled, browser  # noqa: E402,F401

WIDE = {"tf": "24h", "types": ["Crypto"],
        "where": [{"metric": "oi", "op": "at_least", "v": ["50M"]},
                  {"metric": "volume_change", "op": "at_least", "v": ["10"], "win": "24h"}]}


def test_the_script_ranks_within_the_scope_exactly_as_the_server(tmp_path, browser):
    scene = Scene(tmp_path)
    scene.keep_scope(WIDE)
    scene.render()
    p = _open(browser, scene.serve())
    p.evaluate("oiColumns.draw()")
    #: BTC (+20 %) and WIF (+82.5 %) hold; SUI (0 %) fails; JUP and the gold are out
    assert set(re.findall(r'data-coin="([^"]+)"', _board(p))) == {"BTC", "WIF"}
    _same_as_the_server(p, scene)


def test_another_device_s_save_wins_the_old_page_is_refused_and_shows_it(tmp_path, browser):
    scene = Scene(tmp_path)                                   # « My columns » kept: the former default set
    p = _open(browser, scene.serve())
    #: THE OTHER DEVICE: Funding rate % highest first, saved since this page loaded — the theme, as a page sends it
    kept = columns.load(scene.root)
    cols = columns.view_columns(kept)
    cols[3]["order"] = "highest"
    other = {"view": "overview", "custom": {"overview": {"columns": cols}}, "views_v": kept["views_v"]}
    scene.desk.clock = lambda: 2
    assert scene.desk.set_columns(other)[0] == 200
    #: THIS PAGE, STILL ON THE OLD VERSION: its tap is refused; it shows what is kept, the other device's order
    p.click('[data-col="0"] [data-act="order"]')
    p.wait_for_selector('[data-col="3"] [aria-label="Highest first"]')
    _settled(p)
    kept = columns.view_columns(columns.load(scene.root))
    assert kept[3]["order"] == "highest" and kept[0]["order"] == "highest"
    _same_as_the_server(p, scene)


def test_a_render_older_than_the_page_s_setting_never_replaces_it(tmp_path, browser):
    scene = Scene(tmp_path)                                   # « My columns » kept: the former default set
    p = _open(browser, scene.serve())
    old = p.evaluate("JSON.parse(document.getElementById('oidata').textContent)")
    p.click('[data-col="3"] [data-act="order"]')
    p.wait_for_selector('[data-col="3"] [aria-label="Highest first"]')
    _settled(p)
    #: the minute's refresh brings a page rendered before the tap: the tap stays
    p.evaluate("d => oiColumns.refresh(d)", old)
    assert p.evaluate("oiColumns.config().columns[3].order") == "highest"


# -- the guarantee against its counter-cases (verification-contradictoire) ------------------------------------------

def test_two_saves_at_once_on_the_same_version_one_wins_never_both(tmp_path, monkeypatch):
    """The desk serves requests in threads: two saves read the same version at once — without a lock both pass the
    check and the second erases the first. With it, exactly one is kept, the other refused."""
    import threading
    import time as _time
    from openinterests.account import profile
    columns.save_scope(tmp_path, CRYPTO_BIG, at_ms=1)
    v = columns.load(tmp_path)["scope_v"]
    slow = profile._atomic

    def slow_atomic(path, doc):
        _time.sleep(0.2)                              # the write takes time: the other request reads meanwhile
        slow(path, doc)
    monkeypatch.setattr(profile, "_atomic", slow_atomic)
    out = {}

    def save(name, tf, at):
        try:
            columns.save_scope(tmp_path, {"tf": tf, "types": [], "where": [], "v": v}, at_ms=at)
            out[name] = "kept"
        except columns.Stale:
            out[name] = "refused"
    ts = [threading.Thread(target=save, args=("a", "4h", 2)), threading.Thread(target=save, args=("b", "1h", 3))]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    assert sorted(out.values()) == ["kept", "refused"]
    winner = "4h" if out["a"] == "kept" else "1h"
    assert columns.load(tmp_path)["scope"]["tf"] == winner


def test_two_saves_in_the_same_millisecond_get_two_versions(tmp_path):
    columns.save_scope(tmp_path, CRYPTO_BIG, at_ms=5)
    seen = columns.load(tmp_path)["scope_v"]
    columns.save_scope(tmp_path, {"tf": "4h", "types": [], "where": [], "v": seen}, at_ms=5)    # the same ms
    assert columns.load(tmp_path)["scope_v"] > seen
    with pytest.raises(columns.Stale):
        columns.save_scope(tmp_path, {"tf": "1h", "types": [], "where": [], "v": seen}, at_ms=5)
