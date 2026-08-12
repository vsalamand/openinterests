# Weekly review — standing protocol

Fired by Vincent's claude.ai Routine (created 2026-08-03 from the web UI;
session-local crons are deprecated — they died twice in-memory). The
Routine's prompt should simply say: *run the weekly review per
docs/WEEKLY-REVIEW.md and report in French* — this file is the protocol of
record, so the prompt never needs editing when the protocol evolves.

The 2026-08-03 audit found ~25 real defects, almost all introduced in the
72 hours before it ran. Lesson: at this build velocity, debt compounds in
days — a weekly adversarial pass keeps it near zero. Agent finds/fixes/
ships alone; Vincent arbitrates anything that touches protocols, products
or budgets (the two-layers governance rule).

## The run, in order

0. **THE OBJECTIVE, RE-STATED AND CHALLENGED** (2026-08-12, Vincent:
   *« ça vaut le coup de redéfinir ensemble régulièrement l'objectif…
   ça évitera de perdre du temps et d'optimiser les mauvaises
   choses »*). Before any audit, one paragraph answering **"what is
   this product for, and is what we are building the shortest path to
   R"** — not "is the current plan well executed", which is the
   question every other step already asks. Name the week's work
   against the seven stages of docs/INTRADAY-CYCLE.md and say which
   stage each item served; work that served no stage is the signal.
   This step exists because a five-round validation loop once polished
   a governance document to 3,6/5 while stages 1 and 5 of the product
   stayed empty, and nothing in this protocol asked the question that
   would have caught it.

1. **Mechanical invariants first** — read the latest report-workflow dump
   (fire `deploy/.report` if stale) and check the `health check` section:
   `deploy/health_check.py` asserts workflows→runners wiring, forced-push
   guards, DATA_KEEP/gitignore coherence, crontab presence, and journal
   effects (today's market_history row, shadow activity after a full
   brief). Any FAIL is the week's first work item.
2. **Four-angle adversarial audit** — spawn independent read-only
   auditors, each hunting real defects with file:line + concrete failure
   scenario + severity (no style nits):
   - *pipeline/ops*: runners, workflows, crons, DATA_KEEP, failure
     degradation, silent-green paths;
   - *measurement*: cards/resolver/journal/shadow semantics, dedupe,
     hashes/anteriority, capture completeness vs the pre-registered
     hypotheses' needs;
   - *generation/delivery*: gate/lint contracts, prompt/profile routing,
     Telegram/chart delivery, panel vendors;
   - *project coherence*: tests vs recent features, CLAUDE.md/docs vs
     code, data tracking policy, exemplar validity.
3. **Fix and ship** — everything actionable goes through the standard
   ship loop (tests green → PR → merge → rebase). Genuinely ambiguous or
   protocol-touching findings are NOT fixed silently: they go to Vincent
   with a recommendation.
4. **Panel digestion** — read the week's `briefs/*-panel-*.md` (the
   report-workflow dump carries the day's; older ones live on the VPS):
   triage every finding into fixed-this-week / fixable-now (data quality
   and form: ship it) / prompt-editorial (queue with the editorial work) /
   product-protocol (→ Vincent). The delta mode means the LATEST panel
   file per product lists exactly the still-open findings — a finding that
   reappears round after round is a process failure, not a backlog item.
5. **Process/docs/tests review** (Vincent's original ask): stale docs,
   untested new paths, CLAUDE.md accuracy — and groom `docs/BACKLOG.md`
   (the durable queue: prune done items, re-rank, pull round-boundary
   items forward when a verdict lands).
6. **Comex checkpoint** (added 2026-08-05, Vincent's ask for a weekly
   comex — folded into this review rather than a second ritual: same
   cadence, no meeting inflation; the FULL comex review re-runs at round
   boundaries only). One line per seat, only escalate what changed:
   - *CEO*: are we still inside docs/VICTORY-CONDITIONS.md, or is scope
     drifting toward an outcome nobody pre-committed to?
   - *CPO (reader value)*: the latest Friday reader-value answer
     (brief-layer only — never a trading signal), and what it changes.
   - *Risk*: docs/CAPITAL-RULES.md untouched? any exposure creep
     (execution-flavored features shipping before their phase)?
   - *CRO (revenue)*: standing seat, added 2026-08-05. Revenue is 0 BY
     DESIGN during calibration (journal private, no monetization) — the
     seat tracks revenue READINESS: evidence of willingness-to-pay,
     what the journal publication decision waits on, what a first
     paying reader would need that we don't measure.
   - *CDO (design)*: standing seat, added 2026-08-06 (Vincent). Owns the
     READING experience end-to-end: Decision Box hierarchy, chart
     legibility, Telegram rendering (blockquote/chunk constraints).
     Instruments: the vision chart-review score, the panel copywriting
     score, reader screenshots, and the RENDER AUDIT below. Standing
     question: can the reader decide in 10 seconds on mobile? Guard:
     design serves the DECISION, never engagement — no proof-looking
     aesthetics that imply authority the data doesn't carry (the Market
     Owl lesson, 2026-08-05).
     **Render audit** (added 2026-08-06 after mobile rows wrapped for
     days under a fully green suite): run
     `python3 scripts/dev/render_preview.py --telegram` on the week's
     latest real read and READ THE OUTPUT — width flags, blockquote
     conversion, duplicated blocks. The mechanical half is already a
     test (`test_monospace_blocks_fit_a_phone_column_budget`); this step
     catches what no assertion states, which is exactly the class of
     defect that produced it.
   - *CFO*: spend vs the ~50$/month cap (the dashboard's COÛTS line).
   Protocol/product/budget findings → Vincent, as always.
7. **Report in French**: what was found, what shipped, what waits on
   arbitrage, the panel scorecard (findings fixed vs still open per
   product), cohort/journal status (N per cohort, shadow count), cost
   check vs the ~50$/month cap, and the comex checkpoint lines.

## Standing discipline rules (recorded after the audit)

- **Temp workflow edits revert in the SAME ship loop.** A production
  workflow repurposed for a one-off probe left the intraday product
  without its fallback for two days, green the whole time. Probe → read
  logs → revert, one sitting, never "later".
- **A green job must assert its effect.** Any new automation gets an
  effect check (artifact exists, journal grew) in health_check.py, not
  just an exit code.
- **New wiring gets an end-to-end test.** The shadow cohort shipped with
  unit tests but no test that a full run writes the journal — that class
  of gap is what the coherence auditor hunts.
