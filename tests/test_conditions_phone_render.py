"""THE CONDITIONS BLOCK ON A PHONE, AND THE PRICE LINE APART FROM THE STOP (Vincent, 2026-10-15, iPhone screenshot on
production 13356c9a): a version with roles — the « Pullback in a trend · Long » configuration's own rules (EMA 21/50
and 50/200 Daily in Context, ADX D and both Δ 24h bounds in « Abstains when ») — on the ZRO scene, rendered by a
headless browser from 320 to 430 px, the trade page to decide and the position's page:

- the page never scrolls sideways, the Conditions box holds every cell;
- a label never overlaps its values: each cell holds its own text, a label wraps by words, in three lines at most;
- the chart's live price line is its own colour, never the stop's red nor the Target's green.

`SHOTS=<dir>` also writes each page at 400 and 1280 px."""
from __future__ import annotations

import copy
import gzip
import json
import random
from decimal import Decimal as D
from pathlib import Path

import pytest

from openinterests.ideas import recommendations as recs
from openinterests.market import capture as cap
from openinterests.market import chart
from openinterests.app import trade_view
from openinterests.execution import trader
from openinterests.app import market_page as market, ui
from openinterests.ideas.strategies import trade_top
from tests import test_trade_page_conditions_reference as ref
from tests.test_recommendations_surfaces import rec
from tests.test_trade_page_signal import H4, NOW

pytestmark = pytest.mark.render
ROOT = Path(__file__).resolve().parents[1]
PULLBACK = json.loads((ROOT / "docs/strategies/configs/3-long-pullback-in-a-trend.json").read_text(encoding="utf-8"))
D1, C4, LAST = ref.D1, ref.C4, ref.LAST
#: EACH VERDICT WITH ITS CRITERION'S PLACE, as the engine records it since #981 (2026-10-15): the version's criteria
#: in order — A-B-C (0), EMA 21/50 (1), EMA 50/200 (2), ADX (3), Δ 24h ≤ (4), Δ 24h ≥ (5); a verdict without its place
#: whose type the version holds twice is attributed to no row (`trade_top.by_criterion`)
DETECTED = [
    {"at_ms": C4, "element": "m.structure_abc", "label": "Pullback in an uptrend (A–B–C)",
     "value": "A 1.9641 · B 2.49 · C 1.9728", "criterion": 0},
    {"at_ms": D1, "element": "m.ema_vs_ema", "label": "EMA", "value": "EMA 50 0.00391 vs EMA 200 0.00368",
     "criterion": 2},
    {"at_ms": D1, "element": "m.adx", "label": "ADX", "value": "31.207", "criterion": 3},
    {"at_ms": C4, "element": "m.change", "label": "Δ 24h", "value": "-0.0412", "criterion": 4}]
AGAIN = [
    {"at_ms": D1, "element": "m.ema_vs_ema", "state": "pass", "value": "EMA 50 0.00392 vs EMA 200 0.00367",
     "criterion": 2},
    {"at_ms": D1, "element": "m.adx", "state": "pass", "value": "29.85", "criterion": 3},
    {"at_ms": LAST, "element": "m.change", "state": "pass", "value": "-0.0638", "criterion": 4}]
HELD = {"size": D("40"), "entry": D("2.031"), "pnl": D("-1.24"), "value": D("80"), "liq": D("1.62"),
        "leverage": 5, "cross": False, "funding": D("0"), "margin": D("16")}


def bars():
    """130 kept 4h candles around 2.0, the last one down (its colour the default price line's: red)."""
    rnd, c, out = random.Random(7), 2.0, []
    for i in range(130):
        o = c
        c = max(1.9, min(2.15, o + rnd.uniform(-0.03, 0.03)))
        if i == 129:
            c = o - 0.02
        out.append({"t": LAST - (130 - i) * H4, "o": f"{o:.4f}", "h": f"{max(o, c) + 0.01:.4f}",
                    "l": f"{min(o, c) - 0.01:.4f}", "c": f"{c:.4f}"})
    return out


