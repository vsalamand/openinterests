"""SPOT DATA, COLLECTED AND STORED ONLY (swing product mandate, lot 5): Binance spot klines with their
taker fields, Coinbase candles, and Coinbase trades for the taker side, kept in one store where every
measure names its venue, its period, its close instant and its gaps.

Nothing here is displayed, nothing is a trading criterion, no strategy reads it: no module of the
engine, the trader or the pages imports this package, and none of its files is in the campaign's GO
footprint (`tests/test_spot_lists.py`). Showing these data waits for its own UX validation.
"""
