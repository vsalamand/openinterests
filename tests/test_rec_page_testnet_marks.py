"""A RECOMMENDATION'S PAGE SAID « NOT LISTED ON TESTNET » OVER A DESK THAT REFUSED NOTHING (Vincent's review on the
production copy, 2026-10-15: PYTH #81, STX #86, RSR #82 — « Not takeable · not listed on Testnet », Approve greyed,
while the decision service answered no refusal). Two causes:

1. the minute's render (`scripts/machine/paper.py`) read Testnet's marks only when a FORMER Momentum plan was active;
   every one of them closed, the marks were `{}` and every recommendation was rendered « not executable »;
2. the page's own block — written once a minute from that read — won over the desk's favourable answer.

Now the render reads the marks (one public read, as before) whenever anything needs them — an active plan, an open
recommendation, a recommendation's trade running, an attempt in flight — and the page writes as its own block only
what no read can change: a builder's market (« xyz: »), never executed on Testnet. Whether a main-dex contract is
listed is the desk's to say: it reads Testnet itself, at the moment the page asks. Its refusals of price and margin
stay intact."""
from __future__ import annotations

import json
import re
from decimal import Decimal as D

import pytest

from openinterests.research.momentum_breakout import follow
from openinterests.app import pages as mpages, ui, web
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam

MARKS = {"COINA": D("3.45"), "COINB": D("3.45")}


def _production(tmp_path, monkeypatch):
    """The production copy of 2026-10-15: the recommendations proposed, EVERY former Momentum plan closed."""
    from tests.test_parcours_common import Path_
    s = Path_(tmp_path)
    s.propose()
    sc = s.tn.sc
    for p in sorted((sc.root / "plans").glob("*.json")):
        f = json.loads(p.read_text())
        if f["status"] == "active":
            p.write_text(json.dumps(follow.withdraw(f, at_ms=sc.t * 1000, mark="3.45", why="test: all plans closed")))
    fiches = mpages.load_fiches(sc.root)
    assert fiches and all(f["status"] == "closed" for f in fiches)          # 34 former plans, all closed
    monkeypatch.setenv("OI_MOMENTUM_DIR", str(sc.root))
    monkeypatch.setenv("OI_APPROVAL_DIR", str(sc.approval))
    reads = []

    def testnet_marks(**_):
        reads.append(1)
        return dict(MARKS)
    monkeypatch.setattr(web, "testnet_marks", testnet_marks)
    return s, fiches, reads


def _render(s, fiches, reads):
    """The minute's render, as `scripts/machine/paper.py` builds it."""
    from scripts.machine import paper
    from openinterests.research.strategies import trade_top
    live = paper.momentum_live(fiches, now_ms=s.tn.sc.t * 1000)
    files = mpages.render_live(live["root"], live["fiches"], rendered_ms=s.tn.sc.t * 1000, marks=live["marks"],
                               top=trade_top.tops)
    return live, files


def _page_of(s, files, r):
    number = int(s.proposal(r["id"])["intention_id"].split("-")[2])
    return files[ui.file_of(ui.trade_href(r["instrument"], number))]


def _block(page):
    return re.search(r'id="oistatus"[^>]*data-block="([^"]*)"', page).group(1)


def test_the_render_reads_testnet_s_marks_for_an_open_recommendation_once(tmp_path, sdk_types, monkeypatch):
    s, fiches, reads = _production(tmp_path, monkeypatch)
    live, files = _render(s, fiches, reads)
    assert live["marks"] == MARKS and len(reads) == 1                      # one public read per render, not per page
    for which in ("momentum", "other"):
        assert _block(_page_of(s, files, s.recs[which])) == ""            # no « not listed on Testnet » of its own


def test_unread_marks_never_write_not_listed_into_the_page(tmp_path, sdk_types, monkeypatch):
    """Even when Testnet's marks could not be read (`{}`), the page leaves the listing to the desk."""
    s, fiches, _reads = _production(tmp_path, monkeypatch)
    from openinterests.research.strategies import trade_top
    files = mpages.render_live(s.tn.sc.root, fiches, rendered_ms=s.tn.sc.t * 1000, marks={}, top=trade_top.tops)
    for which in ("momentum", "other"):
        assert _block(_page_of(s, files, s.recs[which])) == ""


def test_nothing_that_needs_them_reads_no_marks(tmp_path):
    root = tmp_path / "momentum"
    (root / "plans").mkdir(parents=True)
    assert mpages.marks_needed(root, [], now_ms=0, approval_dir=None) is False
    assert mpages.marks_needed(root, [{"status": "closed"}], now_ms=0, approval_dir=None) is False
    assert mpages.marks_needed(root, [{"status": "active"}], now_ms=0, approval_dir=None) is True


def test_an_open_recommendation_not_yet_proposed_needs_the_marks(tmp_path):
    from openinterests.research import recommendations as recs
    from tests.test_parcours_common import a_rec
    root = tmp_path / "momentum"
    (root / recs.DIR).mkdir(parents=True)
    r = a_rec("fade", "Divergence fade", "PYTH", 1, 1_800_000_000)
    (root / recs.DIR / f"{r['id']}.json").write_text(json.dumps(r))
    assert mpages.marks_needed(root, [], now_ms=1_800_000_000 * 1000, approval_dir=None) is True
    assert mpages.marks_needed(root, [], now_ms=r["valid_until_ms"], approval_dir=None) is False


