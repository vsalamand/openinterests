"""THE WEEK'S QUESTION WITH THE VALUES THAT JUSTIFY IT (99-pre-order-review-s5 `metric/rows.py`, `metric/table.html`,
captures `shots/session-tg-400-metric-two.png`; Vincent 2026-12-21: « oui je valide. »): under « Review · <the ticket's
title> », « Your last: <coin> <side>, <Mon D>, <R> » (dollars for a trade without a stop), then one to three lines of
the values the rule read on that trade, a blank line and the four validated lines. Every rule-horizon of the spec
against its wording, long and short mirrored; a value missing, the whole former line; the record keeps what the
lines need; the night carries his last real trade, never a replayed order."""
from __future__ import annotations

import datetime as dt
from decimal import Decimal as D

import pytest

from openinterests.coach import effects as fx
from openinterests.coach import question as q
from openinterests.coach import versions
from openinterests.preorder import catalogue as cm


def _ms(*a) -> int:
    return int(dt.datetime(*a, tzinfo=dt.timezone.utc).timestamp() * 1000)


SINCE = _ms(2026, 12, 18, 15)
CLOSED = _ms(2027, 2, 25, 16)
AT_14 = _ms(2027, 2, 26, 14)
FEB_24 = _ms(2027, 2, 24, 8)
MONDAY_1430 = _ms(2027, 3, 1, 14, 30)
#: SOL NEAR $180 (the spec's own order): entry $180, stop $1.20 under, target $8 over
SOL = {"side": "long", "entry": "180.00", "stop": "178.80", "target": "188.00"}

