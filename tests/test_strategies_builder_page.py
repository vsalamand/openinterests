"""THE STRATEGY BUILDER IN A REAL BROWSER (Strategy Builder v2 mandate §1, §5, §7.7): on
Momentum's draft, at phone width — RSI moved to 4h, the A–B–C structure on 1D shown as a
signal to define with no verdict, a preset, a metric checked, a level condition on the 1H
close, 4.5 % per plan saved and marked in amber, the plan composed from Momentum Long's composition
with a signal-candle entry instead (Builder v3) — then saved as v7, the states never merged
and nothing activated."""
from __future__ import annotations

import functools
import threading
from http.server import ThreadingHTTPServer

import pytest

from openinterests.research.strategies import builder_page, editor as ed, momentum, store
from tests.test_strategies_edit_page import _dashboard


def _serve(tmp_path):
    root, site = tmp_path / "root", tmp_path / "site"
    store.seed(root)
    page = site / "strategies" / momentum.ID / "edit" / "index.html"
    page.parent.mkdir(parents=True)
    page.write_text(builder_page.builder_page(momentum.ID, momentum.NAME))
    from openinterests.research.momentum_breakout import ui
    for name, text in ui.assets().items():                  # the site's own script and style
        (site / name).write_text(text)
    editor = ThreadingHTTPServer(("127.0.0.1", 0), ed.handler(ed.Editor(root)))
    dash = _dashboard()
    dash.Handler.strategies_port, dash.Handler.api_port = editor.server_address[1], 9
    front = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(dash.Handler, directory=str(site)))
    for s in (editor, front):
        threading.Thread(target=s.serve_forever, daemon=True).start()
    return root, (editor, front), f"http://127.0.0.1:{front.server_address[1]}/strategies/{momentum.ID}/edit/"


def crit(root, element, **params):
    d = store.draft(root, momentum.ID) or store.load(root, momentum.ID, 5)
    return [c for c in d["selection"]["criteria"] if c["element"] == element and all(c["params"].get(k) == v for k, v in params.items())]


@pytest.mark.render
def test_the_builder_on_momentum_s_draft(tmp_path):
    playwright = pytest.importorskip("playwright.sync_api")
    root, servers, url = _serve(tmp_path)
    try:
        with playwright.sync_playwright() as pw:
            b = pw.chromium.launch()
            p = b.new_page(viewport={"width": 400, "height": 900})
            p.goto(url)
            p.wait_for_selector(".bchip")
            text = lambda sel: p.text_content(sel)                                    # noqa: E731
            assert p.locator(".bchip").count() == 9 and "Kept from an earlier version" not in text("#bfams")
            assert "Saved · v6" in text("#bstates") and "In service · v6" in text("#bstates") and p.is_disabled("#bsave")
            rsi = ".bmet[data-m='m.rsi'] .bcfg"
            assert p.get_attribute(rsi + " [data-w='1D']", "aria-pressed") == "true"
            p.click(rsi + " [data-w='4h']")                                           # RSI 14 on 4h: computed
            p.wait_for_function("document.getElementById('bstates').textContent.indexOf('Draft') >= 0")
            assert crit(root, "m.rsi", window="4h") and p.text_content("#bsave") == "Save as v7"
            assert "not computed yet" not in text(".bchip:nth-child(2)")
            p.click(".bmet[data-m='m.structure_abc'] .bcfg [data-w='1D']")           # the 4h plan needs its 4h structure
            p.wait_for_function("document.getElementById('bstatus').textContent.indexOf('needs the 4h structure') >= 0")
            p.click("#btabs [data-sec='trade']")                                      # v4: Momentum Long's composition
            p.click("#bchange summary")                                       # the modules, folded under the chart
            assert "Momentum Long's composition" in text("#bout") and "no order is sent" in text("#s-trade")
            p.click("#bcompose")
            p.wait_for_selector(".bmod[data-mod='entry'] select[data-c='kind']")
            p.select_option(".bmod[data-mod='entry'] select[data-c='kind']", "signal_candle")   # its stop follows
            p.wait_for_function("document.querySelector(\".bmod[data-mod='stop'] select[data-c='kind']\").value === 'signal_extreme'")
            assert store.draft(root, momentum.ID)["result"]["kind"] == "plan:composed"
            p.click("#btabs [data-sec='criteria']")
            p.click(".bmet[data-m='m.structure_abc'] .bcfg [data-w='1D']")           # a signal to define
            p.wait_for_function("(document.querySelector(\".bmet[data-m='m.structure_abc'] .bsay\") || {textContent: ''}).textContent.indexOf('signal to define') >= 0")
            assert "no verdict" in text(".bmet[data-m='m.structure_abc'] .bsay") and "not computed yet" in text("#bchips")
            p.click(".bmet[data-m='m.structure_abc'] .bcfg [data-w='4h']")
            p.wait_for_function("document.getElementById('bchips').textContent.indexOf('not computed yet') < 0")
            p.click(rsi + " [data-pre='2']")                                           # 50 – 70
            p.wait_for_function("document.getElementById('bchips').textContent.indexOf('50 to 70') >= 0")
            p.click(".bfamh[data-fam='Volume']")
            p.check(".bmet[data-m='m.volume_change'] input[type=checkbox]")
            p.wait_for_selector(".bmet[data-m='m.volume_change'] .bcfg")
            assert crit(root, "m.volume_change", window="24h")
            p.click("#btabs [data-sec='levels']")
            p.click("#baddlvl")
            p.wait_for_selector(".bcond")
            p.select_option(".bcond [data-c='candle']", "1H")
            p.wait_for_function("document.querySelector('.bcond').textContent.indexOf('1H close') >= 0")
            assert crit(root, "level.condition", candle="1H", level="prev_high", period="Weekly")
            p.click("#btabs [data-sec='risk']")
            p.fill("[data-f='risk_per_plan']", "4.5")
            p.press("[data-f='risk_per_plan']", "Tab")
            p.wait_for_selector(".bamber")
            assert "Above what the trader applies (1 %): saved and simulated — not executable today." == text(".bamber")
            p.click("#bsave")
            p.wait_for_function("document.getElementById('bstates').textContent.indexOf('Saved · v7') >= 0")
            assert p.is_disabled("#bsave") and "Draft" not in text("#bstates") and "In service · v6" in text("#bstates")
            b.close()
        v7 = store.load(root, momentum.ID, 7)
        assert v7["risk"]["risk_per_plan"] == "0.045" and v7["result"]["kind"] == "plan:composed" and v7["result"]["composition"]["entry"]["kind"] == "signal_candle"
        assert [c for c in v7["selection"]["criteria"] if c["element"] == "m.rsi"] == [
            {"element": "m.rsi", "comparison": "between", "values": ["50", "70"], "params": {"window": "4h"}}]
        assert store.RUNNING[momentum.ID] == 6                                     # nothing activated
    finally:
        for s in servers:
            s.shutdown()


