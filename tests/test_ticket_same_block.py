"""THE TICKET ALWAYS THE SAME BLOCK (framing 88, C17, Vincent 2026-12-08 16:06 UTC, on Mainnet, META xyz: « il faut mettre
une target et un stop avant. Je pense que ça va pas du tout. […] Ça, ça doit être toujours le même bloc. Pourquoi il y a
différents états » ; « il y a encore le i à côté de la barre de max size »; then « une fois que j'ai passé l'ordre,
pourquoi je ne vois plus, à côté de stop et target, le PNL ? »).

- The size gauge always there, without a Stop nor a Target as with them: its 100 % without a stop the served rule's (the
  free margin at the leverage, or the trading capital) at the limit a quote would take — a blank ticket's sheet
  refused « Set a size » (`sizing.NO_SIZE`) and the gauge was never drawn. No 100 % read (the margin unread, a dex whose
  collateral is not USDC): drawn at 0 %, disabled. No ⓘ beside it.
- The same lines in every state: Size, the gauge, Stop, Target, RR, Funding, Liq. price — « — » while nothing is read.
- A position's Stop and Target say their P&L beside them, as the ticket's, by the same rule (`asset_page.level_pnl`)."""
from __future__ import annotations

import json
import os
import re
from decimal import Decimal as D

import pytest

from openinterests.app import asset_page
from openinterests.orders import relay as RL
from tests.test_orders_desk import _as_b, rows
from tests.test_ticket_optional_levels import _labels, _ticket
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam

#: THE TICKET'S LINES, THE SAME IN EVERY STATE (the Testnet price above them on the two networks' scene)
#: THE FIGURES GROUP WITH MARGIN AND FEES (framing 106, lot 6)
LINES = ["Leverage", "Size", "Stop", "Target", "RR", "Funding", "Liq. price", "Margin", "Fees"]


def _gauge(panel: str) -> str:
    return re.search(r'<div class="sgz[^"]*".*?<span class="sgp">.*?</span></div>', panel, re.S).group(0)


def test_a_blank_signed_market_has_its_gauge_the_margin_s_100_at_the_quote_s_limit(tmp_path, monkeypatch, sdk_types):
    """No Stop, no Target, no size: $1,000 free at the held 5×, at the limit a quote would take (the ask 10.5 + 0.2 %,
    10.521): 1,000 × 0.98 × 5 ÷ 10.521 → 465.73 AVAX — the same 100 % as once a size is typed."""
    _s, panel, st = _ticket(tmp_path, monkeypatch, {"kind": "market"})
    fig = st["figures"]
    assert st["why"] == "Set a size" and (fig["size_max"], fig["size_max_by"], fig["size_pct"]) == ("465.73", "margin", 0)
    g = _gauge(panel)
    assert 'data-smax="465.73"' in g and "disabled" not in g and "oii" not in g and "data-tip" not in g
    _s, _panel, st = _ticket(tmp_path / "b", monkeypatch, {"kind": "market", "size": "3"})
    assert st["figures"]["size_max"] == "465.73"


def test_a_blank_signed_limit_has_its_gauge_at_its_own_price(tmp_path, monkeypatch, sdk_types):
    _s, panel, st = _ticket(tmp_path, monkeypatch, {"kind": "limit", "entry": "10.2"})
    assert st["figures"]["size_max"] == "480.39"                     # 1,000 × 0.98 × 5 ÷ 10.2
    assert 'data-smax="480.39"' in _gauge(panel)


@pytest.mark.parametrize("why", (ValueError(RL.NOT_USDC), OSError("unread")), ids=("not-usdc", "unread"))
def test_no_100_read_the_gauge_drawn_disabled_at_0(tmp_path, monkeypatch, sdk_types, why):
    def refuse(*_a, **_k):
        raise why
    monkeypatch.setattr(RL.Trading, "free", refuse)
    _s, panel, st = _ticket(tmp_path, monkeypatch, {"kind": "market"})
    assert not st["figures"].get("size_max")
    g = _gauge(panel)
    assert 'class="sgz off"' in g and "data-smax" not in g and " disabled" in g and "<b>0</b>%" in g


