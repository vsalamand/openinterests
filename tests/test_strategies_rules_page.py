"""THE PLAYBOOK'S RULES PAGE (Vincent, 2026-10-27; the mock-ups v11 and their independent reviews): a strategy's
rules on one page in the order of the decision — the Timeframe, the Setup and what cancels it, the Entry, Context,
Abstains when — a role by its section and its colour, never a tag; a key level a criterion like the others.

- the Timeframe heads the page; pressed, a dry run of the editor's own `configure` says what moves with it, old → new,
  before Change writes anything;
- « Invalidated if » says « None » for a version that has none (a version before the timeframe mandate reads without
  invalidation) and « Added » once an upgrade adds one; each delay names its origin;
- the Entry reads « At Confirm » or « After a trigger »; a candle's shape entered at Confirm shows in Entry, judged as
  before;
- « + Add » in a section lists what fits it — an event in the Setup on its unit, a condition elsewhere — grouped by
  Location · Mechanism · Shape · Behavior, each with what it is for; added, it takes the section's role.
At 400 and 1 280 px, no page error. The front end only: no module the campaign pins is touched."""
from __future__ import annotations

import copy
import functools
import threading
from http.server import ThreadingHTTPServer

import pytest

from openinterests.research.strategies import builder_page, document as doc, editor as ed, momentum, store
from tests.test_strategies_builder_page import _serve
from tests.test_strategies_configuration import crit, route_a
from tests.test_strategies_edit_page import _dashboard

pytestmark = pytest.mark.render
WIDTHS = [400, 1280]
ID, NOW = "consolidation", "2026-10-17T12:00:00.000Z"


def _browser(url, width):
    playwright = pytest.importorskip("playwright.sync_api")
    pw = playwright.sync_playwright().start()
    b = pw.chromium.launch()
    p = b.new_page(viewport={"width": width, "height": 900})
    errors = []
    p.on("pageerror", lambda e: errors.append(str(e)))
    p.goto(url)
    p.wait_for_selector("#bcrit .kcard")
    return pw, b, p, errors


@pytest.fixture
def momentum_page(tmp_path, request):
    """Momentum's v6, a version before the timeframe mandate: no roles, no invalidation."""
    root, servers, url = _serve(tmp_path)
    pw, b, p, errors = _browser(url, request.param)
    yield p, root
    assert errors == []
    b.close()
    pw.stop()
    for s in servers:
        s.shutdown()


def consolidation() -> dict:
    """A Daily breakout entered at Confirm, its candle decisive, abstaining from a 24h move over 15 %."""
    d = route_a()
    d["selection"]["criteria"].insert(1, dict(crit("m.body", "1D", "setup", "at_least"), values=["0.60"]))
    d["selection"]["criteria"].append({"element": "m.change", "params": {"window": "24h"}, "comparison": "at_most",
                                       "values": ["0.15"], "role": "abstain"})
    return d


@pytest.fixture
def v2_page(tmp_path, request):
    root, site = tmp_path / "root", tmp_path / "site"
    store.create(root, ident=ID, name="Breakout after consolidation", rules=doc.rules(copy.deepcopy(consolidation())), now=NOW)
    store.save(root, ID, now=NOW)
    page = site / "strategies" / ID / "edit" / "index.html"
    page.parent.mkdir(parents=True)
    page.write_text(builder_page.builder_page(ID, "Breakout after consolidation"))
    from openinterests.research.momentum_breakout import ui
    for name, text in ui.assets().items():
        (site / name).write_text(text)
    editor = ThreadingHTTPServer(("127.0.0.1", 0), ed.handler(ed.Editor(root)))
    dash = _dashboard()
    dash.Handler.strategies_port, dash.Handler.api_port = editor.server_address[1], 9
    front = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(dash.Handler, directory=str(site)))
    for s in (editor, front):
        threading.Thread(target=s.serve_forever, daemon=True).start()
    pw, b, p, errors = _browser(f"http://127.0.0.1:{front.server_address[1]}/strategies/{ID}/edit/", request.param)
    yield p, root
    assert errors == []
    b.close()
    pw.stop()
    for s in (editor, front):
        s.shutdown()


def closed(p):
    p.wait_for_function("document.getElementById('blayer').innerHTML === ''", timeout=10000)


@pytest.mark.parametrize("momentum_page", WIDTHS, indirect=True)
def test_one_rules_page_in_the_order_of_the_decision(momentum_page):
    p, _root = momentum_page
    tabs = p.locator("[data-sec]:visible").all_inner_texts()
    assert tabs == ["Rules", "Plan", "Risk", "Universe"]
    assert p.locator("#bcrit [data-rsec]").evaluate_all("xs => xs.map(x => x.dataset.rsec)") == ["setup", "entry", "context", "abstain"]
    #: THE TIMEFRAME HEADS THE PAGE, the version's own unit pressed
    assert p.locator("#btfseg [aria-pressed=true]").inner_text() == "4H"
    #: a role by its section, never a tag; no Long · Short on a card; no tiles
    assert p.locator("#bcrit .kcard .dir.d-long, #bcrit .kcard .dir.d-short").count() == 0
    assert all(t.strip() not in ("Setup", "Context", "Abstains when", "Trigger") for t in p.locator("#bcrit .kcard .dir").all_inner_texts())
    assert p.locator("#bsummary").is_hidden()
    setup = p.locator('[data-rsec="setup"] .kcard')
    assert setup.count() == 1 and "A-B-C" in setup.inner_text().replace("–", "-").replace("‑", "-")
    assert p.locator('[data-rsec="context"] .rn').inner_text() == "8"


