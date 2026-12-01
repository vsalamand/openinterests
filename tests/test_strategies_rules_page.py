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

import os

import copy
import functools
import threading
from http.server import ThreadingHTTPServer

import pytest

from openinterests.app import builder_page
from openinterests.ideas.strategies import document as doc, editor as ed, momentum, store
from tests.test_strategies_builder_page import _serve, converted
from tests.test_strategies_configuration import crit, route_a
from tests.test_strategies_edit_page import _dashboard

#: THE BUILDER, AT `/watchlist/<id>/edit/`, ANSWERS 301 TO THE HOME (lot H1): every test of this file opens it
pytestmark = [pytest.mark.render,
              pytest.mark.skip(reason="retired with the Watchlist (lot H1, 81-trading-intelligence/RETRAIT-SURFACES.md): "
                                      "its surface is out of the interface, its code kept")]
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


@pytest.mark.parametrize("momentum_page", WIDTHS, indirect=True)
def test_one_page_in_the_trader_s_reasoning(momentum_page):
    p, _root = momentum_page
    tabs = p.locator("[data-sec]:visible").all_inner_texts()
    assert tabs == ["Context", "Setup", "Entry", "Plan"]
    assert p.locator("#bcrit [data-rsec]").evaluate_all("xs => xs.map(x => x.dataset.rsec)") == ["context", "setup", "entry", "plan"]
    #: THE MARKETS IN CONTEXT, THE RISK IN PLAN: no Universe nor Risk section of their own
    assert "All" in p.inner_text("#rsec-context #buni") and "Risk" in p.inner_text("#bexits")
    assert [t.split("\n")[0] for t in p.locator("#bexits .prow").all_inner_texts()] == ["Stop", "Target", "Exit rule", "Risk"]
    #: THE TIMEFRAME HEADS THE PAGE, the version's own unit pressed
    assert p.locator("#btfseg [aria-pressed=true]").inner_text() == "4H"
    #: a role by its section, never a tag; no Long · Short on a card; no tiles
    assert p.locator("#bcrit .kcard .dir.d-long, #bcrit .kcard .dir.d-short").count() == 0
    assert all(t.strip() not in ("Setup", "Context", "Abstains when", "Trigger") for t in p.locator("#bcrit .kcard .dir").all_inner_texts())
    assert p.locator("#bsummary").is_hidden()
    setup = p.locator('[data-rsec="setup"] .kcard')
    assert setup.count() == 1 and "A-B-C" in setup.inner_text().replace("–", "-").replace("‑", "-")
    assert p.locator('[data-rsec="context"] .rn').inner_text() == "8"
    #: THE PREVIEW SAYS WHICH VERSION IT READS
    assert p.locator("#bpvtag").text_content() in ("Saved", "Live")


@pytest.mark.parametrize("momentum_page", WIDTHS, indirect=True)
def test_the_schematic_draws_the_trade_s_logic_on_both_compositions(momentum_page):
    p, _root = momentum_page
    desk, phone = p.locator("#bschema svg.sch-d"), p.locator("#bschema svg.sch-m")
    assert desk.count() == 1 and phone.count() == 1
    shown = phone if p.viewport_size["width"] < 520 else desk
    assert shown.is_visible() and (desk if shown is phone else phone).is_hidden()
    words = shown.locator("text").evaluate_all("xs => xs.map(x => x.textContent)")
    #: NO PHASE CAPTIONS (Playbook v15 review); the marks the stop names on both compositions; the entry in its rule's words
    assert not any(w in ("Context", "Setup", "Entry", "Trigger") or w[:1].isdigit() for w in words)
    assert "B" in words and "C" in words and "At once" in words
    assert any(w.startswith("Stop") for w in words) and any(w.startswith("Target") for w in words)
    assert not any(x in " ".join(words) for x in ("ADX", "RSI", "EMA", "%"))
    #: THE TARGET AT ITS REAL DISTANCE: 2 R, twice the stop's from the entry — never closer than the stop
    ey = float(shown.locator("circle").get_attribute("cy"))
    sy, ty = (float(shown.locator(f'line[stroke="{c}"]').first.get_attribute("y1")) for c in ("#FB7185", "#4ADE80"))
    assert abs(abs(ty - ey) - 2 * abs(sy - ey)) <= 2
    #: LABELS READ ≥ 12 PX AS RENDERED
    assert min(shown.locator("text").evaluate_all("xs => xs.map(x => x.getBoundingClientRect().height)")) >= 12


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
    assert p.locator('[data-rsec="context"] .kcard.r-abstain').count() == 1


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
    assert p.locator('[data-rsec="context"] .kcard.r-abstain').count() == 2


