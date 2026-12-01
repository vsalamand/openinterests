"""THE ASSET PAGE'S VALIDATED STATES, PINNED (manual trade process mandate, revision 7 §0sexies: UX-M2 validated by
Vincent, « ok validé », 2026-11-02): a preparation, its Confirm, its limit on the book, its position, a closed trade in
History — rendered by the desk from the manual trade's scene, each by its sha256 in
`tests/fixtures/manual/web/VALIDATED.json`. A visible change changes a hash and waits for Vincent's validation.

Each page as the desk's route serves it, for nobody (plan A3, lot 3), and beside it what its account's view and its
Markets column answer then (`<state>.part.json`): what the proof tool serves the page (`scripts/capture_screens.py
refs`), shot once the page has filled itself."""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

from openinterests.account import files as af
from tests.test_asset_page import _confirmed, kept_closed, scene
from tests.test_parcours_common import pinned
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam

HERE = Path(__file__).parent / "fixtures" / "manual" / "web"


#: A QUOTE'S IDENTIFIER IS DRAWN AT RANDOM, nothing shown: pinned as a placeholder
QUOTE = re.compile(r'data-quote=(\\?)"[0-9a-f]{32}(\\?)"')


def served(s, slug, origin=None, trade=None, idea=None, closed=None) -> tuple:
    """`(the page for nobody, its double)`: the page as the desk's route serves it, and what its account's view and its
    Markets column answer then — the view asked as the page asks it (its ideas, the closed trade it names)."""
    with af.common():
        page = type(s.desk).asset_page(s.desk, slug, origin, trade, idea, closed)
    view = s.desk.asset_view(s.desk.coin_of(slug), closed=closed, trade=trade, idea=idea, ideas=True)
    return page, {"/api/asset/view": view, "/api/asset/pane": s.desk.asset_pane(slug, origin)}


def states(tmp_path) -> dict:
    """Each state Vincent validated: `{state: (the page for nobody, its double)}` — the page fills itself from the
    double in the browser (`tests/test_asset_page_fill.py`; `capture_screens.py refs`, the pixel proof)."""
    s = scene(tmp_path)
    s.desk.asset_page = lambda slug, origin=None, *a: served(s, slug, origin, *a)
    out = {"asset-empty": s.desk.asset_page("avax", "0")}
    s.desk.prepare("AVAX", {"kind": "limit", "entry": "10.2", "stop": "10", "target": "12"})
    out["asset-prepared"] = s.desk.asset_page("avax", "0")
    st = s.desk.approve_asset("AVAX")["state"]
    out["asset-confirm"] = s.desk.asset_page("avax", "0")
    assert s.desk.press(st["plan_id"], "confirm", quote_at=st["quote"]["id"])["ok"]
    s.tn.cycle(dt=2)
    s.tn.cycle()
    out["asset-order-on-the-book"] = s.desk.asset_page("avax", "0")
    s.fill_at("10.2")
    out["asset-position"] = s.desk.asset_page("avax")
    s.fill_at("12.1")
    #: THE CLOSED TRADE AS PORTFOLIO KEEPS IT (D2, 2026-11-13): History reads the account's fills, opened by its close
    at = kept_closed(s)
    out["asset-history"] = s.desk.asset_page("avax", None, None, None, str(at))
    return out


def signal_states(tmp_path) -> dict:
    """A TRADE SIGNAL ON THE ASSET'S PAGE (W1, validated mockups; Vincent's delegation of 2026-12-01: « … les écrans du
    Copy trade, à leur tête revue, dans le respect de R8 »): a Watching under its level, then — the close broke it, the
    pass confirmed it — its Ready in its zone, « Copy trade » offered."""
    from tests import signal_scene as sc
    s = scene(tmp_path, mark="9.9")
    s.desk.asset_page = lambda slug, origin=None, *a: served(s, slug, origin, *a)
    now = s.now_ms()
    sc.write(s.root, now, state="watching")
    sc.chart(s.root, now, broke=False, close="9.9")
    out = {"asset-signal-watching": s.desk.asset_page("avax", "0")}
    sr = scene(tmp_path / "ready")
    sr.desk.asset_page = lambda slug, origin=None, *a: served(sr, slug, origin, *a)
    sc.write(sr.root, now)
    sc.chart(sr.root, now)
    out["asset-signal-ready"] = sr.desk.asset_page("avax", "0")
    return out


