"""YOUR TRADES IN THE BROWSER (epic history report, S3): Portfolio's block after Positions (after Balances on a phone),
« Show all », the Trade journal filtered from a row, the month and the asset tile, Rename then Clear — at 1280 and 400
px, on synthetic records (`tests/test_your_trades`) and on Vincent's kept Mainnet data (skipped without the reviews
clone). Each state is captured beside the validated mock-ups' names (`ux-epic-history-report/shots/`), in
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
    with ui.account(A, 3), pf.given(SPOT=SPOT, HEAD=pf.head(None, {"open": True}, now_ms=now_ms),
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
            assert not p.locator(".pbrow").is_visible()
            assert _top(p, "#iyou") > _top(p, ".pmain .empty, .pmain .row") - 1
        else:
            assert _top(p, "#iyou") > _top(p, ".pbrow")
        tiles = p.locator("#iyou .mdc.itile")
        assert [t.locator(".mdn").inner_text() for t in tiles.all()] == ["Last month", "All trades"]
        heads = [h.inner_text() for h in p.locator(".irep .rh h5").all()]
        assert heads[:2] == ["What costs", "What pays"] and ">Trades<" not in p.content()
        first = p.locator(".irep .rsec.ilist").first
        assert first.locator(".irow:visible").count() == min(5, len(costs))
        assert first.locator("summary.rall").count() == (1 if len(costs) > 5 else 0)
        assert p.locator(".iread").inner_text().endswith("· 2 markets")
        p.screenshot(path=str(shots(tmp_path) / f"portfolio-many-{width}.png"), full_page=True)
        s.close()


def test_show_all_opens_the_rest_of_a_list_without_a_script(pw, tmp_path):
    from tests.test_your_trades import _profiles
    rec = record(karim())
    rec["profiles"].update(costs=_profiles(7, -1))
    for width in WIDTHS:
        s = Site(pw, width, {"portfolio/": portfolio(rec)})
        p = s.go("portfolio/")
        costs = p.locator(".irep .rsec.ilist").first
        assert costs.locator(".irow:visible").count() == 5
        costs.locator("summary.rall").click()
        assert costs.locator(".irow:visible").count() == 7 and not costs.locator("summary.rall").is_visible()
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
            assert [t.inner_text() for t in p.locator(".irep .rh h5").all()][:3] == ["What costs", "What pays", "Trades"]
            assert p.locator(".irep .ilist").nth(2).locator(".irow").count() == 4
        elif name == "portfolio-first-trade":
            assert p.locator("#iyou .irow").count() == 1 and p.locator("#iyou .iread").inner_text() == "1 trade · 8 Dec 2026"
        else:
            sk = p.locator("#iyou .mdc.itile")
            assert sk.count() == 2
            heights = {round(t.bounding_box()["height"]) for t in sk.all()}
            assert len(heights) == 1 and min(heights) > 60
        p.screenshot(path=str(shots(tmp_path) / f"{name}-{width}.png"), full_page=True)
        s.close()


# -- the Trade journal, filtered ---------------------------------------------------------------------------------------

def _visible_rows(p, width) -> int:
    return p.locator(".jj .jr:visible" if width >= 900 else ".jbook>.jrow:visible").count()


def test_a_row_and_the_month_open_the_journal_on_their_trades_an_unknown_filter_leaves_it_whole(pw, tmp_path):
    rec = record(many(14))
    under = next(x for x in rec["profiles"]["costs"] if x["name"] == "Under 1h")
    f = Y.filters(rec, now_ms=NOW)
    for width in WIDTHS:
        s = Site(pw, width, {"portfolio/": portfolio(rec), "portfolio/journal/": journal(rec)}, root=tmp_path, rec=rec)
        p = s.go("portfolio/")
        p.locator(f'#iyou ~ .irep a[href="portfolio/journal/?f={Y.profile_id(under)}"]').click()
        p.wait_for_selector(".rfilter .fchip")
        assert p.url.endswith(f"portfolio/journal/?f={Y.profile_id(under)}")
        assert p.locator(".rfilter .fchip").inner_text() == f"Under 1h · {under['n']}"
        assert _visible_rows(p, width) == under["n"]
        assert p.locator(".rsum .jtl").inner_text().split() == [*f[Y.profile_id(under)]["count"].split(),
                                                               *f[Y.profile_id(under)]["won"].split(),
                                                               f[Y.profile_id(under)]["net"]]
        assert p.locator(".rfilter .rlink").inner_text() == "Rename"
        p.screenshot(path=str(shots(tmp_path) / f"profile-opened-{width}.png"), full_page=False)
        p = s.go("portfolio/")
        p.locator('#iyou a[data-t="month"]').click()
        p.wait_for_selector(".rfilter .fchip")
        assert p.locator(".rfilter .fchip").inner_text() == "Dec 2026 · 5" and _visible_rows(p, width) == 5
        assert p.locator(".rfilter .rlink").count() == 0                       # no Rename but a profile's
        p = s.go("portfolio/journal/?f=p-unknown")
        assert p.locator(".rfilter").count() == 0 and _visible_rows(p, width) == 14
        s.close()


def test_rename_from_the_journal_kept_shown_on_its_chip_and_its_row_then_cleared_then_clear_unfilters(pw, tmp_path):
    rec = record(many(14))
    _keep(tmp_path, rec)
    under = next(x for x in rec["profiles"]["costs"] if x["name"] == "Under 1h")
    ident = Y.profile_id(under)
    for width in WIDTHS:
        s = Site(pw, width, {"portfolio/": portfolio(rec), "portfolio/journal/": journal(rec)}, root=tmp_path, rec=rec)
        p = s.go(f"portfolio/journal/?f={ident}")
        p.locator(".rfilter .rlink").click()
        sheet = p.locator(".psheet")
        assert sheet.locator("h3").inner_text() == "Rename"
        assert sheet.locator(".pin").get_attribute("placeholder") == "Under 1h"
        p.screenshot(path=str(shots(tmp_path) / f"profile-rename-{width}.png"), full_page=False)
        sheet.locator(".pin").fill("x" * 40 + "\u0007")
        p.evaluate("document.querySelector('.psheet .pin').value = 'Sca\\u200blps'")     # a format character
        sheet.locator(".pgo").click()
        p.wait_for_selector(".psheet .psay:not(:empty)")
        assert p.locator(".psheet .psay").inner_text() == "Not a name"
        sheet.locator(".pin").fill("Scalps")
        with p.expect_navigation():
            sheet.locator(".pgo").click()
        p.wait_for_selector(".rfilter .fchip")
        assert p.locator(".rfilter .fchip").inner_text() == f"Scalps · {under['n']}"
        assert p.locator(".rcomp").inner_text() == "Under 1h"
        q = s.go("portfolio/")
        row = q.locator(f'a[href="portfolio/journal/?f={ident}"]')
        assert row.locator(".rn").inner_text() == "Scalps" and row.locator(".sub").first.inner_text().startswith("Under 1h · ")
        if width == 1280:
            q.screenshot(path=str(shots(tmp_path) / "portfolio-renamed-1280.png"), full_page=True)
        p = s.go(f"portfolio/journal/?f={ident}")
        p.locator(".rfilter .rlink").click()
        assert p.locator(".psheet .pin").input_value() == "Scalps"
        p.locator(".psheet .pin").fill("")
        with p.expect_navigation():
            p.locator(".psheet .pgo").click()
        p.wait_for_selector(".rfilter .fchip")
        assert p.locator(".rfilter .fchip").inner_text() == f"Under 1h · {under['n']}" and p.locator(".rcomp").count() == 0
        p.locator(".rfilter a.sec").click()
        p.wait_for_load_state("load")
        assert p.url == SITE + "portfolio/journal/" and p.locator(".rfilter").count() == 0
        assert _visible_rows(p, width) == 14
        s.close()
    assert [x["name"] for x in s.posted][-2:] == ["Scalps", ""]


# -- the asset page --------------------------------------------------------------------------------------------------

def test_the_asset_tile_first_of_market_data_opening_the_journal_on_the_market_none_on_another(tmp_path, sdk_types):
    from pathlib import Path as _P

    from openinterests.execution import network
    from tests.test_asset_page import Served, scene
    pw_ = pytest.importorskip("playwright.sync_api")
    s = scene(tmp_path)
    from tests.test_your_trades import ms, trade
    ts = [trade("AVAX" if i % 3 else "ETH", "Long", ms(2026, 12, 1 + i), "-30.00" if i % 2 else "45.50")
          for i in range(14)]                           # none on BTC, the scene's other market
    rec = record(ts)
    with ui.account(s.desk._account()):
        AH._keep(AH.folder(_P(s.desk.service._momentum), network.current()) / I.FILE, rec)
    srv = Served(s, tmp_path)
    n = sum(1 for t in ts if t["coin"] == "AVAX")
    with pw_.sync_playwright() as pw:
        b = pw.chromium.launch()
        for width in WIDTHS:
            p = b.new_page(viewport={"width": width, "height": 900})
            p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
            p.goto(srv.url("avax"))
            tile = p.locator('.mdin .mdc[data-t="mine"]')
            tile.wait_for(state="attached", timeout=15000)
            assert p.evaluate("""() => {var t=document.querySelector('.mdin .mdc[data-t="mine"]');
                return t.nextElementSibling.classList.contains('mdseg') && !t.previousElementSibling.classList.contains('mdc')}""")
            assert tile.locator(".mdn").inner_text() == "Your AVAX trades"
            assert tile.locator(".mdl").inner_text() == f"{n} trades · {sum(1 for t in ts if t['coin'] == 'AVAX' and D(t['net']) > 0)} won"
            assert tile.get_attribute("href") == "portfolio/journal/?f=c-avax"
            if width < 900:                             # a phone: Market data the first tab
                p.click('.btabs [data-tab="Market data"]')
            tile.wait_for(state="visible", timeout=5000)
            assert tile.is_visible()
            p.screenshot(path=str(shots(tmp_path) / f"asset-your-trades-{width}.png"), full_page=False)
            p.goto(srv.url("btc"))
            p.wait_for_timeout(1500)
            assert p.locator('.mdin .mdc[data-t="mine"]').count() == 0
            p.close()
        b.close()
    srv.server.shutdown()


# -- Vincent's kept data ---------------------------------------------------------------------------------------------

REVIEWS = Path.home() / ".cache" / "openinterests" / "reviews-repo"
KEPT = REVIEWS / "bmad" / "initiative-trading-agent" / "tickets" / "epic-history-report" / "kept"
VINCENT = "0x2e50af7fca1a68c990c8292b3ef8155ec76c6ba7"


def vincent_record() -> dict:
    """HIS RECORD AS THE PASS WRITES IT, FROM HIS KEPT READS: S1's trades and results, S2's profiles and 1 % read from
    the kept candles (`account.context.tag`, `one_percent`, `profiles.report`)."""
    from openinterests.account import context as C, profiles as P

    def kept(name):
        return json.loads((KEPT / f"{name}-{VINCENT}.json").read_text())
    fills, funding, orders = (kept(n)["rows"] for n in ("fills", "funding", "historical-orders"))
    trades = I.trades_of(fills, funding)
    r_read = I.stops(trades, kept("journal")["trades"], orders)
    doc = kept("candles")
    got = {"store": {k: doc[k] for k in ("candles", "hours", "funding")}, "missing": {}}
    tagged = C.tag(trades, got, now_ms=doc["now_ms"], categories=doc["categories"])
    rows = [{"key": C.key(t), "values": tagged[C.key(t)]["values"], "net": t["net_usd"], "closed_ms": t["closed_ms"],
             "r": t["r"] if t.get("stop_status") == I.STOP_KNOWN else None} for t in sorted(trades, key=lambda t: t["closed_ms"])]
    rep = P.report(rows, r_read=r_read)
    gone = C.one_percent(trades, got, now_ms=doc["now_ms"])

    def k(p):
        return dict(p, dollars=str(p["dollars"].quantize(D("0.01"))), r=None if p["r"] is None else str(p["r"]))
    rec = {"last": {"status": I.COMPLETE, "results": I._results(trades, r_read, doc["now_ms"], None)},
           "trades": I.kept_trades(trades),
           "profiles": {"tried": rep["tried"], "r_shown": rep["r_shown"], "costs": [k(p) for p in rep["costs"]],
                        "pays": [k(p) for p in rep["pays"]],
                        "per_trade": {key: dict(v, names=P.names(v["values"]), two=P.two(v["values"]))
                                      for key, v in tagged.items()},
                        "one_percent": dict(gone, dollars=str(gone["dollars"]))}}
    return json.loads(json.dumps(rec, default=str))


@pytest.mark.skipif(not KEPT.is_dir(), reason=f"the private reviews clone is absent ({KEPT})")
def test_vincent_s_kept_account_its_block_and_its_journal_as_the_mock_ups_draw_them(pw, tmp_path):
    rec = vincent_record()
    now = max(t["closed_ms"] for t in rec["trades"]) + 2 * 3_600_000
    for width in WIDTHS:
        s = Site(pw, width, {"portfolio/": portfolio(rec, now_ms=now), "portfolio/journal/": journal(rec, now_ms=now)},
                 root=tmp_path, rec=rec)
        p = s.go("portfolio/")
        assert p.locator("#iyou .mdc.itile .mdn").last.inner_text() == "All trades"
        heads = [h.inner_text() for h in p.locator(".irep .rh h5").all()]
        assert heads[:2] == ["What costs", "What pays"]
        text = p.locator("#iyou").inner_text() + p.locator(".irep").inner_text()
        assert not re.search(r"≈|≤|not read|Not available", text)
        p.screenshot(path=str(shots(tmp_path) / f"portfolio-vincent-{width}.png"), full_page=True)
        first = p.locator(".irep .rsec.ilist .irow").first
        first.click()
        p.wait_for_selector(".rfilter .fchip")
        n = int(p.locator(".rfilter .fchip").inner_text().rsplit(" · ", 1)[1])
        assert _visible_rows(p, width) == n
        s.close()
