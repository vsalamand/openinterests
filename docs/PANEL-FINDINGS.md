# Panel findings — the register

Created 2026-08-07, after Fable's verdict on the brief: *« trois panels,
corrections identiques, zéro appliquée : le produit ne s'améliore plus, il
se réimprime »*. The bottleneck was never "what to fix" — the findings are
precise and cost nothing. It is that **nothing forced a finding to a
verdict**. They lived in a build session, and a session ends.

## The rule

Every panel finding gets a row here within the round that raised it, and a
row leaves `open` only by one of three verdicts:

- **fixed** — with the PR that did it AND the test that keeps it fixed;
- **refused** — with the reason (a finding can be wrong, or right and not
  worth it);
- **deferred** — with what unblocks it (usually the round-1 verdict, for
  anything touching plan geometry or emission).

A finding that reappears while its row says `fixed` is a **regression**,
not a new finding. The open list is fed back into the panel prompt so the
reviewers can say so themselves.

**The register maintains itself.** Every reviewer ends with a machine-
readable `REGISTRE:` block citing the IDs it saw again and declaring what
is genuinely new; `analysis/findings.py` merges the day's panel files into
this file right after the panel runs. Nobody has to remember — which is
the only reason it will still be true in a month.

The `Raised` column is written by the machine: `first → last (n×)`. A
finding on its sixth round is not an opinion, it is a number.

**No row without a "test that closes it."** That column is the point of
the register: a fix with no test is a fix with a re-offence date. When no
test can exist (taste, prose, a judgement call), write `judgement` — and
accept that this one WILL come back, which is information too.

---

## Open — brief

| ID | Finding | Raised | Test that closes it |
|---|---|---|---|
| B-01 | Front IV cited to price an event that lands AFTER that expiry ("IV 23.3% → payrolls not priced", expiry 28h earlier). **4 recurrences.** | 08-04→07 | `lint`: an IV claim near a named macro event fails when `options.front_expiry_ts < event_ts` |
| B-02 | The nearest catalyst is not the one named: header says tomorrow's NFP while Claims land in 9h. **3 recurrences.** | 08-05→07 | renderer owns the "Today" line from the macro table (earliest event in-horizon), so the model cannot pick |
| B-04 | Three `-1.00R` in a row shown with no sentence of context — the number lands as a wound, not as evidence | 08-07 | judgement (prompt rule; the panel scores it) |
| B-05 | Whale liquidation zones at −70% / +427% of spot rendered as if they mattered | 08-07 | assemble: zones beyond ±15% of spot are dropped; test on a synthetic far zone |
| B-06 | Copywriting: "Position-weighted longs 1.5 against 1.21 by account" needs two readings | 08-07 | judgement (panel copywriting score) |
| B-08 | ETH order book: bid wall and ask wall both at 1,900, the bid flagged `crossed` and never purged | 08-07 | `validate_integrity`: a crossed or inverted book row never reaches the read |
| B-09 | Session value area presented while immature (VAL = POC = VAH, 3h of session) | 08-07 | `validate_integrity`: a session VA narrower than one bucket, or under 6h old, is suppressed |
| B-10 | "Structure breakdown" reading describes the present state instead of the break it names | 08-07 | judgement |
| B-11 | "Spot buying carries the tape" while 4h CVD is in distribution and taker is 0.85 sell | 08-07 | `lint`: a directional flow claim must agree in SIGN with the flow block it cites |
| B-12 | Triple confluence at 1,882.5 (VAH + LVN + AVWAP swing high) never named | 08-07 | renderer: confluence at a plan level is computed and rendered, not left to the model |
| B-14 | Two percentage referentials coexist unlabelled (Risk −3.7% from the trigger, −0.7% from spot) | 08-07 | renderer owns every distance and states its reference; test asserts both forms are labelled |

## Open — trading agent

| ID | Finding | Raised | Test that closes it |
|---|---|---|---|
| A-01 | Conflicting orders unflagged: a waiting SHORT at 63,300 fills near the open LONG's stop at 64,000 | 08-07 | `_agent_book`: a waiting entry inside another card's entry→stop span carries `⚠ conflict`; unit test |
| A-02 | Relations between orders unnamed: waiting ETH LONG 1,955 IS the open LONG's target | 08-07 | `_agent_book`: a waiting entry within tolerance of an open card's target renders `↳ add-on`; unit test |

## Open — check-in

| ID | Finding | Raised | Test that closes it |
|---|---|---|---|

## Open — chart