def test_each_signal_state_reads_as_its_validated_reference(tmp_path, sdk_types):
    for name, (text, double) in signal_states(tmp_path).items():
        pinned(f"{name}.html", QUOTE.sub(r'data-quote=\1"QUOTE\2"', text), "../manual/web")
        said = json.dumps(double, indent=1, sort_keys=True, ensure_ascii=False) + "\n"
        said = re.sub(r'"id": "[0-9a-f]{32}"', '"id": "QUOTE"', QUOTE.sub(r'data-quote=\1"QUOTE\2"', said))
        pinned(f"{name}.part.json", said, "../manual/web")


def test_each_state_reads_as_its_validated_reference(tmp_path, sdk_types):
    for name, (text, double) in states(tmp_path).items():
        pinned(f"{name}.html", QUOTE.sub(r'data-quote=\1"QUOTE\2"', text), "../manual/web")
        said = json.dumps(double, indent=1, sort_keys=True, ensure_ascii=False) + "\n"
        said = re.sub(r'"id": "[0-9a-f]{32}"', '"id": "QUOTE"', QUOTE.sub(r'data-quote=\1"QUOTE\2"', said))
        pinned(f"{name}.part.json", said, "../manual/web")


def test_no_state_changes_without_vincent_s_validation():
    manifest = json.loads((HERE / "VALIDATED.json").read_text())
    got = {p.stem: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(HERE.glob("*.html"))}
    assert manifest.get("validated") and got == manifest["states"], "an asset page changed without Vincent's validation"


def test_the_position_tab_reads_portfolio_s_columns_and_the_live_roe_its_leverage(tmp_path, sdk_types):
    """One position, one reading (Vincent, 2026-11-10): on a desktop the asset's Position tab has the columns of its
    row in Portfolio, its Stop · Target as they stand; the live ROE is given its leverage — the trade block's facts
    hold it, never `held` (it read none, the percent never followed the price)."""
    #: THE TAB AS THE ACCOUNT'S VIEW FILLS IT (plan A3, lot 3)
    page = states(tmp_path)["asset-position"][1]["/api/asset/view"]["panes"]["Positions"]
    i = page.index('<div class="ptab" data-net="test" data-coin="AVAX" data-kind="held"')
    tab = page[i:]
    #: its figures follow the price, as the panel's (independent review of #1280)
    assert 'data-lev="10"' in tab[:tab.index(">")]
    assert [re.sub(r"<[^>]+>", "", x) for x in re.findall(r'<span class="th">(.*?)</span>', tab)][:6] == [
        "Size", "Value", "Entry → Mark", "P&amp;L (ROE %)", "Liq. price", "Stop · Target"]
    assert "$10.000 · $12.000" in re.sub(r"<[^>]+>", "", tab) and re.search(r'data-kind="held"[^>]*data-lev="10"', page)


def test_the_position_tab_s_liquidation_loads_while_hyperliquid_is_not_read():
    """Independent review of #1280: Hyperliquid not read (no leverage read with it), Liq. price loads — « — » says
    Hyperliquid states none. Read, its price; read and none stated, « — »."""
    from openinterests.app import asset_page

    def tab(lev, liq):
        state = {"coin": "AVAX", "held": {"rows": [["P&L", "+$1.00", "", "", ""]],
                                          "held": {"entry": "10", "size": "1", "value": "11", "liq": liq, "risk": "1"},
                                          "block": {"leverage": lev, "stop": "9", "target": "12", "mark": "11"}}}
        html = asset_page.position_tab(state)
        return re.findall(r'<span class="td ">(.*?)</span>(?=<span class="td|</div>)', html)[4]
    assert "oi-sk" in tab(None, None) and tab(10, "8.5") == "$8.5000" and tab(10, None) == "—"
