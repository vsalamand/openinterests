"""TWO ADJUSTMENTS VALIDATED BY VINCENT ON 2026-11-14.

1. Signed variations: « les variations signées partout (« −3.2% », « +3.2% »), plutôt que les flèches » — every price
   or percentage change reads with its sign (a real minus « − », a « + »), never an arrow; zero without a sign; its
   colour kept. Arrows that are not a variation (« Go to order ↑ », the keys ↑ ↓ of the search, a condition's direction
   « Price ↓ · OI ↑ ») stay.
2. One Follow setting: « un seul réglage Follow, qui inclut les récapitulatifs selon les préférences globales. Unfollow
   retire du Playbook et coupe les notifications, sans effet sur les idées dans Markets, les ordres ou les positions. »
   The Notifications page has no per-strategy « In recaps » switch any more; a stored « left out of the recaps » list
   (`notifications.excluded` in `profile.json`) is no longer read, and never erased."""
from __future__ import annotations

import json
import re
from decimal import Decimal as D
from pathlib import Path

import pytest

from openinterests.ideas import trade_ideas as ideas
from openinterests.ideas import recaps
from openinterests.app import asset_page
from openinterests.app import columns, idea_card
from openinterests.ideas.strategies import editor, store
from openinterests.ideas.strategies import library
from openinterests.app import playbook
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam
from tests.account_scene import mine

#: A VARIATION WRITTEN WITH AN ARROW: an arrow before a figure (« ↓ 3.2% », « ↑ 0.04% »)
ARROWED = re.compile(r"[↑↓]\s*[+−-]?\d")


# -- 1. signed variations --------------------------------------------------------------------------------------------

@pytest.mark.parametrize("metric", ["price_change", "oi_change", "volume_change"])
@pytest.mark.parametrize("x, want", [("-3.2", "−3.2%"), ("3.2", "+3.2%"), ("0", "0.0%"), ("0.04", "+0.04%"),
                                     ("-0.03", "−0.03%"), ("0.004", "0.00%"), ("-3.25", "−3.2%")])
def test_a_change_is_written_signed_never_with_an_arrow(metric, x, want):
    assert columns.value_text(metric, D(x)) == want


@pytest.mark.parametrize("x, want, tone", [("-3.2", "−3.2%", " neg"), ("3.2", "+3.2%", ""), ("0", "0.0%", " zero")])
def test_the_asset_header_s_24h_change_is_signed_its_colour_kept(x, want, tone):
    f = {"type": "Crypto", "mark": D(1), "price_change": {"24h": D(x)}, "volume": D(1), "oi": D(1), "funding": None}
    head = asset_page.head("AVAX", f)
    assert re.search(r'<span class="chg( neg| zero)?">([^<]+)</span>', head).groups() == (tone or None, want)
    assert not ARROWED.search(head)


def test_the_home_the_asset_header_and_market_data_say_the_change_of_the_price_shown():
    """One figure for one price (defect served on 2026-12-21): 101.05 against the previous day's 100, whatever the hourly
    pass says."""
    from openinterests.app import home_page, market_data
    cap = {"t_ms": 1_797_891_420_000, "ctx": {"xyz:INTC": ["1000000", "101.05", "101.05", "0.00001", "50000000"]},
           "prev_day": {"xyz:INTC": "100"}, "categories": {}}
    f = columns.facts(cap, {}, {"t_ms": cap["t_ms"], "markets": {"xyz:INTC": {"price_change": {"24h": "-0.12"}}}})["xyz:INTC"]
    want = columns.value_text("price_change", D("1.05"))
    assert want in asset_page.head("xyz:INTC", f)
    assert home_page._figure(f, "price_change", "24h")[0] == market_data._text(f, "price_change", "24h") == want


def test_markets_writes_its_changes_signed_on_the_board_and_in_its_script_s_texts():
    from tests import markets_table as tb
    from tests.test_markets_columns import BASES, CAP, FACTS
    page = columns.board(CAP, bases=BASES, extra=FACTS, config=tb.alone(columns.DEFAULT[1]))
    assert "+82.5%" in tb.words(tb.row(page, "WIF")) and not ARROWED.search(page)
    full = columns.board(CAP, bases=BASES, extra=FACTS)
    doc = json.loads(re.search(r'<script id="oidata" type="application/json">(.*?)</script>', full).group(1))
    assert doc["facts"]["WIF"]["t"]["volume_change|24h"] == "+82.5%"
    assert not any(ARROWED.search(t) for f in doc["facts"].values() for t in (f.get("t") or {}).values())


