"""THE TRADE JOURNAL'S PAGE, drawn by framing 107 (validated by Vincent on 2026-12-22): the total of the trades shown, exact
to the cent and saying what it misses; the period, market, side, result and kind filters and the sort, kept in the address
and through the minute's refresh; « No stop » and « N/A » apart, neither ever a zero; Rename; every name escaped."""
from __future__ import annotations

import json
import re
from decimal import Decimal as D

import pytest

from openinterests.account import insights as I, profiles as P
from openinterests.app import policy, portfolio_page as pf, ui, your_trades as Y
from tests.test_asset_page import browser  # noqa: F401 — the fixture
from tests.test_your_trades import ms

URL = "https://oi.test/portfolio/journal/"
NOW = ms(2026, 12, 18, 14)
MIN, H, DAY = 60_000, 3_600_000, 86_400_000
EVIL = '<img src=x onerror="window.PWNED=1">'


def trade(coin, side, closed, net, *, held=H, fees="0.10", stop=I.STOP_KNOWN, r=None):
    return {"coin": coin, "side": side, "entry": D("100"), "exit": D("101.5"), "size": D("2"), "opened_ms": closed - held,
            "closed_ms": closed, "net": None if net is None else D(net), "fees": None if fees is None else D(fees),
            "stop": stop, "r": r}


#: newest first; exact nets whose cents, summed, would say −$8.02 where their sum is −$8.01
TRADES = [trade("BTC", "Long", NOW - 2 * H, "10.004", held=2 * DAY + H, r="1.20"),
          trade("xyz:GOLD", "Short", NOW - 3 * DAY, "-5.0049", held=22 * MIN, fees="0.204", r="-0.50"),
          trade("BTC", "Short", NOW - 4 * DAY, "-3.0049", held=3 * H + 5 * MIN, stop=I.WITHOUT_STOP),
          trade("ETH", "Long", ms(2026, 11, 20), "-20.0049", held=54_000, fees="0.305", r="-1.10"),
          trade("ETH", "Long", ms(2026, 9, 2), "10.0007", stop=I.NOT_KNOWN)]


def key(t):
    return f'{t["coin"]}@{t["opened_ms"]}-{t["closed_ms"]}'


def record(ts=TRADES, *, costs=((("Shorts",), (1, 2)), (("Under 1h", "Shorts"), (1,))), pays=((("Longs",), (0, 4)),)):
    def row(names, idx):
        sel = [ts[i] for i in idx]
        return {"key": [["x", n] for n in names], "name": " · ".join(names), "n": len(sel),
                "won": sum(1 for t in sel if t["net"] > 0), "dollars": str(sum(t["net"] for t in sel)), "mark": None,
                "trades": [key(t) for t in sel], "r": None}
    kept = [{"k": key(t), "coin": t["coin"], "side": t["side"], "opened_ms": t["opened_ms"], "closed_ms": t["closed_ms"],
             "net": str((t["net"] or D(0)).quantize(D("0.01"))), "stop": t["stop"], "r": t["r"]} for t in ts]
    return {"last": {"status": I.COMPLETE}, "trades": kept,
            "profiles": {"costs": [row(*x) for x in costs], "pays": [row(*x) for x in pays],
                         "one_percent": {"trades": [key(ts[3])], "dollars": "-20.00"}},
            "g1": {"keys": [key(ts[1])], "n": 1, "r": "-0.50"}}


def page(ts=TRADES, rec="own", *, names=None, numbers=(), now=NOW, line="") -> str:
    rec = record(ts) if rec == "own" else rec
    trips = None if ts is None else pf.judged([{k: v for k, v in t.items() if k not in ("stop", "r")} for t in ts], rec)
    with ui.account("0x" + "a1" * 20, 3), pf.given(FILTERS=Y.filters_html(rec, names, now_ms=now) if rec else "",
                                                   NOW_MS=now, LINE=line):
        return ui.shell("Trade journal", "Portfolio", pf.frame("Trade journal", pf.journal_body(trips, numbers)), network="")


def opened(browser, html, query="", *, width=1280, answer=None):
    """The page served under the product's policy; each POST kept, answered by `answer`."""
    posted, files, served = [], ui.assets(), {"html": html}
    p = browser.new_page(viewport={"width": width, "height": 860})

    def route(r):
        if r.request.method == "POST" and r.request.url.endswith("/api/history/name"):
            posted.append(json.loads(r.request.post_data))
            code, body = answer or (200, {"ok": True})
            return r.fulfill(status=code, content_type="application/json", body=json.dumps(body))
        if r.request.resource_type == "document":
            return r.fulfill(status=200, content_type="text/html", body=served["html"],
                             headers={"Content-Security-Policy": policy.scripts(served["html"])})
        name = r.request.url.split("/")[-1].split("?")[0]
        if name in files:
            return r.fulfill(status=200, content_type="text/css" if name.endswith("css") else "text/javascript", body=files[name])
        return r.abort()
    p.route(re.compile(r"^(?!about:).*"), route)
    p.goto(URL + query)
    p.posted, p.served = posted, served
    return p