#: THE SPEC (`metric/rows.py`'s ROWS, its lines per fact and horizon), each with the values the fact records on that
#: order (`preorder.facts`), the ticket where it differs from SOL's, and the coin. I5, T3 and D5 read Hyperliquid's
#: book in this build: their lines without « Spot » (the spot book is separate work). D4S is not built.
SPEC = {
    ("I1", "intraday"): ({"atr_1h": "2.40"}, {}, ["Stop $1.20 away", "1h ATR $2.40"]),
    ("I1", "swing"): ({"atr_1h": "2.40"}, {"stop": "179.00"}, ["Stop $1.00 away", "1h ATR $2.40"]),
    ("I2", "intraday"): ({"pool": "178.50", "atr_1h": "2.40", "band": "red"}, {"_level": "Yesterday's low"},
                         ["Yesterday's low $178.50", "Stop $0.30 above it, 1h ATR $2.40"]),
    ("I2", "swing"): ({"pool": "178.50", "atr_1h": "2.40", "band": "red"}, {"_level": "Weekly low"},
                      ["Weekly low $178.50", "Stop $0.30 above it, 1h ATR $2.40"]),
    ("I3", "intraday"): ({"pool": "179.20", "atr_1h": "2.40"}, {"_level": "Yesterday's low"},
                         ["Yesterday's low $179.20", "Stop $0.40 under it, 1h ATR $2.40"]),
    ("I3", "swing"): ({"pool": "179.20", "atr_1h": "2.40"}, {"_level": "Weekly low"},
                      ["Weekly low $179.20", "Stop $0.40 under it, 1h ATR $2.40"]),
    ("I5", "intraday"): ({"resting_usd": "42000", "order_usd": "60000"}, {},
                         ["Bids near your stop $42K", "Your stop sells $60K"]),
    ("I5", "swing"): ({"resting_usd": "42000", "order_usd": "60000"}, {},
                      ["Bids near your stop $42K", "Your stop sells $60K"]),
    ("I6", "intraday"): ({"range": "heavy node", "kind": "HVN", "low": "178.20", "high": "179.40"}, {},
                         ["Stop in HVN $178.20 to $179.40", "Day's volume profile"]),
    ("I6", "swing"): ({"range": "heavy node", "kind": "HVN", "low": "177.60", "high": "179.40"}, {},
                      ["Stop in HVN $177.60 to $179.40", "Week's volume profile"]),
    ("T1", "intraday"): ({"obstacle": "183.60", "along": "0.45"}, {},
                         ["Untested resistance $183.60", "45% of the way to target"]),
    ("T1", "swing"): ({"obstacle": "183.60", "along": "0.45"}, {},
                      ["Untested resistance $183.60", "45% of the way to target"]),
    ("T2", "intraday"): ({"obstacle": "182.90", "along": "0.36", "obstacle_name": "Day's POC",
                          "obstacle_kind": "POC"}, {"_kind": "node"}, ["Day's POC $182.90", "36% of the way to target"]),
    ("T2", "swing"): ({"obstacle": "186.00", "along": "0.30", "obstacle_name": "50-day average",
                       "obstacle_kind": "average"}, {"target": "200.00", "_kind": "average", "_days": "50"},
                      ["50-day average $186.00", "30% of the way to target"]),
    ("T3", "intraday"): ({"wall_price": "183.40", "wall_usd": "1100000"}, {},
                         ["Sell wall $1.1M at $183.40", "43% of the way to target"]),
    ("T5", "intraday"): ({"path": "8.00", "room": "2.10", "atr_1d": "9.50", "day_range": "7.40"}, {},
                         ["Target $8.00 away", "Day range $7.40 at entry", "Daily ATR $9.50: $2.10 left"]),
    ("T5", "swing"): ({"path_atr_1w": "1.2", "atr_1w": "29.00"}, {"target": "215.00"},
                      ["Target $35.00 away", "Weekly ATR $29.00"]),
    ("T6", "intraday"): ({"inside": "5.00", "path": "8.00", "poc": "183.20", "vah": "185.40", "val": "179.00"}, {},
                         ["$5.00 of $8.00 to target in HVNs", "Day's POC $183.20, VAH $185.40"]),
    ("T6", "swing"): ({"inside": "24.90", "path": "35.00", "poc": "192.10", "vah": "198.60", "val": "181.00"},
                      {"target": "215.00"}, ["$24.90 of $35.00 to target in HVNs", "Week's POC $192.10, VAH $198.60"]),
    ("D1", "intraday"): ({"oi_pct": "2.6", "oi_usd": "14000000", "oi_window": "4h", "cvd_perps_pct": "-3.1",
                          "flow_window": "1h"}, {}, ["Open interest +2.6% in 4h, +$14M", "Perps net selling 3.1% in 1h"]),
    ("D1", "swing"): ({"oi_pct": "3.1", "oi_usd": "17000000", "oi_window": "24h", "cvd_perps_pct": "-2.6",
                       "flow_window": "4h"}, {}, ["Open interest +3.1% in 24h, +$17M", "Perps net selling 2.6% in 4h"]),
    ("D4", "intraday"): ({"cvd_perps_pct": "-3.1", "window": "1h"}, {}, ["Perps net selling 3.1% in 1h"]),
    ("D4", "swing"): ({"cvd_perps_pct": "-2.4", "window": "24h"}, {}, ["Perps net selling 2.4% in 24h"]),
    ("D5", "intraday"): ({"asks_usd": "2600000", "bids_usd": "1100000", "times": "2.36", "zone": "1.20"}, {},
                         ["Asks $2.6M, bids $1.1M: 2.4×", "Within $1.20 of price"]),
    ("D8", "intraday"): ({"spot_cvd_pct": "-2.6", "cvd_perps_pct": "-3.1", "window": "1h"}, {},
                         ["Spot net selling 2.6% in 1h", "Perps net selling 3.1% in 1h"]),
    ("D8", "swing"): ({"spot_cvd_pct": "-2.6", "cvd_perps_pct": "-3.1", "window": "4h"}, {},
                      ["Spot net selling 2.6% in 4h", "Perps net selling 3.1% in 4h"]),
    ("D9", "intraday"): ({"usd": "-4.30", "atr": "2.40", "volume_x": "2.4", "window": "1h"}, {},
                         ["Down $4.30 in 1h, 1h ATR $2.40", "Volume 2.4× usual"]),
    ("D9", "swing"): ({"usd": "-15.20", "atr": "9.50", "volume_x": "2.1", "window": "24h"}, {},
                      ["Down $15.20 in 24h, daily ATR $9.50", "Volume 2.1× usual"]),
    ("D10", "intraday"): ({"hl_cvd_pct": "-2.8", "window": "1h"}, {}, ["Hyperliquid net selling 2.8% in 1h"]),
    ("D10", "swing"): ({"hl_cvd_pct": "-2.3", "window": "24h"}, {}, ["Hyperliquid net selling 2.3% in 24h"]),
    ("D11", "intraday"): ({"extreme": "184.20", "extreme_t": AT_14, "cvd_at_extreme": "3100000",
                           "cvd_earlier_peak": "4600000", "unit": "1h"}, {},
                          ["New high $184.20 at 14:00 UTC", "Perps CVD $3.1M, prior peak $4.6M"]),
    ("D11", "swing"): ({"extreme": "186.90", "extreme_t": FEB_24, "cvd_at_extreme": "8400000",
                        "cvd_earlier_peak": "11200000", "unit": "4h"}, {},
                       ["New high $186.90 Feb 24", "Perps CVD $8.4M, prior peak $11.2M"]),
    ("G3", "intraday"): ({"move_pct": "1.2", "cvd_perps_pct": "3.0", "spot_cvd_pct": "-2.4", "window": "1h"}, {},
                         ["Up 1.2% in 1h, perps buying 3.0%", "Spot net selling 2.4% in 1h"]),
    ("G3", "swing"): ({"move_pct": "2.6", "cvd_perps_pct": "3.0", "spot_cvd_pct": "-2.4", "window": "4h"}, {},
                      ["Up 2.6% in 4h, perps buying 3.0%", "Spot net selling 2.4% in 4h"]),
    ("G4", "intraday"): ({"oi_pct": "2.6", "oi_usd": "14000000", "oi_window": "4h", "rate_now": "0.0000520548",
                          "rate_fired": "now"}, {}, ["Open interest +2.6% in 4h, +$14M", "Longs pay 45.6%/yr funding now"]),
    ("G4", "swing"): ({"oi_pct": "3.4", "oi_usd": "19000000", "oi_window": "24h", "rate_mean_24h": "0.0000479452",
                       "rate_fired": "mean_24h"}, {},
                      ["Open interest +3.4% in 24h, +$19M", "Longs pay 42.0%/yr, 24h average"]),
    ("G2", "intraday"): ({"move_pct": "1.4", "oi_pct": "-2.2", "oi_usd": "-12000000", "cvd_perps_pct": "2.2",
                          "window": "1h"}, {}, ["Up 1.4% in 1h, OI −2.2% (−$12M)", "Perps net buying 2.2% in 1h"]),
    ("G2", "swing"): ({"move_pct": "4.1", "oi_pct": "-2.8", "oi_usd": "-15000000", "cvd_perps_pct": "2.0",
                       "window": "24h"}, {}, ["Up 4.1% in 24h, OI −2.8% (−$15M)", "Perps net buying 2.0% in 24h"]),
    ("G13", "intraday"): ({"ratio": "2.9", "share": "0.9"}, {}, ["Binance long/short ratio 2.9", "Top 10% of its 30 days"]),
    ("G13", "swing"): ({"ratio": "2.9", "share": "0.9"}, {}, ["Binance long/short ratio 2.9", "Top 10% of its 30 days"]),
    ("D2", "intraday"): ({"rate": "0.00014954", "r_per_hour": "0.0224"}, {},
                         ["Longs pay 131%/yr, stop $1.20", "0.02R an hour at your stop"]),
    ("D2", "swing"): ({"rate": "0.0000600457", "r_per_day": "0.199"}, {"stop": "178.70"},
                      ["Longs pay 52.6%/yr, stop $1.30", "0.2R a day at your stop"]),
    ("D6", "intraday"): ({"premium_pct": "0.12", "p90_pct": "0.09", "p10_pct": "-0.02"}, {},
                         ["Perp 0.12% over spot", "Over 0.09% only 10% of 7 days"]),
    ("D6", "swing"): ({"premium_pct": "0.12", "p90_pct": "0.09", "p10_pct": "-0.02"}, {},
                      ["Perp 0.12% over spot", "Over 0.09% only 10% of 7 days"]),
    ("D7", "intraday"): ({"adx_shown": "31", "unit": "4h"}, {}, ["Strong 4h downtrend, ADX 31"]),
    ("D7", "swing"): ({"adx_shown": "31", "unit": "1d"}, {}, ["Strong daily downtrend, ADX 31"]),
    ("G10", "intraday"): ({"adx_shown": "31", "unit": "4h"}, {}, ["BTC strong 4h downtrend, ADX 31"]),
    ("G10", "swing"): ({"adx_shown": "31", "unit": "1d"}, {}, ["BTC strong daily downtrend, ADX 31"]),
    ("G5", "intraday"): ({"close": "191.50", "ema20": "180.00", "atr": "5.10", "adx_shown": "17", "unit": "4h"}, {},
                         ["$11.50 over 4h EMA 20, ADX 17", "4h ATR $5.10"]),
    ("G5", "swing"): ({"close": "200.00", "ema20": "180.00", "atr": "9.50", "adx_shown": "17", "unit": "1d"}, {},
                      ["$20.00 over daily EMA 20, ADX 17", "Daily ATR $9.50"]),
    ("I7", "intraday"): ({"atr_1h": "5.10", "atr_1h_x_usual": "2.125"}, {}, ["1h ATR $5.10, 2.1× usual hour", "Stop $1.20 away"]),
    ("I7", "swing"): ({"volatility_x_90d": "2.3", "atr_1d": "9.50"}, {},
                      ["Day range 2.3× its 90 days", "Stop $1.20, daily ATR $9.50"]),
    ("G12", "swing"): ({"volatility_x_90d": "0.6", "atr_1h": "1.90", "usual_hour": "2.60"}, {"stop": "177.90"},
                       ["Day range 0.6× its 90 days", "1h ATR $1.90", "Stop $2.10, usual hour $2.60"]),
    ("I8", "intraday"): ({"dvol": "58.3", "rank": "0.8", "implied_pct": "0.62", "stop_pct": "0.41"}, {"_coin": "BTC"},
                         ["BTC DVOL 58, top 20% of 30 days", "Implies 0.6% an hour, stop 0.4%"]),
    ("I8", "swing"): ({"dvol": "58.3", "rank": "0.8", "implied_pct": "3.04", "stop_pct": "2.2"}, {"_coin": "BTC"},
                      ["BTC DVOL 58, top 20% of 30 days", "Implies 3.0% a day, stop 2.2%"]),
    ("D3", "intraday"): ({"level": "181.50", "atr": "2.40", "unit": "1h"}, {"_level": "Yesterday's high"},
                         ["Yesterday's high $181.50", "$1.50 ahead, 1h ATR $2.40"]),
    ("D3", "swing"): ({"level": "183.20", "atr": "5.10", "unit": "4h"}, {"_level": "Weekly high"},
                      ["Weekly high $183.20", "$3.20 ahead, 4h ATR $5.10"]),
    ("G6", "intraday"): ({"level": "181.10", "broken_close_ms": AT_14}, {},
                         ["Broke under $181.10 at 14:00 UTC", "Entry $1.10 under it"]),
    ("G6", "swing"): ({"level": "184.30", "broken_close_ms": FEB_24}, {},
                      ["Broke under $184.30 on Feb 24", "Entry $4.30 under it"]),
    ("G11", "intraday"): ({"liquidation": "178.10", "atr_1h": "2.40"}, {},
                          ["Liquidation $178.10", "$0.70 past stop, 1h ATR $2.40"]),
    ("G11", "swing"): ({"liquidation": "178.10", "atr_1h": "2.40"}, {},
                       ["Liquidation $178.10", "$0.70 past stop, 1h ATR $2.40"]),
    ("UR-2", "intraday"): ({"liquidation": "178.10", "moved": "178.90", "hours": 24}, {},
                           ["Liquidation $178.10, stop $178.80", "Funding moves it to $178.90 in 24h"]),
    ("UR-2", "swing"): ({"liquidation": "178.10", "moved": "178.90", "hours": 72}, {},
                        ["Liquidation $178.10, stop $178.80", "Funding moves it to $178.90 in 72h"]),
    ("G7", "swing"): ({"hours": 30, "closed": False, "reopen_ms": MONDAY_1430}, {"_coin": "xyz:NVDA"},
                      ["NVDA market closes in 30h", "Closed until Monday 14:30 UTC"]),
    ("G8", "intraday"): ({"release": "CPI"}, {"_figures": {"event": "CPI", "when": "5h"}}, ["CPI 5h after your entry"]),
    ("G8", "swing"): ({"release": "FOMC"}, {"_figures": {"event": "FOMC", "when": "3 days"}},
                      ["FOMC 3 days after your entry"]),
    ("G9", "intraday"): ({"minutes": 40, "atr_1h_us": "3.10"}, {"stop": "178.20"},
                         ["US open 40 min after entry", "Stop $1.80, US-hours 1h ATR $3.10"]),
    ("Y1", "intraday"): ({"entries_today": 1, "day_if_stopped": "-13.95"}, {"_figures": {"nth": "2nd"}},
                         ["2nd order on SOL that day", "−$13.95 that day if stopped"]),
    ("Y1", "swing"): ({"entries_today": 1, "day_if_stopped": "-13.95"}, {"_figures": {"nth": "2nd"}},
                      ["2nd order on SOL that day", "−$13.95 that day if stopped"]),
    ("G1", "swing"): ({"atr_1d": "9.50"}, {"target": "185.70"}, ["Target $5.70 away", "Daily ATR $9.50"]),
    ("UR-1", "intraday"): ({"trades": 6, "net": "-84"}, {"stop": None}, ["−$84 on 6 trades without stop"]),
    ("UR-1", "swing"): ({"trades": 6, "net": "-84"}, {"stop": None}, ["−$84 on 6 trades without stop"]),
    ("UR-3", "intraday"): ({"unrealized": "-22", "profile_net": "-61", "profile_trades": 5}, {},
                           ["Adding to SOL at −$22", "−$61 on 5 such adds"]),
    ("UR-3", "swing"): ({"unrealized": "-22", "profile_net": "-61", "profile_trades": 5}, {},
                        ["Adding to SOL at −$22", "−$61 on 5 such adds"]),
    ("UR-4", "intraday"): ({"count": 6, "limit": 5}, {}, ["6th trade opened that day, limit 5"]),
    ("UR-4", "swing"): ({"count": 6, "limit": 5}, {}, ["6th trade opened that day, limit 5"]),
    ("PROFILE", "intraday"): ({"profile": {"dollars": "-212"}},
                              {"_figures": {"name": "Longs on alts after 18:00 UTC", "n": "14"}},
                              ["Longs on alts after 18:00 UTC", "−$212 on 14 such trades"]),
    ("PROFILE", "swing"): ({"profile": {"dollars": "-212"}},
                           {"_figures": {"name": "Longs on alts after 18:00 UTC", "n": "14"}},
                           ["Longs on alts after 18:00 UTC", "−$212 on 14 such trades"]),
}
#: THE SPEC'S ROWS NOT BUILT HERE: D4S, a new rule (separate work)
NOT_BUILT = {("D4S", "intraday"), ("D4S", "swing")}


