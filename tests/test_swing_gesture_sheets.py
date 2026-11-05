"""THE GESTURES' SHEETS — LOT 4 (swing trader experience mandate §1, 2bis, D2): on the page, Move stop, Move Target and
Reduce show their figures « after » before Confirm — the same words as the page —; Confirm within a minute writes the
request the trader checks again; a refused figure disables Confirm; Keep sends nothing."""
from __future__ import annotations

from decimal import Decimal as D

import pytest

from openinterests.research.machine.l4 import registry
from openinterests.research.momentum_breakout import moves as mv
from tests.momentum_v3_example import PID
from tests.test_momentum_testnet_trader import opened
from tests.test_momentum_web_decide import desk
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam


def requests(tn):
    got = registry.read(tn.sc.approval / mv.REQUESTS)
    return list(got.get("lines") or ())


def rows(st):
    return {r[0]: r[1] for r in st["move"]["rows"]}


def test_move_stop_shows_its_figures_after_then_confirm_asks_the_trader(tmp_path, sdk_types):
    tn = opened(tmp_path)
    tn.cycle()
    d = desk(tn)
    st = d.press(PID, "move_stop", value="3.30")["state"]
    got = rows(st)
    #: THE CHANGE AND ITS EFFECT ONLY (Vincent, 2026-10-18): the stop old → new, the result at the new stop from the entry
    assert st["move"]["refused"] is None and list(got) == ["Position", "Stop", "At the stop"]
    assert got["Position"] == "361 COINA · Long"
    assert got["Stop"] == "$3.1800 → $3.3000"
    assert got["At the stop"].replace("\u2060", "") == "−$54.15"          # 361 × (3.30 − 3.45)
    assert requests(tn) == []                                  # nothing asked before Confirm
    out = d.press(PID, "move_confirm")
    assert out["ok"] and [(l["event"], l["stop"]) for l in requests(tn)] == [(mv.STOP_MOVE, "3.30")]
    tn.cycle()
    assert sorted(D(str(o["trigger"])) for o in tn.book.resting.values() if o["trigger"] is not None) == [D("3.3")]


def test_a_refused_figure_disables_confirm_and_keep_sends_nothing(tmp_path, sdk_types):
    tn = opened(tmp_path)
    tn.cycle()
    d = desk(tn)
    st = d.press(PID, "move_stop", value="3.60")["state"]       # above the price: it would sell at once
    assert st["move"]["refused"] == "Wrong side of the price $3.4500"
    assert not d.press(PID, "move_confirm")["ok"] and requests(tn) == []
    d.press(PID, "move_target", value="3.90")
    assert d.press(PID, "move_keep")["ok"] and requests(tn) == []
    assert not d.press(PID, "move_confirm")["ok"]               # nothing pending any more


def test_reduce_by_a_quarter_shows_what_is_left_and_its_stop(tmp_path, sdk_types):
    tn = opened(tmp_path)
    tn.cycle()
    d = desk(tn)
    got = rows(d.press(PID, "reduce", value="0.25")["state"])
    #: ITS ESTIMATES TOO, as a close's part is this Reduce (UX-M2 validated, 2026-11-02: §0quinquies.9)
    assert list(got) == ["Position", "Reduce", "Left", "At the stop", "Est. net ≈", "Est. fees ≈"]
    assert got["Reduce"] == "90.25 COINA · 25%" and got["Left"] == "270.75 COINA"
    assert got["Est. net ≈"].endswith("· excl. funding")
    assert got["At the stop"].replace("\u2060", "") == "−$73.10"         # 270.75 × (3.18 − 3.45)
    assert d.press(PID, "move_confirm")["ok"] and requests(tn)[-1]["fraction"] == "0.25"


def test_a_confirm_after_a_minute_asks_nothing(tmp_path, sdk_types):
    tn = opened(tmp_path)
    tn.cycle()
    d = desk(tn)
    now = [1_000_000.0]
    d.clock = lambda: now[0]
    d.press(PID, "move_stop", value="3.30")
    now[0] += 61
    assert not d.press(PID, "move_confirm")["ok"] and requests(tn) == []


