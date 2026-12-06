"""A TRADE SIGNAL ON ITS ASSET'S PAGE (`app/signal_card.py`; framing `openinterests-reviews/81-trading-intelligence/
DECISIONS-2026-11-30.md`, « Parcours Watching (Retail) », « Vivante n'est pas exécutable », O59, O62, O63; mockups
`77-trade-like-a-machine/v2/build/W1/`): what it reads — the engine's own output —, what each state shows, and that the
display authorises nothing — « Copy trade » only in the zone, on current prices, while the ticket prepares."""
from __future__ import annotations

import json
import re
from decimal import Decimal as D

import pytest

from openinterests.app import signal_card
from openinterests.ideas import hypotheses as hx
from openinterests.ideas import hypotheses_pass as hp
from tests import signal_scene as sc
from tests.test_asset_page import scene, text
from tests.test_hypotheses import upto
from tests.test_hypotheses_pass import CONFIRM, HOURS, K4, Venue, close_of, run_pass
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam


def _rows(html: str) -> dict:
    return {re.sub(r"<[^>]+>", "", k).strip(): " ".join(re.sub(r"<[^>]+>", " ", v).split())
            for k, v in re.findall(r'<div class="cr r1"><span>(.*?)</span><b>(.*?)</b></div>', html)}


# -- the engine's own output ----------------------------------------------------------------------------------------

def test_the_reader_reads_the_engines_own_output_watching_then_ready(tmp_path):
    """The built series of the engine's tests, its pass run: a Watching Break at the close before its event, its Ready
    at the event's — the registry's plan, the bound « Copy trade » prepares the registry's own worst price."""
    run_pass(tmp_path, range(160, 176), Venue(HOURS))
    w = signal_card.read(tmp_path, "TEST", now_ms=close_of(175) + 60_000, four_hours=upto(K4, 175))
    assert (w["state"], w["scenario"], w["side"]) == (hx.WATCHING, hx.BREAK, "long")
    assert signal_card.condition(w) == "4H close above $122.50"
    run_pass(tmp_path, range(176, 178), Venue(HOURS))
    r = signal_card.read(tmp_path, "TEST", now_ms=CONFIRM + 60_000, four_hours=upto(K4, 177))
    assert r["identity"] == w["identity"] and r["state"] == hx.READY
    plan = signal_card.plan_of(r)
    assert plan["entry"] == plan["bound"] == "126.75" == hp.signal_bound(tmp_path, "TEST", r["identity"], "long")
    assert plan["origin"] == {"signal": r["identity"], "system": "break-bounce"}
    #: past its validity, no Ready (its end the pass's to write)
    assert signal_card.read(tmp_path, "TEST", now_ms=r["plan"]["valid_until_ms"]) is None


def test_no_views_no_registry_unpublished_or_ended_no_signal(tmp_path):
    assert signal_card.read(tmp_path, "AVAX", now_ms=10 ** 12) is None
    now = 1_796_100_000_000
    for kw in ({"publishable": False}, {"universe": "Stocks"}, {"ended": hx.STOP}):
        root = tmp_path / str(len(list(tmp_path.iterdir())))
        root.mkdir()
        sc.write(root, now, **kw)
        assert signal_card.read(root, "AVAX", now_ms=now) is None, kw
    root = tmp_path / "ok"
    root.mkdir()
    sc.write(root, now)
    assert signal_card.read(root, "AVAX", now_ms=now)["state"] == hx.READY
    assert signal_card.read(root, "BTC", now_ms=now) is None


# -- the card, each state --------------------------------------------------------------------------------------------

NOW = 1_796_100_000_000


def _sub(tmp_path, name):
    p = tmp_path / name
    p.mkdir()
    return p


def _sig(tmp_path, **kw):
    sc.write(tmp_path, NOW, **kw)
    return signal_card.read(tmp_path, "AVAX", now_ms=NOW, four_hours=kw.pop("four_hours", ()))


def test_a_watching_shows_its_trigger_invalid_target_setup_price_and_no_plan_no_copy_trade(tmp_path):
    sig = _sig(tmp_path, state="watching", objective="11.2")
    html = signal_card.card(sig, price="9.8", current=True, use=True)
    assert list(_rows(html)) == ["State", "Trigger", "Invalid", "Potential target", "Setup", "Price"]
    rows = _rows(html)
    assert rows["Trigger"] == "4H close above $10.000" and rows["Invalid"] == "4H close under $9.5000"
    assert rows["Potential target"] == "$11.200" and rows["Setup"] == "Range Breakout"
    assert rows["Price"] == "$9.8000 · 2.0 % away"
    assert "data-use" not in html and "Copy trade" not in html and "Entry zone" not in text(html)
    assert '<div class="sl1"></div>' in html                     # the slot kept, empty: the ticket never moves
    assert "Break above $10.000" in html


