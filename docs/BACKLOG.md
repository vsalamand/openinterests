# Backlog — the durable work queue

Created 2026-08-05 (Vincent: "tu as un backlog ?" — it lived in session
memory, which dies with the session; now it lives here). Maintained by the
ship loop (done items move to CLAUDE.md's record when they carry a
decision, or just disappear), groomed by the Sunday weekly review.
Ordering inside a section ≈ priority. Anything touching protocols,
products or budget still needs Vincent's go before it starts.

## In flight — pick these up first after a session change

State of play at the end of 2026-08-06 (a long build day: product split,
chart v3, prose subtraction, agent review lens). Everything below is
either waiting on an external event or on a reader answer.

- **Agent review of the message SENT on 2026-08-06**: `deploy/.probe` is
  DELIBERATELY left armed, carrying the transcribed message (persistence
  shipped after that message went out, so this is the only copy). GitHub
  Actions stopped creating runs around 17:30 UTC — the run queued 15
  minutes and died, two re-fires produced nothing. Touch the file and
  push (NORMAL push: the forced-push guard skips rebases) once Actions
  recovers, read the note, then RESET THE PROBE TO IDLE. If it no longer
  matters, reset it to idle anyway — the standing rule is that a probe is
  never left armed.
- **Verify chart v3 on real data**: the previews were synthetic. The
  Friday 13:00 Day Trade is the first 15-minute chart in production; its
  13:05 vision review is the verdict (baseline: 2.5/5 on the 4h version).
- **Does a "what changed today" block belong in the agent message?**
  Neither the reader nor the agent could settle it; the question is
  embedded in AGENT_PROMPT, so the first three-voice review answers it.
- **Prose subtraction, round 2**: round 1 cut the dead formulas and
  capped the story walk. Still open per the panel: the day-with-no-signal
  problem ("stérile quand tout est en observation only") — the prompt now
  asks for the upgrade condition instead, unverified in production.
- **Friday reader-value ritual** (CLAUDE.md, comex decision 4): ask ONE
  open reader-value question in the build conversation, brief layer only.
  First one is due Friday 2026-08-07.

## Now / short term

- **Intraday exemplar promotion (A5, in the freeze window)**: fetch a
  clean real Day Trade read (2026-08-04 or the first strong new-format
  one) from the VPS via the probe channel, promote it to
  `exemplars/` as the tactical gold (the auction exemplar predates
  grades and every geometry rule). Same freeze date as the batch.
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

## Round-2 conditions — TO DISCUSS WITH VINCENT before anything launches

Round 1 CLOSED 2026-08-08 (Vincent: "Clos"; descriptive readout =
`analysis/round1_readout.py`, run on the VPS). Nothing below starts
until the round-2 pre-registration is agreed. **The complete proposal
is docs/ROUND-2-PROPOSAL.md** (2026-08-09: readout + management replay
+ sourced doctrine review + recommended design + the 5 decisions) —
this list is the raw agenda behind it:

- **Arms**: baseline emission vs gamma-gated emission (the 3-voice 10x
  convergence) — the first pre-registered comparison with an
  intervention arm, or a different lever if the readout points elsewhere.
- **Entry/exit timeframe at 15m or 5m** (Vincent, 2026-08-08, carried
  from a previous session): the swing/intraday cards resolve on 1h/5m
  candles but ENTER on the touch of a level drawn from 4h/daily
  structure; the question is whether round 2's execution semantics
  should define entries/exits on a 15m or 5m close instead of a touch.
  Changes card semantics → needs its own pre-registration and restarts
  whatever cohort adopts it.
- **Cohort restart date + N target + duration**: N=40 took too long at
  swing cadence; pick an N/duration the product can actually reach.
- **Which hypotheses re-register**: insufficient-N carries from round 1
  are candidates, not defaults (ROUND-1-HYPOTHESES.md Closure section).
- **Selection-policy v2 scope**: what the emission filter is allowed to
  use (docs/superpowers cycle resumes for this design — recorded method
  decision).
- **Stop rules**: VICTORY-CONDITIONS two-H0-rounds sunk-cost guard
  applies; define round 2's own early-stop honesty (round 1 stopped
  early without one — recorded deviation).

## Round-2 material (queued — was "at the round-1 boundary")

- **Selection-policy v2**: explicit rules over card-context features,
  designed through the full brainstorm→spec→plan cycle
  (docs/superpowers/ resumes — recorded method decision).
- **10x idea queue** (first pass 2026-08-08, four voices, folded here by
  the Friday ritual — pre-registration candidates for round 2, never
  mid-round):
  - **Gamma-regime gate on breakout triggers** — THREE voices converged
    independently (Fable: OI-expansion + CVD alignment + gamma regime as
    a binary gate at the triggering close; Gemini: block breakout setups
    while dealers are long gamma — names it the direct cause of the
    3W/10L; Grok: probabilistic acceptance score from gamma + skew + OI
    concentration). This IS the emission-filter family already reserved
    for round 2, and H-R (regime interaction) already measures its
    premise — tomorrow's round-1 decomposition can test it on the
    journalled card contexts (GEX/flip/regime are captured per card).
  - **Event playbook** (ChatGPT): pre-event scenario distribution
    (soft/base/hot × expected move from straddle BE/skew/GEX) turning
    "close above/below" into an EV decision. Cousin of Gemini's
    catalyst→action matrix from the same evening's probe.
  - **Check-in as self-scored bet** (Fable): already 90% built — cards
    ARE the falsifiable bets; the idea's delta is surfacing hit
    rate/expectancy ON the check-in once N supports it. Round-2
    editorial.
  - **Live plan in the check-in** (Grok): full trigger/stop/target
    restated live instead of pointing at the brief — collides with
    Vincent's alert arbitration; parked unless he reopens it.
- **Frozen-geometry findings queue**: every plan-geometry improvement
  the panels raise during the freeze lands here, pre-registered for
  round 2 — never mid-round. From the 2026-08-05 tactical panel:
  (a) confirmation/target logic conflict — a confirmation that clears
  the 65,000 wall for a target at 64,900 below it (Gemini's lever);
  (b) pre-defined upgrade condition for grade-C setups during a brief's
  validity (Fable's lever); (c) ΔOI on the trigger candle as a
  continuation-vs-purge read; (d) macro-print guard when the release
  lands inside the first evaluable 4h candle (ISM/JOLTS 14:00 UTC).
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
- **MVRV Z-score axis** (candidate, 2026-08-05, from a Market Owl ETH
  post Vincent shared): on-chain valuation — orthogonal to every axis we
  capture (flow/structure/derivatives). Under the scope freeze (no new
  data axes before the verdict); needs a free reliable source + history
  check, and pre-registration for a future round like any new axis.
- **Journal publication decision** (private during calibration; hashes
  prove anteriority retroactively).
- **Scope-freeze exits** (explicitly refused for now, revisit at the
  verdict): SOL/3rd asset, real or paper-live execution, 1h/scalping
  product.