@pytest.mark.parametrize("momentum_page", WIDTHS, indirect=True)
def test_a_version_before_the_mandate_has_no_price_invalidation_and_its_delay_names_its_origin(momentum_page):
    p, _root = momentum_page
    rows = p.locator("#binv .prow").all_inner_texts()
    assert rows[0].startswith("Price") and "None" in rows[0] and "Added" not in rows[0]
    assert rows[1].startswith("Confirm") and "from the setup close" in rows[1]
    entry = p.inner_text('[data-rsec="entry"]')
    assert "At Confirm" in entry and "After a trigger" in entry and "At once · max" in entry


@pytest.mark.parametrize("momentum_page", WIDTHS, indirect=True)
def test_the_timeframe_says_what_changes_before_it_changes(momentum_page):
    p, root = momentum_page
    p.click('#btfseg [data-rtf="Daily"]')
    p.wait_for_selector("#btfchg")
    assert p.inner_text(".sheeth h3") == "Timeframe · 4H → Daily"
    said = p.inner_text("#btfchg")
    assert "Timeframe" in said and "Price" in said and "Daily close under C" in said
    assert store.draft(root, momentum.ID) is None                                  # a dry run: nothing written
    p.click("#blayer [data-sa='1']")                                               # « Change »
    closed(p)
    d = store.draft(root, momentum.ID)
    assert d["result"]["composition"]["configuration"]["timeframe"] == "Daily"
    assert [c["params"].get("window") for c in d["selection"]["criteria"] if c.get("role") == "setup"] == ["1D"]
    p.wait_for_function("document.querySelector('#btfseg [aria-pressed=true]').textContent === 'Daily'")
    #: THE UPGRADE'S INVALIDATION, SAID — never silently (review of v10, objection 2)
    price = p.locator("#binv .prow").first.inner_text()
    assert "Daily close under C" in price and "ADDED" in price.upper()


@pytest.mark.parametrize("v2_page", WIDTHS, indirect=True)
def test_the_candle_entered_at_confirm_shows_in_entry_judged_as_before(v2_page):
    p, root = v2_page
    assert [t.split("\n")[0] for t in p.locator('[data-rsec="setup"] .kcard .knm').all_inner_texts()] == ["Breakout · 20-candle high"]
    candle = p.locator('[data-rsec="entry"] [data-rc]')
    assert candle.count() == 1 and "Decisive candle" in candle.inner_text() and "the Daily setup candle" in candle.inner_text()
    stored = store.load(root, ID, 1)["selection"]["criteria"][1]
    assert (stored["element"], stored["role"], stored["params"]["window"]) == ("m.body", "setup", "1D")   # unchanged
    rows = p.locator("#binv .prow").all_inner_texts()
    assert "Confirm" in rows[1] and "Within 2 Daily candles" in rows[1] and "from the setup close" in rows[1]
    assert p.locator('[data-rsec="abstain"] .kcard').count() == 1


@pytest.mark.parametrize("v2_page", WIDTHS, indirect=True)
def test_add_lists_what_fits_its_section_by_type_with_what_it_is_for(v2_page):
    p, root = v2_page
    p.click("#badd-setup")
    assert p.inner_text(".sheeth h3") == "Add to Setup · Daily"
    groups = p.locator("#blayer .grp").all_inner_texts()
    assert [g.upper() for g in groups] == ["LOCATION", "MECHANISM", "BEHAVIOR"]
    picks = p.locator("#blayer .pick[data-add]")
    ids = picks.evaluate_all("xs => xs.map(x => x.dataset.add)")
    assert {"level:swept", "level:crossed", "m.breakout_high", "m.structure_abc"} <= set(ids)
    assert "m.funding" not in ids                                                 # a condition
    assert all(u.strip() for u in p.locator("#blayer .pick[data-add] .kuse").all_inner_texts())
    p.click("#bsx")
    p.click("#badd-context")
    ids = p.locator("#blayer .pick[data-add]").evaluate_all("xs => xs.map(x => x.dataset.add)")
    assert {"m.funding", "m.range_width", "level:key", "m.volume"} <= set(ids) and "m.breakout_high" not in ids
    assert "NOT AVAILABLE" in p.inner_text("#blayer").upper()
    p.click("#bsx")
    #: ADDED UNDER « ABSTAINS WHEN »: the author's abstention, stored as its complement
    p.click("#badd-abstain")
    ids = p.locator("#blayer .pick[data-add]").evaluate_all("xs => xs.map(x => x.dataset.add)")
    assert "level:key" not in ids and "m.ema_vs_ema" not in ids                     # no « above or below » to abstain on
    p.click('#blayer .pick[data-add="m.adx"]')
    p.click("#blayer [data-sa='1']")                                               # « Add »
    closed(p)
    c = store.draft(root, ID)["selection"]["criteria"][-1]
    assert (c["element"], c["role"]) == ("m.adx", "abstain")
    assert p.locator('[data-rsec="abstain"] .kcard').count() == 2