def test_an_idea_card_s_values_and_a_combined_column_s_second_measure_are_signed():
    from tests.test_ideas_asset import ROW, _idea
    html = idea_card.block("xyz:GOLD", [_idea()], ROW, mark="3955.0", chosen=None, use=True)
    assert re.search(r"Price %<small>24h · &lt; 0</small></span><b>−1.2%<small>now −0.8%</small>", html)
    assert re.search(r"Open interest %<small>24h · &gt; 0</small></span><b>\+3.4%<small>now \+2.0%</small>", html)
    assert not ARROWED.search(html)
    assert f'{columns.METRICS["oi_change"]["short"]} {columns.value_text("oi_change", D("38.7"))}'.endswith("+38.7%")


def test_library_followed_and_a_telegram_recap_say_no_arrowed_variation(tmp_path):
    """The Playbook is Library's « Followed » (Strategies › Ideas mandate §4): Library — every row, followed or not —,
    a strategy's page and a recap, none with an arrowed variation."""
    ideas.install(tmp_path, now_iso="2026-11-14T09:00:00.000Z")
    store.unfollow(tmp_path, "volume-spike-breakout", now="2026-11-14T09:00:00.000Z")
    page = library.page(tmp_path)
    assert re.findall(r'data-sid="([^"]+)" data-followed="1"', page) == ["short-build-up-breakdown", "spot-bid-breakout"]
    for html in (page, playbook.fiche(tmp_path, "short-build-up-breakdown")):
        assert not ARROWED.search(html)
    text = ideas.message([{"id": "i", "coin": "BTC", "direction": "short", "name": "Short build-up · Breakdown"}],
                         header="New ideas · 4H close 13:00", url="https://oi.example")
    assert not ARROWED.search(text)


def test_no_source_writes_a_change_with_an_arrow_prefix():
    """The formatter that wrote « ↑ 0.04% » was a string « "↑ " »: none is left in the product's code."""
    src = Path(__file__).resolve().parents[1] / "src" / "openinterests"
    found = [f"{p.relative_to(src)}:{n}" for p in sorted(src.rglob("*.py"))
             for n, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1)
             if re.search(r"""["'][↑↓] ?["']""", line)]
    assert found == []


# -- 2. one Follow setting -------------------------------------------------------------------------------------------

C = 1_762_948_800_000                                   # a 4h close, 12:00 UTC (13:00 Paris)
NOW = "2026-11-14T09:00:00.000Z"


@pytest.fixture
def root(tmp_path):
    ideas.install(tmp_path, now_iso=NOW)
    book = {"ideas": {}, "judged": {}, "how": {}}
    for coin, sid, side, name in (("AVAX", "spot-bid-breakout", "long", "Spot bid · Breakout"),
                                  ("BTC", "short-build-up-breakdown", "short", "Short build-up · Breakdown")):
        i = {"id": f"{sid}-{coin}-{C}", "coin": coin, "strategy": sid, "unit": "4h", "close_ms": C,
             "judged_at_ms": C + 60_000, "valid_until_ms": C + 6 * 4 * 3_600_000, "direction": side, "name": name}
        book["ideas"][i["id"]] = i
    ideas.save(tmp_path, book, now_ms=C + 60_000)
    return tmp_path


def _sent(root, now_ms=C + 600_000):
    out = []
    ideas.notify(root, now_ms=now_ms, send=out.append, url=None)
    return out


def test_the_notifications_page_has_no_per_strategy_in_recaps_switch(root):
    from openinterests.app import notifications_page
    page = next(iter(notifications_page.render(root).values()))
    assert "In recaps" not in page and 'role="switch"' not in page and "data-strategies" not in page
    assert "excluded" not in page
    assert "Opportunity recaps" in page and "After each close · every day · Paris" in page


def test_a_followed_strategy_is_in_the_recaps_by_the_global_preference_its_stored_switch_no_longer_read(root):
    """MIGRATION: a strategy followed but once switched out of the recaps (`excluded`) now follows the global
    preference — the stored list is not read, and stays in `profile.json` as written."""
    stored = {"mode": "close", "times": [], "days": list(recaps.DAYS), "excluded": ["short-build-up-breakdown"],
              "set_at_ms": 7}
    (mine(root) / "profile.json").write_text(json.dumps({"notifications": stored}))
    assert "short-build-up-breakdown" in store.following(root)
    [text] = _sent(root)
    assert text.splitlines()[0] == "<b>New ideas · 4H close 13:00</b>" and "BTC" in text and "AVAX" in text
    assert json.loads((mine(root) / "profile.json").read_text())["notifications"] == stored