def test_a_ready_in_zone_shows_its_plan_and_copy_trade_only_when_the_ticket_prepares(tmp_path):
    sig = _sig(tmp_path)
    html = signal_card.card(sig, price="10.5", current=True, use=True)
    rows = _rows(html)
    assert list(rows) == ["State", "Entry zone", "Stop", "Target", "RR net", "Ends"]
    assert rows["State"] == "Ready · in zone" and rows["Entry zone"] == "$10.400–$10.600"
    assert (rows["Stop"], rows["Target"], rows["RR net"]) == ("$9.8000", "$11.600", "1.2")
    assert "Max buy" not in html and "Min sell" not in html
    plan = json.loads(re.search(r"data-plan=\"([^\"]+)\"", html).group(1).replace("&quot;", '"'))
    assert plan == signal_card.plan_of(sig)
    #: A POSITION OR AN ORDER ON THE MARKET, OR A MARKET THE ORDER NETWORK DOES NOT TRADE: no « Copy trade »
    assert "data-use" not in signal_card.card(sig, price="10.5", current=True, use=False)


@pytest.mark.parametrize("price,gap", (("10.3", "1.0 %"), ("10.7", "0.9 %")))
def test_a_ready_out_of_its_zone_is_muted_says_its_distance_and_offers_nothing(tmp_path, price, gap):
    html = signal_card.card(_sig(tmp_path), price=price, current=True, use=True)
    assert _rows(html)["State"] == "Ready" and f"Out of zone · {gap}" in html
    assert 'class="ib mute"' in html and "data-use" not in html


@pytest.mark.parametrize("price,current,late", ((None, True, False), ("10.5", False, False), ("10.5", True, True)))
def test_prices_not_current_never_say_in_zone(tmp_path, price, current, late):
    sig = _sig(tmp_path)
    if late:
        sig = dict(sig, current=False)                              # the pass's views of a missed close
    html = signal_card.card(sig, price=price, current=current, use=True)
    assert "Not checked" in html and "in zone" not in html and "data-use" not in html


def test_the_card_keeps_one_shape_in_every_state(tmp_path):
    """O63: six rows and the slot in every state — the ticket below never moves (measured in the browser too)."""
    w = signal_card.card(_sig(_sub(tmp_path, "w"), state="watching"), price="9.8", current=True, use=True)
    r = _sig(tmp_path)
    for html in (w, signal_card.card(r, price="10.5", current=True, use=True),
                 signal_card.card(r, price="10.3", current=True, use=True),
                 signal_card.card(r, price="10.5", current=False, use=True)):
        assert html.count('class="cr r1"') == 6 and html.count('class="sl1"') == 1


def test_a_bounce_s_trigger_is_its_contact_band_then_the_contact_candle_s_extreme(tmp_path):
    """`hypotheses.confirmed`: untouched, « Touch » the band the engine reads (half the 4h ATR of its last close);
    touched by a closed 4h candle since the birth, « 4H close above » that candle's high."""
    born = NOW // hx.H4 * hx.H4 - 5 * hx.H4
    k = [{"t": born - (40 - i) * hx.H4, "o": D("10.5"), "h": D("10.6"), "l": D("10.4"), "c": D("10.5")}
         for i in range(44)]
    sig = {"side": "long", "scenario": hx.BOUNCE, "level": D("10.0"), "born_ms": born, "invalidation": D("9.95")}
    t = signal_card.trigger(sig, k, now_ms=NOW)
    #: THE BAND READ AT THE LAST CLOSE STOPS AT THE INVALIDATION FROZEN AT BIRTH (UX review of e033eb34, finding 3)
    assert t["kind"] == "touch" and t["band"] == D("0.1") and (t["low"], t["high"]) == (D("9.95"), D("10.1"))
    #: THE PRICE'S WORDS: away above it, in it between its bounds, below it past its low (finding 4)
    full = dict(sig, state=hx.WATCHING, trigger=t, invalidation=D("9.95"), objective=None, configuration="Range",
                coin="AVAX", identity="AVAX:long:bounce:1")
    for price, said in (("10.5", "3.8 % away"), ("10.0", "In band"), ("9.9", "0.5 % below the band")):
        assert _rows(signal_card.card(full, price=price, current=True, use=True))["Price"].endswith(said), price
    k[-2] = dict(k[-2], l=D("10.08"), h=D("10.62"))               # a candle since the birth reaches the band
    t = signal_card.trigger(sig, k, now_ms=NOW)
    assert (t["kind"], t["price"]) == ("close", D("10.62"))
    assert signal_card.trigger(sig, [], now_ms=NOW)["kind"] == "not_read"


