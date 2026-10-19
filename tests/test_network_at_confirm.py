"""THE NETWORK AT THE CONFIRM (independent review of the Mainnet screens, 2026-10-19, IMPORTANT): on a phone the network
selector leaves the screen when one confirms. On Mainnet the confirm buttons carry it — « Confirm trade · Mainnet »,
« Confirm close · Mainnet », a gesture's « Confirm · Mainnet » —; no warning, no step added. On Testnet the validated
words stay. The real page and the real desk on the double, in a headless browser; nothing reaches a network."""
from __future__ import annotations

import json
import re

import pytest

from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam

pytestmark = pytest.mark.render
SITE = "http://oi.test/"
KINDS = {".js": "application/javascript", ".css": "text/css"}


def _serve(files, d, plan):
    def site(route):
        req = route.request
        path = req.url[len(SITE):].split("?")[0]
        if path.startswith("api/state"):
            return route.fulfill(status=200, content_type="application/json", body=json.dumps(d.state(plan)))
        if path.startswith("api/") and req.method == "POST":
            body = json.loads(req.post_data or "{}")
            out = d.press(plan, path[4:], quote_at=body.get("quote_at"), value=body.get("value"))
            return route.fulfill(status=200, content_type="application/json", body=json.dumps(out))
        body = files[0].get(path + "index.html" if path.endswith("/") else path)
        if body is None:
            return route.fulfill(status=404, body="")
        route.fulfill(status=200, content_type=KINDS.get(path[path.rfind("."):], "text/html"), body=body)
    return site


@pytest.mark.parametrize("net, tail", [("mainnet", " · Mainnet"), ("testnet", "")])
def test_the_confirm_buttons_name_mainnet_testnet_s_words_stay(net, tail, tmp_path, sdk_types, monkeypatch):
    monkeypatch.setenv("OI_NETWORK", net)
    from playwright.sync_api import sync_playwright
    from openinterests.research.momentum_breakout import ui
    from tests.test_parcours_common import Path_
    s = Path_(tmp_path)
    r = s.recs["other"]
    s.propose()
    files = [s.site()]
    key = ui.file_of(ui.trade_href(r["instrument"], int(s.proposal(r["id"])["intention_id"].split("-")[2])))
    d = s.desk()
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        p = b.new_page(viewport={"width": 400, "height": 900})
        p.route(SITE + "**", _serve(files, d, r["id"]))
        p.route(re.compile(r"https://.*"), lambda q: q.abort())
        p.route_web_socket(re.compile(r"wss://.*"), lambda ws: None)

        def go():
            p.goto(SITE + key[:-len("index.html")])
            p.wait_for_selector("#oidecide button")

        def label(g):
            return p.locator(f'#oidecide button[data-g="{g}"]').inner_text()
        go()
        assert label("approve") == "Approve trade"                     # Approve sends nothing: no network word
        p.locator('#oidecide button[data-g="approve"]').click()
        p.wait_for_selector('#oidecide button[data-g="confirm"]')
        assert label("confirm") == "Confirm trade" + tail
        p.locator('#oidecide button[data-g="confirm"]').click()
        p.wait_for_timeout(300)
        s.tn.cycle(dt=2)
        s.tn.cycle(dt=11)
        files[0] = s.site()
        go()
        p.locator('#oidecide button[data-m="stop"]').click()
        p.fill("#oimv", "3.30")
        p.locator('#oidecide button[data-g="move_stop"]').click()
        p.wait_for_selector('#oidecide button[data-g="move_confirm"]')
        assert label("move_confirm") == "Confirm" + tail
        p.locator('#oidecide button[data-g="move_keep"]').click()
        p.wait_for_selector('#oidecide button[data-g="close"]')
        p.locator('#oidecide button[data-g="close"]').click()
        p.wait_for_selector('#oidecide button[data-g="close_confirm"]')
        assert label("close_confirm") == "Confirm close" + tail
        b.close()
