# Swing v2 — rules review for validation

**Status: ARBITRATED 2026-08-10** (Vincent: *"BE seul, oui, oui"* —
BE-only without partial, 15m-close entries, re-trigger) — **swing-2.2
is frozen as §2+§3+§4 with the BE-only choice**, and now goes through
the scored panel+comex validation loop (Vincent's directive of the
same day) before it is built and shipped. Original review status
below, kept for the record.

**Status (superseded): FOR VINCENT'S VALIDATION, 2026-08-10.** Trigger: *"Gestion :
la règle n'est pas bonne. 50% à 0.5R n'est pas efficace. Fais le
calcul… je ne vois pas la règle [du break-even]… Je veux revoir les
règles du round swing v2 pour valider. Notamment les entrées et
sorties sur m15."* Consequence already shipped: the management half of
swing-2.0 is **SUSPENDED before its first card** (ruleset bumped to
swing-2.1 = emission filter only). Monday launches the filter alone;
the management rule ships as swing-2.2 once validated here.

## 1. The calculation (Vincent asked for it — here it is)

Notation, for a 1R-stop / 2R-target plan: `p_T` = P(target),
`p_S(t)` = P(reaches +tR then still loses), `p_L` = P(loses without
reaching +tR). Expected value per fill:

| Policy | Winner pays | Salvage pays | EV gain vs no management |
|---|---|---|---|
| No management | +2R | — | — |
| 50% at +0.5R, BE | **+1.25R** | +0.25R | `1.25·p_S(0.5) − 0.75·p_T` |
| 50% at +1R, BE | +1.5R | +0.5R | `1.5·p_S(1) − 0.5·p_T` |
| BE at +1R, no partial | **+2R** | 0R | `1·p_S(1) − 2·p_dip` |

Reading:

- **50% at +0.5R is structurally inefficient — Vincent is right.** It
  banks a token 0.25R while the full −1R risk is still live before the
  partial, and it caps every winner at +1.25R: the trade risks 1 to
  make at most 1.25. It only "wins" when round-trip losers outnumber
  targets heavily (`p_S/p_T > 0.6`). Round 1 had `p_S(0.5)/p_T = 8/3 ≈
  2.7` — that is why the replay loved it. It was a **salvage patch on
  a bad selection**, not a trading rule: if the emission filter does
  its job, the ratio falls and the rule turns negative on its own.
- **The +1R family is where management is efficient**: the partial
  banks 0.5R (break-even on the remainder guaranteed at worst +0.5R
  total), winners keep 1.5R, and the rule needs only `p_S(1)/p_T >
  1/3` (round 1: 4/3). BE-only at +1R keeps the full 2R winner and
  costs only the wick-out term `p_dip` (price returns to entry after
  +1R, then would have gone to target) — unmeasurable at 1h candle
  granularity today, measurable on 15m data forward.
- Replay on the 22 round-1 fills (VPS run, extended policy set —
  numbers in the job log of the same date): the +1R family improves
  the round-1 book less than 50%@0.5R did — exactly the salvage-ratio
  effect above, and exactly why the round-1 replay must not pick the
  rule for a filtered round 2.

## 2. The BE rule — explicit, with its trigger condition (the missing rule)

Vincent: *"l'important c'est de savoir quand on bouge le stop. Si c'est
trop tôt, il se déclenche trop vite."* Proposed rule, in full:

> **The stop moves to break-even when a 15m candle CLOSES at or beyond
> entry + 1R.** Before that close, the stop is the invalidation, full
> stop. After it, the stop is the entry price. Nothing moves at +0.5R,
> nothing moves on a touch — a wick to +1R that cannot close there is
> not "established gain".

Why a 15m CLOSE and why +1R: entry-anchored BE stops die to stop-hunt
wicks (the perp market's specialty — the panel's strongest warning);
requiring a close filters the wick, and +1R is late enough that the
market has actually paid for the protection. This is Minervini's
"established gain" made deterministic.

## 3. The two conservative-side compensations (Vincent's idea, made rules)

If the BE stop is conservative-late, the cost is trades that die at
−1R which an earlier stop would have scratched. Vincent's proposed
compensators, drafted as pre-registrable rules:

