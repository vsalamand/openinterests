"""THE CARD OF AN ENTRY CHOSEN AT THE TRADE (Builder cadrage 42, § 5; Vincent, 2026-11-01: « Soit juste on approuve le
trade en market order, soit on choisit l'entrée … Define Entry … ça ouvre la page web … Soit on n'approuve pas »):
« Review Market » · « Define Entry », which opens its page on Limit buy, its menu open (`#limit`) · « Reject » on its own
line; its Entry says Market and its max, and Review Market's Confirm repeats them. Review Market is Market, whatever
limit the page chose and did not propose. Over the four journeys' scene: Telegram's double, no token."""
from __future__ import annotations

import json

import pytest

from openinterests.research import recommendations as recs
from openinterests.research.machine.l4.approval_click import APPROUVER, REFUSER, callback_data
from openinterests.research.machine.l4.emission import _clavier
from tests.journey_scene import JourneyScene
from tests.test_entry_choice_desk import OPTIONS
from tests.test_wiring_frontier import sdk_types  # noqa: F401 - fixture


class Chosen(JourneyScene):
    """The scene, its entry at once (COIND) issued with the limits its engine priced."""

    def _immediate(self, a):
        i = super()._immediate(a)
        i["entry_options"] = {"at_ms": self.sc.t * 1000, "options": OPTIONS}
        self.s.write(i)
        return i


@pytest.fixture
def js(tmp_path, sdk_types):
    return Chosen(tmp_path)


def _card(js):
    """COIND's card, opened from its list's « Open COIND » as Vincent opens it."""
    rid = js.ids["immediate"]
    lst, data = next((m, b["callback_data"]) for m, x in list(js.sc.double.envoyes.items())
                     for row in (x.get("reply_markup") or {}).get("inline_keyboard") or () for b in row
                     if b.get("text") == "Open COIND")
    js.tap(lst, data)
    mid = next(m for m, x in js.sc.double.envoyes.items()
               if "COIND" in x["text"] and any(b.get("text") in ("Review Market", "Review order")
                                               for row in (x.get("reply_markup") or {}).get("inline_keyboard") or ()
                                               for b in row))
    return mid, js.sc.double.envoyes[mid], js.s.proposal(rid)


def test_approve_market_define_entry_and_reject_on_its_own_line(js):
    mid, card, p = _card(js)
    kb = card["reply_markup"]["inline_keyboard"]
    assert [[b["text"] for b in row] for row in kb] == [["Review Market", "Define Entry"], ["Reject"]]
    assert kb[0][0]["callback_data"] == callback_data(APPROUVER, p["nonce"])
    assert kb[1][0]["callback_data"] == callback_data(REFUSER, p["nonce"])
    from openinterests.research import recommendations_telegram as rt
    assert kb[0][1]["url"] == rt.page_of(p) + "#limit" and kb[0][1]["url"].startswith("http://dash/")
    assert "Entry <b>Market · max 3." in card["text"]


def test_approve_market_confirm_repeats_market_and_its_max(js):
    mid, card, p = _card(js)
    js.tap(mid, card["reply_markup"]["inline_keyboard"][0][0]["callback_data"])
    text = js.sc.double.envoyes[mid]["text"]
    assert "Entry <b>Market · max 3." in text and "Confirm" in text


def test_approve_market_is_market_whatever_limit_the_page_chose(js):
    from openinterests.research.momentum_breakout import record, trader
    rid = js.ids["immediate"]
    assert js.desk.press(rid, "entry_choose", value="Fib 50 %")["ok"]
    mid, card, p = _card(js)
    js.tap(mid, card["reply_markup"]["inline_keyboard"][0][0]["callback_data"])
    plan = trader._plan_of(js.sc.root, record.Store(js.sc.root), p, js.sc.t * 1000, at_send=False)
    r = json.loads(recs.path_of(js.sc.root, rid).read_text())
    assert plan["target"]["price"] == r["target"]["price"] and "limit_order" not in plan
    s = js.desk.state(rid)
    assert s["panel"] == "confirming" and "Limit" not in (s.get("card") or {}).get("entry", "")


def test_a_card_without_entries_to_choose_keeps_its_validated_buttons():
    assert [b["text"] for b in _clavier("n1", {"objective": "recommendation x · page http://dash/trade/X/1/"})
            ["inline_keyboard"][0]] == ["Review order", "Reject"]
    #: no page named, no Define Entry: never a button that opens nothing
    assert [b["text"] for b in _clavier("n1", {"objective": "recommendation x · entry chosen at the trade"})
            ["inline_keyboard"][0]] == ["Review order", "Reject"]


@pytest.mark.render
@pytest.mark.parametrize("width", [400, 1280])
@pytest.mark.journey
def test_define_entry_opens_the_page_on_limit_buy_its_menu_open(js, width):
    """End to end, in a browser: the card in the Telegram double, « Define Entry » followed, the page on Limit buy."""
    import os
    import playwright.sync_api as playwright
    from tests.journey_scene import serve
    from tests.test_entry_choice_page import _free, _shot
    _card(js)
    port, api = _free(), _free()
    server = serve(js, port, api)
    try:
        with playwright.sync_playwright() as pw:
            b = pw.chromium.launch(**({"executable_path": os.environ["OI_CHROMIUM"]} if os.environ.get("OI_CHROMIUM") else {}))
            p = b.new_page(viewport={"width": width, "height": 900})
            p.route("**/hyperliquid**", lambda r: r.fulfill(status=200, content_type="application/json", body="[]"))
            p.goto(f"http://127.0.0.1:{port}/scene/telegram")
            link = p.locator("a.u", has_text="Define Entry")
            assert link.count() == 1
            _shot(p, "b5-telegram-card", width)
            p.goto(link.get_attribute("href").replace("http://dash", f"http://127.0.0.1:{port}"))
            p.wait_for_selector("[data-entry-menu] .o")
            assert p.locator("[data-entry-side] button").nth(1).get_attribute("aria-pressed") == "true"
            assert p.locator("[data-entry-menu]").is_visible()
            _shot(p, "b5-define-entry-page", width)
            b.close()
    finally:
        server.shutdown()
