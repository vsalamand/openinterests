"""THE ASSET PAGE'S VALIDATED STATES, PINNED (manual trade process mandate, revision 7 §0sexies: UX-M2 validated by
Vincent, « ok validé », 2026-11-02): a preparation, its Confirm, its limit on the book, its position, a closed trade in
History — rendered by the desk from the manual trade's scene, each by its sha256 in
`tests/fixtures/manual/web/VALIDATED.json`. A visible change changes a hash and waits for Vincent's validation."""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

from tests.test_asset_page import _confirmed, scene
from tests.test_parcours_common import pinned
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam

HERE = Path(__file__).parent / "fixtures" / "manual" / "web"


def states(tmp_path) -> dict:
    s = scene(tmp_path)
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
    out["asset-history"] = s.desk.asset_page("avax", None, "1")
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
    tab = page[page.index('<div class="ptab" style="--n:6">'):]
    assert [re.sub(r"<[^>]+>", "", x) for x in re.findall(r'<span class="th">(.*?)</span>', tab)][:6] == [
        "Size", "Value", "Entry → Mark", "P&amp;L (ROE %)", "Liq. price", "Stop · Target"]
    assert "$10.000 · $12.000" in tab and re.search(r'data-kind="held"[^>]*data-lev="10"', page)
