"""SIMULATION — the paper pilot (`pilot`), its pure modules: its simulator (`engine`), its EMA driver (`strategy_ema`),
the fold of its recorded inputs into one snapshot (`derive`), its test scenarios (`fixtures`), its canonical model
(`model`) and its eight messages (`telegram_text`); and experiment #1's fill and slippage models (`exp1/engine.py`)
(beta Mainnet mandate, rev. 3, §10.3: `simulation/`). Nothing here holds a key, imports an order transport or a trading
SDK, or writes the approval decisions journal: paper has no order path, by construction and by test.

Steps 2 to 5 of the code organisation moved these modules here without changing them (`docs/machine/ORG-STEP-2.md`,
`ORG-STEP-3.md`, `ORG-STEP-5.md`); its dashboard is a page, in `app/`.
"""
