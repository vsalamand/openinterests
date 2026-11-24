"""THE DEFECTS THE GROUPED VALIDATION OF 2026-10-15 SHOWED, replayed on its real Hyperliquid data
(`fixtures/grouped_validation_2026-10-15.json`: four recommendations as the engine recorded them at the
12:00 UTC close, their 4h candles closed by the 14:30 UTC render).

1. a sub-cent market's card picture read every price « 0.00 » (kPEPE): the picture now quotes the market's own
   precision, as the page and the card's caption do;
2. a short's A′–B′–C′ letters sat on the wrong side of their candles (PAXG: the highs A′ 4170 and C′ 4162.3 under
   theirs, the low B′ 4084.9 over its): a letter sits above a high, under a low, by its pivot's own price;
3. a Daily trigger's Why read « Breakdown 105.2 · 4h · 15 Oct 14:00 » (xyz:HOOD): the timeframe and the candle's
   close are the trigger the engine recorded;
4. 5. the list, the card and the page gave three RRs and two sizes for one plan at one price: one function
   (`ui.entry_figures`) at the price each surface reads;
6. « Not takeable · free margin $50.24, $49.67 needed »: the margin needed now includes the 2 % the rule keeps —
   the very numbers the rule compares;
7. a short's Target out of its picture's frame (xyz:HOOD, PAXG): the frame holds the stop and the Target on
   either side."""
from __future__ import annotations

import json
import re
from decimal import Decimal as D
from pathlib import Path

import pytest

from openinterests.ideas import recommendations as recs
from openinterests.notify import recommendations as rt
from openinterests.market import chart
from openinterests.execution import margin as mg
from openinterests.notify import momentum_texts as tg
from openinterests.app import ui
from openinterests.ideas.strategies import trade_top
from tests.conftest import SCENE_ACCOUNT

DATA = json.loads((Path(__file__).parent / "fixtures" / "grouped_validation_2026-10-15.json").read_text())
NOW = DATA["now_ms"]


def record(coin):
    return DATA["records"][coin]


def fiche(coin):
    r = record(coin)
    return recs.as_fiche(r, now_ms=NOW)


def picture(coin):
    return chart.card_payload(fiche(coin), DATA["candles_4h"][coin], now_ms=NOW)


def _draw(page, p):
    page.set_viewport_size({"width": chart.PICTURE[0], "height": chart.PICTURE[1]})
    page.set_content(chart.standalone_html(p))
    page.wait_for_function("window.__drawn === true", timeout=20000)
    page.wait_for_timeout(100)


@pytest.fixture(scope="module")
def browser():
    playwright = pytest.importorskip("playwright.sync_api")
    with playwright.sync_playwright() as pw:
        b = pw.chromium.launch()
        yield b
        b.close()


# -- 1. the picture's precision ---------------------------------------------------------------------------------

@pytest.mark.render
def test_a_sub_cent_market_s_picture_quotes_its_own_precision(browser):
    page = browser.new_page()
    for coin, stop in (("kPEPE", "0.003803"), ("PAXG", "4162.4"), ("xyz:CL", "92.467")):
        p = picture(coin)
        _draw(page, p)
        shown = page.evaluate("(x) => window.oiCharts[window.oiCharts.length - 1].oiSeries.priceFormatter().format(x)",
                              p["stop"])
        assert shown == stop, (coin, shown)
    page.close()


# -- 2. A·B·C on their highs and lows ----------------------------------------------------------------------------

@pytest.mark.render
def test_a_short_s_letters_sit_above_its_highs_and_under_its_low(browser):
    page = browser.new_page()
    page.set_content("<script>" + chart.DRAW_JS + "</script>")
    marks = lambda p, bars, tfs: page.evaluate("([a, b, t]) => oiAbcMarkers(a, b, t)", [p, bars, tfs])  # noqa: E731
    for coin, sides in (("PAXG", ["aboveBar", "belowBar", "aboveBar"]), ("kPEPE", ["belowBar", "aboveBar", "belowBar"])):
        p = picture(coin)
        got = marks(p["abc"], p["bars"], 14400)
        assert [m["position"] for m in got] == sides, coin
        for m, mk in zip(p["abc"], got):
            bar = next(b for b in p["bars"] if b["time"] == mk["time"])
            assert m["price"] in (bar["high"], bar["low"]) and mk["time"] == m["time"], (coin, m["name"])
    #: ON 1H, the sub-candle that carries a short's high (A′ 4170): found by its high, drawn above it
    a = picture("PAXG")["abc"][0]
    sub = [{"time": a["time"] + 3600 * i, "high": h, "low": 4150.0} for i, h in enumerate((4161.0, 4170.0, 4165.0, 4158.0))]
    got = marks([a], sub, 3600)
    assert [(m["time"], m["position"]) for m in got] == [(a["time"] + 3600, "aboveBar")]
    page.close()


