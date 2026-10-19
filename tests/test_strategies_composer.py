"""THE COMPOSER'S ARITHMETIC (Strategy Builder v3 mandate §1bis, §4.5, lot 6b): on recorded
candles (AVAX, the timeframes fixture), each entry, stop, Target and validity option, long and
short, against a plan derived by hand in the test; size, loss and risk-reward at the worst
allowed entry price; a stop beyond 10 %, a risk above 1 %, more than 6 plans, a short and a
composition not in service each give a plan WITH numbers and « Not executable today » with
exactly those reasons; Momentum Long's own composition is the template in service's."""
from __future__ import annotations

import copy
from decimal import ROUND_DOWN, ROUND_UP
from decimal import Decimal as D

from openinterests.research.momentum_breakout import plans
from openinterests.research.strategies import composer, composition as cp, evaluate as ev, momentum
from tests.test_strategies_timeframes import reading

SZ, CAPITAL = 2, D(500)


def doc(comp, **risk):
    d = copy.deepcopy({k: v for k, v in momentum.version(4).items() if k != "sha256"})
    d["selection"]["criteria"] = []
    d["result"] = {"kind": "plan:composed", "template": {}, "composition": comp}
    d["risk"] = dict(d["risk"], **risk)
    return d


def comp(**over):
    c = copy.deepcopy(cp.DEFAULTS)
    c.update(over)
    return c


def last4h(r):
    return [k for k in r.four_hours if k["t"] + ev.H4 <= r.signal_candle_ms + ev.H4][-1]


def by_hand_long(r, k, stop, target_r):
    ref = k["c"]
    step = plans.price_step(ref, SZ)
    worst = (ref * D("1.01")).quantize(step, rounding=ROUND_DOWN)
    stop = stop.quantize(step)
    dist = worst - stop
    size = (CAPITAL * D("0.01") / dist).quantize(D("0.01"), rounding=ROUND_DOWN)
    return {"reference_price": str(ref), "worst_entry": str(worst), "initial_stop": str(stop),
            "target_price": str((worst + target_r * dist).quantize(step)), "size_ref": str(size),
            "loss": str(size * dist), "rr": str(target_r.quantize(D("0.1")))}


def test_long_signal_candle_beyond_its_low_two_r_six_candles():
    r = reading("AVAX")
    k = last4h(r)
    got = composer.plan(doc(comp()), r, sz=SZ, capital_usd=CAPITAL, daily_full=r.daily)
    step = plans.price_step(k["c"], SZ)
    want = by_hand_long(r, k, k["l"] - step, D(2))
    assert {x: got[x] for x in ("reference_price", "worst_entry", "initial_stop", "size_ref", "loss", "rr")} == {
        x: want[x] for x in ("reference_price", "worst_entry", "initial_stop", "size_ref", "loss", "rr")}
    assert got["target"]["price"] == want["target_price"] and got["valid_until_ms"] == k["t"] + ev.H4 + 6 * ev.H4
    assert got["status"]["reasons"] == ["this composition is not the one in service"] and not got["status"]["executable"]


def test_short_mirrors_beyond_the_high_and_is_not_refused_for_its_direction():
    """The circuit executes shorts since #861 (lot 5): « short — the trader executes long only » was false
    (Vincent, 2026-10-12)."""
    r = reading("AVAX")
    k = last4h(r)
    got = composer.plan(doc(comp(direction="short")), r, sz=SZ, capital_usd=CAPITAL, daily_full=r.daily)
    step = plans.price_step(k["c"], SZ)
    worst = (k["c"] * D("0.99")).quantize(step, rounding=ROUND_UP)
    stop = (k["h"] + step).quantize(step)
    assert (got["worst_entry"], got["initial_stop"]) == (str(worst), str(stop))
    assert got["target"]["price"] == str((worst - 2 * (stop - worst)).quantize(step))
    assert got["status"]["reasons"] == ["this composition is not the one in service"]


def test_the_lowest_low_of_n_daily_candles_and_a_fixed_share():
    r = reading("AVAX")
    c = comp(entry={"kind": "signal_candle", "timeframe": "Daily", "max_over": "0.01"}, stop={"kind": "extreme_n", "n": "10"})
    got = composer.plan(doc(c), r, sz=SZ, capital_usd=CAPITAL, daily_full=r.daily)
    days = [k for k in r.daily if k["t"] + ev.DAY <= r.signal_candle_ms + ev.H4]
    step = plans.price_step(days[-1]["c"], SZ)
    assert got["initial_stop"] == str((min(k["l"] for k in days[-10:]) - step).quantize(step))
    wide = composer.plan(doc(comp(stop={"kind": "share", "share": "0.15"})), r, sz=SZ, capital_usd=CAPITAL, daily_full=r.daily)
    k = last4h(r)
    assert wide["initial_stop"] == str((k["c"] * D("0.85")).quantize(plans.price_step(k["c"], SZ)))
    assert wide["status"]["reasons"][0].startswith("stop ") and wide["status"]["reasons"][0].endswith(
        "% from the worst allowed entry price — the trader's limit is 10 %")
    assert D(wide["size_ref"]) > 0 and D(wide["loss"]) > 0                     # numbers, never hidden