@pytest.mark.parametrize("v2_page", [400], indirect=True)
def test_a_daily_setup_offers_the_divergence_on_its_own_timeframe(v2_page):
    """A DIVERGENCE NAMES ITS TIMEFRAME « Daily », NOT « 1D » (Vincent, 2026-10-31: « je ne vois pas ça dans les
    options »): the Setup · Daily sheet lists it, and added there it is stored on the Daily timeframe."""
    p, root = v2_page
    p.click("#badd-setup")
    ids = p.locator("#blayer .pick[data-add]").evaluate_all("xs => xs.map(x => x.dataset.add)")
    assert "divergence" in ids
    p.click('#blayer .pick[data-add="divergence"]')
    p.click("#blayer [data-sa='1']")                                               # « Add »
    closed(p)
    c = store.draft(root, ID)["selection"]["criteria"][-1]
    assert (c["element"], c["role"], c["params"]["timeframe"]) == ("divergence", "setup", "Daily")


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


@pytest.mark.parametrize("key_page", WIDTHS, indirect=True)
def test_the_level_the_entry_refers_to_and_the_order_on_it(key_page):
    p, _root = key_page
    level = p.inner_text("#blevel")
    assert "Key level" in level and "Just crossed, else nearest ahead" in level
    entry = p.inner_text("#bentry")
    #: THE CONFIRMATION IN ONE LINE, THE LEVEL NAMED ONCE (Playbook v15 review)
    assert "1H close above the level" in entry and "Limit on the level" in entry and "placed at the trigger close" in entry
    assert p.locator('#rsec-entry [data-ek="trigger"]').get_attribute("aria-pressed") == "true"
    assert p.locator('[data-rsec="setup"] .rsub', has_text="Level").count() == 0          # « Level » said once, on its row
    #: THE SCHEMATIC: the level, the trigger's close, the limit resting on the level — B and C named on both
    shown = p.locator("#bschema svg.sch-m" if p.viewport_size["width"] < 520 else "#bschema svg.sch-d")
    words = shown.locator("text").evaluate_all("xs => xs.map(x => x.textContent)")
    assert {"Key level", "Limit on the level", "B", "C"} <= set(words) and "Trigger" not in words
    assert shown.locator(".sch-order").count() == 1                                       # the limit, resting
    inv = p.inner_text("#binv")
    assert "from its placing · unfilled part then cancelled" in inv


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


@pytest.mark.parametrize("momentum_page", WIDTHS, indirect=True)
def test_a_version_before_says_what_its_conversion_changes_before_its_first_edit_and_at_save(momentum_page):
    p, root = momentum_page
    p.click('#bentry [data-rr="ent-order"]')
    p.click('#blayer [data-seg="eorder"] [data-v="limit"]')
    p.click('#blayer [data-seg="eprice"] [data-v="at_b"]')
    p.click("#blayer [data-sa='1']")                                               # « Done »
    p.wait_for_selector("#bconverts")
    said = p.locator("#bconverts .pv").all_inner_texts()
    assert p.inner_text(".sheeth h3") == "Converts to the new rules"
    assert "Invalidated by a 4H close under C" in said and any(x.startswith("Its events judged") for x in said)
    #: THE CONTRACT'S ENDS GAINED AT THIS CONVERSION (Builder cadrage 42, § 4; R1), said with the rest
    assert "An order not filled ends on its Setup's or Confirmation's failure, or the Target or the stop first" in said
    if os.environ.get("SHOTS"):
        p.screenshot(path=os.path.join(os.environ["SHOTS"], f"b7-converts-r1-{p.viewport_size['width']}.png"))
    assert store.draft(root, momentum.ID) is None                                  # said before anything is written
    p.click("#blayer [data-sa='1']")                                               # « Convert »
    closed(p)
    comp = store.draft(root, momentum.ID)["result"]["composition"]
    assert comp["configuration"]["timeframe"] == "4h" and comp["entry"]["order"] == {"kind": "limit", "price": "at_b"}
    #: SAVE ADOPTS IT: said again, before the version is written
    p.click("#bsave")
    p.wait_for_selector("#bconverts")
    assert "Invalidated by a 4H close under C" in p.locator("#bconverts .pv").all_inner_texts()
    assert [v["version"] for v in store.versions(root, momentum.ID)][-1] == 6
    p.click("#blayer [data-sa='1']")                                               # « Save »
    p.wait_for_function("document.getElementById('bsave').textContent === 'Saved'")
    assert [v["version"] for v in store.versions(root, momentum.ID)][-1] == 7


