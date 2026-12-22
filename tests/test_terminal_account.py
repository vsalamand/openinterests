"""THE ACCOUNT ON EVERY PAGE AND UNDER AN ASSET'S CHART (framing 74, the trading screen, lot 1; Vincent, 2026-11-27 « ok »
on the decision page v3): the top bar's Available — Portfolio's own figure on the same reads (criterion 5) — and its
positions button — their number and the sum of their P&L, a click listing them (criterion 4) —; an asset's Positions
tab, the ACCOUNT's positions, whatever the asset shown, first among the tabs (criterion 3; inventory §4.6); « Set stop »
on the line of a position without a stop, the banner gone (decision of 2026-11-27). Read by the browser, never by the
server (§4.3), from the reads the pause already makes and the account's mode and spot state."""
from __future__ import annotations

import html
import json
import re
from decimal import Decimal as D

import pytest

from openinterests.app import account_bar, portfolio_page as pf
from openinterests.orders.relay import NOSTOP_PATH, held_positions
from tests.test_orders_desk import B
from tests.test_orders_protections import _browser, _mine, s  # noqa: F401 — the fixture
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam


def _pos(coin, szi, entry, value, pnl, roe, liq="8.0", lev=5):
    return {"type": "oneWay", "position": {"coin": coin, "szi": szi, "entryPx": entry, "positionValue": value,
                                           "unrealizedPnl": pnl, "returnOnEquity": roe, "liquidationPx": liq,
                                           "leverage": {"type": "isolated", "value": lev}, "marginUsed": "1"}}


def _state(rows, withdrawable="100.0", value="500.0"):
    return {"withdrawable": withdrawable, "marginSummary": {"accountValue": value}, "assetPositions": rows}


def _stop(coin, px, *, pos=True):
    return {"coin": coin, "isTrigger": True, "reduceOnly": True, "isPositionTpsl": pos, "orderType": "Stop Market",
            "triggerPx": px, "sz": "0.0", "side": "A"}


def _tp(coin, px):
    return dict(_stop(coin, px), orderType="Take Profit Market")


def _fig(states, book):
    return account_bar.figures(held_positions(states, book), states, "default", SPOT)


STATES = {"": _state([_pos("ETH", "-0.5", "1768.0", "865.05", "18.95", "0.107", "2078.3"),
                      _pos("SOL", "6", "71.5", "439.284", "10.28", "0.12", "58.74")], withdrawable="1500.0"),
          "xyz": _state([_pos("xyz:NVDA", "2", "180", "370", "10", "0.05", "150", lev=10)], withdrawable="568.87")}
BOOK = [_stop("ETH", "1820.0"), _tp("ETH", "1650.0"), _stop("SOL", "69.0")]
SPOT = {"balances": [{"coin": "USDC", "total": "0"}], "tokenToAvailableAfterMaintenance": [[0, "0"]]}


def test_each_position_of_the_account_as_hyperliquid_states_it_its_stop_the_active_one():
    fig = _fig(STATES, BOOK)
    got = {p["coin"]: p for p in fig["positions"]}
    assert list(got) == ["ETH", "SOL", "xyz:NVDA"]
    eth = got["ETH"]
    assert (eth["long"], eth["size"], eth["entry"], eth["pnl"], eth["roe"], eth["liq"], eth["lev"]) == (
        False, D("0.5"), D("1768.0"), D("18.95"), D("0.107"), D("2078.3"), 5)
    assert eth["mark"] == D("865.05") / D("0.5") and eth["stop"] == D("1820.0") and eth["target"] == D("1650.0")
    #: NO STOP: none said — never the plan's, never a waiting one (`protections.stops`)
    assert got["xyz:NVDA"]["stop"] is None and got["xyz:NVDA"]["target"] is None
    waiting = [_stop("xyz:NVDA", "170", pos=False), {"coin": "xyz:NVDA", "reduceOnly": False, "isTrigger": False,
                                                       "isPositionTpsl": False, "orderType": "Limit"}]
    nv = {p["coin"]: p for p in _fig(STATES, BOOK + waiting)["positions"]}["xyz:NVDA"]
    assert nv["stop"] is None


