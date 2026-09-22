"""MVP 1 PAPER — the exploratory EMA driver, simulated, approved in Telegram.

Contract: `docs/machine/MVP1-PAPER-CONTRACT.md`; strategy parameters:
`docs/machine/DRIVER.json`. Nothing here holds a key, imports an order
transport or a trading SDK, or writes the approval decisions journal: paper
has no order path, by construction and by test.

Pure modules: `model`, `engine`, `strategy_ema`. Public Hyperliquid reads:
`market`.
"""
