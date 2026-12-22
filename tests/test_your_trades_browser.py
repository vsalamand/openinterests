"""YOUR TRADES IN THE BROWSER (epic history report, S3): Portfolio's block after Positions (after Balances on a phone),
« Show all », the Trade journal filtered from a row and the month, Rename then Clear — at 1280 and 400
px, on synthetic records (`tests/test_your_trades`); Vincent's kept Mainnet data is drawn without a browser in
`tests/test_history_insights_kept.py` (the browser lane refuses a skip, and the CI has no reviews clone). Each state is captured beside the validated mock-ups' names (`ux-epic-history-report/shots/`), in
`$OI_YOUR_TRADES_SHOTS` when set, else the test's own folder."""
from __future__ import annotations

import json
import os
import re
from decimal import Decimal as D
from pathlib import Path

import pytest

from openinterests.account import files as af, history as AH, insights as I
from openinterests.app import portfolio_page as pf, ui, your_trades as Y
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam, the asset page's scene
from tests.test_your_trades import A, NOW, karim, many, record

pytestmark = pytest.mark.render

SITE = "http://oi.test/"
KINDS = {".js": "application/javascript", ".css": "text/css"}
WIDTHS = (1280, 400)


def shots(tmp_path) -> Path:
    out = Path(os.environ.get("OI_YOUR_TRADES_SHOTS") or tmp_path)
    out.mkdir(parents=True, exist_ok=True)
    return out


def portfolio(rec, names=None, *, now_ms=NOW) -> str:
    """PORTFOLIO AS SERVED (`portfolio_page.frame`, `trades.positions_body`): its head loading, no position, a unified
    account's Balances, then « Your trades »."""
    from openinterests.app import trades as tr
    from tests.test_desktop_grid_and_navigation import ADDR, NOW as BOOK_NOW, SPOT, _post
    book = tr.book(None, ADDR, now_ms=BOOK_NOW, post=_post(), funds=True)
    with ui.account(A, 3), pf.given(SPOT=SPOT, HEAD=pf.head(None, now_ms=now_ms),
                                    YOURS=Y.block(rec, names, now_ms=now_ms)):
        body = tr.positions_body([], marks={}, capture=None, book=book)
        return ui.shell("Portfolio", "Portfolio", pf.frame("Portfolio", body, book=book), network="")


def journal(rec, names=None, *, now_ms=NOW) -> str:
    """THE TRADE JOURNAL AS SERVED (`portfolio_page.journal_body`), its rows the record's trades, newest first."""
    trips = [{"coin": t["coin"], "side": t["side"], "entry": D("100"), "exit": D("101"), "size": D("1"),
              "closed_ms": t["closed_ms"], "net": D(t["net"]), "fees": D("0.10")}
             for t in sorted(rec["trades"], key=lambda t: -t["closed_ms"])]
    with ui.account(A, 3), pf.given(FILTERS=Y.filters_html(rec, names, now_ms=now_ms)):
        return ui.shell("Trade journal", "Portfolio", pf.frame("Trade journal", pf.journal_body(trips)), network="")


class Site:
    """`files` served at SITE (`portfolio/`, `portfolio/journal/`, the assets), the network outside refused; the
    name's POST answered by `insights.rename` on the account's own folder under `root`."""

    def __init__(self, pw, width, files, *, root=None, rec=None):
        self.files, self.root, self.rec, self.posted = {**ui.assets(), **files}, root, rec, []
        self.b = pw.chromium.launch()
        self.p = self.b.new_page(viewport={"width": width, "height": 900})
        self.p.route(SITE + "**", self.serve)
        self.p.route(re.compile(r"https://.*"), lambda q: q.abort())
        self.p.route_web_socket(re.compile(r"wss://.*"), lambda ws: None)

    def serve(self, route):
        path = route.request.url[len(SITE):].split("?")[0]
        if path == "api/history/name" and route.request.method == "POST":
            body = json.loads(route.request.post_data)
            self.posted.append(body)
            try:
                with af.account(A):
                    said = I.rename(self.root, "testnet", body.get("key"), body.get("name"))
                    names = I.names(self.root, "testnet")
                self.files["portfolio/journal/"] = journal(self.rec, names)
                self.files["portfolio/"] = portfolio(self.rec, names)
                return route.fulfill(status=200, body=json.dumps({"ok": True, **said}), content_type="application/json")
            except ValueError as exc:
                return route.fulfill(status=400, body=json.dumps({"ok": False, "say": str(exc)}),
                                     content_type="application/json")
        body = self.files.get(path)
        route.fulfill(status=200 if body is not None else 404, body=body or "",
                      content_type=KINDS.get(path[path.rfind("."):], "text/html"))

    def go(self, path):
        self.p.goto(SITE + path)
        self.p.wait_for_load_state("load")
        return self.p

    def close(self):
        self.b.close()


