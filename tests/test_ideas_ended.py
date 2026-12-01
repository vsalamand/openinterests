"""STRATEGIES › IDEAS, LOT E (`docs/machine/STRATEGIES-IDEAS-MANDATE.md` rev. 1, §3.5, §5.2, §8): the ideas ended within
24 hours in a folded section « Ended · 24h » under the two columns — each its side, its strategy, its end's reason and
hour, opening the asset on that idea —, and the asset's « Ended » card for an idea that ended, the page left open too.
An end is a signal's end, never a trade's result: no P&L, no R, no colour of a gain or a loss; `late` never shown."""
from __future__ import annotations

import re

import pytest

from openinterests.ideas import trade_ideas as ideas
from openinterests.orders import manual
from openinterests.app import idea_card
from openinterests.app import ui
from openinterests.app import pages as mpages
from openinterests.ideas.strategies import ideas_page
from tests.test_asset_idea_list import _desk_scene, _opened, _page, _text
from tests.test_strategies_ideas_page import CLOSE, H, NOW, an_idea, scene, text
from tests.test_asset_page import browser  # noqa: F401 — the fixture
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam

REASONS = {"stop": "Stop touched", "target": "Target touched", "validity": "Expired", "strategy_off": "Strategy off"}
#: what would say a result: its words, or a colour of a gain or a loss
RESULT = re.compile(r"P&amp;L|P&L|\bR\b|\d+R\b|\bwon\b|\blost\b|profit|loss|class=\"[^\"]*\b(pos|neg|up|dn)\b")