# -- 7. the stop and the Target in the frame ---------------------------------------------------------------------

@pytest.mark.render
def test_the_stop_and_the_target_are_in_the_picture_on_either_side(browser):
    page = browser.new_page()
    for coin in ("xyz:HOOD", "PAXG", "kPEPE"):
        p = picture(coin)
        _draw(page, p)
        ys = page.evaluate("""(p) => { const c = window.oiCharts[window.oiCharts.length - 1];
            return {h: c.panes()[0].getHeight(), stop: c.oiSeries.priceToCoordinate(p.stop),
                    target: c.oiSeries.priceToCoordinate(p.target)}; }""", p)
        for k in ("stop", "target"):
            assert ys[k] is not None and 0 <= ys[k] <= ys["h"], (coin, k, ys)
    page.close()


@pytest.mark.render
def test_no_status_line_opens_on_a_separator_on_a_phone(browser):
    """kPEPE #4 at 400 px: « Not takeable · testnet refuses this order now: one trade per market · #100 open on
    kPEPE » filled two lines, the second opening on a lone « · ». Since 2026-10-16 the reason is said under Approve
    trade (Vincent): the header keeps the timing — its line never opens on a separator either."""
    from openinterests.app import trade_view
    status = trade_view.decide_status(fiche("kPEPE"), own=None, now_ms=NOW)
    page = browser.new_page(viewport={"width": 400, "height": 400})
    page.set_content(f'<style>body{{margin:0;padding:0 16px;background:#000;color:#fff;font:14px sans-serif}}'
                     f'{trade_view.CSS}</style><div class="v6"><div class="dh"><div class="st">{status}</div></div></div>')
    assert page.evaluate('document.getElementById("oistatus")') is None
    starts = page.evaluate("""() => { const st = document.querySelector('.st'), left = st.getBoundingClientRect().left;
        return [...st.querySelectorAll('i')].map(i => i.getBoundingClientRect().left - left); }""")
    assert len(starts) == 1 and all(x > 1 for x in starts), starts
    page.close()


# -- 3. the trigger's timeframe and its candle's close -----------------------------------------------------------

def test_a_daily_trigger_s_why_says_daily_and_its_daily_candle_s_close():
    f = fiche("xyz:HOOD")
    sig = trade_top.of(f, DATA["versions"]["breakout-consolidation-short"])
    #: the engine recorded the trigger on the Daily candle closed at 2026-10-15 00:00 UTC — 02:00 in Paris
    assert record("xyz:HOOD")["trigger"] == {"signal_close_ms": 1792022400000, "timeframe": "Daily"}
    assert (sig["words"], sig["values"], sig["timeframe"], sig["chart_tf"], sig["when"]) == \
        ("Breakdown", "105.2", "Daily", "1d", "15 Oct 02:00")


def test_a_4h_trigger_s_why_is_unchanged():
    for coin, sid, words in (("PAXG", "pullback-trend-short", "A′-B′-C′ confirmed"),
                             ("kPEPE", "pullback-trend-long", "A-B-C confirmed")):
        sig = trade_top.of(fiche(coin), DATA["versions"][sid])
        assert (sig["words"], sig["timeframe"], sig["chart_tf"], sig["when"]) == (words, "4h", "4h", "15 Oct 14:00")


# -- 6. the margin refusal says the numbers the rule compares ----------------------------------------------------

def _money(text):
    return [D(x.replace(",", "")) for x in re.findall(r"\$([\d,]+\.\d\d)", text)]


def test_paxg_s_margin_refusal_shows_more_needed_than_free():
    """PAXG #7: 0.12 PAXG sold at 4,139.08 (0.2 % under the Testnet bid) is $496.69 at 10× isolated: $49.67 of
    margin, refused because the rule keeps 2 % of the $50.24 free — $49.24 usable. The page said « free margin
    $50.24, $49.67 needed »: a refusal that read as takeable."""
    lev, why = mg.choose(notional=D("0.12") * D("4139.08"), limit="4139.08", stop="4162.4", short=True,
                         free="50.24", max_leverage=10)
    assert lev is None and D("496.6896") / 10 > D("50.24") * mg.HEADROOM          # the rule refuses
    free, needed = _money(mg.status_words(why))
    assert free == D("50.24") and needed > free and needed == D("50.69")         # 496.6896 / (10 × 0.98), up
    assert _money(mg.short_line(why)) == [free, needed]


