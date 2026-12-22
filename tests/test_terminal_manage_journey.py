"""A POSITION MANAGED WHERE IT IS SEEN, IN THE BROWSER (framing 74, the trading screen, lot 3, « gérer en place »; Vincent,
2026-11-27 « ok » on the decision page v3) — the stack of the signed scenes (`tests/test_orders_enable_journey.stack`)
over Hyperliquid's double.

Criterion 7: for one position and one input, Move stop, Move Target, Reduce and Close pressed on the block, on the
Positions tab of its own page and of another market's, and on Portfolio's Positions tab, PREPARE THE SAME ACTION (each
`/api/orders/prepare` the page sends, its press id aside) — the price window the block's, its preview on the chart only
for the asset shown. Set stop and Move Target from a line, end to end: signed, said, the line read again. Criterion 8:
the line never moves. Criterion 9: two gestures on two surfaces, one goes; the top bar's list open, the position closed
elsewhere — its line gone at the list's read; that read failing, the list greyed. THE TOP BAR'S LIST CARRIES NO GESTURE
SINCE FRAMING 88, C21 (Vincent, 2026-12-08: « Il y a juste besoin d'avoir un lien rapide »): each line its asset's
page."""
from __future__ import annotations

import json
import time
from decimal import Decimal as D

import pytest

from tests.test_asset_page import browser  # noqa: F401
from tests.test_orders_enable_journey import GO, INFO, PLACE, _head, _trading, stack  # noqa: F401

pytestmark = [pytest.mark.render, pytest.mark.journey, pytest.mark.real_account]

LINE = {"tab": '.bpanel[data-panel="Positions"] .apr[data-coin="AVAX"]', "list": '.cpop[data-of="oipos"] .apl[data-coin="AVAX"]'}
#: PORTFOLIO'S POSITIONS TAB, THE ACCOUNT'S LINES (framing 74, §4.3)
PF = '.posx>[data-ptab="pos"] .apr[data-coin="AVAX"]'
#: EVERY GESTURE AS EACH SURFACE PRESSES IT: the block's own controls, a line's `data-lg`; the same windows and sheets after
PRESS = {"block": {"move_stop": '#oiprep [data-menu="stop"]', "move_target": '#oiprep [data-menu="target"]',
                   "reduce": '#oiprep [data-wz="reduce"]', "close": '#oiprep [data-go="close"]'}}


def _held(stack, browser, width=1280):
    """A market entry placed by the ticket, its stop 10 and its Target 12: the position the surfaces manage."""
    p = _trading(stack, browser, width, {"kind": "market", "stop": "10", "target": "12"})
    p.wait_for_function(PLACE + "() && !document.querySelector('#oiprep .go').disabled", timeout=15000)
    p.click(GO)
    _head(p, "Long", timeout=45000)
    stack.hl.sent.clear()
    with stack.desk.trading._lock:
        stack.desk.trading._given.clear()
    return p


def _clear_toasts(p):
    p.evaluate("document.querySelectorAll('.oitoast').forEach(t => t.remove())")


def _toast(p, word, timeout=30000):
    p.wait_for_function("[...document.querySelectorAll('.oitoast')].some(t => t.innerText.indexOf("
                        f"{json.dumps(word)}) >= 0)", timeout=timeout)


def _free(p):
    p.wait_for_function("!document.documentElement.hasAttribute('data-oi-gesture')", timeout=20000)


def _surface(p, stack, where):
    """The page and the line of a surface: `block` and `tab` on AVAX's page, `other` BTC's tab, `portfolio`
    Portfolio's Positions tab."""
    page = {"block": "/asset/avax/", "tab": "/asset/avax/", "other": "/asset/btc/", "portfolio": "/portfolio/"}[where]
    if p.evaluate("location.pathname") != page:
        p.goto(stack.origin + page)
    if where == "portfolio":
        p.wait_for_selector(PF + " [data-lg]", state="attached", timeout=20000)
        return PF
    p.wait_for_selector(LINE["tab"] + " [data-lg]", state="attached", timeout=20000)
    if where != "block":
        if p.is_visible('.dtabs3 [data-pt="pos"]'):            # a phone: its Positions tab first (framing 106)
            p.click('.dtabs3 [data-pt="pos"]')
        if not p.is_visible(_tab(p)):                          # pressed once: on a computer a second press closes its table
            p.click('.btabs [data-tab="Positions"]')           # the tab the page opened on: the account held nothing then
        p.wait_for_selector(_tab(p), timeout=5000)
    return None if where == "block" else _tab(p)


def _tab(p):
    """AVAX's line in an asset's Positions tab AS SHOWN: on a computer the right column's row (framing 90, C26), its
    gestures behind its « ⋯ »; on a phone its card."""
    return LINE["tab"].replace(".apr", ".cpl") if p.evaluate("innerWidth") >= 900 else LINE["tab"]


def _lg(p, line, gesture, **kw):
    """A line's gesture pressed: a row of the right column opens its « ⋯ » first, where its gestures are; Portfolio's, its
    « ⋯ » for Reduce and Close on a computer, its sheet on a phone — which takes no press for 350 ms, a second tap of the
    one that opened it (framing 107)."""
    if line.startswith(".posx"):
        if p.evaluate("innerWidth") < 900:
            if not p.query_selector(f"{line}.open"):
                p.click(f"{line} .pf1")
                p.wait_for_timeout(400)
        elif gesture in ("reduce", "close") and not p.query_selector(f"{line} details.lgm[open]"):
            p.click(f"{line} .lgm summary")
        return p.click(f'{line} [data-lg="{gesture}"]:visible', **kw)
    if ".cpl" in line and not p.query_selector(f"{line} details.lgm[open]"):
        p.click(f"{line} .lgm summary", **kw)
    p.click(f'{line} [data-lg="{gesture}"]', **kw)


def _press(p, line, gesture):
    """One gesture pressed on its surface, its window or sheet filled the same way, Confirm."""
    if line is None:
        p.click(PRESS["block"][gesture])
    elif gesture in ("reduce", "close") and not line.startswith(".posx"):
        p.click(f'{line} .lgm summary')                       # Reduce and Close behind the line's « ⋯ », its menu
        p.click(f'{line} [data-lg="{gesture}"]')
    else:
        _lg(p, line, gesture)
    if gesture in ("move_stop", "move_target"):
        p.wait_for_selector(".pm .pin")
        p.fill(".pm .pin", "10,2" if gesture == "move_stop" else "13")
        p.click(".pm .pmt .pgo")
    elif gesture == "reduce":
        p.click('.wz .wzp [data-v="0.25"]')
        p.click(".wz .wzf .go")
        p.click(".wz .wzf [data-oi-reduce]")
    else:
        p.click(".wz .cl")


