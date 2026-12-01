"""THE BUILDER, VERSION 4 — the mockup Vincent validated on 2026-10-09 (« C'est bien … sinon je
valide »), built: criteria as cards with an On/Paused switch, « + Add criterion » opening a
searchable catalogue with a way back, every setting in a sheet confirmed by its button, the
plan as a card of six rows, one preview Run with its time and « Outdated », and no sentence of
explanation anywhere in the interface (Vincent, 2026-10-09). Reasons are never lost: every
reason a plan is not executable, every market's first blocking criterion, in short labels.
At 400 and 1 280 px."""
from __future__ import annotations

import json

import pytest

from openinterests.market import chart as mchart
from openinterests.ideas.strategies import editor as ed
from openinterests.ideas.strategies import momentum, store
from tests.test_strategies_builder_page import _serve, converted
from tests.profile_scene import allocated_at as _allocated_at

pytestmark = pytest.mark.render
WIDTHS = [400, 1280]


def draft(root):
    return store.draft(root, momentum.ID) or store.load(root, momentum.ID, 6)


def closed(p):
    converted(p)


#: THE PLAYBOOK PAGE (2026-10-27): one page, its anchors Context · Setup · Entry · Plan — the old sections' places
ANCHOR = {"universe": "context", "rules": "context", "risk": "plan", "trade": "plan"}


def sec(p, name):
    p.locator(f"[data-sec={ANCHOR.get(name, name)}]:visible").first.click()


@pytest.fixture
def page(tmp_path, request):
    playwright = pytest.importorskip("playwright.sync_api")
    from tests.test_strategies_preview import NOW, contexts, oi_at, read
    from tests.test_strategies_process import PROCESS
    root, servers, url = _serve(tmp_path)
    (tmp_path / "site" / mchart.LIBRARY_FILE).write_text(mchart.library())
    _allocated_at(root, "500", "2026-10-02T10:00:00.000Z")
    servers[0].RequestHandlerClass = ed.handler(ed.Editor(root), preview=PROCESS.previewer(
        root, clock=lambda: NOW / 1000, read=read, contexts=contexts, oi_at=oi_at, acct=lambda: None))
    pw = playwright.sync_playwright().start()
    try:
        b = pw.chromium.launch()
        p = b.new_page(viewport={"width": request.param, "height": 900})
        errors = []
        p.on("pageerror", lambda e: errors.append(str(e)))
        p.add_init_script("try { localStorage.setItem('oi-preview-coins', 'DOGE, AVAX') } catch (e) {}")
        p.goto(url)
        p.wait_for_selector(".kcard")
    except BaseException:
        pw.stop()       # never a loop left to the worker's next tests (CI of #1625: 147 tests after one timeout)
        raise
    yield p, root, request.param
    assert errors == []
    b.close()
    pw.stop()
    for s in servers:
        s.shutdown()


def trade_rows(p) -> dict:
    """The preview plan's trade block, label → value, in its order."""
    return dict(zip(p.locator("#btrade .tb .hr > span").all_inner_texts(), p.locator("#btrade .tb .hr > b").all_inner_texts()))


def price(text: str) -> float:
    return float(text.split("$")[1].split(" ")[0].replace(",", ""))


def run_preview(p, width):
    if width < 800:
        p.click("#bsheet")
    p.click("#brun")
    p.wait_for_selector("#bpvstate", timeout=20000)
    if width < 800:
        p.click("#bpvclose")


@pytest.mark.parametrize("page", WIDTHS, indirect=True)
@pytest.mark.retired
def test_criteria_are_cards_with_an_on_paused_switch(page):
    p, root, _w = page
    cards = p.locator("#bcrit .kcard")
    #: ONE RULES PAGE (Vincent, 2026-10-27): the Setup's card first, then Context's
    assert cards.count() == 9 and p.inner_text('#bcrit [data-rsec="context"] .kcard >> nth=0').startswith("Trend")
    rsi = p.locator("#bcrit .kcard", has_text="RSI 14")
    assert rsi.locator(".kstate").inner_text() == "On" and rsi.locator(".sw").get_attribute("aria-checked") == "true"
    rsi.locator(".sw").click()
    converted(p)
    p.wait_for_function("document.querySelector('#bcrit .kcard.off') !== null")
    assert p.locator("#bcrit .kcard.off .kstate").inner_text() == "Paused"
    assert [c.get("enabled", True) for c in draft(root)["selection"]["criteria"] if c["element"] in ("daily.rsi", "m.rsi")] == [False]
    p.locator("#bcrit .kcard.off .sw").click()
    p.wait_for_function("document.querySelector('#bcrit .kcard.off') === null")


