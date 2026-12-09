"""A POSITION MANAGED WHERE IT IS SEEN (framing 74, the trading screen, lot 3, « gérer en place »; Vincent, 2026-11-27 « ok »
on the decision page v3): its line — an asset's Positions tab, the top bar's list on every page — offers today's
gestures, each the block's relay call, and ONLY WHERE THE RELAY TAKES IT (§4.3: « un bouton visible correspond à un
geste encore possible »): « Move stop » never on a position opened elsewhere (no risk recorded here, `relay.py`
`_manage`; R7 §1.2), « Move stop » and « Reduce » never while its limit still fills. Its close's review is the block's.
Its account not read, the view says so: its lines greyed (criterion 9). The browser's side: `test_terminal_manage_journey`."""
from __future__ import annotations

import json
import re
from decimal import Decimal as D
from html import unescape

import pytest

from openinterests.app import account_bar
from openinterests.orders import relay as RL
from tests.test_orders_limit import placed
from tests.test_orders_manage import held, play, s  # noqa: F401 — the fixture: the relay over Hyperliquid's double
from tests.test_orders_protections import _browser, s as s_view  # noqa: F401 — the fixture: the desk, the page's reads
from tests.test_orders_relay import A, t  # noqa: F401 — the fixture
from tests.test_terminal_account import BOOK, STATES, _fig
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam


def _line(html: str, coin: str) -> str:
    """The line of `coin` in a tab or a list, its own markup only."""
    start = html.index(f'data-coin="{coin}"')
    nxt = [i for i in (html.find('<div class="apr"', start), html.find('<div class="apc"', start),
                       html.find('<div class="pcmp"', start)) if i > 0]
    return html[start:min(nxt)] if nxt else html[start:]


def _gestures(line: str) -> list:
    return re.findall(r'data-lg="(\w+)"((?: disabled)?)', line)


@pytest.mark.usefixtures("r7")                 # R7's rule, pinned (tests/conftest.py)
def test_the_relay_s_own_rules_say_what_a_line_offers():
    """`relay.line_gestures`: « Move stop » on a trade whose risk is recorded here only; neither it nor « Reduce » while
    its limit's rest is on the book (by the cloid its entry recorded); « Set Target » any position's but while it fills
    (its Target attached to the limit)."""
    yes = {"reduce": True, "set_target": True, "remove_stop": False, "remove_target": True}
    filling = {"reduce": False, "set_target": False, "remove_stop": False, "remove_target": False}
    assert RL.line_gestures(None, []) == dict(yes, move_stop=False, managed=False)                # opened elsewhere
    assert RL.line_gestures({"stop": "10", "risk": "0.6"}, []) == dict(yes, move_stop=True, managed=True)
    rec = {"stop": "10", "risk": "0.3", "gtc": True, "cloids": {"entry": "0xe"}}
    assert RL.line_gestures(rec, [{"cloid": "0xe"}]) == dict(filling, move_stop=False, managed=True)  # still filling
    assert RL.line_gestures(rec, [{"cloid": "0xother"}]) == dict(yes, move_stop=True, managed=True)   # its rest gone


def test_each_line_offers_today_s_gestures_where_they_are_permitted_in_the_tab_and_in_the_list():
    """Framing 74, §4.3 (the mockup's line): its stop and Target, each a button opening its window — « Set stop »
    without a stop —; « Reduce » and « Close ». A position opened elsewhere: its stop shown, never a button."""
    fig = _fig(STATES, BOOK)
    may = {"ETH": {"move_stop": True, "reduce": True, "set_target": True},
           "SOL": {"move_stop": False, "reduce": True, "set_target": True},
           "xyz:NVDA": {"move_stop": False, "reduce": False, "set_target": False}}
    fig = dict(fig, positions=[dict(p, may=may[p["coin"]]) for p in fig["positions"]])
    #: THE BUTTON'S LIST HAS NONE (framing 88, C21: a line a link to its asset, its gestures there)
    assert "data-lg" not in account_bar.listing(fig)
    for html in (account_bar.tab(fig),):
        eth, sol, nvda = (_line(html, c) for c in ("ETH", "SOL", "xyz:NVDA"))
        assert _gestures(eth) == [("move_stop", ""), ("move_target", ""), ("reduce", ""), ("close", "")]
        assert 'data-lg="move_stop" data-v="1820.0" aria-label="Move stop">$1,820.0<svg' in eth
        assert 'data-lg="move_target" data-v="1650.0" aria-label="Move Target">$1,650.0<svg' in eth
        #: OPENED ELSEWHERE: its stop a price, never a button (R7 §1.2; the relay refuses the move); NO TARGET: « Set
        #: Target » (R7 §1.2: protected, whatever its origin)
        assert _gestures(sol) == [("target", ""), ("reduce", ""), ("close", "")] and "$69.000" in sol
        #: NO STOP: « Set stop »; NO TARGET WHILE ITS LIMIT STILL FILLS: « — » (its Target attached to the limit), « Reduce »
        #: greyed, as the block's
        assert _gestures(nvda) == [("stop", ""), ("reduce", " disabled"), ("close", "")]
    #: WHAT ITS GESTURES ARE MADE OF: its side, its stop and Target as read, its close's review
    eth = _line(account_bar.tab(fig), "ETH")
    assert ' data-dir="short" data-stop="1820.0" data-target="1650.0" data-review="' in eth


def _payload_line(tr, coin="AVAX") -> str:
    return _line(tr.account_read(A)["tab"], coin)