@pytest.mark.parametrize("free, notional, lev", [("50.24", "496.6896", 10), ("10.004", "98.0399", 10),
                                                 ("5.375", "56.55", 3), ("100.009", "980.08", 10),
                                                 ("0.995", "9.751", 10)])
def test_a_margin_refusal_never_shows_the_free_margin_covering_the_need(free, notional, lev):
    got, why = mg.choose(notional=notional, limit="100", stop="90", short=False, free=free, max_leverage=lev)
    if got is not None:
        return
    shown_free, needed = _money(mg.status_words(why))
    assert needed > shown_free and shown_free <= D(free) and needed * lev * mg.HEADROOM >= D(notional)


# -- 4. 5. one RR and one size at one price ----------------------------------------------------------------------

def _plan(tmp_path, coin):
    """The recommendation in the plan shape the card and the page read, with the profile production had (allocated
    $500, 1 % at risk — the grouped validation's)."""
    from openinterests.account import profile
    from tests.profile_scene import set_profile
    set_profile(tmp_path, "500", ("pct", "1"))
    r = record(coin)
    return (profile.attach(tmp_path, {**recs.as_plan(r, NOW), "entry": {"at": r["issued_at"]}, "recommendation": r}),
            profile.attach(tmp_path, recs.as_fiche(r, now_ms=NOW)))


def _list_rr(coin, price):
    r = record(coin)
    group = {"name": r["strategy"]["name"], "moment": "4h close · 14:00 Paris", "at_ms": NOW}
    text = rt.list_text(group, [{"r": r, "number": 7, "state": "to decide", "nonce": None, "rr": rt.list_rr(r, price)}],
                        off=None, now_ms=NOW)
    return D(re.search(r"RR (\d+\.\d)", text).group(1))


def _card(coin, plan, price):
    text = rt.card(record(coin), 7, price=(price, NOW), off=None, testnet={"plan": plan, "busy": None})
    rr = D(re.search(r"RR <b>(\d+\.\d)</b>", text).group(1))
    qty, value = re.search(r"Size <b>≈ ([\d.]+) [^<]+</b> · \$([\d,]+)", text).groups()
    return rr, D(qty), D(value.replace(",", ""))


def _page(f, price):
    from openinterests.app import trade_view
    n = tg.numbers(f, price=(price, NOW))
    page = trade_view.decide_card(f, n, base=D(500), price=price)
    rr = D(re.search(r"<span>RR</span><b[^>]*>(\d+\.\d)</b>", page).group(1))
    qty, value = re.search(r"<span>Size</span><b[^>]*>([\d.]+) [^<]+ · \$([\d,]+)</b>", page).groups()
    return rr, D(qty), D(value.replace(",", ""))


@pytest.mark.parametrize("coin", ["PAXG", "kPEPE", "xyz:CL", "xyz:HOOD"])
def test_at_one_price_the_list_the_card_and_the_page_show_one_rr_and_one_size(tmp_path, coin):
    """At one price — here the detection's, read when the list is sent — the list, the card and the page give the
    same RR, and the card and the page the same size (kPEPE read 2.0, 4.2 and 5.5; PAXG's card ≈ 0.208
    PAXG · $861 beside its page's 0.12 PAXG · $498, the allocated capital's cap)."""
    plan, f = _plan(tmp_path, coin)
    at = D(record(coin)["entry"]["reference_price"])
    card, page = _card(coin, plan, at), _page(f, at)
    assert _list_rr(coin, at) == card[0] == page[0], coin
    assert card[1:] == page[1:], coin


@pytest.mark.parametrize("coin, price", [("PAXG", D("4148.0")), ("kPEPE", D("0.003934")), ("PAXG", D("4157.7"))])
def test_at_the_price_the_card_shows_its_figures_are_the_page_s(tmp_path, coin, price):
    """The cards' own prices of the validation (PAXG 4,148.0, kPEPE 0.003934, both Testnet's at 16:30), and the
    Mainnet price PAXG's page read its RR at (≈ 4,157.7 → 44.3 beside its card's 8.2)."""
    plan, f = _plan(tmp_path, coin)
    assert _card(coin, plan, price) == _page(f, price)