def _ended(coin, reason, ago_h, **k):
    return dict(an_idea(coin, **k), end={"reason": reason, "at_ms": NOW // H * H - ago_h * H})


def _book():
    return [an_idea("BNB", level="622.21"), _ended("ARB", "stop", 2), _ended("kPEPE", "target", 5),
            _ended("SOL", "validity", 9), _ended("BTC", "strategy_off", 20),
            _ended("AVAX", "late", 1), _ended("XRP", "stop", 1), _ended("BTC", "stop", 25, close=CLOSE - 8 * H)]


def _section(html):
    return re.search(r'<details class="iend"[^>]*>.*?</details>', html, re.S).group(0)


def test_ended_reads_the_ends_shown_since_the_window_never_late_newest_first():
    book = {"ideas": {i["id"]: i for i in _book()}}
    got = ideas.ended(book, since_ms=NOW - 24 * H)
    assert [(i["coin"], i["end"]["reason"]) for i in got] == [
        ("XRP", "stop"), ("ARB", "stop"), ("kPEPE", "target"), ("SOL", "validity"), ("BTC", "strategy_off")]


def test_the_section_is_folded_under_the_columns_one_row_per_end_in_its_words_and_hour(tmp_path):
    html = ideas_page.page(scene(tmp_path, _book()), now_ms=NOW)
    sec = _section(html)
    assert html.index('class="icols"') < html.index('class="iend"') and "<details class=\"iend\" open" not in html
    assert re.search(r"<summary><b>Ended · 24h</b> <span data-n>4</span>", sec)
    rows = re.findall(r'<a class="erow" href="([^"]+)".*?</a>', sec, re.S)
    said = [text(r) for r in re.findall(r'<a class="erow".*?</a>', sec, re.S)]
    #: XRP — a market Testnet does not trade — never listed, ended or not; `late` never; older than 24h never
    assert [s.split()[0] for s in said] == ["ARB", "kPEPE", "SOL", "BTC"]
    assert [next(w for w in REASONS.values() if w in s) for s in said] == list(REASONS.values())
    assert all("Short" in s and "Short build-up · Breakdown" in s for s in said)
    arb = _ended("ARB", "stop", 2)
    assert rows[0] == f"/asset/arb/?idea={arb['id']}&amp;from=ideas"
    assert ui.at(arb["end"]["at_ms"], "dhm") in sec


def test_an_ended_row_says_its_result_in_r_as_its_card(tmp_path):
    """The row and the card say the same result (Vincent, 2026-11-15): a stop or a Target, in R; else none."""
    sec = _section(ideas_page.page(scene(tmp_path, _book()), now_ms=NOW))
    rows = {text(r).split()[0]: r for r in re.findall(r'<a class="erow".*?</a>', sec, re.S)}
    assert "Stop touched · −1.0R" in text(rows["ARB"]) and "Target touched · +2.0R" in text(rows["kPEPE"])
    assert not RESULT.search(rows["SOL"]) and not RESULT.search(rows["BTC"])


def test_no_live_idea_the_ended_section_in_place_of_browse_library(tmp_path):
    html = ideas_page.page(scene(tmp_path, [_ended("ARB", "stop", 2)]), now_ms=NOW)
    #: « BROWSE LIBRARY » WRITTEN HIDDEN, SHOWN WITHOUT ROWS (plan A3, lot 2: an account's taken ideas leave in the page)
    assert "No ideas" in html and 'class="iend"' in html and '<div class="ibrowse" hidden>' in html
    html = ideas_page.page(scene(tmp_path / "none", []), now_ms=NOW)
    assert 'class="iend"' not in html and '<div class="ibrowse"><a class="btn" href="watchlist/library/">' in html


@pytest.mark.parametrize("reason", list(REASONS))
def test_the_asset_s_ended_card_its_reason_and_hour_its_plan_to_read_no_button(reason):
    """Vincent, 2026-11-15, BNB: « quel intérêt d'afficher un bloc Idea Ended si on ne peut pas voir le contenu du
    trade ? » — its plan and its why, to read: no price, no RR, no time left, no plan to use, still no result."""
    idea = dict(an_idea("BTC", level="98000"), end={"reason": reason, "at_ms": NOW - 3 * H})
    html = _page(idea=idea["id"], asked=mpages.ENDED, ended=idea)
    card = re.search(r'<div class="idea ended".*?</details></div></div>', html, re.S).group(0)
    said = _text(card)
    assert f"Ended {REASONS[reason]} · " in said and ui.at(NOW // H * H - 3 * H, "dhm") in card
    p = idea["plan"]
    assert said.index("Ended") < said.index(f"{idea_card.BOUND[idea['direction'] == 'long']} {_text(ui.price_text(p['entry']))}") \
        < said.index(f"Stop {_text(ui.price_text(p['stop']))}") < said.index(f"Target {_text(ui.price_text(p['target']))}") \
        < said.index("Why")
    assert '<details class="iwhy">' in card and "Trigger" in card and "now" not in said      # its values at the trigger
    assert not any(w in said for w in ("RR", "price", "Time left", "Funding", "valid until"))
    #: ITS RESULT IN R (Vincent, 2026-11-15: « ce serait bien de voir le résultat du trade »): taken at its Entry when the
    #: idea was given — the Target's R, or −1R at the stop; an expiry or a strategy off, none
    want = {"stop": "−1.0R", "target": "+2.0R"}.get(reason)
    assert (f"Result {want}" in said) if want else ("Result" not in said and not RESULT.search(card))
    if want:
        assert ('class="neg"' if reason == "stop" else 'class="pos"') in card and 'class="oii"' in card
    assert "Copy trade" not in html and "<button" not in card.replace('<button type="button" class="oii"', "")
    assert _opened(html) == [] and "Idea not found" not in html


def test_a_strategy_switched_off_before_its_book_says_so_the_hour_the_register_knows(tmp_path):
    """« Strategy off » not yet written by a pass: its hour is the register's — the moment the strategy left service —,
    in the section and on the card alike; never a guessed one. Unknown, « Strategy off » alone."""
    from datetime import datetime, timezone
    from openinterests.ideas.strategies import store
    root = scene(tmp_path, [an_idea("ARB", level="0.14189")])
    off = NOW - 2 * H + 25 * 60_000
    store.unobserve(root, "short-build-up-breakdown", now=datetime.fromtimestamp(off / 1000, timezone.utc).isoformat())
    sec = _section(ideas_page.page(root, now_ms=NOW))
    hour = ui.at(off // H * H, "dhm")
    assert "ARB" in text(sec) and "Strategy off" in text(sec) and hour in sec
    fate, idea = mpages.requested(root, an_idea("ARB")["id"], "ARB")
    assert fate == mpages.ENDED and idea["end"] == {"reason": "strategy_off", "at_ms": off}
    assert hour in idea_card.ended_card(idea)
    assert "Ended Strategy off Min sell" in _text(idea_card.ended_card(dict(idea, end=None)))


def test_an_idea_that_ends_with_the_page_open_its_card_ends_the_preparation_kept(tmp_path, sdk_types):
    s, short = _desk_scene(tmp_path)
    assert s.desk.prepare("AVAX", {"direction": "long", "kind": "limit", "entry": "10.2"})["ok"]
    v = s.desk.asset_view("AVAX", idea="avax-short", ideas=True)
    book = ideas.load(s.root)
    book["ideas"]["avax-short"]["end"] = {"reason": "validity", "at_ms": short["valid_until_ms"]}
    ideas.save(s.root, book, now_ms=s.now_ms())
    w = s.desk.asset_view("AVAX", idea="avax-short", ideas=True)
    assert w["ideas"]["sig"] != v["ideas"]["sig"] and "Ended Expired" in _text(w["ideas"]["html"])
    assert _opened(w["ideas"]["html"]) == [] and "Copy trade" not in w["ideas"]["html"]
    assert "Level" not in [x["title"] for x in w["chart"].get("held") or ()]
    assert manual.draft(s.root, "AVAX")["entry"] == "10.2"                 # the manual preparation untouched
    assert "Ended Expired" in _text(s.desk.asset_page("avax", "ideas", None, "avax-short"))


# -- in a real browser, 400 and 1 280 px ----------------------------------------------------------------------------
def _fits(p, sel):
    """Every element `sel` inside the page's width, its text never cut."""
    return p.evaluate(f"""[].every.call(document.querySelectorAll('{sel}'),function(e){{
        return e.scrollWidth<=e.clientWidth+1&&e.getBoundingClientRect().right<=innerWidth+1;}})
        &&document.scrollingElement.scrollWidth<=innerWidth""")


@pytest.mark.render
@pytest.mark.journey
@pytest.mark.parametrize("width", [1280, 400])
def test_ideas_ended_section_folded_then_a_row_opens_the_asset_s_ended_card(tmp_path, sdk_types, browser, width):
    from tests.test_asset_idea_list_browser import _shot
    from tests.test_strategies_ideas_browser import Site, _book as live
    site = Site(tmp_path, unfollow=("spot-bid-breakout",))
    t = site.t // H * H
    avax = dict(an_idea("AVAX", level="10.46", close=site.close - 4 * H), end={"reason": "stop", "at_ms": t - H})
    btc = dict(an_idea("BTC", strategy="spot-bid-breakout", name="Spot bid · Breakout", direction="long",
                       close=site.close - 8 * H), end={"reason": "validity", "at_ms": t - 3 * H})
    site.write([i for i in live(site.close) if i["coin"] != "AVAX"] + [avax, btc])
    site.render()
    try:
        p = site.open(browser, width=width)
        p.evaluate("localStorage.clear()")
        p.reload()
        assert p.is_visible(".iend summary") and not p.is_visible(".erow")          # folded
        #: a strategy not followed: its end neither (Vincent, 2026-11-15)
        assert p.inner_text(".iend summary").split() == ["Ended", "·", "24h", "1"]
        p.click(".iend summary")
        assert p.is_visible(".erow") and _fits(p, ".erow > *") and not p.is_visible(f'.erow[data-idea="{btc["id"]}"]')
        _shot(p, f"e-ended-{width}.png")
        p.click(f'.erow[data-idea="{avax["id"]}"]')
        p.wait_for_url(re.compile(r"/asset/avax/\?idea=.*&from=ideas$"))
        card = p.inner_text(".idea.ended")
        assert "Stop touched" in card and "Copy trade" not in p.inner_text(".dside")
        assert p.query_selector('.idea [aria-expanded="true"]') is None and _fits(p, ".idea.ended .cr")
        _shot(p, f"e-ended-card-{width}.png")
    finally:
        site.close_()


@pytest.mark.render
@pytest.mark.journey
def test_an_idea_that_expires_with_the_page_open_its_card_ends_the_manual_preparation_kept(tmp_path, sdk_types,
                                                                                            browser):
    """§8, the essential: the page left open on a live idea, a manual preparation under way; the idea expires — its
    card says « Ended » at the page's minute, no plan offered, the preparation as it was left."""
    from tests.test_asset_idea_list_browser import Served, _shot, _tab
    s, short = _desk_scene(tmp_path)
    srv = Served(s, tmp_path)
    p = _tab(srv, browser, "/asset/avax/?idea=avax-short&from=ideas", clock=True)
    assert p.is_visible('[data-use="avax-short"]')
    p.click('[data-set="kind"][data-v="limit"]')
    p.click('[data-menu="entry"]')
    p.fill(".pin", "10.2")
    p.click(".pgo")
    p.wait_for_selector('[data-menu="entry"].eb')
    book = ideas.load(s.root)
    book["ideas"]["avax-short"]["end"] = {"reason": "validity", "at_ms": short["valid_until_ms"]}
    ideas.save(s.root, book, now_ms=s.now_ms())
    p.clock.run_for(61_000)
    p.wait_for_selector(".idea.ended", timeout=10000)
    assert "Expired" in p.inner_text(".idea.ended") and p.query_selector("[data-use]") is None
    assert p.query_selector('[data-menu="entry"].eb') and manual.draft(s.root, "AVAX")["entry"] == "10.2"
    _shot(p, "e-expired-page-open-1280.png")
    srv.server.shutdown()
