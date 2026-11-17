"""SIMULATION — the paper pilot's pure modules: its simulator (`engine`), its EMA driver (`strategy_ema`), the fold
of its recorded inputs into one snapshot (`derive`) and its test scenarios (`fixtures`) (beta Mainnet mandate, rev. 3,
§10.3: `simulation/`). Nothing here holds a key, imports an order transport or a trading SDK.

Step 2 of the code organisation moved these modules here without changing them; the pilot itself, its messages and
its dashboard stay in `research/paper/` until the pages move (step 3), its model until step 4:
`docs/machine/ORG-STEP-2.md`.
"""
