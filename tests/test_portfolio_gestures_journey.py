"""THE ORDERS PORTFOLIO'S OWN PAGE SENDS (framing 107), at 1280 and 400: the served page over Hyperliquid's double
(`tests/test_orders_enable_journey.stack`), every press a real one, at the place it is seen. One press, one order, the one
the served page sent; a second press of the same finger, or a finger that aimed at what the page just replaced, sends
nothing; a price its order would refuse is not sent. And a page of another account is never drawn over this one's."""
from __future__ import annotations

import json
import re
from decimal import Decimal as D

import pytest

from tests.test_asset_page import browser  # noqa: F401
from tests.test_orders_enable_journey import stack  # noqa: F401
from tests.test_terminal_manage_journey import _clear_toasts, _free, _held, _lg, _surface, _toast, r8  # noqa: F401

pytestmark = [pytest.mark.render, pytest.mark.journey, pytest.mark.real_account]
WIDTHS = (1280, 400)


def _sent(stack):
    return [x["action"] for x in stack.hl.sent]


def _forget(stack):
    """What the desk answered kept no longer: the account's next read is now's."""
    with stack.desk.trading._lock:
        stack.desk.trading._given.clear()


def _again(p, stack):
    """The gesture before answered and read back: the next one's press is not its repeat."""
    _free(p)
    _clear_toasts(p)
    stack.hl.sent.clear()
    _forget(stack)


def _middle(p, sel):
    b = p.locator(sel).first.bounding_box()
    return b["x"] + b["width"] / 2, b["y"] + b["height"] / 2


def _four(p, stack):
    """Portfolio, four AVAX held: a quarter is above Hyperliquid's $10."""
    stack.hl.position = D("4")
    _forget(stack)
    line = _surface(p, stack, "portfolio")
    p.wait_for_function(f"document.querySelector({json.dumps(line)}).dataset.size === '4'", timeout=20000)
    return line



def _resting(stack, tpsl):
    return next(o for o in stack.hl.resting.values() if o.get("tpsl") == tpsl)


def _twin(stack, o, oid, **change):
    stack.hl.resting[oid] = dict(o, c="0x" + str(oid % 10) * 32, **change)


def _sizes(p, line, name):
    return p.locator(f'{line} [data-l="{name}"] .cvr').all_text_contents()


def _own(p, line, oid):
    """The button of the order `oid`, on its own line of the row; a phone's sheet opened first."""
    if p.evaluate("innerWidth") < 900 and not p.query_selector(f"{line}.open"):
        p.click(f"{line} .pf1")
        p.wait_for_timeout(400)
    p.click(f"""{line} [data-shown*='"oid": {oid},']:visible""")
    p.wait_for_selector(".pfw .prm:not([disabled])")


def _row(p, name):
    return " ".join(p.locator(".pfw .pwr", has=p.locator(f'.k:text-is("{name}")')).inner_text().split())


@pytest.mark.parametrize("width", WIDTHS)
def test_two_targets_at_one_price_are_two_orders_and_the_window_says_the_one_that_moves(stack, browser, width, r8):
    p = _held(stack, browser, width=width)
    tp = _resting(stack, "tp")
    tp.update(pos=False, sz="1.5")
    _twin(stack, tp, 9001, sz="0.5")
    line = _four(p, stack)
    assert _sizes(p, line, "Target") == ["1.5 AVAX", "0.5 AVAX"]
    if width < 900:                                                           # each on its line, over no other row
        p.click(line + " .pf1")
        box = lambda s: p.locator(f"{line} {s}").bounding_box()               # noqa: E731
        cell, rows = box('[data-l="Target"]'), box('[data-l="Target"] .lvs')
        assert rows["y"] >= cell["y"] and rows["y"] + rows["height"] <= cell["y"] + cell["height"]
        p.keyboard.press("Escape")
    _lg(p, line, "move_target")
    p.wait_for_selector(".pfw .pin")
    assert _row(p, "Size") == "Size 1.5 of 4 AVAX"
    now = p.inner_text(".pfw .lv .fg")
    assert D(now.strip("+$")) == (D("12") - D(p.get_attribute(line, "data-entry"))) * D("1.5")
    p.fill(".pfw .pin", "13")
    p.click(".pfw .pgo")
    _toast(p, "Target updated")
    (sent,) = _sent(stack)
    (mod,) = sent["modifies"]
    assert D(mod["order"]["s"]) == D("1.5")                                   # the size the window said
    #: BOTH SAID AFTER IT, each its price: never one moved said for two
    p.wait_for_function(f"(t => t.includes('$13.000') && t.includes('$12.000'))(document.querySelector({json.dumps(line)}).textContent)", timeout=20000)