def test_the_list_s_rr_is_at_the_price_read_when_it_is_sent(tmp_path):
    """THE LIST'S RR AT THE PRICE READ WHEN IT IS SENT (Vincent, 2026-10-15), on the network each row is for —
    Testnet's for a Testnet order (PAXG), Mainnet's for a recommendation (xyz:CL) —: at that price, the list, the card
    and the page give one RR. A list keeps the RR it was sent with when it is edited later."""
    from openinterests.market import capture
    from openinterests.execution import trader
    from tests.l4_telegram_double import TelegramDouble
    plans = {c: _plan(tmp_path, c) for c in ("PAXG", "xyz:CL")}
    d = tmp_path / "recommendations"
    d.mkdir()
    (tmp_path / "approval").mkdir()
    for c in plans:
        r = record(c)
        (d / f"{r['id']}.json").write_text(json.dumps(r))
    p = trader.paths(tmp_path)
    p["dir"].mkdir(parents=True, exist_ok=True)
    p["state"].write_text(json.dumps({"account": SCENE_ACCOUNT, "at_ms": NOW, "busy": {}, "closing": {},
                                      "open": True, "why": ""}))
    sent = {"PAXG": D("4151.3"), "xyz:CL": D("95.412")}                 # Testnet's PAXG, Mainnet's xyz:CL, at the send
    capture.append(tmp_path, {"t_ms": NOW - 60_000, "source": "test", "ctx": {"xyz:CL": ["1", str(sent["xyz:CL"]), "1",
                   "0.00001", "1"]}, "invalid": [], "markets": 1, "unread": [], "prev_day": {}})

    def testnet_info(body):
        meta = {"universe": [{"name": "PAXG", "szDecimals": 3, "maxLeverage": 10}]}
        return meta if body["type"] == "meta" else (meta, [{"markPx": str(sent["PAXG"])}])
    double = TelegramDouble(jeton="j", chat=1)
    rt.Notifier(root=tmp_path, approval_dir=tmp_path / "approval", transport=double, jeton="j", chat=1, now_ms=NOW,
                testnet_info=testnet_info).run()
    lists = "\n".join(m["text"] for m in double.envoyes.values())
    for coin in sent:
        listed = D(re.search(re.escape(f"<b>{coin}</b>") + r"[^\n]* · RR (\d+\.\d)", lists).group(1))
        plan, f = plans[coin]
        assert listed == _card(coin, plan, sent[coin])[0] == _page(f, sent[coin])[0], coin


# -- the trade card's Entry: the limit, the quote's limit, the fill ---------------------------------------------

def _entry(html):
    return re.search(r"<span>Entry</span><b[^>]*>([^<]+)", html).group(1).strip()


@pytest.mark.parametrize("coin, price, limit", [("kPEPE", D("0.003925"), "≤ $0.004059"),
                                                ("PAXG", D("4147.9"), "≥ $4,138.4")])
def test_before_the_fill_the_card_s_entry_is_the_planned_limit(tmp_path, coin, price, limit):
    """Vincent, 2026-10-15: before the fill, « Entry ≤ » (long) / « Entry ≥ » (short) is the LIMIT, never the price
    now — kPEPE's page read « ≤ $0.003925 », its Testnet price, its limit being 0.004059. The RR and the size stay at
    the price now."""
    from openinterests.app import trade_view
    _plan_, f = _plan(tmp_path, coin)
    html = trade_view.decide_card(f, tg.numbers(f, price=(price, NOW)), base=D(500), price=price)
    assert _entry(html) == limit and 'data-q="entry"' in html.split("<span>Entry</span>")[1].split("</div>")[0]
    assert _page(f, price) == _card(coin, _plan_, price)                   # the RR and the size unchanged