| ID | Finding | Raised | Test that closes it |
|---|---|---|---|
| V-02 | No current-price marker on the axis — spot is only in the title | 08-07 | render test: a price line at spot exists and is inside the visible range |
| V-03 | Colour hierarchy ambiguous: structure lines read like plan lines; four red lines at once | 08-06→07 | render test: structure and plan use disjoint colour sets; ≤ N lines of each kind |
| V-04 | The no-trade band is too low-contrast against the dark theme | 08-05→07 | judgement (contrast ratio could be computed; not yet) |
| V-06 | Footer text too small on a phone while it carries the candle rule | 08-07 | render test: footer font size ≥ the axis label size |
| V-07 | **The chart carries up to ten lines.** Every collision fix so far has been engineering around an overloaded picture. Vincent's ruling 2026-08-07: *"le nb de ligne importe peu, ce qui compte c'est l'UX lecteur et répondre à l'objectif"* — so the test is not a cap, it is subordination: the plan must be visually dominant and the structure must read as context | 08-07 | render test: structure elements are visually subordinate (thinner, dimmer, unlabelled pill-free) and the decision levels are the only ones the eye lands on |

## Deferred — plan geometry, until the round-1 verdict

Frozen by the 2026-08-05 geometry freeze: these change what a plan IS, and
a mid-round change contaminates the cohort. They are pre-registered for
round 2 in `docs/BACKLOG.md`.

| ID | Finding | Raised |
|---|---|---|
| B-03 | The 64,600 ask wall (104 BTC) + weekly LVN sit in front of the 64,900 long trigger and are never named. **6 recurrences** — the single most repeated finding in the project | 08-02→07 |
| B-07 | Event → level → action matrix instead of a passive catalyst paragraph (all three vendors' "lever no. 1") | 08-07 |
| B-13 | "Until the structure improves" carries no numeric upgrade condition | 08-06→07 |

## Fixed

| ID | Finding | Fixed | Test that keeps it fixed |
|---|---|---|---|
| A-03 | Live price and unrealised R missing on open positions | #126 | `test_agent_book_shows_live_price_and_unrealised_r` |
| A-04 | Waiting queue sorted per asset, hiding the nearest trigger | #126 | `test_agent_book_queues_by_proximity_across_assets` |
| A-05 | No "what changed today" — the reader had to diff two messages | #126 | `test_agent_book_leads_with_what_changed_today` |
| A-06 | Cumulative record illegible in the body | #126 | `test_agent_book_flags_a_sub_2_ratio_and_footers_the_record` |
| A-07 | Absurd ratios unflagged (0.1 and 15.8) | #126, #130 | `test_agent_book_flags_an_implausible_ratio_too` |
| A-08 | The ⚠ threshold was never stated, so it read as inconsistent | #130 | same test asserts the footer names it |
| A-09 | Chart caption "Open cards on the plan of record" means nothing | #129 | `test_chart_wiring_sends_photo_with_caption` |
| C-01 | The check-in's action was the last line | #128 | `test_checkin_day_...` asserts it is line 3 and agrees with the triggers |
| C-02 | "Flow since brief": raw uninterpreted deltas in a continuity message | #128 | same test asserts absence |
| C-03 | Weekend note two lines of noise | #128 | `test_friday_expiry_checkin_...` |
| C-06 | Everything in one weight — nothing stands out | #129 | `test_checkin_day_...` counts bold sentences (exactly one) |
| V-01 | Labels collide: three placement systems, each blind to the others | #129 | `test_no_two_chart_labels_overlap` (headless Chromium, pixel boxes) |

## Refused

| ID | Finding | Why |
|---|---|---|
| C-04 | `&gt;` renders literally on mobile | It does not. Telegram parses the entity; the reviewers were reading the WIRE format. The artefact we hand them is now written through `_as_read` (#128) |
| C-05 | Check-in header says 10:12 UTC for a 06:30 product | The reviewed copy came from a manual re-run. The scheduled run stamps its own time correctly |

---

## What is NOT covered by any test today

The honest map, so the gap is a decision and not a surprise
(2026-08-07). Ordered by what has actually bitten the reader.

1. **End-to-end on real data.** Every test drives fakes. Real state has
   shapes fixtures never have — a crossed book, an immature session VA, a
   liquidation zone at +427%. Fix: a nightly VPS dry-run of the whole
   pipeline (no Telegram, no cards) that runs gate + lint + integrity over
   live state and fails loudly. This is the single biggest gap, and the
   direct cause of "green suite, broken product".
2. **The image, beyond label overlap.** Contrast, colour semantics,
   whether a line is visible at all. Partly testable (contrast ratios,
   disjoint palettes, element counts), partly judgement.
3. **Telegram's own rendering.** We assert the source we send, never what
   the client paints. A screenshot test against a real client is out of
   reach; `_as_read` at least stops us from reviewing the wrong artefact.
4. **Prose quality.** By design: the judge scores it, the panel scores it.
   No unit test will ever say a sentence is worth reading.
5. **That a finding was addressed.** This file, plus the regression
   feedback into the panel prompt, is the instrument. Before it, nothing.