def test_the_ticket_s_lines_are_the_same_in_every_state(tmp_path, monkeypatch, sdk_types):
    """Blank, a size alone, a stop and a Target with it: the same lines, Funding « N/A » until a size is read."""
    got = []
    for i, changes in enumerate(({"kind": "market"}, {"kind": "market", "size": "3"},
                                 {"kind": "market", "size": "3", "stop": "10", "target": "12"})):
        _s, panel, _st = _ticket(tmp_path / str(i), monkeypatch, changes)
        got.append([x for x in _labels(panel) if x != "Testnet price"])
        assert 'class="sgz' in panel
        if i == 0:
            assert rows(panel)["Funding"] == rows(panel)["RR"] == rows(panel)["Liq. price"] == rows(panel)["Margin"] == "N/A"
    assert got == [LINES] * 3, got


def test_a_market_not_traded_keeps_the_same_lines(monkeypatch):
    monkeypatch.setattr("openinterests.execution.network.where", lambda: "Testnet")
    page = asset_page.prepare_panel({"coin": "AVAX", "not_traded": True, "draft": {"kind": "market"}})
    assert [r for r in re.findall(r'<div class="hr[^"]*"[^>]*><span>([^<]+)', page)] == LINES
    assert 'class="sgz off"' in page


def test_a_position_s_stop_and_target_say_their_p_and_l_as_the_ticket_s():
    """3 AVAX long from 10.521, its stop 10 and its Target 12: −$1.56 and +$4.44, the ticket's own figures at the same size
    and price (`level_pnl`, the rule the ticket's gain and risk are)."""
    state = {"coin": "AVAX", "panel": "filled", "trade": {"direction": "long"}, "signed": True,
             "held": {"held": {"entry": "10.521", "size": "3", "risk": "1.563"}, "rows": [],
                      "block": {"stop": "10", "target": "12", "mark": "10.6", "stop_sizes": ["3"], "sale": True,
                                "leverage": 5}}}
    out, _acts, _last = asset_page._block_position(state)
    stop = re.search(r'data-row="stop">.*?</b></div>', out, re.S).group(0)
    target = re.search(r'data-row="target">.*?</b></div>', out, re.S).group(0)
    assert '<b class="hwb"><em class="hat neg">−$1.56</em>' in stop
    assert '<b class="hwb"><em class="hat pos">+$4.44</em>' in target
    #: THE TICKET'S, SAME SIZE, SAME PRICE: its gain the same function, its risk the quote's size × distance
    assert asset_page._target_gain({"qty": "3", "at": "10.521"}, {"target": "12"}) == '<em class="hat pos" data-tv>+$4.44</em>'
    assert (D("3") * abs(D("10.521") - D("10"))).quantize(D("0.01")) == D("1.56")
    #: A SHORT'S: its stop above, its Target below
    state["trade"]["direction"] = "short"
    state["held"]["held"]["size"] = "-3"
    state["held"]["block"].update(stop="11", target="9")
    out, _acts, _last = asset_page._block_position(state)
    assert '<em class="hat neg">−$1.44</em>' in out and '<em class="hat pos">+$4.56</em>' in out


@pytest.mark.parametrize("cover", (["3599"], [], ["18540"]), ids=("part", "none", "whole"))
def test_no_orange_word_in_the_position_each_line_its_plain_value(cover):
    """Framing 88, C18 (Vincent, 2026-12-08, ENA: « 3599 of 18540 » beside the Stop, « covers 3599 of 18540 » on Risk —
    « ces messages orange-là […] tu les enlèves »): the Stop its P&L and its price, the Target the same, Risk its
    amount, whatever covers the position; no amber word in the block."""
    state = {"coin": "ENA", "panel": "filled", "trade": {"direction": "long"},
             "held": {"held": {"entry": "0.09", "size": "18540", "risk": "185.4"}, "rows": [],
                      "block": {"stop": "0.08", "target": "0.1", "mark": "0.091", "stop_sizes": cover, "sale": False,
                                "leverage": 5}}}
    out, _acts, _last = asset_page._block_position(state)
    got = rows(out)
    assert 'class="amb"' not in out and "of 18540" not in out and "resting" not in out, out
    assert (got["Stop"], got["Target"]) == ("−$185.40 $0.080000", "+$185.40 $0.10000"), got
    #: NO RISK ROW: the Stop's P&L says it, as in the ticket (« une chose, un seul endroit »)
    assert "Risk" not in got, got
    #: A MOVE OF THE STOP REVIEWED: the Stop's P&L from the entry, struck then new (framing 106, round 3: no « To the stop »)
    state["pending"] = {"kind": "stop", "value": "0.085", "refused": None, "estimates": []}
    out, _acts, _last = asset_page._block_position(state)
    assert 'class="amb"' not in out and "To the stop" not in out
    assert '<s><em class="hat neg">−$185.40</em></s><em class="hat neg">−$92.70</em>' in out, out