def test_available_is_portfolio_s_figure_on_the_same_reads():
    """Criterion 5: the bar's figure = `portfolio_page.free_to_trade` of the same read — a standard account the sum of its
    dexes' free margin, a unified one its USDC available; the mode not served, None (never zero)."""
    book = {"mode": "default", "dexes": {d: {"positions": True, "value": D(st["marginSummary"]["accountValue"]),
                                              "usable": D(st["withdrawable"])} for d, st in STATES.items()}}
    assert account_bar.available(STATES, "default", SPOT) == pf.free_to_trade(pf.balances(book, SPOT)) == D("2068.87")
    unified = {"balances": [{"coin": "USDC", "total": "900"}], "tokenToAvailableAfterMaintenance": [[0, "812.5"]]}
    assert account_bar.available(STATES, "unifiedAccount", unified) == D("812.5")
    assert account_bar.available(STATES, "portfolioMargin", SPOT) is None


def test_the_bar_says_the_count_and_the_sum_of_the_p_and_l_and_nothing_else():
    """Vincent's decision of 2026-11-27: the positions button its count and P&L only — no « no stop » mark, no alert."""
    fig = _fig(STATES, BOOK)
    bar = account_bar.bar(fig)
    text = " ".join(re.sub(r"<[^>]+>", " ", bar).split())
    #: THE BUTTON LEFT OF AVAILABLE, WHICH NEVER MOVES (framing 88, C21)
    assert text == "3 positions +$39.23 Available $2,068.87"
    assert 'data-sheet="oipos"' in bar and "stop" not in bar.lower()
    #: NO POSITION: Available alone
    assert " ".join(re.sub(r"<[^>]+>", " ", account_bar.bar({"positions": [], "available": D("5")})).split()) == \
        "Available $5.00"
    #: A P&L NOT STATED: « — », never a partial sum
    some = dict(fig, positions=fig["positions"][:1] + [dict(fig["positions"][1], pnl=None)])
    assert "+$" not in account_bar.bar(some).split("posb")[1]


def test_a_position_without_a_stop_says_set_stop_on_its_line_its_window_in_place():
    """The banner « <COIN> position has no stop · Set stop » left (decision of 2026-11-27): its gesture on the line —
    in the tab and in the button's list —, its stop's window opened there (framing 74, lot 3: « Poser un stop […] le
    même panneau »; until lot 3, a link to the position's page, `#stop`)."""
    fig = _fig(STATES, BOOK)
    #: THE BUTTON'S LIST NO LONGER (framing 88, C21: « Je veux juste voir quelle est l'asset, quelle est la direction,
    #: quel est le PNL et le pourcentage, c'est tout »): its line leads to the asset, where « Set stop » is
    assert "Set stop" not in account_bar.listing(fig)
    for html in (account_bar.tab(fig),):
        line = html[html.index('data-coin="xyz:NVDA"'):]
        assert 'class="setstp lgk" data-lg="stop" title="Set stop">' in line and '<span class="lgs">Set stop</span>' in line
        eth = html[html.index('data-coin="ETH"'):html.index('data-coin="SOL"')]
        assert "Set stop" not in eth and "$1,820.0" in eth


def test_the_tab_has_the_position_tab_s_figures_for_every_position():
    fig = _fig(STATES, BOOK)
    tab = account_bar.tab(fig)
    assert [re.sub(r"<[^>]+>", "", x) for x in re.findall(r'<span class="th">(.*?)</span>', tab)] == [
        "Asset", "Size", "Entry · Mark", "P&amp;L", "Liq. price", "Stop", "Target", ""]
    rows = re.findall(r'<div class="apr" data-coin="([^"]+)"', tab)
    assert rows == ["ETH", "SOL", "xyz:NVDA"]
    eth = re.search(r'<div class="apr" data-coin="ETH"[^>]*>(.*?)</div>', tab).group(1)
    eth = " ".join(re.sub(r"<[^>]+>", " ", eth).split())
    assert eth == "ETH Short 5× 0.5 ETH $865.05 $1,768.0 $1,730.1 +$18.95 +10.7% $2,078.3 $1,820.0 $1,650.0 Reduce or close Reduce Close"
    #: an asset's page link on each name
    assert '<a class="pnm" href="/asset/xyz-nvda/">' in tab
    assert account_bar.tab({"positions": [], "available": None}) == ""


