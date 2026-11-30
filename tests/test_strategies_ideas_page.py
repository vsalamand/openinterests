"""STRATEGIES › IDEAS, LOT A (`docs/machine/STRATEGIES-IDEAS-MANDATE.md` rev. 1, §2, §3, §7, §8): `/watchlist/` shows
Ideas, `/watchlist/library/` the library; two columns Long and Short, their rows, their order, their foot and their
states, as the server writes them — the filters and the phone's tabs are the page's script's (`test_strategies_ideas_
browser.py`). Scenes: the real day of 2026-11-14 (one productive strategy, one side), every idea on markets Testnet does
not trade, no idea at all, two ideas on one market in opposite sides."""
from __future__ import annotations

import json
import re
from decimal import Decimal as D
from html import unescape

import pytest

from openinterests.ideas import trade_ideas as ideas
from openinterests.market import capture
from openinterests.app import idea_card
from openinterests.app import ui
from openinterests.ideas.strategies import ideas_page
from openinterests.ideas.strategies import store
from openinterests.app import strategy_pages as pages, playbook
from tests.test_ideas_asset import _idea
from tests.account_scene import mine

H, H4 = 3_600_000, 4 * 3_600_000
CLOSE = 1_794_628_800_000                               # 2026-11-14 04:00 UTC, the 4H close of the day's seven ideas
NOW = 1_794_662_700_000                                 # 2026-11-14 13:25 UTC, the product read (reviews 62, servi/)
SHORT = "short-build-up-breakdown"
#: THE SEVEN IDEAS OF 2026-11-14 (RELEVE-CODE.md, « Le produit servi »): one strategy, all Short; four on markets Testnet
#: does not trade — (coin, price, trigger's level, 24h volume)
REAL = [("ARB", "0.14096", "0.14189", "3500000"), ("BNB", "610.51", "622.21", "9100000"),
        ("kPEPE", "0.004282", "0.004296", "19600000"), ("XRP", "2.2", "2.25", "900000000"),
        ("xyz:CRCL", "60.1", "61", "1000000"), ("xyz:HOOD", "100", "101", "1000000"), ("xyz:NBIS", "112", "113", "1000000")]
TRADED = ["ARB", "BNB", "kPEPE", "SOL", "BTC", "AVAX"]


def an_idea(coin, *, strategy=SHORT, name="Short build-up · Breakdown", direction="short", close=CLOSE, level="1",
            unit="4h"):
    long = direction == "long"
    lv = D(level)
    return _idea(direction=direction, id=f"{strategy}-{coin}-{close}", coin=coin, strategy=strategy, name=name,
                 unit=unit, close_ms=close, judged_at_ms=close + 20 * 60_000,
                 valid_until_ms=close + 6 * (H4 if unit == "4h" else 24 * H),
                 trigger={"n": "20", "level": level, "close": str(lv * D("0.99")), "high": level, "low": level,
                          "open": level, "t": close - H4},
                 plan={"entry": str(lv * (D("1.01") if long else D("0.98"))),
                       "stop": str(lv * (D("0.95") if long else D("1.03"))),
                       "target": str(lv * (D("1.1") if long else D("0.88"))), "r": "2"})


def scene(root, book, *, ctx=None, traded=TRADED, states=None, now=NOW):
    """The starting strategies in service, `book` the live ideas, a capture a minute old, Testnet's listing read, what
    Markets says of each market (`markets-states.json`)."""
    ideas.install(root, now_iso="2026-11-12T12:00:00.000Z")
    ideas.save(root, {"ideas": {i["id"]: i for i in book}, "judged": {}, "how": {}}, now_ms=now)
    (root / "trade-ideas" / "testnet-listing.json").write_text(json.dumps({"at_ms": now, "markets": traded}))
    capture.append(root, {"t_ms": now - 60_000, "prev_day": {},
                          "ctx": ctx if ctx is not None else
                          {c: ["1000", px, px, "0.00001", vol] for c, px, _lv, vol in REAL}})
    (mine(root) / "markets-states.json").write_text(json.dumps({"words": states or {}, "hrefs": {}, "plans": {}}))
    return root


def real_day(root):
    return scene(root, [an_idea(c, level=lv) for c, _px, lv, _vol in REAL])


def column(html, side):
    return html.split(f'data-side="{side}"', 1)[1].split("</section>", 1)[0]


def rows(html, side):
    return re.findall(r'<a class="irow"[^>]*data-coin="([^"]+)"', column(html, side))


def text(html):
    """What the page says before its script runs: its words, the parts written hidden left out."""
    html = re.sub(r"(?s)<div[^>]*\shidden>.*?</div>", "", re.sub(r"(?s)<script.*?</script>", "", html))
    return unescape(" ".join(re.sub(r"<[^>]+>", " ", html).split()))


