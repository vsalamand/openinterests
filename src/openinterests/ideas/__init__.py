"""IDEAS — the strategies, their engine and the ideas they give (beta Mainnet mandate, rev. 3, §10.3: `ideas/`).

`strategies/` holds the strategies as versioned documents (the Strategy Editor): nothing there runs a strategy, sizes
an order or sends a message, and no order path imports it (`tests/test_strategies_guard.py`). Beside it, Momentum's
detection — its indicators, its scan, its plans and their follow —, the trade ideas, the activations, the
recommendations as read, the observed records and the rule after the fill. Code organisation, step 5:
`docs/machine/ORG-STEP-5.md`.
"""