def _route(s):
    """The top bar's read as its page asks it (`ui.LIVE_JS`, `oiNoStop`): the reads it lacks named, made by the page."""
    reads, seen = None, []
    for _ in range(4):
        with s.desk.trading.reading():
            status, out, _h = s.desk.trading._route("POST", NOSTOP_PATH, {"reads": reads}, None, {}, B, None)
        assert status == 200
        if not out.get("reads"):
            return out, seen
        seen += [b["type"] for b in out["reads"]]
        reads = (reads or []) + [[b, s.info_(b)] for b in out["reads"]]
    raise AssertionError("reads named again and again")


def test_the_route_and_an_asset_s_view_draw_the_account_from_the_browser_s_reads(s):  # noqa: F811
    """§4.3: the server never reads the account for a display — the top bar's read is the browser's, the pause's own
    reads plus the account's mode and spot state (the two it adds, named: criterion 13)."""
    s.hl.position, s.hl.entry = D("2"), D("10.2")
    s.hl.resting = {7: {"c": "0x" + "1" * 32, "tpsl": "sl", "px": "10", "b": False, "pos": True, "sz": "0.0"}}
    s.server_.clear()
    out, seen = _route(s)
    assert _mine(s) == []
    assert set(seen) == {"clearinghouseState", "frontendOpenOrders", "userAbstraction", "spotClearinghouseState"}
    acc = out["account"]
    assert out["coins"] == [] and acc["n"] == 1 and 'data-coin="AVAX"' in acc["tab"]
    assert " ".join(re.sub(r"<[^>]+>", " ", acc["bar"]).split()).startswith("1 position ")
    assert acc["bar"].endswith('<span class="avl"><i>Available</i><b>$1,000.00</b></span>')
    v = _browser(s, s.desk.shown_view, "AVAX")[0]
    assert v["account"]["n"] == 1 and "Positions" not in v["panes"] and v["counts"]["Positions"] == 1
    assert v["active"] == "Positions" and _mine(s) == []


def test_an_order_on_xyz_without_a_position_is_read_in_the_bar_s_one_round(s):  # noqa: F811
    """Framing 88, C21: the orders of each of Portfolio's dexes read, a position held there or not — in the first round,
    beside the states (no round added: the pause's state first, then the account's mode and spot state with the two
    orders' reads, as before with its mode and spot state alone). Its order's line: its side, « Limit » and its price, a
    link to its asset's page."""
    real = s.info_
    googl = {"coin": "xyz:GOOGL", "oid": 9, "side": "B", "limitPx": "172.5", "sz": "5", "isTrigger": False,
             "isPositionTpsl": False, "reduceOnly": False, "orderType": "Limit", "triggerPx": "0.0"}
    s.info_ = lambda body: [googl] if body["type"] == "frontendOpenOrders" and body.get("dex") == "xyz" else real(body)
    asked, reads = [], None
    for _ in range(4):
        with s.desk.trading.reading():
            status, out, _h = s.desk.trading._route("POST", NOSTOP_PATH, {"reads": reads}, None, {}, B, None)
        if not out.get("reads"):
            break
        asked.append(sorted((b["type"], b.get("dex", "")) for b in out["reads"]))
        reads = (reads or []) + [[b, s.info_(b)] for b in out["reads"]]
    assert asked == [[("clearinghouseState", "")],
                     [("frontendOpenOrders", ""), ("frontendOpenOrders", "xyz"), ("spotClearinghouseState", ""),
                      ("userAbstraction", "")]]
    acc = out["account"]
    assert (acc["n"], acc["k"]) == (0, 1) and _mine(s) == []
    assert " ".join(re.sub(r"<[^>]+>", " ", acc["bar"]).split()) == "1 order Available $1,000.00"
    assert '<div class="aplh">Open orders</div><a class="apl" href="/asset/xyz-googl/" data-coin="xyz:GOOGL"' in acc["list"]
    assert '<span class="pos">Buy</span>' in acc["list"] and "<i>Limit</i><b>$172.50</b>" in acc["list"]
    #: A STOP OR A TARGET PROTECTS A POSITION: never an order of its own
    assert account_bar.pending([_stop("ETH", "1820.0"), _tp("ETH", "1650.0"), googl]) == [
        {"coin": "xyz:GOOGL", "long": True, "kind": "Limit", "px": D("172.5")}]


