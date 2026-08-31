# Victory conditions — what each verdict outcome triggers

**Drafted 2026-08-05 (comex review, CEO seat), BEFORE any product verdict
exists.** Committed now for anteriority: the danger identified by the
review is not a losing verdict — it is the day AFTER a winning one, when
excitement replaces protocol. This file pre-commits what each outcome
means so the decision is read, not improvised. DRAFT status: the agent
wrote it, Vincent amends and arbitrates — his edits in git history are
the signature. The verdict machinery itself lives in
docs/VALIDATION-intraday.md (H0/H1 at N=40 filled, net of 0.20R
friction); this file only says what we DO with each outcome.

## The scarcest resource

Money spent so far is small (~50$/month cap). The real investment is
Vincent's hours and attention across months of calibration. A victory
condition is only a victory if it justifies those hours going forward —
"interesting but unactionable" is a loss dressed as a draw.

## Outcome 1 — H1 fort

*The intraday cohort rejects H0 with margin (expectancy clearly positive
net of friction, CI clear of zero) AND H-C confirms (product beats its
shadow control).*

What it earns:
- docs/CAPITAL-RULES.md activates — in order, no steps skipped:
  mandatory paper-live period first, deliberately tiny size after.
- The selection-policy v2 spec cycle opens (full brainstorm→spec→plan,
  docs/superpowers/ resumes — recorded method decision).
- ETH intraday cohort opens IF its pre-registered promotion condition
  holds (BACKLOG: H1 with CI > 0).
- Round-2 hypotheses are pre-registered before any round-2 data.

What it does NOT earn — pre-committed refusals:
- No size beyond CAPITAL-RULES.md initial size, whatever the margin.
- No new products, assets or timeframes outside the pre-registered ETH
  promotion.
- No "the edge is real, let's iterate faster" mid-round tweaking — the
  next round's geometry freezes exactly like round 1's.

## Outcome 2 — H0 persistant

*Expectancy net of friction is flat or negative; the read does not beat
bare structure.*

What it means: the V1–V5 lesson extends forward — structure alone had no
edge, and this round says the LLM read (as currently selected) adds none
either. That is a RESULT, not a failure of the system: the measurement
machine did exactly its job.

What it triggers:
- Round 2 happens ONLY IF a pre-registered round-1 hypothesis was
  confirmed and implies a specific, falsifiable selection change
  (e.g. H-S confirmed → momentum-gated emission as a round-2 arm).
  "Try again and hope" is not a round.
- If no confirmed hypothesis offers a mechanism: the intraday product
  stops. Swing continues its own calibration to its own verdict.
- **Sunk-cost guard (pre-committed):** two consecutive H0 rounds on the
  same product without a confirmed mechanistic hypothesis = that product
  line ends. No third round on momentum of effort.

## Outcome 3 — zone grise

*CI straddles zero, or fills never reach the decision N, or the
fill-overlap disclosure shows N effectif far below N nominal.*

Default action: ONE additional round under identical rules (same
geometry, same friction, same hypotheses carried unchanged) to reach
decisive N. Zone grise is explicitly NOT a license to tweak — a tweak
mid-ambiguity guarantees the next readout is unreadable too. The
zone-grise round consumes the same sunk-cost budget: it counts as one of
the two rounds in the H0 guard if it resolves to H0.

## Standing rule

Whichever outcome lands, the readout is written BEFORE any decision is
taken, published in the build conversation, and Vincent arbitrates
go/no-go per the two-layers governance rule. Editing this file after a
verdict exists is a recorded protocol deviation (git diff = audit
trail), same rule as the VALIDATION and hypotheses files.
