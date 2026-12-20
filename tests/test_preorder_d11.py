"""D11, PRICE AT A NEW EXTREME WITHOUT THE FLOW BEHIND IT (epic-pre-order-review, technical design 2.5.0, S5.3: AD-95;
AT-36). The facts pass keeps each market's last 100 closed hours of perps taker delta it already reads, in their own
file; the worker gives them to the map, its own input « Flow hours »; the map cuts the horizon's 24 candles (Hyperliquid's
own) closed by the kept series' last hour; D11 fires on a new extreme in the last three with the CVD under its earlier
peak and the entry within one ATR 1h. D11 joins the catalogue with v0004 (S5.5): here a version is the packaged one plus
its row as `CATALOGUE.md` writes it."""
from __future__ import annotations

import copy
from decimal import Decimal as D

from openinterests.market import horizon as hz
from openinterests.market import markets_facts as mf
from openinterests.preorder import catalogue as cm
from openinterests.preorder import facts as fx
from openinterests.preorder import map as pmap
from openinterests.preorder import worker as wk
from tests.test_markets_facts import NOW, Reader, perps_rows, spot_rows
from tests.test_preorder_facts import CLOSE, ticket, world

H, H4 = 3_600_000, 4 * 3_600_000


def with_row() -> cm.Catalogue:
    doc = copy.deepcopy(cm.load("v0003").doc)
    doc["rows"].append({"id": "D11", "family": "Flow", "horizons": ["intraday", "swing"], "colour": "amber",
                        "trace_only": False, "order": 902,
                        "left": {"long": "Buyers fading", "short": "Sellers fading"},
                        "right": {"long": "New high, less buying", "short": "New low, less selling"}})
    return cm.Catalogue(doc)


CAT = with_row()
INTRADAY, SWING = (hz.INTRADAY, hz.TARGET_NEAR), (hz.SWING, "default")


# -- the facts pass's hours -----------------------------------------------------------------------------------------

def test_the_kept_hours_are_the_last_100_closed_aligned_a_missing_hour_none():
    end = NOW // H * H
    rows = {end - i * H: (D(i), D(1)) for i in range(1, 120) if i != 7}
    got = mf.flow_hours_of(rows, NOW)
    assert got["t_ms"] == end and len(got["delta"]) == mf.FLOW_HOURS
    assert got["delta"][-1] == "1" and got["delta"][0] == "100" and got["delta"][-7] is None
    assert mf.flow_hours_of("not served", NOW) is None and mf.flow_hours_of({}, NOW) is None


def test_the_pass_publishes_them_beside_its_document_and_keeps_a_market_not_valued(tmp_path):
    read = Reader()
    mf.run(tmp_path, ["AVAX", "SOL"], now_ms=NOW, read=read, daily_read=read, spot_rows=spot_rows, perps_rows=perps_rows)
    got = mf.load_hours(tmp_path)
    assert set(got) == {"AVAX", "SOL"} and got["AVAX"]["delta"][-1] == "20" and got["AVAX"]["t_ms"] == NOW // H * H
    assert "delta" not in str(mf.load(tmp_path)["markets"])                 # never in the document every page reads
    mf.run(tmp_path, ["AVAX", "SOL"], now_ms=NOW + H, read=read, daily_read=read, spot_rows=spot_rows,
           perps_rows=perps_rows, stop=lambda: True)
    assert mf.load_hours(tmp_path) == got


def test_the_worker_reads_the_file_when_it_changed(tmp_path):
    reads = wk.Reads(tmp_path)
    assert reads.flow_hours("AVAX") == "the facts pass's hours not kept"
    read = Reader()
    mf.run(tmp_path, ["AVAX"], now_ms=NOW, read=read, daily_read=read, spot_rows=spot_rows, perps_rows=perps_rows)
    assert reads.flow_hours("AVAX")["t_ms"] == NOW // H * H
    assert reads.flow_hours("SOL") == "no hours of the facts pass for the coin"


# -- the map's windows ----------------------------------------------------------------------------------------------

def candles(step, n, end, high=lambda i: 100, low=lambda i: 90):
    return [{"t": end - (n - i) * step, "o": D(95), "h": D(high(i)), "l": D(low(i)), "c": D(95), "v": D(1)}
            for i in range(n)]


def hours_given(end, delta=lambda i: "10", n=100):
    return {"t_ms": end, "delta": [delta(i) for i in range(n)]}