@pytest.mark.usefixtures("r7")                 # R7's rule, pinned (tests/conftest.py)
def test_a_position_opened_elsewhere_never_offers_move_stop_which_the_relay_refuses(s):  # noqa: F811
    """Criterion 7, « une position ouverte ailleurs n'offre pas Move stop »: a position held at Hyperliquid with its stop
    and its Target, no trade of it recorded here — its line offers Move Target, Reduce, Close, never Move stop; and
    the relay, asked, refuses the move for want of the risk (`_manage`)."""
    s.hl_.position, s.hl_.entry = D("2"), D("10.5")
    s.hl_.resting = {7: {"c": "0x" + "1" * 32, "tpsl": "sl", "px": "10", "b": False, "pos": True, "sz": "0.0"},
                     8: {"c": "0x" + "2" * 32, "tpsl": "tp", "px": "12", "b": False, "pos": True, "sz": "0.0"}}
    line = _payload_line(s)
    assert _gestures(line) == [("move_target", ""), ("reduce", ""), ("close", "")] and "$10.000" in line
    assert play(s, "move_stop", price="10.2") == (409, {"say": "The risk per trade is not read"})
    assert s.hl_.sent == []


def test_a_trade_placed_here_offers_move_stop_which_the_relay_takes(s):  # noqa: F811
    held(s)
    assert _gestures(_payload_line(s)) == [("move_stop", ""), ("move_target", ""), ("reduce", ""), ("close", "")]
    assert play(s, "move_stop", price="10.2") == (200, {"done": True, "say": "Stop updated"})


def test_while_its_limit_fills_a_line_offers_neither_move_stop_nor_reduce_as_the_relay_refuses_them(s):  # noqa: F811
    placed(s)
    s.hl_.fill_rest(D("0.5"))
    line = _payload_line(s)
    assert ("move_stop", "") not in _gestures(line) and ("reduce", " disabled") in _gestures(line)
    after = "After the entry · cancel the rest first"
    assert play(s, "move_stop", price="10.1") == (409, {"say": after})
    assert play(s, "reduce", part="0.5", shown="0.5") == (409, {"say": after})


def _template_rows(panel: str) -> list:
    t = re.search(r"<template data-oi-close>(.*?)</template>", panel).group(1)
    return [[unescape(k), unescape(v), c] for c, k, v in
            [(m[1], m[0], m[2]) for m in re.findall(r'<div class="hr"><span>(.*?)</span><b class="([^"]*)">(.*?)</b></div>', t)]]


def test_a_line_s_close_review_is_the_block_s_for_the_same_position(s_view):
    """Criterion 7: Close from a line reviews what the block's Close reviews — the whole position, the limit from the
    mid, its estimates at the same mark (`balances.close_review`, one function for both)."""
    s_ = s_view
    s_.hl.position, s_.hl.entry = D("2"), D("10.2")
    s_.hl.resting = {7: {"c": "0x" + "1" * 32, "tpsl": "sl", "px": "10", "b": False, "pos": True, "sz": "0.0"}}
    v = _browser(s_, s_.desk.shown_view, "AVAX")[0]
    block = _template_rows(v["panel"])
    line = json.loads(unescape(re.search(r'data-review="([^"]*)"', _line(v["account"]["tab"], "AVAX")).group(1)))
    assert block == line and block[0] == ["Close", "2 AVAX · Long · limit 1% from mid", ""]
    assert [r[0] for r in block] == ["Close", "Est. net", "Est. fees"]


def test_an_asset_s_view_says_when_its_account_s_lines_are_not_read(s_view):
    """Criterion 9: the account's read failing within a view (a dex unread, `Unseen`), the view says so — its page
    greys the lines (`oiAccountUnread`) — never the last lines left with their buttons."""
    s_ = s_view

    def unread(account):
        raise RL.Unseen("a dex not read")
    s_.hl.position, s_.hl.entry = D("2"), D("10.2")
    s_.desk.trading.account_read = unread
    v = _browser(s_, s_.desk.shown_view, "BTC")[0]
    assert v.get("account_unread") is True and "account" not in v


def test_the_list_s_own_read_is_its_page_s_reads_now_never_its_last_ones(s_view):
    """Framing 74, §4.3 (« la liste doit porter sa propre relecture »), criterion 9: the top bar's list read again at
    its opening and while open (`?fresh=1`) — the route serves none of the reads its page lately gave (`given`, up to a
    minute): each named again, made by the page now; without it, the minute's read keeps them (lot 1)."""
    from tests.test_orders_desk import B
    from tests.test_terminal_account import _route
    tr = s_view.desk.trading
    s_view.hl.position, s_view.hl.entry = D("2"), D("10.2")
    _route(s_view)                                             # the page's reads given, kept a minute
    with tr.reading():
        kept = tr._route("POST", RL.NOSTOP_PATH, {"reads": None}, None, {}, B, None)[1]
    with tr.reading():
        fresh = tr._route("POST", RL.NOSTOP_PATH, {"reads": None, "fresh": True}, None, {}, B, None)[1]
    assert "reads" not in kept and kept["account"]["n"] == 1
    assert "clearinghouseState" in {b["type"] for b in fresh["reads"]} and "account" not in fresh
    #: THE QUERY THE PAGE SENDS (`ui.LIVE_JS`, `read(true)`) IS THAT BODY, GET OR POST
    seen = []
    tr._answer = lambda method, path, body, headers, store: (seen.append(body), ((200, {}, []), None))[1]
    for method, body in (("GET", {}), ("POST", {"reads": []})):
        tr.answer(method, RL.NOSTOP_PATH, {"fresh": ["1"]}, body, None, None)
        tr.answer(method, RL.NOSTOP_PATH, {}, body, None, None)
    assert [b.get("fresh") for b in seen] == [True, None, True, None]