@pytest.fixture
def pw():
    pw_ = pytest.importorskip("playwright.sync_api")
    with pw_.sync_playwright() as got:
        yield got


def _top(p, sel) -> float:
    return p.locator(sel).first.bounding_box()["y"]


def _keep(root, rec):
    with af.account(A):
        AH._keep(AH.folder(root, "testnet") / I.FILE, rec)


# -- Portfolio --------------------------------------------------------------------------------------------------------

def test_the_block_after_positions_on_a_computer_after_balances_on_a_phone_its_lists_and_show_all(pw, tmp_path):
    rec = record(many(14))
    costs = rec["profiles"]["costs"]
    assert costs
    for width in WIDTHS:
        s = Site(pw, width, {"portfolio/": portfolio(rec)})
        p = s.go("portfolio/")
        assert p.locator("#iyou").is_visible()
        if width >= 900:
            assert not p.locator(".pbrow").first.is_visible()
            assert _top(p, "#iyou") > _top(p, ".posx") + 60
        else:
            assert _top(p, "#iyou") > _top(p, ".pbrow")
        tiles = p.locator("#iyou a.ytc")
        assert [t.locator(".nm").inner_text() for t in tiles.all()] == [Y.month_title((2026, 12)), "All trades"]
        heads = [h.inner_text() for h in p.locator(".yl h2").all()]
        assert heads[:2] == ["What costs", "What pays"] and "<h2>Trades" not in p.content()
        first = p.locator('.yl[data-l="costs"]')
        assert first.locator(".yr:visible").count() == min(5, len(costs))
        assert first.locator("[data-all]").count() == (1 if len(costs) > 5 else 0)
        assert " ".join(p.locator(".yspan").inner_text().split()).endswith("2026 2 markets")
        p.screenshot(path=str(shots(tmp_path) / f"portfolio-many-{width}.png"), full_page=True)
        s.close()


def test_show_all_opens_the_rest_of_a_list_and_closes_it(pw, tmp_path):
    from tests.test_your_trades import _profiles
    rec = record(karim())
    rec["profiles"].update(costs=_profiles(7, -1))
    for width in WIDTHS:
        s = Site(pw, width, {"portfolio/": portfolio(rec)})
        p = s.go("portfolio/")
        costs = p.locator('.yl[data-l="costs"]')
        more = costs.locator("[data-all]")
        assert costs.locator(".yr:visible").count() == 5 and more.inner_text() == "Show all 7"
        more.click()
        assert costs.locator(".yr:visible").count() == 7 and more.inner_text() == "Show 5"
        assert more.get_attribute("aria-expanded") == "true"
        more.click()
        assert costs.locator(".yr:visible").count() == 5
        s.close()


@pytest.mark.parametrize("name,rec", [
    ("portfolio-four-trades", lambda: record(karim())),
    ("portfolio-first-trade", lambda: record(karim(1))),
    ("portfolio-connecting", lambda: None),
])
def test_four_trades_one_trade_and_loading_as_the_mock_ups_draw_them(pw, tmp_path, name, rec):
    rec = rec()
    for width in WIDTHS:
        s = Site(pw, width, {"portfolio/": portfolio(rec)})
        p = s.go("portfolio/")
        block = p.locator("#iyou")
        assert block.is_visible()
        if name == "portfolio-four-trades":
            assert [t.inner_text() for t in p.locator(".yl h2").all()][:3] == ["What costs", "What pays", "Trades"]
            assert p.locator(".yl").nth(2).locator(".yr").count() == 4
        elif name == "portfolio-first-trade":
            assert p.locator("#iyou .yr").count() == 1 and " ".join(p.locator("#iyou .yspan").inner_text().split()) == "1 trade 8 Dec 2026"
            row = p.locator("#iyou .yr")
            assert row.locator(".l2").is_visible() == (width >= 900), width       # its two short names, a computer's
            if width >= 900:
                box = [row.locator(x).bounding_box() for x in (".nm", ".l2", ".dy", ".net")]
                assert all(a["x"] + a["width"] <= b["x"] for a, b in zip(box, box[1:]))
                assert max(x["y"] + x["height"] / 2 for x in box) - min(x["y"] + x["height"] / 2 for x in box) <= 1.5
        else:
            sk = p.locator("#iyou .ytc")
            assert sk.count() == 2
            heights = {round(t.bounding_box()["height"]) for t in sk.all()}
            assert len(heights) == 1 and min(heights) > 60
        p.screenshot(path=str(shots(tmp_path) / f"{name}-{width}.png"), full_page=True)
        s.close()