def test_strategies_shows_ideas_and_the_library_moves_to_its_own_address(tmp_path):
    """§2: `/watchlist/` Ideas, `/watchlist/library/` the library, « Ideas · Library » beside « Strategies » —
    the one shown marked; the minute's render and the editor's answer the same addresses."""
    real_day(tmp_path)
    files = pages.render(tmp_path, now_ms=NOW)
    ideas_, library = files["watchlist/index.html"], files["watchlist/library/index.html"]
    assert 'data-side="long"' in ideas_ and 'class="slib"' not in ideas_
    assert 'data-sid="short-build-up-breakdown"' in library and 'data-side="long"' not in library
    for html, on in ((ideas_, "Ideas"), (library, "Library")):
        seg = re.search(r'<nav class="sview"[^>]*>(.*?)</nav>', html).group(1)
        assert re.findall(r'<a href="([^"]+)"[^>]*>(\w+)</a>', seg) == [("watchlist/", "Ideas"),
                                                                         ("watchlist/library/", "Library")]
        assert re.search(rf'aria-current="page">{on}</a>', seg)
    assert "watchlist/library/" in playbook.addresses(tmp_path)
    assert 'class="slib' in playbook.page_at(tmp_path, "/watchlist/library/")


def test_library_is_a_reserved_address_no_strategy_takes():
    """§2: `library` names the library's page — no strategy is created under it."""
    assert "library" in store.RESERVED


def test_the_real_day_one_side_the_long_column_stays_and_says_no_ideas(tmp_path):
    """§3.2, §8 « Trois situations réelles »: seven Short ideas of one strategy, four on markets Testnet does not trade —
    the Short column lists the three others, counted in its header, the four in its foot; the Long column stays, « No
    ideas »."""
    html = ideas_page.page(real_day(tmp_path), now_ms=NOW)
    assert rows(html, "short") == ["kPEPE", "BNB", "ARB"] and rows(html, "long") == []
    assert re.search(r'<b class="neg">Short</b> · <span data-n>3</span>', column(html, "short"))
    assert re.search(r'<b class="pos">Long</b> · <span data-n>0</span>', column(html, "long"))
    assert "No ideas" in text(column(html, "long")) and "Next close" in text(column(html, "long"))
    assert "4 not traded on Testnet" in text(column(html, "short"))
    assert "not traded" not in text(column(html, "long"))
    #: THE PHONE'S TABS, the same counts
    assert re.findall(r'<button type="button" role="tab" data-tab="(\w+)"[^>]*>(\w+) · <span data-n>(\d+)</span>', html) \
        == [("long", "Long", "0"), ("short", "Short", "3")]


def test_a_column_is_ordered_by_its_close_then_24h_volume_then_name_never_by_price(tmp_path):
    """§3.4: the newest close first; at the same close, the highest 24h volume, then the name — kPEPE ($19.6M), BNB
    ($9.1M), ARB ($3.5M), never alphabetical; a newer close above all three; a market without a volume read last."""
    book = [an_idea(c, level=lv) for c, _px, lv, _vol in REAL[:3]]
    book += [an_idea("SOL", close=CLOSE + H4, level="150"), an_idea("BTC", level="99000")]
    ctx = {c: ["1000", px, px, "0.00001", vol] for c, px, _lv, vol in REAL}
    html = ideas_page.page(scene(tmp_path, book, ctx=ctx), now_ms=NOW)
    assert rows(html, "short") == ["SOL", "kPEPE", "BNB", "ARB", "BTC"]


def test_a_row_says_market_price_state_strategy_reason_age_and_validity_never_rr_and_opens_its_idea(tmp_path):
    """§3.2: the market and its price, live; Markets' tag of what it holds; the strategy, under it the reason as the
    idea's card says it; the signal's age and its validity's end — the card's own; no RR, no button; the whole row
    opens the asset on this idea."""
    real_day(tmp_path)
    (mine(tmp_path) / "markets-states.json").write_text(json.dumps({"words": {"BNB": "Short"}, "hrefs": {}, "plans": {}}))
    html = ideas_page.page(tmp_path, now_ms=NOW)
    idea = an_idea("BNB", level="622.21")
    row = re.search(r'<a class="irow"[^>]*data-coin="BNB".*?</a>', html, re.S).group(0)
    #: OPENED FROM IDEAS (§5.1): the asset's own list of ideas on its left, the same address as that list's rows
    assert f'href="/asset/bnb/?idea={idea["id"]}&amp;from=ideas"' in row and 'data-net="main"' in row
    assert '<div class="ipx sub" data-px>$610.51</div>' in row
    assert '<span class="pill side short">Short</span>' in row
    assert '<div class="ist">Short build-up · Breakdown</div>' in row
    assert '<div class="iwy sub">4H close below $622.21</div>' in row
    #: ITS TIME LEFT (Vincent, 2026-11-15: « ce serait mieux d'avoir un time left »)
    assert f'<time data-ago="{CLOSE}">' in row and ui.left(idea["valid_until_ms"]) in row
    assert "Signal · " not in html and "valid until" not in html and 'class="cdsc" data-said>Followed</div>' in html
    assert "RR" not in text(row) and "<button" not in row