def test_each_surface_prepares_the_block_s_own_action_for_the_same_position_and_input(stack, browser):
    """Criterion 7 (égalité des actions préparées): every `/api/orders/prepare` a gesture's press sends — answered
    « Refused. » here, so that nothing changes between surfaces — is the block's, whatever the surface; the window
    opened from a line of the asset shown stands over the trade column with the chart's preview, from any other one it
    is centred, its unit chosen in it."""
    p = _held(stack, browser)
    sent = []

    def refuse(route):
        body = json.loads(route.request.post_data)
        sent.append({k: v for k, v in body.items() if k != "gid"})
        route.fulfill(status=409, content_type="application/json", body=json.dumps({"say": "Refused."}))
    p.route("**/api/orders/prepare", refuse)
    got = {}
    for where in ("block", "tab", "other", "portfolio"):
        for gesture in ("move_stop", "move_target", "reduce", "close"):
            line = _surface(p, stack, where)
            _clear_toasts(p)
            before = len(sent)
            _press(p, line, gesture)
            _toast(p, "Refused.")
            _free(p)
            assert len(sent) == before + 1, (where, gesture, sent[before:])
            got.setdefault(gesture, {})[where] = sent[-1]
    for gesture, by in got.items():
        first = by["block"]
        assert first["coin"] == "AVAX" and first["gesture"] == gesture
        for where, body in by.items():
            assert body == first, (gesture, where, body, first)
    assert stack.hl.sent == []                                  # nothing ever sent to Hyperliquid


def test_the_window_has_the_chart_s_preview_only_for_the_asset_shown(stack, browser):
    """Framing 74, §4.3: « son aperçu sur le graphique […] n'existe que si la position est celle de l'asset affiché »:
    on AVAX's page its line's editor opens in the ticket, its unit the chart's; on BTC's, and on Markets, it is
    centred, no preview, its unit chosen in it (1H 4H 1D). Its title says the position's side."""
    p = _held(stack, browser)
    for where, side in (("tab", True), ("other", False), ("portfolio", False)):
        line = _surface(p, stack, where)
        _lg(p, line, "move_target")
        p.wait_for_selector(".pm .pin")
        #: THE ASSET SHOWN'S LINE: ITS EDITOR IN THE TICKET (mock-up 1796555864-7b22, C6, GO of 2026-12-06: « La ligne active s'ouvre dans le ticket, à sa place »), no title
        assert p.evaluate("document.querySelector('.pm').classList.contains('inl')") is side, where
        assert bool(p.query_selector(".pm .lvu")) is (not side), where
        assert side or " ".join(p.inner_text(".pm h3").split()) == ("AVAX Long" if where == "portfolio" else "Target AVAX · Long")
        #: — THE TICKET'S OWN EDITOR, ON THE POSITION THE TICKET HOLDS (asset_page `oiAssetWindow`); elsewhere the line's
        assert p.get_attribute(".pm", "data-line") == (None if side else "AVAX")
        assert p.input_value(".pm .pin") == "12.000"                                  # the Target as held
        p.keyboard.press("Escape")
        p.wait_for_selector(".pm", state="detached")


#: THE LINES' BUTTONS THE LAST TOAST COVERS, as drawn: none (criterion 8)
COVERED = """(() => { const ts = [...document.querySelectorAll('.oitoast')].slice(-1).map(t => t.getBoundingClientRect());
  return [...document.querySelectorAll('[data-lg]')].filter(b => { const r = b.getBoundingClientRect(); return r.width
    && r.height && ts.some(t => r.left < t.right && r.right > t.left && r.top < t.bottom && r.bottom > t.top); })
    .map(b => b.dataset.lg); })()"""


@pytest.mark.parametrize("where", ("portfolio", "tab"))
def test_a_line_s_open_menu_stays_open_when_its_lines_are_drawn_again(stack, browser, where):
    """Cause: the account's lines are drawn again at each read of the account (CI run
    46265812140: the menu opened, then « element is not visible » — drawn again under the press). A menu opened on a
    line stays open over a redraw of the same line; its choices still pressable."""
    p = _held(stack, browser)
    line = _surface(p, stack, where)
    p.click(f"{line} .lgm summary")
    p.evaluate("window.oiAccountRead()")
    p.evaluate("window.oiAccountRead()")
    assert p.evaluate(f"!!document.querySelector({json.dumps(line + ' details.lgm[open]')})")
    assert p.is_visible(f'{line} [data-lg="reduce"]')


def test_reduce_from_portfolio_on_a_phone_its_sheet_over_the_line(stack, browser):
    """On a phone, Reduce from Portfolio's line: its part and review open over it, the line stays; « Reduced », a
    quarter sold reduce-only, the line read again."""
    p = _held(stack, browser, width=400)
    stack.hl.position = D("4")                                  # 4 held: a quarter above Hyperliquid's $10
    line = _surface(p, stack, "portfolio")
    p.wait_for_function(f"document.querySelector({json.dumps(line)}).dataset.size === '4'", timeout=15000)
    _lg(p, line, "reduce")
    p.click('.wz .wzp [data-v="0.25"]')
    p.click(".wz .wzf .go")
    assert "4 AVAX Long" in " ".join(p.inner_text(".wz .wzc").split()) and p.query_selector(line)       # the line under it
    p.click(".wz .wzf [data-oi-reduce]")
    _toast(p, "Reduced")
    assert [x["action"]["type"] for x in stack.hl.sent] == ["order"] and stack.hl.sent[0]["action"]["orders"][0]["r"]
    assert stack.hl.position == 3
    p.wait_for_function(f"document.querySelector({json.dumps(line)}).dataset.size === '3'", timeout=15000)


def _box(p, sel):
    return p.evaluate(f"(() => {{ const r = document.querySelector({json.dumps(sel)}).getBoundingClientRect();"
                      " return [Math.round(r.left), Math.round(r.top), Math.round(r.width), Math.round(r.height)]; })()")


