from __future__ import annotations
import math
from datetime import datetime, timezone

from openinterests.data.compute import options as O

# now = 2026-07-15 08:00 UTC; front expiry 17JUL26 is 2 days out.
NOW = int(datetime(2026, 7, 15, 8, tzinfo=timezone.utc).timestamp())
SPOT = 100000.0


def _opt(K, exp, iv, oi, call):
    return {"K": K, "exp": exp, "iv": iv, "oi": oi, "call": call}


def _chain(options):
    return {"spot": SPOT, "options": options}


# --- max pain: symmetric OI mirror -> min-payout strike is the center (100000) ---
def test_max_pain_is_min_payout_front_strike():
    opts = [
        _opt(97000, "17JUL26", 0.55, 2, True),
        _opt(100000, "17JUL26", 0.55, 5, True),
        _opt(103000, "17JUL26", 0.55, 8, True),
        _opt(97000, "17JUL26", 0.55, 8, False),
        _opt(100000, "17JUL26", 0.55, 5, False),
        _opt(103000, "17JUL26", 0.55, 2, False),
    ]
    out = O.build_options(_chain(opts), SPOT, NOW)
    assert out["max_pain"] == 100000
    assert out["oi_front_btc"] == 30      # 2+5+8+8+5+2


# --- GEX sign + gamma flip: call OI low, put OI high -> positive at spot, flips up ---
def test_gex_sign_and_flip_sign_change():
    opts = [
        _opt(90000, "14AUG26", 0.5, 150, True),    # calls concentrated below spot
        _opt(110000, "14AUG26", 0.5, 100, False),  # puts concentrated above spot
    ]
    out = O.build_options(_chain(opts), SPOT, NOW)
    assert out["gex_musd_1pct"] > 0                # calls dominate gamma at spot
    assert out["flip_usd"] is not None             # net GEX changes sign in +-15%
    assert 85000 <= out["flip_usd"] <= 115000
    assert out["flip_display"] == round(out["flip_usd"] / 100) * 100


# --- no sign change -> flip None but block still computed ---
def test_flip_none_when_no_sign_change():
    opts = [
        _opt(100000, "17JUL26", 0.5, 200, True),   # all-call gamma -> GEX positive everywhere
    ]
    out = O.build_options(_chain(opts), SPOT, NOW)
    assert out["flip_usd"] is None
    assert out["flip_display"] is None
    assert out["gex_musd_1pct"] > 0


# --- 25-delta skew: selected pair is call@103000 (~+0.25) / put@97000 (~-0.25) ---
def test_skew_25delta_pair():
    opts = [
        _opt(97000, "17JUL26", 0.62, 1, True),
        _opt(100000, "17JUL26", 0.58, 1, True),
        _opt(103000, "17JUL26", 0.55, 1, True),
        _opt(97000, "17JUL26", 0.66, 1, False),
        _opt(100000, "17JUL26", 0.61, 1, False),
        _opt(103000, "17JUL26", 0.57, 1, False),
    ]
    out = O.build_options(_chain(opts), SPOT, NOW)
    # T for the 2-day front expiry
    T = (O.parse_expiry("17JUL26")
         - datetime.fromtimestamp(NOW, tz=timezone.utc)).total_seconds() / (365.25 * 86400)
    call = min((o for o in opts if o["call"]),
               key=lambda o: abs(O.bs_delta(SPOT, o["K"], T, o["iv"], True) - 0.25))
    put = min((o for o in opts if not o["call"]),
              key=lambda o: abs(O.bs_delta(SPOT, o["K"], T, o["iv"], False) + 0.25))
    assert call["K"] == 103000 and put["K"] == 97000     # pins the hand-designed pair
    assert out["skew_7d_pts"] == round(100 * (put["iv"] - call["iv"]), 1)
    assert out["skew_7d_pts"] == 11.0                    # 100*(0.66-0.55)


# --- ATM IV term + breakeven ---
def test_atm_iv_and_breakeven():
    opts = [
        _opt(100000, "17JUL26", 0.50, 1, True),
        _opt(100000, "17JUL26", 0.60, 1, False),   # front ATM mean iv = 0.55 -> 55.0%
        _opt(100000, "14AUG26", 0.45, 1, True),    # 30d ATM iv = 45.0%
    ]
    out = O.build_options(_chain(opts), SPOT, NOW)
    assert out["iv_front_pct"] == 55.0
    assert out["iv_30d_pct"] == 45.0
    assert out["breakeven_1d_pct"] == round(55.0 * math.sqrt(1 / 365), 2)   # 2.88


# --- None-safety ---
def test_empty_chain_all_none():
    out = O.build_options(_chain([]), SPOT, NOW)
    assert set(out) == {
        "max_pain", "flip_usd", "flip_display", "gex_musd_1pct", "oi_front_btc",
        "front_expiry_date", "front_expiry_days",
        "iv_front_pct", "iv_30d_pct", "breakeven_1d_pct", "skew_7d_pts", "skew_30d_pts",
    }
    assert all(v is None for v in out.values())


def test_all_expired_chain_all_none():
    # now (2026-07-15) is AFTER this expiry -> T<=0 -> opts empty -> all None
    opts = [_opt(100000, "10JUL26", 0.5, 5, True)]
    out = O.build_options(_chain(opts), SPOT, NOW)
    assert all(v is None for v in out.values())


def test_front_expiry_date_and_days():
    # Front expiry 17JUL26 08:00 UTC, now 2026-07-15 08:00 -> 2 days out.
    opts = [_opt(100000, "17JUL26", 0.55, 5, True),
            _opt(100000, "25JUL26", 0.55, 5, True)]
    out = O.build_options(_chain(opts), SPOT, NOW)
    assert out["front_expiry_date"] == "2026-07-17"
    assert out["front_expiry_days"] == 2


def test_front_expiry_days_is_calendar_not_seconds_floor():
    # 19h to settlement used to floor to "0 days" while the prose said
    # "tomorrow" (recurring panel catch, fixed 2026-08-05): now 15 Jul
    # 13:00 UTC vs expiry 16 Jul 08:00 UTC = 1 calendar day.
    opts = [_opt(100000, "16JUL26", 0.55, 5, True)]
    out = O.build_options(_chain(opts), SPOT, NOW + 5 * 3600)  # 15 Jul 13:00
    assert out["front_expiry_days"] == 1


def test_front_expiry_none_when_no_chain():
    out = O.build_options(_chain([]), SPOT, NOW)
    assert out["front_expiry_date"] is None
    assert out["front_expiry_days"] is None