@pytest.mark.parametrize("width", WIDTHS)
def test_a_stop_of_a_fixed_size_is_moved_at_its_size_as_any_other(stack, browser, width, r8):
    p = _held(stack, browser, width=width)
    _resting(stack, "sl").update(pos=False, sz="1")
    line = _four(p, stack)
    assert _sizes(p, line, "Stop") == ["1 AVAX"]
    _lg(p, line, "move_stop")
    p.wait_for_selector(".pfw .pin")
    assert _row(p, "Size") == "Size 1 of 4 AVAX"
    entry = D(p.get_attribute(line, "data-entry"))
    p.fill(".pfw .pin", "10.2")
    p.wait_for_function("document.querySelector('.pfw .lv .fg s')", timeout=5000)
    assert [D(x.strip().replace("−$", "-").replace("+$", "")) for x in p.locator(".pfw .lv .fg .hat").all_text_contents()] == [
        D("10") - entry, D("10.2") - entry]                                  # on its one AVAX, never on the four
    p.click(".pfw .pgo")
    _toast(p, "Stop updated")
    (sent,) = _sent(stack)
    (mod,) = sent["modifies"]
    assert D(mod["order"]["s"]) == 1 and mod["order"]["t"]["trigger"]["triggerPx"] == "10.2"


@pytest.mark.parametrize("width", WIDTHS)
def test_each_of_two_stops_is_moved_and_removed_from_its_own_line(stack, browser, width, r8):
    """Four AVAX, a stop of two and one of one: each line's own button opens the window on its order, sent by its own id."""
    p = _held(stack, browser, width=width)
    sl = _resting(stack, "sl")
    sl.update(pos=False, sz="2")
    first = next(i for i, o in stack.hl.resting.items() if o is sl)
    _twin(stack, sl, 9001, sz="1", px="9.5")
    line = _four(p, stack)
    assert _sizes(p, line, "Stop") == ["2 AVAX", "1 AVAX"]
    if width < 900:                                                          # each button a finger's, over no other
        p.click(line + " .pf1")
        p.wait_for_timeout(400)
        a, b = (p.locator(f'{line} [data-lg="move_stop"]').nth(i).bounding_box() for i in (0, 1))
        assert a["y"] + a["height"] + 8 <= b["y"]
        p.keyboard.press("Escape")
    _own(p, line, 9001)
    assert _row(p, "Size") == "Size 1 of 4 AVAX" and p.input_value(".pfw .pin") == "9.5000"
    p.fill(".pfw .pin", "9.8")
    p.click(".pfw .pgo")
    _toast(p, "Stop updated")
    (sent,) = _sent(stack)
    (mod,) = sent["modifies"]
    assert (mod["oid"], D(mod["order"]["s"]), mod["order"]["t"]["trigger"]["triggerPx"]) == (9001, 1, "9.8")
    assert D(stack.hl.resting[first]["px"]) == 10
    p.wait_for_function(f"(t => t.includes('$10.000') && t.includes('$9.8000'))(document.querySelector({json.dumps(line)}).textContent)",
                        timeout=20000)
    _again(p, stack)
    moved = next(i for i, o in stack.hl.resting.items() if D(o["px"]) == D("9.8"))
    _own(p, line, moved)
    p.click(".pfw .prm")
    _toast(p, "Stop removed")
    assert [x["cancels"][0]["o"] for x in _sent(stack)] == [moved] and first in stack.hl.resting


@pytest.mark.parametrize("width", WIDTHS)
def test_the_window_of_one_of_two_stops_gone_elsewhere_never_acts_on_the_other(stack, browser, width, r8):
    p = _held(stack, browser, width=width)
    sl = _resting(stack, "sl")
    sl.update(pos=False, sz="2")
    _twin(stack, sl, 9001, sz="1", px="9.5")
    _twin(stack, sl, 9002, sz="1", px="9.4")
    line = _four(p, stack)
    _own(p, line, 9001)
    p.fill(".pfw .pin", "9.8")
    del stack.hl.resting[9001]
    _forget(stack)
    p.evaluate("void window.oiAccountRead()")
    p.wait_for_selector(".pfw .phold:not([hidden])", timeout=15000)
    assert "No longer available" in p.inner_text(".pfw .phold") and p.is_disabled(".pfw .pgo") and stack.hl.sent == []


@pytest.mark.parametrize("width", WIDTHS)
def test_a_stop_limit_is_read_and_removed_never_offered_to_move(stack, browser, width, r8):
    p = _held(stack, browser, width=width)
    _resting(stack, "sl").update(pos=False, sz="1", lim="9.9")
    line = _four(p, stack)
    assert _sizes(p, line, "Stop") == ["1 AVAX"]
    _lg(p, line, "move_stop")
    p.wait_for_selector(".pfw .prm:not([disabled])")
    assert _row(p, "Size") == "Size 1 of 4 AVAX" and _row(p, "Stop").endswith("$10.000")
    assert not p.is_visible(".pfw .pgo") and not p.is_visible(".pfw .pin") and not p.is_visible(".pfw .plv")
    p.keyboard.press("Enter")
    p.wait_for_timeout(300)
    assert stack.hl.sent == []
    if p.query_selector(".pfw") is None:                                      # Enter on « Keep » closed it
        _lg(p, line, "move_stop")
        p.wait_for_selector(".pfw .prm:not([disabled])")
    p.click(".pfw .prm")
    _toast(p, "Stop removed")
    assert [x["type"] for x in _sent(stack)] == ["cancel"] and not [o for o in stack.hl.resting.values() if o.get("tpsl") == "sl"]