def test_move_target_and_set_stop_from_portfolio_s_lines_signed_said_and_read_again_the_line_never_moving(stack, browser):
    """Move Target from Portfolio's line, end to end: its window over the line — which never moves, at its opening, its
    Confirm, its toast (criterion 8) —; signed here, « Target updated », the line read again with its new Target. Then
    the stop gone at Hyperliquid: « Set stop » from the same line, « Stop set », the position's stop alone sent."""
    p = _held(stack, browser)
    line = _surface(p, stack, "portfolio")
    at = _box(p, line)
    _lg(p, line, "move_target")
    p.wait_for_selector(".pm .pin")
    assert _box(p, line) == at
    p.fill(".pm .pin", "13")
    p.click(".pm .pmt .pgo")
    p.wait_for_selector(".pm", state="detached", timeout=1000)                 # closed at once, as the block's
    _toast(p, "Target updated")
    assert p.evaluate(COVERED) == []                                           # never over a line's button
    p.wait_for_function(f"document.querySelector({json.dumps(line)}).innerText.indexOf('$13.000') >= 0", timeout=15000)
    assert _box(p, line) == at
    assert [x["action"]["type"] for x in stack.hl.sent] == ["batchModify"]
    #: THE STOP GONE ELSEWHERE: « Set stop » on the line, its window, Confirm
    stack.hl.resting = {k: v for k, v in stack.hl.resting.items() if v.get("tpsl") != "sl"}
    stack.hl.sent.clear()
    line = _surface(p, stack, "portfolio")
    _free(p)
    with stack.desk.trading._lock:
        stack.desk.trading._given.clear()
    p.evaluate("window.oiAccountRead()")
    p.wait_for_selector(f'{line} [data-lg="stop"]', state="attached", timeout=20000)
    _lg(p, line, "stop")
    p.fill(".pm .pin", "9,5")
    p.click(".pm .pmt .pgo")
    _toast(p, "Stop set")
    (sent,) = [x["action"] for x in stack.hl.sent]
    assert sent["grouping"] == "positionTpsl" and sent["orders"][0]["t"]["trigger"]["triggerPx"] == "9.5"
    p.wait_for_function(f"document.querySelector({json.dumps(line)}) && document.querySelector({json.dumps(line)})"
                        ".innerText.indexOf('$9.500') >= 0", timeout=15000)


def test_close_from_another_market_s_tab_the_line_gone(stack, browser):
    p = _held(stack, browser)
    line = _surface(p, stack, "other")
    _press(p, line, "close")
    _toast(p, "Closed")
    p.wait_for_selector(LINE["tab"], state="detached", timeout=15000)
    assert stack.hl.position == 0


def test_two_gestures_on_two_surfaces_only_one_goes(stack, browser):
    """Criterion 9: a line's Move Target under way (its steps held a moment), the block's Close and the line's Reduce
    pressed meanwhile — neither opens nor sends anything; one gesture reached Hyperliquid."""
    p = _held(stack, browser)
    exchange = stack.hl.exchange
    stack.hl.exchange = lambda pl: (time.sleep(2), exchange(pl))[1]
    line = _surface(p, stack, "tab")
    _lg(p, line, "move_target")
    p.fill(".pm .pin", "13")
    p.click(".pm .pmt .pgo")
    p.wait_for_function("document.documentElement.hasAttribute('data-oi-gesture')")
    p.click('#oiprep [data-go="close"]')
    p.click(f'{line} .lgm summary', force=True)
    p.click(f'{line} [data-lg="reduce"]', force=True)
    assert not p.query_selector(".wz")
    _toast(p, "Target updated")
    assert [x["action"]["type"] for x in stack.hl.sent] == ["batchModify"]


def test_a_line_of_another_market_on_this_page_sends_its_own_market_never_the_block_s(stack, browser):
    """The block's own Confirm handlers (`ui.SIGNED_JS`) take its windows and its Reduce sheet; a line's never — on
    AVAX's page, a line of another market (BTC, its line drawn as the account's read would) sends BTC's gesture."""
    p = _held(stack, browser)
    _surface(p, stack, "tab")
    sent = []

    def refuse(route):
        sent.append(json.loads(route.request.post_data))
        route.fulfill(status=409, content_type="application/json", body=json.dumps({"say": "Refused."}))
    p.route("**/api/orders/prepare", refuse)
    btc = '.bpanel[data-panel="Positions"] .cpl[data-coin="BTC"]'         # the right column's row (framing 90, C26)
    for gesture in ("move_target", "reduce"):
        _clear_toasts(p)
        #: DRAWN AGAIN AFTER EACH GESTURE (its view read back): put back each time
        p.evaluate("""(() => { const a = document.querySelector('.bpanel[data-panel="Positions"] .cpl[data-coin="AVAX"]');
          const b = a.cloneNode(true); b.dataset.coin = 'BTC'; a.after(b); })()""")
        _press(p, btc, gesture)
        _toast(p, "Refused.")
        _free(p)
    assert [(x["coin"], x["gesture"]) for x in sent] == [("BTC", "move_target"), ("BTC", "reduce")]


def test_the_list_open_follows_the_account_its_line_and_window_gone_its_failed_read_greyed(stack, browser):
    """Criterion 9 on the top bar's list (outside an asset's page the minute's timer never reads under an open sheet):
    the list reads itself while open — that read failing, the list greyed and inert; read again, ungreyed —; and a line's
    window open on Portfolio, the position closed elsewhere: its line gone at the next read, its window held."""
    p = _held(stack, browser)
    p.add_init_script("window.oiListEvery = 1500;")
    p.goto(stack.origin + "/")
    p.wait_for_selector(".top .posb", timeout=20000)
    p.click(".top .posb")
    p.wait_for_selector(LINE["list"], timeout=10000)
    #: ITS READ FAILING: drawn as it stood, inert (framing 88, C18: no grey, no blur)
    cors = {"Access-Control-Allow-Origin": "*", "Access-Control-Allow-Headers": "content-type"}
    p.route(INFO, lambda r: r.fulfill(status=500, headers=cors, body=""))
    p.wait_for_function("(() => { const c = document.querySelector('.cpop[data-of=\"oipos\"]'); return c && "
                        "!c.classList.contains('oi-view') && c.hasAttribute('inert'); })()", timeout=10000)
    #: READ AGAIN: it answers again
    p.unroute(INFO)                                             # the context's double answers again
    p.wait_for_function("!document.querySelector('.cpop[data-of=\"oipos\"][inert]')", timeout=10000)
    p.keyboard.press("Escape")
    #: ITS WINDOW OPEN, THE POSITION CLOSED ELSEWHERE: its line gone at the next read
    line = _surface(p, stack, "portfolio")
    _lg(p, line, "move_target")
    p.wait_for_selector(".pm .pin")
    stack.hl.position, stack.hl.resting = D(0), {}
    with stack.desk.trading._lock:
        stack.desk.trading._given.clear()
    p.evaluate("window.oiAccountRead()")
    p.wait_for_selector(line, state="detached", timeout=10000)
    #: ITS WINDOW KEPT, SAID AND HELD (the audit of 2026-12-06: « Tant que l'état est inconnu, afficher le motif à
    #: proximité et interdire la confirmation »; the draft never taken by a read): « No longer available », Confirm greyed
    p.wait_for_function("(() => { const h = document.querySelector('.pm .phold');"
                        " return h && !h.hidden && h.innerText.indexOf('No longer available') >= 0; })()", timeout=10000)
    assert p.evaluate("document.querySelector('.pm .pgo').disabled")
    p.keyboard.press("Escape")
    p.wait_for_selector(".pm", state="detached", timeout=3000)


