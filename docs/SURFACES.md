# Surface registry — where each displayed fact appears

Created 2026-08-07 after a defect review: the dominant error class was
never a logic bug, it was **the same fact changed on one surface and left
stale on its twin**. The system now has four products and six render
surfaces; no one holds them all in their head. Change a fact, sweep this
list.

## The surfaces

| # | Surface | Code | Product |
|---|---|---|---|
| 1 | Brief `.md` (ten-second base + appendix) | `renderers/long_form.py` | brief |
| 2 | Telegram body (converted, chunked) | `notify/format.py`, `notify/telegram.py` | brief |
| 3 | Plan chart PNG (brief + agent variants) | `renderers/plan_chart.py` | brief, agent |
| 4 | Chart caption | `plan_chart.plan_caption` | brief |
| 5 | Agent book (one message, both assets) | `daily_brief._agent_book` | agent |
| 5b | Agent book, no-agent-bot fallback | `daily_brief._live_card_lines`, `_cards_note` | brief |
| 6 | Check-in | `daily_brief._swing_checkin` | check-in |
| 7 | Weekly dashboard | `weekly_report.py` | ops |
| 8 | Full-data appendix table | `renderers/audit.py` | brief |

## Facts and their surfaces

| Fact | Appears on | Rule |
|---|---|---|
| Trigger price | 1, 2, 3, 4, 5, 6 | one display rounding per asset scale (`_disp` / `_fmt_px`) |
| Target / stop | 1, 3, 4, 5 | brief says "target/stop"; on the chart they are the EDGES of the position boxes (TradingView long/short tool), never separate labelled lines |
| R:R | 1, 3 (its own row against the position's TARGET), 4 | always NET of friction, never the raw ratio — one trade, one ratio, in one place, on every surface. On the chart it never moves with the box geometry: a ratio prices the distance to the target |
| R:R per card | 5 | GEOMETRIC ratio of the emitted card, flagged `⚠` under 2 — a card is not a plan branch, its friction is priced at resolution |
| Live price + unrealised R | 5 only | only for an asset the run priced; never a position we cannot price |
| Resolutions of the last 24h | 5 (a named TODAY block, AFTER the positions, max 2 lines) | the reader does not diff two messages; untitled they read as noise, and above the positions they put history before what is carried |
| Observation-only verdict | 1, 3(caption), 4 | one flag, once — never restated in prose |
| A/B/C setup grade | 3 (agent variant only), cards | trading layer: NOT on the brief or its chart |
| Candle rule | 1 (decision box), 3 (chart footer) | exactly twice: the box decides, the chart travels alone |
| Cards track record | 5 (footer), 5b | brief keeps its OWN scorecard (`Previous call`) |
| Live positions | 5, 3 (agent variant) | never on the brief |
| Exposure in R | 5 (top) | one card = one unit of risk; no euros exist during calibration and none are invented |
| Action / posture | 1 (decision box), 6 (the whole message) | the check-in IS the posture line: an alert, not a small brief (Vincent 2026-08-07). What each side of the range means belongs to the brief. It never says the day is empty when a trigger sits inside half a daily range — that branch fires *because* there is something to do: name it, then the posture until then |
| Chart timeframe | 3, 3(footer) | 15m intraday / 4h swing; the TRIGGER rule stays 4h |
| Volume profile | 3 (brief variant) | POC + VAH + VAL, the standard rendering, one colour, one indicator — never a nameless band |
| No-trade zone | 1 (decision box), 3 (header text only) | the two entry lines ARE its edges; it is not a TradingView object and no longer shaded |
| Spot | 1, 3 (header + the library's last-value axis tag), 5 (one row under EXPOSURE) | the chart draws NO spot line of its own: the standard last-value marker is the library's, and a hand-drawn one cost a dotted line among dotted lines and a label in the pile |
| Standing brief's date | 6 (tail) | the check-in names the plan it speaks for; the brief IS its own source and never cites itself |

## Rule

A change to any fact above is not shipped until every listed surface has
been checked, and a coherence test asserts the agreement where two
surfaces state the same thing.

## Review artefacts

Surfaces 5 and 6 are persisted for the panel (`{date}-agent.md`,
`{date}-{asset}-checkin.md`). They are written through `_as_read`: entities
unescaped, tags stripped. A reviewer handed the WIRE format reports the
wire format — the check-in's first review filed `&gt;` as a mobile bug when
Telegram renders it correctly (2026-08-07). What is sent never changes.
