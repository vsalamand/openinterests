"""AN ASSET'S PAGE CARRIES ITS PANE'S FACTS, NOT ALL OF MARKETS' (Vincent, 2026-11-15: « allège les pages en ciblant
notamment les données Markets embarquées dans Asset »): measured on the served page, 1.31 MB of its 1.51 MB were
Markets' facts — 350 markets × 57 metrics — for a pane showing one column. The page carries, for every market, the
metrics its column ranks and filters on and the scope's; the rest is read from the desk (`/api/markets/facts`) when the
pane is about to change — the pointer on its header, or the first gesture on it, which then acts as before."""
from __future__ import annotations

import json
import re

import pytest

from openinterests.research.momentum_breakout import columns
from tests.test_asset_page import Served, browser, scene  # noqa: F401 — the fixture
from tests.test_parcours_common import _kept_columns
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam


def _doc(page: str) -> dict:
    m = re.search(r'<script id="oidata" type="application/json">(.*?)</script>', page, re.S)
    return json.loads(m.group(1).replace("<\\/", "</"))


def _metrics(keys) -> set:
    return {k.split("|", 1)[0] for k in keys}


def test_the_page_carries_its_pane_s_metrics_for_every_market_and_where_to_read_the_rest(tmp_path, sdk_types):
    s = scene(tmp_path)
    _kept_columns(s.root)                                       # « My columns »: Open interest $ first
    d = _doc(s.desk.asset_page("avax", "0"))
    full = s.desk.markets_facts()["facts"]
    cfg = columns.load(s.root)
    shown = columns.view_columns(cfg)[0]
    need = {shown["metric"], *(c["metric"] for c in shown.get("where") or []),
            *(c["metric"] for c in (cfg.get("scope") or {}).get("where") or [])}
    assert d["full"] == "/api/markets/facts" and set(d["facts"]) == set(full)
    for coin, f in d["facts"].items():
        assert _metrics(f["v"]) <= need and _metrics(f["t"]) <= need
        #: the pane's own figures, exactly the full facts'
        assert f["v"] == {k: v for k, v in full[coin]["v"].items() if _metrics([k]) <= need}
        assert {k: f[k] for k in ("u", "type", "name", "px", "sp")} == {k: full[coin][k] for k in ("u", "type", "name", "px", "sp")}


def test_markets_page_keeps_every_fact(tmp_path, sdk_types):
    """Markets draws every column and its editor: its facts whole, nothing to read later."""
    s = scene(tmp_path)
    html = columns.data(s.desk._left_table(s.root, s.now_ms())[3][0], columns.default(), states={}, hrefs={})
    d = _doc(html)
    assert "full" not in d and len(_metrics(next(iter(d["facts"].values()))["v"])) > 10


def test_the_desk_serves_markets_facts_whole(tmp_path, sdk_types):
    s = scene(tmp_path)
    _cap, _bases, _extra, (table, per) = s.desk._left_table(s.root, s.now_ms())
    assert s.desk.markets_facts() == {"facts": per}


@pytest.mark.render
@pytest.mark.journey
def test_the_pane_reads_the_rest_of_the_facts_before_its_first_change_then_acts_as_before(tmp_path, sdk_types, browser):
    s = scene(tmp_path)
    _kept_columns(s.root)
    srv = Served(s, tmp_path)
    try:
        p = browser.new_page(viewport={"width": 1280, "height": 900})
        p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
        asked = []
        p.on("request", lambda r: asked.append(r.url) if "/api/markets/facts" in r.url else None)
        p.goto(srv.url())
        p.wait_for_selector(".lp .row.here")
        p.wait_for_timeout(300)
        assert asked == []                                         # nothing read while the pane is only shown
        first = p.evaluate("[...document.querySelectorAll('.lp .row')].map(r => r.dataset.coin)")
        #: its order flipped: the rest read once, then the gesture done, as before
        p.click('.lp [data-act="order"]')
        p.wait_for_function(f"() => document.querySelector('.lp .row').dataset.coin !== {first[0]!r}")
        assert columns.load(s.root)["columns"][0]["order"] == "lowest" and len(asked) == 1
        #: another metric chosen in its menu: its figures there, from the facts read
        p.click('.lp [data-act="menu"]')
        p.wait_for_selector(".cpop .pmenu")
        p.click('.cpop [data-m="funding"]')
        assert len(asked) == 1
        p.close()
    finally:
        srv.server.shutdown()


@pytest.mark.render
@pytest.mark.journey
def test_a_pointer_on_the_pane_s_header_reads_the_rest_ahead(tmp_path, sdk_types, browser):
    s = scene(tmp_path)
    _kept_columns(s.root)
    srv = Served(s, tmp_path)
    try:
        p = browser.new_page(viewport={"width": 1280, "height": 900})
        p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
        asked = []
        p.on("request", lambda r: asked.append(r.url) if "/api/markets/facts" in r.url else None)
        p.goto(srv.url())
        p.hover(".lp .ctitle")
        p.wait_for_timeout(300)
        assert len(asked) == 1
        p.close()
    finally:
        srv.server.shutdown()
