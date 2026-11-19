# Code organisation, step 3: the pages moved to `app/` (2026-11-19)

Beta Mainnet mandate, revision 3, §10.3, step 3: « les pages, en une fois, avec le réépinglage de leurs clés d'écrans
validés dans le même commit : une seule ratification de Vincent ». Plan `57-beta-mainnet-cadrage/BASCULE-TESTNET.md`,
row 10 (O3), in the calm window after O4. The only open PR is #1435 (`beta/margin-bounds-refused`, parked with `stop`).
These are moves only: no behaviour change, no visible change, and no server name (data folder, unit, variable) renamed.

**Estimate, given before the first commit:** one piece of about an hour and a half. It is one PR because the re-pinned
keys need a single ratification. The local suite, the browser journeys and one Codex pass come on top.

## What moved: every module that holds a key of the surfaces' registry, and the web service

Each of these files holds at least one key of `tests/fixtures/ux/SURFACES.json` (`file::function`). The keys name the
file, so the files move together and the keys are re-pinned in the same commit.

| Old path (under `src/openinterests/`) | New path | What it is |
|---|---|---|
| `research/momentum_breakout/asset_page.py` | `app/asset_page.py` | An asset's page |
| `research/momentum_breakout/market.py` | `app/market_page.py` | The market view. Renamed because `app/market.py` beside the `market/` package would be read as the market data. The code keeps `market` as its local name |
| `research/momentum_breakout/pages.py` | `app/pages.py` | The minute's render of the site |
| `research/momentum_breakout/portfolio_page.py` | `app/portfolio_page.py` | Portfolio, Journal |
| `research/momentum_breakout/profile_page.py` | `app/profile_page.py` | Risk, Settings |
| `research/momentum_breakout/trades.py` | `app/trades.py` | Positions, journal, trade and order pages |
| `research/momentum_breakout/ui.py` | `app/ui.py` | The pages' shared shell, styles and scripts |
| `research/momentum_breakout/web.py` | `app/web.py` | The plan and pair pages |
| `research/momentum_breakout/web_decide.py` | `app/web_decide.py` | The web service: the desk, its routes, its messages |
| `research/paper/dashboard.py` | `app/dashboard.py` | The dashboard's pages |
| `research/strategies/builder_page.py`, `edit_page.py`, `notifications_page.py`, `playbook.py`, `preview_page.py` | `app/…` (same names) | The strategies' pages |
| `research/strategies/pages.py` | `app/strategy_pages.py` | The strategies' catalogue. Renamed because `app/pages.py` is the site's. The code keeps `pages` as its local name |
| `research/paper/pilot.py` | `simulation/pilot.py` | The paper pilot (one message key, `_send`), with its simulator (ORG-STEP-2 deferred it here for this ratification) |

`app/__init__.py` is new: one docstring, no code.

### What stays, and why

| Module | Why it does not move now |
|---|---|
| `research/momentum_breakout/columns.py`, `metrics.py`, `readings.py`, `markets_filters.py`, `history_figures.py`, `trade_view.py`, `idea_card.py`, `idea_list.py`, `chart.py`, `wallet.py`, `policy.py`; `research/strategies/ideas_page.py`, `library.py`, `builder_simple.py`, `picker.py` | They write what a page shows but hold no key of the registry, so they can move later without any ratification. Several are mutated or on the order path (`chart.py`, `trade_view.py`, `idea_list.py`); `chart.py` and `wallet.py` read their `vendor/` files beside them |
| `research/momentum_breakout/notify.py`, `research/machine/l4/*`, `research/recommendations_telegram.py`, `scripts/machine/*` (their message keys) | Telegram and the approval chain: `notify/` and the execution (step 5) |

## The keys re-pinned: `tests/fixtures/ux/SURFACES.json`, paths only

This is the only fixture changed. 40 keys were renamed and nothing else changed: no reference, state, manifest or
golden. Each key keeps its function and its references; only its file's path changes.

- 34 page keys under `pages`: `asset_page.py` (1), `market.py` → `market_page.py` (2), `pages.py` (8),
  `profile_page.py` (3), `trades.py` (3), `ui.py` (2), `web.py` (2), `dashboard.py` (6), the strategies' pages (7,
  `pages.py` → `strategy_pages.py` among them).
- 6 message keys under `messages`: `web_decide.py` (5), `pilot.py` (1).

## Old import paths: none kept

No unit, data folder or stored file names a moved module, so there is no re-export shim. Every caller is updated in
the same commit by `scripts/rename_imports_step3.py`, step 4's script with this step's moves. That script now reads a
moved file's relative import against the folder the file left, unless the import only names what is in its new folder.
This matters because two folders now hold a `pages`. A branch open when this lands runs, after merging `main`, with
Python 3.12:

```
python3.12 scripts/rename_imports_step3.py            # rewrites the code and SURFACES.json's keys, says which files
python3.12 scripts/rename_imports_step3.py --check
```

`web_decide.py`'s logger is now named `openinterests.app.web_decide` (`logging.getLogger(__name__)`). No unit, alert
or script filters on a logger's name.

## Proofs

- `tests/service_modules.json` rewritten: in each unit, each moved module is found under its new name, none is left,
  and only `app/__init__.py` joins.
- The order path's fingerprint: `campaign.ORDER_PATH` and `campaign.RENDERERS` name the new paths, and the order path
  fingerprint tests are green.
- `scripts/mutate_execution.py --check` is green. Mutations given as full paths were rewritten by the script; the five
  written `f"{MB}/…"` now use `APP`.
- Guards that read a folder now also read the moved files:
  - the strategies' imports and messages (`test_strategies_guard`);
  - the paper isolation (`test_paper_isolation`, `app/dashboard.py`);
  - the threads' context (`test_account_threads`, all of `app/`);
  - the engine's detection-free imports (`test_momentum_deploy_units`);
  - the former links (`test_portfolio_pages`, `test_strategies_library_followed`);
  - the words a page no longer says (`test_watchlist_profile`).
- `tests/test_rename_imports_step3.py`: the moved modules, the relative imports read against the folder left, the
  registry's keys naming files that exist, and `main` holding nothing left to rewrite.
- The fast suite, the pinned screens compared to the pixel, the browser journeys.