def test_a_view_drawn_after_a_gesture_s_end_waited_keeps_the_tab_greyed_when_its_account_is_not_read(stack, browser):
    """Review of lot 3, finding 1: a gesture's end not drawn within its bound (`END_WAIT_MS`: the block and its tab in the
    page's loading blur), then a view drawn whose account could not be read (`account_unread`) — lifting the view's
    blur lifted the lines' too, the lines of before the gesture offered again. Now they stay greyed."""
    p = _held(stack, browser)
    _surface(p, stack, "tab")
    held, state = [], {"hold": False, "unread": False}

    def answer(route):
        r = route.fetch()
        body = r.json()
        if state["unread"] and "account" in body:
            body.pop("account")
            body["account_unread"] = True
        route.fulfill(response=r, json=body)

    def handler(route):
        if state["hold"]:
            held.append(route)
        else:
            answer(route)
    p.route("**/api/asset/view*", handler)
    state["hold"] = True
    p.evaluate("window.oiSigned.start(); window.oiSigned.end()")
    for _ in range(100):
        if held:
            break
        p.wait_for_timeout(50)
    p.wait_for_timeout(4500)                                    # past END_WAIT_MS: the loading blur
    tab = '.bpanel[data-panel="Positions"]'
    assert p.evaluate(f"(() => {{ const t = document.querySelector({json.dumps(tab)}); return t.classList.contains('oi-view')"
                      " && t.hasAttribute('inert'); })()")
    state.update(hold=False, unread=True)
    for r in held:
        answer(r)
    #: THE VIEW DRAWN (the gesture's blur lifted, `drawn`), ITS ACCOUNT NOT READ: the lines still held — framing 88, C18:
    #: as they stood, never darkened nor blurred, their gestures `inert`
    p.wait_for_function("!document.querySelector('#oiprep').classList.contains('oi-view')", timeout=15000)
    p.wait_for_timeout(300)
    assert p.evaluate(f"(() => {{ const t = document.querySelector({json.dumps(tab)}); return !t.classList.contains('oi-view')"
                      " && t.hasAttribute('inert'); })()")


def test_the_lines_drawn_again_while_a_window_is_open_the_line_s_button_carries_the_wait(stack, browser):
    """Review of lot 3, finding 2: the lines read again while a window opened from one is open, the button pressed is
    no longer in the page — the wait put on its like in the lines, never lost, never on another surface's."""
    p = _held(stack, browser)
    exchange = stack.hl.exchange
    stack.hl.exchange = lambda pl: (time.sleep(1.5), exchange(pl))[1]
    line = _surface(p, stack, "portfolio")
    btn = f'{line} [data-lg="move_target"]'
    p.evaluate(f"window.__b = document.querySelector({json.dumps(btn)})")
    p.click(btn)
    p.wait_for_selector(".pm .pin")
    p.evaluate("window.oiAccountRead()")
    p.wait_for_function("!window.__b.isConnected", timeout=10000)
    p.fill(".pm .pin", "13")
    p.click(".pm .pmt .pgo")
    p.wait_for_function(f"document.querySelector({json.dumps(btn)}).classList.contains('oiwait')", timeout=3000)
    _toast(p, "Target updated")


# -- the integration with lot 4 (the ticket's size typed in place, the Target optional): its reviews' findings ----------

def test_a_line_s_press_while_the_ticket_saves_a_change_opens_its_sheet_and_its_confirm_waits_for_it(stack, browser):
    """Correctness review of the integration, finding 1, and its second pass: a ticket's change in flight marks the block
    busy (`hold(true)`: lot 4's size typed, saved when its field is left — by the very press on a line). The line's Move
    Target and Close open all the same: opening sends nothing. Close confirmed meanwhile waits for the ticket — the page
    marked (one gesture at a time), nothing sent —, then goes once it is answered: « Closed », never dropped in silence.
    (The double trades AVAX alone: BTC's ticket has no size field, its busy mark is set as `hold` sets it.)"""
    p = _held(stack, browser)
    line = _surface(p, stack, "other")
    busy = "document.querySelector('#oiprep').setAttribute('aria-busy', 'true')"
    p.evaluate(busy)
    _lg(p, line, "move_target")
    p.wait_for_selector('.pm[data-line="AVAX"] .pin', timeout=1000)
    p.keyboard.press("Escape")
    p.wait_for_selector(".pm", state="detached", timeout=3000)
    p.click(f'{line} .lgm summary')
    p.click(f'{line} [data-lg="close"]')
    p.click('.wz[data-line="AVAX"] .cl', timeout=1000)
    p.wait_for_timeout(600)
    assert p.evaluate("document.documentElement.getAttribute('data-oi-gesture')") == "AVAX"
    assert stack.hl.sent == [] and stack.hl.position != 0
    p.evaluate("document.querySelector('#oiprep').removeAttribute('aria-busy')")
    _toast(p, "Closed")
    assert stack.hl.position == 0


def test_on_a_phone_a_window_from_the_shown_asset_s_line_never_moves_the_line(stack, browser):
    """Correctness review of the integration, finding 3 (criterion 8, « une ligne garde sa position à l'ouverture d'un
    panneau »): at 400 px a line's of the asset shown opens its editor in the ticket (C6, 2026-12-06), and closed, the
    page comes back where it was, the line where it stood."""
    p = _held(stack, browser, width=400)
    line = _surface(p, stack, "tab")
    #: THE PAGE SCROLLED, ITS LINE IN VIEW (framing 106: on a phone the line sits high, under the Positions tab)
    p.evaluate(f"document.querySelector({json.dumps(line)}).scrollIntoView({{block: 'start'}})")
    y = p.evaluate("window.scrollY")
    _lg(p, line, "move_target")
    p.wait_for_selector(".pm .pin")
    #: ITS EDITOR IN THE TICKET, UNDER ITS ROW (mock-up 1796555864-7b22, C6, GO of 2026-12-06: « La ligne active s'ouvre
    #: dans le ticket, à sa place »), brought into view once
    assert p.evaluate("document.querySelector('.pm').classList.contains('inl')")
    assert p.evaluate("document.querySelector('.pm').previousElementSibling.querySelector('[data-menu=\"target\"]') !== null")
    #: CANCELLED, THE PAGE BACK WHERE IT WAS — as far as it now goes, its line's own menu folded by the press
    p.click(".pm .pno")
    p.wait_for_selector(".pm", state="detached", timeout=3000)
    assert p.evaluate("window.scrollY") == min(y, p.evaluate("document.documentElement.scrollHeight - innerHeight")) > 0
    assert p.is_visible(line) and 0 <= _box(p, line)[1] <= 900


