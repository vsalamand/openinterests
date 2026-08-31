"""EXPERIMENT #2 — golden deck, written BEFORE the engine changes (E2-0b/d).

Hand-derived from the frozen Exp2 protocol. Constant-range candles:
o=100 h=101 l=99 c=100 -> TR=2, ATR14=2 exactly.

Rules pinned:
  - resolve_hold: NO stop path at all — a 50% intrabar crash does not exit;
  - entry at given bar open * (1 + slip); exit at given bar open * (1 - slip);
  - fees FEE_RT * entry_notional / stop_dist charged once (round trip);
  - 1R = 2.5 * ATR14(signal bar) — sizing denominator ONLY;
  - hourly funding charged on entry notional, longs pay positive rates.
"""
import math

from openinterests.research.exp1.engine import FEE_RT, resolve_hold

T0 = 1700000000 - (1700000000 % 14400)
BAR = dict(o=100.0, h=101.0, l=99.0, c=100.0)


def bars(n):
    out = [dict(BAR) for _ in range(n)]
    for i, b in enumerate(out):
        b["t"] = T0 + i * 14400
    return out


def test_no_stop_a_crash_does_not_exit():
    # bar 22 crashes to 40 intrabar and closes at 41 — the position HOLDS
    # to its scheduled exit at bar 25 open. This is the regression test
    # Vincent ordered after the Exp1 implicit-stop deviation.
    cs = bars(30)
    cs[22] = dict(t=T0 + 22 * 14400, o=100.0, h=100.0, l=40.0, c=41.0)
    cs[23] = dict(t=T0 + 23 * 14400, o=41.0, h=100.0, l=41.0, c=100.0)
    tr = resolve_hold(cs, entry_bar=20, exit_bar=25, slip=0.0002,
                      fee_rt=FEE_RT, funding=None)
    assert tr["exit_bar"] == 25
    # HAND: ATR14 at signal bar 19 = 2.0 (all TR=2); 1R = 5.0
    # entry = 100*1.0002 ; exit = open(25)*(1-0.0002) = 100*0.9998
    # gross = (99.98 - 100.02)/5 = -0.008 ; fees = 0.0009*100.02/5
    expected = (100 * 0.9998 - 100 * 1.0002) / 5.0 - FEE_RT * (100 * 1.0002) / 5.0
    assert math.isclose(tr["r_net"], expected, abs_tol=1e-12)


def test_hold_pnl_and_daily_marks():
    # entry bar 20 open=100, exit bar 26 open=110 : +10 on 1R=5 -> ~ +2R
    cs = bars(30)
    for i in range(21, 30):
        cs[i] = dict(t=T0 + i * 14400, o=110.0, h=111.0, l=109.0, c=110.0)
    tr = resolve_hold(cs, entry_bar=20, exit_bar=26, slip=0.0002,
                      fee_rt=FEE_RT, funding=None)
    entry = 100 * 1.0002
    exit_px = 110 * 0.9998
    expected = (exit_px - entry) / 5.0 - FEE_RT * entry / 5.0
    assert math.isclose(tr["r_net"], expected, abs_tol=1e-12)
    assert math.isclose(sum(tr["marks"].values()), tr["r_net"], abs_tol=1e-12)


def test_funding_charged_hourly_long_pays():
    # flat prices, funding rate +0.001/h over the whole hold: the long PAYS.
    cs = bars(30)
    fund = {T0 + h * 3600: 0.001 for h in range(0, 30 * 4)}
    tr = resolve_hold(cs, entry_bar=20, exit_bar=25, slip=0.0,
                      fee_rt=0.0, funding=fund)
    # HAND: bars 20..24 held fully (exit at bar-25 open) = 5 bars * 4h = 20h
    # cost = 20 * 0.001 * notional(=entry 100) / 1R(=5) = 0.4 R
    price_leg = 0.0
    assert math.isclose(tr["r_net"], price_leg - 20 * 0.001 * 100 / 5.0,
                        abs_tol=1e-12)


def test_hr1_spans_hand_derived():
    """Synthetic daily series: regime up from day 60 close to day 80 close,
    membership continuous. Expect exactly one H-R1 segment [flip-up close,
    flip-down close), entered at the first 4h bar at/after each boundary."""
    from openinterests.research.exp1.exp2 import build_spans
    from openinterests.research.exp1.universe import WEEK
    DAY = 86400
    t0 = 1756684800                       # 2025-09-01, Monday, Exp2 research start
    # daily bars: 100 flat then a step up between day 60 and 80
    daily = []
    for i in range(200):
        px = 100.0 + (i - 59) if 60 <= i < 140 else (100.0 if i < 60 else 50.0)
        daily.append(dict(t=t0 - 120 * DAY + i * DAY, o=px, h=px, l=px, c=px))
    # Series starts at t0-120d, RAMPING from day 60 (a flat plateau would
    # catch up with its own SMA50 and flip down early — v2 of this hand
    # error; v1 misplaced the window; both times the HAND was wrong, R-07).
    # Day 60 closes 101 > SMA50(=100) -> up, effective t0-59d. Strictly
    # rising closes stay above SMA. Day 140 (= t0+20d) closes 50 -> down,
    # effective t0+21d.
    up_eff = daily[60]["t"] + DAY
    down_eff = daily[140]["t"] + DAY
    cs = [dict(t=t0 - 120 * DAY + i * 14400, o=100.0, h=101.0, l=99.0, c=100.0)
          for i in range(6 * 400)]
    window = (t0, t0 + 20 * WEEK)
    members = {}
    w = t0 + ((4 * DAY - t0) % WEEK)
    while w < window[1]:
        members[w] = ["TEST"]
        w += WEEK
    spans = build_spans(window, "HR1", {"TEST": cs}, {"TEST": daily}, members)
    # up_eff = t0-59d < t0 -> regime already up at window start -> entry
    # at the window's first 4h bar; exit at down_eff = t0+21d.
    assert len(spans) == 1
    coin, eb, xb, rank = spans[0]
    assert cs[eb]["t"] == window[0]                # entered at window start
    assert cs[xb]["t"] == down_eff                 # exited at the down flip
