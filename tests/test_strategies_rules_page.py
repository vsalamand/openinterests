"""THE PLAYBOOK PAGE (Vincent, 2026-10-27; the mock-ups v15 and their independent reviews; SMB Capital's framework as
reference, our words kept): a strategy on one page in the trader's reasoning — its schematic, then Context (the
markets, what must be true, never when), Setup (the Timeframe, the movement, the level), Entry (the confirmation, the
order), Plan (what ends it before the entry, the exits, the risk) — a role by its section and its colour, never a tag.

- the schematic draws the trade's logic, never a chart: one price path, one level, the trigger, the entry as its rule
  places it (« At once », « Limit at B », « Limit 1 % under the close », « Limit on the level »), the stop and the
  Target at their real proportions (a Target in R is R times the stop's distance); no phase captions; the marks the
  labels name (B, C) on the phone too;
- a version before (Momentum's v6) opened then cancelled is written nothing; its first edit says what its conversion
  changes in its behaviour before anything is written, and Save says it again;
- a row opens its own settings: Order → its type, price rule and rest; Confirmation → its unit, trigger and wait;
  Level → the level;

- the Timeframe heads the page; pressed, a dry run of the editor's own `configure` says what moves with it, old → new,
  before Change writes anything;
- « Invalidated if » says « None » for a version that has none (a version before the timeframe mandate reads without
  invalidation) and « Added » once an upgrade adds one; each delay names its origin;
- the Entry reads « At Confirm » or « After a trigger »; a candle's shape entered at Confirm shows in Entry, judged as
  before;
- « + Add » in a section lists what fits it — an event in the Setup on its unit, a condition elsewhere — grouped by
  Location · Mechanism · Shape · Behavior, each with what it is for; added, it takes the section's role.
At 400 and 1 280 px, no page error."""
from __future__ import annotations


import copy
import functools
import threading
from http.server import ThreadingHTTPServer

import pytest

from openinterests.app import builder_page
from openinterests.ideas.strategies import document as doc, editor as ed, momentum, store
from tests.test_strategies_builder_v4 import _serve, converted
from tests.test_strategies_configuration import crit, route_a
from tests.test_strategies_edit_page import _dashboard

#: THE BUILDER, AT `/watchlist/<id>/edit/`, ANSWERS 301 TO THE HOME (lot H1): every test of this file opens it
pytestmark = [pytest.mark.render, pytest.mark.retired]
WIDTHS = [400, 1280]
ID, NOW = "consolidation", "2026-10-17T12:00:00.000Z"


def _browser(url, width):
    playwright = pytest.importorskip("playwright.sync_api")
    pw = playwright.sync_playwright().start()
    try:
        b = pw.chromium.launch()
        p = b.new_page(viewport={"width": width, "height": 900})
        errors = []
        p.on("pageerror", lambda e: errors.append(str(e)))
        p.goto(url)
        p.wait_for_selector("#bcrit .kcard")
    except BaseException:
        pw.stop()       # never a loop left to the worker's next tests (CI of #1625: 147 tests after one timeout)
        raise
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
    page = site / "watchlist" / ID / "edit" / "index.html"
    page.parent.mkdir(parents=True)
    page.write_text(builder_page.builder_page(ID, "Breakout after consolidation"))
    from openinterests.app import ui
    for name, text in ui.assets().items():
        (site / name).write_text(text)
    editor = ThreadingHTTPServer(("127.0.0.1", 0), ed.handler(ed.Editor(root)))
    dash = _dashboard()
    dash.Handler.strategies_port, dash.Handler.api_port = editor.server_address[1], 9
    front = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(dash.Handler, directory=str(site)))
    for s in (editor, front):
        threading.Thread(target=s.serve_forever, daemon=True).start()
    pw, b, p, errors = _browser(f"http://127.0.0.1:{front.server_address[1]}/watchlist/{ID}/edit/", request.param)
    yield p, root
    assert errors == []
    b.close()
    pw.stop()
    for s in (editor, front):
        s.shutdown()


def closed(p):
    converted(p)


KEY = "keylevel"


@pytest.fixture
def key_page(tmp_path, request):
    """A Long A–B–C on 4H entered after a 1H close above the key level the engine chooses, a limit on it."""
    from tests.test_key_level import key_doc
    root, site = tmp_path / "root", tmp_path / "site"
    store.create(root, ident=KEY, name="Key level breakout", rules=doc.rules(copy.deepcopy(key_doc())), now=NOW)
    store.save(root, KEY, now=NOW)
    page = site / "watchlist" / KEY / "edit" / "index.html"
    page.parent.mkdir(parents=True)
    page.write_text(builder_page.builder_page(KEY, "Key level breakout"))
    from openinterests.app import ui
    for name, text in ui.assets().items():
        (site / name).write_text(text)
    editor = ThreadingHTTPServer(("127.0.0.1", 0), ed.handler(ed.Editor(root)))
    dash = _dashboard()
    dash.Handler.strategies_port, dash.Handler.api_port = editor.server_address[1], 9
    front = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(dash.Handler, directory=str(site)))
    for s in (editor, front):
        threading.Thread(target=s.serve_forever, daemon=True).start()
    pw, b, p, errors = _browser(f"http://127.0.0.1:{front.server_address[1]}/watchlist/{KEY}/edit/", request.param)
    yield p, root
    assert errors == []
    b.close()
    pw.stop()
    for s in (editor, front):
        s.shutdown()


