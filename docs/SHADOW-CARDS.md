# Shadow cards — silent control cohort (pre-registered 2026-08-02)

**Purpose.** The agent only learns from plans it publishes. Shadow cards
collect the counterfactual silently, from day one — lost collection days are
unrecoverable (same principle as the whale/market-history archives). V1
ships CONTROL cards only: a deterministic, no-LLM plan emitted alongside
every published full brief, to answer the selection-layer question in its
cleanest forward form: **does the agent's read beat bare structure?**

## Control card rules (fixed — any change restarts the shadow count)

For each published full brief (per asset, per product timeframe), two
mechanical cards derived from the state's levels block ONLY:

- control-long:  entry = levels.bull_trigger_usd · stop = levels.bear_trigger_usd
                 · target = entry + 2 × (entry − stop)   (mechanical 2R)
- control-short: entry = levels.bear_trigger_usd · stop = levels.bull_trigger_usd
                 · target = entry − 2 × (stop − entry)   (mechanical 2R)

Same touch-fill semantics, same expiry as the product cohort (swing 5d /
intraday 12h), same resolver, same context snapshot. Journal:
`data/shadow_cards.jsonl` — hashed, append-only, NEVER published, NEVER
mixed into the product cohort or its reports.

## Discipline

- **Non-decisional and hypothesis-generating only.** Shadow results are
  read at ROUND BOUNDARIES, next to the product cohort's verdict. They may
  inspire selection-v2 hypotheses; they never modify anything mid-round.
- The comparison of record: product-cohort net expectancy vs control-cohort
  net expectancy over the same period, same friction constant (0.20R).
- Multiple-comparisons honesty: every slice looked at is counted; the V1-V5
  false-discovery lesson applies to shadows too.
