# OpenInterests — Daily Telegram Delivery + Rating (operate phase) — Design

**Date:** 2026-07-22
**Status:** Approved. Vincent away 3 weeks, needs the brief SENT to him (not checked) + easy mobile rating. Chosen: **Telegram**, **Mon–Fri**, **before the UK session (~06:30 UTC)**, **text only**. Runner: **GitHub Actions** (invisible cloud engine; Vincent only ever touches Telegram).

---

## 1. Components

### `src/openinterests/notify/telegram.py` (new, stdlib urllib only)
- `send_message(token, chat_id, text, *, poster=_post) -> dict` — POST `https://api.telegram.org/bot{token}/sendMessage`, `{chat_id, text, parse_mode:"HTML", disable_web_page_preview:true}`. **Telegram caps messages at 4096 chars** — if `text` is longer, split on paragraph boundaries into ≤4000-char chunks and send sequentially (return the last response). Poster injectable for tests.
- `get_updates(token, offset=None, *, getter=_get) -> list` — GET `getUpdates?timeout=0&offset={offset}` → the `result` list.
- `_get`/`_post` — stdlib urllib helpers (like adapters/binance.py get_json). Never log the token.

### Telegram text (what gets sent)
The **narrative only** (no data table — Telegram can't render tables): the brief markdown UP TO the `<!-- FULL-DATA-TABLE -->` sentinel, with `<details>`/`<summary>` unwrapped to plain headed sections and markdown lightly converted to Telegram HTML (bold `**x**`→`<b>x</b>`, headings→bold lines). Append a footer:
`—\nReply to rate: <worth 1-5> <trust 1-5> [note]  ·  e.g. "4 5 story too long"`
On the day *after* a brief, also line: `Did yesterday's read hold up? reply: held N` (1-5).

### Metrics log — `data/metrics.jsonl`
Every generation appends one line (extend `_cmd_generate` / the daily script): `{ts, date, asset, run_id, judge_accuracy, judge_recipe, judge_voice, passed, lint_pass, cost_usd, attempts, blocks_present:[...], gaps:N}`. This is the automated quality track.

### Rating ingest — `src/openinterests/notify/ratings_ingest.py` (new)
- `parse_rating(text) -> dict|None` — `"4 5 note..."` → `{worth:4, trust:5, note:"note..."}` (two leading ints 1–5 + optional note). `"held 4"` / `"held up 4"` → `{heldup:4}`. Junk → None.
- `ingest(token, *, since_offset, getter) -> (records:list, new_offset:int)` — pull `get_updates(offset=since_offset+1)`, parse message texts, attach the most-recent brief `run_id` from `data/metrics.jsonl` (or the prior day's for `held`), return rating records + the max update_id seen. Persist `since_offset` in `data/telegram_offset.json` so replies are ingested exactly once. Append records via the existing `rating.append_rating` to `data/ratings.jsonl`.

### Orchestrator — `scripts/daily_brief.py` (new)
1. Read env: `ANTHROPIC_API_KEY`, `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`. Missing any → exit non-zero with a clear message (no secrets printed).
2. **Ingest ratings first** (replies since last run) → append to ratings.jsonl, update offset.
3. **Generate** the brief (reuse the `generate` path: assemble_state → build_prompts_for → generate_read → render_long_form → judge). On lint failure, retry once; if still failing, Telegram a short "⚠️ brief failed the quality gate today ({first violation})" and exit 0 (don't crash the schedule).
4. **Send** the narrative text via Telegram + the rate prompt.
5. **Append** the metrics line + save the brief `.md` under `briefs/`.
6. **Cost trim:** judge with **Sonnet** (`claude-sonnet-5`) in the daily run — a scoring task doesn't need Opus; saves ~$0.10/brief. Generation stays Opus + medium.

### GitHub Actions — `.github/workflows/daily-brief.yml`
```yaml
on:
  schedule: [{cron: "30 6 * * 1-5"}]   # Mon–Fri 06:30 UTC, before the UK session
  workflow_dispatch: {}                 # manual test button
permissions: {contents: write}
jobs:
  brief:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5   # 3.11
      - run: pip install anthropic pydantic
      - run: PYTHONPATH=src python scripts/daily_brief.py
        env:
          ANTHROPIC_API_KEY: ${{ secrets.ANTHROPIC_API_KEY }}
          TELEGRAM_BOT_TOKEN: ${{ secrets.TELEGRAM_BOT_TOKEN }}
          TELEGRAM_CHAT_ID: ${{ secrets.TELEGRAM_CHAT_ID }}
      - run: |   # commit brief + metrics + ratings + offset back
          git config user.name "openinterests-bot"
          git config user.email "bot@users.noreply.github.com"
          git add briefs data/metrics.jsonl data/ratings.jsonl data/telegram_offset.json || true
          git commit -m "brief: $(date -u +%Y-%m-%d)" || echo "nothing to commit"
          git push || true
```
(06:30 UTC = 07:30 London BST, ahead of the 08:00 London open. Vincent can tune the cron later.)

---

## 2. Testing
- `telegram.send_message`: injected poster → correct URL/payload; a >4096-char text splits into multiple sends. `get_updates`: injected getter → the result list.
- `ratings_ingest.parse_rating`: "4 5 note" → worth/trust/note; "held 3" → heldup; "hello" → None; out-of-range guarded.
- `ratings_ingest.ingest`: fake getter with two replies → two records, offset advances, second run with the new offset ingests nothing (dedup).
- metrics: a generation appends a well-formed jsonl line.
- `daily_brief`: happy path with a fake Anthropic client + fake telegram poster/getter (no network): generates, "sends" (captured), logs metrics, ingests a canned reply. Missing-env → non-zero. lint-fail path → sends the warning, exits 0.
- Full suite green. No fixture drift. Secrets never printed/logged (assert the token isn't in any captured output).

## 3. Vincent's setup (≤10 min, before leaving)
1. Telegram → **@BotFather** → `/newbot` → copy the **bot token**.
2. Send your bot any message ("hi").
3. Get your chat id: `curl -s "https://api.telegram.org/bot<TOKEN>/getUpdates" | grep -o '"chat":{"id":[0-9-]*'` → the number.
4. Repo → Settings → Secrets → Actions → add `ANTHROPIC_API_KEY`, `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`.
5. Actions tab → run **daily-brief** once via "Run workflow" to test → you should get the brief in Telegram.

---

## 4. Decisions

| Decision | Choice | Rationale |
|---|---|---|
| Channel | **Telegram** | Push + reply-to-rate, no spam/SMTP, trivial from Actions |
| Cadence | **Mon–Fri 06:30 UTC** | Before the UK session; no weekends |
| Content | **Narrative text only (no data table)** | Vincent: text only; Telegram can't render tables |
| Runner | **GitHub Actions cron** | Free, no server, runs without Vincent's Mac |
| Rating | **Reply "worth trust note" / "held N"**, ingested each run | Two-tap mobile rating; dedup via stored offset |
| Judge (daily) | **Sonnet** | Scoring signal doesn't need Opus; ~$0.10/brief cheaper |
| Metrics | **data/metrics.jsonl per brief** | The automated quality track |

---

*End of design — daily Telegram delivery + rating.*
