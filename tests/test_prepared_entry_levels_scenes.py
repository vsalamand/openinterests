"""THE IDENTIFIABLE LEVELS, END TO END ON THE ENGINE (Mainnet readiness plan, revision 4 — lot N4), on the hourly scene
(A–B–C Daily confirmed at CONF; 1h flat at 11.0, a 1h close at 11.3 at BREAK) with its 4h candles served, as
production reads them (`preview.readings`, 40 days):

- a fixed level of a period — the Daily Previous High, 11.0 at the confirmation, 11.3 once the period turns —: a
  wait sealed at 11.0, authorised, is triggered by the 11.3 close, which the definition's new value, 11.3, would not
  pass; unauthorised, its figures follow the level, a new record, never silent;
- a Current High is refused at the proposal: no wait, its reason said;
- the last confirmed pivot: sealed, authorised, triggered by the close beyond it;
- B: `test_prepared_entry_waiting_engine` (its seal, triggered by it alone).
The mobile families keep their evolving criterion under the cap frozen at Confirm, both ways, on the trader:
a level that falls sends within the cap (`test_prepared_entry_trigger_send`), a level beyond it is refused, said
(`test_b_beyond_its_cap_at_the_trigger_is_refused_said`)."""
from __future__ import annotations

from decimal import Decimal as D

from openinterests.research import recommendations as recs
from openinterests.research.momentum_breakout import candles as cd
from openinterests.research.strategies import engine, levels as lv
from tests.test_prepared_entry_identifiable_levels import level_doc
from tests.test_prepared_entry_waiting_engine import _approve
from tests.test_strategies_arming import BREAK, CONF, H, _k, daily
from tests.test_strategies_hourly_engine import hours, put_in_service, root  # noqa: F401 - fixture

H4 = 4 * H


def four(hs: list, T: int) -> list:
    """The 4h candles closed by T, gathered from the 1h ones — what Hyperliquid serves."""
    closed = [k for k in hs if k["t"] + H <= T]
    out = []
    for t in sorted({k["t"] // H4 * H4 for k in closed}):
        ks = [k for k in closed if k["t"] // H4 * H4 == t]
        if len(ks) == 4:
            out.append(_k(t, max(k["h"] for k in ks), min(k["l"] for k in ks), ks[-1]["c"], ks[0]["o"]))
    return out


def pass_at(root, T, *, approval, hs=None):
    hs = hs or hours(T)

    def read(coin, interval, start, end, pacer=None):
        if interval == "1d":
            return daily()
        if interval == "1h":
            return hs
        if interval == "4h":
            return four(hs, T)
        raise cd.Unavailable(f"{interval} candles not served")

    def contexts(pacer=None, sizes=False):
        return {"t_ms": T + 60_000, "ctx": {"AVAX": ("1", "11", "11", "0", "1000000000")}, "sizes": {"AVAX": 2}}
    return engine.pass_close(root, now_ms=T + 120_000, read=read, contexts=contexts, oi_at=lambda c, t: (None, None),
                             approval=approval)


def daily_high(T) -> D:
    hs = hours(T)
    return D(str(lv.matrix(daily(), four(hs, T), at_ms=T)["Daily"]["prev_high"]["value"]))


def test_a_period_s_fixed_level_authorised_is_triggered_by_its_sealed_value_not_by_its_new_one(root, tmp_path_factory):
    approval = tmp_path_factory.mktemp("approval")
    put_in_service(root, d=level_doc(kind="period", period="Daily", level="prev_high"))
    pass_at(root, CONF, approval=approval)
    pass_at(root, CONF + 2 * H, approval=approval)
    [w] = recs.waiting(root)
    s = w["waiting"]
    assert (D(s["level"]), s["kind"], s["sealed"]) == (D("11.0"), "period", True) and s["words"].startswith("1H close > Daily high of ")
    _approve(approval, w["id"])
    #: the period turned: the definition reads 11.3 now — the 11.3 close does not pass it, it passes the value confirmed
    assert daily_high(BREAK) == D("11.3")
    out = pass_at(root, BREAK, approval=approval)
    assert out["issued"] == 0 and "authorised before the trigger" in out["not_issued"]["pullback"]["AVAX"]
    [w] = recs.waiting(root)
    assert D(w["waiting"]["level"]) == D("11.0") and [e["close_ms"] for e in w["events"] if e["kind"] == "triggered"] == [BREAK]


def test_unauthorised_a_period_s_level_follows_its_definition_a_new_record_never_silent(root, tmp_path_factory):
    approval = tmp_path_factory.mktemp("approval")
    put_in_service(root, d=level_doc(kind="period", period="Daily", level="prev_high"))
    pass_at(root, CONF, approval=approval)
    pass_at(root, CONF + 6 * H, approval=approval, hs=hours(CONF + 6 * H, ups=()))     # no close above: still waiting
    [w] = recs.waiting(root)
    assert D(w["waiting"]["level"]) == daily_high(CONF + 6 * H) != D("11.0")
    assert w["waiting"]["words"].startswith("1H close > Daily high of ")             # named by its new origin


def test_a_current_high_is_refused_at_the_proposal_its_reason_said(root, tmp_path_factory):
    approval = tmp_path_factory.mktemp("approval")
    put_in_service(root, d=level_doc(kind="period", period="Daily", level="cur_high"))
    out = pass_at(root, CONF, approval=approval)
    assert recs.waiting(root) == []
    assert "moves during the wait" in out["not_issued"]["pullback"]["AVAX"]


def pivoted(T) -> list:
    """The hourly scene with a confirmed 1h swing high at 11.2 (two candles each side), then flat."""
    hs = hours(T, ups=())
    i = next((j for j, k in enumerate(hs) if k["t"] == CONF + 2 * H and j < len(hs) - 1), None)
    if i is not None:                                                                  # not yet opened at CONF
        hs[i] = _k(hs[i]["t"], D("11.2"), D("10.9"), D("11.0"), D("11.0"))
    return hs


def test_the_last_confirmed_pivot_authorised_is_triggered_by_the_close_beyond_it(root, tmp_path_factory):
    approval = tmp_path_factory.mktemp("approval")
    put_in_service(root, d=level_doc(kind="pivot", side="high", strength="2"))
    pass_at(root, CONF, approval=approval, hs=pivoted(CONF))
    T = CONF + 6 * H
    pass_at(root, T, approval=approval, hs=pivoted(T))
    [w] = recs.waiting(root)
    assert (D(w["waiting"]["level"]), w["waiting"]["kind"]) == (D("11.2"), "pivot")
    assert w["waiting"]["words"] == "1H close > swing high of " + w["waiting"]["words"].split(" of ")[-1]
    _approve(approval, w["id"])
    T2 = CONF + 8 * H
    hs = pivoted(T2 + H)
    j = next(n for n, k in enumerate(hs) if k["t"] == T2 - H)
    hs[j] = _k(hs[j]["t"], D("11.3"), D("10.9"), D("11.25"), D("11.0"))                 # its close beyond 11.2
    pass_at(root, T2, approval=approval, hs=hs[:-1] + [_k(T2, 99, 10, 98)])
    [w] = recs.waiting(root)
    assert [e["close_ms"] for e in w["events"] if e["kind"] == "triggered"] == [T2]