def test_a_risk_above_one_percent_is_simulated_never_named_and_an_old_plans_cap_never_is():
    r = reading("AVAX")
    got = composer.plan(doc(comp(), risk_per_plan="0.02", plans_per_detection=8), r, sz=SZ, capital_usd=CAPITAL,
                        daily_full=r.daily)
    #: Vincent, 2026-10-08: no cap on plans per detection — an old value is no reason
    #: Mainnet readiness plan, M1b: the trader takes the strategy's fraction, capped by the Profile's max — no « 1 % »
    assert got["status"]["reasons"] == ["this composition is not the one in service"]
    assert D(got["loss"]) == D(got["size_ref"]) * (D(got["worst_entry"]) - D(got["initial_stop"]))


def test_a_short_has_no_key_level_rule_and_says_so():
    r = reading("AVAX")
    got = composer.plan(doc(comp(direction="short", target={"kind": "key_level"})), r, sz=SZ, capital_usd=CAPITAL,
                        daily_full=r.daily)
    assert got.startswith("no plan: the key-level rule in service selects a level above the entry, for a long")


def test_a_level_of_the_matrix_as_a_stop():
    from openinterests.research.strategies import levels as lv
    r = reading("AVAX")
    c = comp(stop={"kind": "level", "level": "prev_low", "period": "Weekly"})
    got = composer.plan(doc(c), r, sz=SZ, capital_usd=CAPITAL, daily_full=r.daily)
    lvl = D(str(lv.matrix(r.daily, r.four_hours, at_ms=r.signal_candle_ms + ev.H4)["Weekly"]["prev_low"]["value"]))
    k = last4h(r)
    step = plans.price_step(k["c"], SZ)
    expected = (lvl - step).quantize(step)
    if isinstance(got, str):
        assert expected >= (k["c"] * D("1.01")).quantize(step, rounding=ROUND_DOWN)   # above the entry: no plan
    else:
        assert got["initial_stop"] == str(expected)


def test_momentum_long_s_composition_is_the_template_in_service(tmp_path):
    """§4.5 (a): the Momentum composition, stored as a composed plan with v4's criteria, gives
    in the preview the very numbers v4's template gives — 11.295, 10.933, 12.019 on AVAX."""
    from openinterests.research.strategies import preview
    from tests.test_strategies_preview import ACCOUNT, NOW, REFERENCE, contexts, oi_at, read
    v4 = {k: v for k, v in momentum.version(4).items() if k != "sha256"}
    long = {"direction": "long", "entry": {"kind": "structure"}, "stop": {"kind": "c"},
            "target": {"kind": "key_level"}, "validity": {"kind": "hours", "hours": "48"}}
    composed = dict(v4, result={"kind": "plan:composed", "template": {}, "composition": long})
    capital = {"reference": REFERENCE, "account": ACCOUNT}
    a = preview.run(v4, ["AVAX"], root=tmp_path, now_ms=NOW, capital=capital, read=read, contexts=contexts, oi_at=oi_at)
    b = preview.run(composed, ["AVAX"], root=tmp_path, now_ms=NOW, capital=capital, read=read, contexts=contexts, oi_at=oi_at)
    pa, pb = a["instruments"][0]["plan"], b["instruments"][0]["plan"]
    assert (pb["worst_entry"], pb["initial_stop"], pb["target"]["price"], pb["size_ref"]) == (
        pa["buy_limit"], pa["initial_stop"], pa["target"]["price"], pa["size_ref"]) == ("11.295", "10.933", "12.019", "13.81")
    rows = {r[0]: r for r in b["instruments"][0]["plan_rows"]}
    assert rows["Maximum buy price"][1] == "11.295" and rows["Risk-reward"][1] == "2.0 R"
    assert rows["Status"][1] == "Preview exploration"
    assert rows["Execution"][1:] == ["Not executable today", "this composition is not the one in service"]


def test_an_unread_capital_base_sizes_no_composed_plan(tmp_path):
    """Found by the browser test (2026-10-08): a composed plan with its capital base unread
    raised in the preview; it now reads, like the template's, « … not read: no size »."""
    from openinterests.research.strategies import preview
    from tests.test_strategies_preview import NOW, contexts, oi_at, read
    v4 = {k: v for k, v in momentum.version(4).items() if k != "sha256"}
    composed = dict(v4, result={"kind": "plan:composed", "template": {}, "composition": comp(direction="short")})
    out = preview.run(composed, ["AVAX"], root=tmp_path, now_ms=NOW, capital={"reference": None, "account": None},
                      read=read, contexts=contexts, oi_at=oi_at)
    row = out["instruments"][0]
    assert not row["selected"] or row["plan_rows"] == [["No plan", "", "the allocated capital not read: no size"]]