def test_this_trade_at_its_stop_from_its_limit():
    assert mv.this_trade(short=False, qty=361, limit="3.4569", stop="3.18") == D("-99.9609")
    assert mv.this_trade(short=True, qty=10, limit="50", stop="52") == D("-20")


def test_the_trade_card_reads_the_line_with_its_quote(tmp_path, sdk_types):
    from tests.test_momentum_testnet_trader import TN
    tn = TN(tmp_path)
    tn.notify()
    st = desk(tn).state(PID)
    #: NOTHING ELSE RESTS: the row would repeat Risk — none
    assert st["card"]["after"] == ""


def _desk(books, fail=()):
    """A desk reading `books` — {dex: (positions, orders)} —, a DEX in `fail` unread."""
    from types import SimpleNamespace

    def info(b):
        dex = b.get("dex", "")
        if dex in fail:
            raise OSError("Testnet unreachable")
        positions, orders = books.get(dex, ([], []))
        if b["type"] == "clearinghouseState":
            return {"withdrawable": "100", "assetPositions": [{"position": p} for p in positions]}
        return orders
    return SimpleNamespace(_account=lambda: "0xabc", clock=lambda: 1_000.0, service=SimpleNamespace(_testnet_info=info))


def _stop(coin, px, sz, kind="Stop Market"):
    return {"coin": coin, "isTrigger": True, "reduceOnly": True, "triggerPx": px, "sz": sz, "orderType": kind}


F, Q = {"initial_stop": "3.18", "direction": "long", "side": "long", "instrument": "COINA"}, \
    {"qty": "100", "limit_px": "3.45", "stop": "3.18"}                       # this trade at its stop: −27


def test_at_the_stops_after_counts_what_real_stops_cover_on_every_dex_and_says_what_is_not_covered():
    """REVIEW 2026-10-18, reproduced on synthetic books: a take-profit trigger is no stop; a stop for 2 of 10 counts for
    2; the xyz DEX is read too; a position without a stop or partly covered is said; unread is « Not read »."""
    from openinterests.research.momentum_breakout import web_decide
    after = lambda books, **kw: web_decide.stops_after(_desk(books, **kw), F, Q).replace("\u2060", "")  # noqa: E731
    pos = lambda coin, szi, px: {"coin": coin, "szi": szi, "entryPx": px}               # noqa: E731
    #: none other: nothing — Risk says this trade
    assert after({}) == ""
    #: a stop resting for the whole of B (−50), and xyz:TSLA's stop on its own DEX (+10, a gain protected)
    assert after({"": ([pos("B", "10", "100")], [_stop("B", "95", "10")]),
                  "xyz": ([pos("xyz:TSLA", "1", "200")], [_stop("xyz:TSLA", "210", "1")])}) == "−$67.00"
    #: a take-profit trigger alone is no stop: B without a stop, never a covered −0
    assert after({"": ([pos("B", "10", "100")], [_stop("B", "120", "10", "Take Profit Market")])}) == \
        "−$27.00 · 1 without a stop"
    #: a stop for 2 of 10 counts for 2 (−10), the rest said
    assert after({"": ([pos("B", "10", "100")], [_stop("B", "95", "2")])}) == "−$37.00 · 1 partly protected"
    #: a stop at the entry: a sum, never hidden
    assert after({"": ([pos("B", "10", "100")], [_stop("B", "100", "10")])}) == "−$27.00"
    #: one DEX unread: said
    assert after({"": ([pos("B", "10", "100")], [_stop("B", "95", "10")])}, fail=("xyz",)) == "Not read"


def test_positions_counts_the_same_way():
    from openinterests.research.momentum_breakout import trades
    p = {"size": D("10"), "entry": D("100")}
    assert trades.covered(p, [{"px": D("95"), "sz": D("2")}]) == (D("-10"), D("8"))
    assert trades.covered(p, []) == (D(0), D("10"))
    assert not trades.is_stop(_stop("B", "120", "10", "Take Profit Market")) and trades.is_stop(_stop("B", "95", "10"))


