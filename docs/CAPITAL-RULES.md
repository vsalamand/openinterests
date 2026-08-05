# Capital rules — pre-committed before any verdict

**Drafted 2026-08-05 (comex review, Risk seat), while capital at risk is
ZERO and no verdict exists.** That timing is the whole point: engagement
rules written before the first euro are risk management; the same rules
written after a winning verdict are rationalization. DRAFT status: the
agent proposed the numbers, Vincent arbitrates — amend freely BEFORE the
triggering events; any edit AFTER a rule's trigger has fired is a
recorded protocol deviation (git diff = audit trail).

These rules bind the EXECUTION phase. Until a product reaches an H1
verdict (docs/VALIDATION-intraday.md) and its VICTORY-CONDITIONS gate,
nothing here activates — the system stays measurement-only, as decided
2026-08-02 (learning phase, scope freeze).

## The rules

1. **No capital before verdict + paper.** Real money only after, in
   order: (a) the product's H1 verdict; (b) a mandatory PAPER-LIVE
   period — the executor runs end-to-end with zero size — of at least
   4 weeks or 15 filled cards, whichever comes LATER, with no
   operational incident in the final 2 weeks. Paper-live tests the
   pipes (executor, fills, alerts, ops) that the cards cohort never
   exercised. It cannot be shortened by a strong verdict.

2. **Initial size is deliberately insulting.** First live phase: fixed
   risk of at most 0.5% of dedicated trading capital per card, dedicated
   capital itself capped at an amount Vincent can lose in full without
   flinching (his number, set before funding the account). The first
   live phase exists to measure execution slippage vs the cards journal,
   not to make money.

3. **Drawdown kill-switch, in R, automatic.** If the live cohort's
   cumulative realized R reaches −10R, OR realized R underperforms the
   same period's paper cards by more than 3R (execution leak), trading
   stops and the system returns to paper. Restart requires a written
   diagnosis + Vincent's go. The kill-switch is not a debate at −9.5R:
   the number was chosen here, calm, in advance.

4. **One lever at a time.** Never change size and selection rules in the
   same round. Size increases happen only at round boundaries, only
   after a round that was BOTH profitable and operationally clean, and
   at most double per step.

5. **Model-provider risk is accepted and bounded.** The edge, if any, is
   measured on a specific model_id; a retired or changed model opens a
   NEW cohort (existing rule). Pre-commitment: after a forced model
   change, live size returns to rule-2 initial size until the successor
   model's cohort re-confirms on its own fills. The provider dependency
   itself (Anthropic API) is accepted as a cost of the design.

6. **The journal is the arbiter.** Live results are compared against
   `data/cards.jsonl` (the one-way interface) — any systematic gap
   between executed and journaled outcomes is an incident, investigated
   before the next size decision.

## What is out of scope here

Sizing formulas (Kelly fractions, vol targeting), portfolio treatment of
BTC/ETH correlation, and the executor's architecture belong to the
executor spec cycle (BACKLOG, conditional). This file only pins the
guardrails that must predate that discussion.