@pytest.mark.parametrize("width", WIDTHS)
def test_a_fixed_stop_beside_the_position_s_the_window_says_the_one_that_moves(stack, browser, width, r8):
    p = _held(stack, browser, width=width)
    #: listed first, its id the lower
    _twin(stack, _resting(stack, "sl"), 1, pos=False, sz="1", px="9.9")
    line = _four(p, stack)
    assert _sizes(p, line, "Stop") == ["4 AVAX", "1 AVAX"]
    _lg(p, line, "move_stop")
    p.wait_for_selector(".pfw .pin")
    assert p.input_value(".pfw .pin") == "10.000" and p.locator('.pfw .k:text-is("Size")').count() == 0
    p.fill(".pfw .pin", "10.2")
    p.click(".pfw .pgo")
    _toast(p, "Stop updated")
    (sent,) = _sent(stack)
    (mod,) = sent["modifies"]
    assert mod["oid"] != 1 and D(mod["order"]["s"]) == 0 and D(stack.hl.resting[1]["px"]) == D("9.9")
    _again(p, stack)
    _own(p, line, 1)                                                         # the fixed one, from its own line
    assert _row(p, "Size") == "Size 1 of 4 AVAX" and p.input_value(".pfw .pin") == "9.9000"


@pytest.mark.parametrize("width", WIDTHS)
def test_every_gesture_of_a_position_sends_its_one_order_and_the_line_says_it(stack, browser, width, r8):
    p = _held(stack, browser, width=width)
    line = _four(p, stack)

    def says(text):
        p.wait_for_function(f"(t => {{ const l = document.querySelector({json.dumps(line)});"
                            f" return l && l.textContent.indexOf(t) >= 0; }})({json.dumps(text)})", timeout=20000)

    def move(lg, price, toast, kind, seen):
        _lg(p, line, lg)
        p.wait_for_selector(".pm .pin")
        p.fill(".pm .pin", price)
        p.click(".pm .pgo")
        _toast(p, toast)
        (sent,) = _sent(stack)
        assert sent["type"] == kind, (lg, sent)
        order = sent["modifies"][0]["order"] if kind == "batchModify" else sent["orders"][0]
        assert order["r"] and D(order["t"]["trigger"]["triggerPx"]) == D(price.replace(",", ".")), (lg, sent)
        says(seen)
        _again(p, stack)

    def remove(lg, word, toast, then):
        _lg(p, line, lg)
        p.wait_for_selector(".pm .prm:not([disabled])")
        assert p.inner_text(".pm .prm") == word
        p.click(".pm .prm")
        _toast(p, toast)
        assert [x["type"] for x in _sent(stack)] == ["cancel"]
        p.wait_for_selector(f'{line} [data-lg="{then}"]', state="attached", timeout=20000)
        _again(p, stack)
    move("move_stop", "10,2", "Stop updated", "batchModify", "$10.200")
    move("move_target", "13", "Target updated", "batchModify", "$13.000")
    remove("move_stop", "Remove stop", "Stop removed", "stop")
    move("stop", "9,5", "Stop set", "order", "$9.500")
    remove("move_target", "Remove Target", "Target removed", "target")
    move("target", "12,5", "Target set", "order", "$12.500")
    _lg(p, line, "reduce")
    p.click('.wz .wzp [data-v="0.25"]')
    p.click(".wz .wzf .go")
    assert p.inner_text(".wz [data-oi-reduce]") == "Reduce 25%"
    p.click(".wz [data-oi-reduce]")
    _toast(p, "Reduced")
    (sent,) = _sent(stack)
    assert sent["type"] == "order" and D(sent["orders"][0]["s"]) == 1 and sent["orders"][0]["r"] and stack.hl.position == 3
    _again(p, stack)
    p.wait_for_function(f"document.querySelector({json.dumps(line)}).dataset.size === '3'", timeout=20000)
    _lg(p, line, "close")
    p.click(".wz .cl")
    _toast(p, "Closed")
    assert stack.hl.position == 0
    p.wait_for_selector('.posx>[data-ptab="pos"] .pfnone', timeout=20000)
    assert not p.query_selector(line) and not p.query_selector(".pfscrim:not(.calm)")
    assert p.locator(".pfnone:visible").first.inner_text() == "No open positions"


