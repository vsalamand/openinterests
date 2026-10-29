"""LOT 5a OF THE USABILITY MANDATE (§2.2, §7.6): the plan's chart data, pure — from a preview
plan and the closed bars of the timeframe that produced its entry. On recorded candles, for a
composed long, a composed short and Momentum's own composition, the payload's worst allowed
entry price, stop, Target and A–B–C equal the plan's (and the fiche's rule for the letters);
the candles stop at the signal close; the title names the market, the timeframe and the close."""
from __future__ import annotations

import gzip
import json
from decimal import Decimal as D
from pathlib import Path

from openinterests.research.momentum_breakout import pivot4h
from openinterests.research.strategies import composer, evaluate as ev, momentum, plan_chart
from tests.test_strategies_composer import CAPITAL, SZ, comp, doc
from tests.test_strategies_timeframes import reading
from tests.profile_scene import allocated_at as _allocated_at


def test_a_composed_long_on_its_4h_signal_candle():
    r = reading("AVAX")
    plan = composer.plan(doc(comp()), r, sz=SZ, capital_usd=CAPITAL, daily_full=r.daily)
    p = plan_chart.from_reading(plan, r)
    assert (p["entry"], p["stop"], p["target"]) == (float(plan["worst_entry"]), float(plan["initial_stop"]),
                                                    float(plan["target"]["price"]))
    assert p["entry_label"] == "Maximum buy price" and (p["tf"], p["tf_s"]) == ("4H", 14400) and p["abc"] == []
    last = [k for k in r.four_hours if k["t"] + ev.H4 <= r.signal_candle_ms + ev.H4][-1]
    assert p["bars"][-1]["time"] == last["t"] // 1000 == p["signal"]          # stops at the signal close
    assert p["title"] == "AVAX · 4H · signal candle closed " + ev_iso(last["t"] + ev.H4)
    assert float(last["c"]) == p["bars"][-1]["close"] and len(p["bars"]) <= plan_chart.BARS


def test_a_composed_short_on_its_1h_signal_candle():
    r = reading("AVAX")
    c = comp(direction="short", entry={"kind": "signal_candle", "timeframe": "1h", "max_over": "0.01"})
    plan = composer.plan(doc(c), r, sz=SZ, capital_usd=CAPITAL, daily_full=r.daily)
    p = plan_chart.from_reading(plan, r)
    assert p["entry_label"] == "Minimum sell price" and (p["tf"], p["tf_s"]) == ("1H", 3600)
    assert (p["entry"], p["stop"], p["target"]) == (float(plan["worst_entry"]), float(plan["initial_stop"]),
                                                    float(plan["target"]["price"]))
    assert p["bars"][-1]["time"] * 1000 + 3_600_000 <= r.at_ms
    assert p["entry"] < p["stop"] and p["target"] < p["entry"]


HERE = Path(__file__).parent / "fixtures" / "strategies" / "momentum"
INPUTS = json.loads(gzip.open(HERE / "inputs.json.gz").read())
_k = lambda r: {"t": r[0], "o": D(r[1]), "h": D(r[2]), "l": D(r[3]), "c": D(r[4]), "v": D(r[5])}  # noqa: E731


def ev_iso(ms):
    from openinterests.research.momentum_breakout import record
    return record.iso(ms)[:16].replace("T", " ") + " UTC"


def test_momentum_s_own_composition_with_its_letters():
    """DOGE #15 (6 Oct 04:00 UTC): the letters are the structure's pivots, placed as the fiche's
    chart places them (`chart.payload`: price, and the 4h candle that carries the pivot)."""
    di = next(d for d in INPUTS["detections"] if d["scan_id"] == "h4-2026-10-06T04")
    sig = di["signal_candle_ms"]
    four = [_k(x) for x in INPUTS["candles"]["4h"]["DOGE"]]
    daily = [_k(x) for x in INPUTS["candles"]["1d"]["DOGE"] if x[0] + ev.DAY <= sig + ev.H4]
    r = ev.Reading(coin="DOGE", signal_candle_ms=sig, at_ms=di["decision_ms"], daily=daily, four_hours=four,
                   ctx={"mark": di["reads"]["DOGE"]["mark"]})
    plan = composer.plan(momentum.version(6), r, sz=INPUTS["sz_decimals"]["DOGE"], capital_usd="500", daily_full=daily)
    p = plan_chart.from_reading(plan, r)
    st = pivot4h.structure_facts([k for k in four if k["t"] <= sig])["structure"]
    assert p["abc"] == [{"name": n, "price": float(st[k]), "time": st[a] // ev.H4 * ev.H4 // 1000}
                        for n, k, a in (("A", "origin", "origin_at"), ("B", "entry", "entry_at"), ("C", "low", "low_at"))]
    assert (p["entry"], p["stop"], p["target"]) == (float(plan["buy_limit"]), float(plan["initial_stop"]),
                                                    float(plan["target"]["price"]))
    assert p["tf"] == "4H" and p["bars"][-1]["time"] == sig // 1000


def test_every_market_with_a_plan_carries_its_chart_and_chart_keeps_one():
    """UX review 2026-10-09: the page switches market without reading again — every market with a
    plan carries its chart; « chart » keeps that market's alone, none for a market without a plan."""
    from tests.test_strategies_preview import NOW, contexts, oi_at, read
    from tests.test_strategies_process import PROCESS
    from openinterests.research.strategies import store
    import tempfile
    root = Path(tempfile.mkdtemp())
    store.seed(root)
    _allocated_at(root, "500", "2026-10-02T10:00:00.000Z")
    run = PROCESS.previewer(root, clock=lambda: NOW / 1000, read=read, contexts=contexts, oi_at=oi_at, acct=lambda: None)
    out = run({"id": momentum.ID, "coins": ["DOGE", "AVAX"], "version": 6})
    planned = [x["coin"] for x in out["instruments"] if isinstance(x["plan"], dict)]
    assert planned == ["AVAX"] and [x["coin"] for x in out["instruments"] if "chart" in x] == planned
    x = next(x for x in out["instruments"] if "chart" in x)
    assert x["chart"]["entry"] == float(x["plan"]["buy_limit"]) and x["chart"]["title"].startswith("AVAX · 4H · signal candle closed ")
    out = run({"id": momentum.ID, "coins": ["DOGE", "AVAX"], "version": 6, "chart": "DOGE"})
    assert not any("chart" in x for x in out["instruments"])