@pytest.mark.parametrize("flags, dollars, said, moves", [
    ({"sz": "0.0", "isPositionTpsl": True, "oid": 7}, "−$20.00", None, True),
    ({"sz": "2", "isPositionTpsl": False, "oid": 7}, "−$20.00", "2", True),
    ({"sz": "0.5", "isPositionTpsl": False, "oid": 7}, "−$5.00", "0.5", True),
    ({"sz": "0.5", "isPositionTpsl": False, "oid": 7, "orderType": "Stop Limit"}, "−$5.00", "0.5", False),
    #: WHICH ONE THE RELAY WOULD MOVE NOT KNOWN (an order without its id): no size said, no « Move »
    ({"sz": "0.5", "isPositionTpsl": False, "oid": None}, "N/A", None, False)])
def test_a_stop_s_dollars_are_for_the_size_its_order_covers(flags, dollars, said, moves):
    """The position's own stop: its dollars alone. A stop of a fixed size: that size and its dollars, moved as any other."""
    eth = {"coin": "ETH", "long": True, "size": D("2"), "value": D("3600"), "entry": D("1800"), "mark": D("1800"), "pnl": D(0),
           "roe": D(0), "liq": None, "lev": 5, "stop": D("1790"), "target": None,
           "may": {k: True for k in ("move_stop", "reduce", "set_target", "managed", "remove_stop", "remove_target")}}
    book = [dict(_stop("ETH", "1790"), reduceOnly=True, isTrigger=True, **flags)]
    fig = account_bar.figures([eth], {}, "default", SPOT, orders=account_bar.pending(book))
    row = account_bar.payload(fig)["pf"]
    cell = re.search(r'data-l="Stop">(.*?)data-l="Target"', row).group(1)
    assert dollars in cell and ("ETH</span>" in cell) == bool(said) and (not said or f">{said} ETH<" in cell)
    assert (re.search(r'data-cover="([^"]+)"', cell) or [None, None])[1] == (said or ("N/A" if dollars == "N/A" else None))
    assert dollars != "N/A" or "$20.00" not in cell
    assert ("Move stop" in cell) == moves and 'data-lg="move_stop"' in cell and (" data-fix" in cell) == (dollars == "N/A")
    (shown,) = re.findall(r' data-shown="([^"]+)"', cell) or [None]
    assert (json.loads(html.unescape(shown)) if shown else None) == (None if flags["oid"] is None else {
        "oid": 7, "px": "1790", "sz": flags["sz"], **({"limit": True} if not moves else {})})


