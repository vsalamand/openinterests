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
| 5 | Agent book (positions, record) | `daily_brief._live_card_lines`, `_cards_note` | agent |
| 6 | Check-in | `daily_brief._swing_checkin` | check-in |
| 7 | Weekly dashboard | `weekly_report.py` | ops |
| 8 | Full-data appendix table | `renderers/audit.py` | brief |

## Facts and their surfaces

| Fact | Appears on | Rule |
|---|---|---|
| Trigger price | 1, 2, 3, 4, 5, 6 | one display rounding per asset scale (`_disp` / `_fmt_px`) |
| Target / stop | 1, 3, 4, 5 | brief says "target/stop"; the chart may abbreviate TP/SL |
| R:R | 1, 4 | always NET of friction, never the raw ratio |
| Observation-only verdict | 1, 3(caption), 4 | one flag, once — never restated in prose |
| A/B/C setup grade | 3 (agent variant only), cards | trading layer: NOT on the brief or its chart |
| Candle rule | 1 (decision box), 3 (chart footer) | exactly twice: the box decides, the chart travels alone |
| Cards track record | 5 only | brief keeps its OWN scorecard (`Previous call`) |
| Live positions | 5, 3 (agent variant) | never on the brief |
| Chart timeframe | 3, 3(footer) | 15m intraday / 4h swing; the TRIGGER rule stays 4h |

## Rule

A change to any fact above is not shipped until every listed surface has
been checked, and a coherence test asserts the agreement where two
surfaces state the same thing.
