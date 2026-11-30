"""STRATEGIES › IDEAS, LOT C — THE ASSET (`docs/machine/STRATEGIES-IDEAS-MANDATE.md` rev. 1, §5, §7, §8): opened from
Ideas (`?from=ideas`), the asset shows on its left, from 1 180 px, the one list of ideas in Ideas' order — each row its
market and price, Long or Short, its strategy's name, its age —, the open idea marked; opened from Markets, its Markets
column as before. A requested idea stays that idea (§5.2): taken by a trade, the trade, no card; unknown — never shown,
forgotten, another market's, a wrong address —, « Idea not found » in place of the card, none opened; ended, no card
(its « Ended » card is lot E's). The refreshed view reads the ideas again, every minute."""
from __future__ import annotations

import json
import re

import pytest

from openinterests.ideas import trade_ideas as ideas
from openinterests.orders import manual
from openinterests.app import asset_page
from openinterests.app import columns, idea_card, idea_list
from openinterests.app import pages as mpages
from tests.test_ideas_asset import C, H, _idea
from tests.test_markets_columns import BASES, CAP, FACTS
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam
from tests.account_scene import mine

NOW = CAP["t_ms"] + 60_000
SHORT = "short-build-up-breakdown"
LONG = "spot-bid-breakout"


def _i(coin, direction, close_ms, ident=None, strategy=None, name=None):
    long = direction == "long"
    return _idea(direction, id=ident or f"{coin}-{direction}-{close_ms}", coin=coin,
                 strategy=strategy or (LONG if long else SHORT),
                 name=name or ("Spot bid · Breakout" if long else "Short build-up · Breakdown"),
                 close_ms=close_ms, valid_until_ms=NOW + 10 * H)


#: FOUR IDEAS, TWO CLOSES: SUI and WIF share the newest close — SUI's 24h volume ($400M) before WIF's ($73M) —; BTC's
#: two the older close, of two strategies, by the strategy's name
LIVE = [_i("WIF", "short", C), _i("SUI", "long", C), _i("BTC", "short", C - 4 * H, "btc-short"),
        _i("BTC", "long", C - 4 * H, "btc-long")]
STRATS = [{"id": SHORT, "name": "Short build-up · Breakdown", "sub": "Short · 4H"},
          {"id": LONG, "name": "Spot bid · Breakout", "sub": "Long · 4H"}]


def _page(coin="BTC", *, live=LIVE, idea=None, from_ideas=True, asked=None, untraded=frozenset(), followed=None,
          state=None, origin=None, ended=None):
    return asset_page.page(coin, capture=CAP, bases=BASES, config=columns.default(), origin=origin, states={},
                           hrefs={}, state=state or {"panel": "prepare", "coin": coin, "now": "100000", "draft": {}},
                           candles=[], now_ms=NOW, net="main", extra=FACTS, ideas=(live, STRATS, untraded), idea=idea,
                           from_ideas=from_ideas, asked=asked, followed=followed, ended=ended)


def _left(html: str) -> str:
    return html.split('<aside class="lp">')[1].split("</aside>")[0]


def _rows(left: str) -> list:
    return re.findall(r'<a class="row cr irow[^"]*"[^>]*data-idea="([^"]+)"', left)