@pytest.mark.parametrize("key_page", WIDTHS, indirect=True)
def test_each_row_opens_the_settings_that_decide_it(key_page):
    """Consolidated review of v15: Order → its type, its price rule, how long it rests; Confirmation → its unit, its
    trigger, its wait; Level → the level."""
    p, root = key_page

    def opened(row):
        p.click(row)
        p.wait_for_selector(".sheet")
        segs = p.locator("#blayer [data-seg], #blayer [data-num]").evaluate_all("xs => xs.map(x => x.dataset.seg || x.dataset.num)")
        return p.inner_text(".sheeth h3"), segs

    #: THE VERSION BEFORE (its first view): the level, then the order, its price rule and how long it rests
    title, segs = opened("#blevel [data-rl]")
    assert (title, segs) == ("Level", ["etrig"])
    assert p.locator('#blayer [data-seg="etrig"] [aria-pressed=true]').inner_text() == "Key level · automatic"
    p.click("#blayer [data-sa='0']")
    assert store.draft(root, KEY) is None
    assert opened('#bentry [data-rr="ent-order"]') == ("Order", ["eorder", "eprice", "evalid"])
    p.click("#blayer [data-sa='1']")
    closed(p)
    #: CONVERTED BY THAT EDIT (Builder cadrage 42, § 2, § 3): in the contract's form, no rest and no wait counted
    assert store.draft(root, KEY)["result"]["composition"]["ends"] == "contract"
    assert opened('#bentry [data-rr="ent-order"]') == ("Order", ["eorder", "eprice"])
    p.click("#blayer [data-sa='0']")
    #: THE CONFIRMATION READ IN THAT FORM (Builder lot B11, 083bca78 via #1133 — cadrage 42, § 1, its rules ratified by
    #: Vincent 2026-11-01): no row of its own — its unit is its section's Timeframe, set once for all its rules; its
    #: rules are cards; one added is picked from its group, then its settings alone: no unit, no wait, no order
    p.wait_for_function("(() => { const h = document.querySelector('#rsec-entry .rsech h3');"
                        " return !!h && h.innerText.indexOf('Confirmation') === 0; })()")
    assert p.locator('#bentry [data-rr="ent-conf"]').count() == 0
    assert p.inner_text("#bctfseg [aria-pressed=true]") == "1H" and p.locator("#rsec-entry .kcard").count() == 1
    title, segs = opened("#badd-entry")
    assert (title, segs) == ("Add to Confirmation · 1H", [])
    p.locator('#blayer .pick[data-pick="ema"][data-dir="above"]').click()
    p.wait_for_selector('#blayer [data-seg="en"]')
    segs = p.locator("#blayer [data-seg], #blayer [data-num]").evaluate_all("xs => xs.map(x => x.dataset.seg || x.dataset.num)")
    assert segs == ["en"] and p.inner_text(".sheeth h3") == "Add to Confirmation · 1H"
    p.click("#blayer [data-sa='0']")
    #: THE LEVEL IN THAT FORM IS THE CONFIRMATION'S CARD, the Setup's Level row the Setup's alone (lot B11): the key
    #: level's card opens the level — named, said, no setting since the engine chooses it —, never a period level's
    #: form whose Done rewrote it silently as « close above the Weekly previous high »
    before = store.draft(root, KEY)["selection"]["criteria"]
    assert p.locator("#blevel").count() == 0
    assert p.locator("#rsec-entry .kcard .knm").all_inner_texts() == ["Key level"]
    title, segs = opened("#rsec-entry .kcard[data-li]")
    assert (title, segs) == ("Key level", []) and p.locator("#blayer [data-sa]").all_inner_texts() == ["Remove"]
    assert "just crossed, else nearest ahead" in p.inner_text("#blayer .sheetb")
    p.click("#bsx")
    closed(p)
    assert store.draft(root, KEY)["selection"]["criteria"] == before


@pytest.mark.parametrize("v2_page", WIDTHS, indirect=True)
def test_the_schematic_says_a_limit_at_confirm_in_its_rule_s_words(v2_page):
    p, root = v2_page
    shown = "#bschema svg.sch-m" if p.viewport_size["width"] < 520 else "#bschema svg.sch-d"

    def words():
        return p.locator(shown + " text").evaluate_all("xs => xs.map(x => x.textContent)")

    assert "At once" in words()
    p.click('#bentry [data-rr="ent-order"]')
    p.click('#blayer [data-seg="eorder"] [data-v="limit"]')
    p.click('#blayer [data-seg="eprice"] [data-v="under_close"]')
    p.click("#blayer [data-sa='1']")
    closed(p)
    #: on a phone its words may take two lines in the gutter
    p.wait_for_function(f"Array.from(document.querySelectorAll('{shown} text')).map(x => x.textContent).join(' ').indexOf('Limit 1% under the close') >= 0")
    assert "At once" not in words() and p.locator(shown + " .sch-order").count() == 1


