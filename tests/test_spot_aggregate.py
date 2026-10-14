"""THE AGGREGATED SPOT FLOW (Vincent, 2026-10-14): signed flows in dollars summed over the same closed
UTC window; the coverage carried with the value — « Binance spot + Coinbase », « Binance spot (Coinbase
absent) », « partial: Coinbase incomplete » — never silently mixed; each venue readable alone."""
from __future__ import annotations

from decimal import Decimal

from openinterests.research.spot import aggregate as ag
from openinterests.research.spot import store

H = 3_600_000
T0 = 1_791_878_400_000                                      # 2026-10-13 08:00 UTC


def _put(root, venue, pair, period, buy_q, sell_q, open_ms=T0):
    store.append(root, [store.measure(venue, pair, period, open_ms, volume="1", quote_volume=str(buy_q + sell_q),
                                      taker_buy="1", taker_sell="0", taker_buy_quote=str(buy_q),
                                      taker_sell_quote=str(sell_q), trades=1)],
                 now_ms=open_ms + store.PERIODS[period])


def test_both_venues_complete_sum_their_signed_dollar_flows(tmp_path):
    _put(tmp_path, "binance-spot", "BTCUSDT", "4h", 700, 300)
    _put(tmp_path, "coinbase", "BTC-USD", "4h", 100, 250)
    got = ag.spot_flow(tmp_path, "BTC", "4h", T0 + 4 * H)
    assert got["label"] == "Binance spot + Coinbase" and got["flow_usd"] == Decimal("250")
    assert (got["venues"]["binance-spot"]["flow_usd"], got["venues"]["coinbase"]["flow_usd"]) == (
        Decimal("400"), Decimal("-150"))                     # each venue alone; their values differ


def test_coinbase_incomplete_is_partial_never_silently_mixed(tmp_path):
    _put(tmp_path, "binance-spot", "BTCUSDT", "1h", 700, 300)            # Coinbase's hour not closed
    got = ag.spot_flow(tmp_path, "BTC", "1h", T0 + H)
    assert got["label"] == "partial: Coinbase incomplete" and got["flow_usd"] == Decimal("400")
    assert got["venues"]["coinbase"] == {"status": "incomplete", "flow_usd": None,
                                         "why": "Coinbase BTC-USD: window not complete"}


def test_coinbase_absent_is_said_binance_spot_alone(tmp_path):
    for coin, pair in (("TRX", "TRXUSDT"), ("APE", "APEUSDT")):   # not on Coinbase; on it, trades not collected
        _put(tmp_path, "binance-spot", pair, "1h", 10, 30)
        got = ag.spot_flow(tmp_path, coin, "1h", T0 + H)
        assert (got["label"], got["flow_usd"]) == ("Binance spot (Coinbase absent)", Decimal("-20"))
        assert got["venues"]["coinbase"]["status"] == "absent"


def test_the_swapped_cases_and_no_complete_venue(tmp_path):
    _put(tmp_path, "coinbase", "FARTCOIN-USD", "1h", 5, 1)
    assert ag.spot_flow(tmp_path, "FARTCOIN", "1h", T0 + H)["label"] == "Coinbase (Binance spot absent)"
    _put(tmp_path, "coinbase", "SOL-USD", "1h", 5, 1)
    assert ag.spot_flow(tmp_path, "SOL", "1h", T0 + H)["label"] == "partial: Binance spot incomplete"
    none = ag.spot_flow(tmp_path, "ETH", "1h", T0 + H)
    assert (none["label"], none["flow_usd"]) == ("no complete venue for this window", None)
    assert ag.spot_flow(tmp_path, "XMR", "1h", T0 + H)["label"] == "not covered by Binance/Coinbase"


def test_a_measure_without_quote_split_is_incomplete_not_zero(tmp_path):
    store.append(tmp_path, [store.measure("binance-spot", "BTCUSDT", "1h", T0, volume="1", quote_volume="9",
                                          taker_buy="1", taker_sell="0")], now_ms=T0 + H)
    got = ag.spot_flow(tmp_path, "BTC", "1h", T0 + H)
    assert got["flow_usd"] is None and got["venues"]["binance-spot"]["why"] == "Binance spot BTCUSDT: no quote split"