#: (THE OPEN LIST GREYED AFTER A GESTURE'S END NOT DRAWN IN TIME, the adversarial review's finding 1, left with the
#: list's gestures: framing 88, C21 — its lines are links, nothing in them to press on figures no longer known)


def test_a_size_field_left_focused_holds_no_read_of_the_account_s_lines(stack, browser):
    """Adversarial review of the integration, finding 2: the cursor left in the ticket's size field, nothing typed in it,
    AVAX closed at Hyperliquid meanwhile — the account read now (`oiViewRead`) draws it: its line gone, never kept as it
    stood for as long as the field keeps the focus. (The double trades AVAX alone: on BTC's page the field is put as
    `prepare_panel` draws it, its size kept, `data-v0`.)"""
    p = _held(stack, browser)
    line = _surface(p, stack, "other")
    p.evaluate("""(() => { const i = document.createElement('input'); i.id = 'oiszi'; i.value = '0.5';
      i.dataset.v0 = '0.5'; i.dataset.u = 'coin'; i.dataset.szd = '5';
      document.querySelector('#oiprep').prepend(i); i.focus(); })()""")
    stack.hl.position, stack.hl.resting = D(0), {}
    p.evaluate("window.oiViewRead()")
    p.wait_for_selector(line, state="detached", timeout=15000)


def test_a_position_without_a_target_its_line_says_a_dash_and_its_stop_s_window_no_rr(stack, browser):
    """Lot 4A with lot 3: a market placed with its stop alone — its line on the tab and on Portfolio's says « Set
    Target », no Move Target offered; Move stop's window opens, its field's distance with no RR."""
    p = _trading(stack, browser, 1280, {"kind": "market", "stop": "10"})
    p.wait_for_function(PLACE + "() && !document.querySelector('#oiprep .go').disabled", timeout=15000)
    p.click(GO)
    _head(p, "Long", timeout=45000)
    stack.hl.sent.clear()
    with stack.desk.trading._lock:
        stack.desk.trading._given.clear()
    for where in ("tab", "portfolio"):
        line = _surface(p, stack, where)
        assert not p.query_selector(f'{line} [data-lg="move_target"]'), where
        assert p.query_selector(f'{line} [data-lg="move_stop"]'), where
        assert "Set Target" in p.text_content(line), where              # framing 74, §4.3: « Set Target »
        _lg(p, line, "move_stop")
        p.wait_for_selector(".pm .pin")
        p.fill(".pm .pin", "10,2")
        p.wait_for_timeout(300)
        assert "RR" not in p.inner_text(".pm" if where == "portfolio" else ".pm .pmt"), where
        p.keyboard.press("Escape")
        p.wait_for_selector(".pm", state="detached")
    assert stack.hl.sent == []


def test_a_size_field_focused_nothing_typed_takes_the_size_the_server_now_quotes(stack, browser):
    """Second pass of the integration's reviews: the cursor in the size field of a ticket sized by the Profile, nothing
    typed, the price moved — the view drawn under it gives the field the size now quoted, its focus kept, « Place
    order » pressable; never the former size put back with the button greyed."""
    p = _trading(stack, browser, 1280, {"kind": "market", "stop": "10"})
    p.wait_for_function(PLACE + "() && !document.querySelector('#oiprep .go').disabled", timeout=15000)
    was = p.get_attribute("#oiszi", "data-v0")
    p.focus("#oiszi")
    #: THE QUOTE'S SIZE MOVED (the price moved; the double's price is fixed): its field drawn with another size

    def moved(route):
        r = route.fetch()
        route.fulfill(response=r, body=r.text().replace(f'=\\"{was}\\"', '=\\"1.5\\"'))
    p.route("**/api/asset/view*", moved)
    p.evaluate("window.oiViewRead()")
    p.wait_for_function(f"(() => {{ const i = document.querySelector('#oiszi'); return i && i.dataset.v0 !== {json.dumps(was)}; }})()",
                        timeout=30000)
    p.wait_for_timeout(300)
    assert p.evaluate("(() => { const i = document.querySelector('#oiszi'); return [i.value === i.dataset.v0,"
                      " document.activeElement === i, !document.querySelector('#oiprep .go').disabled]; })()") == [True, True, True]


def _held_without_target(stack, browser, width=1280):
    """A market placed by the ticket with its stop 10 alone (lot 4A): the position held, no Target."""
    p = _trading(stack, browser, width, {"kind": "market", "stop": "10"})
    p.wait_for_function(PLACE + "() && !document.querySelector('#oiprep .go').disabled", timeout=15000)
    p.click(GO)
    _head(p, "Long", timeout=45000)
    stack.hl.sent.clear()
    with stack.desk.trading._lock:
        stack.desk.trading._given.clear()
    return p


def _line_of(p, stack, where):
    """A line of AVAX on `where`: its own page's tab, another market's, Portfolio's Positions tab."""
    return _surface(p, stack, {"tab": "tab", "other": "other", "portfolio-tab": "portfolio"}[where])


