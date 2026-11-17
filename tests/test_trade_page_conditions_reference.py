"""THE CONDITIONS BLOCK, PINNED (Vincent, 2026-10-14, « oui c'est tout bon »): a recommendation of Momentum Breakout
Swing's version 6 — its real rules — on ZRO, the trade page to decide: the Conditions read again at the last close,
the relative strength in two rows (« vs BTC », « vs ETH », each its gap in points), one condition failing now (the
open interest under its level of 72 h before). The scene's values are ZRO's of 13 Oct 2026 on the production copy."""
from __future__ import annotations

import gzip
import json
import re
from decimal import Decimal as D

from openinterests.research import recommendations as recs
from openinterests.market import capture as cap
from openinterests.research.momentum_breakout import market, ui
from openinterests.research.strategies import trade_top
from tests.test_parcours_common import pinned
from tests.test_recommendations_surfaces import rec
from tests.test_trade_page_signal import H4, NOW
from tests.test_trade_page_v6 import text

#: MOMENTUM BREAKOUT SWING v6's rules, as the store holds them
V6 = {"selection": {"universe": {"markets": "all", "notional_24h_floor": "5000000"}, "criteria": [
    {"comparison": "closes_above", "element": "daily.close_vs_ema", "params": {"n": "50"}, "values": []},
    {"comparison": "between", "element": "daily.rsi", "params": {"n": "14"}, "values": ["55", "75"]},
    {"comparison": "above", "element": "daily.adx", "params": {"n": "14"}, "values": ["22"]},
    {"comparison": "outperforms", "element": "daily.relative_strength_7d", "params": {"vs": "BTC or ETH"}, "values": []},
    {"comparison": "confirmed", "element": "4h.structure_abc", "params": {}, "values": []},
    {"comparison": "at_most", "element": "4h.change_24h", "params": {}, "values": ["0.30"]},
    {"comparison": "at_most", "element": "4h.change_7d", "params": {}, "values": ["0.60"]},
    {"comparison": "rising", "element": "ctx.oi_vs_72h", "params": {}, "values": []},
    {"comparison": "below", "element": "ctx.funding", "params": {}, "values": ["0.0001"]}]}}
D1, C4 = 1791849600000, 1791892800000                   # the Daily and the 4h candles judged at detection
DETECTED = [
    {"at_ms": D1, "element": "daily.close_vs_ema", "label": "Trend", "value": "2.0719 vs 1.50804"},
    {"at_ms": D1, "element": "daily.rsi", "label": "RSI 14", "value": "65.5674743729884638776805689"},
    {"at_ms": D1, "element": "daily.adx", "label": "ADX 14", "value": "51.891176882153049612699090"},
    {"at_ms": D1, "element": "daily.relative_strength_7d", "label": "Strength", "value": "BTC · ETH",
     "gaps": {"BTC": "+0.1", "ETH": "+5.2"}},
    {"at_ms": C4, "element": "4h.structure_abc", "label": "Pullback in an uptrend (A–B–C)",
     "value": "A 1.9641 · B 2.49 · C 1.9728"},
    {"at_ms": C4, "element": "4h.change_24h", "label": "24h change", "value": "-0.1380312539488648329893433301"},
    {"at_ms": C4, "element": "4h.change_7d", "label": "7-day change", "value": "-0.0547806004618937644341801386"},
    {"at_ms": C4, "element": "ctx.oi_vs_72h", "label": "Open interest", "value": "41715820.8 vs 38342693.0"},
    {"at_ms": C4, "element": "ctx.funding", "label": "Funding", "value": "0.0000125"}]
LAST = NOW // H4 * H4
AGAIN = [
    {"at_ms": D1, "element": "daily.close_vs_ema", "state": "pass", "value": "2.0719 vs 1.50804"},
    {"at_ms": D1, "element": "daily.rsi", "state": "pass", "value": "65.56747437298846387768056893"},
    {"at_ms": D1, "element": "daily.adx", "state": "pass", "value": "51.89117688215304961269909052"},
    {"at_ms": D1, "element": "daily.relative_strength_7d", "state": "pass", "value": "BTC · ETH",
     "gaps": {"BTC": "+0.1", "ETH": "+5.2"}},
    {"at_ms": LAST, "element": "4h.structure_abc", "state": "pass", "value": "A 1.9641 · B 2.49 · C 1.9728"},
    {"at_ms": LAST, "element": "4h.change_24h", "state": "pass", "value": "-0.1224976799681824207874850855"},
    {"at_ms": LAST, "element": "4h.change_7d", "state": "pass", "value": "-0.1185244373418564389399387402"}]
CTX = ["37000000", "2.0248", "2.0462", "-0.0000086887", "13748466"]


def _scene(root):
    (root / "strategies" / "momentum-breakout-swing").mkdir(parents=True)
    (root / "strategies" / "momentum-breakout-swing" / "v6.json").write_text(json.dumps(V6))
    f = recs.as_fiche(rec("ZRO", close="2026-10-13T12:00:00.000Z", stop="1.9727",
                          target={"price": "2.575", "kind": "weekly swing high"}, valid_until="2026-10-15T12:00:00.000Z", valid_until_ms=1792065600000,
                          verdicts=DETECTED), now_ms=NOW)
    f["strategy"] = {"id": "momentum-breakout-swing", "name": "Momentum Breakout Swing", "version": 6}
    #: a card number (Vincent, 2026-10-16: NO MARKET PAGE) — the content `plan_view` builds does not read it
    f["approval"] = {"intention_id": "z", "number": 1}
    (root / "recommendations").mkdir(exist_ok=True)
    (root / "recommendations" / "now.json").write_text(json.dumps({"close_ms": LAST, "recs": {f["plan_id"]: AGAIN}}))
    #: the open interest 72 h and 24 h before, as the captures hold it
    for at, oi in ((NOW - cap.D_MINUS_3_MS, "38342693"), (NOW - cap.D_MINUS_1_MS, "38800000")):
        path = root / f"{cap.PREFIX}{cap._day(at)}{cap.SUFFIX}"
        with gzip.open(path, "at") as out:
            out.write(json.dumps({"t_ms": at, "ctx": {"ZRO": [oi] + CTX[1:]}}) + "\n")
    capture = {"t_ms": NOW, "ctx": {"ZRO": CTX}, "prev_day": {"ZRO": "2.33"}}
    tops = trade_top.tops(root, [f], now_ms=NOW, capture=capture)
    return market.pages([f], root=root, capture=capture, marks={"ZRO": D("2.0462")}, scan=None, now_ms=NOW,
                        tops=tops)[ui.file_of(ui.trade_href(f["instrument"], 1))]


def test_the_conditions_of_momentum_v6_the_strength_in_two_rows_one_failing(tmp_path):
    page = _scene(tmp_path)
    t = text(page)
    cond = t[t.index("Conditions"):]
    assert cond[:3] == ["Conditions", "Detection", "Now · 15:40"]
    assert "Strength 7d · vs BTC" in cond and "Strength 7d · vs ETH" in cond
    assert cond[cond.index("Strength 7d · vs BTC") + 1:cond.index("Strength 7d · vs BTC") + 3] == ["+0.1 pts", "+0.1 pts"]
    assert cond[cond.index("Strength 7d · vs ETH") + 1:cond.index("Strength 7d · vs ETH") + 3] == ["+5.2 pts", "+5.2 pts"]
    assert re.findall(r'<span class="v now fail">([^<]*)</span>', page) == ["−3.5%"]          # one failing: the OI
    pinned("rec-trade-page-conditions.html", page, "web")