@pytest.mark.parametrize("page", WIDTHS, indirect=True)
@pytest.mark.retired
def test_add_a_divergence_from_the_catalogue_with_a_way_back(page):
    p, root, _w = page
    p.click("#badd-setup")
    p.fill("#bq", "diverg")
    assert p.locator("#blayer .pick:visible").count() == 1
    p.click("#blayer .pick[data-add=divergence]")
    assert "pivot" not in p.inner_text("#blayer").lower()                       # a technical setting, never shown
    p.click("#bsback")
    assert p.input_value("#bq") == "diverg"                                    # back to the catalogue, the search kept
    p.click("#blayer .pick[data-add=divergence]")
    #: ON THE CONFIGURATION'S UNIT (timeframe mandate §1): Momentum's draft is a 4H structure — a Setup rule is 4H,
    #: nothing to choose
    assert p.locator('#blayer [data-seg="w"]').count() == 0
    for seg, v in (("cmp", "bullish"), ("p:indicator", "both")):
        p.click(f'#blayer [data-seg="{seg}"] [data-v="{v}"]')
    p.click("#blayer [data-sa='1']")                                            # « Add »
    closed(p)
    c = draft(root)["selection"]["criteria"][-1]
    #: R3 (Builder cadrage 42): a divergence added now pairs its pivots however far apart — `bound: none`, hidden
    assert (c["element"], c["comparison"], c["params"], c["role"]) == (
        "divergence", "bullish", {"indicator": "both", "pivot": "2", "timeframe": "4h", "bound": "none",
                                    "cvd": "spot"}, "setup")
    assert "bound" not in p.inner_text("#bcrit").lower()
    #: A SETUP RULE IN THE SETUP, its role its section — never a tag (Vincent, 2026-10-27)
    card = p.locator('#bcrit [data-rsec="setup"] .kcard', has_text="Divergence")
    assert card.count() == 1 and card.locator(".dir").count() == 0


@pytest.mark.parametrize("page", WIDTHS, indirect=True)
@pytest.mark.retired
def test_what_is_not_available_is_listed_and_named_pending_or_without_data(page):
    p, _root, _w = page
    p.click("#badd-context")
    assert p.locator("#blayer .pick", has_text="Swing failure").count() == 0      # a strategy, not a criterion
    for name, tag in (("Liquidations", "No data"),):
        pick = p.locator("#blayer .pick.na", has_text=name)
        assert pick.is_disabled() and pick.locator(".dir").inner_text().lower() == tag.lower()
    #: the Short A′–B′–C′ is defined since 2026-10-12 (Vincent): no longer pending
    assert p.locator("#blayer .pick.na", has_text="Pullback A-B-C · Short").count() == 0


