"""MARKETS' CVD SPOT, BINANCE SPOT + COINBASE BY ONE RULE (framing 83 §6 step 2; Vincent's O74, 2026-11-30): the facts
pass sums both venues only when each holds every hour of the window — delta and volume on the same hours —, names the
venues per window, falls back to Binance spot alone, reads Coinbase alone where Binance lists no pair, and leaves
« not read » otherwise. The spot volume, its change and the Builder's own spot criteria (`Reading.spot`) stay Binance's."""
from __future__ import annotations

from decimal import Decimal as D

from openinterests.market import binance
from openinterests.market import markets_facts as mf
from openinterests.ideas.strategies import evaluate as ev
from tests.test_markets_facts import NOW, Reader, perps_rows, spot_rows

H = 3_600_000
END = NOW // H * H


def coinbase(skip=()):
    return {t: (D(-3), D(200)) for t in range(END - 200 * H, END, H) if t not in skip}


def facts(cb, rows=spot_rows):
    read = Reader()
    r, perps = mf.reading(None, "AVAX", now_ms=NOW, read=read, daily_read=read, spot_rows=rows, perps_rows=perps_rows) \
        if False else mf.reading(_root(), "AVAX", now_ms=NOW, read=read, daily_read=read, spot_rows=rows,
                                 perps_rows=perps_rows)
    return r, mf.facts_of(r, perps, cb)


_ROOT = {}


def _root():
    import tempfile
    return _ROOT.setdefault("p", tempfile.mkdtemp())


def hours(n):
    return [END - (i + 1) * H for i in range(n)]


def test_both_venues_whole_sum_delta_and_volume_and_name_them():
    r, (got, _why) = facts(coinbase())
    rows = r.spot["1h"]
    want = hours(24)
    delta = sum(rows[t][2] for t in want) + D(-3) * 24
    volume = sum(rows[t][1] for t in want) + D(200) * 24
    assert D(got["spot_cvd"]["24h"]) == delta
    assert D(got["spot_cvd_pct"]["24h"]) == delta / volume * 100
    assert got["spot_cvd_source"] == {w: "Binance spot + Coinbase" for w in ("1h", "4h", "24h", "7d")}
    #: THE SPOT VOLUME STAYS BINANCE SPOT'S
    assert D(got["volume_spot"]["24h"]) == sum(rows[t][1] for t in want)


def test_an_hour_coinbase_lacks_makes_its_windows_binance_spot_alone_named():
    r, (got, _why) = facts(coinbase(skip=(END - 5 * H,)))
    rows = r.spot["1h"]
    assert got["spot_cvd_source"] == {"1h": "Binance spot + Coinbase", "4h": "Binance spot + Coinbase",
                                      "24h": "Binance spot", "7d": "Binance spot"}
    assert D(got["spot_cvd"]["24h"]) == sum(rows[t][2] for t in hours(24))


def test_an_hour_binance_lacks_is_not_read_never_zero_never_coinbase_alone():
    def holed(coin, interval, start, end):
        got = spot_rows(coin, interval, start, end)
        got.pop(END - 2 * H)
        return got
    _r, (got, why) = facts(coinbase(), rows=holed)
    assert "24h" not in got.get("spot_cvd", {}) and why["spot_cvd|24h"] == "an hour missing in the window"
    assert why["spot_cvd_pct|24h"] == "an hour missing in the window"
    assert got["spot_cvd_source"]["1h"] == "Binance spot + Coinbase"


def test_a_market_binance_does_not_list_reads_coinbase_alone_named_coinbase():
    def none(coin, interval, start, end):
        raise binance.Unavailable(binance.NO_SPOT_PAIR)
    _r, (got, why) = facts(coinbase(), rows=none)
    assert D(got["spot_cvd"]["24h"]) == D(-72) and D(got["spot_cvd_pct"]["24h"]) == D(-72) / D(4800) * 100
    assert got["spot_cvd_source"]["24h"] == "Coinbase"
    #: ITS SPOT VOLUME IS BINANCE'S: not read, never Coinbase's under Binance's name
    assert "volume_spot" not in got and why["volume_spot|24h"] == binance.NO_SPOT_PAIR


def test_a_market_on_no_spot_venue_stays_not_read():
    def none(coin, interval, start, end):
        raise binance.Unavailable(binance.NO_SPOT_PAIR)
    _r, (got, why) = facts(None, rows=none)
    assert "spot_cvd" not in got and why["spot_cvd|24h"] == "no spot venue reads this market"


def test_a_market_coinbase_does_not_collect_is_binance_spot_alone():
    r, (got, _why) = facts(None)
    assert got["spot_cvd_source"]["24h"] == "Binance spot"
    assert D(got["spot_cvd"]["24h"]) == sum(r.spot["1h"][t][2] for t in hours(24))


def test_the_builder_s_own_spot_criterion_still_reads_binance_spot_alone():
    r, _ = facts(coinbase())
    v = ev.judge({"element": "m.spot_cvd", "comparison": "above", "values": ["-1e30"], "params": {"window": "24h"}}, r)
    r0, _ = facts(None)
    v0 = ev.judge({"element": "m.spot_cvd", "comparison": "above", "values": ["-1e30"], "params": {"window": "24h"}}, r0)
    assert v.value == v0.value is not None


def test_the_check_table_keeps_the_venues_as_words():
    """The Builder Check's table writes Markets' rows as text and reads every text back as a number but the words."""
    from openinterests.ideas import trade_ideas as ideas
    row = {"type": "Crypto", "spot_cvd": {"24h": D("12.5")}, "spot_cvd_source": {"24h": "Binance spot + Coinbase"}}
    assert ideas._dec(ideas._enc(row)) == row


def test_a_pair_of_markets_section_feeds_markets_facts_never_the_reading_the_strategies_judge(tmp_path):
    """`xyz:EUR` by EURUSDT (framing 83 §6 step 1 bis): Markets' CVD Spot reads it; the reading the trade ideas' judge and
    the Builder's spot criteria receive still says « no Binance spot pair » — as before."""
    def none(coin, interval, start, end):
        raise binance.Unavailable(binance.NO_SPOT_PAIR)
    seen = {}
    read = Reader()
    doc = mf.run(tmp_path, ["xyz:EUR"], now_ms=NOW, read=read, daily_read=read, spot_rows=none, perps_rows=perps_rows,
                 coinbase_rows=lambda coin: None, markets_spot_rows=spot_rows,
                 on_valued=lambda coin, r, got, t: seen.update({coin: r}))
    assert seen["xyz:EUR"].spot["1h"] == binance.NO_SPOT_PAIR
    assert doc["markets"]["xyz:EUR"]["spot_cvd_source"]["24h"] == "Binance spot"
    v = ev.judge({"element": "m.spot_cvd", "comparison": "above", "values": ["-1e30"], "params": {"window": "24h"}},
                 seen["xyz:EUR"])
    assert v.value is None