def test_the_map_cuts_24_candles_closed_by_the_kept_hour_a_4h_delta_the_sum_of_its_hours():
    end = CLOSE // H4 * H4
    got, state = pmap.flow_window(hours_given(CLOSE), candles(H, 40, CLOSE), candles(H4, 30, end), CLOSE)
    assert state["state"] == pmap.READ
    assert len(got["1h"]) == 24 and got["1h"][-1]["t"] == CLOSE - H and got["1h"][-1]["delta"] == "10"
    assert len(got["4h"]) == 24 and got["4h"][-1]["t"] == end - H4 and got["4h"][-1]["delta"] == "40"
    #: A KEPT HOUR AFTER THE CLOSE is never read: the window ends at the close
    later, _ = pmap.flow_window(hours_given(end + 2 * H), candles(H, 40, end + 2 * H), candles(H4, 30, end), end)
    assert later["1h"][-1]["t"] == end - H


def test_an_hour_missing_or_a_stale_file_is_flow_hours_not_read():
    end = CLOSE // H4 * H4
    got, _ = pmap.flow_window(hours_given(end, delta=lambda i: None if i == 99 else "1"), candles(H, 40, end),
                              candles(H4, 30, end), CLOSE)
    assert isinstance(got["1h"], str) and isinstance(got["4h"], str)
    _, state = pmap.flow_window(hours_given(end - 3 * H), candles(H, 40, end), candles(H4, 30, end), end)
    assert state["state"] == pmap.NOT_READ
    assert pmap.flow_window("no hours of the facts pass for the coin", [], [], CLOSE)[1]["state"] == pmap.NOT_READ


# -- AT-36: the fact ------------------------------------------------------------------------------------------------

def window(highs, deltas, lows=None, unit_step=H):
    return [{"t": CLOSE - (24 - i) * unit_step, "h": str(h), "l": str((lows or [h - 20 for h in highs])[i]),
             "delta": str(d)} for i, (h, d) in enumerate(zip(highs, deltas))]


#: A NEW HIGH IN THE LAST THREE CANDLES (668 at the 23rd), THE CVD BELOW ITS EARLIER PEAK: buying faded
FADING = window([650] * 10 + [660] + [650] * 11 + [668, 655], [10] * 10 + [50] + [-10] * 13)
#: THE SAME HIGH WITH THE CVD AT A NEW PEAK
BACKED = window([650] * 10 + [660] + [650] * 11 + [668, 655], [10] * 22 + [100, 0])


def m_of(w, unit="1h", **over):
    return world(flow_hours={"t_ms": CLOSE, unit: w, "4h" if unit == "1h" else "1h": w},
                 inputs={**world()["inputs"], "Flow hours": {"state": "read", "age_s": 0, "why": None}}, **over)


def d11(order, m, h=INTRADAY):
    return next(f for f in fx.evaluate(order, m, None, h, CAT) if f["id"] == "D11")


def test_at36_fires_long_on_a_new_high_without_the_buying_within_an_atr_1h():
    got = d11(ticket(entry="667", stop="640"), m_of(FADING))
    assert got["fired"] and D(got["values"]["extreme"]) == D("668")
    assert not d11(ticket(entry="667", stop="640"), m_of(BACKED))["fired"]
    assert not d11(ticket(entry="660", stop="640"), m_of(FADING))["fired"]                 # 8 from the high, ATR 2


def test_at36_the_short_mirrored_on_lows():
    lows = [670] * 10 + [660] + [670] * 11 + [652, 665]
    w = window([680] * 24, [-10] * 10 + [-50] + [10] * 13, lows=lows)
    got = d11(ticket(side="short", entry="653", stop="690"), m_of(w))
    assert got["fired"] and D(got["values"]["extreme"]) == D("652")


def test_at36_swing_reads_the_four_hour_window():
    got = d11(ticket(entry="667", stop="600"), m_of(FADING, unit="4h"), SWING)
    assert got["fired"] and got["values"]["unit"] == "4h"


def test_at36_an_hour_missing_is_flow_hours_not_read_flows_unchanged():
    m = m_of("an hour of perps flow missing")
    got = d11(ticket(entry="667", stop="640"), m)
    assert not got["read"] and "Flow hours" in got["unread"] and m["inputs"]["Flows"]["state"] == "read"


def test_at36_no_binance_contract_not_applicable():
    assert not d11(ticket(entry="667", stop="640"), m_of(FADING, perps_market=False))["applicable"]


def test_v0003_runs_no_d11():
    assert "D11" not in {f["id"] for f in fx.evaluate(ticket(), m_of(FADING), None, INTRADAY, cm.load("v0003"))}
