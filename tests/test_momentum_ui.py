"""THE MOMENTUM WEB OF THE FROZEN UX (Vincent, 2026-10-05; reviews 09-screener-home,
UX-FIGEE): Markets as the home page — its columns since the manual trade process mandate, revision 6
(`tests/test_markets_columns.py`) —, the search, live prices read by the browser."""
from __future__ import annotations

import re

import copy
import json
from decimal import Decimal as D
from pathlib import Path

import pytest

from openinterests.market import capture as cap
from openinterests.app import pages, ui
from openinterests.orders.record import ms
from tests.portfolio_figures import positions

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


def test_a_position_shows_its_p_and_l_since_the_fill_at_testnet_s_price():
    """On Positions — Markets lists the plans tradable now only (Vincent, 2026-10-13)."""
    from openinterests.app import trades
    body = trades.positions_body([AAVE], capture=capture_of(AAVE=("182.3", 10488289)),
                                 marks={"AAVE": D("182.565")})
    assert list(positions(body)) == ["AAVE"] and "$182.57" in body                    # the price now, a desktop's column
    assert "+$0.50" in body and 'data-net="test"' in body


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


def test_the_search_lists_every_market_by_volume_and_opens_its_asset_s_page():
    """NO MARKET PAGE (Vincent, 2026-10-16): each market opens its asset's page (revision 6, §0quinquies.7)."""
    f = before_the_trade()
    body = ui.search_body([f], capture=capture_of(
        BTC=("86004", 2.06e9), AAVE=("179.28", 1.3e7), BNB=("788.19", 1.05e7)),
        now_ms=ms(f["signal_expires_at"]) - 60_000)
    assert rows(body) == ["BTC", "AAVE", "BNB"]
    assert body.count("<a class=\"row srch\"") == 3 and 'href="/asset/aave/"' in body and "/market/" not in body
    assert 'id="q" type="search"' in body and 'href="markets/">Cancel' in body


def test_prices_move_in_the_browser_from_hyperliquid_not_from_the_vps():
    page, script = ui.shell("Screener", "Screener", ""), ui.assets()[ui.SCRIPT_FILE]
    assert 'src="oi.js"' in page and 'href="oi.css"' in page
    assert "wss://api.hyperliquid.xyz/ws" in script and "wss://api.hyperliquid-testnet.xyz/ws" in script
    #: the one read from the VPS is the page's own new version (the in-place refresh, 2026-10-13), never a price; the
    #: others are the public spot venues' (Positioning the cache lacked, 2026-10-14) through one helper
    #: and the prices-warm signal (2026-11-03), which reads nothing back: a 204 asked, never a body read; and the risk
    #: profile's steps (2026-11-10), the Profile read again at once — never a price; and Search's markets when its
    #: palette opens (framing 61, N4), the minute's render's file; and an asset read ahead while a pointer rests on its
    #: link (Vincent, 2026-11-15: « le préchargement borné »), the same signal, a 204 — never a price; and a common page's
    #: account part (plan A3, lot 2), the account's own files read by the desk — never a price; and a page refused for
    #: want of a session asking whether one is there (plan A5, lot L3) — never a price (a beta account's signed trading,
    #: lot L2, reads through the wallet's module: `wallet.py`); and a position without a stop named for the banner (UX-B1
    #: 10c, L3 + L4 scene), the account's own state — never a price, read by the browser at Hyperliquid and given back
    #: for its display (lot L5, `oiOwnRead`: the desk's view, then Hyperliquid's `info`, its account's reads only); and
    #: « Cancel » of a new price at a signed press (Vincent, 2026-11-19): the account's preparation saved — never a price;
    #: (the asset's left pane, read again each minute, retired with it by framing 88, lot 2);
    #: and the price window's proposed levels (framing 74, lot 3: the window taken out of the asset's page into every
    #: page's script, `price_window.SCRIPT`) — the strategy editor's, never a price sent; and the market banner
    #: (framing 93, lot 4): the minute's market file (`search.json`, its key `tape`), its first prices then followed
    #: live from Hyperliquid (`oiLive`) — a list of markets, never a price kept; and usage counted (framing 93, lot 5):
    #: a theme or a Levels row opened, sent to the account's own file — nothing read back, never a price; and the green
    #: dot on « Portfolio » (history report S5, `ui.DOT_JS`): the account's own dot read, and its clears sent — never a
    #: price; and the pre-order review's candles (`candles`), read by the browser at Hyperliquid and given to the desk for
    #: the account's own review — never a price shown
    assert "allMids" in script and script.count("fetch(") == 18 and "fetch(location.href" in script
    assert ui.DOT_JS in script
    assert 'fetch("/api/strategies/assisted",{method:"POST"' in script
    assert 'fetch("/api/asset/prepare",{method:"POST"' in script
    assert ('window.oiOwnRead("/api/orders/nostop"+(fresh?"?fresh=1":""),{cache:"no-store"})' in script
            and "fetch(INFO," in script)
    assert 'fetch("/api/account/part",{cache:"no-store"' in script
    assert 'fetch("/api/warm?coin="+encodeURIComponent(c),{cache:"no-store"}).catch(function(){})' in script
    #: the asset in view, its own ticks from Hyperliquid too (2026-11-15)
    assert 'type:"activeAssetCtx"' in script
    assert 'fetch("/api/profile/steps",{cache:"no-store"})' in script and 'fetch("search.json",{cache:"no-store"})' in script
    #: an asset's visit ended by any other page shown (2026-11-08): a mark in this tab, no read
    assert 'sessionStorage.setItem("oi.visit","")' in script
    assert 'fetch(url,{cache:"no-store"}).catch(function(){})' in script
    assert "function getj(u){return fetch(u)" in script
    assert set(re.findall(r'"(https://[^/"]+)/', script)) == {
        "https://data-api.binance.vision", "https://api.exchange.coinbase.com", "https://api.hyperliquid.xyz"}
    #: THE NETWORK IN THE ACCOUNT MENU (framing 61, N3), never a label of the bar
    assert "OpenInterests</span>" not in page and "netl" not in page


def test_markets_is_rendered_at_its_address_and_its_former_files_no_more(tmp_path):
    (tmp_path / "scans").mkdir()
    (tmp_path / "scans" / "scan-h4-2026-10-04T08.json").write_text(json.dumps(SCAN))
    cap.append(tmp_path, {**capture_of(AAVE=("182.3", 10488289)), "t_ms": SUN_1000 - 60_000})
    files = pages.render_live(tmp_path, [AAVE], rendered_ms=SUN_1000, marks={"AAVE": D("182.565")})
    assert "index.html" not in files and "screener.html" not in files
    assert 'id="oitable"' in files["markets/index.html"] and 'class="apr pfrow" role="row" data-coin="AAVE"' in files["portfolio/index.html"]
    assert {"search.html", "positions.html"} <= set(files)
    assert 'href="portfolio/"' in files["markets/index.html"] and "+$0.50" in files["portfolio/index.html"]


def test_the_latest_capture_is_today_s_last_one_or_none(tmp_path):
    cap.append(tmp_path, {"t_ms": SUN_1000 - 600_000, "ctx": {}})
    cap.append(tmp_path, {"t_ms": SUN_1000 - 300_000, "ctx": {"X": []}})
    assert cap.latest(tmp_path, now_ms=SUN_1000)["t_ms"] == SUN_1000 - 300_000
    assert cap.latest(tmp_path, now_ms=SUN_1000 - 900_000) is None
