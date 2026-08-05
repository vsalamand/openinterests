# Backlog — the durable work queue

Created 2026-08-05 (Vincent: "tu as un backlog ?" — it lived in session
memory, which dies with the session; now it lives here). Maintained by the
ship loop (done items move to CLAUDE.md's record when they carry a
decision, or just disappear), groomed by the Sunday weekly review.
Ordering inside a section ≈ priority. Anything touching protocols,
products or budget still needs Vincent's go before it starts.

## Now / short term

- **Intraday exemplar promotion (A5, in the freeze window)**: fetch a
  clean real Day Trade read (2026-08-04 or the first strong new-format
  one) from the VPS via the probe channel, promote it to
  `exemplars/` as the tactical gold (the auction exemplar predates
  grades and every geometry rule). Same freeze date as the batch.
- **Debrief the first full-stack Day Trade** (13:00 brief + 13:05 panels
  incl. the vision chart review) — findings feed the round-2 queue, not
  the frozen geometry.
- **Panel cost instrumentation + auto-throttle** at the ~50$/month cap
  (approved 2026-08-02; the dashboard's COÛTS line says "non
  instrumentés" until then).
- **Swing-day double-send guard**: an overnight event regen on a
  Mon/Thu makes the 06:30 cron re-send the same brief 6h stale. Rare;
  needs a design choice on the manual-resend channel before fixing.
- **Off-GitHub backup export** (CTO note): the offsite copy of the
  unrecoverable journals lives at the same provider as the code; a
  periodic export elsewhere is one cron line.
- **Operator runbook** (`docs/RUNBOOK.md`): what to do when a brief
  doesn't arrive / a workflow is red / the VPS is unreachable — written
  for Vincent-without-the-agent.
- **daily_brief.py refactor** (~1,100-line orchestrator): on a calm
  day. Tripwire: the next bug that HIDES in it makes this P0.
- **VPS restore drill** (CTO rec 2, declined for now): rehearse
  vps-setup.sh + backup restore on a disposable VPS — waiting on
  Vincent provisioning one (~5€).
- **ChatGPT panel voice**: re-enable with `OI_PANEL_CHATGPT=1` once the
  OpenAI account has API credits (key already synced).

## At the round-1 boundary (BLOCKED until the verdict — by design)

- **Round-1 readout**: VALIDATION-intraday H0/H1 decision at N=40 fills;
  ROUND-1-HYPOTHESES sign-confirmations; product-vs-shadow comparison.
- **Selection-policy v2**: explicit rules over card-context features,
  designed through the full brainstorm→spec→plan cycle
  (docs/superpowers/ resumes — recorded method decision).
- **Frozen-geometry findings queue**: every plan-geometry improvement
  the panels raise during the freeze lands here, pre-registered for
  round 2 — never mid-round.
- **PRD v1 rewrite** (PRD.md banner points here).
- **Swing VALIDATION.md pre-registration** (end of calibration).
- **ETH intraday cohort**: pre-registered promotion IF H1 with CI > 0.

## Conditional / later

- **Executor app** (separate process; `data/cards.jsonl` is the one-way
  interface): spec cycle when execution phase opens. The 4h-activation
  alert spec (Grok, on file in CLAUDE.md) ships with it, not before.
- **Emission-filter hypotheses** (momentum/grade/regime/crowding): only
  as pre-registered round-2+ comparison arms, never as silent filters.
- **Whale-positioning backtest (V6)**: legitimate under the
  new-data-axes clause once months of liquidations_hl archive exist.
- **EMA-distance selection feature**: recomputable retroactively from
  candle history — deliberately not captured; build it the day a round
  pre-registers it.
- **Journal publication decision** (private during calibration; hashes
  prove anteriority retroactively).
- **Scope-freeze exits** (explicitly refused for now, revisit at the
  verdict): SOL/3rd asset, real or paper-live execution, 1h/scalping
  product.