@pytest.mark.render
def test_an_empty_figure_has_no_row_in_a_browser():
    """Seen on the screens: the empty row stayed (a flex row ignores `hidden`) — the real panel, its state answered."""
    pytest.importorskip("playwright.sync_api")
    import json
    from playwright.sync_api import sync_playwright
    from openinterests.research.momentum_breakout import market, ui, web
    page_html = ('<!doctype html><html><head><meta charset="utf-8"><style>' + ui.CSS + market.CSS + '</style></head><body>'
                 '<div class="v6"><div class="tb"><div class="hr"><span>Risk</span><b data-q="risk">$99.96</b></div>'
                 '<div class="hr"><span>At the stops after</span><b class="oi-sk" aria-busy="true" data-q="after"></b></div>'
                 + web.decision_panel({"plan_id": "x"}) + '</div></div></body></html>')
    state = {"panel": "confirming", "card": {"risk": "$99.96", "after": ""}, "quote": {"id": "q"}}

    def answer(route):
        if "/api/state" in route.request.url:
            return route.fulfill(status=200, content_type="application/json", body=json.dumps(state))
        return route.fulfill(status=200, content_type="text/html", body=page_html)
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        page = b.new_page()
        page.route("http://desk.test/**", answer)
        page.goto("http://desk.test/trade/1/")
        page.wait_for_function("!document.querySelector('[data-q=after]').classList.contains('oi-sk')", timeout=5000)
        shown = page.evaluate("document.querySelector('[data-q=after]').closest('.hr').offsetParent !== null")
        b.close()
    assert shown is False


@pytest.mark.render
def test_a_confirmation_shows_the_gesture_alone_its_alerts_kept_and_the_card_comes_back():
    """REVIEW 2026-10-18: during a confirmation the card's rows step aside — an alert stays —, the gesture's rows show;
    without one, the card is whole."""
    pytest.importorskip("playwright.sync_api")
    import json
    from playwright.sync_api import sync_playwright
    from openinterests.research.momentum_breakout import market, ui, web
    page_html = ('<!doctype html><html><head><meta charset="utf-8"><style>' + ui.CSS + market.CSS + '</style></head><body>'
                 '<div class="v6"><div class="tb" data-kind="held"><div class="hr"><span>P&amp;L</span><b>$0.00</b></div>'
                 '<div class="hr"><span>To the stop</span><b><em class="amb">no stop resting</em></b></div>'
                 '<div class="bact">' + web.decision_panel({"plan_id": "x"}) + '</div></div></div></body></html>')
    sheet = {"kind": "stop", "value": "3.3", "refused": None,
             "rows": [["Position", "361 COINA · Long", ""], ["Stop", "$3.1800 → $3.3000", ""], ["At the stop", "−$54.15", "neg"]]}
    seen = {}
    for name, state in (("sheet", {"panel": "filled", "close": "open", "move": sheet}),
                        ("card", {"panel": "filled", "close": "open"})):
        def serving(state):
            def answer(route, _request=None):
                if "/api/state" in route.request.url:
                    return route.fulfill(status=200, content_type="application/json", body=json.dumps(state))
                return route.fulfill(status=200, content_type="text/html", body=page_html)
            return answer
        with sync_playwright() as pw:
            b = pw.chromium.launch()
            page = b.new_page()
            page.route("http://desk.test/**", serving(state))
            page.goto("http://desk.test/trade/1/")
            page.wait_for_function("document.querySelector('#oidecide button') !== null", timeout=5000)
            seen[name] = page.evaluate("""() => [...document.querySelectorAll('.tb .hr')].filter(r => r.offsetParent)
                                          .map(r => r.querySelector('span').textContent)""")
            b.close()
    assert seen["sheet"] == ["To the stop", "Position", "Stop", "At the stop"], seen
    assert seen["card"] == ["P&L", "To the stop"], seen
