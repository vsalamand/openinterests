"""MVP 1 PAPER — the exploratory EMA driver, simulated, approved in Telegram.

Contract: `docs/machine/MVP1-PAPER-CONTRACT.md`; strategy parameters:
`docs/machine/DRIVER.json`. Nothing here holds a key, imports an order
transport or a trading SDK, or writes the approval decisions journal: paper
has no order path, by construction and by test.

Pure modules: `model` here; `engine`, `strategy_ema`, `derive` and `fixtures`
in `openinterests.simulation`. Public Hyperliquid reads:
`openinterests.market.hl_info` (code organisation, step 2:
`docs/machine/ORG-STEP-2.md`).
"""