@pytest.mark.render
def test_the_preview_panel_stays_attached_to_what_it_simulated(tmp_path, monkeypatch):
    """§2.3, §2.4: run on the draft; an edit leaves the result shown and outdated; a Save
    keeps it outdated; a new run is current. A criterion configured but not computed makes
    its markets incomplete. On a phone the panel is a bottom sheet."""
    playwright = pytest.importorskip("playwright.sync_api")
    from openinterests.research.strategies import registry
    from tests.test_strategies_preview import NOW, contexts, oi_at, read
    from tests.test_strategies_process import PROCESS
    monkeypatch.setattr(registry, "CANDLE_WINDOWS", tuple(w for w in registry.CANDLE_WINDOWS if w != "1W"))
    monkeypatch.setattr(registry, "DIRECT", {x for x in registry.DIRECT if x[1] != "1W"})
    root, servers, url = _serve(tmp_path)
    servers[0].RequestHandlerClass = ed.handler(ed.Editor(root), preview=PROCESS.previewer(
        root, clock=lambda: NOW / 1000, read=read, contexts=contexts, oi_at=oi_at, acct=lambda: None))
    try:
        with playwright.sync_playwright() as pw:
            b = pw.chromium.launch()
            p = b.new_page(viewport={"width": 1280, "height": 900})
            p.add_init_script("try { localStorage.setItem('oi-preview-coins', 'AVAX, DOGE') } catch (e) {}")
            p.goto(url)
            p.wait_for_selector("#bpv #brun")
            assert "Not simulated" not in p.text_content("#bstates") and "Run preview" == p.text_content("#brun")
            p.click(".bmet[data-m='m.rsi'] .bcfg [data-w='4h']")                     # a draft
            p.wait_for_function("document.getElementById('bstates').textContent.indexOf('Draft') >= 0")
            p.click("#brun")
            p.wait_for_selector(".bres[data-coin='DOGE']")
            assert "on the draft" in p.text_content("#bpv") and "Preview outdated" not in p.text_content("#bpv")
            assert "Simulated" not in p.text_content("#bstates")                     # with the preview, not the name
            assert "of 2 pass in this sample — not the whole market" in p.text_content("#bpv")
            p.click(".bmet[data-m='m.rsi'] .bcfg [data-w='1W']")                      # configurable here: not computed
            p.wait_for_function("document.getElementById('bpv').textContent.indexOf('Preview outdated') >= 0")
            assert "the settings changed after this simulation" in p.text_content(".bstale")
            assert p.locator(".bres[data-coin='DOGE']").count() == 1                 # the old result stays shown
            p.click("#brun")
            p.wait_for_function("document.querySelector(\".bres[data-coin='AVAX'] span\").textContent === 'incomplete'")
            assert "RSI 14 · not computed yet" in p.text_content(".bres[data-coin='AVAX']")
            p.click("#bsave")
            p.wait_for_function("document.getElementById('bstates').textContent.indexOf('Saved · v7') >= 0 && "
                                "document.getElementById('bpv').textContent.indexOf('Preview outdated') >= 0")
            assert "the draft was saved or discarded after it; v7 was never simulated as such" in p.text_content(".bstale")
            p.click("#brun")
            p.wait_for_function("document.getElementById('bpv').textContent.indexOf('on v7') >= 0")
            assert "Preview outdated" not in p.text_content("#bpv") and p.locator(".bstale").count() == 0
            q = b.new_page(viewport={"width": 400, "height": 900})
            q.goto(url)
            q.wait_for_selector("#bsheet")
            assert not q.is_visible("#bpv") and "Preview · " in q.text_content("#bsheetlbl")
            q.click("#bsheet")
            assert q.is_visible("#bpv") and q.locator(".bres").count() == 2
            b.close()
        assert store.RUNNING[momentum.ID] == 6
    finally:
        for s in servers:
            s.shutdown()