def _last(fid, h, values, extra, *, side="long", r="-1.00", net="-38.20"):
    extra = dict(extra)
    figures = dict(extra.pop("_figures", {}))
    if "_level" in extra:
        figures["level"] = extra.pop("_level")
    if "_days" in extra:
        figures["days"] = extra.pop("_days")
    coin = extra.pop("_coin", "SOL")
    kind = extra.pop("_kind", None)
    ticket = {**SOL, "side": side, **extra}
    return {"coin": coin, "side": side, "closed_ms": CLOSED, "r": r, "net": net, "horizon": h, "values": values,
            "figures": figures, "left_kind": kind, "ticket": ticket}


def _proposal(fid, h, last=None, kind="trace costs"):
    p = {"kind": kind, "unit": f"{fid}@{h}", "kept": "-0.35", "n1": 103, "n0": 17, "w1": 40, "w0": 9, "diff": "-0.70",
         "since_ms": SINCE}
    return dict(p, last=last) if last is not None else p


# -- the spec, every rule-horizon -------------------------------------------------------------------------------------

def test_the_spec_has_eighty_rule_horizons_and_every_built_one_has_a_renderer():
    assert len(SPEC) + len(NOT_BUILT) == 80
    assert {f for f, _h in SPEC} == set(q.RENDER)


