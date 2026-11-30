"""THE MARKET READING, LOT 1 OF TRADING INTELLIGENCE (`openinterests-reviews/81-trading-intelligence/CADRAGE.md`,
revision 3, §6.1 and §7 lot 1): one market's readings the product already computes, assembled at an instant.

Each piece must equal what the existing reading returns for the same candles and the same capture — the facts pass
(`markets_facts.facts_of`), Markets' row (`columns.facts`), Data's questions (`readings`), the level matrix and its
key references (`levels`) — never a definition of its own; missing data is « not evaluable »; the universe counts are
checked by hand; and the module runs without loading an order, account, execution or network module."""
from __future__ import annotations

import ast
import os
import random
import subprocess
import sys
from decimal import Decimal as D
from pathlib import Path

import pytest

from openinterests.app import columns
from openinterests.ideas import system_rules
from openinterests.ideas.strategies import evaluate as ev
from openinterests.ideas.strategies import levels
from openinterests.market import markets_facts as mf
from openinterests.market import market_reading as mr
from openinterests.market import readings

MODULE = Path(mr.__file__)
H, H4, DAY = 3_600_000, 4 * 3_600_000, 86_400_000
#: THE INSTANT: a Thursday 13:30 UTC — mid-hour, mid-4h candle, mid-day
AT = 1_793_000_000_000 // DAY * DAY + 13 * H + 30 * 60_000
CAPTURE_AT = AT - 2 * 60_000
WINDOWS = ("1h", "4h", "24h", "7d")


def walk(last_open: int, step: int, n: int, *, drift: float, seed: int, start: str = "100") -> list:
    """`n` candles of `step` ms, the last opening at `last_open`, plus the candle still open after it (never closed at
    `AT`): a seeded random walk drifting `drift` % a candle, Decimal values as the product's caches hold them."""
    rnd, out, c = random.Random(seed), [], D(start)
    for i in range(n + 1):
        o = c
        c = (o * (1 + D(str(round(rnd.uniform(-1, 1) + drift, 3))) / 100)).quantize(D("0.001"))
        hi = (max(o, c) * (1 + D(str(round(rnd.uniform(0, 0.6), 3))) / 100)).quantize(D("0.001"))
        lo = (min(o, c) * (1 - D(str(round(rnd.uniform(0, 0.6), 3))) / 100)).quantize(D("0.001"))
        out.append({"t": last_open - (n - 1 - i) * step, "o": o, "h": hi, "l": lo, "c": c,
                    "v": D(rnd.randint(50, 150))})
    return out