@pytest.mark.parametrize("k", ("stop", "target"))
def test_each_of_several_stops_or_targets_has_its_own_button_naming_its_order(k):
    """Three at three prices, the position's own first (the relay's choice): each line's button its price, its order, its
    size; the row's own names the first. One of the limit kind: read and removed, its button never « Move »."""
    kind, px = (_stop, ("1790", "1780", "1770")) if k == "stop" else (_tp, ("1810", "1820", "1830"))
    p = {"coin": "ETH", "long": True, "size": D("2"), "value": D("3600"), "entry": D("1800"), "mark": D("1800"), "pnl": D(0),
         "roe": D(0), "liq": None, "lev": 5, "stop": None, "target": None, k: D(px[1]), f"{k}_shown": {"oid": 5, "px": px[1], "sz": "1"},
         "may": {x: True for x in ("move_stop", "reduce", "set_target", "managed", "remove_stop", "remove_target")}}
    book = [dict(kind("ETH", x), reduceOnly=True, isTrigger=True, isPositionTpsl=i == 7, sz=z, oid=i, **more)
            for x, i, z, more in ((px[1], 5, "1", {}), (px[2], 6, "0.5", {"orderType": "Stop Limit" if k == "stop" else "Take Profit Limit"}),
                                  (px[0], 7, "0.0", {}))]
    row = account_bar.payload(account_bar.figures([p], {}, "default", SPOT, orders=account_bar.pending(book)))["pf"]
    cell = re.search(rf'data-l="{k.capitalize()}">(.*?)<(?:span role="cell"|button type="button" class="pfb")', row).group(1)
    buttons = [dict(re.findall(r'([\w-]+)="([^"]*)"', b)) for b in re.findall(r"<button ([^>]+)>", cell)]
    assert [(b["data-lg"], b["data-v"], json.loads(html.unescape(b["data-shown"]))["oid"], b.get("data-cover")) for b in buttons] == [
        (f"move_{k}", px[0], 7, None), (f"move_{k}", px[1], 5, "1"), (f"move_{k}", px[2], 6, "0.5")]
    move, read = {"stop": ("Move stop", "Stop"), "target": ("Move Target", "Target")}[k]
    assert [b["aria-label"] for b in buttons] == [move, move, read]
    assert json.loads(html.unescape(re.search(rf'data-{k}-shown="([^"]+)"', row).group(1)))["oid"] == 7
    #: WHAT THE RELAY WOULD NOT TAKE IS NO BUTTON
    p["may"] = {"move_stop": True}
    row = account_bar.payload(account_bar.figures([p], {}, "default", SPOT, orders=account_bar.pending(book)))["pf"]
    assert row.count(f'data-lg="move_{k}"') == 2


def test_an_order_without_its_id_names_none_and_breaks_no_page():
    from openinterests.orders import relay
    state = {"assetPositions": [{"position": {"coin": "ETH", "szi": "2", "entryPx": "1800"}}]}
    (p,) = relay.held_positions({"": state}, [dict(_stop("ETH", "1790"), reduceOnly=True, isTrigger=True, oid=None)])
    assert p["stop"] == D("1790") and p["stop_shown"] is None


@pytest.mark.parametrize("long", (True, False))
@pytest.mark.parametrize("k", ("stop", "target"))
@pytest.mark.parametrize("sizes, said, dollars", [(["10"], ["5"], ["25"]), (["10", "8"], ["5", "5"], ["25", "25"]), (["10", "2"], ["5", "2"], ["25", "10"])])
def test_an_order_larger_than_the_position_says_what_is_open(long, k, sizes, said, dollars):
    """Five held, an order resting for ten: it closes five at most, as reduce-only does (`trades.covered`)."""
    px, sign = "105" if (k == "target") == long else "95", "+" if k == "target" else "−"
    p = {"coin": "ETH", "long": long, "size": D(5), "value": D(500), "entry": D(100), "mark": D(100), "pnl": D(0), "roe": D(0), "liq": None,
         "lev": 5, "stop": None, "target": None, k: D(px), "may": {x: True for x in ("move_stop", "reduce", "managed", "remove_stop", "remove_target")}}
    kind = _stop if k == "stop" else _tp
    book = [dict(kind("ETH", px), reduceOnly=True, isTrigger=True, isPositionTpsl=False, sz=z, oid=i) for i, z in enumerate(sizes, 1)]
    row = account_bar.payload(account_bar.figures([p], {}, "default", SPOT, orders=account_bar.pending(book)))["pf"]
    cell = re.search(rf'data-l="{k.capitalize()}">(.*?)<(?:span role="cell"|button type="button" class="pfb")', row).group(1)
    assert re.findall(r'class="hat \w+">([^<]+)<', cell) == [f"{sign}${x}.00" for x in dollars]
    whole = k == "target" and len(sizes) == 1                       # a Target of the whole position: its dollars alone
    assert re.findall(r'class="cvr">([\d.]+) ETH<', cell) == ([] if whole else said)
    #: WHAT EACH ONE'S WINDOW SAYS OF ITS SIZE: a stop's always, a Target's when it covers less than the position
    assert re.findall(r'data-cover="([^"]+)"', cell) == [x for x in said if k == "stop" or x != "5"]