# -- the consolidated pass (2026-10-27): controls clear of the bars, one « Saved », the phone's annotations, the
# -- preview's rows in a trader's words

@pytest.mark.parametrize("key_page", [400], indirect=True)
def test_every_control_scrolls_clear_of_the_phone_s_preview_bar(key_page):
    p, _root = key_page
    assert p.locator("#bsheet").is_visible()
    hidden = p.evaluate("""() => Array.from(document.querySelectorAll('#bcrit button, #bcrit [data-rr], #bcrit [data-rm], #bcrit [data-rl]'))
      .filter(b => b.offsetParent !== null).filter(b => {
        b.scrollIntoView({block: 'nearest'});
        const r = b.getBoundingClientRect(), at = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
        return !(at && (at === b || b.contains(at)));
      }).map(b => b.id || b.textContent.trim().slice(0, 30))""")
    assert hidden == []
    #: SCROLLED, THE HEADER'S CONTROLS STAY WHOLE UNDER THE SITE'S BAR
    p.evaluate("window.scrollTo(0, document.body.scrollHeight)")
    covered = p.evaluate("""() => ['bact', 'bsave'].filter(id => { const b = document.getElementById(id), r = b.getBoundingClientRect();
      return [r.top + 2, r.bottom - 2].some(y => { const at = document.elementFromPoint(r.left + r.width / 2, y); return !(at && (at === b || b.contains(at))); }); })""")
    assert covered == []


@pytest.mark.parametrize("v2_page", WIDTHS, indirect=True)
def test_saved_is_said_once(v2_page):
    p, _root = v2_page
    assert p.inner_text("#bsave") == "Saved" and p.locator("#bstates .dir").count() == 0


@pytest.mark.parametrize("key_page", WIDTHS, indirect=True)
def test_the_schematic_s_annotations_are_legible_and_apart_from_the_path(key_page):
    p, _root = key_page
    phone = p.viewport_size["width"] < 520
    shown = p.locator("#bschema svg.sch-m" if phone else "#bschema svg.sch-d")
    words = " | ".join(shown.locator("text").evaluate_all("xs => xs.map(x => x.textContent)"))
    #: THE TRIGGER'S CLOSE AND THE STOP'S RULE ON BOTH COMPOSITIONS
    assert "1H close above" in words and "under C" in words and "Limit on the level" in words
    #: ≥ 13 PX AS RENDERED; NO NAME OF A LINE OVER THE PATH; ~3 : 1 ON A DESKTOP
    px = shown.evaluate("s => Math.min(...Array.from(s.querySelectorAll('text')).map(t => t.getBoundingClientRect().height))")
    assert px >= 15                                                                # a 13 px font's box
    over = shown.evaluate("""s => { const path = Array.from(s.querySelectorAll('polyline')).map(x => x.getBoundingClientRect());
      return Array.from(s.querySelectorAll('text')).filter(t => /Key level|Stop|Target/.test(t.textContent)).filter(t => {
        const r = t.getBoundingClientRect(); return path.some(q => r.left < q.right && r.right > q.left && r.top < q.bottom && r.bottom > q.top); })
        .map(t => t.textContent); }""")
    assert over == []
    if not phone:
        box = shown.bounding_box()
        assert 2.6 <= box["width"] / box["height"] <= 3.4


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
def test_a_limit_at_confirm_rests_from_confirm_s_close(v2_page):
    p, _root = v2_page
    p.click('#bentry [data-rr="ent-order"]')
    p.click('#blayer [data-seg="eorder"] [data-v="limit"]')
    p.click('#blayer [data-seg="eprice"] [data-v="under_close"]')
    p.click("#blayer [data-sa='1']")
    closed(p)
    p.wait_for_function("document.querySelectorAll('#bschema .sch-order').length === 2")       # both compositions
    shown, g = _schema(p)
    assert g["candles"] == 1 and g["fill"]["dash"] and abs(g["entry"][1] - g["order"]["y"]) <= 1
    #: the order under Confirm's close, the fill coming down to it
    assert g["order"]["y"] > g["closeTop"]
    assert "Confirm" in shown.locator("text").all_text_contents()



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