def _text(html: str) -> str:
    return " ".join(re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<script.*?</script>", "", html)).split())


def _opened(html: str) -> list:
    return re.findall(r'data-idea="([^"]+)" aria-expanded="true"', html)


def _idea_lines(html: str) -> list:
    return re.findall(r'"name":\s*"(20-candle (?:high|low))"', html)


# -- 5.1 the list on the left ---------------------------------------------------------------------------------------
def test_opened_from_ideas_the_left_is_the_one_list_of_ideas_in_ideas_order():
    """§3.4: the newest close first; at equal close the highest 24h volume, then the name — never what moves with the
    price. One list, both sides."""
    left = _left(_page(idea="btc-short"))
    assert columns.TRADE_IDEAS not in left and 'data-col=' not in left            # no Markets column
    assert _rows(left) == [LIVE[1]["id"], LIVE[0]["id"], "btc-short", "btc-long"]
    assert [i["id"] for i in idea_list.order(LIVE, columns.facts(CAP, BASES, FACTS))] == _rows(left)


def test_each_row_names_its_strategy_its_side_its_price_and_its_age():
    """Raccord 1 (Vincent, 2026-11-14): « chaque ligne de la liste d'idées sur Asset permet d'identifier sa stratégie »."""
    left = _left(_page(idea="btc-short"))
    rows = re.findall(r'(?s)<a class="row cr irow.*?</a>', left)
    assert len(rows) == 4
    for r, i in zip(rows, [LIVE[1], LIVE[0], LIVE[2], LIVE[3]]):
        said = _text(r)
        assert i["name"] in said, said
        assert ("Long" if i["direction"] == "long" else "Short") in said
        assert f'<time data-ago="{i["close_ms"]}">' in r                       # its age, « 9h ago »
        assert "data-px" in r and f'data-coin="{i["coin"]}"' in r and 'data-net="main"' in r
        #: never an RR in a list's row
        assert "RR" not in said
    #: the row opens the asset on this idea, from Ideas
    assert re.search(r'href="/asset/sui/\?idea=SUI-long-\d+&amp;from=ideas"', left)


def test_the_open_idea_is_marked_not_its_market():
    left = _left(_page(idea="btc-short"))
    assert re.findall(r'<a class="row cr irow here"[^>]*data-idea="([^"]+)"', left) == ["btc-short"]
    #: none named: the idea the page opens, the first of the asset
    left = _left(_page(idea=None))
    assert re.findall(r'<a class="row cr irow here"[^>]*data-idea="([^"]+)"', left) == ["btc-short"]


def test_a_market_the_order_s_network_does_not_trade_is_counted_at_the_foot_not_listed():
    left = _left(_page(idea="btc-short", untraded=frozenset({"WIF"})))
    assert LIVE[0]["id"] not in _rows(left) and "not traded on Testnet" in _text(left)
    assert json.loads(re.search(r'<script type="application/json" class="oild">(.*?)</script>', left).group(1))["off"] \
        == [[SHORT, "short"]]


def test_the_filters_and_the_follows_reach_the_list_s_script():
    """The user's filters (§3.4) are the Ideas page's own — the address's, else the device's (`oi.ideas`): the rows carry
    their strategy, the page the strategies followed (`following.json`, read without the strategies package)."""
    left = _left(_page(idea="btc-short", followed=[LONG]))
    data = json.loads(re.search(r'<script type="application/json" class="oild">(.*?)</script>', left).group(1))
    assert data["followed"] == [LONG] and [s["id"] for s in data["strategies"]] == [SHORT, LONG]
    assert re.findall(r'data-s="([^"]+)"', left) == [LONG, SHORT, SHORT, LONG]


def test_no_idea_in_the_list_says_so_with_the_next_close():
    left = _left(_page("SUI", live=[], idea=None))
    assert "No ideas" in _text(left) and "Next close" in _text(left)


def test_opened_from_markets_the_left_keeps_its_markets_column_and_the_same_card():
    html = _page(idea="btc-short", from_ideas=False, origin=0)
    left = _left(html)
    assert 'class="row cr irow' not in left and 'data-col="0"' in left
    assert _opened(html) == ["btc-short"] and '<a class="on" href="markets/">Markets</a>' in html


def test_the_pane_s_code_kept_no_watchlist_tab_lights_any_more():
    """The Watchlist out of the bar (lot H1, `81-trading-intelligence/RETRAIT-SURFACES.md`): the page's code for the
    list kept, no tab of the bar named after it."""
    nav = re.search(r'<nav class="desk">(.*?)</nav>', _page(idea="btc-short")).group(1)
    assert "Watchlist" not in nav and 'class="on"' not in nav


def test_the_list_s_signature_says_the_follows_its_filters_read():
    """A PAGE LEFT OPEN REDRAWS ITS LIST WHEN THE FOLLOWS CHANGE, the ideas unchanged: its signature says them — what it
    shows after its minute is what the server renders now."""
    sig = lambda f: re.search(r'id="oilist" data-sig="([^"]*)"', idea_list.section(  # noqa: E731
        LIVE, {}, strategies=STRATS, states={}, follows=f, now_ms=NOW)).group(1)
    assert len({sig(None), sig([SHORT]), sig([SHORT, LONG]), sig([])}) == 4


def test_the_following_list_is_read_as_the_store_writes_it(tmp_path):
    from openinterests.ideas.strategies import store
    assert idea_list.followed(tmp_path) is None                         # none chosen: every strategy in service
    ideas.install(tmp_path, now_iso="2026-11-12T12:00:00.000Z")
    store.unfollow(tmp_path, SHORT, now="2026-11-12T12:00:00.000Z")
    assert set(idea_list.followed(tmp_path)) == store.following(tmp_path)
    (mine(tmp_path) / "strategies" / "following.json").write_text("{nope")
    assert idea_list.followed(tmp_path) is None                         # unread: no filter, never « none followed »


# -- 5.2 a requested idea stays that idea ---------------------------------------------------------------------------
def test_an_unknown_idea_says_idea_not_found_and_opens_none():
    html = _page(idea="no-such-idea", asked=mpages.UNKNOWN)
    assert "Idea not found" in _text(html.split('<div class="dside">')[1])
    #: the asset's other ideas folded, none open by itself, no idea's line on the chart, no plan offered
    assert 'data-idea="btc-long" aria-expanded="false"' in html and 'data-idea="btc-short" aria-expanded="false"' in html
    assert _opened(html) == [] and _idea_lines(html) == [] and "Copy trade" not in html
    #: no row of the list marked
    assert 'class="row cr irow here"' not in html


def test_idea_not_found_on_an_asset_without_any_idea_still_says_it():
    html = _page("SUI", live=[], idea="gone", asked=mpages.UNKNOWN)
    assert "Idea not found" in _text(html) and 'id="oiideas"' in html


@pytest.mark.parametrize("fate", ["taken", "ended", None])
def test_a_taken_or_ended_idea_is_never_said_not_found(fate):
    html = _page(idea="btc-gone", asked=fate)
    assert "Idea not found" not in html and _opened(html) == [] and _idea_lines(html) == []


def _book(tmp_path, *items):
    ideas.install(tmp_path, now_iso="2026-11-12T12:00:00.000Z")
    ideas.save(tmp_path, {"ideas": {i["id"]: i for i in items}, "judged": {}}, now_ms=NOW)


def test_the_fate_of_a_requested_idea_read_from_the_book(tmp_path):
    late = dict(_i("BTC", "short", C, "late"), judged_at_ms=C + ideas.COVER_MS + 1)
    ended = dict(_i("BTC", "short", C, "ended"), end={"reason": "stop", "at_ms": NOW - H})
    _book(tmp_path, _i("BTC", "short", C, "taken"), late, ended, _i("SUI", "long", C, "sui"))
    manual.create(tmp_path, coin="BTC", direction="short", entry={"kind": "limit", "price": "99500"}, stop="102000",
                  target="94500", now_ms=NOW, origin=idea_card.plan_of(_i("BTC", "short", C, "taken"))["origin"])
    fate = lambda ident: mpages.idea_fate(tmp_path, ident, "BTC")      # noqa: E731
    assert fate("taken") == mpages.TAKEN
    assert fate("ended") == mpages.ENDED
    #: never shown (judged too late), another market's, no idea at all: not found
    assert fate("late") == fate("sui") == fate("nothing") == mpages.UNKNOWN
    #: a book that does not read: nothing said, never a false « not found »
    (tmp_path / ideas.DIR / ideas.FILE).write_text("{half")
    assert fate("taken") is None and fate("nothing") is None
    (tmp_path / ideas.DIR / ideas.FILE).unlink()
    assert fate("nothing") == mpages.UNKNOWN                            # no book: no idea at all


# -- the desk: the page and its minute ------------------------------------------------------------------------------
def _desk_scene(tmp_path):
    """The Testnet double's AVAX: a Short and a Long live on it, of two strategies in service; a Short on BTC."""
    from tests.test_asset_page import scene
    s = scene(tmp_path)
    close = s.now_ms() // H * H
    short = _idea("short", id="avax-short", coin="AVAX", strategy=SHORT, close_ms=close, valid_until_ms=close + 10 * H,
                  plan={"entry": "10.4", "stop": "11", "target": "9.2", "r": "2"},
                  trigger={"n": "20", "level": "10.45", "close": "10.42", "high": "10.6", "low": "10.4", "open": "10.5",
                           "t": close - 4 * H})
    long = _idea("long", id="avax-long", coin="AVAX", strategy=LONG, name="Spot bid · Breakout", close_ms=close,
                 valid_until_ms=close + 10 * H, plan={"entry": "10.6", "stop": "10", "target": "12", "r": "2"},
                 trigger={"n": "20", "level": "10.55", "close": "10.58", "high": "10.6", "low": "10.4", "open": "10.5",
                          "t": close - 4 * H})
    btc = _idea("short", id="btc-short", coin="BTC", strategy=SHORT, close_ms=close - 4 * H, valid_until_ms=close + 10 * H,
                plan={"entry": "99500", "stop": "102000", "target": "94500", "r": "2"})
    ideas.install(s.root, now_iso="2026-11-12T12:00:00.000Z")
    ideas.save(s.root, {"ideas": {x["id"]: x for x in (short, long, btc)}, "judged": {}}, now_ms=s.now_ms())
    return s, short


def _take(s, short):
    """THE SHORT TAKEN, as « Use this plan » then the block's one press do it in another tab."""
    assert s.desk.prepare("AVAX", idea_card.plan_of(short))["ok"]
    q = s.desk.asset("AVAX")["figures"]["quote"]
    assert s.desk.place("AVAX", q["id"])["ok"]
    assert "avax-short" in ideas.taken(s.root, s.tn.sc.approval)


def test_the_desk_ignores_from_ideas_and_says_an_unknown_idea(tmp_path, sdk_types):
    """`?from=ideas` ignored (lot H1, RETRAIT-SURFACES §3): no « Ideas · Followed » list — the Markets column read
    apart, as any other way in; the idea the address names still opened."""
    s, _short = _desk_scene(tmp_path)
    page = s.desk.asset_page("avax", "ideas", None, "avax-short")
    assert 'id="oilist"' not in page and '<aside class="lp" data-pane=' in page and _opened(page) == ["avax-short"]
    page = s.desk.asset_page("avax", "ideas", None, "never-shown")
    assert "Idea not found" in _text(page) and _opened(page) == []
    #: from Markets, the same unknown idea says the same
    assert "Idea not found" in _text(s.desk.asset_page("avax", "0", None, "never-shown"))


def test_a_short_taken_elsewhere_its_link_shows_the_trade_not_the_long(tmp_path, sdk_types):
    """§8, the two tabs' counter-case on the server: the Short taken, its link opens the trade — the block in its state
    —, the Long folded, nothing said « not found »."""
    s, short = _desk_scene(tmp_path)
    _take(s, short)
    page = s.desk.asset_page("avax", "ideas", None, "avax-short")
    assert _opened(page) == [] and "Idea not found" not in page and _idea_lines(page) == []
    assert 'data-idea="avax-long" aria-expanded="false"' in page and "Copy trade" not in page
    assert s.desk.asset("AVAX")["panel"] != "prepare"


def test_the_view_reads_the_ideas_again_the_card_gives_way_to_the_trade(tmp_path, sdk_types):
    """§5.2: « La vue rafraîchie de l'actif relit donc ses idées » — the block and the open idea's lines, asked with the
    page's idea; the preparation untouched."""
    s, short = _desk_scene(tmp_path)
    v = s.desk.asset_view("AVAX", idea="avax-short", ideas=True)
    assert _opened(v["ideas"]["html"]) == ["avax-short"] and v["ideas"]["sig"]
    assert [x["name"] for x in v["chart"]["held"]][0] == "20-candle low"
    _take(s, short)
    w = s.desk.asset_view("AVAX", idea="avax-short", ideas=True)
    assert w["ideas"]["sig"] != v["ideas"]["sig"] and _opened(w["ideas"]["html"]) == []
    assert "Idea not found" not in w["ideas"]["html"] and not _idea_lines(json.dumps(w["chart"]))
    #: an action's answer, which knows no address, says nothing of the ideas
    assert "ideas" not in s.desk.asset_view("AVAX")


def test_the_view_reads_the_list_on_the_left_again_the_idea_taken_leaves_it(tmp_path, sdk_types):
    s, short = _desk_scene(tmp_path)
    v = s.desk.asset_view("AVAX", idea="avax-short", ideas=True, listing=True)["ideas"]
    assert _rows(v["list"]) == ["avax-short", "avax-long"] and 'irow here" href' in v["list"]
    _take(s, short)
    w = s.desk.asset_view("AVAX", idea="avax-short", ideas=True, listing=True)["ideas"]
    assert _rows(w["list"]) == ["avax-long"] and "irow here" not in w["list"] and w["list_sig"] != v["list_sig"]
    assert "list" not in s.desk.asset_view("AVAX", idea="avax-short", ideas=True)["ideas"]


def test_the_asset_s_cards_are_the_strategies_followed_and_the_idea_the_address_names():
    """Vincent, 2026-11-15: « j'ai unfollow les 3 strategies et pourtant […] affiche toujours […] les trade ideas » —
    above the ticket, the ideas of the strategies followed; one the address names (a link from Library, from Ideas
    filtered on it) still opens; before any choice (`followed` None), every strategy in service is followed."""
    cards = lambda html: re.findall(r'<button type="button" class="ih" data-idea="([^"]+)"', html)  # noqa: E731
    assert cards(_page(followed=[LONG], from_ideas=False)) == ["btc-long"]
    assert sorted(cards(_page(idea="btc-short", followed=[LONG], from_ideas=False))) == ["btc-long", "btc-short"]
    assert cards(_page(followed=[], from_ideas=False)) == []
    assert sorted(cards(_page(followed=None, from_ideas=False))) == ["btc-long", "btc-short"]
