"""EACH CONDITION ITS OWN VALUES (2026-10-15, iPhone screenshot of « Pullback in a trend · Long »: the row « EMA 21
above EMA 50 » showed « EMA 50 … vs EMA 200 … »): the Conditions read a criterion's Detection and Now values by the
criterion itself — its place in the version's criteria —, never by its type, so two criteria of one type (the two EMA
crossings, the two Δ 24h bounds) each show their own. One rule for every strategy: the engine records the criterion's
place beside each verdict; a record written before reads by position, the verdicts being the enabled criteria in
order; a value no rule can attribute reads « — », never another criterion's."""
from __future__ import annotations

import copy
import json
from pathlib import Path

from openinterests.research import recommendations as recs
from openinterests.research.strategies import engine, trade_top
from tests import test_trade_page_conditions_reference as ref
from tests.test_recommendations_surfaces import rec
from tests.test_strategies_engine import copy_of_momentum, root, run  # noqa: F401
from tests.test_trade_page_signal import NOW

ROOT = Path(__file__).resolve().parents[1]
PULLBACK = json.loads((ROOT / "docs/strategies/configs/3-long-pullback-in-a-trend.json").read_text(encoding="utf-8"))
D1, C4, LAST = ref.D1, ref.C4, ref.LAST
#: the version's criteria in order: A-B-C (0), EMA 21/50 (1), EMA 50/200 (2), ADX (3), Δ 24h ≤ +12 % (4), ≥ −12 % (5)
DETECTED = [
    {"at_ms": C4, "element": "m.structure_abc", "value": "A 1.9641 · B 2.49 · C 1.9728"},
    {"at_ms": D1, "element": "m.ema_vs_ema", "value": "EMA 21 0.00402 vs EMA 50 0.00391"},
    {"at_ms": D1, "element": "m.ema_vs_ema", "value": "EMA 50 0.00391 vs EMA 200 0.00368"},
    {"at_ms": D1, "element": "m.adx", "value": "31.207"},
    {"at_ms": C4, "element": "m.change", "value": "-0.0412"},
    {"at_ms": C4, "element": "m.change", "value": "-0.0412"}]
AGAIN = [
    {"at_ms": NOW, "element": "universe", "state": "pass", "value": "13748466"},
    {"at_ms": LAST, "element": "m.structure_abc", "state": "pass", "value": "A 1.9641 · B 2.49 · C 1.9728"},
    {"at_ms": D1, "element": "m.ema_vs_ema", "state": "pass", "value": "EMA 21 0.00404 vs EMA 50 0.00392"},
    {"at_ms": D1, "element": "m.ema_vs_ema", "state": "fail", "value": "EMA 50 0.00392 vs EMA 200 0.00397"},
    {"at_ms": D1, "element": "m.adx", "state": "pass", "value": "29.85"},
    {"at_ms": LAST, "element": "m.change", "state": "pass", "value": "-0.0638"},
    {"at_ms": LAST, "element": "m.change", "state": "pass", "value": "-0.0638"}]


def _indexed(rows, first=0):
    """The engine's records from now on: each verdict with its criterion's place (the universe has none)."""
    out = []
    for i, v in enumerate(rows):
        out.append(v if v["element"] == "universe" else dict(v, criterion=i - first))
    return out


def _check(tmp_path, detected, again):
    doc = copy.deepcopy(PULLBACK)
    (tmp_path / "strategies" / doc["id"]).mkdir(parents=True)
    (tmp_path / "strategies" / doc["id"] / "v1.json").write_text(json.dumps(doc))
    f = recs.as_fiche(rec("ZRO", close="2026-10-13T12:00:00.000Z", stop="1.9727",
                          target={"price": "2.575", "kind": "weekly swing high"}, valid_until="2026-10-15T12:00:00.000Z",
                          valid_until_ms=1792065600000, verdicts=detected), now_ms=NOW)
    f["strategy"] = {"id": doc["id"], "name": doc["name"], "version": 1}
    (tmp_path / "recommendations").mkdir(exist_ok=True)
    (tmp_path / "recommendations" / "now.json").write_text(json.dumps({"close_ms": LAST, "recs": {f["plan_id"]: again}}))
    capture = {"t_ms": NOW, "ctx": {"ZRO": ref.CTX}, "prev_day": {"ZRO": "2.33"}}
    tops = trade_top.tops(tmp_path, [f], now_ms=NOW, capture=capture)
    return [(r["label"], r["rule"], r["detection"], r["now"], r["state"]) for r in tops[f["plan_id"]]["check"]["rows"]]


#: THE RULE NAMED ONCE, ONE FIGURE A COLUMN (designer review, 2026-10-18): the fast EMA's gap to the slow one —
#: 0.00402 / 0.00391 − 1 = +2.8 %
WANT = [("EMA D", "21 > 50", "+2.8 %", "+3.1 %", "pass"),
        ("EMA D", "50 > 200", "+6.3 %", "−1.3 %", "fail"),
        ("ADX D", "≤ 20", "31.2", "29.8", "pass"),
        ("Δ 24h", "> +12 %", "−4.1 %", "−6.4 %", "pass"),
        ("Δ 24h", "< −12 %", "−4.1 %", "−6.4 %", "pass")]


def test_each_ema_crossing_shows_its_own_values_from_the_criterion_s_place(tmp_path):
    assert _check(tmp_path, _indexed(DETECTED), _indexed(AGAIN, first=1)) == WANT


def test_a_record_written_before_reads_by_position(tmp_path):
    assert _check(tmp_path, DETECTED, AGAIN) == WANT


def test_a_value_no_rule_attributes_is_a_dash_never_another_criterion_s(tmp_path):
    #: one EMA verdict missing: the two EMA rows cannot be told apart — neither borrows the other's value
    rows = _check(tmp_path, [v for i, v in enumerate(DETECTED) if i != 1], [v for i, v in enumerate(AGAIN) if i != 2])
    assert [r[2:4] for r in rows[:2]] == [("—", "—"), ("—", "—")]
    #: the one ADX criterion keeps its values; the two Δ 24h bounds, of one type too, read « — » as well
    assert rows[2] == WANT[2] and [r[2:4] for r in rows[3:]] == [("—", "—"), ("—", "—")]


def test_the_engine_records_each_verdict_s_criterion(root):  # noqa: F811
    crits = copy_of_momentum(root)["selection"]["criteria"]
    run(root)
    [r] = engine.recommendations(root)
    assert r["verdicts"] and all(crits[v["criterion"]]["element"] == v["element"] for v in r["verdicts"])
    rows = json.loads((root / engine.DIR / engine.NOW_FILE).read_text())["recs"][r["id"]]
    assert "criterion" not in rows[0] and all(crits[v["criterion"]]["element"] == v["element"] for v in rows[1:])
