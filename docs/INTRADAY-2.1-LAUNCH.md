# Intraday 2.1 — FINAL PLAN: one survivor, forward-first (post-comex,
# post-causality)

**Status: FOR VINCENT'S ARBITRAGE, 2026-08-09.** The research loop he
mandated ran three counted iterations plus a multi-AI comex scoring
round (3 / 3 / 3.5 / 3). The single most valuable finding of the day:
**iteration 2's headline (+0.50R OOS on trend-day VWAP breaks) was a
data leak** — the regime label reads the IB and the 14:30 VWAP, and
the 07:00–21:00 window let pre-14:30 setups borrow a label computed
from their own future. ChatGPT's comex Risk seat called it; the causal
re-run (iteration 3) confirmed it: with the label known before entry,
the family loses (−0.30R OOS, 0/9 grid). The gate caught a fake edge
BEFORE a single live card — this is the system doing exactly what it
was built for.

## Final evidence table (iteration 3, causal, per-trade friction)

| Family | IS | OOS | Grid | Verdict |
|---|---|---|---|---|
| **funding_fade** (95th pctile) | −0.30R (n=9, percentile warmup eats the early IS) | **+0.231R/fill (n=20, 10W-10L)** | 8/9 positive | the survivor — CANDIDATE, exploratory grade |
| vwap_break (causal, post-IB) | −0.11R | −0.30R (n=9) | 0/9 | dead — iteration 2's edge was the leak |
| absorption (ranging only) | −0.42R | −0.40R (n=12) | 0/9 | dead |
| cascade | 0 setups | 0 setups | — | parked (27 raw cascades/6mo; redesign question) |

Honesty grading of the survivor, in full: its center (95th pctile) was
chosen AFTER iteration 1's gradient — partially selected; its IS
disagrees in sign on a thin warmup sample; n=20 OOS is small; nothing
about it can leak (the funding rate is public before the timestamp,
entries are timestamped). Expected flow ~1.9 setups/week ≈ +0.45R/week
if the OOS number is real. **This is a candidate, not a proven edge —
and only forward cards can promote it.**

## The plan (pragmatic, per the mandate)

**intraday-2.1 = a FORWARD EXPERIMENT, not a reader product claim.**

1. **Detection runner** (the build item, ~a day): $0 cron on the VPS
   around the funding timestamps (00/08/16 UTC ± the entry window) +
   the session window for witness families. No LLM anywhere.
