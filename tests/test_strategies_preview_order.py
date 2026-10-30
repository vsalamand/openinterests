"""THE BUILDER PREVIEW AT THE ORDER ITS ENTRY PLACES (Playbook preview, 2026-10-28 — a strategy « limit 1 % under the
close » previewed at its at-once maximum buy price): at once, unchanged; a limit at the engine's own price
(`engine.entry_order`) — at B, N % from the close, on the key level crossed —, its size, loss, risk-reward and verdict
at that price, its Target in R from it (option b, Vincent 2026-10-30); a limit not beyond the stop, no plan, said in a trader's words. On frozen scenes:
the arming scene's AVAX Daily A–B–C (`test_strategies_arming`), its key level of `test_key_level`, and its mirror
for a Short."""
from __future__ import annotations

from decimal import Decimal as D

import pytest

from openinterests.research.strategies import evaluate as ev, plan_chart, preview as pv
from tests.test_prepared_entry_version import _a_version
from tests.test_strategies_abc_any_unit import HAND, T0, series
from tests.test_strategies_arming import CONF, DAY, _k, b_doc, daily, hourly, reading
from tests.test_strategies_configuration import crit, version

CAPITAL = {"reference": {"amount": "500", "at": "2026-09-01T00:00:00.000Z"}, "account": None}


def _row(d, r):
    def read(coin, interval, start, end, pacer=None):
        return daily()
    return pv._armed_row(d, "AVAX", r, ctx={"sizes": {"AVAX": 2}}, capital=CAPITAL, read=read,
                         now_ms=r.closed_at_ms + 120_000, pacer=None, chart=None)


def _at_once():
    d = _a_version(None)
    d["result"]["composition"]["entry"].pop("order")
    return d


def _rows(x) -> dict:
    return {k: (v, how) for k, v, how in x["plan_rows"]}


def test_at_once_is_unchanged():
    """The immediate entry, as before this change: its maximum buy price, its size and loss there."""
    x = _row(_at_once(), reading(CONF))
    got = _rows(x)
    assert x["armed"]["state"] == "entry" and "Limit" not in got
    assert got["Maximum buy price"] == ("11.211", "the worst allowed entry price")
    assert (got["Stop"][0], got["Target"], got["Risk-reward"]) == ("8.9999", ("15.633", "2 R"), ("2.0 R", "at the worst allowed entry price"))
    assert got["Size"] == ("2.26", "AVAX · at the worst allowed entry price")
    assert got["Loss at the stop"][0] == "$5.00"
    assert (x["chart"]["entry"], x["chart"]["entry_label"]) == (11.211, "Maximum buy price")


@pytest.mark.parametrize("order, limit, words", [
    ({"kind": "limit", "price": "under_close", "pct": "0.02"}, "10.878", "2 % under the close"),     # 11.1 × 0.98
    ({"kind": "limit", "price": "at_b"}, "12", "at B"),                                             # the structure's B
])
def test_a_long_limit_at_confirm_is_previewed_at_its_price(order, limit, words):
    x = _row(_a_version(order), reading(CONF))
    got = _rows(x)
    assert got["Limit"] == (limit, words) and "Maximum buy price" not in got
    px, stop, tp = D(limit), D(got["Stop"][0]), D(got["Target"][0])
    size = D(got["Size"][0])
    #: THE SIZE, THE LOSS AT THAT PRICE — and its Target 2 R FROM IT (option b, Vincent 2026-10-30): 2 R at the limit
    assert size == (D("500") * D("0.01") / (px - stop)).quantize(D("0.01"), rounding="ROUND_DOWN")
    assert got["Loss at the stop"][0] == f"${(size * (px - stop)).quantize(D('0.01'), rounding='ROUND_HALF_UP')}"
    assert tp == (px + 2 * (px - stop)).quantize(D("0.001")) and got["Target"][1] == "2 R"
    assert got["Risk-reward"] == ("2.0 R", "at the limit") and got["Size"][1] == "AVAX · at the limit"
    #: THE CHART DRAWS THE SAME PRICE, NAMED « Limit »; ITS UNIT AS THE PAGE WRITES IT
    assert (x["chart"]["entry"], x["chart"]["entry_label"]) == (float(limit), "Limit")
    assert x["chart"]["title"].startswith("AVAX · Daily · ")


def test_a_long_limit_under_its_stop_has_no_plan():
    x = _row(_a_version({"kind": "limit", "price": "under_close", "pct": "0.2"}), reading(CONF))   # 11.1 × 0.8 = 8.88
    assert x["plan_rows"] == [["No plan", "", "Limit 8.88 is under the stop 8.9999"]] and "chart" not in x


def test_a_limit_on_the_key_level_crossed(monkeypatch):
    from openinterests.research.strategies import levels as lv
    from tests.test_key_level import key_doc, refs, with_closes
    from tests.test_prepared_entry_identifiable_levels import reading as arming_reading
    monkeypatch.setattr(lv, "key_references", refs((11.2, "Weekly", "prev_high")))
    x = _row(key_doc(), arming_reading(CONF, h=with_closes(CONF, "11.0", "11.3")))
    got = _rows(x)
    assert x["armed"]["state"] == "entry" and got["Limit"] == ("11.2", "on the level")
    assert got["Risk-reward"][1] == "at the limit" and x["chart"]["entry"] == 11.2