@pytest.mark.parametrize("width", WIDTHS)
def test_a_second_press_of_the_same_finger_sends_nothing_more(stack, browser, width):
    """Each window takes the place of what opened it: a press where its confirm is drawn, the instant it is, is not one; a
    confirm pressed twice sends one order. On a phone, no place of the sheet takes the second tap of the row's."""
    p = _held(stack, browser, width=width)
    line = _four(p, stack)
    if width < 900:
        p.click(f"{line} .pf1")
        p.wait_for_timeout(400)
        places = [_middle(p, f'{line} .pfd [data-lg="{lg}"]:visible') for lg in ("move_stop", "move_target", "reduce", "close")]
        p.keyboard.press("Escape")
        for x, y in places:
            p.evaluate(f"document.querySelector({json.dumps(line + ' .pf1')}).click()")
            p.mouse.click(x, y)
            assert p.query_selector(f"{line}.open") and not p.query_selector(".pm,.wz"), (x, y)
            p.keyboard.press("Escape")
            p.wait_for_selector(f"{line}.open", state="detached", timeout=2000)
    _lg(p, line, "close")
    p.mouse.click(*_middle(p, ".wz .cl"))
    assert p.query_selector(".wz .cl") and stack.hl.sent == []
    p.click(".wz .no")
    _lg(p, line, "reduce")
    p.click(".wz .wzf .go")
    p.mouse.click(*_middle(p, ".wz [data-oi-reduce]"))
    assert p.query_selector(".wz [data-oi-reduce]") and stack.hl.sent == [] and stack.hl.position == 4
    p.wait_for_selector(".wz [data-oi-reduce]:not([disabled])")
    x, y = _middle(p, ".wz [data-oi-reduce]")
    p.mouse.dblclick(x, y)                                      # on a phone the bottom bar lies under it
    _toast(p, "Reduced")
    assert p.evaluate("location.pathname") == "/portfolio/"
    _free(p)
    assert len(_sent(stack)) == 1 and stack.hl.position == 2


LEVELS = {"price": "10.605", "ref": "10.605", "dir": "long", "entry": [], "moves": [],
          "stop": [{"price": "10.1", "label": "EMA 20", "name": "EMA 20", "words": "EMA 20", "why": None},
                   {"price": "11", "label": "Weekly Open", "name": "Weekly Open", "words": "Weekly Open", "why": "above the price"}],
          "target": [{"price": "11", "label": "Weekly Open", "name": "Weekly Open", "words": "Weekly Open", "why": None}]}


@pytest.mark.parametrize("width", WIDTHS)
def test_a_price_past_the_mark_is_said_and_the_server_refuses_it_a_proposed_level_fills_the_price(stack, browser, width):
    p = _held(stack, browser, width=width)
    p.route("**/api/strategies/assisted", lambda r: r.fulfill(status=200, content_type="application/json", body=json.dumps(LEVELS)))
    line = _surface(p, stack, "portfolio")
    _lg(p, line, "move_stop")
    p.wait_for_selector(".pm .pin")

    def go():
        return p.evaluate("(b => [Math.round(b.getBoundingClientRect().top), b.disabled])(document.querySelector('.pm .pgo'))")
    top, off = go()
    assert off                                                  # its stop as held: nothing to send
    p.fill(".pm .pin", "11,5")                                  # a long's stop above the mark
    p.wait_for_function("document.querySelector('.pm .psay').textContent === 'Stop above the mark'", timeout=5000)
    assert go() == [top, False]                                 # a word, never a lock: the server judges
    p.click(".pm .pgo")
    _toast(p, "Wrong side of the price")
    _again(p, stack)
    _lg(p, line, "move_stop")
    p.wait_for_selector(".pm .pin")
    p.click(".pm .plv")
    p.wait_for_selector(".pm .lvl .o.lv", timeout=10000)
    assert [x.inner_text() for x in p.locator(".pm .lvl .o.lv:not(.off) > span").all()] == ["EMA 20"]
    p.click(".pm .lvl .o.lv:not(.off)")
    assert p.input_value(".pm .pin") == "10.100" and go()[1] is False
    p.click(".pm .pgo")
    _toast(p, "Stop updated")
    (sent,) = _sent(stack)
    assert sent["modifies"][0]["order"]["t"]["trigger"]["triggerPx"] == "10.1"


@pytest.mark.parametrize("width", WIDTHS)
def test_the_position_changed_elsewhere_holds_its_window_until_checked_again(stack, browser, width):
    """Its size changed at Hyperliquid while its window is open: said at the place kept for it, Confirm held, its draft kept,
    nothing moved; « Check again » opens the window on the position as it is now."""
    p = _held(stack, browser, width=width)
    line = _surface(p, stack, "portfolio")
    _lg(p, line, "move_stop")
    p.wait_for_selector(".pm .pin")
    p.fill(".pm .pin", "10,2")
    top = p.locator(".pm .pgo").bounding_box()["y"]
    stack.hl.position = D("4")
    _forget(stack)
    p.evaluate("window.oiAccountRead()")
    p.wait_for_selector(".pm .phold:not([hidden]) .pag:visible", timeout=15000)
    assert p.is_disabled(".pm .pgo") and p.input_value(".pm .pin") == "10,2"
    assert p.locator(".pm .pgo").bounding_box()["y"] == top
    p.click(".pm .pag")
    p.wait_for_function("(() => { const m = document.querySelector('.pm'); return m && m.querySelector('.phold').hidden; })()",
                        timeout=10000)
    assert stack.hl.sent == []