@pytest.mark.parametrize("page", WIDTHS, indirect=True)
@pytest.mark.retired
def test_the_short_pullback_is_a_short_criterion_and_composes_short_above_c(page):
    """Vincent, 2026-10-12: « Pullback in a downtrend (A′–B′–C′) », tagged Short beside the long, its card
    « 4H · B′→C′ ≥ 1 × ATR 14 », and a plan « Short · Above C′ · Key level » on its structure."""
    p, root, _w = page
    p.click("#badd-setup")
    picks = p.locator("#blayer .pick:not(.na)")
    names = picks.locator(".knm").all_inner_texts()
    i = names.index("Pullback in a downtrend (A′–B′–C′)")
    assert names[i - 1] == "Pullback in an uptrend (A–B–C)"
    assert [picks.nth(j).locator(".dir").inner_text().lower() for j in (i - 1, i)] == ["long", "short"]   # SHORT, by its CSS
    p.click("#blayer .pick[data-add='m.structure_abc_short']")
    p.click("#blayer [data-sa='1']")                                            # « Add »
    closed(p)
    assert draft(root)["selection"]["criteria"][-1] == {"element": "m.structure_abc_short", "comparison": "confirmed",
                                                         "values": [], "params": {"window": "4h"}, "role": "setup"}
    #: ITS NAME AS THE PLAN SAYS IT (checkpoint A): « Pullback A′-B′-C′ », a Setup rule on 4H
    card = p.locator('#bcrit [data-rsec="setup"] .kcard', has_text="Pullback A′-B′-C′")
    assert card.count() == 1 and card.locator(".d-short").count() == 0
    #: THE DIRECTION, A SEGMENT UNDER THE SCHEMATIC (Playbook v15)
    p.click('#bdirseg [data-rdir="short"]')
    p.wait_for_function("document.querySelector('#bdirseg [data-rdir=short]').getAttribute('aria-pressed') === 'true'")
    comp = draft(root)["result"]["composition"]
    assert (comp["direction"], comp["configuration"], comp["stop"], comp["target"]) == (
        "short", {"kind": "structure", "timeframe": "4h", "invalidation": [{"close": "above", "of": "definition"}]},
        {"kind": "c"}, {"kind": "key_level"})
    p.wait_for_function("document.querySelector('#bexits [data-rm=stop] .pv').textContent === 'Above C′'")
    assert "4H close above C′" in p.inner_text('#binv [data-rr="cfg"]')


@pytest.mark.parametrize("page", WIDTHS, indirect=True)
@pytest.mark.retired
def test_funding_offers_rates_with_their_yearly_value_and_a_custom_one(page):
    p, root, _w = page
    p.locator("#bcrit .kcard", has_text="Funding").click()
    assert "87.6%/yr" in p.inner_text('#blayer [data-seg="pre"]')
    p.click('#blayer [data-seg="pre"] [data-v="custom"]')
    p.fill("#blayer [data-val='0']", "0.02")
    assert p.inner_text("#blayer [data-yr]") == "175.2%/yr"
    p.click("#blayer [data-sa='1']")                                            # « Done »
    closed(p)
    f = [c for c in draft(root)["selection"]["criteria"] if c["element"] in ("ctx.funding", "m.funding")][0]
    assert (f["comparison"], f["values"]) == ("below", ["0.0002"])
    assert "175.2%/yr" in p.locator("#bcrit .kcard", has_text="Funding").inner_text()


@pytest.mark.parametrize("page", WIDTHS, indirect=True)
@pytest.mark.retired
def test_a_refused_value_says_what_to_fix_and_the_sheet_stays_open(page):
    p, root, _w = page
    p.locator("#bcrit .kcard", has_text="RSI 14").click()
    p.click('#blayer [data-seg="pre"] [data-v="custom"]')
    p.fill("#blayer [data-val='0']", "fifty")
    p.click("#blayer [data-sa='1']")
    p.wait_for_function("document.getElementById('bstatus').textContent.indexOf('Not saved') === 0")
    assert p.inner_text("#bstatus") == "Not saved: RSI 14: enter a number" and p.locator("#blayer .sheet").count() == 1
    assert store.draft(root, momentum.ID) is None


@pytest.mark.parametrize("page", WIDTHS, indirect=True)
@pytest.mark.retired
def test_a_decisive_candle_shows_its_example(page):
    p, _root, _w = page
    p.click("#badd-setup")
    p.click("#blayer .pick[data-add='m.body']")
    assert p.locator("#blayer .ex figure").all_inner_texts() == ["Body 91%", "Body 14%"]