@pytest.mark.parametrize("key", sorted(SPEC))
def test_each_rule_horizon_says_the_spec_s_lines_within_36_characters(key):
    fid, h = key
    values, extra, lines = SPEC[key]
    got = q.metric(_proposal(fid, h, _last(fid, h, values, extra)))
    assert got == lines
    assert all(len(x) <= q.MAX_LINE for x in got)


#: THE SHORT'S LINES, MIRRORED (« Untested support », « net buying », « Shorts pay », « above »): the same values as a
#: short's fact records them (its CVD positive, its OI the same)
SHORT = {
    ("I2", "intraday"): ({"pool": "181.50", "atr_1h": "2.40"}, {"stop": "181.20", "_level": "Yesterday's high"},
                         ["Yesterday's high $181.50", "Stop $0.30 under it, 1h ATR $2.40"]),
    ("I3", "swing"): ({"pool": "180.80", "atr_1h": "2.40"}, {"stop": "181.20", "_level": "Weekly high"},
                      ["Weekly high $180.80", "Stop $0.40 above it, 1h ATR $2.40"]),
    ("I5", "intraday"): ({"resting_usd": "42000", "order_usd": "60000"}, {},
                         ["Asks near your stop $42K", "Your stop buys $60K"]),
    ("T1", "intraday"): ({"obstacle": "176.40", "along": "0.45"}, {"target": "172.00"},
                         ["Untested support $176.40", "45% of the way to target"]),
    ("T3", "intraday"): ({"wall_price": "176.60", "wall_usd": "1100000"}, {"target": "172.00"},
                         ["Buy wall $1.1M at $176.60", "43% of the way to target"]),
    ("T6", "intraday"): ({"inside": "5.00", "path": "8.00", "poc": "176.80", "vah": "181.00", "val": "174.60"},
                         {"target": "172.00"}, ["$5.00 of $8.00 to target in HVNs", "Day's POC $176.80, VAL $174.60"]),
    ("D1", "intraday"): ({"oi_pct": "2.6", "oi_usd": "14000000", "oi_window": "4h", "cvd_perps_pct": "3.1",
                          "flow_window": "1h"}, {}, ["Open interest +2.6% in 4h, +$14M", "Perps net buying 3.1% in 1h"]),
    ("D5", "intraday"): ({"asks_usd": "1100000", "bids_usd": "2600000", "times": "2.36", "zone": "1.20"}, {},
                         ["Bids $2.6M, asks $1.1M: 2.4×", "Within $1.20 of price"]),
    ("D9", "intraday"): ({"usd": "4.30", "atr": "2.40", "volume_x": "2.4", "window": "1h"}, {},
                         ["Up $4.30 in 1h, 1h ATR $2.40", "Volume 2.4× usual"]),
    ("D11", "intraday"): ({"extreme": "175.80", "extreme_t": AT_14, "cvd_at_extreme": "-3100000",
                           "cvd_earlier_peak": "-4600000", "unit": "1h"}, {},
                          ["New low $175.80 at 14:00 UTC", "Perps CVD −$3.1M, prior low −$4.6M"]),
    ("G3", "intraday"): ({"move_pct": "-1.2", "cvd_perps_pct": "-3.0", "spot_cvd_pct": "2.4", "window": "1h"}, {},
                         ["Down 1.2% in 1h, perps selling 3.0%", "Spot net buying 2.4% in 1h"]),
    ("G4", "intraday"): ({"oi_pct": "2.6", "oi_usd": "14000000", "oi_window": "4h", "rate_now": "-0.0000520548",
                          "rate_fired": "now"}, {}, ["Open interest +2.6% in 4h, +$14M", "Shorts pay 45.6%/yr funding now"]),
    ("G2", "swing"): ({"move_pct": "-4.1", "oi_pct": "-2.8", "oi_usd": "-15000000", "cvd_perps_pct": "-2.0",
                       "window": "24h"}, {}, ["Down 4.1% in 24h, OI −2.8% (−$15M)", "Perps net selling 2.0% in 24h"]),
    ("G13", "swing"): ({"ratio": "0.4", "share": "0.95"}, {}, ["Binance long/short ratio 0.4", "Bottom 5% of its 30 days"]),
    ("D2", "intraday"): ({"rate": "-0.00014954", "r_per_hour": "0.0224"}, {"stop": "181.20"},
                         ["Shorts pay 131%/yr, stop $1.20", "0.02R an hour at your stop"]),
    ("D6", "intraday"): ({"premium_pct": "-0.12", "p90_pct": "0.09", "p10_pct": "-0.08"}, {},
                         ["Perp 0.12% under spot", "Under −0.08% only 10% of 7 days"]),
    ("D7", "swing"): ({"adx_shown": "31", "unit": "1d"}, {}, ["Strong daily uptrend, ADX 31"]),
    ("G5", "intraday"): ({"close": "168.50", "ema20": "180.00", "atr": "5.10", "adx_shown": "17", "unit": "4h"}, {},
                         ["$11.50 under 4h EMA 20, ADX 17", "4h ATR $5.10"]),
    ("D3", "intraday"): ({"level": "178.50", "atr": "2.40", "unit": "1h"}, {"_level": "Yesterday's low"},
                         ["Yesterday's low $178.50", "$1.50 ahead, 1h ATR $2.40"]),
    ("G6", "swing"): ({"level": "175.70", "broken_close_ms": FEB_24}, {},
                      ["Broke above $175.70 on Feb 24", "Entry $4.30 above it"]),
}


