"""THE MOMENTUM WEB OF THE FROZEN UX (Vincent, 2026-10-05; reviews 09-screener-home,
UX-FIGEE): the Screener as the home page — only the trade candidates under the
open positions, a plan Testnet cannot execute in grey, the last scan and the
countdown to the next, the search, live prices read by the browser."""
from __future__ import annotations

import re

import copy
import json
from decimal import Decimal as D
from pathlib import Path

import pytest

from openinterests.research.momentum_breakout import capture as cap, pages, ui
from openinterests.research.momentum_breakout.record import ms

DATA = Path(__file__).parent / "fixtures" / "momentum" / "web" / "data"
AAVE = json.loads((DATA / "mbs-AAVE-2026100308-2026100316.json").read_text())
SCAN = json.loads((DATA / "scan-h4-2026-10-04T08.json").read_text())
SUN_0601 = ms("2026-10-04T04:01:00.000Z")
SUN_1000 = ms("2026-10-04T08:00:00.000Z")
MON_1232 = ms("2026-10-05T10:32:00.000Z")


def before_the_trade():
    f = copy.deepcopy(AAVE)
    f["decision"] = dict(f["decision"], choice="pending", at=None)
    f["execution"] = dict(f["execution"], state="not entered", declared=None)
    return f


def a_plan(coin, *, stop, target, price, rank=2):
    f = before_the_trade()
    f.update(plan_id=f"mbs-{coin}-x", instrument=coin, initial_stop=str(stop), rank=rank)
    f["target"] = dict(f["target"], price=str(target))
    f["execution"]["suggested"] = dict(f["execution"]["suggested"], entry_price=str(price))
    return f


def capture_of(**coins):
    """A capture holding `coin=(mark, 24h volume)`."""
    return {"t_ms": SUN_0601, "ctx": {c: ["1", str(m), str(m), "0.00001", str(v)]
                                      for c, (m, v) in coins.items()}}


def rows(html):
    return [part.split('data-coin="')[1].split('"')[0] for part in html.split('class="row')[1:]]


def test_the_home_lists_a_plan_still_to_decide_with_its_rr_at_the_price_now():
    body = ui.screener_body([before_the_trade()], scan=SCAN, capture=capture_of(AAVE=("182.23", 11820334)),
                            testnet_marks={"AAVE": D("182.2")}, now_ms=SUN_0601)
    assert rows(body) == ["AAVE"]
    #: the 24h volume in its desktop column; the phone's line reads the open interest (2026-10-13)
    assert "$182.23" in body and "RR 5.9" in body and ">$11.8M<" in body and ">OI $182<" in body
    assert 'href="/trade/3"' in body
    assert 'class="row grey"' not in body


def test_a_position_shows_its_p_and_l_since_the_fill_at_testnet_s_price():
    """On Positions — Markets lists the plans tradable now only (Vincent, 2026-10-13)."""
    from openinterests.research.momentum_breakout import trades
    body = trades.positions_body([AAVE], capture=capture_of(AAVE=("182.3", 10488289)),
                                 marks={"AAVE": D("182.565")})
    assert rows(body) == ["AAVE"] and "● Open" in body
    assert "$182.57" in body or "$182.565" in body
    assert "+0.55 %" in body and 'data-net="test"' in body


@pytest.mark.parametrize("coin, marks", [("CRV", {"AAVE": D(1)}), ("xyz:BRENTOIL", {"xyz:BRENTOIL": D(1)})])
def test_a_plan_testnet_cannot_execute_is_grey(coin, marks):
    f = a_plan(coin, stop="0.36639", target="0.40706", price="0.37994")
    body = ui.screener_body([f], scan=SCAN, capture=capture_of(**{coin: ("0.38157", 6680167)}),
                            testnet_marks=marks, now_ms=SUN_0601)
    assert 'class="row grey"' in body and 'class="fig mut"' in body and "RR 1.7" in body


def test_the_plans_by_open_interest_and_no_position():
    low = a_plan("ETH", stop="2600", target="2800", price="2700")           # RR 1.0
    high = a_plan("SOL", stop="118", target="140", price="120")             # RR 10.0
    body = ui.screener_body([low, AAVE, high], scan=SCAN,
                            capture=capture_of(ETH=("2700", 9e8), SOL=("120", 1e8), AAVE=("182.3", 1e7)),
                            testnet_marks={"AAVE": D("182.565"), "ETH": D(1), "SOL": D(1)}, now_ms=SUN_1000)
    assert rows(body) == ["ETH", "SOL"]                                    # by OI in dollars, never by RR