def test_an_attempt_in_flight_needs_the_marks(tmp_path):
    from openinterests.research.machine.l4 import registry
    root, approval = tmp_path / "momentum", tmp_path / "approval"
    root.mkdir()
    approval.mkdir()
    w = registry.Writer(approval / "intentions.jsonl")
    w.append({"event": "proposée", "intention_id": "i-1-81"})
    assert mpages.marks_needed(root, [], now_ms=0, approval_dir=approval) is False
    w.append({"event": "consommée", "intention_id": "i-1-81"})                # sent, its outcome not known yet
    assert mpages.marks_needed(root, [], now_ms=0, approval_dir=approval) is True
    w.append({"event": "issue", "intention_id": "i-1-81"})
    w.close()
    assert mpages.marks_needed(root, [], now_ms=0, approval_dir=approval) is False


def test_an_unreadable_need_reads_the_marks(tmp_path, monkeypatch):
    from openinterests.research import recommendations as recs

    def broken(*_a, **_k):
        raise OSError("unreadable")
    monkeypatch.setattr(recs, "read", broken)
    assert mpages.marks_needed(tmp_path, [], now_ms=0, approval_dir=None) is True


def test_the_page_s_own_block_is_only_what_no_read_can_change():
    from openinterests.research.momentum_breakout import trade_view
    xyz = {"instrument": "xyz:SPCX", "signal_expires_at": "2026-10-16T00:00:00Z", "rec_signal": None}
    main = dict(xyz, instrument="PYTH")
    assert trade_view.own_block(xyz, top={}) == "not listed on Testnet"    # a builder's market: legitimate
    assert trade_view.own_block(main, top={}) is None                      # the listing: the desk's to say
    assert trade_view.own_block(main, top={"stale_ms": 3_600_000}).startswith("stale data · ")


# -- the real desk and the real page in a browser -----------------------------------------------------------------

def _shown(page: str, state: dict) -> dict:
    """The page as the browser shows it once the desk answered `state`: its status line and Approve."""
    playwright = pytest.importorskip("playwright.sync_api")
    with playwright.sync_playwright() as pw:
        b = pw.chromium.launch()
        tab = b.new_page(viewport={"width": 1280, "height": 900})
        tab.route("**/api/state*", lambda route: route.fulfill(status=200, content_type="application/json",
                                                               body=json.dumps(state, default=str)))
        tab.route(re.compile(r"^http://localhost/(?!api/).*"), lambda route: route.fulfill(status=404, body=""))
        tab.set_content(page.replace("<head>", '<head><base href="http://localhost/trade/x/">', 1)
                        if "<head>" in page else '<base href="http://localhost/trade/x/">' + page)
        tab.wait_for_timeout(800)
        approve = tab.locator('button[data-g="approve"]')
        got = {"status": tab.inner_text("#oistatus"),
               "approve": None if approve.count() == 0 else approve.first.is_enabled()}
        b.close()
    return got


@pytest.mark.render
def test_production_scene_takeable_and_approve_enabled(tmp_path, sdk_types, monkeypatch):
    s, fiches, reads = _production(tmp_path, monkeypatch)
    _live, files = _render(s, fiches, reads)
    for which in ("momentum", "other"):
        r = s.recs[which]
        state = s.desk().state(r["id"])
        assert state["panel"] == "to_decide" and state["refusal"] is None and state["block"] is None, state
        assert _shown(_page_of(s, files, r), state) == {"status": "", "approve": True}


@pytest.mark.render
def test_the_desk_s_price_refusal_stays(tmp_path, sdk_types, monkeypatch):
    s, fiches, reads = _production(tmp_path, monkeypatch)
    _live, files = _render(s, fiches, reads)
    r = s.recs["other"]
    s.tn.sc.t += 60                                                         # past the display reads' reuse
    s.tn.book.marks["COINB"] = D("3.10")                                    # at or under the stop 3.180
    state = s.desk().state(r["id"])
    assert "at or under the stop" in state["refusal"], state
    got = _shown(_page_of(s, files, r), state)
    assert got["status"].startswith("Not takeable · ") and "under the stop" in got["status"] and got["approve"] is False


@pytest.mark.render
def test_the_desk_s_margin_refusal_stays(tmp_path, sdk_types, monkeypatch):
    s, fiches, reads = _production(tmp_path, monkeypatch)
    _live, files = _render(s, fiches, reads)
    r = s.recs["other"]
    s.tn.sc.t += 60
    s.tn.book.withdrawable = D("5.37")
    state = s.desk().state(r["id"])
    #: THE PLATFORM NAMED, AND WHAT IS NEEDED (framing 61, « Où est l'argent »)
    assert state["block"] and state["block"].startswith("available to trade $5.37, $"), state
    got = _shown(_page_of(s, files, r), state)
    assert got == {"status": "Not takeable · " + state["block"], "approve": False}


@pytest.mark.render
def test_a_builder_market_stays_not_listed_whatever_the_desk(tmp_path):
    """The page's own legitimate block: an « xyz: » market is never executed on Testnet."""
    page = ('<b id="oistatus" class="no" data-block="not listed on Testnet"></b>'
            f'<div class="held"><div class="bact">{web.decision_panel({"plan_id": "p"})}</div></div>')
    got = _shown(page, {"panel": "to_decide", "refusal": None, "block": None})
    assert got == {"status": "Not takeable · not listed on Testnet", "approve": False}
