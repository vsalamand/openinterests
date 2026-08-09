# Brief improvement plan + 360° product/performance dashboard

**Status: PLAN for Vincent, 2026-08-10** (his ask: *"le plan
d'amélioration du brief + dashboard de suivi des produits et des
performances pour avoir une vue 360 de ce qu'on fait"*). Two halves:
the BRIEF (the reading product) and the DASHBOARD (the 360 view).
Everything here is render/analysis-layer — non-contaminating for the
measurement; anything touching emission goes through RULESET.md.

## A. Brief improvement plan (priority order)

Sources: the 10x pass (2026-08-08, four voices), the panel findings
register, the plain-first doctrine, round-1 evidence.

1. **Event playbook block** (10x: ChatGPT; cousin of Gemini's
   catalyst→action matrix). Before a scheduled catalyst (CPI, FOMC,
   NFP): a deterministic three-scenario line — soft/base/hot × the
   expected move priced by the straddle break-even — and what each
   scenario does to the standing plan. Turns "close above X" into an
   EV statement on event days. Measured by: the judge's
   catalyst-coverage score + reader feedback. Render + prompt only.
2. **The no-signal day** (panel, recurring): when both branches are
   observation-only, the brief must say what would UPGRADE them (the
   condition, not a summary) — shipped in the prompt, unverified in
   production; verify on the next such day, then lock with a test.
3. **Check-in self-score** (10x: Fable): once a cohort crosses
   SLICE_MIN, the check-in's footer carries its own version's live
   record (`swing-2.1: 4W-2L, +1.8R`) — the falsifiable-bet framing,
   already computed for the dashboard, one line reused.
4. **Brief chart: structure minimalism** (CDO): keep weekly VA + AVWAP
   + the two branches; drop everything else. Frozen custom renderer —
   this is a SUBTRACTION, allowed under the freeze-except-bugs rule.
5. **TV Advanced Charts migration** — blocked on the license
   (Vincent's action); the spike plan stands (own datafeed, native
   long/short tool).
6. **Lexicon v0.7 revision** (deferred from the round boundary) — now
   possible under versioned iteration, but a lexicon bump reopens
   cohorts: schedule it WITH the swing-2.2 bump so the restart is
   paid once, not twice.

## B. The 360° dashboard (extends the existing HTML page)

The page exists (VPS, Caddy, basic auth, written by every run). Today
it shows: exposure, the book, events, charts. The 360 version adds
FOUR sections — all computed from data already journaled:

1. **PRODUCTS — one card per product×version** (swing-2.1,
   intraday-1.0, soon 2.2/2.0): status (live/suspended/retired since),
   the ruleset's one-line rule summary (from RULESET.md), cards
   emitted/filtered/filled, W-L, cumulative R **with the distance to
   the −15R stop rule as a progress bar**, days since first card.
2. **MEASUREMENT — the honest read**: per version, published-vs-
   filtered arm comparison (the filter's own verdict), the virtual
   policy table (BE-only vs partials vs unmanaged on the same fills),
   MFE/MAE profile (is the round-trip pathology fading?), hypothesis
   status lines (H-M, H-I1…) with n/SLICE_MIN progress — "insufficient
   N" rendered as such, never hidden.
3. **COSTS — per product**: monthly spend vs the ~50$/mo cap
   (metrics rows already carry `product`), cost per emitted card, the
   extrapolation line. The CFO seat's view, always current.
4. **OPS + CHANGELOG**: the health-check line, data-gap flags, and
   the last 5 RULESET.md changelog entries — the "what changed and
   when" that makes version slices readable at a glance.

Implementation: `dashboard.py` gains the four sections (pure readers
of cards/filtered/shadow journals + metrics + RULESET.md), each with
coherence tests (the card counts on the page agree with the journal),
asserted by health_check. No new process, no new cadence — the page
is written by every run, as decided.

## Sequencing

1. Scored validation loop on the two product plans → converge → build
   swing-2.2 + intraday-2.0 (this week, the hard deadline).
2. Dashboard 360 sections 1+4 (cheap, pure render) ship WITH the
   swing-2.2 build; sections 2+3 the same week.
3. Brief items 1–3 next, one preview round each; 4 opportunistic;
   5 blocked on license; 6 rides the 2.2 bump.