def test_set_target_from_both_tabs_and_portfolio_the_same_action_signed_said_and_read_again(stack, browser):
    """Framing 74, §4.3 « Set Target »; criterion 7 (its own tests, the action written): a position without a Target —
    its line offers « Set Target » on the asset's tab, another market's and Portfolio; each opens the price window,
    Confirm sends the same `/api/orders/prepare` (its press id aside), Hyperliquid receives the position's Target alone
    (`positionTpsl`, size 0, reduce-only, at market, `tp`), « Target set », the line read again with its Target."""
    p = _held_without_target(stack, browser)
    bodies = []

    def seen(route):
        bodies.append({k: v for k, v in json.loads(route.request.post_data).items() if k != "gid"})
        route.continue_()
    p.route("**/api/orders/prepare", seen)
    for where in ("tab", "other", "portfolio-tab"):
        line = _line_of(p, stack, where)
        p.wait_for_selector(f'{line} [data-lg="target"]', state="attached", timeout=20000)
        assert p.text_content(f'{line} [data-lg="target"]') == "Set Target"           # a row's: behind its « ⋯ »
        _clear_toasts(p)
        stack.hl.sent.clear()
        _lg(p, line, "target")
        p.wait_for_selector(".pm .pin")
        #: the asset shown's line: its editor in the ticket, no title (C6)
        assert where == "tab" or " ".join(p.inner_text(".pm h3").split()) == ("AVAX Long" if where == "portfolio-tab" else "Target AVAX · Long")
        p.fill(".pm .pin", "12")
        p.click(".pm .pmt .pgo")
        _toast(p, "Target set")
        (sent,) = [x["action"] for x in stack.hl.sent]
        assert sent["grouping"] == "positionTpsl" and [(o["b"], o["p"], o["s"], o["r"], o["t"]) for o in sent["orders"]] == [
            (False, "12", "0", True, {"trigger": {"isMarket": True, "triggerPx": "12", "tpsl": "tp"}})], where
        p.wait_for_function(f"(() => {{ const l = document.querySelector({json.dumps(line)});"
                            " return l && (l.innerText.indexOf('$12.000') >= 0 || +l.dataset.target === 12); })()",
                            timeout=20000)
        #: ITS TARGET REMOVED ELSEWHERE: « Set Target » offered again on the next surface
        stack.hl.resting = {k: v for k, v in stack.hl.resting.items() if v.get("tpsl") != "tp"}
        with stack.desk.trading._lock:
            stack.desk.trading._given.clear()
        _free(p)
    assert len(bodies) == 3 and bodies[0] == bodies[1] == bodies[2] and bodies[0]["gesture"] == "target", bodies


def test_portfolio_s_positions_are_the_account_s_lines_with_their_gestures(stack, browser):
    """Framing 74, §4.3 (« Portfolio · une liste qui renvoie à la page de l'asset → la même ligne, avec ses gestes »): on
    Portfolio the Positions tab is the asset page's line — stop, Target, Reduce, Close —, its asset's name still its page's
    link; Close from it, end to end, the line gone."""
    p = _held(stack, browser)
    line = _line_of(p, stack, "portfolio-tab")
    p.click(f"{line} .lgm summary")
    assert [b.get_attribute("data-lg") for b in p.query_selector_all(f"{line} [data-lg]") if b.is_visible()] == [
        "move_stop", "move_target", "reduce", "close"]
    assert p.get_attribute(f"{line} .mk a", "href").rstrip("/").endswith("/asset/avax")
    _press(p, line, "close")
    _toast(p, "Closed")
    p.wait_for_selector(line, state="detached", timeout=20000)
    assert stack.hl.position == 0


#: THE LINE'S CELLS AND BUTTONS, LEFT TO RIGHT: each beside the next, none over another
BOXES = """(sel => { const L = document.querySelector(sel);
  const shown = el => !el.closest('details.lgm:not([open]) .lgmn');  // a closed menu's buttons: its « ⋯ » is the one
  const items = [...L.querySelectorAll('.c')].filter(c => c.offsetParent).flatMap(td => td.querySelector('button, summary')
    ? [...td.querySelectorAll('button, summary')].filter(shown) : [td]);
  const inner = el => { const r = document.createRange(); r.selectNodeContents(el); const b = r.getBoundingClientRect();
    return [b.left, b.right]; };
  return items.map(el => el.tagName === 'BUTTON' || el.tagName === 'SUMMARY' ? [el.getBoundingClientRect().left, el.getBoundingClientRect().right]
    : inner(el)); })"""

@pytest.mark.parametrize("target", (True, False), ids=("its-target", "set-target"))
def test_portfolio_s_line_at_900_and_1280_is_one_row_under_its_heads_nothing_over_anything(stack, browser, target):
    """Framing 107, at 1280 and at the narrowest computer: each cell and button beside the next, its right edge its head's,
    one line high; « ⋯ » in view, never behind a sideways scroll; « + » alone where no stop nor Target is, its words said
    to a reader."""
    p = _held(stack, browser) if target else _held_without_target(stack, browser)
    if not target:
        stack.hl.resting = {}                                   # its stop gone too: « Set stop » and « Set Target »
        p.reload()
    line = _surface(p, stack, "portfolio")
    if not target:
        for k, word in (("stop", "Set stop"), ("target", "Set Target")):
            p.wait_for_selector(f'{line} [data-lg="{k}"]', timeout=20000)
            assert p.get_attribute(f'{line} [data-lg="{k}"]', "aria-label") == word
    for width in (1280, 900):
        p.set_viewport_size({"width": width, "height": 900})
        boxes = p.evaluate(BOXES, line)
        assert len(boxes) > 6 and all(r1 <= l2 + 0.5 for (_l, r1), (l2, _r) in zip(boxes, boxes[1:])), (width, boxes)
        rights = "s => [...document.querySelectorAll(s)].filter(t => t.offsetParent).map(t => Math.round(t.getBoundingClientRect().right))"
        assert p.evaluate(rights, ".oipf .pfth .c") == p.evaluate(rights, line + " .c"), width
        assert _box(p, line)[3] <= 48 and p.is_visible(f"{line} .lgm summary")
        assert p.evaluate("document.documentElement.scrollWidth") == width


def _portfolio_swapped(p, stack):
    """Portfolio served again different (its minute's `again()`: the page swapped in place when its HTML changed)."""
    def changed(route):
        r = route.fetch()
        route.fulfill(response=r, body=r.text().replace('<section class="posx">', '<section class="posx"><i hidden data-swapped></i>'))
    p.route("**/portfolio/", changed)


def test_portfolio_s_minute_swap_keeps_the_account_s_lines_and_never_runs_under_an_open_window(stack, browser):
    """The UI review of the parts, finding 1: Portfolio's own minute (`again()`) swaps its served list back in — the
    account's lines and their gestures drawn again at once over it; and never while a line's window is open (its line
    would leave under it)."""
    p = _held(stack, browser)
    p.clock.install()
    _line_of(p, stack, "portfolio-tab")
    _portfolio_swapped(p, stack)
    p.clock.fast_forward("01:05")
    p.wait_for_selector(".posx [data-swapped]", state="attached", timeout=15000)
    p.wait_for_selector(PF + ' [data-lg="close"]', state="attached", timeout=5000)
    assert p.evaluate("document.querySelector('.posx>[data-ptab=\"pos\"]').classList.contains('oipf')")
    #: A LINE'S WINDOW OPEN: no swap under it
    p.evaluate("document.querySelector('.posx [data-swapped]').remove()")
    p.click(f'{PF} [data-lg="move_target"]:visible')
    p.wait_for_selector(".pm .pin")
    p.clock.fast_forward("01:05")
    p.wait_for_timeout(1500)
    assert p.query_selector(".posx [data-swapped]") is None and p.query_selector(".pm .pin") and p.query_selector(PF)