def _files(root):
    import hashlib
    return {str(x.relative_to(root)): hashlib.sha256(x.read_bytes()).hexdigest() for x in sorted(root.rglob("*")) if x.is_file()}


@pytest.mark.parametrize("momentum_page", WIDTHS, indirect=True)
def test_a_version_before_opened_then_cancelled_is_written_nothing(momentum_page):
    """Independent review of #1101: opening Entry or Setup of a version before POSTed its conversion at once."""
    p, root = momentum_page
    before, posts = _files(root), []
    p.on("request", lambda r: posts.append(r.url) if r.method == "POST" else None)
    for row in ('#bentry [data-rr="ent-order"]', '#binv [data-rr="cfg"]', '#rsec-entry [data-ek="trigger"]',
                '#rsec-entry [data-ek="confirmation"]'):
        p.click(row)
        p.wait_for_selector(".sheet")
        p.click("#blayer [data-sa='0']")                                           # « Cancel »
        p.wait_for_function("document.getElementById('blayer').innerHTML === ''")
    p.wait_for_timeout(300)
    assert posts == [] and _files(root) == before and store.draft(root, momentum.ID) is None


# -- the consolidated pass (2026-10-27): controls clear of the bars, one « Saved », the phone's annotations, the
# -- preview's rows in a trader's words

@pytest.mark.parametrize("key_page", WIDTHS, indirect=True)
def test_the_preview_says_the_trigger_in_a_trader_s_words(key_page):
    p, root = key_page
    conf = {"kind": "structure", "timeframe": "4h", "confirmed_ms": 1793016000000}

    def market(coin, verdict, close, reasons=()):
        return {"coin": coin, "selected": True, "verdicts": [], "armed": {
            "state": "waiting", "entry": [dict(verdict, at_ms=1793127600000, element="level.condition")], "entry_close": close,
            "candles_left": 3, "reasons": list(reasons), "configuration": conf}}

    store.record_preview(root, KEY, {"at_ms": 0, "on": "v1", "fingerprint": doc.fingerprint(store.load(root, KEY, 1)), "coins": ["LINK", "DOGE"],
                                     "result": {"instruments": [
                                         market("LINK", {"state": "fail", "value": None,
                                                         "reason": "no key level crossed · next Daily · Previous High 11.626"}, "11.472"),
                                         market("DOGE", {"state": "pass", "reason": None, "value": "Daily · Previous High 0.078193"}, "0.078266",
                                                ["universe: 24 h volume ≤ $5 M"])]}})
    p.reload()
    p.wait_for_selector(".kcard")
    if p.viewport_size["width"] < 800:
        p.click("#bsheet")
    p.wait_for_selector('#bpv .bres[data-coin="LINK"]')
    link, doge = (p.inner_text(f'#bpv .bres[data-coin="{c}"]') for c in ("LINK", "DOGE"))
    assert "Waits for a 1H close above 11.626 (Daily previous high) · last 11.472" in link and "expires in 12 h" in link
    assert "1H closed 0.078266 above 0.078193 (Daily previous high) · 24h volume ≤ $5M" in doge
    #: WHAT HOLDS IT BACK DECIDES ITS WORD: its trigger closed, the volume refuses it — « Not selected », never « Waiting »
    states = {c: p.inner_text(f'#bpv .bres[data-coin="{c}"] .brh span') for c in ("LINK", "DOGE")}
    assert states == {"LINK": "Waiting", "DOGE": "Not selected"}
    #: THE FIELD HEADS THE ROWS: the markets of the preview shown
    assert p.input_value("#bcoins") == "LINK, DOGE"
    said = link + doge
    assert not any(x in said for x in ("pass", "just crossed", "nearest ahead", "no key level crossed", "no entry yet", "candles left"))


# -- the schematic redrawn (independent review of 53707b60): one deciding close, the limit as an order, its fill
# -- hypothetical, the entry where it meets the order — or at the close, at once