def test_an_order_on_xyz_found_by_the_discovery_is_one_order_and_a_spot_order_none(s):  # noqa: F811
    """Review of 73fa44c1: on Testnet (more builders' dexes than DEXES_READ, found by the account's fills and funding),
    xyz read first for the bar's orders AND found by a recent fill was read again and its order counted twice —
    « 2 orders » for one. One order, one line. And a spot order (`@…`, Hyperliquid's own dex's list) is no market of an
    asset's page: never a line."""
    real = s.info_
    googl = {"coin": "xyz:GOOGL", "oid": 9, "side": "B", "limitPx": "172.5", "sz": "5", "isTrigger": False,
             "isPositionTpsl": False, "reduceOnly": False, "orderType": "Limit", "triggerPx": "0.0"}
    spot = dict(googl, coin="@107", oid=10, limitPx="0.5")
    s.hl.fills = [{"coin": "xyz:GOOGL", "px": "170", "sz": "1", "side": "B", "time": s.desk.trading._ms() - 60_000,
                   "oid": 1, "tid": 1, "fee": "0", "startPosition": "0", "crossed": True}]

    def info(body):
        if body["type"] == "perpDexs":                  # more than DEXES_READ: the discovery's branch
            return [None] + [{"name": f"d{i}"} for i in range(20)]
        if body["type"] == "frontendOpenOrders":
            return [googl] if body.get("dex") == "xyz" else [spot] if not body.get("dex") else []
        return real(body)
    s.info_ = info
    s.desk.trading._perp = None
    out, _seen = _route(s)
    acc = out["account"]
    #: (Available aside: the double states the same balance for every dex it is asked)
    assert " ".join(re.sub(r"<[^>]+>", " ", acc["bar"]).split()).startswith("1 order Available ")
    assert acc["k"] == 1 and acc["list"].count('class="apl"') == 1 and "@107" not in acc["list"]


def test_an_asset_s_view_opens_on_the_account_s_positions_whatever_the_asset(s):  # noqa: F811
    """Criterion 3: a page of an asset NOT held, the account holding another — its Positions tab the account's, open."""
    s.hl.position, s.hl.entry = D("2"), D("10.2")
    v = _browser(s, s.desk.shown_view, "BTC")[0]
    assert v["account"]["n"] == 1 and v["active"] == "Positions" and 'data-coin="AVAX"' in v["account"]["tab"]
    s.hl.position = D(0)
    v = _browser(s, s.desk.shown_view, "BTC")[0]
    assert v["account"]["n"] == 0 and v["active"] == "Positions" and v["counts"]["Positions"] == 0


def test_the_tab_s_lines_follow_the_price_as_the_position_s_panel():
    """Review of lot 1, finding 1: the tab and the button's list follow each tick of the order network (`ui.LIVE_JS`,
    `held`) — its mark, P&L and ROE — never a second, older P&L beside the panel's."""
    fig = dict(_fig(STATES, BOOK), net="main")
    for html in (account_bar.tab(fig), account_bar.listing(fig)):
        eth = re.search(r'<(?:div class="apr"|a class="apl" href="[^"]+") data-coin="ETH"([^>]*)>', html).group(1)
        assert eth.startswith(' data-net="main" data-kind="held" data-entry="1768.0" data-size="-0.5" data-lev="5"')
        assert "<span data-pnl>+$18.95</span>" in html and "data-pct data-tone" in html and "data-px" in html