- **Re-trigger.** A card stopped at BREAK-EVEN (not at the
  invalidation) leaves the plan armed: if a NEW 15m close beyond the
  original trigger prints before the card's expiry, ONE re-entry card
  is emitted (same levels, `retrigger_of` linking it to the parent,
  max one per parent, dedupe-exempt for this case only). A stop-out at
  the invalidation never re-triggers — the plan was wrong, not early.
- **Pyramid (add to a winner).** When the BE move fires (+1R on a 15m
  close), an ADD order arms at the entry price: if price retests entry
  and prints a 15m close back above it, add 50% of the original size,
  stop for the whole position at entry − 0.5R… **not recommended for
  v2.2**: it doubles the rule surface before the base rule has a
  single measured card. Proposed as a VIRTUAL policy first (computable
  forward on 15m data), product candidate for v2.3.

## 4. Entries and exits on 15m (Vincent's carried question, now in the rules)

Proposed swing-2.2 fill semantics — the daily close still ARMS the
plan (the brief's rule is untouched); the 15m layer decides execution:

| Event | v1 rule (today) | Proposed v2.2 rule |
|---|---|---|
| Entry | touch of the trigger | **first 15m CLOSE beyond the trigger** after the arming daily close |
| Stop (invalidation) | touch | touch — unchanged (a stop that waits for a close can blow far past; the loss cap is worth more than wick immunity) |
| BE move | n/a | 15m close at/beyond entry +1R (§2) |
| BE stop, once moved | n/a | touch of entry |
| Partial | n/a | **none — BE-only, arbitrated 2026-08-10** (winners keep the full 2R the R:R minimum promises) |
| Target | touch | touch — unchanged (a resting limit fills on the touch) |
| Re-trigger | n/a | §3, one per parent |

So the complete managed life of a swing-2.2 card (BE-only, as
arbitrated): *15m close beyond trigger → in, full size. Touch of
invalidation → out −1R. 15m close at +1R → stop moves to entry,
nothing sold. Then: touch of entry → out 0R (and the re-trigger arms,
§3); touch of target → out +2R; expiry → the mark.* Every clause is
computable from 15m/1h candles; HL serves 15m (~52 days deep) — the
resolver gains a 15m pass for v2.2 cards.

## 5. What launches Monday vs what waits for validation

- **Monday (swing-2.1, live)**: emission filter only. Cards fill on
  touch, hold to target-or-stop — v1 semantics, unchanged.
- **swing-2.2 (this document, after Vincent's validation)**: §2 BE
  rule + §4 15m semantics + §3 re-trigger. One bump, one changelog
  line, cohort restart per the standing contamination clause.
- **Questions to validate/amend**: (1) partial 50% at +1R with the BE
  move, or BE-only (no partial, winners keep 2R)? My recommendation:
  **BE-only** — with the filter live, the salvage ratio should fall,
  and BE-only is the only policy whose winners still pay the 2R the
  R:R minimum promises; the +1R partial is the fallback if the wick-out
  cost shows up in the forward 15m data. (2) Entry on 15m close
  (yes/no)? (3) Re-trigger rule (yes/no)?


## 6. Round-1 scoring amendments (2026-08-10, panel 4.0/5 · comex 3.25/5)

Eight voice-lens reviews (4 AI voices × expert + comex). Adopted — the
convergent findings, now PART of swing-2.2:

- **Time-scratch, ACTIVE** (6 of 8 slots — the strongest convergence):
  a filled card that has never printed a 15m close ≥ entry +0.5R after
  **72h** exits at the market price. Cuts the round-trip erosion the
  BE rule alone cannot reach.
- **BE offset**: the moved stop sits at **entry +0.1R** (not exact
  entry) — a break-even exit must be break-even NET of the counted
  0.10R friction ("un BE à 0,00R net reste une perte", Gemini).
- **ETH guards** (4 voices): (a) correlation guard — an ETH card whose
  direction matches an OPEN BTC swing card is routed to the witness
  arm (same-trade-twice, not diversification); (b) ETH results are
  non-decisional until BTC swing-2.2 has 20 fills; the −15R stop rule
  reads per asset.
- **Re-trigger risk accounting** (Fable + Grok): the re-trigger shares
  its parent's PLAN id — the journal reports R per plan alongside R
  per card (a plan can cost up to 2R; the stop-rule arithmetic uses
  plans); and a re-trigger is FORBIDDEN if the regime has flipped to
  ranging since the parent's emission (consistency with the filter).
- **BE kill-criterion, pre-registered** (Fable, both lenses): at N=30
  fills, if the R the BE rule COST (BE exits whose unmanaged
  counterfactual reached the target, × their lost R) exceeds the R it
  SAVED (BE exits whose counterfactual hit the stop), BE-only dies and
  the +1R partial variant is the pre-named fallback. No gut call at
  2.3.
- **Filter review criterion** (Gemini comex): at N=30 witness-arm
  cards, the published-vs-filtered comparison decides keep/kill for
  the emission filter — pre-named, like the BE criterion.

Refused, with reasons: ATR-based stops (the invalidation is a
STRUCTURAL level — vol-scaling it changes the product's thesis; an ATR
variant joins the virtual set instead); a second orthogonal regime
vote (complexity before the first filter has any data — v2.3 queue);
removing the re-trigger (Grok comex) — kept, but measured under its
own plan-id accounting per the above.


## 7. Round-2 scoring amendments (2026-08-10, expert 4/5 unanimous · comex 3.5)

Adopted into swing-2.2:

- **Re-trigger demoted to the witness arm** (4 mentions — the least
  defended rule): its first 20 triggers journal virtually; it reaches
  the product only if EV-positive there, with its own kill criterion
  (R per plan < R per lone card at N → dead). Nothing published
  meanwhile — "une martingale déguisée en persistance" stays a
  hypothesis until it isn't.
- **Time-scratch: live at 48h** (grid pre-registered 48/72/96h and
  +0.4R/+0.5R measured virtually; the 72h number was naked).
- **Correlated-exposure caps**: max ONE active plan per direction per
  asset; ETH goes to the witness arm SYSTEMATICALLY while 20-period
  BTC/ETH correlation > 0.85 (not only on same-direction overlap).
- **ATR guard at emission**: a plan whose stop distance exceeds
  1.5 × ATR(14) does not emit (structural levels stay the thesis; a
  structurally-correct-but-3×ATR stop is untradeable in practice).
- **Power honesty** (SPRT ask): N=30 stays the review point but the
  criteria are sign + descriptive CI with the detectable effect size
  stated — no verdict language below it.

Refused: shortening the daily-close arming rule (it is the product's
core semantics, documented since day one); capping the virtual set
(it is compute-free at readout).


## 8. Round-3 amendments — VALIDATION LOOP CLOSED (2026-08-10, 4.1/5)

Scores: expert 4/4.5/4/4, comex 4/4/4/3 — three of four voices call
swing-2.2 launch-ready, residue is polish. Trajectory across the loop:
3.6 → 3.9 → 4.1. Final substantive folds (then the loop closes — the
one dissenting voice oscillated across rounds, the known
taste-oscillation convergence signal):

- **Grid selection pre-committed** (3 voices — the strongest residue):
  the scratch/BE grids (48/72/96h, +0.4/+0.5R, BE +1R/+1.5R) are
  DESCRIPTIVE; the live threshold changes only when the pre-named
  criterion fires — a virtual arm beats the live arm by ≥ 0.1R/fill
  at N ≥ 30 with a sign-consistent CI. Reading the grid first and
  picking after is the data-mining this clause forbids.
- **Second checkpoint at N=60** (Fable): N=30 only detects a large
  effect; the N=60 re-read is pre-registered now.
- **Same-candle tie-break** (Fable/Gemini): BE exit beats the scratch
  in the same 15m candle (conservative order: stop > BE > scratch >
  target inside one candle, matching SPEC §5.6's philosophy).
- **Frozen friction model on every counterfactual** (ChatGPT+Gemini):
  the 0.10R swing constant applies to ALL virtual arms and replays —
  a gross-vs-net mismatch between arms is a fabricated edge.
- **Entry drift cap** (Gemini): the arming 15m close must be within
  0.25 × ATR(14) of the trigger — beyond it the card invalidates
  (chasing a runaway close is a different, unpriced trade).
- **Invalidation touch-vs-close** runs as a named virtual arm from
  day one (already in the set; now explicit).