def series(drift: float, seed: int, at: int = AT) -> dict:
    """A market's three series at `at`: 800 closed days (the pass's `markets_facts.DAYS`), 400 closed 4h candles, 800
    closed hours."""
    return {"daily": walk(at // DAY * DAY - DAY, DAY, 800, drift=drift, seed=seed),
            "four_hours": walk(at // H4 * H4 - H4, H4, 400, drift=drift, seed=seed + 1),
            "hours": walk(at // H * H - H, H, 800, drift=drift / 4, seed=seed + 2)}


def capture_line(*, oi="1000", funding="0.0000125", universe="Crypto", t_ms=CAPTURE_AT) -> dict:
    return {"t_ms": t_ms, "oi": D(oi), "funding": D(funding), "universe": universe}


BEFORE = {"1h": {"oi": D("990"), "t_ms": CAPTURE_AT - H}, "4h": {"oi": D("960"), "t_ms": CAPTURE_AT - H4},
          "24h": {"oi": D("1030"), "t_ms": CAPTURE_AT - DAY}, "7d": {"oi": D("999"), "t_ms": CAPTURE_AT - 7 * DAY}}


def product_row(coin: str, s: dict, cap: "dict | None", before: dict, at: int = AT) -> dict:
    """THE PRODUCT'S OWN ROW for the same candles and capture: the hourly facts pass on a `Reading`
    (`markets_facts.facts_of`, as `markets_facts.reading` builds it), then Markets' row (`columns.facts`) — the row
    Data's questions read."""
    r = ev.Reading(coin=coin, signal_candle_ms=at // H4 * H4 - H4, at_ms=at, daily=s["daily"],
                   four_hours=s["four_hours"], candles={"1h": s["hours"], "12h": "not read"},
                   spot={"1h": "not read"}, closed_at_ms=at // H * H)
    got, _why = mf.facts_of(r, "not read")
    ctx = {} if cap is None else {coin: [str(cap["oi"]), "100", None, str(cap["funding"]), "1000000"]}
    capture = {"t_ms": at - (AT - CAPTURE_AT), "ctx": ctx, "categories": {}}
    bases = {w: {coin: [str(b["oi"])]} for w, b in before.items()}
    return columns.facts(capture, bases, {"at": {coin: at}, "markets": {coin: got}}, now_ms=at).get(coin) or {}


def same(piece: dict, said: dict) -> bool:
    """A piece equals the product's interpretation: the same words, tone and completeness; « Not available » is a
    piece not evaluable."""
    if said["tone"] == readings.NA:
        return piece["value"] is None and piece["why"]
    return piece["value"] == said


UP, DOWN = series(0.6, 1), series(-0.6, 11)


def reading_of(coin, s, cap=None, before=BEFORE, **k):
    return mr.market_reading(coin, at_ms=AT, daily=s["daily"], four_hours=s["four_hours"], hours=s["hours"],
                             capture=capture_line() if cap is None else cap, oi_before=before, **k)


# -- each piece is the existing reading --------------------------------------------------------------------------

@pytest.mark.parametrize("s", [UP, DOWN], ids=["up", "down"])
def test_the_trend_on_each_scale_is_readings_trend_on_the_product_s_row(s):
    row = product_row("AVAX", s, capture_line(), BEFORE)
    got = reading_of("AVAX", s)
    for unit in ("1D", "4h"):
        assert got["trend"][unit]["value"] == readings.trend(row, unit) is not None
        assert got["trend"][unit]["by"] == "market.readings.trend"
    #: the fixtures are not vacuous: a rising market reads up, a falling one down, on both scales
    assert {got["trend"]["1D"]["value"], got["trend"]["4h"]["value"]} == ({"up"} if s is UP else {"down"})


def test_the_trend_s_inputs_are_the_facts_pass_s_values():
    row = product_row("AVAX", UP, capture_line(), BEFORE)
    got = reading_of("AVAX", UP)["trend"]
    for unit, tag in (("1D", "1D"), ("4h", "4H")):
        inputs = got[unit]["inputs"]
        for m in ("close", "di_plus", "di_minus", "adx", "atr"):
            assert inputs[m] == row[m][unit], (unit, m)
        assert inputs["ema_20"] == row["levels"][f"EMA 20 · {tag}"]
        assert inputs["ema_50"] == row["levels"][f"EMA 50 · {tag}"]
    #: each scale's instant is its last closed candle's close
    assert got["1D"]["at_ms"] == AT // DAY * DAY and got["4h"]["at_ms"] == AT // H4 * H4


@pytest.mark.parametrize("minutes", [30, 90, 239, 240, 13 * 60 + 30, 23 * 60 + 59])
def test_the_trend_is_the_product_s_at_every_hour_of_the_day(minutes):
    """THE DAILY ADX AS THE PASS WRITES IT (independent review of 46e5fa08): the Builder's judge reads it on the Daily
    candles closed by the last 4h signal candle — from 00:00 to 04:00 UTC, the day before the one +DI and −DI read. The
    reading must be the row Data reads at every hour, those four included."""
    at = AT // DAY * DAY + minutes * 60_000
    s = series(0.05, 5, at)
    row = product_row("AVAX", s, capture_line(t_ms=at - 60_000), BEFORE, at)
    got = mr.market_reading("AVAX", at_ms=at, daily=s["daily"], four_hours=s["four_hours"], hours=s["hours"],
                            capture=capture_line(t_ms=at - 60_000), oi_before=BEFORE)["trend"]
    for unit, tag in (("1D", "1D"), ("4h", "4H")):
        assert got[unit]["value"] == readings.trend(row, unit) is not None
        for m in ("close", "di_plus", "di_minus", "adx", "atr"):
            assert got[unit]["inputs"][m] == row[m][unit], (unit, m)
        assert got[unit]["inputs"]["ema_20"] == row["levels"][f"EMA 20 · {tag}"]


@pytest.mark.parametrize("w", WINDOWS)
def test_participation_is_activity_and_positioning_as_data_reads_them(w):
    row = product_row("AVAX", UP, capture_line(), BEFORE)
    got = reading_of("AVAX", UP)["participation"][w]
    assert same(got["activity"], readings.activity(row, w))
    assert same(got["positioning"], readings.positioning(row, w))
    assert got["volume_x"]["value"] == row["volume_x"][w]
    assert got["price_change"]["value"] == row["price_change"][w]
    assert got["oi_change"]["value"] == row["oi_change"][w]
    assert got["activity"]["value"] is not None and got["positioning"]["value"] is not None


def test_participation_s_rules_fire_as_data_s():
    """A heavy hour and open interest up 4 % on a rising price: « Heavy volume », « OI rising as price rises »."""
    s = dict(UP, hours=[dict(k, v=k["v"] * 5) if k["t"] == AT // H * H - H else k for k in UP["hours"]])
    row = product_row("AVAX", s, capture_line(), BEFORE)
    got = reading_of("AVAX", s)["participation"]
    assert got["1h"]["activity"]["value"] == readings.activity(row, "1h")
    assert got["1h"]["activity"]["value"]["words"].startswith("Heavy volume")
    assert got["4h"]["positioning"]["value"] == readings.positioning(row, "4h")
    assert got["4h"]["positioning"]["value"]["words"].startswith("OI rising")


def test_the_funding_is_book_and_funding_as_the_product_reads_it():
    for rate in ("0.0000125", "-0.00005", "0"):
        row = product_row("AVAX", UP, capture_line(funding=rate), BEFORE)
        got = reading_of("AVAX", UP, cap=capture_line(funding=rate))["funding"]
        assert got["value"] == row["funding"] == D(rate)
        assert got["reading"] == readings.book(row)
        assert got["at_ms"] == CAPTURE_AT and got["by"] == "market.readings.book"


def test_the_levels_are_the_matrix_and_the_key_references_as_they_are():
    got = reading_of("AVAX", UP)["levels"]
    assert got["matrix"]["value"] == levels.matrix(UP["daily"], UP["four_hours"], at_ms=AT)
    for unit in ("4h", "Daily"):
        refs, why = levels.key_references(UP["daily"], UP["four_hours"], at_ms=AT, setup_unit=unit)
        assert why is None and refs
        assert got["key_references"][unit]["value"] == refs
    assert set(got) == {"matrix", "key_references"}           # no new sorting, no range bounds (the spec's)


def test_the_reference_is_the_product_s_per_universe():
    rules = system_rules.load("rdt-swing", 1)
    assert mr.REFERENCES == rules["modes"]["relative-strength"]["references"] == {"Crypto": "BTC",
                                                                                 "Stocks": "xyz:SP500"}
    assert set(mr.REFERENCES) <= set(columns.TYPES)
    assert reading_of("AVAX", UP)["reference"]["value"] == "BTC"
    assert reading_of("xyz:TSLA", UP, cap=capture_line(universe="Stocks"))["reference"]["value"] == "xyz:SP500"
    gold = reading_of("xyz:GOLD", UP, cap=capture_line(universe="Commodities"))["reference"]
    assert gold["value"] is None and gold["why"]
    assert mr.CAPTURE_STALE_MS == columns.CAPTURE_STALE_MS


def test_every_piece_carries_its_source_and_its_instant():
    got = reading_of("AVAX", UP)

    def pieces(x):
        if isinstance(x, dict) and "value" in x and "source" in x:
            yield x
        elif isinstance(x, dict):
            for v in x.values():
                yield from pieces(v)
    found = list(pieces({k: v for k, v in got.items() if k not in ("coin", "at_ms")}))
    assert len(found) >= 2 + 5 * 4 + 1 + 3 + 2
    for p in found:
        assert p["source"] and p["by"] and p["at_ms"] is not None and p["at_ms"] <= AT, p


# -- closed candles only, nothing guessed -------------------------------------------------------------------------

def test_a_candle_not_closed_at_the_instant_changes_nothing():
    base = reading_of("AVAX", UP)
    wild = {k: v[:-1] + [dict(v[-1], h=v[-1]["h"] * 3, l=v[-1]["l"] / 3, c=v[-1]["c"] * 2, v=v[-1]["v"] * 50)]
            for k, v in UP.items()}
    later = {k: v + [dict(v[-1], t=v[-1]["t"] + (v[-1]["t"] - v[-2]["t"]))] for k, v in wild.items()}
    assert reading_of("AVAX", later) == base


def test_daily_candles_not_read_make_the_daily_pieces_not_evaluable_never_guessed():
    s = dict(UP, daily="Daily candles not read")
    got = reading_of("AVAX", s)
    assert got["trend"]["1D"]["value"] is None and "Daily candles not read" in got["trend"]["1D"]["why"]
    assert got["trend"]["4h"]["value"] == "up"
    assert got["participation"]["7d"]["volume_x"]["value"] is None
    assert got["participation"]["7d"]["activity"]["value"] is None
    assert got["levels"]["matrix"]["value"] is None and got["levels"]["matrix"]["why"]
    assert got["levels"]["key_references"]["Daily"]["value"] is None


def test_a_short_history_is_not_evaluable_with_the_product_s_reason():
    s = dict(UP, daily=UP["daily"][-40:], four_hours=UP["four_hours"][-30:])
    row = product_row("AVAX", s, capture_line(), BEFORE)
    got = reading_of("AVAX", s)["trend"]
    for unit in ("1D", "4h"):
        assert readings.trend(row, unit) is None
        assert got[unit]["value"] is None and "history too short" in got[unit]["why"]


def test_an_hour_missing_makes_the_windows_holding_it_not_evaluable():
    gone = AT // H * H - 3 * H
    s = dict(UP, hours=[k for k in UP["hours"] if k["t"] != gone])
    row = product_row("AVAX", s, capture_line(), BEFORE)
    got = reading_of("AVAX", s)["participation"]
    assert got["1h"]["activity"]["value"] == readings.activity(row, "1h")
    for w in ("4h", "24h", "7d"):
        assert got[w]["volume_x"]["value"] is None and got[w]["volume_x"]["why"] == "an hour missing in the window"
        assert same(got[w]["activity"], readings.activity(row, w))


def test_no_capture_stale_or_later_makes_its_pieces_not_evaluable():
    for cap, why in ((None, "no capture"), (capture_line(t_ms=AT - 16 * 60_000), "older than"),
                     (capture_line(t_ms=AT + 60_000), "after the instant")):
        got = mr.market_reading("AVAX", at_ms=AT, daily=UP["daily"], four_hours=UP["four_hours"], hours=UP["hours"],
                                capture=cap, oi_before=BEFORE)
        assert got["funding"]["value"] is None and why in got["funding"]["why"]
        assert got["universe"]["value"] is None and got["reference"]["value"] is None
        for w in WINDOWS:
            assert got["participation"][w]["oi_change"]["value"] is None
            assert got["participation"][w]["positioning"]["value"] is None
        assert got["trend"]["1D"]["value"] == "up"                  # the candles' pieces stand on their own


def test_an_open_interest_base_missing_or_after_its_capture_is_not_evaluable():
    before = {"4h": BEFORE["4h"], "24h": {"oi": D("1030"), "t_ms": CAPTURE_AT + 1}}
    got = reading_of("AVAX", UP, before=before)["participation"]
    assert got["4h"]["oi_change"]["value"] is not None
    assert got["1h"]["oi_change"]["value"] is None and got["1h"]["positioning"]["value"] is None
    assert got["24h"]["oi_change"]["value"] is None and "after" in got["24h"]["oi_change"]["why"]


def test_a_market_without_a_universe_has_no_reference():
    got = reading_of("xyz:NEW", UP, cap=capture_line(universe=None))
    assert got["universe"]["value"] is None and got["reference"]["value"] is None and got["reference"]["why"]


# -- the universe context ----------------------------------------------------------------------------------------

def test_the_universe_context_counts_the_markets_per_state_by_hand():
    flat = dict(UP, daily="Daily candles not read")
    markets = [reading_of("BTC", UP), reading_of("ETH", DOWN), reading_of("SOL", DOWN), reading_of("DOGE", flat),
               reading_of("xyz:SP500", DOWN, cap=capture_line(universe="Stocks")),
               reading_of("xyz:TSLA", UP, cap=capture_line(universe="Stocks")),
               reading_of("xyz:GOLD", UP, cap=capture_line(universe="Commodities")),
               reading_of("xyz:NEW", UP, cap=capture_line(universe=None))]
    got = mr.universe_context(markets, at_ms=AT)
    crypto, stocks, gold = got["universes"]["Crypto"], got["universes"]["Stocks"], got["universes"]["Commodities"]
    #: by hand: BTC up, ETH and SOL down, DOGE's Daily not read (its 4h up)
    assert crypto["markets"] == 4
    assert crypto["by_state"]["1D"] == {"up": 1, "down": 2, "none": 0, "not evaluable": 1}
    assert crypto["by_state"]["4h"] == {"up": 2, "down": 2, "none": 0, "not evaluable": 0}
    assert crypto["reference"]["coin"] == "BTC"
    assert crypto["reference"]["trend"]["1D"]["value"] == "up" == crypto["reference"]["trend"]["4h"]["value"]
    assert stocks["markets"] == 2 and stocks["by_state"]["1D"] == {"up": 1, "down": 1, "none": 0, "not evaluable": 0}
    assert stocks["reference"]["coin"] == "xyz:SP500" and stocks["reference"]["trend"]["1D"]["value"] == "down"
    assert gold["markets"] == 1 and gold["reference"]["coin"] is None and gold["reference"]["why"]
    assert got["not_classified"] == ["xyz:NEW"] and got["universe_not_read"] == []
    assert got["at_ms"] == AT


def test_a_market_whose_capture_is_not_read_is_apart_never_in_no_universe():
    """UNKNOWN IS NEVER FLAT (independent review of 46e5fa08): a stale capture leaves the universe unknown — the market
    is neither counted in a universe nor said to be listed in none."""
    stale = capture_line(t_ms=AT - 16 * 60_000)
    got = mr.universe_context([reading_of("BTC", UP), reading_of("ETH", DOWN, cap=stale),
                               reading_of("xyz:NEW", UP, cap=capture_line(universe=None))], at_ms=AT)
    assert got["universe_not_read"] == ["ETH"] and got["not_classified"] == ["xyz:NEW"]
    assert got["universes"]["Crypto"]["markets"] == 1


def test_a_reference_not_read_is_not_evaluable_in_its_universe():
    got = mr.universe_context([reading_of("ETH", DOWN)], at_ms=AT)["universes"]["Crypto"]["reference"]
    assert got["coin"] == "BTC"
    for unit in ("1D", "4h"):
        assert got["trend"][unit]["value"] is None and got["trend"][unit]["why"] == "BTC not read at the instant"


def test_the_universe_context_refuses_a_reading_of_another_instant():
    other = mr.market_reading("ETH", at_ms=AT + H, daily=DOWN["daily"], four_hours=DOWN["four_hours"],
                              hours=DOWN["hours"], capture=capture_line(), oi_before=BEFORE)
    with pytest.raises(ValueError):
        mr.universe_context([reading_of("BTC", UP), other], at_ms=AT)


# -- the import graph ---------------------------------------------------------------------------------------------

FORBIDDEN_PACKAGES = ("openinterests.orders", "openinterests.account", "openinterests.execution",
                      "openinterests.app")
FORBIDDEN_MODULES = ("urllib.request", "http.client", "socket", "requests", "httpx")

RUN = """
import sys
from decimal import Decimal as D
from openinterests.market import market_reading as mr
H, DAY = 3_600_000, 86_400_000
AT = 1_793_000_000_000 // DAY * DAY + 13 * H

def walk(step, n):
    last = AT // step * step - step
    return [{"t": last - (n - 1 - i) * step, "o": D(100 + i), "h": D(102 + i), "l": D(99 + i), "c": D(101 + i),
             "v": D(100)} for i in range(n)]

got = mr.market_reading("BTC", at_ms=AT, daily=walk(DAY, 300), four_hours=walk(4 * H, 400), hours=walk(H, 800),
                        capture={"t_ms": AT, "oi": D(10), "funding": D("0.00001"), "universe": "Crypto"},
                        oi_before={"4h": {"oi": D(9), "t_ms": AT - 4 * H}})
assert got["trend"]["1D"]["value"] == "up", got["trend"]
assert got["participation"]["4h"]["activity"]["value"] is not None
assert got["funding"]["reading"]["words"].startswith("Longs pay")
mr.universe_context([got], at_ms=AT)
row = {"close": {"1D": D(110)}, "volume": D(10_000_000), "type": "Crypto", "volume_x": {"24h": D(3)}}
assert mr.reading(row)["activity"]["words"].startswith("Heavy volume")
assert mr.participation(row, "24h", "long") == "favorable"
assert mr.outlook({"BTC": row}, "Crypto")["n"] == 1
print("\\n".join(sorted(sys.modules)))
"""


def test_running_the_reading_loads_no_order_account_execution_app_or_network_module():
    env = {**os.environ, "PYTHONPATH": os.pathsep.join(p for p in sys.path if p)}
    out = subprocess.run([sys.executable, "-c", RUN], capture_output=True, text=True, env=env)
    assert out.returncode == 0, out.stderr
    loaded = set(out.stdout.split())
    assert {"openinterests.market.market_reading", "openinterests.market.readings",
            "openinterests.ideas.strategies.levels"} <= loaded
    assert sorted(m for m in loaded if m.startswith(FORBIDDEN_PACKAGES) or m in FORBIDDEN_MODULES) == []


def test_the_module_reads_no_clock_no_file_and_no_network():
    names = set()
    for node in ast.walk(ast.parse(MODULE.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            names |= {a.name.split(".")[0] for a in node.names}
        elif isinstance(node, ast.ImportFrom) and not node.level:
            names.add(node.module or "")
        elif isinstance(node, ast.Call) and getattr(node.func, "id", None) == "open":
            names.add("open()")
    assert names & {"time", "datetime", "os", "pathlib", "io", "random", "open()", "socket", "urllib"} == set()
    assert not any(n.startswith(("openinterests.orders", "openinterests.account", "openinterests.execution",
                                 "openinterests.app", "openinterests.market.markets_facts",
                                 "openinterests.ideas.strategies.evaluate")) for n in names), names


# -- the facts row: a market's reading, its participation, a universe's outlook ------------------------------------
#: (LOT-1 file: `openinterests-reviews/81-trading-intelligence/LOT-1-MARKET-INTELLIGENCE.md`, « Ce que le lot livre »)

def row(**k) -> dict:
    """A row of Markets' facts as `columns.facts` gives it, by hand: `{metric: {unit: value}}`, the levels by label."""
    f = {"levels": {}}
    for key, v in k.items():
        if key == "levels":
            f["levels"] = {label: D(str(x)) for label, x in v.items()}
        elif isinstance(v, dict):
            f[key] = {u: None if x is None else D(str(x)) for u, x in v.items()}
        else:
            f[key] = v if v is None or isinstance(v, str) else D(str(v))
    return f


#: BY HAND: on the Daily, close 110 > EMA 20 100 > EMA 50 90, +DI 30 > −DI 10, ADX 25 ≥ 20, 110 ≥ 100 + ½ × 4 — up;
#: on 4h the close sits on its EMA 20 — no confirmed trend. RSI 72 on the Daily: overbought; 110 ≥ 100 + 2 × 4: stretched
TRENDING = dict(close={"1D": 110, "4h": 100}, di_plus={"1D": 30, "4h": 25}, di_minus={"1D": 10, "4h": 20},
                adx={"1D": 25, "4h": 30}, atr={"1D": 4, "4h": 1}, rsi={"1D": 72, "4h": 50},
                levels={"EMA 20 · 1D": 100, "EMA 50 · 1D": 90, "EMA 20 · 4H": 100, "EMA 50 · 4H": 95},
                volume_x={"24h": "2.5"}, oi_change={"24h": "3.1"}, price_change={"24h": "1.2"},
                volatility_x={"90d": "1.0"}, funding="0.0000125", volume=8_000_000, type="Crypto")


def test_a_market_s_reading_by_hand():
    got = mr.reading(row(**TRENDING))
    assert (got["trend_1d"], got["trend_4h"]) == ("up", "none")
    assert got["words"] == "Uptrend 1D · no confirmed 4H trend"
    assert got["line2"] == "1D overbought · stretched above its 20-day average"
    assert got["activity"]["words"] == "Heavy volume · 2.5× the usual"
    assert got["positioning"]["words"] == "OI rising as price rises"
    assert got["volatility"]["words"] == "Usual volatility"
    assert got["book"]["words"] == "Longs pay · 11.0% APR"
    assert got["read"] == {"price": True, "activity": True, "positioning": True, "volatility": True, "book": True}


def test_a_market_s_reading_is_data_s_readings_for_the_day():
    f = row(**TRENDING)
    got = mr.reading(f)
    price = readings.price(f)
    assert (got["words"], got["line2"], got["tone"]) == (price["words"], price["line2"], price["tone"])
    assert got["activity"] == readings.activity(f, "24h") and got["positioning"] == readings.positioning(f, "24h")
    assert got["volatility"] == readings.volatility(f) and got["book"] == readings.book(f)
    assert (got["trend_1d"], got["trend_4h"]) == (readings.trend(f, "1D"), readings.trend(f, "4h"))


def test_a_row_not_read_reads_none_never_no_trend():
    got = mr.reading({})
    assert got["trend_1d"] is None and got["trend_4h"] is None
    assert got["words"] == readings.NOT_AVAILABLE
    assert got["read"] == {"price": False, "activity": False, "positioning": False, "volatility": False, "book": False}
    one = dict(TRENDING, adx={"1D": None, "4h": 30})
    assert mr.reading(row(**one))["trend_1d"] is None


@pytest.mark.parametrize("vx, oi, px, side, expected", [
    ("2.5", "0.5", "1", "long", "favorable"),       # Heavy volume, whatever the open interest
    ("1.0", "3", "1", "long", "favorable"),         # OI rising as price rises: the long's way
    ("1.0", "3", "-1", "short", "favorable"),       # OI rising as price falls: the short's way
    ("1.0", "3", "1", "short", "neutral"),          # rising against the short
    ("1.0", "-3", "-1", "short", "neutral"),        # OI falling: never favorable
    ("0.4", "0.5", "1", "long", "unfavorable"),     # Thin volume
    ("0.4", "3", "1", "long", "favorable"),         # favorable first
    ("1.0", "0.5", "1", "long", "neutral"),         # usual volume, positioning steady
    (None, "0.5", "1", "long", None),               # activity not read: it could have been Heavy
    ("0.4", None, "1", "long", None),               # positioning not read: it could have been favorable
    (None, "3", "1", "long", "favorable"),          # favorable on one element read
    ("1.0", "3", None, "long", None),               # OI rising, the price's way not read
])
def test_participation_by_hand(vx, oi, px, side, expected):
    f = row(volume_x={"4h": vx}, oi_change={"4h": oi}, price_change={"4h": px})
    assert mr.participation(f, "4h", side) == expected


def test_participation_reads_neither_flow_nor_another_side():
    f = row(volume_x={"4h": "1.0"}, oi_change={"4h": "0.5"}, price_change={"4h": "1"},
            spot_cvd_pct={"4h": "40"}, cvd_perps_pct={"4h": "-40"}, volume_spot={"4h": "5000000"})
    assert mr.participation(f, "4h", "long") == "neutral"
    with pytest.raises(ValueError):
        mr.participation(f, "4h", "up")


def test_a_universe_s_outlook_by_hand():
    down = dict(TRENDING, close={"1D": 80, "4h": 100}, di_plus={"1D": 10, "4h": 25}, di_minus={"1D": 30, "4h": 20},
                levels={"EMA 20 · 1D": 90, "EMA 50 · 1D": 100, "EMA 20 · 4H": 100, "EMA 50 · 4H": 95})
    flat = dict(TRENDING, adx={"1D": 15, "4h": 30})
    rows = {"BTC": row(**flat, ), "ETH": row(**down), "SOL": row(**TRENDING), "AVAX": row(**down),
            "DOGE": row(**dict(TRENDING, adx={"1D": None, "4h": 30})),
            "TINY": row(**dict(TRENDING, volume=4_000_000)),          # under the $5M floor: not counted
            "NOVOL": row(**dict(TRENDING, volume=None)),               # its liquidity not read: apart
            "xyz:SP500": row(**dict(down, type="Stocks")), "xyz:TSLA": row(**dict(TRENDING, type="Stocks"))}
    got = mr.outlook(rows, "Crypto")
    assert got["reference"] == "BTC" and got["reading"] == mr.reading(rows["BTC"])
    assert got["reading"]["trend_1d"] == "none"
    assert got["counts"] == {"up": 1, "down": 2, "none": 1, "not_read": 1} and got["n"] == 5
    assert got["liquidity_not_read"] == 1
    stocks = mr.outlook(rows, "Stocks")
    assert stocks["reference"] == "xyz:SP500" and stocks["reading"]["trend_1d"] == "down"
    assert stocks["counts"] == {"up": 1, "down": 1, "none": 0, "not_read": 0} and stocks["n"] == 2
    gold = mr.outlook(rows, "Commodities")
    assert gold["reference"] is None and gold["reading"] is None and gold["n"] == 0
    assert mr.outlook({"ETH": row(**down)}, "Crypto")["reading"] is None     # the reference not in the rows


def test_the_liquidity_floor_is_the_product_s():
    from openinterests.ideas import pivot4h, scan
    assert mr.liquid(row(volume=scan.LIQUIDITY_FLOOR)) is False is pivot4h.liquid(scan.LIQUIDITY_FLOOR)
    assert mr.liquid(row(volume=scan.LIQUIDITY_FLOOR + 1)) is True
    assert mr.liquid(row(volume=None)) is None


# -- on a real capture ------------------------------------------------------------------------------------------

REAL = Path(__file__).with_name("fixtures") / "market_reading" / "real-capture-2026-11-30.json.gz"


@pytest.fixture(scope="module")
def real_rows():
    import gzip
    import json
    doc = json.loads(gzip.decompress(REAL.read_bytes()))
    cap = doc["capture"]
    return columns.facts(cap, doc["bases"], doc["facts"], now_ms=cap["t_ms"])


def test_the_words_are_the_data_tab_s_price_line_on_every_row_of_a_real_capture(real_rows):
    import html
    import re
    from openinterests.app import asset_page
    assert len(real_rows) > 300
    trended = 0
    for coin, f in real_rows.items():
        got = mr.reading(f)
        line = dict((q, said) for q, said, _rows, _src in asset_page._questions(f, cvd_pair=None, books=None,
                                                                               coin=coin))["price"]
        words = html.unescape(re.search(r'<span class="w">(.*?)</span>', line).group(1))
        l2 = re.search(r'<span class="l2">(.*?)</span>', line)
        assert (got["words"], got["line2"]) == (words, html.unescape(l2.group(1)) if l2 else ""), coin
        trended += got["trend_1d"] in ("up", "down")
    assert trended > 10                                             # not vacuous: real trends read


def test_the_outlook_s_counts_sum_to_n_on_a_real_capture(real_rows):
    for universe in columns.TYPES[1:]:
        got = mr.outlook(real_rows, universe)
        assert sum(got["counts"].values()) == got["n"], universe
        members = [f for f in real_rows.values() if f.get("type") == universe]
        assert got["n"] == sum(1 for f in members if mr.liquid(f))
    crypto = mr.outlook(real_rows, "Crypto")
    assert crypto["n"] > 20 and crypto["reading"]["trend_1d"] == mr.reading(real_rows["BTC"])["trend_1d"]
    assert mr.outlook(real_rows, "Stocks")["reference"] == "xyz:SP500"


def test_an_outlook_on_a_stale_capture_says_it_is_not_read_never_an_empty_universe():
    """« LES NON LUES SONT COMPTÉES, PAS MASQUÉES » (LOT-1 file; review of 6a51f64e): a stale capture leaves every row
    without its type and its 24h notional (`columns.facts`, D4) — the outlook says the universe was not read and how many
    rows, never zero counts as if read. The rows are built as `columns.facts` builds them on a stale capture."""
    import gzip
    import json
    doc = json.loads(gzip.decompress(REAL.read_bytes()))
    cap = doc["capture"]
    stale = columns.facts(cap, doc["bases"], doc["facts"], now_ms=cap["t_ms"] + columns.CAPTURE_STALE_MS + 60_000)
    got = mr.outlook(stale, "Crypto")
    assert got["read"] is False and got["rows_not_read"] == len(stale) > 300
    fresh = mr.outlook(columns.facts(cap, doc["bases"], doc["facts"], now_ms=cap["t_ms"]), "Crypto")
    assert fresh["read"] is True and fresh["rows_not_read"] == 0 and fresh["n"] > 20


def test_an_unlisted_market_is_read_in_no_universe_not_unread():
    unlisted = row(**dict(TRENDING, type=None))                  # a HIP-3 market Hyperliquid lists nowhere: read
    got = mr.outlook({"BTC": row(**TRENDING), "xyz:NEW": unlisted}, "Crypto")
    assert got["read"] is True and got["rows_not_read"] == 0 and got["n"] == 1


@pytest.mark.parametrize("vx, px, expected", [
    ("1.0", "0", "neutral"),           # OI rising, the price read flat: not the side's way
    ("0.4", "0.001", "unfavorable"),   # a price rounded to 0.00 % is read: Thin decides
    ("1.0", None, None),               # the price not read: its way unknown
])
def test_oi_rising_on_a_flat_price_is_read_never_unknown(vx, px, expected):
    f = row(volume_x={"4h": vx}, oi_change={"4h": "3"}, price_change={"4h": px})
    assert readings.positioning(f, "4h")["words"] == "OI rising"
    assert mr.participation(f, "4h", "long") == expected == mr.participation(f, "4h", "short")