def test_an_account_not_trading_here_has_no_top_bar(s):  # noqa: F811
    """Review of lot 1, finding 3: none enabled, or its agent expired, the route and the view say so (`account`
    None): the page takes the bar away, never leaves its last figures."""
    from openinterests.orders import state as ST
    ST.State(s.root, B, "testnet").set_agent({"address": "0x" + "e5" * 20, "valid_until": 1})
    with s.desk.trading.reading():
        status, out, _h = s.desk.trading._route("POST", NOSTOP_PATH, {"reads": None}, None, {}, B, None)
    assert (status, out) == (200, {"coins": [], "account": None})
    assert _browser(s, s.desk.shown_view, "AVAX")[0]["account"] is None


def test_available_counts_portfolio_s_dexes_only(s):  # noqa: F811
    """Review of lot 1, finding 5: a dex Hyperliquid lists that Portfolio does not read (`trades.DEXES`, the account's
    own) is never added to Available."""
    real = s.info_

    def info(body):
        if body["type"] == "perpDexs":
            return [None, {"name": "xyz"}, {"name": "far"}]
        got = real(body)
        if body["type"] == "clearinghouseState" and body.get("dex") == "far":
            return dict(got, withdrawable="777.0")
        return got
    s.info_ = info
    out, _seen = _route(s)
    assert " ".join(re.sub(r"<[^>]+>", " ", out["account"]["bar"]).split()) == "Available $2,000.00"


def test_a_ticket_s_answer_never_writes_the_asset_s_own_position_over_the_account_s(s):  # noqa: F811
    """Second review of lot 1: a change of the ticket answers with its view drawn after it (`fill`): for an account
    trading here, no Positions pane in it — the account's lines stay as drawn, never the asset's alone."""
    from tests.test_orders_desk import _as_b
    s.hl.position, s.hl.entry = D("2"), D("10.2")
    s.hl.resting = {7: {"c": "0x" + "1" * 32, "tpsl": "sl", "px": "10", "b": False, "pos": True, "sz": "0.0"}}
    _browser(s, s.desk.shown_view, "AVAX")
    out = _as_b(s, s.desk.shown_view, "AVAX", fill=True)
    assert "panes" in out and "Positions" not in out["panes"] and "Positions" not in out.get("counts", {})


#: THE COMPONENTS THE TOP BAR'S LINES SHARE WITH THE APP (the side's pill, the market's logo and name)
SHARED = {"logo", "pill", "side", "short", "grow", "pos", "neg", "td", "th", "dex", "ich"}


def test_the_bar_s_classes_are_its_own_never_another_page_s():
    """Integration CI of #1560 (`test_css_collisions`): the positions button was `.pbtn`, Profile's and Portfolio's
    full-width button — each restyled the other; « Set stop » was `a.pset`, Portfolio › Settings' row (54 px high, its
    border). Every class the bar, its list and the tab draw, the shared components aside, is styled by the account
    bar's own rules only."""
    import importlib
    from openinterests.app import ui
    fig = _fig(STATES, BOOK)
    html = account_bar.bar(fig) + account_bar.listing(fig) + account_bar.tab(fig)
    drawn = {c for v in re.findall(r'class="([^"]+)"', html) for c in v.split()} - SHARED
    start, end = ui.CSS.index("/* THE ACCOUNT IN THE TOP BAR"), ui.CSS.index("/* AN ASSET'S POSITIONS TAB, THE ACCOUNT'S")
    own_end = ui.CSS.index("}}", end) + 2
    others = ui.CSS[:start] + ui.CSS[own_end:]
    for mod, name in (("app.profile_page", "CSS"), ("app.trade_view", "CSS"), ("app.market_page", "CSS"),
                      ("app.columns", "CSS"), ("app.columns", "POP_CSS"), ("app.asset_page", "CSS"),
                      ("app.markets_filters", "CSS")):
        others += getattr(importlib.import_module(f"openinterests.{mod}"), name, "")
    clash = sorted(c for c in drawn if re.search(rf"\.{re.escape(c)}(?![\w-])", others))
    assert clash == [], clash