@pytest.mark.render
@pytest.mark.parametrize("coin, price, sz", [("kPEPE", D("0.003925"), 0), ("PAXG", D("4147.9"), 3)])
def test_a_quote_in_progress_puts_all_its_figures_on_the_trade_card(browser, tmp_path, coin, price, sz):
    """ONE QUOTE'S FIGURES TOGETHER (Vincent, 2026-10-15: PAXG's card read Entry 4,139.6 from the quote beside a risk
    of $1.74 from the price now — 0.12 × (4,162.4 − 4,139.6) is $2.74): the quote the trader's rule gives at the
    recorded Testnet price, recorded as the service records it, read back by the desk's own view
    (`Desk._quote_view`) — every figure of the card is the quote's, and its risk is |entry − stop| × size."""
    from types import SimpleNamespace
    from openinterests.orders import quotes
    from openinterests.app import trade_view
    from openinterests.app import ui, web_decide
    plan, f = _plan(tmp_path, coin)
    q, why = quotes.quote(plan, book=price, sz_decimals=sz, limit_px=plan["entry_window"]["max_price"], free="1000",
                          max_leverage=10)
    assert q is not None, why
    quotes.record(tmp_path, "x", q, quotes.SHOWN, via="test")
    #: THE SERVICE'S BOOK READER TOO, as the real service always carries it: since b4b69db3 `stops_after` reads it
    #: outside its guard, and this double without it made the test red in the browser lane — unseen by the campaign
    #: while its interpreter had no browser (dev box, 2026-11-24). Nothing read: « Not read », never a figure.
    view = web_decide.Desk._quote_view(SimpleNamespace(service=SimpleNamespace(_approval_dir=tmp_path,
                                                                               _testnet_info=lambda body: [])), f,
                                       {"intention_id": "x"}, "shown")
    state = {"panel": "confirming", "lev": view["quote"]["leverage"], **view}
    card = trade_view.decide_card(f, tg.numbers(f, price=(price, NOW)), base=D(500), price=price)
    page = browser.new_page(viewport={"width": 400, "height": 900})

    def answer(route):
        if "/api/state" in route.request.url:
            return route.fulfill(status=200, content_type="application/json", body=json.dumps(state))
        return route.fulfill(status=200, content_type="text/html", body=f"<!doctype html><meta charset=\"utf-8\"><body>{card}</body>")
    page.route("http://desk.test/**", answer)
    page.goto("http://desk.test/trade/1/")
    page.wait_for_function("() => /×/.test(document.querySelector('[data-lev]').textContent)", timeout=5000)
    page.wait_for_timeout(200)
    rows = dict(page.evaluate("""() => [...document.querySelectorAll('.tb .hr')].map(r =>
        [r.querySelector('span').textContent, r.querySelector('b').textContent])"""))
    page.close()
    lim, qty, stop = D(q["limit_px"]), D(q["qty"]), D(q["stop"])
    short = f["direction"] == "short"
    assert rows["Entry"] == f"{'≥' if short else '≤'} {ui.price_text(lim)}"
    assert rows["Stop"] == ui.price_text(stop)
    assert rows["Size"] == f"{qty.normalize():f} {ui.short(coin)} · ${(qty * lim).quantize(D(1)):,}"
    assert rows["Risk"] == f"${(qty * abs(lim - stop)).quantize(D('0.01')):,}" == f"${D(q['risk_usd']):,}"
    assert rows["Leverage"] == f"{q['leverage']}× isolated"
    #: THE RISK SHOWN FOLLOWS FROM THE ENTRY, THE STOP AND THE SIZE SHOWN
    num = lambda t: D(re.sub(r"[^\d.]", "", t.split("·")[0]))  # noqa: E731
    assert abs(num(rows["Risk"]) - abs(num(rows["Entry"]) - num(rows["Stop"])) * num(rows["Size"])) <= D("0.01")


def test_after_the_fill_the_entry_is_the_executed_price():
    from openinterests.app import trade_view
    from openinterests.app import web
    from tests.test_trade_page_signal import io
    for direction, fill in (("short", "0.16"), ("long", "0.16")):
        f = io()
        f["direction"] = direction
        f["execution"]["declared"] = {"entry_price": fill, "size": "300", "at": "2026-10-12T10:00:00.000Z"}
        f["approval"] = {"intention_id": "x", "number": 77}
        pos = web.position(f, D("0.15"))
        hl = {"size": D("300") * (-1 if direction == "short" else 1), "entry": D("0.16123"), "pnl": D("3"),
              "value": D("45"), "liq": D("0.2"), "leverage": 4, "cross": False, "funding": D("0"), "margin": D("11")}
        assert _entry(trade_view.position_card(f, pos, hl, [])).startswith("$0.16123")     # Hyperliquid's own
        assert _entry(trade_view.position_card(f, pos, None, [])).startswith("$0.16000")   # the fill, unread there


def test_the_page_s_rr_follows_the_network_its_figures_are_read_on(tmp_path):
    """PAXG #7's page sized its order on Testnet's price (Entry ≥ 4,147.9) and followed Mainnet's for its RR (44.3):
    the trade card streams the page's own network."""
    from tests.test_trade_page_v6 import CAP, _decide
    from tests.test_trade_page_signal import io
    page = _decide(tmp_path, io(), CAP)                                           # IO read on Testnet (0.165)
    card = page.split('class="tb"')[1].split(">")[0]
    assert 'data-net="test"' in card and 'data-kind="plan"' in card
    (tmp_path / "main").mkdir()
    page = _decide(tmp_path / "main", io(), CAP, marks={})                        # unread on Testnet: Mainnet's
    assert 'data-net="main"' in page.split('class="tb"')[1].split(">")[0]
