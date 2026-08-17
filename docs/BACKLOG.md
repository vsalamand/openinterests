# Backlog — the durable work queue

Created 2026-08-05 (Vincent: "tu as un backlog ?" — it lived in session
memory, which dies with the session; now it lives here). Maintained by the
ship loop (done items move to CLAUDE.md's record when they carry a
decision, or just disappear), groomed by the Sunday weekly review.
Ordering inside a section ≈ priority. Anything touching protocols,
products or budget still needs Vincent's go before it starts.

**Grooming 2026-08-17** (first pass since ~2026-08-10 — the queue had not
been touched through ten days that changed the ground it stood on: round 1
closed, VERSIONED ITERATION replaced the round-2 framing entirely
(2026-08-09), the galaxy roadmap unlocked SOL/alts, stage 5 simulated
execution shipped, and the reader product entered shadow then shadow-zero
cost). Everything that only made sense inside the old "round 2" framing —
an entire section of this file — is removed rather than carried forward
stale: there is no round 2 to prepare for, rulesets bump on their own
weekly clock now (docs/RULESET.md, docs/INTRADAY-CYCLE.md §7). What
follows is what checked out as still genuinely open.

## Now / short term

- **Operator runbook** (`docs/RUNBOOK.md`): still doesn't exist. What to
  do when a brief doesn't arrive / a workflow is red / the VPS is
  unreachable — written for Vincent-without-the-agent.
- **`daily_brief.py` refactor**: the orchestrator is now ~2,750 lines
  (was ~1,100 when this line was first written) — the tripwire this item
  names, "the next bug that HIDES in it makes this P0", is closer than it
  was, not further. Still no incident has forced it.
- **VPS restore drill** (CTO rec, declined for now): rehearse
  `vps-setup.sh` + backup restore on a disposable VPS — still waiting on
  Vincent provisioning one (~5€).
- **Off-GitHub backup export** (CTO note): the offsite copy of the
  unrecoverable journals (`data/*.jsonl`, market_history) lives at the
  same provider as the code; a periodic export elsewhere is one cron
  line. Still not built.
- **Swing-day double-send guard**: an overnight event regen on a
  Mon/Thu could make the 06:30 cron re-send the same brief 6h stale.
  Still not built, and lower urgency now the reader product is in shadow
  (2026-08-15) — nobody receives either send.
- **Panel/comex spend instrumentation**: shadow-zero (2026-08-16) already
  cut daily generation/judge/panel spend to $0 for the reader product, so
  most of what this item worried about is now moot by construction. What
  is still uninstrumented is the WEEKLY comex/consult round spend
  (Fable-tier work) — check the dashboard's COÛTS line before assuming
  either way; it was last confirmed unwired 2026-08-03.

## Idea queue (pre-registration candidates)

Carried from the 2026-08-08 "10x" review (four voices, one open
reader-value question per Friday). Under versioned iteration these adopt
via a normal ruleset bump with its own pre-registration — never
mid-version — not via a "round boundary" that no longer exists.

- **Gamma-regime gate on breakout triggers**: three voices converged
  independently (Fable: OI-expansion + CVD alignment + gamma regime as a
  binary gate at the triggering close; Gemini: block breakout setups
  while dealers are long gamma; Grok: probabilistic acceptance score from
  gamma + skew + OI concentration). Whether this premise already has an
  answer in the phase-3 axis calibration (`analysis/axis_calibration.py`,
  GEX/flip/regime already ride card context) is itself worth checking
  before building anything new.
- **Event playbook** (ChatGPT): pre-event scenario distribution
  (soft/base/hot × expected move from straddle BE/skew/GEX) turning
  "close above/below" into an EV decision.
- **Check-in as self-scored bet** (Fable): cards already are the
  falsifiable bets; the idea is surfacing hit rate/expectancy ON the
  check-in once N supports it.
- **Live plan in the check-in** (Grok): full trigger/stop/target restated
  live instead of pointing at the brief — collides with Vincent's alert
  arbitration; parked unless he reopens it.

## Conditional / later

- **Executor app** (separate process; `data/cards.jsonl` is the one-way
  interface): spec cycle when a REAL-capital execution phase opens —
  stage 5's simulated execution (2026-08-12) is not this, it runs inside
  the existing agent at zero capital. The 4h-activation alert spec
  (Grok, on file in CLAUDE.md) ships with the app, not before.
- **Whale-positioning backtest (V6)**: legitimate under the
  new-data-axes clause once months of `liquidations_hl` archive exist.
- **EMA-distance selection feature**: recomputable retroactively from
  candle history — deliberately not captured; build it the day a version
  pre-registers it.
- **MVRV Z-score axis** (candidate, 2026-08-05, from a Market Owl ETH
  post Vincent shared): on-chain valuation, orthogonal to every axis
  currently captured (flow/structure/derivatives). Needs a free reliable
  source + history check, and pre-registration like any new axis.
- **Journal publication decision** (private during calibration; hashes
  prove anteriority retroactively). Unaffected by shadow status — the
  journal keeps accumulating during shadow, this is purely about whether
  and when it becomes public.
- **Scope freeze — current state, so this line doesn't read as still
  total**: the 2026-08-02 freeze partially lifted since. SOL + liquid
  Binance alts (and later HYPE/ZEC) are UNLOCKED (galaxy roadmap,
  2026-08-09); stage 5 SIMULATED execution exists (2026-08-12), at zero
  capital. Still off the table: any REAL or paper-live execution moving
  capital (CAPITAL-RULES.md governs that separately), and 1h/scalping as
  its own product (the intraday-2.x line already occupies that ground
  under a different identity).

## Removed this grooming pass (superseded, not silently dropped)

- The entire "In flight" section (all dated 2026-08-06: an armed
  `deploy/.probe` message, chart v3 verification, an AGENT_PROMPT
  question, prose-subtraction round 2) — ten days and dozens of shipped
  prompt/chart/product changes have overtaken every one of them, and
  none resurfaced in a panel finding since.
- "Round-2 conditions" and "Round-2 material" in full (arms, timeframe
  question, cohort restart, hypothesis re-registration, selection-policy
  v2 scope, stop rules, the frozen-geometry findings queue, PRD v1
  rewrite, swing VALIDATION.md pre-registration, ETH cohort promotion) —
  the framing they lived in (frozen rounds) was replaced 2026-08-09.
  Selection-policy v2 specifically is superseded by the CURRENT selection
  measurement work (phase 1-3, `docs/PLAN-FINIR.md`, axis calibration)
  already built and running.
- "Intraday exemplar promotion (A5, in the freeze window)" — the
  freeze-window vocabulary and the specific 2026-08-04 candidate read are
  from an intraday product generation (pre-2.0) several rewrites behind
  the current one.
- "ChatGPT panel voice" — DONE: `OI_PANEL_CHATGPT=1` flips automatically
  when envsync syncs a funded `OPENAI_API_KEY`
  (`analysis/panel.py`); the panel has run 4 voices since 2026-08-08.
- "Emission-filter hypotheses (momentum/grade/regime/crowding)" — folded
  into the current, much more developed selection-measurement doctrine
  (phase 1-3) rather than standing as its own line.