def test_on_a_phone_portfolio_says_no_position_once_its_last_line_is_closed(stack, browser):
    """The UI review of the parts, finding 3: at 400 px Portfolio's « No open positions » is its own:
    the last line closed from Portfolio, the section says it, never blank; the count follows, and is Portfolio's own
    again when the account no longer trades here (finding 4)."""
    p = _held(stack, browser, width=400)
    line = _line_of(p, stack, "portfolio-tab")
    _press(p, line, "close")
    _toast(p, "Closed")
    p.wait_for_selector(line, state="detached", timeout=20000)
    assert p.evaluate("""(() => [...document.querySelectorAll('.posx .pfnone')].some(e => e.offsetParent !== null
      && e.textContent === 'No open positions'))()""")
    served = p.evaluate("(() => { const p = document.querySelector('.posx>[data-ptab=\"pos\"]'); return p.oiSrvN; })()")
    p.evaluate("window.oiAccountDraw(null)")
    assert p.evaluate("(() => { const e = document.querySelector('.posx .otabs [data-t=\"pos\"] em');"
                      " return e ? e.textContent : null; })()") == served


# -- a stop and a Target set, moved or removed at any time (Vincent, 2026-11-29; R8 §1.2, §2.1 corrected) --------------

@pytest.fixture
def r8(monkeypatch):
    """CAPITAL CONTRACT R8 APPLIED in the desk this test serves (its relay in-process), as in the code since 2026-11-29."""
    from openinterests.orders import revision
    monkeypatch.setattr(revision, "CONTRACT", "R8")


def _cancelled(stack):
    return [(c["a"], c["o"]) for x in stack.hl.sent for c in x["action"].get("cancels", ())]


def _oid_of(stack, tpsl):
    (oid,) = [k for k, v in stack.hl.resting.items() if v.get("tpsl") == tpsl]
    return oid


def test_r8_remove_stop_from_the_tab_s_window_its_oid_alone_the_line_then_set_stop(stack, browser, r8):
    """« Remove stop » under Confirm in the window its stop's price opens (a discreet link, no word beside it): one cancel,
    the oid Hyperliquid lists for the position's stop, nothing else; « Stop removed »; the line read again: « Set stop »."""
    p = _held(stack, browser)
    sl = _oid_of(stack, "sl")
    line = _surface(p, stack, "tab")
    _lg(p, line, "move_stop")
    p.wait_for_selector(".pm .prm")
    assert p.inner_text(".pm .prm") == "Remove stop"
    p.click(".pm .prm")
    _toast(p, "Stop removed")
    assert _cancelled(stack) == [(1, sl)] and [x["action"]["type"] for x in stack.hl.sent] == ["cancel"]
    p.wait_for_selector(f'{line} [data-lg="stop"]', state="attached", timeout=20000)


def test_under_r7_the_stop_s_window_has_no_remove_and_remove_target_from_portfolio(stack, browser, r7):
    """Under R7 (it requires a stop) no « Remove stop »; « Remove Target » (R7 never requires one) from Portfolio's line:
    the Target's oid alone, « Target removed », the line then « Set Target »."""
    p = _held(stack, browser)
    tp = _oid_of(stack, "tp")
    line = _surface(p, stack, "portfolio")
    _lg(p, line, "move_stop")
    p.wait_for_selector(".pm .pin")
    assert p.query_selector(".pm .prm") is None
    p.keyboard.press("Escape")
    p.wait_for_selector(".pm", state="detached")
    line = _surface(p, stack, "portfolio")
    _lg(p, line, "move_target")
    p.wait_for_selector(".pm .prm")
    assert p.inner_text(".pm .prm") == "Remove Target"
    p.click(".pm .prm")
    _toast(p, "Target removed")
    assert _cancelled(stack) == [(1, tp)]
    p.wait_for_function(f"(() => {{ const l = document.querySelector({json.dumps(line)});"
                        " return l && l.querySelector('[data-lg=\"target\"]'); })()", timeout=20000)


def test_r8_remove_stop_from_the_block_s_window(stack, browser, r8):
    p = _held(stack, browser)
    sl = _oid_of(stack, "sl")
    p.wait_for_selector('#oiprep[data-rm~="stop"]', state="attached", timeout=20000)
    p.click('#oiprep [data-menu="stop"]')
    p.wait_for_selector(".pm .prm")
    p.click(".pm .prm")
    _toast(p, "Stop removed")
    assert _cancelled(stack) == [(1, sl)]
    p.wait_for_selector('#oiprep .set[data-menu="stop"]', timeout=20000)


def test_r8_move_stop_of_a_position_opened_elsewhere_from_its_line_its_loss_shown_before_confirm(stack, browser, r8):
    """R8 §2.1 corrected: a position held, its stop moved by the price's side alone — one opened elsewhere too, no risk
    read; its window says the loss at the new stop before Confirm."""
    p = _held(stack, browser)
    from openinterests.orders import state as ST
    from tests.test_orders_enable_journey import B
    ST.State(stack.root, B, "testnet").set_opened("AVAX", None)            # no trade of it recorded here: elsewhere
    line = _surface(p, stack, "portfolio")
    p.reload()
    line = _surface(p, stack, "portfolio")
    p.wait_for_selector(f'{line} [data-lg="move_stop"]', state="attached", timeout=20000)
    _lg(p, line, "move_stop")
    p.fill(".pm .pin", "8")
    p.wait_for_function("document.querySelector('.pm .lv .fg').textContent.indexOf('−$') >= 0", timeout=5000)
    p.click(".pm .pmt .pgo")
    _toast(p, "Stop updated")
    (sent,) = [x["action"] for x in stack.hl.sent]
    assert sent["type"] == "batchModify" and sent["modifies"][0]["order"]["t"]["trigger"]["triggerPx"] == "8"


