# ROUND 1 — pre-registered selection-layer hypotheses

**Pre-registered 2026-08-03, before the data exists.** The git commit that
introduces this file is the anteriority proof; any later edit is a recorded
protocol deviation (the diff is the audit trail, same rule as
VALIDATION-intraday.md).

## Closure (2026-08-08 — recorded protocol deviation)

Round 1 was **closed early by the reader** (Vincent: "Clos"), before any
cohort reached N=40 filled — the trigger was the swing journal at −0.53R
over 17 resolutions. Under the evaluation rules below, that means the
hypotheses are read as **descriptive sign-checks at closure**, not as the
pre-registered round-boundary confirmations: any slice under SLICE_MIN on
either side carries to round 2 unchanged, and nothing in the closure
readout may be claimed as "confirmed" beyond what the rules already
allowed. The readout of record is `analysis/round1_readout.py` (run on
the VPS, where the journals live). Hypotheses not decidable at closure
are candidates for re-registration in this file's round-2 successor —
re-registration is explicit, never carried by default. This section is
the audit trail of the early stop.

## Why this file exists

An exploratory look at N=40 will ALWAYS find something — that is the
forward-mode version of the V1–V5 backtest lesson (V2's in-sample edge died
out-of-sample; the false-discovery count compounds silently). Writing the
expected findings BEFORE the data turns the round-1 readout from
exploration into confirmation: a pre-stated directional hypothesis
confirmed on small N carries real evidential weight; the same pattern found
after the fact carries almost none.

These hypotheses are **non-decisional**. Product life/death is decided
solely by the pre-registered VALIDATION protocols (H0/H1 at N=40 filled,
0.20R friction). This file governs what the round-boundary analysis is
allowed to *claim as confirmed* and what must be labeled exploratory.

## State of the journals at registration (disclosure)

- Swing cohort (BTC+ETH, since 2026-07-28): first BTC pair emitted
  2026-07-28 — long filled and resolved at expiry, short open at last
  check. Single-digit N, no slice analysis run beyond the descriptive
  weekly report.
- Intraday cohort (BTC, since 2026-08-02): 2 cards emitted on the first
  live Day Trade Brief.
- Shadow control journal: **empty** (feature shipped 2026-08-02, first
  control pair expected 2026-08-03 06:30 UTC).

No outcome listed below was known at registration beyond the single
resolved swing long (+1 target hit). If that one datapoint biased any
hypothesis, the bias is disclosed here rather than hidden.

## The hypotheses (5, fixed — nothing may be added after data)

Each states a direction NOW so the round-1 readout is sign-confirmation,
not search. "Outperform" always means mean realized R per filled card, net
of the product's fixed friction, under the `touch` policy.

- **H-C (control).** The product cohort outperforms its shadow control
  cohort (mechanical 2R pairs, docs/SHADOW-CARDS.md) over the same
  briefs. This is the read-attribution hypothesis: if it fails, the LLM
  read adds nothing beyond the deterministic level geometry, and the
  selection layer — not the narrative — is where all round-2 effort goes.
- **H-G (grades).** Effective grades order outcomes: A ≥ B ≥ C in mean R,
  filled cards, both products pooled. Corollary: cards demoted by the
  deterministic R:R check (declared ≠ effective) underperform cards whose
  declared grade survived.
- **H-S (setup × momentum).** Breakout cards WITHOUT momentum
  confirmation at emission underperform reclaim cards; breakout cards
  WITH momentum confirmation close or reverse that gap. Momentum
  confirmation is deterministic and fixed now: `taker_4h` AND
  `cvd_24h_btc` both aligned with the card's direction (long: taker_4h
  ≥ 1.0 and cvd_24h > 0; short: taker_4h ≤ 1.0 and cvd_24h < 0). GEX
  sign, OI delta and news proximity are exploratory momentum axes for
  round 2, not part of this rule.
  *Amended 2026-08-03, same day as registration, pre-data (reader
  arbitrage, Vincent): the original unconditional "reclaim > breakout"
  ignored that initiative trade quality depends on regime or momentum,
  not on setup class alone. Recorded here rather than silently rewritten.*
