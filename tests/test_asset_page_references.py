"""THE ASSET PAGE'S VALIDATED STATES, PINNED (manual trade process mandate, revision 7 §0sexies: UX-M2 validated by
Vincent, « ok validé », 2026-11-02): a preparation, its Confirm, its limit on the book, its position, a closed trade in
History — rendered by the desk from the manual trade's scene, each by its sha256 in
`tests/fixtures/manual/web/VALIDATED.json`. A visible change changes a hash and waits for Vincent's validation."""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

from tests.test_asset_page import _confirmed, kept_closed, scene
from tests.test_parcours_common import pinned
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam

HERE = Path(__file__).parent / "fixtures" / "manual" / "web"


def states(tmp_path) -> dict:
    """Each page with its Markets column ready (`asset_pane` read first, as a page within the same minute): the state
    Vincent validated. The column's place blurred until it is read is the browser's (`test_asset_pane_async.py`)."""
    s = scene(tmp_path)
    page = s.desk.asset_page
    s.desk.asset_page = lambda slug, origin=None, *a: (s.desk.asset_pane(slug.upper(), origin), page(slug, origin, *a))[1]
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


def test_each_state_reads_as_its_validated_reference(tmp_path, sdk_types):
    for name, text in states(tmp_path).items():
        #: A QUOTE'S IDENTIFIER IS DRAWN AT RANDOM, nothing shown: pinned as a placeholder
        pinned(f"{name}.html", re.sub(r'data-quote="[0-9a-f]{32}"', 'data-quote="QUOTE"', text), "../manual/web")


def test_no_state_changes_without_vincent_s_validation():
    manifest = json.loads((HERE / "VALIDATED.json").read_text())
    got = {p.stem: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(HERE.glob("*.html"))}
    assert manifest.get("validated") and got == manifest["states"], "an asset page changed without Vincent's validation"


def test_the_position_tab_reads_portfolio_s_columns_and_the_live_roe_its_leverage(tmp_path, sdk_types):
    """One position, one reading (Vincent, 2026-11-10): on a desktop the asset's Position tab has the columns of its
    row in Portfolio, its Stop · Target as they stand; the live ROE is given its leverage — the trade block's facts
    hold it, never `held` (it read none, the percent never followed the price)."""
    page = states(tmp_path)["asset-position"]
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
    from openinterests.research.momentum_breakout import asset_page

    def tab(lev, liq):
        state = {"coin": "AVAX", "held": {"rows": [["P&L", "+$1.00", "", "", ""]],
                                          "held": {"entry": "10", "size": "1", "value": "11", "liq": liq, "risk": "1"},
                                          "block": {"leverage": lev, "stop": "9", "target": "12", "mark": "11"}}}
        html = asset_page.position_tab(state)
        return re.findall(r'<span class="td ">(.*?)</span>(?=<span class="td|</div>)', html)[4]
    assert "oi-sk" in tab(None, None) and tab(10, "8.5") == "$8.5000" and tab(10, None) == "—"