@pytest.mark.render
def test_the_preview_stays_in_view_while_the_criteria_scroll(tmp_path):
    """On a desktop the rail and the preview panel hold under the header: editing a
    criterion far down the page keeps its result in view (§5)."""
    playwright = pytest.importorskip("playwright.sync_api")
    root, servers, url = _serve(tmp_path)
    try:
        with playwright.sync_playwright() as pw:
            b = pw.chromium.launch()
            p = b.new_page(viewport={"width": 1280, "height": 800})
            p.goto(url)
            p.wait_for_selector("#bpv #brun", state="attached")
            p.mouse.wheel(0, 2500)
            p.wait_for_timeout(200)
            head = p.evaluate("document.querySelector('.btop').getBoundingClientRect().bottom")
            for sel in ("#bpv", ".brail"):
                box = p.locator(sel).bounding_box()
                assert head - 1 <= box["y"] <= head + 1, (sel, box, head)
            b.close()
    finally:
        for s in servers:
            s.shutdown()


@pytest.mark.render
def test_the_defects_vincent_met_in_production_2026_10_08(tmp_path):
    """Set says what it took; the corner cross removes one window; « + Add … on another
    window » is its own control; unchecking makes the criterion inactive, its settings kept
    (Builder v3, choice B); one preview control; the page never reloads under its user's hands."""
    playwright = pytest.importorskip("playwright.sync_api")
    root, servers, url = _serve(tmp_path)
    try:
        with playwright.sync_playwright() as pw:
            b = pw.chromium.launch()
            p = b.new_page(viewport={"width": 1280, "height": 900})
            p.clock.install()
            p.goto(url)
            p.wait_for_selector(".bchip")
            p.evaluate("window.__same = 1")
            rsi = ".bmet[data-m='m.rsi']"
            assert p.locator(f"{rsi} .bcfg [data-k=rm]").count() == 1
            assert "Remove" not in p.text_content(f"{rsi} .bset")             # no Remove beside the values
            assert p.text_content(f"{rsi} .badd") == "+ Add RSI 14 on another window"
            #: the strategy in one sentence, written by the server (usability lot 3)
            #: the strategy in four lines under the sticky bar (UX review 2026-10-09), the conditions folded
            assert p.text_content("#bsummary dd").startswith("Every Hyperliquid market over $5M")
            assert "9 conditions" in p.text_content("#bsummary") and not p.is_visible("#bwhen li")
            p.click("#bwhen summary")
            assert "RSI 14 55 to 75 (Daily)" in p.text_content("#bwhen")
            #: a typed value is sent on change; the status region says it (usability lot 4a)
            p.fill(f"{rsi} .bcfg [data-v='0']", "52")
            p.press(f"{rsi} .bcfg [data-v='0']", "Tab")
            p.wait_for_function("document.getElementById('bstatus').textContent.indexOf('Saved to the draft') === 0")
            assert p.text_content("#bstatus").endswith("Save as v7 keeps it")
            assert crit(root, "m.rsi")[0]["values"][0] == "52"
            p.wait_for_function("document.getElementById('bsummary').textContent.indexOf('RSI 14 52 to 75 (Daily)') >= 0")
            assert p.is_visible("#bwhen li")                                      # kept open across the change
            #: + Add, then the corner cross removes that one window only
            p.click(f"{rsi} .badd")
            p.wait_for_function(f"document.querySelectorAll(\"{rsi} .bcfg\").length === 2")
            p.click(f"{rsi} .bcfg:nth-of-type(2) .bx")
            p.wait_for_function(f"document.querySelectorAll(\"{rsi} .bcfg\").length === 1")
            assert len(crit(root, "m.rsi")) == 1
            #: unchecking makes every window inactive, its settings kept (Builder v3 §8.3, choice B);
            #: checking again brings the same settings back
            p.click(f"{rsi} .badd")
            p.wait_for_function(f"document.querySelectorAll(\"{rsi} .bcfg\").length === 2")
            p.uncheck(f"{rsi} input[type=checkbox]")
            p.wait_for_function(f"document.querySelectorAll(\"{rsi} .bcfg.off\").length === 2")
            kept = crit(root, "m.rsi")
            assert len(kept) == 2 and all(c["enabled"] is False for c in kept) and kept[0]["values"][0] == "52"
            assert "Off — its settings kept" in p.text_content(f"{rsi} .bcfg")
            p.check(f"{rsi} input[type=checkbox]")
            p.wait_for_function(f"document.querySelectorAll(\"{rsi} .bcfg.off\").length === 0")
            back = crit(root, "m.rsi")
            assert len(back) == 2 and "enabled" not in back[0] and back[0]["values"][0] == "52"
            p.click(f"{rsi} .bcfg:nth-of-type(2) .bx")
            p.wait_for_function(f"document.querySelectorAll(\"{rsi} .bcfg\").length === 1")
            #: one preview control
            assert p.locator("#bprev").count() == 0
            assert p.locator("button:visible", has_text="Run preview").count() == 1
            #: no reload: a minute and more later, the same document
            p.clock.run_for(61_000)
            p.wait_for_timeout(300)
            assert p.evaluate("window.__same") == 1
            b.close()
    finally:
        for s in servers:
            s.shutdown()


