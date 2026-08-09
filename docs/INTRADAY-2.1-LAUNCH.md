# Intraday 2.1 — LAUNCH PLAN (two-family flow portfolio)

**Status: FOR VINCENT'S ARBITRAGE, 2026-08-09** — the research loop he
mandated (*"continue jusqu'à ce que tu trouves un produit intraday qui
soit positif"*) converged in two counted iterations. This document is
the launch pre-registration candidate; once he validates, it freezes
into RULESET.md as **intraday-2.1** and forward cards become the only
verdict that counts.

## The evidence (gate21, 131 weekday sessions Feb-Aug 2026, OOS = last
## 40%, per-trade friction 0.115% RT / stop%)

| Family | IS | OOS | Grid | Verdict |
|---|---|---|---|---|
| **vwap_break** (trending days only) | **+0.455R/fill** (n=41) | **+0.495R/fill** (n=25, 14W-11L) | **9/9 positive** | LAUNCH |
| **funding_fade** (95th pctile) | −0.30R (n=9, thin warmup) | **+0.231R/fill** (n=20) | 8/9 positive | LAUNCH, exploratory-grade |
| absorption (ranging only) | −0.42R | −0.40R (n=12) | 0/9 | **dead** |
| cascade | 0 setups | 0 setups | 0/9 | **parked** (27 raw cascades in 6 months; the next-candle reversal clause kills 17 — a redesign question, not a tuning one) |
| **PORTFOLIO (pooled)** | **+0.108R** (n=70) | **+0.214R/fill** (n=57) · 5.4 setups/wk | — | — |

Honesty grading, before anyone quotes these numbers:

- **vwap_break is the strong claim.** Its regime assignment (trend
  family trades trending days) was written in the RESEARCH proposal
  BEFORE the first replay — iteration 2 implemented a design clause,
  it did not fit one. IS and OOS agree; every grid cell is positive;
  the ranging witness arm (−0.47R, n=122) is the router's own
  validation.
- **funding_fade is the weak claim.** The 95th-pctile center was chosen
  AFTER seeing iteration 1's gradient — its OOS is partially selected.
  Mitigation: the consultation independently demanded "true extremes
  only" before any replay ran. It launches at HALF weight in the
  book's reading (cards emitted, flagged exploratory) and its N=30
  kill criterion does the real judging.
- **Search count** (the false-discovery ledger): intraday-2.0 (2
  families, dead at its gate) + 2.1 iterations 1-2 (4 families ×
  9-cell grids). Every number above has survived this search; only
  forward cards can promote it to "edge".

## The product (what launches)

1. **Ruleset `intraday-2.1`** (RULESET.md entry at launch): two
   families, deterministic detection, window 07:00-21:00 UTC weekdays
   (F4 also at the 00/08/16 funding timestamps), 5m-close entries,
   management BE +0.1R on a 5m close ≥ +1R + 3h scratch (each with its
   N=30 kill criterion), per-trade friction accounting, 0.40%
   minimum-stop floor, expiry 21:00 (F4: entry +4h). Stops: −12R per
   family, −15R version. Frozen params = the grid CENTERS as replayed
   (vwap_break: vol 1.8× / band 1.0σ; funding_fade: pctile 95 /
   window 30min) — no post-launch tuning outside the pre-registered
   grid-promotion rule (a virtual arm beats live by ≥0.1R/fill at
   N≥30).
2. **Detection runner** (the new build item): a $0 cron on the VPS
   every 5 minutes during the window — fetch the day's 5m candles +
   funding, run the two detectors, emit cards (same journal, same
   dedupe, same resolver; `detect21` code IS what the gate replayed).
   No LLM anywhere in the loop.
3. **Delivery**: cards + post-mortems ride the existing agent bot;
   the 13:00 brief keeps its narrative slot and gains the day's armed
   2.1 context. **intraday-1.0 card emission retires the day 2.1 goes
   live** (one product, one card stream — the 1.0 interim cards were
   decision-count-free anyway).
4. **Witness arms from birth**: vwap_break on ranging days (the
   router's counterfactual); funding_fade at the 92nd pctile.
5. **Dashboard**: both families appear as product×version rows with
   the −12R/−15R bars; the gate's IS/OOS table publishes on the
   dashboard before the first card (gate-transparency clause).

## Decisions needed from Vincent

1. **Launch the two-family portfolio as intraday-2.1?** (Alternative:
   vwap_break alone — the strong claim — with funding_fade witness-only
   until its evidence firms forward.)
2. **Absorption dead / cascade parked** — confirm.
3. **intraday-1.0 cards retire at 2.1 go-live** — confirm (the brief
   itself continues).
4. Timing: build of the detection runner is ~a day; launch any weekday
   after your go. Swing-2.2's Monday launch remains untouched.
