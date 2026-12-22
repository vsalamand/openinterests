"""AN ASSET'S PAGE CARRIES ITS PANE'S FACTS, NOT ALL OF MARKETS' (Vincent, 2026-11-15: « allège les pages en ciblant
notamment les données Markets embarquées dans Asset »): measured on the served page, 1.31 MB of its 1.51 MB were
Markets' facts — 350 markets × 57 metrics — for a pane showing one column. The page carries, for every market, the
metrics its column ranks and filters on and the scope's; the rest is read from the desk (`/api/markets/facts`) when the
pane is about to change — the pointer on its header, or the first gesture on it, which then acts as before."""
from __future__ import annotations

import json
import re

import pytest

from openinterests.app import columns
from tests.test_asset_page import Served, browser, scene  # noqa: F401 — the fixture
from tests.test_parcours_common import _kept_columns
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam


def _doc(page: str) -> dict:
    m = re.search(r'<script id="oidata" type="application/json">(.*?)</script>', page, re.S)
    return json.loads(m.group(1).replace("<\\/", "</"))


def _saved(s, order, *, timeout=10.0, page=None) -> str:
    """The pane's first column's order as the desk KEEPS it, awaited (the CI's journeys lane, 2026-11-15: the page's own
    setting is updated before its save lands — read at once, the desk's could still be the former)."""
    import time
    end = time.monotonic() + timeout
    while True:
        got = columns.view_columns(columns.load(s.root))[0]["order"]
        if got == order or time.monotonic() > end:
            return got
        #: THROUGH THE PAGE (Playwright's sync API): a route the test serves only answers while the test calls into it
        page.wait_for_timeout(50) if page is not None else time.sleep(0.05)


def _saves(p) -> list:
    """The page's saves of its setting, each counted once the desk answered it (an order back where it started proves
    nothing by itself: Codex's review of #1346)."""
    done = []
    p.on("requestfinished", lambda r: done.append(1) if r.method == "POST" and "/api/markets/columns" in r.url else None)
    return done


def _until(p, cond, timeout_ms=10_000) -> bool:
    waited = 0
    while not cond() and waited < timeout_ms:
        p.wait_for_timeout(50)
        waited += 50
    return cond()


def _metrics(keys) -> set:
    return {k.split("|", 1)[0] for k in keys}

def test_markets_page_keeps_every_fact(tmp_path, sdk_types):
    """Markets draws every column and its editor: its facts whole, nothing to read later."""
    s = scene(tmp_path)
    html = columns.data(s.desk._left_table(s.root, s.now_ms())[3][1], columns.default(), states={}, hrefs={})
    d = _doc(html)
    assert "full" not in d and len(_metrics(next(iter(d["facts"].values()))["v"])) > 10


def test_the_desk_serves_markets_facts_whole(tmp_path, sdk_types):
    s = scene(tmp_path)
    cap, _bases, _extra, (table, per) = s.desk._left_table(s.root, s.now_ms())
    #: WITH ITS CAPTURE'S LATENESS (Vincent, 2026-11-27): what the asset's pane judges at its minute read
    assert s.desk.markets_facts() == {"facts": per, "late_at": columns.late_at(cap)}
    s.tn.sc.t += 16 * 60
    assert s.desk.markets_facts()["stale"] is True