def scene(root, *, open_=False, closed=False) -> str:
    """The trade page to decide (or, `open_`, the position's page; `closed`, a closed trade's Conditions) of a
    « Pullback in a trend · Long » recommendation on ZRO, its Conditions read again at the last close."""
    doc = copy.deepcopy(PULLBACK)
    (root / "strategies" / doc["id"]).mkdir(parents=True)
    (root / "strategies" / doc["id"] / "v1.json").write_text(json.dumps(doc))
    chart.save_candles(root, {"ZRO": bars()}, close_ms=LAST)
    f = recs.as_fiche(rec("ZRO", close="2026-10-13T12:00:00.000Z", stop="1.9727",
                          target={"price": "2.575", "kind": "weekly swing high"}, valid_until="2026-10-15T12:00:00.000Z",
                          valid_until_ms=1792065600000, verdicts=DETECTED), now_ms=NOW)
    f["strategy"] = {"id": doc["id"], "name": doc["name"], "version": 1}
    #: a card number (Vincent, 2026-10-16: NO MARKET PAGE) — the content `plan_view` builds does not read it
    f["approval"] = {"intention_id": "z", "number": 1}
    if open_:
        f["execution"] = dict(f["execution"], state="declared",
                              declared={"entry_price": "2.031", "size": "40", "at": "2026-10-13T12:40:00.000Z"})
        f["approval"] = {"intention_id": "x", "number": 81}
        f["status"] = "active"
        #: the stop and the Target sale resting on Testnet: the position's chart draws both lines
        journal = trader.paths(root)["journal"]
        journal.parent.mkdir(parents=True, exist_ok=True)
        t = NOW // 1000 - 3000
        journal.write_text("".join(json.dumps(e) + "\n" for e in (
            {"event": "target", "coin": "ZRO", "cloid": "s", "boundary": 81001, "intent": "protect", "qty": "40", "t": t},
            {"event": "ack", "coin": "ZRO", "cloid": "s", "oid": 1, "t": t},
            {"event": "stop", "coin": "ZRO", "cloid": "s", "trigger_px": "1.9727", "t": t},
            {"event": "target", "coin": "ZRO", "cloid": "p", "boundary": 81500, "intent": "take_profit", "qty": "40",
             "t": t},
            {"event": "ack", "coin": "ZRO", "cloid": "p", "oid": 2, "t": t})))
    (root / "recommendations").mkdir(exist_ok=True)
    (root / "recommendations" / "now.json").write_text(json.dumps({"close_ms": LAST, "recs": {f["plan_id"]: AGAIN}}))
    for at, oi in ((NOW - cap.D_MINUS_3_MS, "38342693"), (NOW - cap.D_MINUS_1_MS, "38800000")):
        path = root / f"{cap.PREFIX}{cap._day(at)}{cap.SUFFIX}"
        with gzip.open(path, "at") as out:
            out.write(json.dumps({"t_ms": at, "ctx": {"ZRO": [oi] + ref.CTX[1:]}}) + "\n")
    capture = {"t_ms": NOW, "ctx": {"ZRO": ref.CTX}, "prev_day": {"ZRO": "2.33"}}
    tops = trade_top.tops(root, [f], now_ms=NOW, capture=capture)
    if closed:
        #: a closed trade's Conditions: Detection alone, the same block in its two-column form
        return ui.shell("ZRO trade", "Journal", '<div class="v6">' + trade_view.conditions(
            tops[f["plan_id"]]["check"], closed=True) + "</div>", tabs=False)
    return market.pages([f], root=root, capture=capture, marks={"ZRO": D("2.0462")}, scan=None, now_ms=NOW,
                        tops=tops, held={"ZRO": HELD} if open_ else None)[ui.file_of(ui.page_href(f))]


def test_the_scene_carries_the_rows_that_broke_on_a_phone(tmp_path):
    page = scene(tmp_path)
    #: the EMA row named once, its value one figure since the designer review (2026-10-18): 0.00391 / 0.00368 − 1
    assert "EMA D · 50 &gt; 200" in page and "+6.3%" in page and "ADX D · ≤ 20" in page
    assert page.count("Δ 24h · ") == 2 and ">Abstains when<" in page and ">Context<" in page