# -- the Trade journal, filtered ---------------------------------------------------------------------------------------

def _visible_rows(p, width) -> int:
    return p.locator(".jnr:visible").count()


def _pill(p, width) -> str:
    """The filter's pill, its ⓘ, its computed name and its Rename: the bar's on a computer, their own row on a phone."""
    return " ".join(p.locator(".jnf" if width >= 900 else ".jns").inner_text().split())


def test_a_row_and_the_month_open_the_journal_on_their_trades_an_unknown_filter_leaves_it_whole(pw, tmp_path):
    rec = record(many(14))
    under = next(x for x in rec["profiles"]["costs"] if x["name"] == "Under 1h")
    for width in WIDTHS:
        s = Site(pw, width, {"portfolio/": portfolio(rec), "portfolio/journal/": journal(rec)}, root=tmp_path, rec=rec)
        p = s.go("portfolio/")
        p.locator(f'#iyou ~ .ytwo a[href="portfolio/journal/?f={Y.profile_id(under)}"]').click()
        p.wait_for_selector(".set:visible")
        assert p.url.endswith(f"portfolio/journal/?f={Y.profile_id(under)}")
        assert _pill(p, width).startswith("Under 1h Rename")
        assert _visible_rows(p, width) == under["n"]
        said = " ".join(p.locator(".jnsum").inner_text().split())
        assert said.startswith(f"{under['n']} trades {under['won']} wins ") and "−$210.00" in said
        p.screenshot(path=str(shots(tmp_path) / f"profile-opened-{width}.png"), full_page=False)
        p = s.go("portfolio/")
        p.locator('#iyou a[data-t="month"]').click()
        p.wait_for_selector(".set:visible")
        assert _pill(p, width).startswith("December") and _visible_rows(p, width) == 5
        assert p.locator("[data-rename]").count() == 0                         # no Rename but a profile's
        p = s.go("portfolio/journal/?f=p-unknown")
        assert p.locator(".set").count() == 0 and _visible_rows(p, width) == 14
        s.close()


def test_rename_from_the_journal_kept_shown_on_its_chip_and_its_row_then_cleared_then_clear_unfilters(pw, tmp_path):
    rec = record(many(14))
    _keep(tmp_path, rec)
    under = next(x for x in rec["profiles"]["costs"] if x["name"] == "Under 1h")
    ident = Y.profile_id(under)
    for width in WIDTHS:
        s = Site(pw, width, {"portfolio/": portfolio(rec), "portfolio/journal/": journal(rec)}, root=tmp_path, rec=rec)
        p = s.go(f"portfolio/journal/?f={ident}")
        p.locator("[data-rename]:visible").click()
        sheet = p.locator(".rkdlg")
        assert sheet.locator("h2").inner_text() == "Rename"
        assert sheet.locator("input").get_attribute("placeholder") == "Under 1h"
        p.screenshot(path=str(shots(tmp_path) / f"profile-rename-{width}.png"), full_page=False)
        sheet.locator("input").fill("x" * 40 + "\u0007")
        p.evaluate("document.querySelector('.rkdlg input').value = 'Sca\\u200blps'")     # a format character
        sheet.locator("[data-go]").click()
        p.wait_for_selector(".rksay:not(:empty)")
        assert p.locator(".rksay").inner_text() == "Not a name"
        sheet.locator("input").fill("Scalps")
        with p.expect_navigation():
            sheet.locator("[data-go]").click()
        p.wait_for_selector(".set:visible")
        #: THE COMPUTED NAME BESIDE HERS ON A COMPUTER; a phone has it in the dialog
        assert _pill(p, width).startswith("Scalps Under 1h Rename" if width >= 900 else "Scalps Rename")
        q = s.go("portfolio/")
        row = q.locator(f'a[href="portfolio/journal/?f={ident}"]')
        assert row.locator(".rn").inner_text() == "Scalps" and row.locator(".nm > i" if width >= 900 else ".own").inner_text() == "Under 1h"
        if width == 1280:
            q.screenshot(path=str(shots(tmp_path) / "portfolio-renamed-1280.png"), full_page=True)
        p = s.go(f"portfolio/journal/?f={ident}")
        p.locator("[data-rename]:visible").click()
        assert p.locator(".rkdlg input").input_value() == "Scalps"
        p.locator(".rkdlg input").fill("")
        with p.expect_navigation():
            p.locator(".rkdlg [data-go]").click()
        p.wait_for_selector(".set:visible")
        assert _pill(p, width).startswith("Under 1h Rename")
        p.locator('[data-clear="f"]:visible').click()
        assert p.url == SITE + "portfolio/journal/" and p.locator(".set").count() == 0
        assert _visible_rows(p, width) == 14
        s.close()
    assert [x["name"] for x in s.posted][-2:] == ["Scalps", ""]