@pytest.mark.parametrize("key", sorted(SHORT))
def test_a_short_s_lines_are_the_long_s_mirrored(key):
    fid, h = key
    values, extra, lines = SHORT[key]
    assert q.metric(_proposal(fid, h, _last(fid, h, values, extra, side="short"))) == lines


def test_btc_s_distances_are_in_its_own_decimals():
    last = _last("I1", "intraday", {"atr_1h": "640"}, {"entry": "97120", "stop": "96000", "target": "99000"},
                 )
    assert q.metric(_proposal("I1", "intraday", dict(last, coin="BTC"))) == ["Stop $1,120 away", "1h ATR $640"]


# -- the message: « Your last », the title, the fallback ----------------------------------------------------------------

T5_VALUES = {"path": "8.00", "room": "2.10", "atr_1d": "9.50", "day_range": "7.40"}


def test_the_message_says_his_last_trade_its_values_then_the_four_validated_lines():
    """The metric capture's T5 intraday (`scripts/make_session_tg_metric.py`): « Your last » above the values, a blank
    line, the stats; the title « Target past the day's range » (no « today » about an older trade)."""
    p = _proposal("T5", "intraday", _last("T5", "intraday", T5_VALUES, {}, r="-0.96"))
    assert q.plain(q.text(p, "trace")).split("\n") == [
        "Review · Target past the day's range", "", "Your last: SOL long, Feb 25, −1.0R", "Target $8.00 away",
        "Day range $7.40 at entry", "Daily ATR $9.50: $2.10 left", "", "0.35R worse per order with it",
        "Won 40/103 with it, 9/17 without", "Your intraday orders since Dec 18", "Seen 0.70R, reduced for sample size",
        "", "Show in orange on intraday orders?"]


def test_your_last_says_r_with_one_decimal_or_dollars_without_a_stop():
    assert q.last_line(_last("I1", "swing", {}, {}, r="0.84")) == "Your last: SOL long, Feb 25, +0.8R"
    assert q.last_line(_last("I1", "swing", {}, {}, r="-1.00")) == "Your last: SOL long, Feb 25, −1.0R"
    assert q.last_line(_last("UR-1", "swing", {}, {}, r=None, net="-38.20")) == "Your last: SOL long, Feb 25, −$38"
    assert q.last_line(dict(_last("D9", "swing", {}, {}, side="short"), coin="xyz:NVDA")) == \
        "Your last: NVDA short, Feb 25, −1.0R"
    #: NOT KNOWN WHOLE: no line, the former message
    assert q.last_line(None) is None and q.last_line(dict(_last("I1", "swing", {}, {}), side=None)) is None