@pytest.mark.parametrize("where", ("block", "tab"))
@pytest.mark.parametrize("gesture,tpsl,to,pnl", (("move_stop", "sl", "10.2", "−$0.60"), ("move_target", "tp", "13", "+$5.00")))
def test_the_order_whose_price_the_window_shows_is_the_one_moved_its_dollars_on_its_size(stack, browser, r8, where, gesture,
                                                                                          tpsl, to, pnl):
    """Two stops (or two Targets) of a fixed size at one price, 4 AVAX held from $10.50: the window's dollars on the size of
    the order shown (2 AVAX), its Confirm naming it — that one moved, at its own size, the other resting as it was."""
    p = _held(stack, browser)
    h = stack.hl
    h.position, h.entry = D("4"), D("10.5")
    oid = _oid_of(stack, tpsl)
    h.resting[oid].update(pos=False, sz="2")
    h.resting[oid + 500] = dict(h.resting[oid], c="0x" + "9" * 32)
    with stack.desk.trading._lock:
        stack.desk.trading._given.clear()
    p.reload()
    line = _surface(p, stack, where)
    el = p.wait_for_selector(PRESS["block"][gesture] + "[data-shown]" if where == "block" else line, state="attached",
                             timeout=20000)
    names = el.get_attribute("data-shown" if where == "block" else f"data-{gesture[5:]}-shown")
    shown = json.loads(names)
    assert shown["oid"] in (oid, oid + 500) and shown["sz"] == "2"
    if where == "block":                                    # its row's dollars its window's: 2 AVAX, never the 4 held
        assert ("−$1.00" if tpsl == "sl" else "+$3.00") in p.inner_text(f'#oiprep [data-row="{gesture[5:]}"]')
    (other,) = {oid, oid + 500} - {shown["oid"]}
    if where == "block":
        p.click(PRESS["block"][gesture])
    else:
        _lg(p, line, gesture)
    p.fill(".pm .pin", to)
    p.wait_for_function(f"document.querySelector('.pm .pat').textContent.indexOf({json.dumps(pnl)}) >= 0", timeout=5000)
    p.click(".pm .pmt .pgo")
    _toast(p, "Stop updated" if tpsl == "sl" else "Target updated")
    (sent,) = [x["action"] for x in h.sent]
    assert [(m["oid"], m["order"]["s"]) for m in sent["modifies"]] == [(shown["oid"], "2")]
    assert h.resting[other]["px"] == shown["px"]


def _read_only(p, key, size, price):
    """The window of an order never moved: what it says, no field, no Confirm, no levels."""
    p.wait_for_function("document.querySelector('.pm .tz').textContent.indexOf('%') > 0", timeout=20000)
    rows = [" ".join(x.inner_text().split()) for x in p.locator(".pm .frow").all()]
    assert rows[:2] == [f"Size {size}", f"{key.capitalize()} {price}"] and rows[2:] == ["From mark " + ("−5.7%" if key == "stop" else "+13.2%")]
    assert p.inner_text(".pm .pno") == f"Keep {price}"
    assert not any(p.is_visible(f".pm {x}") for x in (".pin", ".pgo", ".plv", ".pat", ".psay"))


def _two(stack, p, tpsl):
    """The level's order made of a fixed size, 2 AVAX of 4 held, and a second one at the same price; the page read again."""
    h, oid = stack.hl, _oid_of(stack, tpsl)
    h.position, h.entry = D("4"), D("10.5")
    h.resting[oid].update(pos=False, sz="2")
    h.resting[oid + 500] = dict(h.resting[oid], c="0x" + "9" * 32)
    with stack.desk.trading._lock:
        stack.desk.trading._given.clear()
    p.reload()
    return {oid, oid + 500}


@pytest.mark.parametrize("where", ("block", "tab"))
@pytest.mark.parametrize("tpsl,limit", (("sl", False), ("tp", False), ("sl", True), ("tp", True)),
                         ids=("stop", "target", "stop limit", "take profit limit"))
def test_the_one_shown_is_removed_of_two_from_its_window_read_only_for_one_of_the_limit_kind(stack, browser, r8, where, tpsl,
                                                                                             limit):
    """Of two at one price, « Remove » names the one shown: its oid cancelled, the other left. One of the limit kind: the
    same window without its field nor its Confirm — its size, its price, how far it lies from the mark, « Keep » —, a
    first press never sending anything."""
    p, key = _held(stack, browser), "stop" if tpsl == "sl" else "target"
    if limit:
        stack.hl.resting[_oid_of(stack, tpsl)]["lim"] = "9.9" if tpsl == "sl" else "11.9"
    both = _two(stack, p, tpsl)
    p.route("**/api/strategies/assisted", lambda r: r.fulfill(status=200, content_type="application/json", body=json.dumps(
        {"price": "10.605", "ref": "10.605", "dir": "long", "entry": [], "stop": [], "target": [], "moves": []})))
    line, move = _surface(p, stack, where), f"move_{key}"
    if where == "block":
        el = p.wait_for_selector(PRESS["block"][move] + "[data-shown]", timeout=20000)
        oid = json.loads(el.get_attribute("data-shown"))["oid"]
        el.click()
    else:
        el = p.wait_for_selector(line, state="attached", timeout=20000)
        oid = json.loads(el.get_attribute(f"data-{key}-shown"))["oid"]
        _lg(p, line, move)
    p.wait_for_selector(".pm .prm")
    if limit:
        _read_only(p, key, "2 of 4 AVAX", "$10.000" if key == "stop" else "$12.000")
        p.keyboard.press("Enter")
        p.click(".pm .pno")
        assert p.query_selector(".pm") is None and stack.hl.sent == []
        el.click() if where == "block" else _lg(p, line, move)
    assert p.inner_text(".pm .prm") == ("Remove stop" if tpsl == "sl" else "Remove Target")
    p.click(".pm .prm")
    _toast(p, "Stop removed" if tpsl == "sl" else "Target removed")
    assert _cancelled(stack) == [(1, oid)] and both & set(stack.hl.resting) == both - {oid}


def test_an_order_on_the_book_its_target_removed_then_added_from_the_block(stack, browser):
    """Vincent, 2026-11-29 (« Même en pending order »): the order on the book, its Target removed from its window — its
    limit placed again alone —, then « Set › » its Target again; each « Order updated »."""
    p = _trading(stack, browser, 1280, {"kind": "limit", "entry": "10.2", "stop": "10", "target": "12"})
    p.wait_for_function(PLACE, timeout=15000)
    p.click(GO)
    _head(p, "Long · Limit")
    stack.hl.sent.clear()
    p.click('#oiprep [data-menu="target"]')
    p.wait_for_selector(".pm .prm")
    p.click(".pm .prm")
    _toast(p, "Order updated")
    assert [x["action"]["type"] for x in stack.hl.sent][:1] == ["cancel"]
    assert not [v for v in stack.hl.resting.values() if v.get("tpsl") == "tp"]
    p.wait_for_selector('#oiprep .set[data-menu="target"]', timeout=20000)
    _clear_toasts(p)
    stack.hl.sent.clear()
    p.click('#oiprep .set[data-menu="target"]')
    p.fill(".pm .pin", "12,5")
    p.click(".pm .pmt .pgo")
    _toast(p, "Order updated")
    assert stack.hl.sent[-1]["action"]["grouping"] == "normalTpsl"
    p.wait_for_function("document.querySelector('#oiprep').innerText.indexOf('$12.500') >= 0", timeout=20000)