def test_a_page_of_another_account_is_never_drawn_over_this_one_s(stack, browser):
    """Isolation of the accounts: Portfolio served again under another session, the minute's refresh does not put it in
    place (`oiInPlace`): the page reloads whole, its account's part asked again. This account's own page is put in place."""
    p = _held(stack, browser)
    _surface(p, stack, "portfolio")
    ask = """(who) => fetch(location.href, {cache: 'no-store'}).then(r => r.text()).then(t => {
      const d = new DOMParser().parseFromString(who ? t.replace(/data-copy="0x[^"]*"/g, 'data-copy="' + who + '"') : t, 'text/html');
      return window.oiInPlace(d.querySelector('.page')); })"""
    assert p.evaluate(ask, None) is True
    assert p.evaluate(ask, "0x" + "7b" * 20) is False


def test_the_minute_s_new_page_keeps_the_open_position_the_period_and_the_tab(stack, browser):
    """A phone, a position's sheet open under the finger: the account read again draws its line anew, the sheet still open,
    and the minute's new page waits for it. Closed, the new page is put in place, never a reload: the period and the tab
    chosen stay."""
    p = _held(stack, browser, width=400)
    fresh = []

    def served(route):
        if route.request.resource_type != "fetch":
            return route.continue_()
        fresh.append(1)
        got = route.fetch()
        route.fulfill(response=got, body=got.text().replace('<div class="pfh">', f'<div class="pfh" data-new="{len(fresh)}">'))
    p.route(stack.origin + "/portfolio/*", served)
    p.add_init_script("const wait = window.setTimeout; window.setTimeout = (f, ms, ...a) => wait(f, ms === 60000 ? 1000 : ms, ...a);")
    line = _surface(p, stack, "portfolio")
    p.evaluate("window.sameDocument = true")
    p.click(".pper [data-c=month]")
    p.click(line + " .pf1")
    p.wait_for_selector(line + ".open .pfd")
    _forget(stack)
    p.evaluate("s => { document.querySelector(s).dataset.old = '1'; window.oiAccountRead(); }", line)
    p.wait_for_function("s => { const l = document.querySelector(s); return l && !l.dataset.old && l.classList.contains('open'); }",
                        arg=line, timeout=15000)
    seen = len(fresh)
    p.wait_for_timeout(2500)
    assert len(fresh) == seen and p.query_selector(line + ".open")
    p.keyboard.press("Escape")
    p.click('[data-tabs="ptab"] [data-t="ord"]')
    p.wait_for_selector(".pfh[data-new]", timeout=15000)
    assert p.evaluate("[window.sameDocument, document.documentElement.dataset.period]") == [True, "month"]
    assert p.get_attribute('[data-tabs="ptab"] [data-t="ord"]', "aria-selected") == "true" and p.is_visible('.posx > [data-ptab="ord"]')


OTHER = "0x" + "7b" * 20
#: ANOTHER TAB OF THE SAME BROWSER SIGNS IN AS `B`: this one's cookie is B's from now on, its page still the first account's
SIGN_IN = """async B => {
  const post = (u, b) => fetch(u, {method: 'POST', headers: {'Content-Type': 'application/json', 'X-OI-Decide': '1'}, body: JSON.stringify(b)});
  const c = await (await post('/api/account/challenge', {address: B, chainId: 1})).json();
  return (await post('/api/account/verify', {message: c.message, signature: await window.oiFakeSign(c.message, B)})).status; }"""


