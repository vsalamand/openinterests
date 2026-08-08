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

**A closed row that is later REVERSED or SUPERSEDED says so, in the row
itself.** Since 2026-08-07 the closed rows travel to the reviewers verbatim,
under "if you see this again, cite its ID as a regression" — so a row
describing behaviour the code no longer has does not merely age badly, it
instructs the panel to file the CURRENT product as a regression. Four rows
needed this within a day of the feed shipping (V-09 on its plan side,
K-15/K-17/K-21 on the dated close).

**No row without a "test that closes it."** That column is the point of
the register: a fix with no test is a fix with a re-offence date. When no
test can exist (taste, prose, a judgement call), write `judgement` — and
accept that this one WILL come back, which is information too.

---

## Open — brief

| ID | Finding | Raised | Test that closes it |
|---|---|---|---|

*(empty — every finding raised through 2026-08-07 has a verdict. New ones
arrive here automatically, from the reviewers' own REGISTRE blocks.)*

## Open — trading agent

| ID | Finding | Raised | Test that closes it |
|---|---|---|---|

## Open — check-in

| ID | Finding | Raised | Test that closes it |
|---|---|---|---|

## Open — chart

| ID | Finding | Raised | Test that closes it |
|---|---|---|---|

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
| A-05 | No "what changed today" — the reader had to diff two messages | #126 | `test_agent_book_leads_with_exposure_then_a_titled_today_block` |
| A-06 | Cumulative record illegible in the body | #126 | `test_no_legend_because_the_marker_says_what_it_means` |
| A-07 | Absurd ratios unflagged (0.1 and 15.8) | #126, #130 | `test_no_legend_because_the_marker_says_what_it_means` |
| A-08 | The ⚠ threshold was never stated, so it read as inconsistent | #130 | same test asserts the footer names it |
| A-09 | Chart caption "Open cards on the plan of record" means nothing | #129 | `test_chart_wiring_sends_photo_with_caption` |
| C-01 | The check-in's action was the last line | #128 | `test_the_checkin_is_an_alert_not_a_small_brief` — the action is now the only sentence in the body |
| C-02 | "Flow since brief": raw uninterpreted deltas in a continuity message | #128 | `test_friday_expiry_checkin_...` asserts absence |
| C-03 | Weekend note two lines of noise | #128 | `test_friday_expiry_checkin_...` |
| C-06 | Everything in one weight — nothing stands out | #129 | `test_checkin_day_with_valid_swing_bias_sends_one_liner_no_llm` counts bold sentences (exactly one) |
| V-01 | Labels collide: three placement systems, each blind to the others | #129 | `test_no_two_chart_labels_overlap` (headless Chromium, pixel boxes) |
| B-01 | Front IV cited to price an event that lands AFTER that expiry ("IV 23.3% → payrolls not priced", expiry 28h earlier). **4 recurrences.** | #132 | `test_iv_claim_about_an_event_after_the_front_expiry_is_blocked` + the two negative cases |
| B-02 | The nearest catalyst is not the one named: header says tomorrow's NFP while Claims land in 9h. **3 recurrences.** | #132 | `test_the_decision_box_names_the_nearest_catalyst_from_state` |
| B-05 | Whale liquidation zones at −70% / +427% of spot rendered as if they mattered | #132 | `test_zones_far_from_spot_are_dropped` |
| B-08 | ETH order book: bid wall and ask wall both at 1,900, the bid flagged `crossed` and never purged | #132 | `test_a_price_that_appears_on_both_sides_keeps_only_the_heavier_wall` + `test_a_moving_book_never_loses_a_real_wall` |
| B-09 | Session value area presented while immature (VAL = POC = VAH, 3h of session) | #132 | `test_a_young_session_serves_no_value_area` + `test_a_session_collapsed_onto_one_bucket_is_suppressed` |
| B-12 | Triple confluence at 1,882.5 (VAH + LVN + AVWAP swing high) never named | #132 | `test_confluence_is_named_on_the_ladder_row` |
| B-14 | Two percentage referentials coexist unlabelled (Risk −3.7% from the trigger, −0.7% from spot) | #132 | `test_every_distance_states_its_reference` |
| A-01 | Conflicting orders unflagged: a waiting SHORT at 63,300 fills near the open LONG's stop at 64,000 | #133 | `test_a_waiting_order_that_conflicts_with_an_open_one_is_flagged` |
| A-02 | Relations between orders unnamed: waiting ETH LONG 1,955 IS the open LONG's target | #133 | `test_a_waiting_order_at_an_open_target_reads_as_an_add_on` + `test_an_unrelated_order_carries_no_relation_marker` |
| V-02 | No current-price marker on the axis — spot is only in the title | #134 | `test_html_carries_the_full_plan_geometry` |
| V-03 | Colour hierarchy ambiguous: structure lines read like plan lines; four red lines at once | #134 | `test_the_brief_chart_carries_market_structure_and_the_plan` |
| V-04 | The no-trade band is too low-contrast against the dark theme | #134 | `test_no_two_chart_labels_overlap` guards the layout; contrast raised to a band the eye reads (alpha 0.14→0.20, 2px dashed border) — measured by the vision review, not by a unit test |
| V-06 | Footer text too small on a phone while it carries the candle rule | #134 | `test_the_footer_is_not_the_smallest_text_on_the_chart` |
| V-07 | **The chart carries up to ten lines.** Every collision fix so far has been engineering around an overloaded picture. Vincent's ruling 2026-08-07: *"le nb de ligne importe peu, ce qui compte c'est l'UX lecteur et répondre à l'objectif"* — so the test is not a cap, it is subordination: the plan must be visually dominant and the structure must read as context | #134 | `test_the_brief_chart_carries_market_structure_and_the_plan` — Vincent's ruling: not a cap, subordination |
| B-04 | Three `-1.00R` in a row shown with no sentence of context — the number lands as a wound, not as evidence | #135 | prompt rule (LOSSES ARE EVIDENCE) + `test_the_prose_rules_the_panel_keeps_raising_are_in_the_instructions`; the panel scores whether it landed |
| B-06 | Copywriting: "Position-weighted longs 1.5 against 1.21 by account" needs two readings | #135 | judge bar (ONE-READING TEST) + the same pin test |
| B-10 | "Structure breakdown" reading describes the present state instead of the break it names | #135 | prompt rule (READING A LEVEL YOU NAME AS BROKEN) + the same pin test |
| B-11 | "Spot buying carries the tape" while 4h CVD is in distribution and taker is 0.85 sell | #135 | prompt rule (a flow claim NAMES its metric and window) + the same pin test — the lint form fired on correct prose and was deleted |
| V-08 | Right-hand labels run over the price scale, masking the graduations | 08-07 | `test_no_label_runs_over_the_price_scale` — a regression I introduced the same day the placement was rewritten (`right:6px` positions against the WIDGET, which includes the scale) |
| V-09 | Two plan levels at one price print twice: an axis chip and an in-chart label, stacked and unreadable (the long's stop IS the short's trigger) | 08-05→07 | `test_no_two_chart_labels_overlap` — the chip absorbs the other title; the de-collision pass cannot separate them, one is drawn by the library. Plan-side twin: `test_every_box_names_its_own_risk_edge` — where a stop IS another position's ENTRY, that position's pill already names it on the same row, so the second copy goes. Two positions sharing a STOP keep both labels: each box has its own risk edge, in its own cell, which is how the standard draws it **SUPERSEDED by V-65 on the plan side**: the plan-side twin (dropping a stop label that is another position's entry) was REVERTED — the two live in different cells, so the second copy was not a duplicate, it was the only number on that box's risk edge. This row now covers the axis-chip case ONLY. |
| V-10 | The no-trade band darkens the red candles inside it — the V-04 fix over-corrected | 08-07 | the borders carry the band now (fill 0.20 → 0.09); measured by the vision review |
| B-15 | A real order-book wall reads as an invented number: only the LARGEST wall per side rendered in the table, while the prose may cite any wall in the book ("ask wall 65,500 absent from the table", twice in two days) | 08-06→07 | `test_every_order_book_wall_is_verifiable_not_only_the_largest` |
| K-01 | The trigger levels are printed three times: the action line, the bias clause, the Triggers block | 08-07 | closed by SUBTRACTION (K-11): neither the bias clause nor the Triggers block exists any more, and `test_the_checkin_is_an_alert_not_a_small_brief` pins the whole message. Its original tests went with the code they tested |
| K-02 | The NEAREST trigger is listed second (−1.1% under +2.7%) | 08-07 | closed by K-11: the alert names the nearest trigger and only that one — `test_checkin_says_tonight_decides_when_a_trigger_is_within_a_day` |
| K-03 | Two meta lines in the tail (weekend + next brief) | 08-07 | `test_friday_expiry_checkin_...` asserts the single condensed line |
| K-04 | The check-in was scored down three times for a 12:29 send — my $0 re-runs restamped the reviewed artefact | 08-07 | `test_a_resend_never_overwrites_the_days_reviewed_artefact` (#136) |
| K-05 | "Nothing to do today" is too categorical when a trigger sits 1.1% away — the decision is the same, the posture is not | 08-07 (preview r2) | `test_checkin_says_tonight_decides_when_a_trigger_is_within_a_day` — the yardstick is the typical daily range, not a fixed percentage; the twin case (out of reach ⇒ categorical) is asserted in `test_checkin_day_...` |
| K-06 | The check-in speaks for a standing plan it never identifies — the reader has to remember which brief is live | 08-07 (preview r2) | `test_the_checkin_is_an_alert_not_a_small_brief` asserts the tail "Plan from the Jul 20 brief · Next full brief: Thursday." — the one piece of furniture the arbitration KEPT |
| K-07 | 14:26 UTC stamped on a 06:30 product, two rounds running | 08-07 (preview r1→r2) | an artefact of the REVIEW, not of the product: `deploy/preview.py` stamps the scheduled hour — `test_preview_stamps_the_scheduled_hour_not_the_run_hour` |
| V-11 | Prices absent from the trigger labels (LONG·C / SHORT·C) — a regression from removing the axis chips, which carried the number | 08-07 (preview r2) | `test_html_carries_the_full_plan_geometry` asserts the price rides the title; the line is solid width-3 so a trigger never reads as the band's dotted border |
| V-12 | Labels split left/right with no visible rule — the eye reads in zigzag | 08-07 (preview r2) | `test_context_reads_down_one_column_on_the_left` (headless Chromium, measured x) — colour already carries the structure/plan taxonomy, position carries the reading column |
| V-13 | The spot line doubles a line already at that price (blue dashes + white dots on one pixel row) | 08-07 (preview r2) | closed by V-15: there is no hand-drawn spot line any more |
| V-14 | **A label printed against the wrong line** — "SL short 63,700" against the 63,300 line, "spot 1,903.55" against 1,882.5. Not cosmetic: a reader who trusts the picture puts the stop at the wrong price. Cause: collisions were resolved by pushing a label down 22px at a time | 08-07 (preview r3) | `test_no_context_label_is_printed_away_from_its_own_line` — collisions MERGE now ("SHORT 1,882.5 · SL long"), nothing moves |
| V-15 | The current price: asked for on the axis on one chart, called redundant with the header on another | 08-07 (preview r3) | `test_html_carries_the_full_plan_geometry` — the library's own last-value line + scale tag, the TradingView standard; it was off only because its chip collided with trigger chips, and there are none left |
| V-16 | Trigger confused with the no-trade band's orange border — **on all four charts**. The band's edges ARE the triggers, so each border painted a second line on top of one | 08-07 (preview r3) | `test_the_no_trade_zone_lives_in_the_header_only` — the coloured trigger lines are the edges; the fill is hatched, which also answers the "trop pâle" finding without the flat tint that darkened the candles |
| V-17 | Six to seven labels stacked at the left edge, over the candles — my own single-column fix, applied to the wrong edge | 08-07 (preview r2→r3) | `test_context_reads_down_one_column_on_the_left` now asserts the RIGHT edge: where the scale is, where the last candle is, where TradingView puts its own labels |
| V-18 | "SL long en vert pointillé, même style que TP long"; AVWAP, value area, spot and SL all thin dotted and indistinguishable | 08-07 (preview r3) | `test_the_brief_chart_carries_market_structure_and_the_plan` + `STOP_COLOR` — three roles, three styles: trigger solid thick, target thin dashed, stop dotted in one danger red |
| K-08 | "a trigger is 1.1% away" without its direction — a bias flip is not a continuation, and the reader had to scroll to find out which | 08-07 (preview r3) | `test_checkin_says_tonight_decides_when_a_trigger_is_within_a_day` asserts "the bearish trigger 63,700" — direction AND level, since the alert no longer carries a Triggers block to scroll to |
| K-09 | "Bias intact" certifies the plan without saying what holds | 08-07 (preview r3) | closed by SUBTRACTION (K-11): there is no Status line left to certify anything |
| V-19 | A short's target and a short's stop are both thin, broken and red — "TP short 62,229 peut se lire comme un stop", on two charts | 08-07 (preview r4) | `test_html_carries_the_full_plan_geometry` asserts the ROLE GLYPH (`◎ TP` / `✕ SL`): three roles, two sides and two hues cannot be separated by line style alone, so the label carries it — what the reviewers proposed themselves, twice |
| V-20 | "LONG · B 64,900" reads as "Buy 64,900" | 08-07 (preview r4) | same test — the grade is spelled `grade B` |
| V-21 | My own merge, over-applied: "SL long 1,882.5 · SHORT · weekly value area" put three registers on one line and made the SHORT trigger ambiguous | 08-07 (preview r4) | `test_structure_appears_named_or_not_at_all` — two roles is a merge, three is a sentence; context yields to the plan and never merges into it |
| V-22 | A context label glued to the library's price tag ("AVWAP collé au ticker") | 08-07 (preview r4) | same test parks the AVWAP on the last close and asserts the label yields **and its line goes with it** — an unnamed dotted line is not context, it is clutter |
| V-23 | No-trade hatch too faint on a dark phone — 4 voices over 2 rounds, after "trop pâle" 3 times before | 08-07 (preview r4) | a tint the eye reads as a surface PLUS the hatch, both keyed to the header's orange; measured by the vision review |
| V-24 | Dotted lines 1px, too thin for Telegram on mobile; footer too long and small while it carries the trigger rule | 08-07 (preview r4) | widths to 2; the footer leads with the rule ("Trigger = daily candle close, a wick doesn't count") and the glyph legend is gone — the labels explain themselves |
| V-25 | "IN long" without its entry price | 08-07 (preview r4) | the title carries `IN long 1,955` |
| K-11 | THE FORK, four rounds running: one reviewer scored the full check-in 4,5/5 ("rien de superflu") and asked for MORE, the other 2/5 and asked for a single sentence | 08-07 (r1→r4) | **Vincent arbitrated 2026-08-07: alert, not a small brief.** `test_the_checkin_is_an_alert_not_a_small_brief` pins the whole message — posture, distance to the nearest trigger, next brief — and names everything the ruling removed (Status, Spot, Triggers block, event risk, bias) so a regression is loud |
| A-10 | Position size and total risk absent — three findings, two reviewers, two rounds | 08-07 (r3→r4) | **Vincent arbitrated: exposure in R.** There is no capital during calibration, so euros would be a fiction, but a card IS one unit of risk — it is defined by its stop and every outcome is journalled in R. `test_agent_book_leads_with_exposure_then_a_titled_today_block` |
| A-11 | The day's resolutions float above the positions with no title | 08-07 (r3→r4) | same test — a named `TODAY` block |
| V-27 | **The standards decision.** Vincent 2026-08-07: *"je veux que tu utilises les standards d'affichage des traders. Ex: un trade est affiché avec l'outil long ou short de TradingView. Le volume profile affiche le POC et VAH et VAL."* Five rounds of reviewers could not tell a short's target from a short's stop, and I kept answering with colours, dash patterns and glyphs — because I was asking line styling to carry a distinction the STANDARD carries with an area | 08-05→07 | `test_the_plan_is_drawn_as_tradingview_positions` + `test_every_position_shows_profit_above_and_risk_below_its_entry` (headless Chromium: a long's green box is above its entry, a short's below) + `test_the_volume_profile_is_rendered_the_standard_way` |
| V-28 | The charts were one template for four products | 08-07 | `test_the_brief_chart_carries_market_structure_and_the_plan` + `test_the_agent_chart_carries_the_book_and_no_market_structure` |
| V-26 | R:R absent from the chart (refused once on the two-layers rule) | 08-07 (r4) | **Reversed:** the ratio is part of the position tool, and the brief already prints it net in the Decision Box and the caption. `test_the_chart_ratio_is_net_and_agrees_with_the_caption` keeps the three surfaces on ONE number |
| V-29 | A short's ENTRY line drawn in red — the same code as "stop"; in two seconds 63,700 read as a stop | 08-07 (r5) | `test_an_entry_line_never_wears_the_stop_colour` — green and red belong to the BOXES, the entry is the reference they are measured from, and the pill names the side. The tool's own convention |
| V-30 | The entry label centred in the box read as a box EDGE ("entrée ? cible ?") | 08-07 (r5) | it straddles its line on a pill now — a pill says "this names the line" |
| V-31 | The long's risk box swallowed the live-price marker | 08-07 (r5) | fill 0.20 → 0.13, so the library's dashed price line reads through it |
| V-32 | **The agent chart's footer said "Trigger = daily candle close"** while the position is already open — a conditional-entry rule contradicting the picture, on both agent charts | 08-07 (r5) | `test_the_footer_describes_the_product_it_sits_on` |
| V-33 | The no-trade zone named in the header but not materialised on the chart — asked for across five rounds | 08-02→08-07 | the WORDS, where the zone is. Every previous answer painted a surface, which then fought the volume profile for the one channel a shaded region has |
| A-12 | The book chart shows what is held but not how it is going | 08-07 (r5) | `test_a_filled_position_shows_what_it_is_doing` — no size exists during calibration, but a filled card's unrealised R is exact and is the book's own unit |
| A-14 | `⚠ conflict` with no counterparty and no consequence — **3 rounds** | 08-06→07 | `test_a_waiting_order_that_conflicts_with_an_open_one_is_flagged` asserts `⚠ vs LONG 64,900`; the footer states the consequence once, and it is the honest one — a card is a falsifiability instrument, not a position, so both resolve independently and nothing is netted |
| A-15 | Out-of-band ratios armed with no status ("rejeter ou isoler") — 2 rounds | 08-07 (r4→r5) | the footer says WHY they stay: emission is a pre-registered comparison arm, frozen until the round-1 verdict. `test_no_legend_because_the_marker_says_what_it_means` |
| A-16 | The live price absent — every distance in the book is measured against it | 08-07 (r5) | `test_agent_book_leads_with_exposure_then_a_titled_today_block` asserts the spot row |
| A-17 | The countdown on some rows only, read as an inconsistency | 08-07 (r5) | `test_every_waiting_row_carries_its_countdown_and_the_nearest_is_named` — on every row or none, compact (`5d` / `18h`), and the same test measures the worst-case row against the phone column |
| A-18 | `-0.0R` and the nearest waiting order unmarked | 08-07 (r4→r5) | `test_every_waiting_row_carries_its_countdown_and_the_nearest_is_named` (the marker) + `test_a_flat_position_shows_zero_without_a_sign` (the artefact — and its over-correction, `+0.0R` on a position that is down) |
| K-12 | "Nothing to do yet … tonight's close decides" — a reader in a hurry files it under "nothing to do" and misses the day's one appointment | 08-07 (r5) | `test_checkin_says_tonight_decides_when_a_trigger_is_within_a_day` — the evening leads: "Nothing before tonight's close — a close under 63,700 (0.7% away) turns the plan bearish" |
| K-13 | Direction implicit ("1.1% away", above or below?) and "Monday" with no date | 08-07 (r5) | same test + `Next full brief: Thursday Jul 23` |
| V-35 | A position's stop label landing on its own entry pill when the risk is tight | 08-07 (r5, ETH) | `test_a_positions_own_labels_never_crowd_its_entry` — pushed just clear, never past the 22px the anchor test allows |
| V-36 | Header "Aug 6" against candles running to the 7th | 08-07 (r5, both agent charts) | `test_the_header_says_what_its_timestamp_is_the_time_of` — it is the PLAN's stamp, and unlabelled it read as a contradiction |
| V-37 | The trigger rule too small in the footer, twice | 08-06→07 | footer 17px → 19px, above the axis size; `test_the_footer_is_not_the_smallest_text_on_the_chart` |
| V-38 | "plan of Aug 6" over a chart showing IN LONG — the contradiction I replaced the last one with | 08-07 (r6) | `test_the_header_says_what_its_timestamp_is_the_time_of` — a book is "as of" a moment, a plan is "of" a date |
| V-39 | The entry pill glued to the price scale on both agent charts | 08-07 (r6) | left of its own cell, not centred: with one position the cell IS the plan space |
| V-40 | `-0.6R` printed inside a GREEN label — a contradiction the eye resolves the wrong way | 08-07 (r6) | the P&L is coloured by SIGN, the label by side |
| V-41 | The red box nearly invisible on a dark phone while the green reads fine | 08-07 (r6) | per-hue alpha: red is a darker hue and needs 1.5× the green's |
| V-42 | The two risk boxes almost flush, read as ONE block — two opposite trades looked like one | 08-07 (r6) | a 20px gutter between cells |
| V-43 | The value area composited under the plan boxes and dulled the target | 08-07 (r6) | market structure is clipped to the CANDLE area: it describes the past, the plan space is the future |
| V-44 | The entry line at full strength across the whole frame — "bruit visuel", both charts | 08-07 (r6) | it fades into the history (gradient to 55%) instead of slicing through it; the level still reads against the price action that produced it |
| V-45 | `1,903.55` in the header against `1903.5` on the axis — one price, two roundings | 08-07 (r6) | the header formats at the AXIS precision |
| V-46 | "observation" unexplained; the NO TRADE watermark too pale | 08-07 (r6) | the footer names the threshold when a branch is under it; the watermark reads |
| K-14 | "tonight's close" — the daily one or a 4h candle? For a level 1% away the hour changes everything | 08-07 (r6) | `test_checkin_says_tonight_decides_when_a_trigger_is_within_a_day` asserts "tonight's 00:00 UTC close" |
| A-19 | TODAY before IN POSITION: what closed is history, what is carried decides | 08-07 (r6) | `test_agent_book_leads_with_exposure_then_a_titled_today_block` — the first reviewer allowed either placement, the second asked for this one |
| V-47 | **GRAVE — the ratio text truncated** ("0.3R · under the 2…") on both boxes: my own wording from an hour earlier, clipped by its own cell | 08-07 (r7) | `test_no_label_is_truncated_by_its_own_box` — `overflow:hidden` keeps a label inside its box and hides the fact that it no longer says anything. A label that does not fit is a label that lies |
| V-48 | The ratio missing from a branch whose profit box is too short — the branch whose ratio matters most | 08-07 (r7→r9) | `test_every_ratio_is_printed_once_and_on_its_target` — the first fix MOVED it (in the box when tall, on the entry pill when not), so one product printed it in two places; it now rides the TARGET, on its own row, always |
| V-49 | The entry line crossing the whole history — **3 rounds, every chart** | 08-06→07 | it fades IN over the recent candles (0 → 62%); `test_an_entry_line_never_wears_the_stop_colour` measures it |
| V-50 | The red fill still invisible after the border fix — 2 voices, 2 rounds | 08-07 (r7) | 1.25× the green's alpha: above the 0.13 called invisible, below the 0.195 that swallowed the price line. `test_the_risk_box_reads_without_swallowing_the_live_price` pins both bounds |
| V-51 | The entry pill on the box border and against the price scale | 08-07 (r6→r7) | outside the box when the book holds ONE trade (the cell is the whole plan space there); inside only when a neighbour could be hit |
| V-52 | The no-trade zone materialised only as floating text | 08-02→08-07 | shaded again — in the PLAN SPACE only. It was dropped because a full-width band fought the value area for the one channel a shaded region has, and the value area is clipped to the candles now |
| V-53 | The timeframe only in the footer legend | 08-07 (r7) | `BTC · 4h · Swing plan · spot 64,500` |
| K-15 | "tonight's 00:00 UTC close" is in fact TOMORROW's date — a tired reader can be a day out | 08-07 (r7) | `test_checkin_says_tonight_decides_when_a_trigger_is_within_a_day` asserts "the Jul 23 00:00 UTC close" **REVERSED by K-24**: the date this added was filed four times in one round as the ambiguity itself. `tonight's 00:00 UTC close` carries no date at all. |
| K-16 | No pointer to what happens if it triggers — 3 rounds | 08-07 (r5→r7) | "If it triggers, the plan is in the Jul 20 brief" — a REFERENCE, not an execution instruction, which matters because the reader does not execute during calibration |
| K-17 | "Nothing before the Aug 08 00:00 UTC close" hides that Aug 08 00:00 **is tonight** — dating it made it read as a future day | 08-07 (r8) | today first, the appointment second: "Nothing today — tonight's close (Aug 08, 00:00 UTC) decides: below 1,882.5 (1.1% below) the plan turns bearish". The distance carries its direction too **SUPERSEDED by K-24**: the dated form this produced is gone. |
| V-54 | The P&L printed "in green" on a losing position — filed twice | 08-07 (r7→r8) | measured pink already (`rgb(240,163,160)`); at 13–16px beside a green label it did not READ as a loss. Brighter red and a separator |
| A-21 | **The legend itself.** Vincent, 2026-08-07: *"a-t-on vraiment besoin de cette légende à chaque fois ?"* — and Grok had asked for it gone three rounds running | 08-05→07 | `test_no_legend_because_the_marker_says_what_it_means`. A legend is the symptom of a symbol that does not say what it means: `⚠` carried TWO meanings, which is why the two legends once defined it two different ways in one line. One is actionable and now spells itself (`⚠ vs LONG`, with the open card listed right above); the other — an out-of-band ratio — is not, since nothing is filtered, and it left the daily book. Judging emission quality is a weekly-dashboard question |
| V-58 | A waiting order alone in the book had a label and no line: the pending line starts at the plan space, but with one card the pill sits to the LEFT of it, so the label floated over the candles naming nothing (found by `/code-review` on the round-9 diff, before it shipped) | 08-07 (r9) | `test_a_waiting_order_alone_in_the_book_still_has_a_line` — the line reaches back to the pill; a label and the level it names are one object |
| K-19 | **"Nothing today" is slightly false — there IS something today: check the 00:00 UTC close.** Filed by BOTH voices, and the fifth round on this one sentence | 08-07 (r5→r9) | `test_checkin_says_tonight_decides_when_a_trigger_is_within_a_day` asserts the word "Nothing" is absent from that line. Four rounds pushed it between "nothing to do" (true of the hands, false of the day) and "tonight decides" (true of the day, silent on the hands); this branch fires BECAUSE a trigger is inside half a daily range, so the honest form says both: `One thing today: tonight's close (00:00 UTC, Aug 08) — below 1,882.5 (1.1% below spot) the plan turns bearish. Flat until then.` (the hour and the reference were settled a round later, by K-21 and K-20) |
| V-81 | **Grok never reviewed a chart.** Every TEXT product gets every available voice; `chart_review` was a FALLBACK chain, so the first vendor that answered ended the pass — and Fable always answers. Vincent, 2026-08-07: *"c'est souvent lui qui donne les feedbacks traders et lecteurs les plus pertinents"* | 08-07 (Vincent) | `test_every_vision_vendor_reviews_the_chart_not_just_the_first`. Inside Anthropic the model list stays a fallback: two models of one provider are not two voices. Cost: one extra vision call per chart per vendor |
| V-79 | **The confirmation filter swallowed real defects.** Inferring "this row confirms a fix" from PROSE dropped 7 of 8 realistic French defect rows — "la date n'est toujours pas corrigée" contains "corrigée" — and a `regression` row with it | 08-07 (found by `/code-review`) | The protocol carries it instead: `tient` is now a verdict, and `parse()` drops rows by VERDICT, never by wording. `test_a_defect_is_never_dropped_for_the_words_it_uses`. Silent under-reporting is the one failure this register exists to prevent, and strictly worse than a confirmation showing up as a row someone can delete |
| V-80 | Three fixes were closed by tests that could not see them: the hidden-queue tail (54 columns, unmeasured because the width fixture has no hidden cards), the per-cell pending line (`i == 0` makes the new expression identical to the old on a one-card fixture), and a reconciliation tolerance that passed only because every fixture ratio was 2.0 | 08-07 (found by `/code-review`) | The tail fits and is measured; the three-card test asserts each pending line stays inside its own cell (verified to FAIL when reverted); the tolerance matches the real rounding drift |
| C-06 | **Cited as a REGRESSION on both assets** — "aucune phrase en gras, le déclencheur ne ressort pas" — against a check-in that has exactly one bold sentence and a test counting it | 08-07 (r12, first ID ever cited back) | NOT a product regression: `_as_read` STRIPPED `<b>` from the review artefact, so the reviewer could not see emphasis that is there. The mirror of the `&gt;` defect SURFACES already records — a reviewer handed a format the reader never sees reports the format. Bold is now translated to markdown, which is what this artefact is. `test_review_artefacts_are_persisted_as_the_reader_sees_them` |
| A-38 | **Re-filed by BOTH voices, one citing the ID**: "agrégat +28.4R WAITING toujours incohérent vs 12.5R listés", "+2 more sans distance ni R, total non vérifiable" | 08-07 (r11→r12) | Naming the omission was not enough. The hidden rows now carry what the aggregate counts them for (`+2 more, further from spot · risk 2R if filled → +15.9R`), so listed + hidden = the EXPOSURE total. `test_the_waiting_queue_says_what_it_left_out` asserts the arithmetic CLOSES, not just that the line exists |
| V-74 | **A confirmation was journalled as an open finding.** `persiste` means "the defect is still there"; a reviewer used it for "the FIX persists" (a `persiste` row reading « date résolue »), and both rows entered the register as work | 08-07 (r12) | The REGISTRE instruction now spells the polarity out and says a holding fix gets NO row, and `parse()` drops rows whose own words confirm a fix. `test_a_row_that_confirms_a_fix_is_not_journalled`. A register that files a confirmation as open lies about how much is left |
| V-75 | "Les lignes dashed d'ordre s'étendent sur toute la largeur du panneau et traversent les cartes voisines" (ETH agent chart) | 08-07 (r12) | A pending line stays in its own cell — an order that has not filled has no history to be read against anyway, which is why it starts at the plan space at all. `test_a_waiting_order_alone_in_the_book_still_has_a_line` |
| V-76 | "Boîte +15.8R tronquée : cible 57,759 hors cadre, le bas de boîte se lit comme la cible" | 08-07 (r12) | `test_a_clipped_box_does_not_pretend_its_edge_is_the_target` — the border on the CLIPPED side is dropped: an open edge is what "it continues past here" looks like, and a closed one was a lie about where the target is |
| V-72 | **The register feed cut exactly the rows it exists to carry.** "Newest first" reversed the table on the assumption it was chronological; rows are inserted wherever their section sits, so the 9000-char cap dropped V-65 — the regression the whole change was built to make citable — along with every other round-11 row | 08-07 (found by `/code-review`) | Ordered by ID (`V-71` is newer than `V-09`) and round-robin across families, so the newest chart, agent, check-in and brief rows all survive the budget instead of one family spending it. `test_open_findings_are_fed_back_so_a_repeat_is_a_regression` |
| V-73 | A closed row cited as a regression was CORRUPTED by the ingest: `merge()` stamped the round count over column 3, which is `Fixed` (a PR number) in that table, and left the row filed as fixed — so a genuine regression never returned to an Open section and no test could see it | 08-07 (found by `/code-review`) | `test_a_closed_row_cited_again_reopens_as_a_regression` — the row moves back to its product's Open section, the fix reference moves into the finding ("closed by #156 and came back" is the whole content of a regression) |
| V-70 | The register feed fixed the TEXT channel only — `chart_review` still built its prompt with no register at all, and the vision reviewers are exactly who filed V-65 twice as NEW. Same for the truncation cap: raised on the Anthropic branch, left at 2000 on the branch that runs when Anthropic is out of credit | 08-07 (found by `/code-review`) | `test_the_register_reaches_the_vision_reviewers_too` and `test_a_vision_review_truncated_by_another_vendor_says_so_too` |
| V-71 | **The register now instructs the panel against the shipped product.** Feeding the closed rows verbatim means a row describing reverted behaviour tells reviewers to file the CURRENT product as a regression — four rows within a day of the feed shipping | 08-07 (found by `/code-review`) | Each amended in place (`SUPERSEDED by …` / `REVERSED by …`), and the register's rule section now requires it. `judgement` for the general case — no test can know that a row has gone stale |
| V-65 | **REGRESSION I CAUSED.** "Stop du LONG sans prix affiché sur le bord bas de la boîte rouge" — filed in rounds 10 AND 11, once as GRAVE, and both times as NEW because the reviewers had no closed row to cite it against | 08-07 (r10→r11) | The V-09 merge rule was right about a pile-up at ONE anchor and wrong here: the long's stop IS the short's trigger, but the two live in different CELLS, 170px apart, so dropping the second copy removed the only number on that box's risk edge. Reverted. `test_every_box_names_its_own_risk_edge` asserts both labels and that they are in different columns |
| V-66 | **The register could not name a regression.** Only the `## Open` rows travelled to the reviewers, and that list is EMPTY once everything has a verdict — so V-65 came back twice labelled `NEW`, and Grok filed "registre vide, suivi post-mortem non initialisé" | 08-07 (r11) | `open_findings` now feeds the CLOSED rows too, newest first, under a header that says to cite them with the status `regression`. `test_open_findings_are_fed_back_so_a_repeat_is_a_regression` asserts the order and the instruction |
| V-67 | **Two chart reviews were truncated mid-sentence** at the 2000-token cap — no score, no REGISTRE block, no error. The findings below the cut were lost and the register never heard about them | 08-07 (r11) | Cap raised to 6000, and a review that still hits it says so: `test_a_truncated_chart_review_says_so`. A truncated review reads exactly like a complete one that found fewer things |
| A-38 | "+28.4R agrégé WAITING incohérent avec la somme des →R individuels (12.5R)" — EXPOSURE counts every waiting card (a truncated risk figure is worse than none) while the queue shows five, so the total was unverifiable | 08-07 (r11) | `test_the_waiting_queue_says_what_it_left_out` — the queue names what it dropped (`+2 more, further from spot`). No silent caps: either the aggregate lies or the list says what it left out |
| V-68 | With three or more cards the pill dropped `IN`/`WAITING` by CARD COUNT, so a filled long read `LONG 64,900` and a reviewer inferred from the price alone that it was a waiting order — filing the solid entry line as a standard violation | 08-07 (r11) | `test_a_three_card_book_still_says_which_are_open` — the case that was actually filed, and which the first fix left broken (measurement alone still could not fit `WAITING SHORT 63,000` in an 84px cell). What the short form KEEPS is the state, not the side: the side is carried by the AREA, which is the whole point of the standard, while nothing else says whether the card is carried. Plus `test_a_two_card_book_keeps_the_full_entry_pill` for the width case |
| V-69 | "Label rouge « 0.3R · below 2R » placé dans la boîte verte du long, couleur contradictoire" — caused by moving the ratio INSIDE the profit box (V-61) | 08-07 (r11) | `test_a_sub_minimum_ratio_is_not_red_inside_a_green_box` measures the computed colour: amber, the caution channel this chart already uses, and provably not the loss red |
| K-24 | **"Double datation « tonight » + « Aug 08 »" — FOUR filings in one round**, two reviewers, both assets. Rounds 7 and 8 had ADDED the date, because "tonight's 00:00 UTC close" carries tomorrow's date and a tired reader could be a day out (K-15/K-17) | 08-07 (r7→r11) | The date is gone: `tonight's 00:00 UTC close`, on both branches of `_swing_checkin`. The count decides it — the ambiguity was never the missing date, it was two time references in one clause, and "tonight" needs no help. K-15 is hereby REVERSED, which is information about K-15, not about this round |
| A-37 | Two fixes stopped one surface short of the sweep: A-25's "never rounds to zero" skipped the BRIEF (`+0.0% from spot` in the Decision Box while the book said `+0.03%` for the same level), and K-21's hour-first ordering skipped the check-in's OTHER branch ("Watch the Aug 08 close" on the 07th) | 08-07 (found by `/code-review`) | `long_form._dist_pct` on the brief's two distance sites, and both branches of `_swing_checkin` now name the same appointment the same way. The registry row for each fact lists every surface it reaches — which is how a partial sweep gets recorded as closed |
| A-36 | The entry-pill overflow guard measured against the PLOT, so the leftmost pill of a two-card book kept its long form and spilled 31px into its neighbour's cell. Third correction of the same guard in one batch: cell (dropped words nobody needed to lose) → plot (spilled) → cell, but SHRINK first | 08-07 (found by `/code-review`) | `test_no_two_chart_labels_overlap` now drives the AGENT variant with two entries five dollars apart — the geometry the brief fixture cannot produce. The pill scales down to 11px before it drops `IN`/`WAITING` and the unrealised R: those two facts ARE the book, and losing words is the last resort |
| A-34 | **The registry drifted from the code inside one batch** — SURFACES said `⌛` where the code emits `⏳`, "never moves with the box geometry" where the placement now chooses a side, and "flagged `⚠` under 2" for a flag A-21 removed (`_RR_IMPLAUSIBLE` was dead code) | 08-07 (found by `/code-review`) | Every row corrected against the code, and the dead constant deleted. The registry only prevents the stale-twin defect if it is swept AFTER the last change of a batch, not after the first |
| A-35 | An expired-but-unresolved card printed ` expiring` on surface 5b (45 columns) while surface 5 suppressed the countdown — the two twins disagreeing on the same branch, plus `if rr` against `if rr is not None` | 08-07 (found by `/code-review`) | `_rel_time` returns empty past the horizon, like its twin: a card past its horizon belongs to the resolver, and the next run moves it to TODAY. `test_live_card_status_lines_ride_the_telegram_note` measures the columns |
| A-32 | **The short-form entry pill fired on every two-card book**, dropping `IN`/`WAITING` and the unrealised R — the two things the book is opened for — because the fallback measured the pill against its CELL, not against the space left before the price scale. Introduced by the A-30 clamp itself | 08-07 (found by `/code-review`) | `test_a_two_card_book_keeps_the_full_entry_pill`. It also wrote through `textContent`, which deleted the P&L span; it now edits the text node alone |
| A-33 | **`⌛` meant two opposite things in one message**: `_EVENT_ICON["expired"]` in the TODAY block, and "time left" on every position row two lines below. A-23 was filed about exactly that ambiguity, so the first fix moved it rather than closing it | 08-07 (found by `/code-review`) | `⏳` for the countdown, sand still falling; `⌛` keeps "time up". Asserted by the countdown regex in `test_every_waiting_row_carries_its_countdown_and_the_nearest_is_named` and its 5b twin |
| A-29 | **`<0.01%` shipped as a raw `<` into hand-built HTML.** Telegram 400s on it, `send_message` falls back to stripping the markup, and the whole agent book (or check-in) would ship with every header flattened — introduced by the A-25 fix itself | 08-07 (found by `/code-review`) | `&lt;0.01`, the same escape the check-in's comparators already use; `_as_read` unescapes it for the review artefact, so the reviewers still read `<0.01%` |
| A-30 | **The trading-layer rows no longer fit a phone at six-figure BTC.** ` target 107,000 · stop 103,000 · → +2.8R ⌛4d` measures 45 display columns against a 44-column budget, with ORDINARY values — the price scale changed under a row that had grown to four facts | 08-07 (found by `/code-review`) | `TP`/`SL` on surfaces 5 and 5b (the trading layer, whose user is the agent and whose native vocabulary this is); the brief and its caption keep "target/stop". Asserted at six-figure prices by the new width case in `test_live_card_status_lines_ride_the_telegram_note` |
| A-31 | Surface 5b — the no-agent-bot fallback — was four forms behind its twin (`+0.1% to entry`, `4d left`, no ratio) and had NO width test at all | 08-07 (found by `/code-review`) | One implementation for each fact (`_pct`, `_pct_mag`, `_card_rr`, `_rel_time`), and `test_live_card_status_lines_ride_the_telegram_note` now measures its columns. SURFACES.md lists 5b on all three rows |
| V-64 | **A register row can be green-by-SKIP.** `--with playwright` was not in the documented test command, so 19 render tests — including the only guards for V-58, V-60 and V-61 — silently skipped in the ship loop, and there is no CI to catch it | 08-07 (found by `/code-review`, not by a reviewer) | The command in `CLAUDE.md` and in the ship skill now carries `--with playwright`, and both say why. V-57 made a row point at a test that exists; this makes the test actually run |
| V-57 | **Every test the register names now has to exist.** Twice in one afternoon a row cited a test renamed or deleted with the code it tested, and twice a row was filed with prose instead of a name | 08-07 | `test_every_test_the_register_names_actually_exists` — it found TEN dead references the moment it was written, including one test my own edit had swallowed. A register pointing at tests that do not exist is worse than no register: it says a finding is guarded when nothing guards it |
| V-59 | The footer explained "dashed = order waiting" on a book that held no waiting order, so a reviewer went looking for the dash and filed the solid entry line as a contradiction (**GRAVE**, agent ETH) | 08-07 (r10) | `test_the_footer_explains_a_dash_only_when_one_is_drawn` — A-21 in its purest form: a legend for a symbol that is not on the picture. The clause appears only when a dash does |
| V-60 | The `IN LONG` pill printed over the last candles and hid the wicks it covered — both agent charts | 08-07 (r10) | Same cause as V-58 and the same fix: the pill was pushed LEFT of the plan space to keep it off the price scale. The plan space is empty by construction, so it lives at its left edge — `test_a_waiting_order_alone_in_the_book_still_has_a_line` asserts it is inside the plan space and on its line, and `test_no_label_runs_over_the_price_scale` now drives the AGENT variant too, where a wide pill in the rightmost cell still ran over the scale |
| V-61 | "Libellé 2.6R détaché de sa boîte, près du bord bas de l'écran" | 08-07 (r10) | `test_a_roomy_ratio_sits_inside_its_profit_box` — the first fix was a frame clamp that `/code-review` proved was DEAD CODE (the library's scale margins cap any label 70px above the trigger point), so it was recorded as fixed while the real cause stood: placed on the far side of the target, the ratio sat OUTSIDE the box, and a wide plan's target is clipped to the bottom. It now sits INSIDE the profit box whenever the box has room, which is where the standard puts it |
| K-20 | "(0.8% above) sans référence explicite" (BTC) and "double « below » ambigu" (ETH) — the percentage read as measured from the LEVEL, not from the price. Both voices, both assets | 08-07 (r10) | `test_checkin_says_tonight_decides_when_a_trigger_is_within_a_day` asserts `% below spot`. Two words, and they answer the standing "spot is missing" finding too: a distance FROM SPOT is the proximity, which is all an alert owes |
| K-21 | "« tonight's close (Aug 08) » reçu le 07 : micro-friction de datation" — pulling directly against K-15, which added the date because a tired reader was a day out | 08-07 (r10) | Same test. The HOUR leads, the date qualifies it: `tonight's close (00:00 UTC, Aug 08)`. Both findings are satisfied by ordering, not by dropping either **SUPERSEDED by K-24**: the ordering this settled no longer applies — there is no date to order. |
| A-22 | "« 1.2R » sur chaque carte ambigu entre risque et gain visé" | 08-07 (r10) | `test_every_waiting_row_carries_its_countdown_and_the_nearest_is_named` asserts `· → +N.NR ` — the arrow says what the card is going FOR. Same convention on the EXPOSURE rows AND on the agent chart, which travels in the same message: fixing the text alone left the picture labelling the same card `2.2R` (caught by `/code-review`, and exactly what SURFACES.md exists to catch) |
| A-23 | "Durées « 21h/4d » non étiquetées (âge de la position ou expiration de l'ordre ?)" | 08-07 (r10) | Same test asserts `⏳Nh`/`⏳Nd` (A-33 moved it off `⌛`, which already meant "expired"). " left" costs five characters the 44-column row does not have; a glyph everyone reads needs no legend to earn its place — and the detail row dropped to a one-space indent to pay for the rest |
| A-24 | "« risk 7R » pour les ordres en attente conflate risque potentiel et risque engagé" | 08-07 (r10) | `test_agent_book_leads_with_exposure_then_a_titled_today_block` asserts `risk NR if filled` on the waiting row. The one number a risk line must not overstate |
| A-25 | "Signe/précision des % de distance en WAITING ambigus, « +0.0% » masque l'écart réel" | 08-07 (r10) | `test_every_waiting_row_carries_its_countdown_and_the_nearest_is_named` asserts `+0.05%` on an order 0.048% from spot. The same round-to-zero defect was live in the CHECK-IN, on the branch that exists *because* the level is close, and is fixed there too (`% below spot` keeps hundredths under 0.1) |

## Refused

| ID | Finding | Why |
|---|---|---|
| V-77 | "Sens (SHORT) absent des pills WAITING, inféré de la géométrie seulement" (round 12) — pulling directly against V-68, filed one round earlier, which is why the side left the short form | The cell is ~84px with three cards and the state has NO other carrier, while the side has two: the pill's colour and the AREA the whole standard is built on. One of the two has to go and it is not the state. Stated in `CHART_PROMPT` |
| V-78 | "Bornes de la no-trade zone absentes du header" — on the AGENT chart | The agent chart is a BOOK, not a plan: it answers "what am I carrying", and a no-trade zone is a decision the brief makes. Per-product decision, 2026-08-07. Stated in `CHART_PROMPT` |
| V-62 | The no-trade zone missing from the chart — filed again on BOTH brief charts ("uniquement textuelle dans le header", "annoncée en header mais non matérialisée") | Vincent's decision, 2026-08-07: *"pour le chart à mon avis pas besoin de la zone de non trade."* Three renderings were tried and each collided (V-55). Now stated in `CHART_PROMPT`, so a fourth filing is the prompt's fault, not the product's |
| V-63 | "Pointillé du prix spot traverse la boîte stop du long, confusion possible avec un niveau du plan" — both brief charts | That dotted line IS the library's own last-value marker, i.e. the TradingView standard the charts were rewritten to follow. Crossing a box is what a price line does. Stated in `CHART_PROMPT` |
| A-26 | "Conflits ⚠ vs LONG sans règle de résolution (hedge ou fermeture ?)" — fourth round | There is no resolution rule because nothing is executed during calibration: two opposite cards resolve independently, there being no capital to net. A clause saying so is a legend for the one marker Vincent ruled must speak for itself (A-21). Stated in `AGENT_PROMPT` |
| A-27 | "Délai jusqu'au prochain trigger absent, décision impossible en 5s" | A time-to-trigger is not computable: it depends on price, not on the clock. The queue is sorted by proximity, the nearest carries `← next`, and each row carries its distance. Stated in `AGENT_PROMPT` |
| A-28 | "Section TODAY et record global en trop, diluent focus live" | Both are product decisions: TODAY is the post-mortem loop (resolutions of the last 24h, max 2 lines, after the positions), the footer record is the track record that makes the book credible over time. The other reviewer scored the same message 3,5/5 without asking for either. Stated in `AGENT_PROMPT` |
| K-22 | "Posture « Flat » placée après le déclencheur au lieu d'ouvrir le message" | K-18 already: the reader holds nothing during calibration, so a posture line at the head restates a constant. The alert leads with the one thing there IS to do today (K-19) |
| K-23 | "Action au déclenchement non verbalisée : « turns bearish » sans verbe d'exécution" | K-16 answers it with a REFERENCE, not an instruction — the reader does not execute during calibration, and a check-in that told them to would be the product this one was arbitrated not to be |
| K-10 | The event line names a risk with no consequence (one voice) / is superfluous in a continuity message (another) | Answered by SUBTRACTION, not by wording: the check-in carries no event line at all since Vincent's arbitration (2026-08-07). The five-word consequence I had just shipped went with it, and its test went with the code it tested — a test for a line that cannot exist is worse than no test |


| ID | Finding | Why |
|---|---|---|
| C-04 | `&gt;` renders literally on mobile | It does not. Telegram parses the entity; the reviewers were reading the WIRE format. The artefact we hand them is now written through `_as_read` (#128) |
| C-05 | Check-in header says 10:12 UTC for a 06:30 product | The reviewed copy came from a manual re-run. The scheduled run stamps its own time correctly |
| V-34 | Volume profile "absent" from the AGENT chart, filed twice as a standard violation | It is absent BY DESIGN: market structure is the reader's furniture, not the portfolio's (per-product decision, 2026-08-07). The chart lens now states it, so a third filing would be the prompt's fault, not the product's |
| A-20 | The ⚠ legend and the cumulative record "superflus en live" | The legend was demanded three rounds running by the other voice, and the record is the falsifiability layer's own scorecard — the whole point of the product. Both stay in the footer, read once |
| V-55 | The no-trade zone on the chart, in any form | **Third attempt, third collision — and this one cost the brief chart a full point.** Full width it fought the volume profile for the one channel a shaded region has; in the plan space it covered almost the same prices as the long's RISK box, so two amber hatched regions with the same bounds made the reader ask whether that area was a stop or a prohibition. **Vincent, 2026-08-07: "pour le chart à mon avis pas besoin de la zone de non trade."** It is off the chart entirely — there was never anything to draw: the zone IS the gap between two entry lines already on the picture, and the header states its bounds. `test_the_no_trade_zone_lives_in_the_header_only` |
| V-56 | The entry line dashed on an active position (ETH) | Measured solid: `linear-gradient`, not `repeating-linear-gradient`. The chart under review carried a waiting card alongside the filled one |
| K-18 | "Posture : flat" at the head of the check-in | The reader holds nothing during calibration — that is the product decision, not an omission. The BOOK is the agent bot's message; putting a posture line on the check-in would restate a constant |
| A-13 | Position size and capital on the book chart | Same reason as A-10: no capital is engaged during calibration, so euros would be a fiction. The unrealised R is there instead (A-12) |

---

## What is NOT covered by any test today

The honest map, so the gap is a decision and not a surprise
(2026-08-07). Ordered by what has actually bitten the reader.

1. ~~**End-to-end on real data.**~~ **CLOSED 2026-08-07** —
   `deploy/smoke.py`, cron 05:30 UTC and the report workflow: live state,
   the full publication gate on the day's cached read, the renderers and a
   real chart screenshot. No LLM, no Telegram, no cards. What it still
   cannot see: a defect that only appears in a GENERATED read, since the
   generation is the one step it skips.
2. **The image, beyond label overlap.** Contrast, colour semantics,
   whether a line is visible at all. Partly testable (contrast ratios,
   disjoint palettes, element counts), partly judgement. Three render
   tests exist now — overlap, the price-scale boundary, and the single
   reading column — all measuring geometry. Colour and contrast are still
   the vision review's job.
3. **Telegram's own rendering.** We assert the source we send, never what
   the client paints. A screenshot test against a real client is out of
   reach; `_as_read` at least stops us from reviewing the wrong artefact.
4. **Prose quality.** By design: the judge scores it, the panel scores it.
   No unit test will ever say a sentence is worth reading.
5. **That a finding was addressed.** This file, plus the regression
   feedback into the panel prompt, is the instrument. Before it, nothing.