@pytest.mark.parametrize("page", WIDTHS, indirect=True)
@pytest.mark.retired
def test_no_sentence_of_explanation_in_any_section(page):
    """Vincent, 2026-10-09: « JE NE VEUX PLUS VOIR CES PHRASES d'EXPLICATIONS DANS L'INTERFACE »."""
    p, _root, _w = page
    gone = ("Every criterion must pass", "exploration default", "not an approved rule", "The plan on the chart",
            "Runs the", "Nothing is saved", "pivot confirmed after", "Change the plan", "How it is computed",
            "Type any value", "Name the level", "The markets the strategy reads", "Six modules", "In service today")
    for s in ("universe", "rules", "risk", "trade"):
        sec(p, s)
        text = p.inner_text("body")
        assert not [g for g in gone if g in text], (s, [g for g in gone if g in text])
        assert p.locator(".bsub:visible, details.bchange").count() == 0, s


@pytest.mark.parametrize("page", WIDTHS, indirect=True)
@pytest.mark.retired
def test_the_plan_card_its_figures_its_chart_and_every_reason(page):
    p, root, w = page
    sec(p, "trade")
    assert p.inner_text("#btrade .bempty") == "No preview"
    #: THE EXITS AND THE RISK, ROWS OF PLAN (Playbook v15); the entry its own section
    assert p.locator("#bexits .prow .pk").all_inner_texts() == ["Stop", "Target", "Exit rule", "Risk"]
    assert "At once" in p.inner_text("#bentry")
    run_preview(p, w)
    p.wait_for_function("window.__oiTrade && document.querySelector('#bchart canvas') !== null")
    drawn = p.evaluate("[window.__oiTrade.entry, window.__oiTrade.stop, window.__oiTrade.target]")
    rows = trade_rows(p)
    assert [price(rows["Entry"]), price(rows["Stop"]), price(rows["Target"])] == drawn                 # one plan, one set of prices
    #: a change makes Momentum's own plan a composed one: the stop on the low of the last 5 candles
    p.locator("#bexits [data-rm=stop]").click()
    p.click('#blayer [data-seg="kind"] [data-v="extreme_n"]')
    p.fill("#blayer [data-num='n']", "5")
    p.click("#blayer [data-sa='1']")
    closed(p)
    r = draft(root)["result"]
    assert r["kind"] == "plan:composed" and r["composition"]["stop"] == {"kind": "extreme_n", "n": "5"}
    #: THE DRAFT ON ITS UNITS' CLOSES (timeframe mandate §6): its configuration Momentum's 4H structure, entered at
    #: the confirmation — written to be executed, never « not the one in service »
    assert (r["composition"]["configuration"], r["composition"]["entry"]) == (
        {"kind": "structure", "timeframe": "4h", "invalidation": [{"close": "below", "of": "definition"}]},
        {"kind": "confirmation", "max_over": "0.01"})
    p.wait_for_function("document.querySelector('#bexits [data-rm=stop] .pv').textContent === 'Low of last 5 candles'")
    run_preview(p, w)
    assert "this composition is not the one in service" not in p.inner_text("body")


@pytest.mark.parametrize("page", WIDTHS, indirect=True)
@pytest.mark.retired
def test_one_run_its_time_outdated_after_a_change_and_each_market_s_first_reason(page):
    p, _root, w = page
    run_preview(p, w)
    assert "Outdated" not in p.inner_text("#bpvstate")
    doge = p.locator("#bpv .bres[data-coin=DOGE]")
    assert doge.locator(".fail").inner_text() == "Fail" and doge.locator("small").inner_text() == "RSI 14 · RSI out of band"
    if w < 800:
        p.click("#bsheet")
    doge.click()
    reasons = p.locator("#blayer .why li").all_inner_texts()
    assert len(reasons) >= 2 and reasons[0].startswith("RSI 14")
    p.keyboard.press("Escape")
    if w < 800:
        p.click("#bpvclose")
    p.locator("#bcrit .kcard", has_text="ADX 14").locator(".sw").click()
    converted(p)
    p.wait_for_function("document.getElementById('bpvstate').textContent.indexOf('Outdated') === 0")


