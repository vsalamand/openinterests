# Code organisation, step 2 — market and simulation moved (2026-11-17)

Beta Mainnet mandate, revision 3, §10.3, step 2: « un déplacement mécanique des modules ni mutés ni porteurs d'un
écran validé — marché, lectures, bougies, simulation —, sans changement de comportement ». Step 1 (the order path's
fingerprint refuses a listed file absent; `tests/service_modules.json` pins, per unit, the modules it reaches) came
first; this step moves files and rewrites their imports, nothing else.

## The rule each move passed

A module moves when all of these hold, checked on the code of `main` at `4fb57783`:

1. **Not mutated**: no entry of `scripts/mutate_execution.py` (`MUTATIONS`, `ORDER_PATH_MUTATIONS`) names it. The
   campaign carries the whole of `src/openinterests`, so a moved file stays carried.
2. **No screen**: not a page renderer (`campaign.RENDERERS`), no key in the visible surfaces' registry
   (`tests/fixtures/ux/SURFACES.json`), and no HTML or Telegram text produced in it (no `shell`, `escape`,
   `send_message` or `sender`). No validated screen's key or golden names it; none changes.
3. **Neither sizes nor sends an order**: not an entry of `campaign.ORDER_PATH`; not one of the modules that decide an
   order (`campaign.MODULES`).
4. **Its role is in `market/` or `simulation/`** of the target tree (§10.3).
5. **No server name changes**: no unit of `deploy/` names a module (every `ExecStart` runs a script of
   `scripts/machine/`, whose paths are unchanged), no data folder, unit or variable is renamed, and no stored file
   names a module (no pickle, no `-m openinterests…`, no module name written to a journal).

## The moves

| Old path (under `src/openinterests/`) | New path | What it is |
|---|---|---|
| `research/momentum_breakout/capture.py` | `market/capture.py` | Hyperliquid's asset contexts captured every 5 minutes, and their reads |
| `research/momentum_breakout/ws.py` | `market/ws.py` | Hyperliquid's websocket feed, standard library only |
| `research/momentum_breakout/volume.py` | `market/volume.py` | Quote-volume bounds from the candles, pure |
| `research/paper/market.py` | `market/hl_info.py` | The public Hyperliquid `info` reads (candles, funding, mid, fees), no key. Renamed: `market/market.py` would say the word twice, and `hyperliquid` is a name the paper isolation guard refuses in an import (the SDK) |
| `research/strategies/daily_cache.py` | `market/daily_cache.py` | The closed Daily candles kept for the day — the engine's read budget |
| `research/strategies/markets_facts.py` | `market/markets_facts.py` | Markets' hourly facts pass |
| `research/strategies/markets_sources.py` | `market/markets_sources.py` | Markets' other sources (Binance futures, Coinbase) |
| `research/strategies/binance.py`, `binance_usdm.json` | `market/binance.py`, `market/binance_usdm.json` | Binance USDⓈ-M klines for the CVD, and the versioned list beside it |
| `research/spot/` (9 modules, 3 lists) | `market/spot/` | The spot volumes: Binance and Coinbase reads, the store, the lists |
| `research/paper/derive.py` | `simulation/derive.py` | The paper pilot's fold of its recorded inputs into one snapshot, pure |
| `research/paper/engine.py` | `simulation/engine.py` | The paper simulator, pure |
| `research/paper/strategy_ema.py` | `simulation/strategy_ema.py` | The EMA driver, pure |
| `research/paper/fixtures.py` | `simulation/fixtures.py` | The paper pilot's synthetic test scenarios |

`market/__init__.py` and `simulation/__init__.py` are new: a docstring each, no code.

## What stays, and why

| Module | Why it does not move now |
|---|---|
| `research/momentum_breakout/candles.py`, `chart.py`, `network.py`, `quotes.py`, `moves.py`, `market.py` | Mutated: they move with the order path (step 4) or the execution (step 5) |
| `research/momentum_breakout/columns.py`, `metrics.py`, `readings.py`, `markets_filters.py`, `history_figures.py` | They write what a validated screen shows (columns, info sheets, formatted values): step 3, with the pages |
| `research/momentum_breakout/indicators.py`, `scan.py`, `pivot4h.py`, `levels.py`, `facts.py`, `fees.py`, `sessions.py` | Decide or describe a plan (`campaign.MODULES` names `indicators.py`): `ideas/` or `orders/`, step 4 |
| `research/paper/pilot.py` | A message surface of the registry (`pilot.py::_send`, a debt): its key in `tests/fixtures/ux/SURFACES.json` moves with the pages, under the same ratification (step 3) |
| `research/paper/dashboard.py`, `telegram_text.py` | A page renderer; the text helpers of validated Telegram messages: step 3 |
| `research/paper/model.py` | The display vocabulary of validated messages, imported by the trader and the approval chain: step 4 |
| `research/exp1/engine.py` | `CLAUDE.md` §2 and §3 name it, and `CLAUDE.md` is outside an autonomous merge: it moves when Vincent's next change to `CLAUDE.md` can carry the new path |
| `data/adapters/`, `data/http.py` | `docs/BRIQUES.md` registers the connectors under `data/adapters/` with their siblings kept at the tag `legacy-v4-2026-09-21`; restoring one "in one command" puts it there. Moving the restored ones alone would split the family: a decision of its own |

## No compatibility shim

No unit, script path, data folder or stored file names a moved module, so no old import path is kept. A branch open
when this lands runs, after merging `main`:

```
python3 scripts/rename_imports_step2.py            # rewrites the imports and the mentions, says which files
python3 scripts/rename_imports_step2.py --check    # writes nothing; exit 1 if a file would change
```

## Guards that read a folder

Five tests scanned a module's former folder by `glob`; each now also reads the files moved out of it, so no guard
covers less than before: the paper package's isolation (`tests/test_paper_isolation.py`: `simulation/*.py` and
`market/hl_info.py`), the order path and the strategies' imports (`tests/test_strategies_guard.py`), the engine's
detection-free imports (`tests/test_momentum_deploy_units.py`), and the two former-address link checks
(`tests/test_portfolio_pages.py`, `tests/test_strategies_library_followed.py`). The specialists' sandbox copies
`simulation/__init__.py` with `simulation/engine.py` (`specialists/drafts.py`).

## Proofs

- `tests/service_modules.json` rewritten by `OI_SERVICE_MODULES=write`: for each of the 17 units, every module of
  the old pin is found under its new name, none left, and the only modules joining are the two new packages'
  `__init__.py`.
- The order path's fingerprint tests (`tests/test_order_path_listed_files.py`, `tests/test_go_digest_order_path.py`):
  green; no listed file moved.
- `scripts/mutate_execution.py --check`: green, no anchor changed (the campaign carries all of `src/openinterests`).
- `tests/test_rename_imports_step2.py`: the script's forms (split, alias, renamed module, relative from a moved file
  and from one that stayed, code in a string, a path) and `main` holding nothing left to rewrite.
- The fast suite and the browser journeys. `git grep` of every old dotted name and path: none left in the code; the
  script, its test and this page name them on purpose; dated mandates under `docs/machine/` keep the names of their day.