def test_the_list_and_the_asset_say_the_same_idea_two_on_one_market_in_opposite_sides(tmp_path):
    """§3.1, §8 « La liste et l'actif disent la même idée »: two ideas on BTC, opposite sides, two rows — one per
    column, no conflict said —; each row's side, strategy and reason are its card's on the asset."""
    long_ = an_idea("BTC", strategy="spot-bid-breakout", name="Spot bid · Breakout", direction="long", level="99500",
                    close=CLOSE - H4)
    short = an_idea("BTC", level="98000")
    html = ideas_page.page(scene(tmp_path, [long_, short]), now_ms=NOW)
    assert rows(html, "long") == ["BTC"] and rows(html, "short") == ["BTC"]
    assert "conflict" not in text(html).lower()
    for side, idea in (("long", long_), ("short", short)):
        card = idea_card.block("BTC", [long_, short], {}, mark="99000", chosen=idea["id"], use=True)
        card = text('<div class="idea">' + card.split(f'data-idea="{idea["id"]}"', 1)[1].split('<div class="idea', 1)[0])
        row = text(re.search(r'<a class="irow".*?</a>', column(html, side), re.S).group(0))
        assert f'{idea["name"]} {side.capitalize()}' in card
        why = re.search(r"Why (4H close) \S+ · (\w+ \$[\d,.]+)", card)
        assert f'{idea["name"]} {why.group(1)} {why.group(2)}' in row


def test_every_idea_on_markets_testnet_does_not_trade_no_rows_their_count_and_the_library(tmp_path):
    """§8, the second real situation: no row, each column « No ideas », the ideas counted where their side is, and the
    way to the strategies — « Browse Library »."""
    book = [an_idea(c, level=lv) for c, _px, lv, _vol in REAL[3:]]
    html = ideas_page.page(scene(tmp_path, book), now_ms=NOW)
    assert rows(html, "short") == rows(html, "long") == []
    assert "4 not traded on Testnet" in text(column(html, "short"))
    assert '<div class="ibrowse"><a class="btn" href="watchlist/library/">Browse Library</a>' in html