@pytest.mark.parametrize("width", WIDTHS)
def test_another_account_s_lines_are_never_drawn_in_this_page_nor_acted_on_from_it(stack, browser, width):
    """The session became another account's in another tab, this page's position under the finger: a press of it leaves
    nothing at Hyperliquid (the server compares the account the page says, 409); the lines answered say whose they are:
    none drawn, every sheet and window closed, the page read anew as the account now signed in."""
    p = _held(stack, browser, width=width)
    line = _four(p, stack)
    _lg(p, line, "close")
    p.wait_for_selector(".wz .cl:not([disabled])")
    asked = []
    p.on("response", lambda r: asked.append((r.url.rsplit("/", 1)[-1], r.status)) if "/api/orders/" in r.url else None)
    p.add_init_script("""(() => { const t = setInterval(() => { const a = window.oiDrawnFor && window.oiDrawnFor();
      if (a && window === window.top) { sessionStorage.setItem('readFor', a.toLowerCase()); clearInterval(t); } }, 5); })()""")
    p.evaluate("window.firstDocument = true")
    assert p.evaluate(SIGN_IN, OTHER) == 200
    _forget(stack)
    from playwright.sync_api import Error as PlaywrightError
    #: THE PRESS AND THE PAGE'S OWN READ OF THE ACCOUNT RACE (full proof 51132800345, diagnosed by session 107): read
    #: first, the window closed and the page read anew, the button gone — the assertions below admit both orders
    try:
        p.click(".wz .cl", timeout=3000)
    except PlaywrightError:                              # the page read the account by itself first: closed, read anew
        pass
    p.wait_for_function("!window.firstDocument", timeout=20000)                   # its end reads the account: another's
    p.wait_for_selector(".pfp", timeout=20000)
    assert stack.hl.sent == [] and stack.hl.position == 4
    assert not p.query_selector(".wz,.pm,.pfscrim,.pfrow.open")
    assert [s for u, s in asked if u in ("prepare", "relay")] in ([], [409])
    #: WHOSE IT WAS READ ANEW, kept as soon as it says it: this browser's wallet still on the first account, its watch closes
    #: the session a second later, as it should (`app.wallet.watch`), and the page says no account any more
    p.wait_for_function("sessionStorage.getItem('readFor')", timeout=20000)
    assert p.evaluate("sessionStorage.getItem('readFor')") == OTHER


@pytest.mark.parametrize("width", WIDTHS)
def test_a_press_under_which_another_account_signs_in_is_refused_by_the_server(stack, browser, width):
    """THE SERVER'S OWN REFUSAL, PROVEN (the test above stops before it: the key check, read anew at the press, finds none
    for the other account). The press's key checked, its preparation on its way, the session becomes the other's: 409, the
    page being the first account's; nothing at Hyperliquid. The page's reads of the account are held until then, then let
    go: read anew as the other's."""
    from playwright.sync_api import Error as PlaywrightError
    READS, PREPARE = re.compile(r"/api/(orders/nostop|account/(part|me))"), "**/api/orders/prepare"
    p = _held(stack, browser, width=width)
    flying, reads, press, asked = set(), [], [], []
    p.on("request", lambda r: flying.add(r) if READS.search(r.url) else None)
    for end in ("requestfinished", "requestfailed"):
        p.on(end, lambda r: flying.discard(r))
    p.on("request", lambda r: asked.append(r.url.rsplit("/", 1)[-1]) if r.url.endswith(("/prepare", "/relay")) else None)
    line = _four(p, stack)
    _lg(p, line, "close")
    p.wait_for_selector(".wz .cl:not([disabled])")

    def until(done, what):
        for _ in range(400):
            if done():
                return
            p.wait_for_timeout(50)
        raise AssertionError(what)
    p.route(READS, lambda r: reads.append(r))
    p.route(PREPARE, lambda r: press.append(r))
    until(lambda: not flying - {r.request for r in reads}, "a read asked before the hold never answered")
    p.add_init_script("""(() => { const t = setInterval(() => { const a = window.oiDrawnFor && window.oiDrawnFor();
      if (a && window === window.top) { sessionStorage.setItem('readFor', a.toLowerCase()); clearInterval(t); } }, 5); })()""")
    p.evaluate("window.firstDocument = true")
    try:
        p.click(".wz .cl")
        until(lambda: press, "the press never prepared")
        assert p.evaluate(SIGN_IN, OTHER) == 200
        _forget(stack)
        p.unroute(PREPARE)
        with p.expect_response(PREPARE) as got:
            press[0].continue_()
        #: REFUSED FOR THE ACCOUNT, never for want of a key (« Enable trading. », a 409 too)
        assert (got.value.status, got.value.json()) == (409, {"say": "Not available for this account."})
        assert p.evaluate("window.firstDocument") and stack.hl.sent == [] and stack.hl.position == 4
        until(lambda: reads, "its end never read the account")
        assert asked == ["prepare"]
    finally:
        p.unroute(READS)
        for r in reads:
            try:
                r.continue_()
            except PlaywrightError:                         # given up by the page meanwhile
                pass
    p.wait_for_function("!window.firstDocument", timeout=20000)
    #: WHOSE IT WAS READ ANEW, kept as soon as it says it: this browser's wallet still on the first account, its watch closes
    #: the session a second later, as it should (`app.wallet.watch`), and the page says no account any more
    p.wait_for_function("o => sessionStorage.getItem('readFor') === o", arg=OTHER, timeout=20000)
    assert not p.query_selector(".wz,.pm,.pfscrim,.pfrow.open") and stack.hl.sent == [] and stack.hl.position == 4