def test_the_asset_tile_first_of_market_data_opening_the_journal_on_the_market_none_on_another(tmp_path, sdk_types):
    """« YOUR <COIN> TRADES » ON THE SERVED ASSET PAGE (HR-REQ-95): the common page served, the account's view drawing
    the tile first of Market data, opening the journal on the market; none on a market without a closed trade."""
    from openinterests.execution import network
    from tests.test_asset_page import Served, scene
    from tests.test_your_trades import ms, trade
    pw_ = pytest.importorskip("playwright.sync_api")
    s = scene(tmp_path)
    ts = [trade("AVAX" if i % 3 else "ETH", "Long", ms(2026, 12, 1 + i), "-30.00" if i % 2 else "45.50")
          for i in range(14)]                           # none on BTC, the scene's other market
    rec = record(ts)
    with ui.account(s.desk._account()):
        AH._keep(AH.folder(Path(s.desk.service._momentum), network.current()) / I.FILE, rec)
    srv = Served(s, tmp_path)
    n = sum(1 for t in ts if t["coin"] == "AVAX")
    won = sum(1 for t in ts if t["coin"] == "AVAX" and D(t["net"]) > 0)
    with pw_.sync_playwright() as pw:
        b = pw.chromium.launch()
        for width in WIDTHS:
            p = b.new_page(viewport={"width": width, "height": 900})
            p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
            p.goto(srv.url("avax"))
            tile = p.locator('.mdin .mdc[data-t="mine"]')
            tile.wait_for(state="attached", timeout=15000)
            #: FIRST OF MARKET DATA, RIGHT UNDER ITS HEAD AND PERIOD SWITCH (framing 106: the switch in the head)
            assert p.evaluate("""() => {var t=document.querySelector('.mdin .mdc[data-t="mine"]');
                return t.previousElementSibling.classList.contains('mdh')}""")
            assert tile.locator(".mdn").inner_text() == "Your AVAX trades"
            assert tile.locator(".mdl").inner_text() == f"{n} trades · {won} won"
            assert tile.get_attribute("href") == "portfolio/journal/?f=c-avax"
            if width < 900:                             # a phone: Market data its own tab (framing 106)
                p.click('.dtabs3 [data-pt="md"]')
            elif width < 1180:                          # a small computer: Market data a tab under the chart
                p.click('.btabs [data-tab="Market data"]')
            tile.wait_for(state="visible", timeout=5000)
            p.screenshot(path=str(shots(tmp_path) / f"asset-your-trades-{width}.png"), full_page=False)
            #: BTC: the view answered and drawn, saying none (review of 76b82639: never a count read before the view)
            with p.expect_response(lambda r: "/api/asset/view" in r.url and r.status == 200
                                   and "mine" in (r.json() or {}), timeout=15000) as got:
                p.goto(srv.url("btc"))
            assert got.value.json()["mine"] == ""
            p.wait_for_timeout(300)
            assert p.locator('.mdin .mdc[data-t="mine"]').count() == 0
            p.close()
        b.close()
    srv.server.shutdown()
