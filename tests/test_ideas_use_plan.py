"""TRADE IDEAS, LOT E (`docs/machine/IDEAS-MANDATE.md` §4.3, §5.3, §7): « Use this plan » fills the preparation with the
idea's plan — a limit at its bound — and its origin; Approve writes the origin on the manual trade; the trade says its
idea's name; an idea is gone while its trade is under way or once filled, and given back when its order ended unfilled."""
from __future__ import annotations

import json
import re

import pytest

from openinterests.ideas import trade_ideas as ideas
from openinterests.orders import manual
from openinterests.ideas import recommendations as recs
from openinterests.app import idea_card
from openinterests.app import ui
from tests.test_ideas_asset import _idea
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam

NOW = 1_762_950_000_000


def _plan():
    return idea_card.plan_of(_idea())


def _living(s) -> dict:
    """An idea closed at the scene's last hour, living ten hours more."""
    h = 3_600_000
    return {"close_ms": s.now_ms() // h * h, "valid_until_ms": s.now_ms() + 10 * h}


def _held(s, *items) -> None:
    """THE IDEAS AS THE SERVER HOLDS THEM (the hourly pass's book): the starting strategies in service, the book written
    with `items` — « Copy trade »'s pass at its bound is the server's idea's, never the page's (`manual.idea_bound`)."""
    ideas.install(s.root, now_iso="2026-11-12T12:00:00.000Z")
    ideas.save(s.root, {"ideas": {i["id"]: i for i in items}, "judged": {}}, now_ms=s.now_ms())


def test_use_this_plan_prepares_a_limit_at_the_bound_with_its_origin():
    p = _plan()
    assert {k: p[k] for k in ("direction", "kind", "entry", "stop", "target")} == {
        "direction": "short", "kind": "limit", "entry": "3927.6", "stop": "3990.1", "target": "3802.6"}
    assert p["origin"]["idea"] == _idea()["id"] and p["origin"]["sha256"] == "a" * 64
    assert [x["role"] for x in p["origin"]["parts"]] == ["context", "precondition", "setup"]
    html = idea_card.block("xyz:GOLD", [_idea()], {}, mark="3955", chosen=None, use=True)
    sent = json.loads(re.search(r'data-plan="([^"]+)"', html).group(1).replace("&quot;", '"'))
    assert sent == json.loads(json.dumps(p))


def test_the_preparation_keeps_the_plan_and_its_origin_until_another_side(tmp_path):
    d = manual.save_draft(tmp_path, "xyz:GOLD", _plan(), now_ms=NOW)
    assert d["kind"] == "limit" and d["entry"] == "3927.6" and d["origin"]["name"] == "Short build-up · Breakdown"
    d = manual.save_draft(tmp_path, "xyz:GOLD", {"stop": "3995"}, now_ms=NOW + 1)
    assert d["origin"]["idea"] == _idea()["id"]                         # a price changed: still the idea's trade
    d = manual.save_draft(tmp_path, "xyz:GOLD", {"direction": "long"}, now_ms=NOW + 2)
    assert "origin" not in d and "entry" not in d                       # another side: no longer its plan


@pytest.mark.parametrize("bad", [{"idea": "x"}, dict(_plan()["origin"], sha256="nope"),
                                 dict(_plan()["origin"], parts=[]), dict(_plan()["origin"], version="1"), "x"])
def test_an_origin_not_an_idea_s_is_refused_nothing_written(tmp_path, bad):
    with pytest.raises(manual.Refused):
        manual.save_draft(tmp_path, "xyz:GOLD", dict(_plan(), origin=bad), now_ms=NOW)
    assert manual.draft(tmp_path, "xyz:GOLD") is None


def test_approve_writes_the_origin_on_the_trade_and_the_trade_says_its_idea(tmp_path):
    m = manual.create(tmp_path, coin="xyz:GOLD", direction="short", entry={"kind": "limit", "price": "3927.6"},
                      stop="3990.1", target="3802.6", now_ms=NOW, origin=_plan()["origin"])
    assert m["idea"] == _plan()["origin"] and m["origin"] == manual.ORIGIN
    f = recs.as_fiche(m)
    assert f["idea_name"] == "Short build-up · Breakdown" and ui.strategy_name(f) == "Short build-up · Breakdown"
    free = manual.create(tmp_path, coin="BTC", direction="long", entry={"kind": "limit", "price": "100"},
                         stop="90", target="120", now_ms=NOW)
    assert "idea" not in free and ui.strategy_name(recs.as_fiche(free)) == "Manual"     # a free trade says nothing new


def test_an_idea_is_gone_while_its_trade_is_under_way_and_given_back_if_unfilled(tmp_path, monkeypatch):
    m = manual.create(tmp_path, coin="xyz:GOLD", direction="short", entry={"kind": "limit", "price": "3927.6"},
                      stop="3990.1", target="3802.6", now_ms=NOW, origin=_plan()["origin"])
    gone = _idea()["id"]
    assert ideas.taken(tmp_path, None) == {gone}                        # under way, the register unread
    monkeypatch.setattr(manual, "ended", lambda root, ad, x: False)
    monkeypatch.setattr(manual, "filled", lambda root, ad, x: False)
    assert ideas.taken(tmp_path, tmp_path) == {gone}                    # under way, read: nothing filled yet
    monkeypatch.setattr(manual, "ended", lambda root, ad, x: True)
    monkeypatch.setattr(manual, "filled", lambda root, ad, x: False)
    assert ideas.taken(tmp_path, tmp_path) == set()                     # ended unfilled: given back
    monkeypatch.setattr(manual, "filled", lambda root, ad, x: True)
    assert ideas.taken(tmp_path, tmp_path) == {gone}                    # filled: gone for good
    assert m["id"]


def test_a_fill_never_read_is_never_taken_for_no_fill(tmp_path):
    m = {"id": "manual-x", "instrument": "X", "status": "open"}
    assert manual.filled(tmp_path, None, m) is True                     # no approval folder: may have filled


def test_use_this_plan_to_the_order_end_to_end_the_trade_keeps_its_idea(tmp_path, sdk_types):
    """The desk on the Testnet double: the plan prepared as the page sends it, placed, sent — the limit at the plan's
    bound, the manual trade's record carrying the idea, its fiche its name; the order's own path otherwise untouched."""
    from decimal import Decimal as D
    from tests.test_asset_page import scene
    from tests.test_trade_block_never_blocked import _send
    s = scene(tmp_path)
    #: AN IDEA STILL LIVING (framing 61 §5.3: one ended is refused at Confirm), closed at the scene's last hour
    idea = _idea("long", coin="AVAX", id="spot-bid-breakout-AVAX-1", name="Spot bid · Breakout", strategy="spot-bid-breakout",
                 plan={"entry": "10.2", "stop": "10", "target": "12", "r": "2"}, **_living(s))
    assert s.desk.prepare("AVAX", idea_card.plan_of(idea))["ok"]
    q = s.desk.asset("AVAX")["figures"]["quote"]
    assert s.desk.place("AVAX", q["id"])["ok"]
    _send(s)
    [entry] = s.entries()
    assert D(str(entry["px"])) == D("10.2")
    [m] = [x for x in manual.read(s.root) if x["instrument"] == "AVAX"]
    assert m["idea"]["idea"] == "spot-bid-breakout-AVAX-1" and recs.as_fiche(m)["idea_name"] == "Spot bid · Breakout"


def test_the_card_says_the_funding_only_when_it_pays_a_tenth_of_r_a_day_or_more():
    long = _idea("long", plan={"entry": "3.6320", "stop": "3.5400", "target": "3.8160", "r": "2"})
    #: NATGAS's 0.0683 %/h: 0.000683 × 24 × 3.632 / 0.092 ≈ 0.6R a day
    html = idea_card.block("xyz:GOLD", [long], {"funding": "0.000683"}, mark="3.6389", chosen=None, use=False)
    #: AS HYPERLIQUID SAYS IT (Vincent, UX-I2): one signed amount, red when it is paid
    #: MAINNET'S RATE, NAMED ON TESTNET (Vincent, 2026-11-14)
    assert re.search(r'(Mainnet f|F)unding</span><b class="neg">−0\.6R/day</b>', html)
    for rate in ("-0.000683", "0.00001", None):                         # received, under 0.1 R, not read
        assert "Funding" not in idea_card.block("xyz:GOLD", [long], {"funding": rate}, mark="3.6", chosen=None, use=False)


def test_the_block_says_the_funding_per_day_of_an_open_position_and_the_order_s_duration():
    from openinterests.app import asset_page
    fig = {"qty": "84.6", "value": "$307", "risk": "$9.64"}
    row = asset_page.funding_row("0.000683", fig, "long")
    #: AS HYPERLIQUID SAYS IT (Vincent, UX-I2: « un montant rouge ou vert en fonction du signe »): one signed amount
    assert '<b class="neg">−$5.03/day</b>' in row and "R/day" not in row
    assert '<b class="pos">+$5.03/day</b>' in asset_page.funding_row("0.000683", fig, "short")
    assert asset_page.funding_row(None, fig, "long") == "" and asset_page.funding_row("0.0001", {}, "long") == ""


def test_a_limit_the_book_reaches_is_estimated_at_the_quote_and_rests_until_the_idea_s_end(tmp_path, sdk_types):
    """« Use this plan » on a Long whose ask is under its bound: the order fills at once, never beyond the bound — its
    figures « ≈ » at the quote; the block says « Order · Limit · until » the idea's end (framing 61 §5.2, amendment 2:
    it said « Good till cancelled »)."""
    from decimal import Decimal as D
    from tests.test_asset_page import scene
    s = scene(tmp_path)
    idea = _idea("long", coin="AVAX", id="i", name="Spot bid · Breakout", strategy="spot-bid-breakout",
                 plan={"entry": "100", "stop": "10", "target": "200", "r": "2"}, **_living(s))
    _held(s, idea)
    s.desk.prepare("AVAX", idea_card.plan_of(idea))
    st = s.desk.asset("AVAX")
    fig = st["figures"]
    assert fig.get("at_quote") is True and D(fig["quote"]["book"]) < D("100")
    page = s.desk.asset_page("avax")
    assert re.search(r"<span>RR<button[^>]*data-tip=\"Estimated at the price now\"[^>]*>.*?</button></span><b class=\"\">", page) and "Limit · until <time" in page
    assert "Good till cancelled" not in page


def test_the_order_and_the_position_say_their_idea(tmp_path, sdk_types):
    from tests.test_asset_page import scene
    from tests.test_trade_block_never_blocked import _send
    s = scene(tmp_path)
    idea = _idea("long", coin="AVAX", id="i", name="Spot bid · Breakout", strategy="spot-bid-breakout",
                 plan={"entry": "10.2", "stop": "10", "target": "12", "r": "2"}, **_living(s))
    s.desk.prepare("AVAX", idea_card.plan_of(idea))
    s.desk.place("AVAX", s.desk.asset("AVAX")["figures"]["quote"]["id"])
    _send(s)
    assert s.desk.asset("AVAX")["origin"] == "Spot bid · Breakout"
    assert "<span>Origin</span><b class=\"\">Spot bid · Breakout</b>" in s.desk.asset_page("avax")


def test_data_s_book_alone_waits_blurred_for_the_browser():
    """Framing 61, §2 (review 2, IMPORTANT 1): the book's depth is the browser's — until it is read, Book & funding shows
    the blurred placeholder, with the words of each outcome ready; « Not available » only if the read fails."""
    from openinterests.app import asset_page
    html = asset_page.data_tab("AVAX", {"type": "Crypto"}, oi_total=None, capture={}, cvd_pair=None,
                               books="binance-spot:AVAXUSDT")
    book = html.split('data-q="book"')[1]
    assert '<span class="s usual" data-iq="book" data-cut="0" data-up="More bids than asks"' in book
    assert '<span class="w oi-sk" aria-busy="true">' in book.split("</summary>")[0] and 'data-fail="Not available"' in book


def test_past_the_stop_no_plan_to_use_and_no_order_that_opens_beyond_it(tmp_path, sdk_types):
    """Independent review of UX-I2 (mandate §5.4): the price past the stop, « Use this plan » is not offered; a limit
    that would fill beyond its stop is refused with the existing reason, nothing to place."""
    html = idea_card.block("xyz:GOLD", [_idea()], {}, mark="3995", chosen=None, use=True)
    assert "Copy trade" not in html and "RR · gross</span><b>—" in html
    from tests.test_asset_page import scene
    s = scene(tmp_path)
    s.desk.prepare("AVAX", {"direction": "long", "kind": "limit", "entry": "10.9", "stop": "10.6", "target": "12"})
    st = s.desk.asset("AVAX")
    assert st["why"].startswith("the price is not above the stop") and not (st["figures"] or {}).get("quote")


def test_the_ticket_s_funding_line_is_kept_when_the_ticket_is_drawn_again_in_place(tmp_path, sdk_types):
    """SERVED a77eac4f, 2026-11-14: the ticket's « Funding » row (§5.3, before Place order) was on the page and gone from
    the panel the page draws again in place — after « Use this plan », a side, a price, the 10 s requote —, the view
    rendering the panel without the asset's funding rate. Both now say the same row, from the same capture."""
    from tests.test_asset_page import scene
    s = scene(tmp_path)
    idea = _idea("long", coin="AVAX", id="i", name="Spot bid · Breakout", strategy="spot-bid-breakout",
                 plan={"entry": "10.2", "stop": "10", "target": "12", "r": "2"}, **_living(s))
    s.desk.prepare("AVAX", idea_card.plan_of(idea))
    row = re.search(r'<div class="hr"><span>Funding</span>.*?</div>', s.desk.asset_page("avax")).group(0)
    assert "/day</b>" in row
    assert row in s.desk.asset_view("AVAX")["panel"]


def test_without_a_risk_set_a_limit_the_book_reaches_says_the_card_s_rr_never_the_bound_s(tmp_path, sdk_types):
    """The whole-product review of 2026-11-21, on SOL: the idea's card said « RR · gross ≈ 5.2 » at the price now, and
    « Copy trade » gave a ticket saying « RR 2.0 » — the bound's —, the account having no risk set: no quote, so the
    ticket never switched to the price its limit fills at. Without a quote too, a limit the price already reaches is
    estimated at that price, « ≈ », as the card says it."""
    from decimal import Decimal as D
    from pathlib import Path
    from openinterests.account import profile
    from tests.test_asset_page import scene
    s = scene(tmp_path)
    #: AN ACCOUNT WITH NO RISK SET (its capital alone, as Vincent's Testnet account on 2026-11-21)
    profile.profile_path(Path(s.desk.service._momentum)).write_text(json.dumps({"allocated_usd": "500"}))
    idea = _idea("long", coin="AVAX", id="i", name="Spot bid · Breakout", strategy="spot-bid-breakout",
                 plan={"entry": "100", "stop": "10", "target": "200", "r": "2"}, **_living(s))
    _held(s, idea)
    s.desk.prepare("AVAX", idea_card.plan_of(idea))
    fig = s.desk.asset("AVAX")["figures"]
    assert not fig.get("qty")                                                                 # no size, no quote
    now = D(s.desk.asset("AVAX")["now"])
    card = idea_card.rr_now(idea, now)
    assert card is not None and card[1] is True                                               # the card: « ≈ », at now
    assert fig.get("at_quote") is True and fig["rr"] == card[0], (fig.get("rr"), card)
    page = s.desk.asset_page("avax")
    assert re.search(r"<span>RR<button[^>]*data-tip=\"Estimated at the price now\"[^>]*>.*?</button></span><b class=\"\">" + re.escape(card[0]), page)
