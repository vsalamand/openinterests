# Surface registry — where each displayed fact appears

Created 2026-08-07 after a defect review: the dominant error class was
never a logic bug, it was **the same fact changed on one surface and left
stale on its twin**. The system now has five products and ten render surfaces — the newest is a
PAGE, not a message; no one holds them all in their head. Change a fact,
sweep this list.

## The surfaces

| # | Surface | Code | Product |
|---|---|---|---|
| 1 | Brief `.md` (ten-second base + appendix) | `renderers/long_form.py` | brief |
| 2 | Telegram body (converted, chunked) | `notify/format.py`, `notify/telegram.py` | brief |
| 3 | Plan chart PNG — brief: one picture, the two branches of ONE decision; agent: **one picture per card** since 2026-08-08 | `renderers/plan_chart.py` — the plan is a Lightweight Charts **series primitive** (canvas) since 2026-08-08; the market context is still DOM over it | brief, agent |
| 4 | Chart caption | `plan_chart.plan_caption` | brief |
| 5 | Agent EVENTS (a card resolved, a conflict appeared) | `daily_brief._agent_events`, `_notify_card_events` | agent |
| 5c | The BOOK — what is carried, exposure in R | `daily_brief._agent_book` (rendered once, passed into 7) | dashboard |
| 5b | Agent book, no-agent-bot fallback | `daily_brief._live_card_lines`, `_cards_note` | brief |
| 6 | Check-in | `daily_brief._swing_checkin` | check-in |
| 7 | Weekly dashboard message (Telegram, ops) | `weekly_report.py` | ops |
| 8 | Full-data appendix table | `renderers/audit.py` | brief |
| 9 | **The dashboard PAGE** — exposure, the book, the report, the charts, the ruleset changelog, the galaxy roadmap status | `dashboard.py`, served by Caddy on the VPS | dashboard |

## Facts and their surfaces