@pytest.mark.render
def test_the_criteria_say_what_they_are_v3_lot_1a(tmp_path):
    """Builder v3 §1: « OI » finds open interest; the Candle criteria are named as events,
    rise or fall said; the funding typed per hour shows its indicative yearly figure; the
    divergence's width reads as a confirmation delay."""
    playwright = pytest.importorskip("playwright.sync_api")
    root, servers, url = _serve(tmp_path)
    try:
        with playwright.sync_playwright() as pw:
            b = pw.chromium.launch()
            p = b.new_page(viewport={"width": 1280, "height": 900})
            p.goto(url)
            p.wait_for_selector(".bchip")
            p.fill("#bsearch", "OI")
            p.wait_for_function("document.querySelector(\".bmet[data-m='m.oi_change']\") !== null")
            assert p.locator(".bmet[data-m]").count() == 1
            p.fill("#bsearch", "candle")
            p.wait_for_selector(".bmet[data-m='m.body']")
            assert "Decisive candle" in p.text_content(".bmet[data-m='m.body']")
            assert "the direction is not read" in p.text_content(".bmet[data-m='m.body'] small")
            assert "Closed near its high" in p.text_content(".bmet[data-m='m.upper_wick']")
            #: usability lot 1: the badge and the schematic, read from the catalogue
            assert p.text_content(".bmet[data-m='m.body'] .bbadge") == "Long or Short"
            assert p.locator(".bmet[data-m='m.body'] .bdraw svg").is_visible()
            p.fill("#bsearch", "A-B-C")
            p.wait_for_selector(".bmet[data-m='m.structure_abc'] .bbadge")
            assert "Pullback in an uptrend (A–B–C)" in p.text_content(".bmet[data-m='m.structure_abc']")
            assert p.text_content(".bmet[data-m='m.structure_abc'] .bbadge") == "Long today — Short under study"
            p.fill("#bsearch", "divergence")
            p.wait_for_selector(".bmet[data-m='divergence'] .bbadge")
            assert p.text_content(".bmet[data-m='divergence'] .bbadge") == "Bearish → Short · Bullish → Long"
            assert "Momentum fading" in p.text_content(".bmet[data-m='divergence']")
            assert "Long only" not in p.text_content("body")
            p.fill("#bsearch", "")
            fund = ".bmet[data-m='m.funding'] .bcfg"
            p.wait_for_selector(fund)
            assert p.text_content(f"{fund} [data-yr]") == "≈ 87.6 % a year, indicative"
            p.fill(f"{fund} [data-v='0']", "0.02")
            assert p.text_content(f"{fund} [data-yr]") == "≈ 175.2 % a year, indicative"
            p.fill("#bsearch", "divergence")
            p.check(".bmet[data-m='divergence'] input[type=checkbox]")
            p.wait_for_selector(".bmet[data-m='divergence'] .bcfg")
            assert "pivot confirmed after (candles)" in p.text_content(".bmet[data-m='divergence'] .bcfg")
            b.close()
    finally:
        for s in servers:
            s.shutdown()


@pytest.mark.render
def test_applied_limits_apart_from_alert_thresholds_and_the_activation_said_v3_lot_1b(tmp_path):
    """Builder v3 §8.6: every risk value free; what the trader applies told apart from what
    only alerts; « Cap » reads « Alert » while the mode is alert; the ⋯ menu says what in
    service means and what activating and deactivating would do."""
    playwright = pytest.importorskip("playwright.sync_api")
    root, servers, url = _serve(tmp_path)
    try:
        with playwright.sync_playwright() as pw:
            b = pw.chromium.launch()
            p = b.new_page(viewport={"width": 1280, "height": 900})
            p.goto(url)
            p.wait_for_selector(".bchip")
            p.click("#brail [data-sec=risk]")
            text = p.text_content("#brisk")
            assert "Applied by the trader today: 1 %" in text and "Applied by the trader today: 10 %" in text
            #: no cap on plans per detection since 2026-10-08 (Vincent): no field, no wording
            assert "per detection" not in text.lower() and "at most today" not in text
            assert "Alert only today: 1.5 % — it never blocks an order" in text
            assert "Alert per instrument" in text and "Cap per instrument" not in text
            p.fill("[data-f='exposure.per_instrument']", "5")
            p.dispatch_event("[data-f='exposure.per_instrument']", "change")
            p.wait_for_function("document.getElementById('brisk').textContent.indexOf('alert later, never block') >= 0")
            assert store.draft(root, momentum.ID)["risk"]["exposure"]["per_instrument"] == "0.05"   # saved freely
            p.click("#bmore")
            assert ("Activating a saved version is a separate decision; deactivating stops new plans, "
                    "and open positions are managed to their end.") in p.text_content("#bmenu")
            b.close()
    finally:
        for s in servers:
            s.shutdown()