def test_at_chosen_times_the_followed_strategies_ride_on_the_global_slot(root, monkeypatch):
    recaps.write(root, {"mode": "times", "times": ["08:00"], "excluded": ["spot-bid-breakout"]}, at_ms=C - 10)
    monkeypatch.setattr(recaps, "due", lambda prefs, **k: None)
    assert _sent(root) == []                                                # no slot due: nothing
    monkeypatch.setattr(recaps, "due", lambda prefs, **k: {"hm": "08:00", "key": "k", "at_ms": C, "earlier": []})
    [text] = _sent(root)
    assert text.splitlines()[0] == "<b>New ideas · Recap 08:00</b>" and "AVAX" in text and "BTC" in text


def test_saving_the_page_never_erases_a_stored_list_and_never_writes_one(root):
    (mine(root) / "profile.json").write_text(json.dumps({"notifications": {"mode": "close", "excluded": ["fade"]}}))
    doc = recaps.write(root, {"mode": "times", "times": ["08:00"], "excluded": ["other"]}, at_ms=5)
    assert "excluded" not in doc and "excluded" not in recaps.read(root)
    assert json.loads((mine(root) / "profile.json").read_text())["notifications"]["excluded"] == ["fade"]
    fresh = root / "fresh"
    fresh.mkdir()
    recaps.write(fresh, {"mode": "close", "excluded": ["other"]}, at_ms=5)
    assert "excluded" not in json.loads((mine(fresh) / "profile.json").read_text())["notifications"]


def test_unfollow_out_of_library_followed_no_notification_its_ideas_in_markets_orders_and_positions_untouched(root):
    """« Unfollow retire du Playbook et coupe les notifications, sans effet sur les idées dans Markets, les ordres ou les
    positions » — the Playbook being Library's « Followed » now (Strategies › Ideas mandate §4)."""
    for rel, text in (("testnet/journal.jsonl", '{"order": 1}\n'), ("testnet/state.json", '{"open": true}'),
                      ("recommendations/manual/1.json", json.dumps({"instrument": "BTC", "status": "open"}))):
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_text(text)
    outside = lambda: {str(p.relative_to(root)): p.read_bytes() for p in sorted(root.rglob("*"))  # noqa: E731
                       if p.is_file() and p.relative_to(root).parts[0] != store.ROOT_NAME
                       and not p.is_relative_to(mine(root) / store.ROOT_NAME)}
    before = outside()
    assert editor.Editor(root).unfollow("short-build-up-breakdown")["followed"] is False
    assert outside() == before                                              # no order, no position, no idea touched
    page = library.page(root)
    assert re.search(r'data-sid="short-build-up-breakdown" data-followed="0"', page)    # out of « Followed »
    assert re.findall(r'data-sid="([^"]+)" data-followed="1"', page) == ["spot-bid-breakout", "volume-spike-breakout"]
    assert "Followed <em data-lfn>2</em>" in page                           # still in Library, not followed
    [text] = _sent(root)
    assert "AVAX" in text and "BTC" not in text                             # its notifications cut
    on = {s["id"] for s in ideas.summaries(root)}                           # Markets' strategies (`trade_ideas`)
    live = {i["id"] for i in ideas.live(ideas.load(root), strategies=on)}
    assert f"short-build-up-breakdown-BTC-{C}" in live                      # its ideas still in Markets


# -- 2b. Unfollow cuts the recommendation recaps too (Codex adversarial review of 98f31fd7, [high]) -----------------

def _scene(tmp_path):
    """SOL of « ttttt », ETH of « fade » (Divergence fade); Watching changes of both at the 14:00 close."""
    from tests.test_recaps import CLOSE, _armed
    from tests.test_recommendations_telegram import SOL, Scene, a_short
    s = Scene(tmp_path, SOL, a_short("ETH", "2521.4", "2551.2", "2461.8", "0.1678", "5.00"), scan=False)
    _armed(s.root, CLOSE, "TIA", "ttttt")
    _armed(s.root, CLOSE, "AAVE", "fade")
    return s


def _follow_only(root, *ids):
    """The user's choice, as Follow and Unfollow write it (`strategies/following.json`)."""
    store._following_write(root, set(ids), NOW)