#: THE SHORT'S SCENE: the hand's A–B–C mirrored (20 − price), its last close 10.4 → 9.6 — C′ 11.0, B′ 8.0
SHORT_HAND = HAND[:-1] + [(11.3, 9.8, 10.4)]


def _short_daily() -> list:
    flat = [_k(T0 - i * DAY, 10.5, 9.5, 10) for i in range(60, 0, -1)]           # symmetric: its own mirror
    out = flat + series(DAY, rows=SHORT_HAND, mirror=True)
    return out + [_k(out[-1]["t"] + DAY, 99, 1, 50)]


def _short(order):
    d = version([crit("m.structure_abc_short", "1D", "setup")], {
        "direction": "short", "configuration": {"kind": "structure", "timeframe": "Daily", "invalidation": []},
        "entry": {"kind": "confirmation", "max_over": "0.01", "order": order}, "stop": {"kind": "c"},
        "target": {"kind": "r_multiple", "r": "2"}, "validity": {"kind": "candles", "n": "6"},
        "after_fill": {"kind": "time_exit", "n": "12"}})
    r = ev.Reading(coin="AVAX", signal_candle_ms=CONF // ev.H4 * ev.H4 - ev.H4, at_ms=CONF + 60_000, closed_at_ms=CONF,
                   daily=_short_daily(), four_hours="4h candles not read", candles={"1h": hourly(CONF)},
                   ctx={"day_notional": "1e9", "funding": "0", "oi_now": "1", "mark": "9.6"})
    return pv._armed_row(d, "AVAX", r, ctx={"sizes": {"AVAX": 2}}, capital=CAPITAL, read=lambda *a, **k: _short_daily(),
                         now_ms=CONF + 120_000, pacer=None, chart=None)


def test_a_short_limit_above_the_close_is_previewed_at_its_price():
    x = _short({"kind": "limit", "price": "under_close", "pct": "0.02"})
    got = _rows(x)
    assert x["armed"]["state"] == "entry" and got["Limit"] == ("9.792", "2 % above the close")     # 9.6 × 1.02
    px, stop, tp, size = D("9.792"), D(got["Stop"][0]), D(got["Target"][0]), D(got["Size"][0])
    assert stop == D("11.001") and size == (D("5") / (stop - px)).quantize(D("0.01"), rounding="ROUND_DOWN")
    assert tp == D("7.374") and got["Risk-reward"] == ("2.0 R", "at the limit")        # 9.792 − 2 × (11.001 − 9.792)
    assert (x["chart"]["entry"], x["chart"]["entry_label"]) == (9.792, "Limit")


def test_a_short_limit_above_its_stop_has_no_plan():
    x = _short({"kind": "limit", "price": "under_close", "pct": "0.2"})                          # 9.6 × 1.2 = 11.52
    assert x["plan_rows"] == [["No plan", "", "Limit 11.52 is above the stop 11.001"]] and "chart" not in x


def test_the_plan_title_says_its_unit_as_the_page_does():
    plan = {"entry_tf": "4h", "signal_close_ms": 0, "initial_stop": "1", "target": {"price": "3", "kind": "2 R"},
            "worst_entry": "2", "direction": "long"}
    assert plan_chart.payload(plan, [], coin="BTC")["title"].startswith("BTC · 4H · ")


def test_a_refused_limit_writes_the_stop_as_the_plan_does():
    """« Stop 10.080 » on the card, « … above the stop 10.080 » in the refusal — never « 10.08 » beside it."""
    d = b_doc()
    d["result"]["composition"]["direction"] = "short"
    d["result"]["composition"]["entry"] = {"kind": "confirmation", "max_over": "0.01",
                                           "order": {"kind": "limit", "price": "under_close", "pct": "0.2"}}
    plan = {"direction": "short", "reference_price": "9.6", "initial_stop": "10.080", "target": {"price": "8.352", "kind": "2 R"}}
    assert pv.at_order(d, None, {"configuration": None}, plan, sz=2, capital_usd=D("500")) == "Limit 11.52 is above the stop 10.080"


def test_the_block_s_status_is_empty_when_takeable_and_says_why_when_not():
    """The validated block (#746) writes nothing when the plan can be taken, « Not takeable · » and why otherwise."""
    rows = [["Limit", "10.989", ""], ["Stop", "10.545", ""], ["Target", "12.543", "2 R"], ["Risk-reward", "3.5 R", ""],
            ["Size", "11.26", ""], ["Loss at the stop", "$5.00", ""], ["Execution", "Within the trader's limits today", ""]]
    assert pv.trade_block(rows, "AVAX")["status"] == ""
    refused = rows[:-1] + [["Execution", "Not executable today", "stop 18.1 % from the limit — the trader's limit is 10 %"]]
    assert pv.trade_block(refused, "AVAX")["status"] == "Not takeable · stop 18.1 % from the limit — the trader's limit is 10 %"