- **H-R (regime interaction).** The reclaim-vs-breakout ordering reverses
  or vanishes in `trending` regime: breakout cards do relatively better
  when the Kaufman-ER regime at emission is trending than when it is
  ranging. This is the only regime-interaction hypothesis; it is expected
  to be the least powered.
- **H-F (crowding).** Fills taken WITH the crowded side underperform:
  cards whose direction matches an extreme funding percentile at emission
  (long with funding_pctile_90d ≥ 90, short with ≤ 10) do worse than the
  rest. Percentile thresholds fixed here, not tunable later.

## Evaluation rules (fixed now)

- Evaluated ONCE per product, at that product's round boundary (the
  VALIDATION decision point), never on interim looks.
- A slice with fewer than SLICE_MIN (8) filled cards on either side is
  "insufficient N — hypothesis carries to round 2 unchanged", not a result.
- Confirmation = the pre-stated sign holds; report the gap with a
  bootstrap CI as descriptive strength. No p-hacking dressed as rigor on
  N=40 — the claim ladder is: confirmed / not confirmed / insufficient N.
- Anything else the round-boundary analysis surfaces (sessions, IV, walls,
  whale posture, excursion shapes…) is **exploratory by definition** and
  can only graduate by being pre-registered for round 2 in this file's
  successor.
- H-C compares net expectancy product-vs-control at the SAME friction
  constant per product; control pairs from briefs that emitted no product
  card (or vice versa) stay in their cohort — the comparison is
  cohort-level, not per-brief matching.
- **Fill-overlap disclosure (pre-registered 2026-08-05, comex review,
  before any overlapping fills exist in the restarted intraday cohort).**
  Filled cards are not independent draws: two cards whose open intervals
  (fill → resolution) overlap in time share the same market move, and
  BTC/ETH cards overlap through correlation on top of that. N nominal
  therefore overstates N effectif, and every CI in this file is optimistic
  to that degree. The round-boundary readout MUST include: (a) the count
  and share of filled cards whose open interval overlaps another filled
  card of the same cohort, and cross-asset; (b) a cluster view — fills
  grouped by temporal overlap (transitive closure), mean R reported per
  cluster alongside per card, and the descriptive bootstrap resampled by
  CLUSTER, not by card. Analysis-only and non-decisional: it changes no
  emission, resolution or dedupe logic (non-contaminating under the
  VALIDATION clauses); it changes how honestly the same numbers are read.

## Feature inventory (what round-2 policy fitting will have)

Captured at emission in every card's `context` (product AND shadow) and
daily in `data/market_history.jsonl` — one shared field list
(`emit.market_fingerprint`) since 2026-08-03:

- Price/structure: spot, trigger_dist_pct, dist_7d/20d_high/low_pct,
  regime (Kaufman ER), setup_type, declared/effective grade, rr_at_emit.
- Flow: funding_8h_pct + 90d percentile, OI + 24h delta + 30d percentile,
  taker_4h, cvd_24h_btc, coinbase_premium_pct, etf_net_musd,
  stablecoin_7d_z, orderflow proxies when fired (absorption, CVD
  divergence, OI flush).
- Positioning: ls_global + 30d percentile, ls_divergence (top-trader
  accounts vs positions), basis_annualized_pct.
- Options: iv_front/30d, skew_7d/30d_pts, gex_musd_1pct, flip_usd.
- Liquidity: biggest observed whale liquidation zone per side (px, musd),
  whale net + gross long/short posture, top bid/ask depth walls
  (px, size, stability flag).

Capture-audit verdict (2026-08-03): the axes above marked skew, basis,
ls_divergence, walls, whale gross, coinbase premium, etf flow were fetched
but not archived — now captured, because none of them can be recovered
retroactively (no history API). Knowingly NOT captured because they are
recomputable from public candle/price history if ever needed: weekly VA
edges (vp_week), AVWAP scalars, EMAs, NQ/DXY correlations, modeled (non-HL)
liquidation clusters. Adding capture fields is instrumentation, not an
emission-logic change: it alters no trigger, price, dedupe key, grade or
resolution, so it does not contaminate running cohorts (VALIDATION
contamination clauses).