def _data(root):
    return {p.name: p.read_bytes() for p in sorted((root / "recommendations").glob("*.json"))}


@pytest.mark.parametrize("mode", ["close", "times"])
def test_an_unfollowed_strategy_s_recommendations_and_watching_are_never_notified_its_data_kept(tmp_path, mode):
    from tests.test_recaps import at, pass_done, run_at, sent
    s = _scene(tmp_path)
    _follow_only(s.root, "ttttt")                                           # « fade » unfollowed
    if mode == "times":
        recaps.write(s.root, {"mode": "times", "times": ["17:30"]}, at_ms=at("12:00") * 1000)
        pass_done(s, at("17:00") * 1000)
        run_at(s, "17:30")
    else:
        s.run()
    before = _data(s.root)
    [text] = sent(s)
    assert "SOL" in text and "TIA" in text                                  # the followed one still notified
    assert "ETH" not in text and "AAVE" not in text and "Divergence fade" not in text
    s.run()
    assert len(sent(s)) == 1 and _data(s.root) == before                    # its recommendations kept, unsent


def test_an_unfollowed_strategy_s_watching_alone_says_nothing_at_its_close(tmp_path):
    from tests.test_recommendations_telegram import Scene
    from tests.test_recaps import _armed, sent
    from tests.test_watching_alone_at_close import LAST
    s = Scene(tmp_path, scan=False)
    _armed(s.root, LAST, "AAVE", "fade")
    _follow_only(s.root, "ttttt")
    s.run()
    assert sent(s) == []
    _armed(s.root, LAST, "TIA", "ttttt")
    s.run()
    [text] = sent(s)
    assert "TIA · ttttt · armed" in text and "AAVE" not in text


def test_followed_again_its_recommendation_is_notified(tmp_path):
    from tests.test_recaps import sent
    s = _scene(tmp_path)
    _follow_only(s.root, "ttttt", "fade")
    s.run()
    [text] = sent(s)
    assert "SOL" in text and "ETH" in text and "AAVE" in text


def test_before_any_follow_is_written_every_strategy_s_recommendations_go_as_before(tmp_path):
    """Nothing changes unasked (`store.following`'s own rule): no Follow ever written, the lists as they were sent."""
    from tests.test_recaps import sent
    s = _scene(tmp_path)
    assert not (s.root / store.ROOT_NAME / store.FOLLOWING).exists()
    s.run()
    [text] = sent(s)
    assert "SOL" in text and "ETH" in text and "AAVE" in text


# -- 2c. Every notification path (Vincent, 2026-11-14: « Termine aussi la correction Unfollow sur tous les chemins de
# notification concernés, sans effet sur les idées dans Markets, les ordres ou les positions. ») ------------------

def test_a_builder_scan_the_user_just_asked_is_answered_even_unfollowed(tmp_path):
    """« Scan now » is the user's own act on that strategy: its list is the answer, never a recap — kept."""
    from tests.test_recaps import sent
    from tests.test_recommendations_telegram import SOL, Scene
    s = Scene(tmp_path, SOL)                                                # a scan of « ttttt »
    _follow_only(s.root, "fade")
    s.run()
    [text] = sent(s)
    assert text.startswith("<b>Scan") and "SOL" in text


def _traded(tmp_path, *, unfollowed: bool):
    """A recommendation of « fade » approved and confirmed, then — or not — « fade » unfollowed, then its order filled
    and protected: what the trader says, and what it holds on the book."""
    from tests.test_recommendations_trader import RecTN
    s = RecTN(tmp_path)
    s.confirm()
    if unfollowed:
        _follow_only(s.tn.sc.root, "ttttt")
    for dt in (2, 11, 11):
        s.tn.cycle(dt=dt)
    return s.tn.sent, s.tn.held(), sorted((o["side"], str(o["trigger"])) for o in s.tn.stops().values())


def test_an_unfollowed_strategy_s_open_trade_keeps_its_fill_and_protection_alerts(tmp_path, sdk_types):
    """Order, fill, protection and position messages are the trade's, never a strategy's notification: Unfollow
    changes none of them, nor the position or its protection."""
    kept = _traded(tmp_path / "followed", unfollowed=False)
    got = _traded(tmp_path / "unfollowed", unfollowed=True)
    assert got[0] and got == kept
    assert got[1] != 0 and got[2]                                           # its position held, its stop on the book