def test_a_sheet_open_while_another_account_signs_in_closes_and_the_page_is_read_anew(stack, browser):
    p = _held(stack, browser, width=400)
    line = _four(p, stack)
    p.click(line + " .pf1")
    p.wait_for_selector(line + ".open")
    assert " ".join(p.get_attribute(line + " .pfd", "aria-label").split()) == "AVAX Long"
    p.evaluate("""() => { window.firstDocument = true; window.drawnOver = 0;
      const d = window.oiAccountDraw; window.oiAccountDraw = a => { sessionStorage.setItem('drawn', JSON.stringify(a)); return d(a); }; }""")
    p.wait_for_function("window.oiWallet", timeout=10000)                 # the wallet's own first look at the session, done
    p.wait_for_timeout(1500)
    assert p.evaluate(SIGN_IN, OTHER) == 200
    _forget(stack)
    p.evaluate("window.oiAccountRead()")
    p.wait_for_function("!window.firstDocument", timeout=20000)
    p.wait_for_selector(".pfp", timeout=20000)
    assert p.evaluate("sessionStorage.getItem('drawn')") is None and not p.query_selector(".pfrow.open,.pfscrim")


@pytest.mark.parametrize("width", WIDTHS)
def test_every_window_that_can_send_names_its_market_with_its_dex(stack, browser, width):
    p = _held(stack, browser, width=width)
    line = _four(p, stack)
    #: THE SAME LINE AS A BUILDER'S DEX'S NAMESAKE: what the served row says of it (`account_bar.pf_row`)
    p.route("**/api/orders/nostop*", lambda r: r.abort())
    p.evaluate("""s => { const L = document.querySelector(s); L.dataset.coin = 'xyz:AVAX';
      L.querySelector('h2').children[0].insertAdjacentHTML('afterend', '<span class="dex">xyz</span>'); }""", line)
    line = '.posx .apr[data-coin="xyz:AVAX"]'
    for lg, window, title in (("move_stop", ".pm", "AVAX xyz Long"), ("move_target", ".pm", "AVAX xyz Long"),
                              ("reduce", ".wz", "Reduce AVAX xyz"), ("close", ".wz", "Close position AVAX xyz")):
        _lg(p, line, lg)
        p.wait_for_selector(window + " h3")
        assert " ".join(p.inner_text(window + " h3").split()) == title, lg
        assert p.inner_text(window + " h3 .dex") == "xyz"
        p.wait_for_timeout(500)
        p.click(f"{window} :is(.pno,.no)")
        p.wait_for_selector(".pfscrim.calm", state="detached")


def test_a_mark_no_longer_streamed_says_so_in_the_price_window(stack, browser):
    p = _held(stack, browser)
    line = _surface(p, stack, "portfolio")
    _lg(p, line, "move_stop")
    p.wait_for_selector(".pm .mkp")
    assert p.inner_text(".pm .mkp").startswith("$") and p.text_content(".pm .lt") == ""
    p.evaluate("(() => { const now = Date.now; Date.now = () => now() + 60000; })()")
    p.wait_for_function("document.querySelector('.pm .lt').textContent === 'Data delayed'", timeout=8000)


def test_a_read_without_a_mark_never_makes_the_opening_s_mark_new_one_with_it_does(stack, browser):
    """No stream: the window rests on the mark of its opening, whose own age counts; a later read's mark replaces it."""
    p = _held(stack, browser)
    line = _surface(p, stack, "portfolio")
    p.route("**/api/orders/nostop*", lambda r: r.abort())
    p.evaluate("""() => { window.addEventListener('oi-mid', e => e.stopImmediatePropagation(), true);
      window.lines = mark => { const T = document.querySelector('.posx>[data-ptab="pos"]'), t = document.createElement('template');
        t.innerHTML = (T.querySelector('.pfpt') || T).outerHTML; const R = t.content.querySelector('.pfrow');
        if (mark) R.dataset.mark = mark; else R.removeAttribute('data-mark');
        window.oiAccountDraw({n: 1, k: 1, bar: '', list: '', tab: '', pf: t.innerHTML}); }; }""")
    _lg(p, line, "move_stop")
    p.wait_for_selector(".pm .mkp")
    p.evaluate("(() => { const now = Date.now; Date.now = () => now() + 60000; })()")
    p.evaluate("window.lines(null)")
    p.wait_for_function("document.querySelector('.pm .lt').textContent === 'Data delayed'", timeout=8000)
    p.evaluate("window.lines('10.77')")
    p.wait_for_function("document.querySelector('.pm .mkp').textContent.indexOf('10.77') >= 0", timeout=8000)
    assert p.text_content(".pm .lt") == ""