def test_the_title_is_the_ticket_s_label_for_his_side_by_the_row_s_kind():
    def title(fid, h, side="long", kind=None, figures=None):
        last = dict(_last(fid, h, {}, {}, side=side), left_kind=kind, figures=figures or {})
        return q.title_of(_proposal(fid, h, last))
    assert title("D1", "intraday") == "Shorts piling in" and title("D1", "intraday", "short") == "Longs piling in"
    assert title("T1", "intraday", kind="node") == "Busy prices before target"
    assert title("T1", "swing", "short") == "Low before target"
    assert title("Y1", "swing", figures={"nth": "3rd"}) == "3rd order that day"
    #: THE BOLD TITLE IN FULL, never bound to 36 characters (the validated capture's own holds 37)
    assert title("G11", "swing") == "Liquidation right behind stop"
    assert title("T2", "swing", kind="average", figures={"days": "200"}) == "200-day average before target"
    assert title("T2", "swing", kind="average", figures={}) == "Obstacle on the way"
    #: WITHOUT HIS TRADE: the former title; I2 by its fact, never its band (the journal's chip too)
    assert q.title_of(_proposal("D1", "swing")) == "Other side piling in"
    assert q.title("I2:amber", "swing") == "Stop likely hit"


def test_a_value_missing_says_the_whole_former_line_never_a_partial_one():
    values = dict(T5_VALUES)
    del values["room"]
    p = _proposal("T5", "intraday", _last("T5", "intraday", values, {}))
    assert q.metric(p) is None
    assert q.body(p)[:3] == ["Your last: SOL long, Feb 25, −1.0R", "Needs more than a usual day has left", ""]
    #: AN ITEM KEPT BEFORE THE VALUES (no `values`), ANOTHER HORIZON'S REVIEW, A LINE OVER 36: the former line
    assert q.metric(_proposal("T5", "intraday", dict(_last("T5", "intraday", {}, {}), values=None))) is None
    assert q.metric(_proposal("T5", "intraday", _last("T5", "swing", T5_VALUES, {}))) is None
    long_name = _last("T2", "intraday", {"obstacle": "1", "along": "0.4", "obstacle_name": "x" * 30}, {})
    assert q.metric(_proposal("T2", "intraday", long_name)) is None


def test_an_older_night_s_proposal_reads_as_the_validated_capture():
    p = _proposal("G10", "swing", kind="to trace")
    assert q.body(p)[0] == "Strong daily BTC trend against you" and len(q.body(p)) == 5
    assert q.title_of(p) == "BTC against you"


def test_every_line_of_every_message_but_its_title_holds_36_characters():
    for (fid, h), (values, extra, _lines) in SPEC.items():
        for side in ("long", "short"):
            for kind in ("trace costs", "to trace"):
                p = _proposal(fid, h, _last(fid, h, values, extra, side=side, r="-12.34"), kind)
                for answer in (None, "y"):
                    for line in q.plain(q.text(p, "amber", answer=answer, at_ms=CLOSED)).split("\n")[1:]:
                        assert len(line) <= q.MAX_LINE, (fid, h, line)


def test_every_rule_horizon_of_the_validated_table_is_askable_with_its_values():
    """I5, I6, T3, T6, D5, D10, D11, G13, I8, G7, G8 and G9 included (no former line): asked with his last trade and
    every value; D4S not built; I2 never, its bands fixed by design (adversarial review of #1792 c7225082)."""
    assert set(SPEC) == q.VALIDATED and not NOT_BUILT & q.VALIDATED
    for (fid, h), (values, extra, _lines) in SPEC.items():
        p = _proposal(fid, h, _last(fid, h, values, extra))
        if fid == "I2":
            assert not any(q.askable(dict(p, unit=f"{u}@{h}")) for u in ("I2", "I2:red", "I2:amber"))
            continue
        assert q.askable(p), (fid, h)
        assert q.split(p["unit"]) in q.TABLE or q.body(p)[1:len(_lines) + 1] == _lines


def test_every_unit_the_bot_can_ask_is_one_his_answer_moves_on_the_served_version():
    """ADVERSARIAL REVIEW OF #1792 (c7225082), issue 2: I2 was asked and its answer never applied. Every (fact, horizon)
    the bot can ask, in the former table or the validated one, is a unit `apply_decided` moves on the served version:
    « Show » a trace row, « Hide » a shown one."""
    import copy
    from openinterests.preorder import catalogue as cm
    served = cm.load()
    for fid, h in sorted(set(q.TABLE) | q.VALIDATED):
        row = served.row(fid, h)
        if row is None or not (row.get("trace_only") or row.get("colour") in ("amber", "red")):
            continue
        p = _proposal(fid, h, _last(fid, h, *SPEC.get((fid, h), ({}, {}))[:2]))
        if not q.askable(p):
            assert fid == "I2", (fid, h)
            continue
        state = "shown" if row.get("trace_only") else "trace"
        doc = copy.deepcopy(served.doc)
        cm.split_decided(doc, {p["unit"]: {"state": state}})
        cm.apply_decided(doc, {p["unit"]: {"state": state}})
        assert bool(cm.Catalogue(doc).row(fid, h).get("trace_only")) is (state == "trace"), (fid, h)


def test_the_night_never_proposes_i2_s_bands():
    from openinterests.coach import versions as vs
    from openinterests.preorder import catalogue as cm
    doc = cm.load().doc
    from decimal import Decimal
    e = {"n1": 40, "n0": 20, "diff": Decimal("-0.5"), "kept": Decimal("0.3"), "w1": 10, "w0": 8, "first_ms": SINCE}
    got = vs._proposals(doc, {"I2:red@swing": e, "I2:amber@swing": e, "G10@swing": e})
    assert [p["unit"] for p in got] == ["G10@swing"]


def test_a_fact_without_a_former_line_and_its_values_missing_is_not_asked_that_week_never_partial(tmp_path):
    from tests.test_coach_question import MONDAY, Bot, _ask, _week
    values = {"wall_price": "183.40"}                              # T3's wall dollars not recorded
    missing = _proposal("T3", "intraday", _last("T3", "intraday", values, {}))
    whole = _proposal("T3", "intraday", _last("T3", "intraday", dict(values, wall_usd="1100000"), {}))
    assert not q.askable(missing) and not q.askable(_proposal("T3", "intraday")) and q.askable(whole)
    #: A FACT OF THE FORMER TABLE STAYS ASKED WITH ITS FORMER LINE
    assert q.askable(_proposal("T5", "intraday", _last("T5", "intraday", {}, {})))
    _week(tmp_path, MONDAY, [missing])
    bot = Bot()
    assert _ask(tmp_path, bot, MONDAY)["asked"] == 0 and bot.sent == [] and q.asked(tmp_path) == []
    #: THE NEXT WEEK'S NIGHT PROPOSES IT AGAIN, WHOLE: asked
    assert q.due([whole], q.asked(tmp_path), {"decisions": {}}, "2027-W10") == [whole]