@pytest.mark.render
def test_the_ema_period_is_typed_freely_and_its_data_limit_shown_v3_lot_2(tmp_path):
    playwright = pytest.importorskip("playwright.sync_api")
    root, servers, url = _serve(tmp_path)
    try:
        with playwright.sync_playwright() as pw:
            b = pw.chromium.launch()
            p = b.new_page(viewport={"width": 1280, "height": 900})
            p.goto(url)
            p.wait_for_selector(".bchip")
            ema = ".bmet[data-m='m.close_vs_ema'] .bcfg"
            assert "300 closed candles at most" in p.text_content(ema)
            p.fill(f"{ema} input[data-p='n']", "34")
            p.press(f"{ema} input[data-p='n']", "Tab")
            p.wait_for_function("document.getElementById('bstatus').textContent.indexOf('Saved to the draft') === 0")
            assert [c["params"]["n"] for c in crit(root, "m.close_vs_ema")] == ["34"]
            b.close()
    finally:
        for s in servers:
            s.shutdown()


@pytest.mark.render
def test_the_universe_section_v3_lot_3(tmp_path):
    playwright = pytest.importorskip("playwright.sync_api")
    root, servers, url = _serve(tmp_path)
    try:
        with playwright.sync_playwright() as pw:
            b = pw.chromium.launch()
            p = b.new_page(viewport={"width": 1280, "height": 900})
            p.goto(url)
            p.wait_for_selector(".bchip")
            p.click("#brail [data-sec=universe]")
            assert p.is_checked("input[name=bscope][value=all]")
            p.check("input[name=bscope][value=only]")
            p.fill("#ballow", "avax, sol, xyz:AMD")
            p.press("#ballow", "Tab")
            p.wait_for_function("document.getElementById('bstatus').textContent.indexOf('Saved to the draft') === 0")
            assert store.draft(root, momentum.ID)["selection"]["universe"]["allow"] == ["AVAX", "SOL", "xyz:AMD"]
            assert p.input_value("#bcoins") == "AVAX, SOL, xyz:AMD"           # the preview's sample is the list
            p.check("input[name=bscope][value=all]")
            p.wait_for_function("document.getElementById('bonly').hidden")
            assert "allow" not in store.draft(root, momentum.ID)["selection"]["universe"]
            b.close()
    finally:
        for s in servers:
            s.shutdown()


@pytest.mark.render
def test_archiving_the_strategy_in_service_is_refused_from_the_menu_v3_lot_5a(tmp_path):
    playwright = pytest.importorskip("playwright.sync_api")
    root, servers, url = _serve(tmp_path)
    try:
        with playwright.sync_playwright() as pw:
            b = pw.chromium.launch()
            p = b.new_page(viewport={"width": 1280, "height": 900})
            p.goto(url)
            p.wait_for_selector(".bchip")
            p.click("#bmore")
            assert p.text_content("#barchive") == "Archive"
            p.click("#barchive")
            p.wait_for_function("document.body.textContent.indexOf('cannot be archived') >= 0")
            assert not store.archived(root, momentum.ID) and "Archived" not in p.text_content("#bstates")
            b.close()
    finally:
        for s in servers:
            s.shutdown()


@pytest.mark.render
def test_the_plan_s_six_modules_and_its_statuses_v3_lot_6c(tmp_path):
    """Builder v3 §1bis: the plan composed of modules, none chosen for the user; the defaults
    labelled; a short composed and previewed with its numbers and « Not executable today »."""
    playwright = pytest.importorskip("playwright.sync_api")
    from tests.test_strategies_preview import NOW, contexts, oi_at, read
    from tests.test_strategies_process import PROCESS
    root, servers, url = _serve(tmp_path)
    servers[0].RequestHandlerClass = ed.handler(ed.Editor(root), preview=PROCESS.previewer(
        root, clock=lambda: NOW / 1000, read=read, contexts=contexts, oi_at=oi_at, acct=lambda: None))
    try:
        with playwright.sync_playwright() as pw:
            b = pw.chromium.launch()
            p = b.new_page(viewport={"width": 1280, "height": 900})
            p.add_init_script("try { localStorage.setItem('oi-preview-coins', 'AVAX') } catch (e) {}")
            p.goto(url)
            p.wait_for_selector(".bchip")
            p.click("#brail [data-sec=trade]")
            p.click("#bchange summary")                                       # the modules, folded under the chart
            p.click("#bcompose")
            p.wait_for_selector(".bmod[data-mod='entry'] select[data-c='kind']")
            p.select_option(".bmod[data-mod='entry'] select[data-c='kind']", "signal_candle")
            p.wait_for_function("document.querySelector(\".bmod[data-mod='stop'] select[data-c='kind']\").value === 'signal_extreme'")
            p.select_option(".bmod[data-mod='target'] select[data-c='kind']", "r_multiple")
            p.wait_for_selector(".bmod[data-mod='target'] input[data-c='r']")
            assert "exploration default — not an approved rule" in p.text_content(".bmod[data-mod='target']")   # 2 R
            p.check("input[name=bdir][value=short]")
            p.wait_for_function("document.querySelector(\".bmod[data-mod='direction']\").textContent.indexOf('Not executable today') >= 0")
            comp = store.draft(root, momentum.ID)["result"]["composition"]
            assert (comp["direction"], comp["entry"]["kind"], comp["stop"]["kind"], comp["target"]) == (
                "short", "signal_candle", "signal_extreme", {"kind": "r_multiple", "r": "2"})
            assert "Minimum sell price" in p.text_content(".bmod[data-mod='entry']") or "minimum sell price" in p.text_content(".bmod[data-mod='entry']")
            p.click("#brun")
            p.wait_for_selector(".bres[data-coin='AVAX']")
            #: no capital file in this scene: the plan says why it has no size, never a crash
            assert "not read: no size" in p.text_content(".bres[data-coin='AVAX']")
            b.close()
    finally:
        for s in servers:
            s.shutdown()


