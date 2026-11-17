# A2 · L2 — every reader and writer of the account's files

*Plan A2 « the account as data », lot L2 (beta Mainnet mandate rev. 3, §4.1). Written before the code moved, kept
with it; line numbers are this branch's. `R/` = `src/openinterests/research/`, `MB/` = `R/momentum_breakout/`,
`S/` = `scripts/machine/`.*

## 1. The rule

One function names an account's folder: `account_files.account_root(root, address, net)` →
`<root>/<network>/accounts/<address lower-cased>/`; `account_files.mine(root)` is the folder of the account named
now. The account is named by a context variable (lot L1): each request, render or process sets it; unset, a personal
file is unreachable (`NoAccount`, an `OSError`: a reader reads « unknown », never empty settings; a writer fails).
Every helper below resolves its path through `mine(root)`, so each caller keeps passing the bare root.

## 2. The files, their helper, their readers and writers

| File (bare → account folder) | Helper that resolves it | Writers | Readers |
|---|---|---|---|
| `profile.json`, `profile.json.lock` | `MB/profile.py:35` `profile_path`, `:52` `locked` | `MB/web_decide.py:2898,2909,2920` (capital, risk, drawdown); `MB/columns.py:668-699,768-776` (columns, scope, views); `R/recaps.py:68-71` (notifications) | **order path**: `MB/trader.py:2341` `profile.attach`, `:2363` `profile.allocated`, `:1267` sealed size via `_plan_of`; `R/machine/l4/service.py:380`; `R/recommendations_telegram.py:633,701`; `MB/notify.py:367`; `R/strategies/engine.py:145`. **pages**: `MB/web_decide.py:802,808,973,977,1194,1883,1973,3112`; `MB/pages.py:959,1153,1171,1528`; `MB/profile_page.py:121,363-366,389-391`; `R/paper/dashboard.py:810`; `R/strategies/library.py:199`, `editor.py:654`, `notifications_page.py:106`; `S/paper.py:166`; `S/strategy_editor.py:144`. **settings**: `MB/columns.py:623` `load` (← `S/markets_facts.py:56`, `S/markets_migrate.py:24`, desk, render); `R/recaps.py:56` `read` (← `R/recommendations_telegram.py:1045`, `R/ideas.py:538`) |
| `profile-account.json` | none left (no writer since the account read moved to Portfolio) | — | — ; moved if present, a cache in `S/state_backup.py` |
| `recommendations/manual/` (records) and `recommendations/manual/drafts/` | `R/recommendations.py:182` `manual_dir`, used by `R/manual.py:38` `folder` and `R/recommendations.py:190` `path_of` | `R/manual.py` `create`, `save_draft`, `_set_revision`, `drop_draft` ← `MB/web_decide.py:1481-1625` (prepare, approve, drafts) | **order path**: `MB/trader.py:2313` `admissible` (was built by hand), `:1241,2351` `path_of`; `R/machine/l4/service.py:611-614`. **pages**: `MB/web_decide.py:852-886,1009-1011,1099`; `MB/pages.py:772,879`; `R/ideas.py:73-79` `taken`; `R/strategies/playbook.py:132`, `library.py:48`, `manual_assist.py:98`; `MB/prepared.py:73` |
| `recommendations/<id>.events.jsonl` (every record's events) | `R/recommendations.py:69` `events_path` (note, events_of, revoked, revoke, filled, entry_price) | `MB/trader.py:1448,2234,2264`; `R/recommendations_telegram.py:1059,1096,1355`; `MB/web_decide.py:2063,2087`; `MB/idea_dead.py:72`; `revoke` ← `MB/web_decide.py` cancel | `MB/trader.py:635,653,847,1222,1316,2317,2354`; `R/manual.py:57`; `MB/prepared.py:49`; `MB/quotes.py:223`; `MB/idea_dead.py:49`; `MB/chart.py:1110`; `MB/pages.py:264,773,785,834,883`; `MB/web_decide.py:456,465,857,1548,1711-1715,1884,2000,2019,2057,2123,2207,2358,2407`; `R/recommendations_telegram.py:641,714,1058,1095,1402`; `S/campaign_review.py:433,532` |
| `strategies/following.json` | `R/strategies/store.py:307` `_following_path`; `MB/idea_list.py:28` `followed` | `R/strategies/store.py` `follow`/`unfollow` ← `R/strategies/editor.py:457,464` | `R/strategies/editor.py:239`; `R/recommendations_telegram.py:367,372,379`; `R/ideas.py:542`; `MB/web_decide.py:1243,1693,1701`; `R/strategies/library.py:170`, `playbook.py:105`, `ideas_page.py:103` |
| `<net>/web-portfolio.json`, `web-ledger.json`, `web-account-fills.json`, `web-spot.json` → account folder; `<net>/web-funding.json` → `portfolio/web-funding.json` | `MB/account_history.py:35` `folder` | `MB/portfolio_page.py:169-170` (`scope`, every render and the Risk page) | `MB/profile_page.py:359`; `MB/asset_page.py:1130` `kept_fills` |
| `web-fills.json` | `MB/trades.py:49` `fills` | `fills` itself | `MB/market.py:1099`; `MB/trades.py:946`; `MB/web_decide.py:2280` |
| `web-funding.json` (the Journal's) | `MB/trades.py:953` passes `mine(root)` to `funding(folder, …)` | `funding` itself | `MB/trades.py:953` |
| `web-margin.json` (found while listing; not in the plan's list) | `MB/trades.py:199` | the book's read | `MB/profile_page.py:379` |
| `markets-states.json` | `account_files.MARKET_STATES` under `mine(root)` | `MB/pages.py:1083` `_write_states` (render; and `S/recommendations_notify.py` `_pages_now` → `write_now`) | `MB/web_decide.py:1205,1261,1437,1697`; `R/strategies/ideas_page.py:45` |

**Stay where they are, and why.** The trader's `state.json`, journal, trades, GO (`trader.paths`); `journal-nets.json`
(derived from the trader's journal, beside it); the common files (`positioning.json`, `web-funding-rates.json`,
`reads/`, `trade-ideas/`, `capital.json`, the strategies, their recommendations' records and `waiting/` — written by
the paused engine, personal with the strategies in A6 —, `recaps` slots, `notify-state.json`); **`web-sessions.json`**:
the session store is read *before* any account is known — it is how a session finds its account —, so it cannot live
under one; it is a secret, has no caller since 2026-10-04, and is A5's.

## 3. The processes, and how each names its account

| Process (unit) | Where it names it | Which account |
|---|---|---|
| Trader (`momentum-trader`) | `S/momentum_trader.py` `main`: refuses a bare layout holding data, then `account(HL_ACCOUNT_ADDRESS)` around every cycle | its key's account — the configured Testnet account |
| Approval service: Telegram presses (`approval`) | `R/machine/l4/service.py` `executer`: refuses a bare layout holding data at start; each `tour()` under `account(configured(root))` | the trader's (`configured`: its state's `account`) |
| Approval service: decisions desk (HTTP) | `MB/web_decide.py` `API.handle_one_request`: each request under `account(desk._account())`; background jobs carry it (L1, `Desk._background`) | the trader's until a session names it (`account_of(request)`, L3) |
| Minute render (`paper`) | `S/paper.py` `main`: `acting(momentum root)`; `MB/pages.py:949` `_with_trader_account` names it again for `render_live`, `S/paper.py:166` for Strategies | the trader's |
| Recommendations notifier, idea recaps (`recommendations-notify`) | `S/recommendations_notify.py` `main`: `acting(root, operator(root))` | the operator's (`account_files.operator`: `<root>/operator.json`; without it the trader's in « single » mode, none in « session » mode). None: nothing read nor sent, one line a run (load bench L1, 2026-11-17); a file naming no address: refused |
| Strategies engine and scans (`strategies-engine`, `strategies-scan`) | `S/strategies_engine.py` `main`: `acting(root)` | the trader's |
| Strategy editor (`strategy-editor`) | `S/strategy_editor.py` `main` refuses a bare layout holding data; `R/strategies/editor.py` `API.handle_one_request` names `configured(root)` per request | the trader's until L3 |
| Markets facts (`markets-facts`) | `S/markets_facts.py` `main`: `acting(root)` | the trader's (its columns choose the sources until A3) |
| Card pictures (`momentum-charts`) | `S/momentum_charts.py` `main`: `acting(root)` | the trader's |
| Telegram responder | inside the approval service's `tour()` | the trader's |
| Momentum's former notifier (`MB/notify.py`) | no unit runs it since timeframe mandate §5, lot 6 | its caller's |
| Follow, capture, watch, spot trades, admin, alerts | import the module, read no personal file | — |
| Manual commands: `S/campaign_review.py render`, `S/markets_migrate.py` | `acting(root)` | the snapshot's or the trader's |

**About 180 call lines (§2) reach a personal file through 11 path helpers, from 12 processes**; every helper goes
through `mine(root)`, and `tests/test_account_files.py` fails on any line that names a personal file, or joins one,
at the bare root.

**What runs before the account is named, per process (Codex review of `4a85a7ef`)** — nothing that touches a
personal file:
- approval service: its signal handlers (a flag); the start-up recovery, which rewrites the open cards, now runs under
  the configured account (`Service.demarrer`), before the first Telegram turn — it ran unnamed before, and an open
  card was rewritten without its plan and risk; the desk's server thread names each request;
- trader: the account is named before `build`, so construction, start, cycles and close all run under it;
- minute render: `paper.render_live` names it for every verb that renders (`run`, `site`), as `main` does for `run`;
- notifier, engine, markets facts, charts, `campaign_review`, `markets_migrate`: only their environment checks run
  before `acting(root)`;
- strategy editor: `main` builds closures only, each request names its account; follow, capture, watch, spot, admin:
  no personal file. No process registers an `atexit` hook.

An unnamed read is never silent: `account_files._unnamed` logs it at ERROR with its stack, and a site that takes any
error for « nothing » re-raises it (`NoAccount.unnamed_account`; `l4/reponse.py` `_fenetre_de`).

## 4. The move

`S/migrate_account_files.py forward|reverse`, run with the writers stopped (Testnet deployment, standing
authorization): renames each bare file into the account's folder after a sha256-checked backup outside the root;
`reverse` renames the account's files back as they are now. Both refuse while both layouts hold data. Every process
above refuses to start while the bare layout holds any data (`account_files.refuse_bare_layout`): both layouts — the
plan's case — and also the move forgotten, which would otherwise run on an empty Profile, write the account's first
files and leave the move facing both layouts.

**An interrupted move** (Codex review of `1651738e`): the planned moves are written to a manifest outside the root,
beside the backups (`account_files.pending`: `<root>/../account-migration/<root name>.pending.json`), before the first
rename, and removed after the last. While it exists no process starts. The next `forward` finishes exactly those
moves; the next `reverse` undoes them, whichever way the cut move was going; data in either layout that the manifest
does not name (an old writer run after the cut) is refused. The manifest holds the verified inventory — every
planned file, its relative path, size and sha256 —, and a resume or a rollback first checks all of it on both sides:
each file in exactly one place with its recorded hash, nothing changed, added or missing; else it refuses, naming the
difference. Durability: each backup file and its folders are flushed (`fsync`), then the manifest (temporary file
flushed, renamed, its folder flushed) before the first live rename; both folders of each rename are flushed before the
next; every folder a move makes (the account's, the backup's, `account-migration/`) is flushed in its parent, up to
the first that existed, before a live entry moves into it; the manifest's folder is flushed after its removal. **A
completed move keeps its record** beside the backups, read-only and never rewritten:
`account-migration/<stamp>.forward.done.json` or `<stamp>.reverse.done.json` — the backup's place, the account, the
network, every file's size and sha256, the moves —, flushed before the pending manifest is removed.

## 5. The threads, pools and queues that run a job later

A thread, a pool's worker or a queue's consumer starts with no account; each mechanism below carries the context the
job was submitted in (`account_files.carried`, or `contextvars.copy_context()` at submission), or names the account
per request. `tests/test_account_threads.py` runs a job under one account on each, and fails on any new
`Thread(target=…)`, `.submit(`, `pool.map(` or worker queue that does not carry it.

| Mechanism | Where | Carries |
|---|---|---|
| The card drawer's queue and thread (a card opened before its chart) | `MB/chart.py` `CardDrawer.defer` ← `R/machine/l4/service.py:269` `_differer` | `carried(self._card)` at `defer` — **the defect the review found**: the deferred card read no account's events and never left |
| The desk's background jobs | `MB/web_decide.py:1113` `Desk._background` | `copy_context()` (lot L1) |
| The desk's warm pool | `MB/web_decide.py:1128` `Desk.warm` | `copy_context()` per job |
| The desk's page reads | `MB/web_decide.py:1174` `Desk._prime` | `copy_context()` per read |
| The book's reads | `MB/trades.py:220` `book` | `copy_context()` per read |
| The assisted prices' candle reads (editor) | `R/strategies/manual_assist.py:45` | `carried(…)` in `pool.map` (market data only, carried for the family) |
| The desk's HTTP server threads | `MB/web_decide.py` `API.handle_one_request` | names `desk._account()` per request |
| The editor's HTTP server threads | `R/strategies/editor.py` `API.handle_one_request` | names `configured(root)` per request |
| The Telegram responder, the notifiers, the engine, the render | their process's main thread | named at their entry (§3) |