def test_an_older_night_s_i2_band_proposal_is_never_sent_from_spotting_s_run(tmp_path):
    """A week file written before the fix (an `I2:red@intraday` proposal): spotting's run sends nothing for it."""
    from openinterests.coach import person
    from openinterests.spotting import send as sd
    from tests.test_coach_question import ASK_NOW, MONDAY, Telegram, _script, _week
    values, extra, _lines = SPEC[("I2", "intraday")]
    p = dict(_proposal("I2", "intraday", _last("I2", "intraday", values, extra), kind="to trace"),
             unit="I2:red@intraday")
    folder = tmp_path / "testnet" / "coach" / person.read()["person"]
    _week(folder, MONDAY, [p])
    env = {"OI_MOMENTUM_DIR": str(tmp_path), "OI_NETWORK": "testnet", sd.OPERATOR_ENV: "0x" + "ab" * 20,
           sd.TOKEN_ENV: "123:abc", sd.CHAT_ENV: "4242"}
    tg = Telegram()
    assert _script().main(env, ["--ask-now"], clock=lambda: ASK_NOW / 1000, call=tg) == 0
    assert tg.calls == [] and q.asked(folder) == []


# -- the record and the night ---------------------------------------------------------------------------------------

def _fired_rows():
    from tests.test_preorder_facts import ROWS
    return [(fid, h, side) for fid, h in ROWS for side in ("long", "short")]


@pytest.mark.parametrize("fid,h,side", _fired_rows())
def test_what_each_fact_records_when_it_fires_is_enough_for_its_lines(fid, h, side):
    """EVERY ROW OF THE SERVED VERSION, LONG AND SHORT, ON ITS FACTS FIXTURE (`tests/test_preorder_facts.py`): the fact
    as the drawn line records it fires, and its values, figures and the ticket say its lines whole (the values the
    spec marked « to record » recorded: OI %, the move %, the node's kind, G5's close, EMA and ATR, the ATRs in dollars,
    G4's rate, the reopen)."""
    import json
    from tests.test_preorder_facts import fixture, run
    o, m, acc = fixture(fid, h, side)
    f = json.loads(json.dumps(run(o, m, acc)[fid], default=str))
    assert f["fired"], f
    horizon = f["horizon"]
    last = {"coin": o["coin"], "side": side, "closed_ms": CLOSED, "r": "-1.00", "net": "-10", "horizon": horizon,
            "values": f["values"], "figures": f["figures"], "left_kind": f["left_kind"],
            "ticket": {k: None if o.get(k) is None else str(o[k]) for k in ("side", "entry", "stop", "target")}}
    if fid not in q.RENDER:
        return
    lines = q.metric(_proposal(fid, horizon, last))
    if fid in ("UR-1", "UR-3") and not f["figures"]:
        #: A RULE WITHOUT A PAST (PO-REQ-29): no proof recorded, the former line
        assert lines is None
        return
    assert lines, (fid, h, side, f["values"], f["figures"])
    assert all(len(x) <= q.MAX_LINE for x in lines)


def _said(f, order, side="long"):
    import json
    f = json.loads(json.dumps(f, default=str))
    last = {"coin": order["coin"], "side": side, "closed_ms": CLOSED, "r": "-1", "net": "-1", "horizon": f["horizon"],
            "values": f["values"], "figures": f["figures"], "left_kind": f["left_kind"],
            "ticket": {k: None if order.get(k) is None else str(order[k]) for k in ("side", "entry", "stop", "target")}}
    return q.metric(_proposal(f["id"], f["horizon"], last))


def test_the_profile_facts_record_the_node_s_kind_the_poc_and_the_value_area():
    from openinterests.preorder.facts import evaluate as reviewed
    from tests.test_preorder_profiles import AT, CAT, DAY0, INTRADAY, SWING, WEEK0, mapped, run, session, ticket
    o = ticket(at_ms=AT, stop="650")
    assert _said(run("I6", mapped(day=session(DAY0, val=648.0, vah=664.0)), stop="650"), o) == [
        "Stop inside the value area", "VAL $648.00, VAH $664.00", "Day's volume profile"]
    week = mapped(week=session(WEEK0, val=600.0, vah=610.0, heavy=[(649.0, 652.0, 650.5)]))
    assert _said(run("I6", week, h=SWING, stop="650"), o) == ["Stop in HVN $649.00 to $652.00", "Week's volume profile"]
    o = ticket(at_ms=AT, target="672")
    t6 = run("T6", mapped(day=session(DAY0, poc=663.0, vah=669.0, heavy=[(662.0, 668.2, 665.0)])), target="672")
    assert _said(t6, o) == [f"$6.20 of ${D(672) - D(o['entry']):.2f} to target in HVNs", "Day's POC $663.00, VAH $669.00"]
    t1 = run("T1", mapped(day=session(DAY0, poc=640.0, prev_poc=664.0)), target="672")
    assert t1["values"]["obstacle_kind"] == "POC" and _said(t1, o)[0] == "Yesterday's POC $664.00"
    day = session(DAY0, poc=665.0, vah=675.0, heavy=[(664.5, 665.5, 665.0), (667.5, 668.5, 668.0)])
    facts = reviewed(ticket(at_ms=AT, target="680"), mapped(day=day), None, INTRADAY, CAT)
    t2 = next(f for f in facts if f["id"] == "T2")
    assert _said(t2, ticket(at_ms=AT, target="680"))[0] == "Day's HVN $668.00"