def test_fees_and_funding_unread_say_a_dash_never_unknown():
    import inspect
    from openinterests.app import trade_view
    assert '"unknown"' not in inspect.getsource(trade_view)


# -- the journey in a real browser: the signed stack over Hyperliquid's double ----------------------------------------

from tests.test_asset_page import browser  # noqa: E402,F401 — the browser fixture
from tests.test_orders_enable_journey import GO, NO_SIZE_YET, PLACE, _head, _trading, stack  # noqa: E402,F401


def _shape(p) -> list:
    """THE BLOCK'S GEOMETRY: its height, then the top of its gauge and of its button from its own top (framing 88, C17).
    The pre-order review's rows (`#rv`, S1.5, validated by Vincent on 2026-12-18, framing 97) come under the button once a
    ticket has an entry and a size: they are left out of the height, nothing above them moving."""
    return p.evaluate("""() => { const b = document.getElementById('oiprep').getBoundingClientRect();
        const y = s => Math.round(document.querySelector('#oiprep ' + s).getBoundingClientRect().top - b.top);
        const rv = document.getElementById('rv'); const c = rv && getComputedStyle(rv);
        const r = rv ? rv.getBoundingClientRect().height + parseFloat(c.marginTop) + parseFloat(c.marginBottom) : 0;
        return [Math.round(b.height - r), y('.sgz'), y('.bact .go')]; }""")


def _lines(p) -> list:
    return [x for x in p.evaluate("[...document.querySelectorAll('#oiprep > .hr > span')].map(s => s.firstChild"
                                  " ? s.firstChild.textContent : '')") if x != "Testnet price"]