2. **Product-candidate arm**: funding_fade@95 cards — emitted, hashed,
   journaled, resolved, POSTED on the agent bot with an unmissable
   EXPLORATORY flag (comex CDO demand). NOT in the reader brief; no
   authority claimed. Kill criteria: N=30 forward read (sign +
   descriptive CI, no verdict language), −8R family stop, freeze if
   below +0.10R/fill at N=40 (Grok's clause).
3. **Witness arms from birth**: vwap_break-causal (post-IB), the 92nd-
   pctile funding variant — free evidence accumulating weekly.
4. **intraday-1.0 continues UNCHANGED** (brief + its decision-count-
   free cards): a witness-grade experiment does not retire a product
   surface. (Reversal of the draft plan's point 3, driven by the
   downgraded evidence.)
5. **Comex amendments adopted**: single-family launch principle;
   live-friction validation (after 15 fills, measured slippage vs the
   0.115% model; >30% divergence = automatic freeze + restatement);
   grid-promotion door CLOSED for the first 60 forward cards (any
   promotion needs Vincent's explicit go); router definition +
   causality test in RULESET at launch; IS/OOS table + CI on the
   dashboard before the first card; 90s staleness SLA on the runner
   (late signal = no card).
6. **The search ledger** (false-discovery accounting, published):
   intraday-2.0 (2 families, dead at gate) + 2.1 iterations 1–3
   (4 families × 9-cell grids, 1 leak found and burned). Every future
   claim carries this denominator.

## Where a REAL edge hunt goes next (not tonight)

The honest lesson of 300+ replayed configurations: on public 5m
price/flow data, net of real friction, BTC intraday is heavily
arbitraged — the survivors are in (a) DATA others don't have (our HL
whale-liquidation archive deepens weekly and is exactly the
"cascade" family's missing trigger), (b) EVENT structure (CPI/FOMC
straddles — IV and the calendar are already in state), (c) longer
holding (the swing product, where our verified machinery already
operates). Each is a pre-registered proposal away, none is blocked.

## Iteration 4 — the framework-assumption audit (Vincent's design
## challenge: "les critères sont trop stricts… un truc ne marche pas
## dans la conception")

Four inherited assumptions, each flipped ONE at a time on the same
detectors and data (probe job 31318280136). The verdicts:

1. **Management overlay: PARTIALLY GUILTY.** Removing BE+scratch
   improves or holds every family — funding_fade IS goes −0.30 →
   −0.09R and OOS +0.23 → **+0.25R**; absorption OOS flips to +0.14R
   (but see below). The experimental management was imported across
   the friction boundary and it was a net drag. **Adopted: the 2.1
   experiment launches UNMANAGED; BE/scratch run as virtual arms.**
2. **R:R ≥ 2 bar: ACQUITTED.** Loosening absorption to 1.3 made it
   WORSE everywhere (OOS −0.66R): the marginal setups the bar
   excluded were losers. The bar was protecting us.
3. **Taker-only cost: MARGINAL.** Maker-entry (0.085% RT) adds
   +0.05-0.08R/fill uniformly — it strengthens the survivor
   (funding_fade OOS **+0.30R at maker**, whose limit-at-timestamp
   entries are naturally maker-able) but resurrects nothing dead.
   **Adopted for the experiment where executable; measured live.**
4. **The 14:30 router amputation: ACQUITTED.** The all-day causal
   variant (yesterday's label) trades the morning and stays negative
   (OOS −0.07R, −0.02 at maker, n=27). The morning was not hiding
   the trend family's edge.

Absorption's no-mgmt OOS flip (+0.14R, n=12) comes with a strongly
NEGATIVE IS (−0.39R) — an IS/OOS sign disagreement on 12 trades is
noise, not a rescue. It earns a WITNESS slot, not a product slot.

**The honest answer to the design challenge**: the framework was not
suppressing hidden edges — two suspects acquitted, one real drag
found and removed. What remains true: one instrument, public 5m
data, real friction is a thin arena. The evidence-backed way to more
flow is not looser criteria but a BIGGER ARENA: the same machinery
on **ETH** roughly doubles the survivor's flow (~4 candidate
setups/week BTC+ETH), and the per-regime want is served as a
JOURNALING portfolio — candidate + witnesses — that forward data can
promote family by family.

## The amended experiment (v2 of the plan above)

- **Candidate arm**: funding_fade@95, UNMANAGED, POST-settlement
  entries only, maker-entry execution model where the fill allows,
  **BTC + ETH** (~4/wk combined; ETH results non-decisional until BTC
  has 20 fills, same clause as swing).
  **Final launch numbers (iteration 5, causally clean)**: the runner
  code review caught a SECOND lookahead — the gate had replayed
  pre-settlement entries with a funding rate that only exists AT the
  settlement. Post-settlement only: **+0.073R/fill OOS (n=20, 8/9
  grid positive, IS −0.13)**; the unmanaged+maker adjustments from the
  audit put the honest expectation around +0.09-0.14R/fill. Two thirds
  of the previously quoted +0.23 was the leak. The experiment launches
  anyway — it costs nothing, the measurement is clean, and the freeze
  clause (+0.10R@N=40) now sits deliberately ABOVE the replayed
  expectation: live must beat its own replay to survive.
- **Witness arms (the per-regime portfolio, journaled from birth)**:
  absorption-unmanaged (range), vwap-causal (trend), funding@92
  (time). Cascade still parked pending the HL-archive redesign
  (shock).
- Management BE/scratch as VIRTUAL arms on every fill.
- Everything else from the plan above stands (exploratory flag,
  agent-bot only, kill criteria N=30, freeze +0.10R@N=40,
  live-friction validation, 90s SLA, search ledger).

## Decisions needed from Vincent

1. **Go on the amended forward experiment** (funding_fade BTC+ETH
   unmanaged candidate + the per-regime witness portfolio)?
2. Confirm the audit verdicts: management removed (virtual), R:R bar
   kept, maker model adopted-where-executable, morning stays closed
   for the trend family.
3. The next arena when you want more flow: HL liquidation archive
   (shock family redesign) / event-driven CPI-FOMC / more instruments.