def test_g7_records_the_reopen_after_the_close():
    from tests.test_preorder_sessions import SWING, fact, ny, stock, ticket
    o = ticket(coin="xyz:MSTR", at_ms=ny("2026-12-16T15:00"))
    assert _said(fact("G7", o, stock(), SWING), o) == ["MSTR market closes in 49h", "Closed until Monday 14:30 UTC"]
    o = ticket(coin="xyz:MSTR", at_ms=ny("2026-12-19T12:00"))
    assert _said(fact("G7", o, stock(), SWING), o) == ["MSTR market closed", "Closed until Monday 14:30 UTC"]


def test_the_join_keeps_each_fired_fact_s_values_figures_kind_and_the_ticket(tmp_path):
    from tests.test_coach_join import T, drawn, entry, entry_order, joined, long_trade, with_cloid
    line = drawn(T - 5_000, fired=("T2",))
    line["facts"][0].update(figures={"price": "$182.90", "along": "36"}, left_kind="node",
                            values={"obstacle": "182.90", "along": "0.36", "obstacle_name": "Day's POC"})
    line["ticket"] = {"side": "long", "type": "limit", "entry": "180", "stop": "178.8", "target": "188", "size": "2"}
    rows, _kept, _said = joined(tmp_path, long_trade(T, oid=11), [entry(T - 1_000, "c1")], [line],
                                with_cloid(entry_order(11, T - 900), "c1"))
    (it,) = rows[0]["reviews"]
    assert it["facts"] == {"T2": {"figures": {"price": "$182.90", "along": "36"}, "left_kind": "node",
                                  "values": {"obstacle": "182.90", "along": "0.36", "obstacle_name": "Day's POC"}}}
    assert it["ticket"] == {"side": "long", "entry": "180", "stop": "178.8", "target": "188"}


def _row(closed_ms, *, fired=("D1",), r="-1.00", net="-12.00", side="Long", coin="SOL", horizon="swing"):
    item = {"horizon": horizon, "fired": list(fired), "ran": [], "colours": {},
            "facts": {f: {"values": {"oi_pct": "2.6"}, "figures": {}, "left_kind": None} for f in fired},
            "ticket": {"side": side.lower(), "entry": "180"}}
    return {"k": f"{coin}@{closed_ms}", "coin": coin, "side": side, "closed_ms": closed_ms, "r": r, "net": net,
            "review": "reviewed", "reviews": [item]}


def test_each_unit_s_last_is_his_newest_real_trade_with_it_a_trade_without_a_stop_included():
    rows = [_row(CLOSED - 3 * 86_400_000), _row(CLOSED, r=None, net="-38.20", side="Short", coin="ETH"),
            _row(CLOSED + 86_400_000, fired=("I1",)), dict(_row(CLOSED + 2 * 86_400_000), review="not read")]
    got = fx.lasts(rows)
    assert (got["D1@swing"]["coin"], got["D1@swing"]["side"], got["D1@swing"]["r"], got["D1@swing"]["net"]) == (
        "ETH", "short", None, "-38.20")
    assert got["D1@swing"]["values"] == {"oi_pct": "2.6"} and got["D1@swing"]["ticket"]["side"] == "short"
    assert got["I1@swing"]["closed_ms"] == CLOSED + 86_400_000
    #: OVER HIS ACCOUNTS: the newest
    assert fx.latest({"a": got, "b": {"D1@swing": dict(got["D1@swing"], closed_ms=CLOSED + 9)}})["D1@swing"][
        "closed_ms"] == CLOSED + 9


def test_a_replayed_original_is_never_his_last_trade():
    """The replays are the effects' samples (`samples`), never `lasts`' (an order never sent is no trade of his): the
    night gives `lasts` the store's rows only."""
    import inspect
    from openinterests.coach import night
    assert list(inspect.signature(fx.lasts).parameters) == ["rows", "combined"]
    assert "fx.lasts(acc[\"rows\"], combined=combined)" in inspect.getsource(night.person_pass)


def test_his_last_trade_comes_from_an_account_whose_insights_pass_is_complete_only(tmp_path, monkeypatch):
    """Adversarial review of #1792 (c7225082): an account whose pass read part of it (its rows old or none) never
    gives « Your last »; a complete one does."""
    from openinterests.coach import night
    seen = {}

    def next_version(*a, lasts=None, **k):
        seen["lasts"] = lasts
        return None, []
    monkeypatch.setattr(versions, "next_version", next_version)
    monkeypatch.setattr(night, "files", lambda *a, **k: [])

    def acc(status, rows):
        return {"rows": rows, "profiles": None, "lines": [], "entries": [], "said": {"insights": status}}
    accounts = {"0xa": acc("complete", [_row(CLOSED)]),
                "0xb": acc("pass partial", [_row(CLOSED + 86_400_000, coin="ETH")])}
    night.person_pass(tmp_path, accounts, now_ms=CLOSED + 2 * 86_400_000, read=None,
                      readers_of=lambda *a: ((lambda *x: []), (lambda *x: [])))
    assert seen["lasts"]["D1@swing"]["coin"] == "SOL"


def test_the_night_s_proposal_carries_his_last_trade():
    doc = cm.load().doc
    effects = {"D1@swing": {"kept": D("0.3"), "diff": D("0.5"), "n": D(10), "n1": 40, "n0": 20, "w1": 20, "w0": 9,
                            "first_ms": SINCE, "accounts": {}}}
    last = fx.lasts([_row(CLOSED)])
    [p] = versions._proposals(doc, effects, lasts=last)
    assert p["unit"] == "D1@swing" and p["last"]["closed_ms"] == CLOSED and p["last"]["coin"] == "SOL"
    [p] = versions._proposals(doc, effects)
    assert "last" not in p