def _schema(p):
    shown = p.locator("#bschema svg.sch-m" if p.viewport_size["width"] < 520 else "#bschema svg.sch-d")
    return shown, shown.evaluate("""s => {
      const y = (q, a) => { const e = s.querySelector(q); return e ? parseFloat(e.getAttribute(a)) : null; };
      const fill = s.querySelector('.sch-fill'), order = s.querySelector('.sch-order line'), level = s.querySelector('.sch-level');
      const pts = fill ? fill.getAttribute('points').trim().split(' ').map(x => x.split(',').map(Number)) : null;
      const rect = s.querySelector('.sch-close rect');
      return {candles: s.querySelectorAll('rect').length, closes: s.querySelectorAll('.sch-close').length,
              order: order ? {y: parseFloat(order.getAttribute('y1')), dash: order.getAttribute('stroke-dasharray'), w: order.getAttribute('stroke-width')} : null,
              level: level ? {dash: level.getAttribute('stroke-dasharray'), w: level.getAttribute('stroke-width')} : null,
              fill: fill ? {dash: fill.getAttribute('stroke-dasharray'), opacity: fill.getAttribute('stroke-opacity'), end: pts[pts.length - 1]} : null,
              entry: [y('.sch-entry', 'cx'), y('.sch-entry', 'cy')], stop: y('.sch-stop', 'y1'), target: y('.sch-target', 'y1'),
              closeTop: rect ? parseFloat(rect.getAttribute('y')) : null}; }""")


@pytest.mark.parametrize("key_page", WIDTHS, indirect=True)
def test_after_a_trigger_one_close_then_the_limit_as_an_order_then_its_possible_fill(key_page):
    p, _root = key_page
    _shown, g = _schema(p)
    #: EXACTLY ONE CANDLE: the trigger's close
    assert g["candles"] == 1 and g["closes"] == 1
    #: THE ORDER, NOT THE LEVEL: a solid, thicker bar of its own; the level a thin dotted line
    assert g["order"]["dash"] is None and float(g["order"]["w"]) >= 3 and g["level"]["dash"] and float(g["level"]["w"]) < 2
    #: THE FILL, HYPOTHETICAL: dashed and lighter, ending on the order; the entry exactly there
    assert g["fill"]["dash"] and float(g["fill"]["opacity"]) < 1 and abs(g["fill"]["end"][1] - g["order"]["y"]) <= 1
    assert g["entry"] == g["fill"]["end"] and abs(g["entry"][1] - g["order"]["y"]) <= 1
    #: THE TARGET AT 2 R FROM THE ENTRY
    ey = g["entry"][1]
    assert abs(abs(g["target"] - ey) - 2 * abs(g["stop"] - ey)) <= 2


@pytest.mark.parametrize("momentum_page", WIDTHS, indirect=True)
def test_at_once_the_entry_is_the_close(momentum_page):
    p, _root = momentum_page
    _shown, g = _schema(p)
    assert g["candles"] == 1 and g["closes"] == 1 and g["order"] is None and g["fill"] is None
    assert abs(g["entry"][1] - g["closeTop"]) <= 1                                    # a Long's close: its body's top
    ey = g["entry"][1]
    assert abs(abs(g["target"] - ey) - 2 * abs(g["stop"] - ey)) <= 2


@pytest.mark.parametrize("v2_page", WIDTHS, indirect=True)
def test_a_limit_plan_s_preview_row_says_its_limit_and_the_block_its_refusal(v2_page):
    """Captures of #1102: the market's line read « RR 3.5 at the limit undefined »; the block lost its status line."""
    p, root = v2_page
    rows = [["Direction", "Long", ""], ["Reference price", "11.1", ""], ["Limit", "10.989", "1 % under the close"],
            ["Stop", "8.9999", ""], ["Target", "15.633", "2 R"], ["Risk-reward", "2.3 R", "at the limit"],
            ["Size", "2.51", "AVAX · at the limit"], ["Loss at the stop", "$4.99", ""],
            ["Execution", "Not executable today", "stop 18.1 % from the limit — the trader's limit is 10 %"]]
    from openinterests.ideas.strategies import preview as pv
    store.record_preview(root, ID, {"at_ms": 0, "on": "v1", "fingerprint": doc.fingerprint(store.load(root, ID, 1)), "coins": ["AVAX"],
                                    "result": {"instruments": [{"coin": "AVAX", "selected": True, "verdicts": [], "plan_rows": rows,
                                               "trade": pv.trade_block(rows, "AVAX"),
                                               "armed": {"state": "entry", "reasons": [], "configuration": {
                                                   "kind": "signal", "timeframe": "Daily", "confirmed_ms": 0}}}]}})
    p.reload()
    p.wait_for_selector(".kcard")
    if p.viewport_size["width"] < 800:
        p.click("#bsheet")
    line = p.inner_text('#bpv .bres[data-coin="AVAX"]')
    assert "undefined" not in line and "limit 10.989" in line and "RR 2.3 at the limit 10.989" in line