def test_its_levels_on_the_chart_as_an_idea_s_and_its_contacts_marked(tmp_path):
    w = _sig(_sub(tmp_path, "w"), state="watching", objective="11.2")
    assert [x["title"] for x in signal_card.lines(w)] == ["Level", "Invalid", "Potential target"]
    r = _sig(tmp_path)
    assert [x["title"] for x in signal_card.lines(r)] == ["Level", "Invalid", "Idea entry low", "Idea entry high",
                                                          "Idea stop", "Idea target"]
    assert all(x["idea"] for x in signal_card.lines(r))
    assert [m["time"] for m in signal_card.marks(r)] == [t // 1000 for t in r["contacts"]]


# -- the page -------------------------------------------------------------------------------------------------------

def test_the_asset_page_shows_the_signal_in_the_idea_card_s_place_and_lines_no_date_and_trend_line(tmp_path, sdk_types):
    """Vincent, 2026-12-06: « retirer ligne date/tendance au-dessus des timeframes » — neither the page nor its first
    view (`fill`, which draws `signal` under the header) carries the signal's context line; its card and its lines
    stay."""
    s = scene(tmp_path)
    now = int(s.desk.clock() * 1000)
    sc.write(s.root, now)
    page = s.desk.asset_page("avax")
    assert 'id="oiideas"' in page and "Ready · in zone" in page and "Copy trade" in page
    assert 'class="sigl sctx"' not in page
    v = s.desk.asset_view("AVAX", ideas=True)
    assert v["ideas"]["html"].startswith('<div class="ideas" id="oiideas"')
    assert "Idea entry low" in json.dumps(v["chart"]) and "sctx" not in (v["signal"] or "")
    #: THE TICKET UNTOUCHED UNTIL « COPY TRADE »: the served default, Long, Market
    assert v["state"]["draft"].get("kind", "market") == "market" and not v["state"]["draft"].get("origin")


def test_the_watching_becomes_ready_on_the_same_page_its_card_redrawn_in_place(tmp_path, sdk_types):
    s = scene(tmp_path)
    now = int(s.desk.clock() * 1000)
    sc.write(s.root, now, state="watching")
    before = s.desk.asset_view("AVAX", ideas=True)["ideas"]
    assert "Watching" in before["html"] and "Copy trade" not in before["html"]
    sc.write(s.root, now)                                         # the pass confirms it: the same identity, Ready
    after = s.desk.asset_view("AVAX", ideas=True)["ideas"]
    assert after["sig"] != before["sig"] and "Ready · in zone" in after["html"] and "Copy trade" in after["html"]


def test_the_context_line_reads_the_market_outlook(tmp_path):
    from openinterests.market import interpretation as it
    close = NOW // hx.H4 * hx.H4
    doc = {"schema": it.SCHEMA, "at_ms": close - 3 * hx.H, "markets": {"AVAX": {"class": "Crypto", "state": "Downtrend"}},
           "classes": {"Crypto": {"word": "Mixed"}}, "cells": []}
    (tmp_path / it.FILE).write_text(json.dumps(doc))
    got = text(signal_card.context(tmp_path, "AVAX", close))
    assert got.endswith("close · Downtrend 1D · Crypto: Mixed"), got
    (tmp_path / it.FILE).write_text(json.dumps(dict(doc, at_ms=close - 30 * hx.H)))       # stale: left out
    assert text(signal_card.context(tmp_path, "AVAX", close)).endswith("UTC close")


def test_the_server_reads_the_signal_s_prices_itself_bounded(tmp_path, monkeypatch, sdk_types):
    """`Desk._signal_reads`: Mainnet's candles and mark, read by the server, closed candles only kept by `pre_send`."""
    from openinterests.execution import network
    s = scene(tmp_path)
    now = int(s.desk.clock() * 1000)
    asked = []

    def reader(net, timeout):
        assert net == network.MAINNET and timeout <= 3

        def read(body):
            asked.append(body["type"])
            if body["type"] == "candleSnapshot":
                r = body["req"]
                step = {"1m": 60_000, "1h": hx.H, "4h": hx.H4}[r["interval"]]
                return [{"s": "AVAX", "i": r["interval"], "t": t, "T": t + step - 1, "o": "10.5", "h": "10.6",
                         "l": "10.4", "c": "10.5", "v": "1"} for t in range(r["startTime"], r["endTime"] + 1, step)]
            return {"universe": [{"name": "BTC"}, {"name": "AVAX"}]}, [{"markPx": "1"}, {"markPx": "10.52"}]
        return read
    monkeypatch.setattr(network, "reader", reader)
    mark, candles, minutes = s.desk._signal_reads("AVAX", now)
    assert mark == D("10.52")
    assert asked == ["candleSnapshot", "candleSnapshot"] + (["candleSnapshot"] if now % hx.H >= 60_000 else []) + [
        "metaAndAssetCtxs"]
    assert [k["t"] for k in minutes] == list(range(now // hx.H * hx.H, now // 60_000 * 60_000, 60_000))
    hours = candles("AVAX", "1h", now)
    assert hours[0]["t"] <= now - 26 * hx.H + hx.H and candles("BTC", "1h", now) == []