@pytest.mark.render
@pytest.mark.journey
@pytest.mark.real_account
@pytest.mark.parametrize("width", (1280, 400))
def test_a_blank_ticket_s_gauge_types_its_100_then_stop_and_target_keep_the_lines_and_the_position_its_p_and_l(
        stack, browser, width):
    """A ticket opened without Stop nor Target: the gauge is there; moved to 100 % and released, it types the 100 % —
    kept by the server, « Place order » enabled. A Stop and a Target set after: the same lines. Placed, the position
    says beside its Stop and its Target the figures the ticket said, at the same size and price. THE SAME SHAPE IN
    EVERY STATE (framing 88, C17, the ergonomics review of the after captures): blank, a size typed, Stop and Target
    set — the block's height, its gauge and its button where they were; no ⓘ; « Set › » and « Set a size » whatever
    the account."""
    from openinterests.account import files as af
    from openinterests.orders import manual
    shots = os.environ.get("OI_SHOTS")
    p = _trading(stack, browser, width, {"kind": "market"})
    p.wait_for_function(NO_SIZE_YET, timeout=15000)
    p.wait_for_selector("#oiprep .sgz[data-smax]")
    before, top = _lines(p), p.get_attribute("#oiprep .sgz", "data-smax")
    assert before == LINES and not p.query_selector("#oiprep .oii"), before
    assert p.inner_text("#oiprep .bact .go") == "Set a size"
    assert [x.strip() for x in p.eval_on_selector_all("#oiprep .hr b .set", "es => es.map(e => e.textContent)")] == \
        ["Set›", "Set›"]
    shape = _shape(p)
    if shots:
        p.screenshot(path=f"{shots}/c17-blank-{width}.png")
    p.evaluate("""() => { const r = document.querySelector('#oiprep .sgr'); r.value = '100';
        r.dispatchEvent(new Event('input', {bubbles: true})); r.dispatchEvent(new Event('change', {bubbles: true})); }""")
    p.wait_for_function(f"() => document.getElementById('oiszi').dataset.v0 === {json.dumps(top)}", timeout=15000)
    p.wait_for_function(PLACE, timeout=15000)
    with af.account("0x" + "b7" * 20):
        assert manual.draft(stack.root, "AVAX").get("size") == top
    #: A STOP AND A TARGET AT A SIZE THE STOP'S MAX LOSS ($1) ALLOWS: the same lines
    p.fill("#oiszi", "1")
    p.dispatch_event("#oiszi", "change")
    p.wait_for_function("() => document.getElementById('oiszi').dataset.v0 === '1'", timeout=15000)
    assert _shape(p) == shape
    for key, price in (("stop", "10"), ("target", "12")):
        p.click(f'#oiprep [data-menu="{key}"]')
        p.fill(".pm .pin", price)
        p.click(".pm .pmt .pgo")
        p.wait_for_selector(".pm", state="detached")
    p.wait_for_function("() => { const b = document.querySelector('#oiprep [data-row=target] [data-tv]');"
                        " return b && b.textContent.startsWith('+$'); }", timeout=15000)
    p.wait_for_function(PLACE, timeout=15000)
    assert _lines(p) == before and _shape(p) == shape and not p.query_selector("#oiprep .oii")
    risk, gain = p.inner_text("#oiprep [data-rv]"), p.inner_text("#oiprep [data-tv]")
    if shots:
        p.screenshot(path=f"{shots}/c17-stop-target-{width}.png")
    p.click(GO)
    _head(p, "Long")
    #: THE TICKET COUNTED FROM THE PRICE NOW, THE POSITION FROM ITS ENTRY — the double fills at the mid: one figure
    #: (C17: « −$0.52 » in the ticket, « −$0.50 » in the position, the ticket counting from the quote's limit)
    assert (risk, gain) == ("−$0.50", "+$1.50"), (risk, gain)
    p.reload()
    _head(p, "Long")
    p.wait_for_selector('#oiprep [data-row="stop"] em.hat')
    assert p.inner_text('#oiprep [data-row="stop"] em.hat') == risk
    assert p.inner_text('#oiprep [data-row="target"] em.hat') == gain
    if shots:
        p.screenshot(path=f"{shots}/c17-position-{width}.png")


# -- C20: the browser tab's title ---------------------------------------------------------------------------------------

def test_c20_the_tab_title_names_the_price_and_the_asset_every_other_page_open_interests():
    """Framing 88, C20 (Vincent, 2026-12-08, as Hyperliquid's « 659.41 | META (xyz) | Hyperliquid »)."""
    from openinterests.app import ui
    assert asset_page.tab_title("xyz:META", D("659.41")) == "659.41 | META (xyz) | Open Interests"
    assert asset_page.tab_title("BTC", D("91234")) == f"{ui.price_text(D('91234')).lstrip('$')} | BTC | Open Interests"
    assert asset_page.tab_title("xyz:META") == "META (xyz) | Open Interests"           # before a price is read
    assert "<title>Open Interests</title>" in ui.shell("Markets", "Markets", "<p></p>")
    assert "<title>659.41 | META (xyz) | Open Interests</title>" in ui.shell(
        "META", "Markets", "<p></p>", tab=asset_page.tab_title("xyz:META", D("659.41")))
    assert 'data-tab="META (xyz)"' in asset_page.head("xyz:META", None)


@pytest.mark.render
@pytest.mark.journey
def test_c20_the_tab_title_follows_the_header_s_price(browser):  # noqa: F811
    from tests.test_asset_ticket_direct_price import _open as _ena
    p, _data = _ena(browser, 1280, 800)
    px = p.inner_text(".dh .kst [data-px]").strip()
    assert p.title() == f"{px.lstrip('$')} | ENA | Open Interests", (p.title(), px)
    p.evaluate("document.querySelector('.dh .kst [data-px]').textContent = '$0.091234'")
    p.wait_for_function("document.title === '0.091234 | ENA | Open Interests'", timeout=3000)
    p.close()
