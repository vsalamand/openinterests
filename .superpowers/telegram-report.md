# Telegram Operate Pipeline — Build Report

Branch: `telegram-operate` (off `main`). TDD, stdlib-only runtime (urllib); the
daily script reuses the existing generate path.

## Modules built

| File | Purpose |
|---|---|
| `src/openinterests/notify/__init__.py` | package marker (empty) |
| `src/openinterests/notify/telegram.py` | `send_message` (POST sendMessage, HTML, paragraph-chunked ≤4000), `get_updates` (GET getUpdates?timeout=0[&offset]), stdlib `_post`/`_get`, `get_updates_getter` alias. `TelegramError` never carries the URL/token. |
| `src/openinterests/notify/format.py` | `brief_to_telegram(md)` — keeps narrative before `FULL_DATA_SENTINEL`, unwraps `<details>`/`<summary>` (summary → bold heading), escapes raw `<`/`>`/`&` FIRST then applies `**bold**`→`<b>` and `#`-headings→bold. |
| `src/openinterests/notify/ratings_ingest.py` | `parse_rating` (`held N`→`{heldup}`, `A B [note]`→`{worth,trust,note}`, 1–5 guarded, junk→None) and pure `ingest(...)` → `(records, new_offset)`; `heldup` attaches `prev_run_id`, worth/trust attach `latest_run_id`; offset = max update_id. |
| `src/openinterests/metrics.py` | `append_metrics(record, path)` jsonl appender + `load_metrics`, `last_run_ids` (latest/prev run_id from the log). |
| `scripts/daily_brief.py` | Orchestrator. Logic in `run(...)` with injectable seams; thin `main()` wires real deps. |
| `.github/workflows/daily-brief.yml` | Cron + manual dispatch runner. |

## Injectable seams (`run(...)`)

`run(*, getter, poster, client, telegram_send, telegram_get, now_ts, env, sleeper,
metrics_path, offset_path, ratings_path, briefs_dir)`.

- `client` — Anthropic client (wrapped in `CostTracker`); tests pass a fake seq client.
- `telegram_send(token, chat_id, text)` / `telegram_get(token, offset=None)` — real ones are `telegram.send_message` / `telegram.get_updates`; tests capture/stub them.
- `getter`/`poster`/`sleeper` — market-data HTTP for `assemble_state`.
- `env` — dict (real: `os.environ`); missing any of the 3 required keys → exit 2.
- `env["OI_STATE_PATH"]` — optional; load a state file instead of live-fetching (the smoke test points at the fixture state so no network, and the golden read passes the gate).
- All output paths overridable so tests write only to `tmp_path`.

`main()` wires `_default_getter/_default_poster`, real telegram fns, `int(time.time())`, `os.environ`, `time.sleep`.

## Flow

1. Ingest replies (best-effort, wrapped) → `append_rating` each → persist offset.
2. Generate (Opus, effort medium) via the existing `assemble_state → build_prompts_for → generate_read`; retry once fresh on gate fail. Still failing → Telegram a "⚠️ … failed the quality gate: {first violation}", log a `passed/lint_pass=False` metrics line, exit 0 (don't crash the schedule).
3. `render_long_form` → `briefs/<date>-BTC.md` (+ `.read.json`/`.state.json` siblings for the $0 rerender loop).
4. Judge with **Sonnet** (`claude-sonnet-5`) for the score; cost across the whole run via `CostTracker` + `cost(usages, model)` per model slice.
5. Send `brief_to_telegram(md)` + rate-prompt footer.
6. `append_metrics(...)`; print a no-secret summary. Telegram send failure is caught → metrics still logged.

## Secrets kept out of logs

- `telegram._post`/`_get` raise `TelegramError(f"telegram POST failed: {type(e).__name__}")` with `from None` — the URL (which embeds the bot token) is never in the message.
- `send_message` does not wrap/annotate poster exceptions with the token.
- The orchestrator's env-check and all `except` branches print only `type(e).__name__` / the missing key **names** (never values). Verified by tests: `test_send_message_never_leaks_token_in_raised_error`, `test_default_post_error_omits_token`, `test_no_secret_token_in_captured_output`, `test_missing_env_returns_2`.
- Running `scripts/daily_brief.py` with no env prints `missing required env: … (no values shown)` and exits 2.

## Action YAML vs spec §1

Matches exactly: `on.schedule cron "30 6 * * 1-5"` + `workflow_dispatch: {}`; `permissions: contents: write`; `actions/checkout@v4`; `actions/setup-python@v5` python 3.11; `pip install anthropic pydantic`; `PYTHONPATH=src python scripts/daily_brief.py` with the three secrets as env; then `git config` + `git add briefs data/metrics.jsonl data/ratings.jsonl data/telegram_offset.json || true` + commit + push.

## .gitignore

Un-ignored (via `!` negations) `data/ratings.jsonl`, `data/metrics.jsonl`, `data/telegram_offset.json` (committed by the Action). `.env` / `.env.*` stay ignored.

## Suite

`PYTHONPATH=src python3 -m pytest tests/ -q` → **356 passed, 3 skipped** (was 325/3; +31 new in `tests/notify/`). No recorded data-fixture drift.

## Notes / concerns

- Telegram rating records use the spec's keys (`worth`/`trust`/`note`/`heldup`), which differ from the interactive CLI's `worth_reading`/`trust`/`held_up`; `rating.rolling_summary` only aggregates the latter, so Telegram-sourced ratings won't feed that rollup as-is (built per the task's explicit schema).
- The spec workflow's `git add briefs` is a no-op while `briefs/` stays gitignored (task 7 scoped the un-ignore to the three data files only); delivery is via Telegram so briefs aren't committed. Flag if committed briefs are wanted.