@pytest.mark.render
def test_the_preview_sheet_closes_on_a_phone(tmp_path):
    """Found recapturing the Builder v3 checkpoint (2026-10-08): on a phone the open preview
    sheet covered its own button and nothing closed it. A Close control in the sheet's header
    closes it; it is not shown on a desktop, where the panel is a column."""
    playwright = pytest.importorskip("playwright.sync_api")
    root, servers, url = _serve(tmp_path)
    try:
        with playwright.sync_playwright() as pw:
            b = pw.chromium.launch()
            p = b.new_page(viewport={"width": 400, "height": 860})
            p.goto(url)
            p.wait_for_selector("#bsheet")
            p.click("#bsheet")
            assert p.is_visible("#bpv") and p.is_visible("#bpvclose")
            p.click("#bpvclose")
            assert not p.is_visible("#bpv") and p.is_visible("#bsheet")
            d = b.new_page(viewport={"width": 1280, "height": 900})
            d.goto(url)
            d.wait_for_selector("#bpv #brun", state="attached")
            assert d.is_visible("#bpv") and not d.is_visible("#bpvclose")
            b.close()
    finally:
        for s in servers:
            s.shutdown()


@pytest.mark.render
def test_the_plan_section_fits_a_phone(tmp_path):
    """Found recapturing the Builder v3 checkpoint (2026-10-08): on a phone the entry's and the
    stop's choices ran past the screen's edge. Nothing in the plan section is wider than it."""
    playwright = pytest.importorskip("playwright.sync_api")
    root, servers, url = _serve(tmp_path)
    try:
        with playwright.sync_playwright() as pw:
            b = pw.chromium.launch()
            p = b.new_page(viewport={"width": 400, "height": 860})
            p.goto(url)
            p.wait_for_selector(".bchip")
            p.click("#btabs [data-sec=trade]")
            p.click("#bchange summary")                                       # the modules, folded under the chart
            p.click("#bcompose")
            p.wait_for_selector(".bmod[data-mod='entry'] select[data-c='kind']")
            p.select_option(".bmod[data-mod='entry'] select[data-c='kind']", "signal_candle")
            p.wait_for_function("document.querySelector(\".bmod[data-mod='stop'] select[data-c='kind']\").value === 'signal_extreme'")
            over = p.evaluate("Array.from(document.querySelectorAll('#bout select, #bout input')).filter(function (e) {"
                              " return e.getBoundingClientRect().right > window.innerWidth + 0.5; }).length")
            assert over == 0
            b.close()
    finally:
        for s in servers:
            s.shutdown()


def test_the_sentence_reads_on_a_phone(tmp_path):
    """Usability lot 3 at 400 px: the sentence under the name, wrapped, no sideways scroll."""
    playwright = pytest.importorskip("playwright.sync_api")
    root, servers, url = _serve(tmp_path)
    try:
        with playwright.sync_playwright() as pw:
            b = pw.chromium.launch()
            p = b.new_page(viewport={"width": 400, "height": 900})
            p.goto(url)
            p.wait_for_selector(".bchip")
            assert p.locator("#bsummary").is_visible()
            assert p.text_content("#bsummary").endswith("at the worst allowed entry price")
            #: the sticky bar is one line: the work area keeps most of the screen
            assert p.locator(".btop").bounding_box()["height"] <= 110
            assert p.locator("#bsave").bounding_box()["y"] < 60 and p.locator("#bundo").bounding_box()["y"] < 60
            assert p.evaluate("document.documentElement.scrollWidth") <= 400
            b.close()
    finally:
        for s in servers:
            s.shutdown()


