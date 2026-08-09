# Comex review — round-2 conditions + the intraday freeze question

**Date:** 2026-08-09. **Trigger:** round boundary (round 1 closed
2026-08-08) — the full comex review re-runs at round boundaries
(WEEKLY-REVIEW step 6; seats defined there). **Status: agent DRAFT —
Vincent arbitrates.** Inputs: the closure readout, the management
replay, the 4-voice external panel consultation (unanimous: the current
intraday is degraded swing; freeze it; rebuild later on session
structure + orderflow), and docs/ROUND-2-PROPOSAL.md v2.

## CEO — are we still inside the pre-committed frame?

Two honesty flags, neither blocking:

1. **Round 1 closed early by product decision**, forfeiting the H0/H1
   verdict — recorded. The versioned-iteration model must not become
   "never verdict again": the VICTORY-CONDITIONS outcomes still apply,
   read on cumulative N per ruleset version instead of frozen windows.
   The two-H0-rounds sunk-cost guard is CLOSER than it looks: round 1
   was descriptively negative. If swing v2.0 hits its −15R stop or its
   cumulative read stays H0-flavored, the guard's question — continue,
   pivot, or stop — goes to Vincent as pre-committed, not re-argued.
2. **Freezing intraday reverses Vincent's own 2026-08-01 decision**
   ("je préfère lancer l'intraday le plus rapidement"). The reversal is
   evidence-driven (62% no_fill, 1W-4L, 4/4 external voices) and
   Vincent raised the doubt himself — but the decision line must say
   plainly: the launch was premature, the product as shipped measured
   nothing the swing didn't. That lesson (a product needs its OWN edge
   thesis before its own cadence) is the round-1 tuition fee.

**Position: GO on v2.0 swing-only + intraday freeze**, with the
freeze recorded as a reversal, not silently.

## CPO (reader value) — what does the reader lose?

The 13:00 weekday brief disappears; the daily check-in stays. What the
reader actually received from intraday: mostly observation-only
sessions and cards that lost. The reading loss is a rendezvous, not
value — and the reader is the one who called the similarity. The swing
product's v2.0 changes are reader-positive: the plan will now state
its management rule (take 50% at +XR, stop to BE) — the brief finally
says what happens AFTER entry, which post-mortems showed was the
missing half of the story. **Position: GO.** Condition: the Execution
block renders the management rule deterministically, and SURFACES.md
gains the row before it ships.

## Risk — capital rules, exposure creep, measurement drift

CAPITAL-RULES untouched: no capital, cards only. The partial+BE rule is
execution-FLAVORED but stays paper — it changes measured semantics, not
exposure. The real risk of the new model is **adaptive drift dressed as
versioning** (change rules weekly, cherry-pick the version that looks
good). Guards already in the design: version stamps hashed with cards,
dated changelog, −15R per-version stop, verdicts on cumulative N only.
Red line to write into RULESET.md: **a version comparison is only ever
read forward** (a version's numbers start at its own first card;
retroactive replays are labeled counterfactual). **Position: GO with
that clause.**

## CRO (revenue readiness) — does this move us toward a payable product?

Yes, materially. A paying reader buys ONE product with a measured edge
journal, not two unproven cadences. Focus sharpens the story: "swing
brief, falsified live, managed like a trader manages" is sellable the
day the cumulative read turns; a degraded-swing intraday actively
damages it (an expert eye spots the clone — four external ones just
did). The v3 intraday refonde (session/orderflow) is the natural
future upsell, built only if/when the swing proves the machine.
**Position: GO. Freeze helps revenue readiness.**

## CDO (design) — the reading experience

Freezing intraday removes the one product whose authority the data
never carried — publishing a daily brief whose cards lose 4 of 5 is
exactly the "proof-looking aesthetics" the CDO guard forbids, applied
to the product level. One product = one reading grammar on mobile.
Design work item for v2.0: the management line in the Decision Box /
Execution block must fit the 40-column budget and say the rule in
trader-bare words. **Position: GO.**

## CFO — spend vs the ~50$/month cap

Intraday generation was the single biggest recurring line (~14$/mo
order of magnitude) plus its panel share (~independent). Freezing
roughly halves recurring spend while swing v2.0 adds no generation
cost (filter + management are deterministic; virtual policies are
free). Headroom funds: the session/orderflow data axes needed for a
real v3 intraday (dev-time cost, near-zero run cost), and the
occasional consultation (~cents). **Position: GO — the freeze pays for
the rebuild's prerequisites.**

## CTO/ops — a freeze is an action, not an absence

The intraday wiring is asserted BY health_check (crons 1-5, weekend
guard, workflow → runner). A clean freeze must FLIP those assertions
(assert the crons are absent/disabled and the workflow is off), not
delete them — otherwise the first regression silently re-launches the
product. Checklist for the v2.0 ship: disable intraday.yml schedule +
run-intraday crons, keep the journal readable (dashboard/track-record
lines must tolerate a cohort that stops growing — they already do,
cohort-filtered), flip health_check effect checks, register row for
the freeze with its guard test. Resolver v2 semantics (partial+BE) and
the ruleset stamp are the substantive work; both are pure-function
changes with fake-journal tests. **Position: GO — with the flipped
assertions as the condition.**

## Comex synthesis

**Unanimous GO** on: v2.0 = swing-only (BTC+ETH), breakout emission
filter + 50%-partial+BE management, versioned iteration, intraday
FROZEN with its refonde (session structure + orderflow, own levels,
own emission rules) queued as v3 material. Conditions attached: the
reversal is recorded (CEO), forward-only version reads in RULESET.md
(Risk), SURFACES.md row + 40-col render for the management line
(CPO/CDO), flipped health-check assertions for the freeze (CTO).
Open thresholds for Vincent, unchanged: filter = `ranging` alone vs
`ranging AND gex>0`; partial at +0.5R vs +0.7R; launch date.