def test_without_a_candidate_the_list_says_when_the_next_scan_runs():
    body = ui.screener_body([], scan=SCAN, capture=None, testnet_marks={}, now_ms=MON_1232)
    assert "No trade candidate. Next scan 14:00 Paris." in body
    assert "Last scan 10:00 Paris" in body and "Next scan in 1 h 28 min" in body


def test_an_ended_plan_or_one_already_decided_is_not_a_candidate():
    ended = before_the_trade()
    ended["status"] = "closed"
    rejected = before_the_trade()
    rejected["decision"] = dict(rejected["decision"], choice="refusée")
    late = before_the_trade()
    assert not ui.is_candidate(ended, SUN_0601) and not ui.is_candidate(rejected, SUN_0601)
    assert not ui.is_candidate(late, ms(late["signal_expires_at"]))


@pytest.mark.parametrize("now, nxt", [("2026-10-05T10:32:00Z", "2026-10-05T12:00:05Z"),
                                      ("2026-10-05T12:00:04Z", "2026-10-05T12:00:05Z"),
                                      ("2026-10-05T12:00:05Z", "2026-10-05T16:00:05Z")])
def test_the_next_scan_is_the_detection_timer_s(now, nxt):
    assert ui.next_scan_ms(ms(now.replace("Z", ".000Z"))) == ms(nxt.replace("Z", ".000Z"))


def test_the_search_lists_every_market_by_volume_and_opens_only_a_trade_s_page():
    """NO MARKET PAGE (Vincent, 2026-10-16): a market with a plan to decide or a position opens that trade's page."""
    f = before_the_trade()
    body = ui.search_body([f], capture=capture_of(
        BTC=("86004", 2.06e9), AAVE=("179.28", 1.3e7), BNB=("788.19", 1.05e7)),
        now_ms=ms(f["signal_expires_at"]) - 60_000)
    assert rows(body) == ["BTC", "AAVE", "BNB"]
    assert body.count("<a class=\"row\"") == 1 and f'href="{ui.page_href(f)}"' in body and "/market/" not in body
    assert 'id="q" type="search"' in body and 'href="index.html">Cancel' in body


def test_prices_move_in_the_browser_from_hyperliquid_not_from_the_vps():
    page, script = ui.shell("Screener", "Screener", ""), ui.assets()[ui.SCRIPT_FILE]
    assert 'src="oi.js"' in page and 'href="oi.css"' in page
    assert "wss://api.hyperliquid.xyz/ws" in script and "wss://api.hyperliquid-testnet.xyz/ws" in script
    #: the one read from the VPS is the page's own new version (the in-place refresh, 2026-10-13), never a price; the
    #: others are the public spot venues' (Positioning the cache lacked, 2026-10-14) through one helper
    assert "allMids" in script and script.count("fetch(") == 2 and "fetch(location.href" in script
    assert "function getj(u){return fetch(u)" in script
    assert set(re.findall(r'"(https://[^/"]+)/', script)) == {"https://api.binance.com", "https://api.exchange.coinbase.com"}
    assert "OpenInterests</span>" not in page and "<summary>Testnet<svg" in page


def test_the_screener_is_the_home_page_and_keeps_its_former_address(tmp_path):
    (tmp_path / "scans").mkdir()
    (tmp_path / "scans" / "scan-h4-2026-10-04T08.json").write_text(json.dumps(SCAN))
    cap.append(tmp_path, {**capture_of(AAVE=("182.3", 10488289)), "t_ms": SUN_1000 - 60_000})
    files = pages.render_live(tmp_path, [AAVE], rendered_ms=SUN_1000, marks={"AAVE": D("182.565")})
    assert files["index.html"] == files["screener.html"]
    assert "Last scan 10:00 Paris" in files["index.html"] and "$10.5M Vol" in files["positions.html"]
    assert {"search.html", "positions.html"} <= set(files)
    assert 'href="positions.html"' in files["index.html"] and "+0.55 %" in files["positions.html"]


def test_the_latest_capture_is_today_s_last_one_or_none(tmp_path):
    cap.append(tmp_path, {"t_ms": SUN_1000 - 600_000, "ctx": {}})
    cap.append(tmp_path, {"t_ms": SUN_1000 - 300_000, "ctx": {"X": []}})
    assert cap.latest(tmp_path, now_ms=SUN_1000)["t_ms"] == SUN_1000 - 300_000
    assert cap.latest(tmp_path, now_ms=SUN_1000 - 900_000) is None