@pytest.mark.parametrize("width", [400, 1280])
def test_every_control_saves_on_change_and_one_status_region_says_it(tmp_path, width):
    """Usability lot 4a (§2.3, WCAG 2.2 SC 4.1.3): no « Set », no « Set the list »; a typed
    value is sent on change; one polite status region, present at load, says « Saved to the
    draft » or « Not saved: <the editor's reason> »."""
    playwright = pytest.importorskip("playwright.sync_api")
    root, servers, url = _serve(tmp_path)
    try:
        with playwright.sync_playwright() as pw:
            b = pw.chromium.launch()
            p = b.new_page(viewport={"width": width, "height": 900})
            p.goto(url)
            p.wait_for_selector(".bchip")
            status = p.get_by_role("status")
            assert status.count() == 1 and status.get_attribute("aria-live") == "polite"
            assert p.get_by_role("button", name="Set", exact=True).count() == 0
            assert "Set the list" not in p.text_content("body")
            rsi = ".bmet[data-m='m.rsi'] .bcfg"
            p.fill(f"{rsi} [data-v='0']", "52")
            p.press(f"{rsi} [data-v='0']", "Tab")                              # change, never per keystroke
            p.wait_for_function("document.querySelector('[role=status]').textContent.indexOf('Saved to the draft') === 0")
            assert "Save as v7 keeps it" in status.text_content()
            assert crit(root, "m.rsi")[0]["values"][0] == "52"
            p.fill(f"{rsi} [data-v='0']", "fifty")
            p.press(f"{rsi} [data-v='0']", "Tab")
            p.wait_for_function("document.querySelector('[role=status]').textContent.indexOf('Not saved: ') === 0")
            assert crit(root, "m.rsi")[0]["values"][0] == "52"                 # nothing written
            #: UX review 2026-10-09: the refusal names what to fix; one vocabulary for a timeframe; no « read »
            assert status.text_content() == "Not saved: RSI 14: enter a number"
            assert p.inner_text(f"{rsi} [aria-pressed=true]") == "Daily"
            chips = p.inner_text("#bchips")
            assert "1D" not in chips and " read " not in chips and "Open interest · now ·" in chips
            p.locator("[data-sec=universe]:visible").first.click()
            p.check("input[name=bscope][value=only]")
            p.fill("#ballow", "BTC, ETH, SOL")
            p.press("#ballow", "Tab")
            p.wait_for_function("document.querySelector('[role=status]').textContent.indexOf('Saved to the draft') === 0")
            assert store.draft(root, momentum.ID)["selection"]["universe"]["allow"] == ["BTC", "ETH", "SOL"]
            b.close()
    finally:
        for s in servers:
            s.shutdown()


@pytest.mark.parametrize("width", [400, 1280])
def test_undo_steps_back_one_change_and_says_it(tmp_path, width):
    """Usability lot 4b: Undo brings the draft before the last change back; after the first
    change of a draft, no draft is left; with nothing to undo the button is off."""
    playwright = pytest.importorskip("playwright.sync_api")
    root, servers, url = _serve(tmp_path)
    try:
        with playwright.sync_playwright() as pw:
            b = pw.chromium.launch()
            p = b.new_page(viewport={"width": width, "height": 900})
            p.goto(url)
            p.wait_for_selector(".bchip")
            assert p.is_disabled("#bundo")
            rsi = ".bmet[data-m='m.rsi'] .bcfg"
            for v in ("52", "60"):
                p.fill(f"{rsi} [data-v='0']", v)
                p.press(f"{rsi} [data-v='0']", "Tab")
                p.wait_for_function(f"document.getElementById('bsummary').textContent.indexOf('RSI 14 {v} to 75') >= 0")
            p.click("#bundo")
            p.wait_for_function("document.querySelector('[role=status]').textContent.indexOf('Undone') === 0")
            assert "the draft is back one change" in p.text_content("#bstatus")
            assert crit(root, "m.rsi")[0]["values"][0] == "52" and p.input_value(f"{rsi} [data-v='0']") == "52"
            assert p.is_disabled("#bundo")                                       # one step back
            b.close()
    finally:
        for s in servers:
            s.shutdown()


@pytest.mark.parametrize("width", [400, 1280])
def test_the_trade_section_draws_the_plan_on_its_market_s_chart(tmp_path, width):
    """Usability lot 5b (§2.2, §7.3): no « The plan » tab; a Trade section whose chart is titled
    with the market and the signal close, drawing the worst allowed entry price, the stop and
    the Target the plan's rows give; the modules reachable under « Change the plan »."""
    playwright = pytest.importorskip("playwright.sync_api")
    from openinterests.research.momentum_breakout import chart as mchart
    from tests.test_strategies_preview import NOW, contexts, oi_at, read
    from tests.test_strategies_process import PROCESS
    root, servers, url = _serve(tmp_path)
    (tmp_path / "site" / mchart.LIBRARY_FILE).write_text(mchart.library())
    (root / "capital.json").write_text('{"reference_usd": "500", "set_at": "2026-10-02T10:00:00.000Z"}')
    servers[0].RequestHandlerClass = ed.handler(ed.Editor(root), preview=PROCESS.previewer(
        root, clock=lambda: NOW / 1000, read=read, contexts=contexts, oi_at=oi_at, acct=lambda: None))
    try:
        with playwright.sync_playwright() as pw:
            b = pw.chromium.launch()
            p = b.new_page(viewport={"width": width, "height": 900})
            p.add_init_script("try { localStorage.setItem('oi-preview-coins', 'DOGE, AVAX') } catch (e) {}")
            p.goto(url)
            p.wait_for_selector(".bchip")
            assert "The plan" not in p.text_content(".btabs") + p.text_content(".brail")
            p.locator("[data-sec=trade]:visible").first.click()
            assert "No preview yet" in p.text_content("#btrade")
            p.click("#btrade [data-k=run]")
            p.wait_for_selector("#btrade .btitle")
            assert p.text_content("#btrade .btitle").startswith("AVAX · 4h · signal candle closed ")
            p.wait_for_function("window.__oiTrade && document.querySelector('#bchart canvas') !== null")
            drawn = p.evaluate("[window.__oiTrade.entry, window.__oiTrade.stop, window.__oiTrade.target]")
            rows = {r[0]: r[1] for r in p.evaluate(
                "Array.from(document.querySelectorAll('#btrade .bfig tr')).map(r => Array.from(r.cells).map(c => c.textContent))")}
            for label, x in zip(("Maximum buy price", "Stop", "Target"), drawn):
                assert float(rows[label]) == x, (label, x, rows.get(label))
            assert p.locator("#bchart").bounding_box()["height"] >= 240
            #: UX review 2026-10-09: four figures, the rest folded, the last price named
            assert list(rows) == ["Maximum buy price", "Stop", "Target", "Loss at the stop"]
            assert not p.is_visible("#btrade .bdet table") and "Size" in p.text_content("#btrade .bdet")
            assert p.evaluate("window.__oiTrade.bars.length") > 0
            #: usability lot 6: the sample's value beside the setting, from this current preview
            assert p.locator(".bmet[data-m='m.rsi'] .bnow").first.text_content().startswith("DOGE at the preview: ")
            assert not p.locator("#bout").is_visible()                         # folded under the chart
            p.click("#bchange summary")
            assert p.locator("#bout").is_visible() and "Change the plan" == p.text_content("#bchange summary")
            assert "Momentum Long" in p.text_content("#bout")
            assert p.evaluate("document.documentElement.scrollWidth") <= width
            b.close()
    finally:
        for s in servers:
            s.shutdown()