def test_no_idea_at_all_says_no_ideas_and_the_next_close_in_each_column_then_the_library(tmp_path):
    """§3.6, §8, the third real situation: « No ideas » and « Next close HH:MM » in each column; « Browse Library »
    under them; no foot."""
    html = ideas_page.page(scene(tmp_path, []), now_ms=NOW)
    nxt = (NOW // H4 + 1) * H4
    for side in ("long", "short"):
        col = column(html, side)
        assert "No ideas" in text(col) and f'Next close <time data-at="{nxt}"' in col and "not traded" not in text(col)
    assert '<div class="ibrowse"><a class="btn" href="watchlist/library/">' in html
    #: WITH IDEAS, NO WAY TO THE LIBRARY UNDER THE COLUMNS (the selector is beside the title): written hidden, shown by the
    #: page when an account's taken ideas leave none (plan A3, lot 2)
    assert '<div class="ibrowse" hidden>' in ideas_page.page(real_day(tmp_path / "x"), now_ms=NOW)


def test_an_idea_a_trade_was_prepared_from_is_not_listed_and_comes_back_when_its_order_ends_unfilled(tmp_path,
                                                                                                    monkeypatch):
    """§3.1: the list is `pages.trade_ideas`'s, the rule of Markets and the asset — an idea taken is not listed."""
    real_day(tmp_path)
    taken = an_idea("ARB", level="0.14189")["id"]
    monkeypatch.setattr(ideas, "taken", lambda root, approval_dir=None: {taken})
    assert rows(ideas_page.page(tmp_path, now_ms=NOW), "short") == ["kPEPE", "BNB"]
    monkeypatch.setattr(ideas, "taken", lambda root, approval_dir=None: set())
    assert rows(ideas_page.page(tmp_path, now_ms=NOW), "short") == ["kPEPE", "BNB", "ARB"]


def test_the_page_carries_what_its_filters_need_the_strategies_followed_and_the_ideas_out_of_the_list(tmp_path):
    """§3.4: the strategies in service by name, those followed, each idea out of the list by strategy and side — the
    menu's counts and the feet follow the filters in the page."""
    real_day(tmp_path)
    store.unfollow(tmp_path, "spot-bid-breakout", now="2026-11-14T00:00:00Z")
    html = ideas_page.page(tmp_path, now_ms=NOW)
    data = json.loads(re.search(r'<script type="application/json" id="sidata">(.*?)</script>', html).group(1))
    assert [s["name"] for s in data["strategies"]] == ["Short build-up · Breakdown", "Spot bid · Breakout",
                                                       "Volume spike · Breakout"]
    assert sorted(data["followed"]) == ["short-build-up-breakdown", "volume-spike-breakout"]
    assert sorted(data["off"], key=str) == [[SHORT, "short"]] * 4
    assert re.findall(r'data-s="([^"]+)"', column(html, "short")) == [SHORT] * 3


def test_the_ideas_page_is_the_minute_s_render_never_the_editor_s_answer(tmp_path):
    """§3.1: the list is the one Markets and the asset show — the minute's render, whose process reads the orders'
    register (an order ended unfilled gives its idea back) — so the dashboard serves `/watchlist/` from its file; the
    library and a strategy's pages stay the editor's, at once."""
    import importlib.util
    from pathlib import Path
    spec = importlib.util.spec_from_file_location("srv", Path(__file__).parents[1] / "scripts/machine/dashboard_server.py")
    srv = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(srv)
    for path in ("/watchlist/", "/watchlist/index.html", "/watchlist/?followed=1&strategy=spot-bid-breakout"):
        assert not srv._STRATEGY_PAGE.match(path), path
    for path in ("/watchlist/library/", "/watchlist/spot-bid-breakout/", "/watchlist/spot-bid-breakout/simple/"):
        assert srv._STRATEGY_PAGE.match(path), path


def test_the_page_refreshes_in_place_through_the_shell_s_minute(tmp_path):
    """§3.4 « Mise à jour »: the shell's minute hands the new page to the Ideas page's own hook — its columns swapped,
    its filters and its scroll kept —, never a reload."""
    from openinterests.app import ui
    assert "window.oiInPlace&&window.oiInPlace(nw)" in ui.LIVE_JS
    assert ui.LIVE_JS.index("window.oiInPlace&&") < ui.LIVE_JS.index('nw.innerHTML.indexOf("<script")')
    assert "window.oiInPlace=" in ideas_page.page(real_day(tmp_path), now_ms=NOW)


@pytest.mark.parametrize("words", ["P&L", " R ", "won", "lost", "profit", "loss"])
def test_no_row_says_a_result(tmp_path, words):
    """§1, Vincent's decision 2: an idea's row is a signal, never a trade's result."""
    assert words not in f" {text(ideas_page.page(real_day(tmp_path), now_ms=NOW))} "


def test_the_section_is_named_watchlist_its_objects_stay_strategies(tmp_path):
    """Vincent, 2026-11-18: « oui uniquement la section » — « Strategies » could suggest programming a trading system;
    the section is « Watchlist »: its tab, its pages' titles and headings, the way back to it. Its objects stay
    strategies (« You follow no strategy », « Browse Library », « + New strategy »); its addresses stay `/watchlist/`."""
    real_day(tmp_path)
    files = pages.render(tmp_path, now_ms=NOW)
    ideas_, library = files["watchlist/index.html"], files["watchlist/library/index.html"]
    fiche = files[f"watchlist/{SHORT}/index.html"]
    assert "<title>Watchlist · Open Interests</title>" in ideas_
    for html in (ideas_, library, fiche, files["watchlist/new/index.html"]):
        #: THE WATCHLIST OUT OF THE BAR (lot H1, RETRAIT-SURFACES): its pages' code kept, no tab of theirs, none lit
        nav = re.search(r'<nav class="desk">(.*?)</nav>', html).group(1)
        assert "Watchlist" not in nav and 'class="on"' not in nav
        assert ">Strategies</a>" not in html
    for html in (ideas_, library):
        assert "<h1>Watchlist</h1>" in html and "<h1>Strategies" not in html
        assert '<nav class="sview" aria-label="Watchlist">' in html
    assert '<a class="scrumb" href="watchlist/library/">Watchlist ›</a>' in fiche
    assert "You follow no strategy" in ideas_ and "Browse Library" in ideas_
    assert "+ New strategy" in library and '<span class="iph">Strategies</span>' in ideas_