def words(p, sel) -> str:
    return " ".join(p.inner_text(sel).split())


def total(p) -> str:
    return words(p, ".jnsum")


def rows(p) -> list:
    """The trades shown, in their order: `<market> <net>`."""
    return [" ".join((r.locator(".jnk").inner_text(), r.locator(".net").inner_text())) for r in p.locator(".jnr:visible").all()]


def query(p) -> str:
    return p.url[len(URL):]


def pick(p, menu, label):
    p.click(f'.jnf [data-sheet="jm-{menu}"]')
    p.click(f'.cpop .jnm:has-text("{label}")')


# -- the rows as served ------------------------------------------------------------------------------------------------

def _cells(html) -> list:
    return [re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", r)).strip() for r in re.findall(r'<div class="jnr".*?</div>', html)]


def test_a_row_says_its_day_market_side_duration_size_prices_fees_net_and_r():
    got = _cells(page())
    assert got[0] == "18 Dec BTC Long 2d 1h 2 $100.00 $101.50 $0.10 +$10.00 +1.20R"
    assert got[1] == "15 Dec GOLD xyz Short 22m 2 $100.00 $101.50 $0.20 −$5.00 −0.50R"
    assert got[2].endswith("3h 05m 2 $100.00 $101.50 $0.10 −$3.00 No stop") and " 54s " in got[3]
    assert got[4].endswith("+$10.00 N/A")
    assert "Strategy" not in page() and "Newest first" not in page()


def test_a_trade_s_strategy_has_its_column_only_when_one_has_one():
    html = page(numbers=[("BTC", TRADES[0]["closed_ms"], 7, "Spot <b>bid", None)])
    assert ">Strategy<" in html and "Spot &lt;b&gt;bid" in html and "Spot <b>bid" not in html


def test_a_net_or_a_fee_not_read_is_never_a_zero():
    got = _cells(page([dict(TRADES[0], net=None, fees=None)], None))
    assert got[0].endswith("$101.50 N/A N/A N/A") and "$0.00" not in got[0]


def test_trades_not_read_load_and_none_says_no_trades_yet():
    assert "oi-sk" in pf.journal_body(None) and "No trades yet" not in pf.journal_body(None)
    none = pf.journal_body([]).replace(pf.JOURNAL_JS, "")
    assert "No trades yet" in none and "oi-sk" not in none


# -- a kind's rule -------------------------------------------------------------------------------------------------------

def test_every_kind_the_history_names_says_its_own_rule():
    for ident, _title, _at_order, names in P.DIMENSIONS:
        for name in names or ():
            assert Y.rules(name) and not Y.rules(name)[0].startswith("Trades on"), (ident, name)
    assert Y.rules("ZEC") == ["Trades on ZEC."]
    assert Y.rules("Under 1h · Shorts") == ["First fill to close: under 60 minutes.", "Short trades."]


def test_the_filters_are_grouped_the_worst_cost_first_an_account_s_flag_in_no_group():
    got = Y.filters(record(costs=((("Under 1h",), (1,)), (("Shorts",), (1, 2)))), now_ms=NOW)
    assert [(f["group"], f["name"]) for f in got.values()] == [
        ("Stops and exits", "No stop"), ("Stops and exits", "Had gone 1 % their way"), ("Review", "Target too close"),
        ("What costs", "Shorts"), ("What costs", "Under 1h"), ("What pays", "Longs")]


# -- the total -----------------------------------------------------------------------------------------------------------

@pytest.mark.render
def test_the_total_is_the_exact_amounts_of_the_trades_shown_rounded_once(browser):
    p = opened(browser, page())
    #: Σ nets −8.0100, Σ fees 0.809; R of the three with a known stop: 1.20 − 0.50 − 1.10
    assert total(p) == "5 trades 2 wins 3 with stop $0.81 −$8.01 −0.40R"
    p.click('[data-span="7d"]')
    assert total(p) == "3 trades 1 win 2 with stop $0.40 +$1.99 +0.70R"
    pick(p, "side", "Short")
    assert total(p) == "2 trades 0 wins 1 with stop $0.30 −$8.01 −0.50R"
    pick(p, "market", "BTC")                                   # none with a stop: no R, no count, never 0R
    assert total(p) == "1 trade 0 wins $0.10 −$3.00"


@pytest.mark.render
def test_a_total_that_misses_a_net_or_a_fee_says_so(browser):
    ts = [dict(TRADES[0], net=None, fees=None)] + TRADES[1:3]
    p = opened(browser, page(ts, None))
    assert total(p) == "3 trades N/A N/A" and p.locator('.jnh [data-sort="net"]').count() == 1
    p.click('[data-sort="net"]')
    assert rows(p)[-1] == "BTC N/A"                            # not read: last, never as a zero


# -- the filters and the sort --------------------------------------------------------------------------------------------

@pytest.mark.render
def test_each_filter_is_kept_in_the_address_and_read_again_from_it(browser):
    p = opened(browser, page())
    pick(p, "market", "BTC")
    pick(p, "result", "Losses")
    assert rows(p) == ["BTC −$3.00"] and query(p) == "?market=btc&result=losses"
    p.reload()
    assert rows(p) == ["BTC −$3.00"] and words(p, ".jnf .set >> nth=0") == "BTC"
    pick(p, "result", "Losses")                                # the one chosen again: cleared
    p.click('.jnf [data-clear="market"]')
    assert len(rows(p)) == 5 and query(p) == ""


@pytest.mark.render
def test_unknown_values_are_dropped_and_former_addresses_still_open(browser):
    origin = [("BTC", TRADES[0]["closed_ms"], 7, "Spot bid · Breakout", None)]
    p = opened(browser, page(numbers=origin),
               "?per=9y&f=p-gone&market=doge&side=up&result=x&sort=size.up&origin=Nobody&evil=%3Cb%3E")
    assert query(p) == "" and len(rows(p)) == 5
    for asked, want, kept in (
            ("?f=c-eth", ["ETH −$20.00", "ETH +$10.00"], "?market=eth"),
            ("?f=c-xyz-gold", ["GOLD −$5.00"], "?market=xyz-gold"),
            ("?f=m-2026-11", ["ETH −$20.00"], "?f=m-2026-11"),
            ("?f=nostop", ["BTC −$3.00"], "?f=nostop"),
            ("?f=g1", ["GOLD −$5.00"], "?f=g1"),
            ("?origin=Spot%20bid%20%C2%B7%20Breakout", ["BTC +$10.00"], "?origin=Spot+bid+%C2%B7+Breakout"),
            ("?strategies=1", ["BTC +$10.00"], "?strategies=1")):
        p.goto(URL + asked)
        assert rows(p) == want and query(p) == kept, asked


@pytest.mark.render
def test_no_trade_matches_offers_to_clear_everything(browser):
    p = opened(browser, page(), "?per=24h&side=short")
    assert rows(p) == [] and words(p, ".jnone") == "No trade matches Clear filters" and not p.is_visible(".jnsum")
    p.click(".jnone button")
    assert len(rows(p)) == 5 and query(p) == ""


@pytest.mark.render
def test_more_lists_every_month_with_a_trade_then_the_kinds_with_their_counts(browser):
    p = opened(browser, page())
    p.click('.jnf [data-sheet="jm-more"]')
    assert words(p, ".cpop") == ("Month December 3 November 1 September 1 Stops and exits No stop 1 Had gone 1 % their way 1 "
                                 "Review Target too close 1 What costs Shorts 2 Under 1h, shorts 1 What pays Longs 2")
    p.click('.cpop .jnm:has-text("Under 1h")')
    assert rows(p) == ["GOLD −$5.00"] and query(p).startswith("?f=p-")
    p.click(".jnf .oii")
    assert p.inner_text(".oitip").split("\n") == ["Under 1h, shorts", "First fill to close: under 60 minutes.", "Short trades."]


@pytest.mark.render
def test_a_head_sorts_worst_first_on_net_and_r_the_trades_without_r_last(browser):
    p = opened(browser, page())
    p.click('[data-sort="net"]')
    assert rows(p)[:2] == ["ETH −$20.00", "GOLD −$5.00"] and query(p) == "?sort=net.asc"
    assert p.get_attribute('.jnh [aria-sort]', "aria-sort") == "ascending"
    p.click('[data-sort="r"]')
    assert rows(p) == ["ETH −$20.00", "GOLD −$5.00", "BTC +$10.00", "BTC −$3.00", "ETH +$10.00"]
    p.click('[data-sort="r"]')
    assert rows(p) == ["BTC +$10.00", "GOLD −$5.00", "ETH −$20.00", "BTC −$3.00", "ETH +$10.00"]
    p.click('[data-sort="held"]')
    assert rows(p)[0] == "BTC +$10.00" and rows(p)[-1] == "ETH −$20.00"
    p.click('[data-sort="closed"]')
    assert query(p) == "" and rows(p)[0] == "BTC +$10.00"


# -- the minute's refresh --------------------------------------------------------------------------------------------------

@pytest.mark.render
def test_the_minute_s_refresh_keeps_the_filters_the_sort_and_the_page(browser):
    p = opened(browser, page(), "?side=long&sort=net.asc")
    p.evaluate("window.HERE = 1")
    swap = "h => window.oiInPlace(new DOMParser().parseFromString(h, 'text/html').querySelector('.page'))"
    first = p.locator(".jnr").first.element_handle()
    assert p.evaluate(swap, page(now=NOW + MIN)) is True and first.is_visible()     # nothing new: not a row redrawn
    new = [trade("SOL", "Long", NOW + MIN, "-50.00", r="-1.00"), trade("SOL", "Short", NOW, "1.00")] + TRADES
    assert p.evaluate(swap, page(new, now=NOW + 2 * MIN)) is True
    assert rows(p)[0] == "SOL −$50.00" and total(p).startswith("4 trades") and query(p) == "?side=long&sort=net.asc"
    pick(p, "market", "SOL")
    assert rows(p) == ["SOL −$50.00"] and p.evaluate("window.HERE") == 1
    #: ANOTHER VERSION OF THE PAGE'S OWN SCRIPT: the page reloads, never the new rows under the old script
    assert not p.evaluate(swap, page().replace("(function(){var PER", "(function(){var X,PER"))


SWAP = "h => window.oiInPlace(new DOMParser().parseFromString(h, 'text/html').querySelector('.page'))"


@pytest.mark.render
@pytest.mark.parametrize("asked, want", [
    ("?f={}&side=short", "2 trades 0 wins 1 with stop $0.30 −$8.01 −0.50R"), ("?market=btc", "2 trades 1 win 1 with stop $0.20 +$7.00 +1.20R"),
    ("?origin=Spot+bid", "1 trade 1 win 1 with stop $0.10 +$10.00 +1.20R"), ("?f=m-2026-11", "1 trade 0 wins 1 with stop $0.30 −$20.00 −1.10R"),
    ("?strategies=1", "1 trade 1 win 1 with stop $0.10 +$10.00 +1.20R")])
def test_a_read_that_fails_never_takes_the_filters_nor_their_address(browser, asked, want):
    """A filter is dropped only against a list really read: trades or history unread, at the first load as at a refresh, the
    filter and its address stay, its trades awaited — never every trade under a filter's address."""
    asked = asked.format(Y.profile_id(record()["profiles"]["costs"][0]))
    own = [("BTC", TRADES[0]["closed_ms"], 7, "Spot bid", None)]
    full, unread = page(numbers=own), page(None, None)
    p = opened(browser, full, asked)
    assert total(p) == want and query(p) == asked
    assert p.evaluate(SWAP, unread) is True and query(p) == asked and not p.is_visible(".jnsum")
    assert p.evaluate(SWAP, full) is True and total(p) == want and query(p) == asked
    p = opened(browser, unread, asked)
    assert query(p) == asked and p.locator(".jnf .set .cx").count() == asked.count("=")
    assert p.evaluate(SWAP, full) is True and total(p) == want and query(p) == asked


@pytest.mark.render
def test_the_history_alone_unread_awaits_the_kind_s_trades_and_can_be_left(browser):
    ident = Y.profile_id(record()["profiles"]["costs"][0])
    p = opened(browser, page(rec=None), f"?f={ident}")
    assert query(p) == f"?f={ident}" and rows(p) == [] and not p.is_visible(".jnsum") and "No trade" not in words(p, ".jn")
    p.click('.jnf [data-clear="f"]')
    assert len(rows(p)) == 5 and query(p) == ""
    p = opened(browser, page(rec=record(costs=(), pays=())), f"?f={ident}")        # read, this kind gone: dropped
    assert query(p) == "" and len(rows(p)) == 5
    p = opened(browser, page([], None), f"?f={ident}")                              # no trade at all: nothing to await
    assert query(p) == "" and "No trades yet" in words(p, ".jn") and not p.is_visible(".jn .oi-sk")


@pytest.mark.render
def test_a_net_shown_zero_is_neither_a_win_nor_a_loss(browser):
    ts = [trade("BTC", "Long", NOW - H, "0.004"), trade("ETH", "Long", NOW - 2 * H, "0"), trade("SOL", "Long", NOW - 3 * H, "-0.004"),
          trade("BNB", "Long", NOW - 4 * H, "0.006"), trade("ZEC", "Long", NOW - 5 * H, "-0.006")]
    p = opened(browser, page(ts, None))
    assert total(p).startswith("5 trades 1 win ")
    pick(p, "result", "Wins")
    assert rows(p) == ["BNB +$0.01"]
    pick(p, "result", "Losses")
    assert rows(p) == ["ZEC −$0.01"]


@pytest.mark.render
def test_another_account_s_page_is_never_drawn_in_place(browser):
    p = opened(browser, page())
    assert p.evaluate(SWAP, page(now=NOW + MIN).replace("a1" * 20, "b2" * 20)) is False


# -- rename ----------------------------------------------------------------------------------------------------------------

@pytest.mark.render
def test_rename_posts_the_kind_s_name_and_comes_back_to_the_same_trades(browser):
    rec, name = record(), record()["profiles"]["costs"][1]
    p = opened(browser, page(), f"?f={Y.profile_id(name)}&side=short")
    p.click(".jnf [data-rename]")
    assert p.get_attribute(".rkdlg input", "placeholder") == "Under 1h, shorts" and p.input_value(".rkdlg input") == ""
    p.served["html"] = page(names={I.definition(name): EVIL})
    p.fill(".rkdlg input", EVIL)
    with p.expect_navigation():
        p.click(".rkdlg [data-go]")
    assert p.posted == [{"key": I.definition(name), "name": EVIL}] and query(p).endswith("&side=short")
    assert words(p, ".jnf") == f"{EVIL} Under 1h, shorts Rename Market Short Result More"
    p.click('.jnf [data-sheet="jm-more"]')
    assert EVIL in p.inner_text(".cpop") and p.evaluate("window.PWNED") is None
    assert rec


@pytest.mark.render
@pytest.mark.parametrize("answer, said", [((400, {"ok": False, "say": "Not a name"}), "Not a name"), ((500, {}), "Not saved")])
def test_a_name_not_saved_says_so_and_keeps_what_was_typed(browser, answer, said):
    p = opened(browser, page(), f"?f={Y.profile_id(record()['profiles']['costs'][0])}", answer=answer)
    p.click(".jnf [data-rename]")
    p.fill(".rkdlg input", "Fades")
    p.keyboard.press("Enter")
    p.wait_for_selector(".rksay:not(:empty)")
    assert p.inner_text(".rksay") == said and p.input_value(".rkdlg input") == "Fades" and p.is_enabled(".rkdlg [data-go]")
    p.keyboard.press("Escape")
    assert p.locator(".rkdlg").count() == 0


# -- a phone ---------------------------------------------------------------------------------------------------------------

@pytest.mark.render
@pytest.mark.parametrize("width", [375, 400])
def test_a_phone_filters_and_sorts_from_two_sheets_each_filter_a_removable_pill(browser, width):
    ident = Y.profile_id(record()["profiles"]["costs"][1])
    p = opened(browser, page(), f"?f={ident}&side=short&result=losses", width=width)
    assert words(p, ".jns") == "Under 1h, shorts Rename Short Losses" and rows(p) == ["GOLD −$5.00"]
    assert total(p) == "1 trade 0 wins 1 with stop −$5.00 −0.50R"
    assert p.evaluate("document.documentElement.scrollWidth") <= width
    p.click('.jns [data-clear="f"]')
    p.click('.jni [data-sheet="jm-filters"]')
    assert words(p, ".cpop").startswith("Filters Side Long 3 Short 2 Result Wins 2 Losses 3 Month December 3")
    p.click('.cpop .jnm:has-text("BTC")')
    assert rows(p) == ["BTC −$3.00"] and words(p, ".jnr:visible").endswith("BTC Short $100.00 $101.50 −$3.00 No stop")
    p.click('.jns [data-clear="market"]')
    p.click('.jni [data-sheet="jm-sort"]')
    p.click('.cpop .jnm:has-text("Net")')
    assert rows(p) == ["GOLD −$5.00", "BTC −$3.00"]


# -- the lines under the market banner --------------------------------------------------------------------------------------

def test_the_journal_says_the_account_s_state_and_the_risk_profile_to_set():
    assert "New orders paused" in page(line=pf.account_line({"open": False}))
    assert "The account could not be read" in pf.account_line({"unread": True})
    assert pf.account_line({"open": True}) == ""
    with ui.account("0x" + "a1" * 20, 1):
        html = pf.frame("Trade journal", "")
    assert "Risk profile" in html and "1 of 3" in html and f'href="{pf.SET_MY_RISK}"' in html
    assert "Risk profile" not in page()