@pytest.mark.parametrize("page", WIDTHS, indirect=True)
@pytest.mark.retired
def test_levels_universe_and_risk_are_rows_and_cards_set_in_sheets(page):
    p, root, _w = page
    #: A KEY LEVEL IS A CRITERION (Vincent, 2026-10-27): added in Context, a close against a period's level
    p.click("#badd-context")
    p.click("#blayer .pick[data-add='level:key']")
    assert p.locator('#blayer [data-seg="kind"]').count() == 0
    for seg, v in (("candle", "1D"), ("cmp", "closes_below"), ("level", "prev_low"), ("period", "Monthly")):
        p.click(f'#blayer [data-seg="{seg}"] [data-v="{v}"]')
    p.click("#blayer [data-sa='1']")
    closed(p)
    lv = [c for c in draft(root)["selection"]["criteria"] if c["element"] == "level.condition"]
    assert [(c["comparison"], c["params"]) for c in lv] == [("closes_below", {"candle": "1D", "level": "prev_low", "period": "Monthly"})]
    assert p.locator('#bcrit [data-rsec="context"] .kcard[data-li]').count() == 1
    assert [c.get("role") for c in draft(root)["selection"]["criteria"] if c["element"] == "level.condition"] == ["context"]
    sec(p, "universe")
    p.click("#buni [data-row=markets]")
    p.click('#blayer [data-seg="scope"] [data-v="list"]')
    p.fill("#ballow", "btc, eth")
    p.click("#blayer [data-sa='1']")
    closed(p)
    assert draft(root)["selection"]["universe"]["allow"] == ["BTC", "ETH"]
    sec(p, "risk")
    #: THE RISK, A ROW OF PLAN THAT OPENS ITS SETTINGS (Playbook v15)
    p.click("#brisktoggle")
    p.click("#brisk [data-row=risk_per_plan]")
    p.fill("#blayer [data-num=v]", "2")
    p.click("#blayer [data-sa='1']")
    closed(p)
    assert draft(root)["risk"]["risk_per_plan"] == "0.02"
    #: no « above 1 % » (M1b): the strategy's fraction is the Profile's to cap, never a trader's limit
    assert p.locator("#brisk [data-row=risk_per_plan] .dir").count() == 0


@pytest.mark.parametrize("page", WIDTHS, indirect=True)
@pytest.mark.retired
def test_states_by_the_name_the_summary_and_save_no_version_no_undo(page):
    """Vincent, 2026-10-09: no versions on screen, no Undo (its argument fell with the sheets)."""
    p, root, w = page
    #: « SAVED » SAID ONCE, BY ITS BUTTON (consolidated review of the Playbook v15)
    assert p.locator("#bstates .dir").count() == 0 and p.inner_text("#bsave") == "Saved" and p.inner_text("#bact") == "Active"
    assert p.locator("#bundo").count() == 0 and "Versions" not in p.inner_text("body")
    #: NO TILES (Vincent, 2026-10-27): the sections say it — their four values kept for the Activate and Observe sheets
    assert p.locator("#bsummary").is_hidden()
    assert [t.lower() for t in p.locator("#bsummary .sk").all_text_contents()] == ["markets", "when", "plan", "size"]
    p.locator("#bcrit .kcard", has_text="ADX 14").locator(".sw").click()
    converted(p)
    p.wait_for_function("document.getElementById('bsave').textContent === 'Save'")
    assert p.locator("#bstates .d-wait").inner_text().lower() == "draft" and p.locator("#bsummary .sv").all_text_contents()[1] == "8 conditions"
    p.click("#bsave")
    converted(p)                                                                 # Save says the conversion it adopts
    p.wait_for_function("document.getElementById('bsave').textContent === 'Saved'")
    assert store.load(root, momentum.ID, 7) and store.running(root)[momentum.ID] == 6                  # nothing activated
    assert p.evaluate("document.documentElement.scrollWidth") <= w


@pytest.mark.parametrize("page", WIDTHS, indirect=True)
@pytest.mark.retired
def test_run_shows_it_is_running_then_its_result(page):
    """Vincent, 2026-10-09: « Il manque un feedback après avoir cliqué sur Run »."""
    p, _root, w = page
    p.route("**/api/strategies/preview", lambda route: (p.wait_for_timeout(800), route.continue_())[1]
            if route.request.method == "POST" else route.continue_())
    if w < 800:
        p.click("#bsheet")
    p.click("#brun")
    p.wait_for_function("document.getElementById('brun').disabled && document.getElementById('brun').textContent === 'Running…'")
    assert p.inner_text("#bstatus") == "Running · 2 markets"
    p.wait_for_selector("#bpvstate", timeout=20000)
    p.wait_for_function("!document.getElementById('brun').disabled && document.getElementById('brun').textContent === 'Run'")
    assert p.inner_text("#bstatus").startswith("Preview · ") and p.inner_text("#bstatus").endswith(" · 2 markets")