@pytest.mark.parametrize("width", WIDTHS)
@pytest.mark.parametrize("lg", ["close", "reduce"])
def test_a_review_whose_position_is_gone_leaves_nothing_under_the_finger(stack, browser, width, lg):
    p = _held(stack, browser, width=width)
    line = _four(p, stack)
    _lg(p, line, lg)
    x, y = _middle(p, ".wz .wzf :is(.cl,.go)")
    p.evaluate("""() => { window.took = []; document.addEventListener('click', e => window.took.push(e.target.className), true);
      window.calm = null; new MutationObserver(() => { if (window.calm === null && !document.querySelector('.wz'))
        window.calm = !!document.querySelector('.pfscrim.calm'); }).observe(document.body, {childList: true}); }""")
    stack.hl.position = D("0")
    _forget(stack)
    p.evaluate("void window.oiAccountRead()")
    p.wait_for_function("window.calm !== null", timeout=15000)
    p.mouse.click(x, y)                                                       # aimed at Confirm, the review just gone
    assert p.evaluate("window.calm") and p.evaluate("window.took") == ["pfscrim calm"] and stack.hl.sent == []


def test_a_press_the_page_ignores_leaves_the_sheet_and_a_position_gone_closes_it_under_the_calm(stack, browser):
    p = _held(stack, browser, width=400)
    line = _four(p, stack)
    p.click(line + " .pf1")
    p.wait_for_timeout(400)
    p.evaluate("document.documentElement.setAttribute('data-oi-gesture', 'BTC')")         # another line's gesture runs
    p.wait_for_selector(line + ' .pfd [data-lg="reduce"][disabled]', state="attached")
    p.mouse.click(*_middle(p, line + ' .pfd [data-lg="reduce"]:visible'))
    p.wait_for_timeout(100)
    assert p.query_selector(line + ".open") and not p.query_selector(".wz")
    p.evaluate("document.documentElement.removeAttribute('data-oi-gesture')")
    p.wait_for_selector(line + '.open .pfd [data-lg="reduce"][disabled]', state="detached")       # its end gives them back
    stack.hl.position = D("0")
    _forget(stack)
    p.evaluate("""() => { window.calm = 0; new MutationObserver(() => { if (document.querySelector('.pfscrim.calm')) window.calm = 1; })
      .observe(document.body, {childList: true}); return window.oiAccountRead(); }""")
    p.wait_for_function("!document.querySelector('.pfrow.open')", timeout=15000)
    assert p.evaluate("window.calm") == 1


@pytest.mark.parametrize("lost", ["signer", "relay"])
@pytest.mark.parametrize("width", WIDTHS)
def test_a_gesture_never_answered_is_never_given_a_second_one_whatever_the_time(stack, browser, width, lost):
    """No timer ends a gesture on the page's side: the signer's frame never loaded, or the order sent and its answer lost,
    an hour later a second press still sends nothing; a phone's sheet opens to be read, its orders held; the page loaded
    again shows what the server holds, its gestures back."""
    p = _held(stack, browser, width=width)
    line = _four(p, stack)
    relayed = []
    if lost == "signer":
        origin = p.evaluate("fetch('/api/orders/agent').then(r => r.json()).then(j => j.signer)")
        p.reload()
        p.wait_for_selector(line)
        p.route(origin + "/**", lambda r: None)                                              # asked, never answered
    else:
        p.route("**/api/orders/relay", lambda r: relayed.append(r.fetch().status))                 # sent, its answer lost
    p.clock.install()
    _lg(p, line, "close")
    p.click(".wz .cl")
    p.wait_for_function("document.documentElement.hasAttribute('data-oi-gesture')")
    for _ in range(100):
        if lost == "signer" or relayed:
            break
        p.wait_for_timeout(100)
    held = 4 if lost == "signer" else 0
    assert stack.hl.position == held and relayed == ([] if lost == "signer" else [200])
    sent = len(stack.hl.sent)
    for _ in range(4):
        p.clock.fast_forward(15 * 60 * 1000)
        p.wait_for_timeout(300)
        assert p.evaluate("document.documentElement.hasAttribute('data-oi-gesture')")
        if width < 900:
            p.click(line + " .pf1")
            p.wait_for_selector(line + ".open")
            p.wait_for_timeout(400)
            buttons = p.locator(line + " .pfd [data-lg]")
            assert buttons.count() and all(buttons.nth(i).is_disabled() for i in range(buttons.count()))
            p.mouse.click(*_middle(p, line + ' .pfd [data-lg="close"]:visible'))
            assert p.query_selector(line + ".open")
            p.keyboard.press("Escape")
        else:
            p.evaluate("s => document.querySelectorAll(s + ' [data-lg]').forEach(b => b.click())", line)
        assert not p.query_selector(".wz,.pm") and len(stack.hl.sent) == sent
    p.unroute_all()
    p.reload()
    if lost == "signer":
        p.wait_for_selector(line + ' [data-lg="close"]:not([disabled])', state="attached", timeout=20000)
    else:
        p.wait_for_selector('.posx>[data-ptab="pos"] .pfnone', timeout=20000)
        assert not p.query_selector(line)
    assert len(stack.hl.sent) == sent and not p.evaluate("document.documentElement.hasAttribute('data-oi-gesture')")