#: THE GESTURES BEFORE THIS PASS (usability mandate §1, §7.5): open the family, check, window,
#: comparison, value, « Set » — 6 for « RSI 14 above 70 on Daily », 5 for « Funding below
#: 0.01 %/h ». Recorded as the baseline; the builder that had them is gone.
BASELINE = {"rsi": 6, "funding": 5}


@pytest.mark.parametrize("width", [400, 1280])
def test_recipes_first_rsi_above_70_in_at_most_3_gestures_funding_in_2(tmp_path, width):
    """Usability lot 6 (§2.5): a preset of an unchecked metric adds the criterion with that
    preset and its default window in one gesture."""
    playwright = pytest.importorskip("playwright.sync_api")
    root, servers, url = _serve(tmp_path)
    ed.Editor(root).create("fresh", "Fresh")
    page = tmp_path / "site" / "strategies" / "fresh" / "edit" / "index.html"
    page.parent.mkdir(parents=True)
    page.write_text(builder_page.builder_page("fresh", "Fresh"))
    try:
        with playwright.sync_playwright() as pw:
            b = pw.chromium.launch()
            p = b.new_page(viewport={"width": width, "height": 900})
            p.goto(url.replace(momentum.ID, "fresh"))
            p.wait_for_selector("#bfams")
            gestures = {"rsi": 0, "funding": 0}

            def act(key, fn):
                gestures[key] += 1
                fn()

            def crits():
                return store.draft(root, "fresh")["selection"]["criteria"]

            if not p.locator(".bmet[data-m='m.rsi']").count():
                act("rsi", lambda: p.click("[data-fam='Momentum']"))
            act("rsi", lambda: p.click(".bmet[data-m='m.rsi'] [data-add-pre='3']"))          # « > 70 »
            p.wait_for_function("document.querySelector(\".bmet[data-m='m.rsi'] .bcfg\") !== null")
            assert [(c["element"], c["comparison"], c["values"], c["params"]["window"]) for c in crits()] == [
                ("m.rsi", "above", ["70"], "1D")]
            if not p.locator(".bmet[data-m='m.funding']").count():
                act("funding", lambda: p.click("[data-fam='Funding']"))
            act("funding", lambda: p.click(".bmet[data-m='m.funding'] [data-add-pre='1']"))  # « < 0.01 %/h »
            p.wait_for_function("document.querySelector(\".bmet[data-m='m.funding'] .bcfg\") !== null")
            assert ("m.funding", "below", ["0.0001"]) in [(c["element"], c["comparison"], c["values"]) for c in crits()]
            assert gestures["rsi"] <= 3 < BASELINE["rsi"] and gestures["funding"] <= 2 < BASELINE["funding"], gestures
            #: UX review 2026-10-09: a recipe for every criterion, parameters included
            if not p.locator(".bmet[data-m='m.ema_vs_ema']").count():
                p.click("[data-fam='Trend']")
            p.click(".bmet[data-m='m.ema_vs_ema'] [data-add-pre='1']")                 # « EMA 50 > 200 »
            p.wait_for_function("document.querySelector(\".bmet[data-m='m.ema_vs_ema'] .bcfg\") !== null")
            ema = [c for c in crits() if c["element"] == "m.ema_vs_ema"][0]
            assert (ema["comparison"], ema["params"]["fast"], ema["params"]["slow"]) == ("fast_above", "50", "200")
            #: the plain line shown, the definition folded; no word of the code's on the page
            p.fill("#bsearch", "divergence")
            p.wait_for_selector(".bmet[data-m='divergence'] .bhow")
            assert not p.is_visible(".bmet[data-m='divergence'] .bhow small")
            p.fill("#bsearch", "")
            body = p.inner_text("body")
            assert not any(w in body for w in ("brick", "requalify", "legacy", "Demo key", "Computed today", "Vincent")), body
            b.close()
    finally:
        for s in servers:
            s.shutdown()