| Fact | Appears on | Rule |
|---|---|---|
| Trigger price | 1, 2, 3, 4, 5, 6 | one display rounding per asset scale (`_disp` / `_fmt_px`). On 3, a price carried by TWO roles (one branch's entry is the other's stop — the no-trade zone's edges, by construction) keeps both labels and drops both role colours for the neutral `#d8d4cc`: one level, two boxes touching it |
| Target / stop | 1, 3, 4, 5, 5b | the BRIEF layer says "target/stop" (surfaces 1 and 4); the TRADING layer says `TP`/`SL` (5, 5b) — BTC at six figures put the worded row over the phone column with ordinary values, and the words were the eight columns; on the chart they are the EDGES of the position boxes (TradingView long/short tool), never separate labelled lines |
| R:R | 1, 3 (its own row, against the position's TARGET), 4 | always NET of friction, never the raw ratio — one trade, one ratio, in one place, on every surface. On the chart it rides the TARGET, never the entry and never the box: inside the profit box when the box has room, just beyond the target label when it does not |
| R:R per card | 5c → 7, 5b, 3 (agent variant) | GEOMETRIC ratio of the emitted card — a card is not a plan branch, its friction is priced at resolution. NOT flagged: judging emission quality is a weekly-dashboard question, and nothing is filtered during calibration (A-21). ONE FORM on both: `→ +2.2R`, the arrow saying it is the gain the card is going for — the book and the chart travel in the same message, and `2.2R` alone sat between the risk carried and the gain aimed at |
| Live price + unrealised R | 9, 5c → 7 | only for an asset the run priced; never a position we cannot price. The daily run is the only place the state and the read exist together, so it collects them and the page renders them |
| Resolutions of the last 24h | 5 (the post-mortem, one per card) | an EVENT: it fires the day it happens, on the agent bot. `_agent_book(include_events=False)` keeps it OFF the weekly, where a week-old resolution beside a live book restates history as news |
| Observation-only verdict | 1, 3(caption), 4 | one flag, once — never restated in prose. Two causes since swing-2.0, each named: net R:R under the minimum, or **filtered by rule (breakout in ranging regime)** — the filter flag takes the slot when both apply, and the branch's card lives in the filtered arm, never the product journal |
| Management rule | 1 (Execution block) | renders ONLY while the active ruleset carries one (swing-2.2 since 2026-08-10: the BE-only Execution line — 15m entry close, BE +0.1R after +1R, 48h scratch; see RULESET.md); rendered from `cards/ruleset.py` constants (lint-exempt: renderer-computed, not a state fact); the card hashes the same rule and the resolver applies it — plan, card and resolution can never disagree. Post-mortem scratch/BE stories read the CARD's hashed management, same no-twin rule |
| A/B/C setup grade | 3 (agent variant only), cards | trading layer: NOT on the brief or its chart |
| Candle rule | 1 (decision box), 3 (chart footer) | exactly twice: the box decides, the chart travels alone |
| Cards track record | 7 (AGENT section), 5b | brief keeps its OWN scorecard (`Previous call`) |
| Shadow control score | nowhere | the count of cards and of fills renders on 7 → 9; the W/L and the average R do NOT, and the line says why. `docs/SHADOW-CARDS.md` pre-registers the control cohort as read at ROUND BOUNDARIES — it is the comparison arm of H-C |
| Cost | 7 → 9 (COÛTS) | generation is priced in dollars (`openinterests.cost` has the rate card for the two Claude models the pipeline generates with); the panels are measured in TOKENS and never priced, because no rate card here covers Fable, Grok or Gemini. One line each, and a week with no panel says so rather than showing nothing |
| Health of the system | 7 → 9 (OPS) | the LAST line of `deploy/health_check.py`, verbatim — so it stays one line, and it NAMES its failures and warnings: a warning nobody can act on is a warning nobody acts on |
| Galaxy roadmap status | 9 ("Roadmap — où on en est") | `docs/GALAXY-ROADMAP.md`'s Statut section, rendered VERBATIM (2026-08-09, Vincent: "savoir où on en est à tout moment") — the plan's single source of truth, so this section is never generated, only quoted. Missed by the sweep that closed A-34 the same day (it landed a batch later); found by the weekly review, 2026-08-09 |
| Ruleset changelog | 9 ("Changelog des règles") | the last 5 `docs/RULESET.md` changelog lines, quoted — makes the PRODUCTS version-slices readable without a second document open. Same sweep gap as the roadmap row above, found the same review |
| Live positions | 9 (COMPLETE — every live card, priced or not: a state page's duty is the opposite of the book's), 5c → 7, 3 (agent variant, sent WITH the dashboard) | never on the brief, and never on the daily agent bot since the split: what is carried has no deadline while no capital moves (Vincent 2026-08-07) |
| How a waiting order relates to what is carried | 5c → 7, 9 | three markers, strongest first: `⚠ vs LONG` (it fills while that position is still live — STRICTLY inside its stop→target span, so both would be held at once), `↷ after SL` (opposite side, at or beyond either END of that span: the position closes at that very price, so they are never carried together), `↳ add-on` (SAME side at an open target: the same trade continued — an opposite order there is a succession, since the position closes at that price). Only `⚠` counts in EXPOSURE, and only on the rows the queue shows |
| A card's state (carried / waiting) | 3 (agent variant, the pill AND the box's dashed border), 9, 5c → 7 | the pill carries STATE AND SIDE — `WAITING SHORT 63,300` (Vincent 2026-08-08 soir, reversing his morning state-only call: one chart per card removed the width constraint that forced the choice, and the word confirms what colour only suggests on a phone). The short form — state + price — survives only as the packed-layout backstop's escape |
| Exposure in R | 9 (the page leads on it), 5c → 7 | one card = one unit of risk; no euros exist during calibration and none are invented |
| Emphasis | 6 (one bold sentence), 5, 9 | ONE SENTENCE in bold, not one `<b>`: the posture is bold, what qualifies it is plain and rides the same line. Counting bold SPANS let a two-sentence span through, and C-06 came back the morning a branch grew a second sentence |
| Action / posture | 1 (decision box), 6 (the whole message) | the check-in IS the posture line: an alert, not a small brief (Vincent 2026-08-07). What each side of the range means belongs to the brief. It never says the day is empty when a trigger sits inside half a daily range — that branch fires *because* there is something to do: name it, then the posture until then |
| Card countdown | 5c → 7, 5b | `⏳Nh` / `⏳Nd` — an expiry, not an age; the glyph because " left" does not fit the 44-column row. NOT `⌛`, which `_EVENT_ICON` uses for "expired" in the same message. Empty once the horizon is past: the card belongs to the resolver then |
| Distance to a trigger | 1 (Decision Box + ladder), 9, 5c → 7, 5b, 6 | measured FROM SPOT and never rounded to `0.0%` — these surfaces exist to say how close the level is. It NAMES its reference wherever another percentage with a different anchor sits nearby — B-14, closed on the brief, reopened by the page, reopened again by the BOOK. Two forms, one rule, because the media differ: on 9 (a table) the cell carries it, `+0.02% from spot`, since the column also holds a P&L measured from the FILL; on 5c/5b (44 columns on a phone) the BLOCK HEADER carries it once and every row under it inherits it — 5c has both blocks (`WAITING · % from spot`, `IN POSITION · % from fill`), 5b only the WAITING one, because its carried rows print no percentage at all, because a block holds one kind of row by construction. Never both, never per row on 5c. SIGNED on 5/5b (the sign is the direction); UNSIGNED on 6, where the direction is a word ("0.8% below spot"). One formatter per LAYER: `_pct_html` / `_pct_mag_html` on the trading and check-in surfaces (HTML-escaped, their floor carries a `<`), `long_form._dist_pct` on the brief (no `<` at all — a raw comparator in prose opens a fake tag and blinds the lint scans) |
| Chart timeframe | 3, 3(footer) | 15m intraday / 4h swing; the TRIGGER rule stays 4h |
| Volume profile | 3 (brief variant) | POC + VAH + VAL, the standard rendering, one colour, one indicator — never a nameless band |
| What the picture leaves out | 3 (agent variant, footer), 5c (`+N more, further out`) | the book draws ONE PICTURE PER CARD, over the same queue the text lists (everything carried, then the five nearest orders ACROSS assets) — so the pictures and the rows can never disagree about what is carried. The packed layout's three-box cap and its `+N further out, not drawn` footer survive as a backstop for any caller that still passes several |
| A waiting order's entry level (chart) | 3 (agent variant) | the EDGE the two dashed boxes SHARE, named by the pill sitting on it — there is NO entry line for a waiting order since 2026-08-08. An open position keeps its full-width line, fading into the history it is read against |
| Next macro event | 1 (appendix `Next` line), 6 (check-in — ONLY when it lands before tonight's 00:00 UTC close, K-10 reversal 2026-08-08) | renderer-picked `macro.next_event`/`next_event_ts`, never prose choosing from the events string — the machine cannot name tomorrow's payrolls over today's claims |
| What a close triggers | 6 (every branch), 1 (Decision Box branches) | the ACTION, not a plan-state metaphor: `triggers the long/short` (K-23 reversal 2026-08-08), suffixed `(observation only)` recomputed as `effective_grade` does — net R:R < 2 — so the check-in never announces a setup the brief renders as no-entry |
| No-trade zone | 1 (decision box), 3 (header text only) | the two entry lines ARE its edges; it is not a TradingView object and no longer shaded |
| Spot | 1, 3 (header + the library's last-value axis tag), 5c → 7 (one row under EXPOSURE) | the chart draws NO spot line of its own: the standard last-value marker is the library's, and a hand-drawn one cost a dotted line among dotted lines and a label in the pile |
| Standing brief's date | 6 (tail) | the check-in names the plan it speaks for; the brief IS its own source and never cites itself |
| Conflict between two cards | 5 (the event, the day the card is emitted) | `⚠ vs LONG`, and the one clause that says what it DOES — nothing is netted, because nothing is executed. Not a daily state marker: re-announcing it every morning was a state fact wearing an event's clothes |

## Rule

A change to any fact above is not shipped until every listed surface has
been checked, and a coherence test asserts the agreement where two
surfaces state the same thing.

## Review artefacts

Surfaces 5, 6 and 7 are persisted for the panel (`{date}-agent.md`,
`{date}-{asset}-checkin.md`, `{date}-dashboard.md`). They are written
through `_as_read`: entities unescaped, **emphasis translated to markdown**
— stripping `<b>` made both reviewers file "aucune phrase en gras" as a
regression against a message that has exactly one bold sentence. A reviewer handed the WIRE format reports the
wire format — the check-in's first review filed `&gt;` as a mobile bug when
Telegram renders it correctly (2026-08-07). What is sent never changes.

The book's chart is persisted as `{date}-{ASSET}.agent.png` and reviewed
with the DASHBOARD, not with the agent product: since the split it is drawn
on the day the dashboard goes out, and left on `agent` its glob would be
empty six days a week — reviewed by nobody, and green.