@pytest.mark.parametrize("page", WIDTHS, indirect=True)
@pytest.mark.retired
def test_active_inactive_is_the_strategy_s_control_confirmed_in_a_sheet(page):
    """Activation mandate §2.1, Vincent 2026-10-09: Momentum like any strategy; Builder only."""
    p, root, _w = page
    assert p.inner_text("#bact") == "Active" and p.get_attribute("#bact", "aria-checked") == "true"
    p.click("#bact")
    assert p.inner_text("#blayer h3") == "Deactivate"
    p.click("#blayer [data-sa='1']")
    closed(p)
    p.wait_for_function("document.getElementById('bact').textContent === 'Inactive'")
    assert momentum.ID not in store.running(root) and store.register(root)[-1]["event"] == "deactivate"
    p.click("#bact")
    p.click("#blayer [data-sa='1']")
    closed(p)
    p.wait_for_function("document.getElementById('bact').textContent === 'Active'")
    assert store.running(root) == {momentum.ID: 6}


@pytest.mark.parametrize("page", WIDTHS, indirect=True)
@pytest.mark.retired
def test_on_a_phone_the_plan_s_prices_are_named_in_the_chart_clear_of_its_price_column(page):
    """Consolidated review of the Playbook preview (2026-10-28): on a phone the price tags « Signal close », « Stop »…
    hid the price column's graduations; there they are named in the chart, apart from one another."""
    p, _root, w = page
    run_preview(p, w)
    p.wait_for_function("window.__oiTrade && document.querySelector('#bchart canvas') !== null")
    p.wait_for_timeout(600)
    tags = p.evaluate("""() => Array.from(document.querySelectorAll('#bchart .bnamed')).filter(t => !t.hidden)
      .map(t => [t.textContent, t.getBoundingClientRect().top])""")
    names = [t[0].rsplit(" ", 1)[0] for t in tags]
    if w < 520:
        assert {"Signal close", "Target", "Maximum buy price", "Stop"} <= set(names)
        tops = sorted(t[1] for t in tags)
        assert all(b - a >= 15 for a, b in zip(tops, tops[1:]))                      # never over one another
        assert f"Stop {trade_rows(p)['Stop']}" in [t[0] for t in tags]               # as the trade block writes it
    else:
        assert not {"Signal close", "Target", "Stop"} & set(names)                   # beside their axis labels
    assert p.inner_text("#btrade .btitle").split(" · ")[1] == "4H"


@pytest.mark.parametrize("page", WIDTHS, indirect=True)
@pytest.mark.retired
def test_the_preview_s_plan_is_the_trade_page_s_validated_block(page):
    """Vincent, 2026-10-29: the plan reads as the trade page's « Trade » block validated with #746 — its rows in its
    order, its status line — never four tiles, an empty card or a folded « Details »."""
    p, _root, w = page
    run_preview(p, w)
    p.wait_for_function("window.__oiTrade && document.querySelector('#btrade .tb') !== null")
    assert list(trade_rows(p)) == ["Entry", "Stop", "Target", "RR", "Risk", "At the stops after", "Size", "Leverage"]
    #: ITS STATUS LINE AS THE BLOCK'S: empty when the plan can be taken, « Not takeable · » and why otherwise — no other word
    said = p.locator("#btrade .tb .bact .ost b").text_content()
    assert "Takeable" not in said and (said == "" or said.startswith("Not takeable · "))
    assert p.locator("#btrade .v6 .sec").inner_text().lower() == "trade"
    assert p.locator("#btrade details, #btrade .fig, #btrade .figs, #btrade .card").count() == 0
    assert trade_rows(p)["Entry"].startswith("≤ $")                                   # At once: its worst entry
