"""EXPERIMENT #1 — the golden deck, written BEFORE the engine (V5.2 étape B).

Every expected number below is derived BY HAND, in the comments, from the
V5.2 frozen rules — never by running the engine. The deck is deliberately
built from constant-range candles so ATR is computable mentally:
  bars have o=100 h=101 l=99 c=100  ->  TR = 2 exactly, ATR14 = 2.

Frozen rules exercised (ROADMAP-V5.2 parties 6, 8):
  - entry at next 4h OPEN, taker, slippage 2bp (rank 1) adverse;
  - stop = entry -/+ 2.5*ATR14(signal bar) for H1 (2.0 for H2);
  - stop exit price = level * (1 -/+ 0.05%) adverse;
  - fees 0.045%/side taker -> 0.09% round trip (realistic);
  - intrabar model: touch of low/high triggers; close model: close beyond;
  - BOTH touched in one bar -> the stop wins (pessimistic intrabar rule);
  - ATR14 = simple mean of the last 14 true ranges (fixed convention);
  - Donchian over the PRIOR N bars, current bar excluded.
"""
import math

from openinterests.research.exp1.engine import (
    ATR_LEN, FEE_RT, SLIP, STOP_SLIP, resolve_trade)

BAR = dict(o=100.0, h=101.0, l=99.0, c=100.0)
T0 = 1700000000 - (1700000000 % 14400)  # aligned 4h grid


def bars(n, **over):
    out = [dict(BAR) for _ in range(n)]
    for i, b in enumerate(out):
        b["t"] = T0 + i * 14400
    return out


def test_h1_long_stopped_intrabar():
    # 60 flat bars, then breakout bar 60 (h=c=103), entry bar 61 (o=103),
    # crash bar 62 (l=97) -> stopped.
    cs = bars(63)
    cs[60] = dict(o=100.0, h=103.0, l=100.0, c=103.0); cs[60]['t'] = T0 + 60 * 14400
    cs[61] = dict(o=103.0, h=104.0, l=102.0, c=103.5); cs[61]['t'] = T0 + 61 * 14400
    cs[62] = dict(o=103.0, h=103.0, l=97.0, c=97.0); cs[62]['t'] = T0 + 62 * 14400
    # HAND DERIVATION (v2 — the v1 derivation forgot the TRAILING level:
    # the 20-bar prior low is 99.0, ABOVE the initial 2.5*ATR stop, and the
    # frozen rule is level = max(initial stop, Donchian20 low). The engine
    # was right, the hand was wrong — the R-07 mechanism, recorded here.)
    # TR(60) = max(3, |103-100|, |100-100|) = 3 ; TRs 47..59 are 2 each
    # ATR14 at signal = (13*2 + 3)/14 = 29/14
    atr = 29.0 / 14.0
    entry = 103.0 * (1 + 0.0002)                # 103.0206
    stop_dist = 2.5 * atr                       # 5.178571428...
    stop0 = entry - stop_dist                   # 97.84202857...
    level = max(stop0, 99.0)                    # trailing Donchian20 low
    exit_px = level * (1 - 0.0005)              # adverse stop slip
    r_gross = (exit_px - entry) / stop_dist
    r_fees = FEE_RT * entry / stop_dist
    expected = r_gross - r_fees
    tr = resolve_trade(cs, entry_bar=61, side=1, stop_mult=2.5,
                       exit_kind="donchian", exit_len=20, expiry=60,
                       slip=SLIP, stop_slip=STOP_SLIP, fee_rt=FEE_RT,
                       stop_model="intrabar")
    assert tr["exit_bar"] == 62 and tr["exit_kind"] == "stop"
    assert math.isclose(tr["r_net"], expected, abs_tol=1e-9)


def test_both_touched_same_bar_the_stop_wins():
    # Long whose bar 62 touches BOTH the trailing exit high region and the
    # stop low: pessimistic intrabar rule -> stop wins, whatever the order.
    cs = bars(63)
    cs[60] = dict(o=100.0, h=103.0, l=100.0, c=103.0); cs[60]['t'] = T0 + 60 * 14400
    cs[61] = dict(o=103.0, h=103.5, l=102.5, c=103.0); cs[61]['t'] = T0 + 61 * 14400
    cs[62] = dict(o=103.0, h=120.0, l=90.0, c=100.0); cs[62]['t'] = T0 + 62 * 14400   # everything touched
    tr = resolve_trade(cs, entry_bar=61, side=1, stop_mult=2.5,
                       exit_kind="donchian", exit_len=20, expiry=60,
                       slip=SLIP, stop_slip=STOP_SLIP, fee_rt=FEE_RT,
                       stop_model="intrabar")
    assert tr["exit_kind"] == "stop"


def test_expiry_exit_at_close():
    # No stop hit, no favorable exit within 5 bars -> expiry at bar close.
    cs = bars(70)
    cs[60] = dict(o=100.0, h=103.0, l=100.0, c=103.0); cs[60]['t'] = T0 + 60 * 14400
    for i in range(61, 70):
        cs[i] = dict(t=T0 + i * 14400, o=103.0, h=103.5, l=102.5, c=103.0)
    atr = 29.0 / 14.0
    entry = 103.0 * 1.0002
    stop_dist = 2.5 * atr
    exit_px = 103.0 * (1 - 0.0002)              # expiry = taker out, slip adverse
    expected = (exit_px - entry) / stop_dist - FEE_RT * entry / stop_dist
    tr = resolve_trade(cs, entry_bar=61, side=1, stop_mult=2.5,
                       exit_kind="donchian", exit_len=20, expiry=5,
                       slip=SLIP, stop_slip=STOP_SLIP, fee_rt=FEE_RT,
                       stop_model="intrabar")
    assert tr["exit_bar"] == 66 and tr["exit_kind"] == "expiry"
    assert math.isclose(tr["r_net"], expected, abs_tol=1e-9)


def test_close_stop_model_needs_a_close_beyond():
    # Intrabar model stops on the wick; close model does NOT (close held).
    cs = bars(64)
    cs[60] = dict(o=100.0, h=103.0, l=100.0, c=103.0); cs[60]['t'] = T0 + 60 * 14400
    cs[61] = dict(o=103.0, h=103.5, l=102.5, c=103.0); cs[61]['t'] = T0 + 61 * 14400
    cs[62] = dict(o=103.0, h=103.0, l=97.0, c=102.9); cs[62]['t'] = T0 + 62 * 14400   # wick through stop
    cs[63] = dict(o=102.9, h=103.2, l=102.5, c=103.0); cs[63]['t'] = T0 + 63 * 14400
    ti = resolve_trade(cs, entry_bar=61, side=1, stop_mult=2.5,
                       exit_kind="donchian", exit_len=20, expiry=60,
                       slip=SLIP, stop_slip=STOP_SLIP, fee_rt=FEE_RT,
                       stop_model="intrabar")
    tc = resolve_trade(cs, entry_bar=61, side=1, stop_mult=2.5,
                       exit_kind="donchian", exit_len=20, expiry=60,
                       slip=SLIP, stop_slip=STOP_SLIP, fee_rt=FEE_RT,
                       stop_model="close")
    assert ti["exit_kind"] == "stop" and ti["exit_bar"] == 62
    assert not (tc["exit_kind"] == "stop" and tc["exit_bar"] == 62)
