# Code organisation, step 5 — `research/` emptied (2026-11-22)

Beta Mainnet mandate, revision 3, §10.3, step 5: « L'exécution bouge en une fois à la porte Mainnet, où la campagne
complète de mutations est rejouée de toute façon. » Vincent, 2026-11-22: the migration ends before the Mainnet
qualification, one integration PR, no change of behaviour; the server's names stay. This step moves the execution and
everything else `research/` still held, so that the qualification's load, mutations and review name the final code.

Moves only. No behaviour changes; no server name (unit, data folder, variable — `momentum-trader`, `OI_MOMENTUM_DIR`)
is renamed. The table is `MOVES` in `scripts/rename_imports_step5.py`; this document says why.

## Where each module went

| Destination | From `research/` | What it is |
|---|---|---|
| `execution/` | `machine/` whole (with `l4/`); `momentum_breakout/` `trader`, `testnet`, `margin`, `network`, `campaign`, `watch`; `intention` → `plan_intention` | The trader, the approval chain, the transport, the GO and the code's identity, the circuit's network. `plan_intention` builds an `l4/intention`: renamed so that the two are not both `intention.py` in one tree |
| `ideas/strategies/` | `strategies/` whole | The strategies as versioned documents, their engine, their Builder's pieces. Kept as one package: `tests/test_strategies_guard.py` draws its boundary by this package's name — flattened into `ideas/`, the guard would have passed in silence |
| `ideas/` | `ideas` → `trade_ideas`; `activations`, `exit_rules`, `observed`, `recommendations`, `recaps`; `momentum_breakout/` `plans`, `scan`, `pivot4h`, `targets`, `indicators`, `facts`, `sessions`, `follow`, `follow_service`, `condition_words`, `idea_dead`; `levels` → `plan_levels` | Momentum's detection, the trade ideas, the activations, the recommendations as read, the observed records, the rule after the fill, the recaps' preference and times. `plan_levels`: the strategies' own `levels.py` keeps its name |
| `orders/` | `momentum_breakout/` `record` (+ `plan.schema.json`), `fees`, `order_funding` → `funding`; `manual` | The plan's fiche, its reference fees, the funding before the order, a manual trade's record — figures, no builder (`tests/test_orders_actions.py`, `FIGURES`) |
| `app/` | `momentum_breakout/` `columns`, `markets_filters`, `history_figures`, `trade_view`, `idea_card`, `idea_list`, `policy`, `wallet` (+ `vendor/wagmi.js`); `typed` | What the pages draw, left by step 3; the typed numbers' rule |
| `market/` | `momentum_breakout/` `candles`, `chart` (+ `vendor/lightweight-charts…js`), `metrics`, `readings` | The candles, the chart, the metrics' registry, the standard readings |
| `notify/` | `momentum_breakout/` `notify` → `momentum`, `telegram` → `momentum_texts`; `recommendations_telegram` → `recommendations` | Telegram |
| `simulation/` | `paper/` `model`, `telegram_text`; `exp1/` whole | The paper model and its messages; experiment #1's fill models |

`recaps` sends nothing (the preference and the times of the recaps): in `notify/`, `tests/test_strategies_guard.py`
would have read the strategies' Notifications page as importing a sender.

## What stays, and why

| Name | Why |
|---|---|
| `execution/execution.py` | Its file name is in the lists the digests hash (`l4/canary_plan.MODULES_L1_L3`, `probe_pilot.MODULES`) and in the mutation harness: renaming it would change those guards, not only move them |
| The units, data folders and variables (`openinterests-momentum-trader.service`, `OI_MOMENTUM_DIR`, …) | The mandate: the names that live on the server stay |
| `docs/machine/*` mandates and the former steps' documents | They say what was true when written; `docs/BRIQUES.md`, `CLAUDE.md`, `README.md` and `docs/README.md` name the code as it is |

## Old import paths: none kept

No unit, script path, data folder or stored file names a moved module (`git grep` of `deploy/`), so no re-export shim:
every caller is updated in the same commit. A branch open when this lands (#1435) runs, after merging `main`, with
Python 3.12:

```
python3.12 scripts/rename_imports_step5.py            # rewrites the imports, the uses and the mentions, says which files
python3.12 scripts/rename_imports_step5.py --check    # writes nothing; exit 1 if a file would change
```

then `scripts/mutate_execution.py --check`: a mutation the branch added on a moved part keeps its old file, and the
check names it.

## What was fixed by hand after the script

- **Relative imports between former siblings of `momentum_breakout/`** (`from . import record`, in `trader.py`,
  `testnet.py` and ten other modules): now in different folders, rewritten to absolute imports of the new places.
- **Paths computed from the file's depth**: `campaign._PACKAGE`, `identity_check.PINS`, `probe._TREE`,
  `simulation/model.py`'s `docs/machine` — one level less.
- **The trader's module list** (`campaign.MODULES`) by package path.
- **The mutation harness**: `MODULE` is `src/openinterests/execution`, the order path's constants name `execution/`,
  three anchors that held a rewritten import re-anchored, and one replacement that imported a former module rewritten.
- **The guards' scopes**: the strategies guard over the same 36 former `momentum_breakout/` modules at their new
  places; the threads' test over the former `research/` modules; the orders' wiring guard counts the four modules
  `orders/` received as figures; the CI's heavy-test perimeters (`.github/workflows/tests.yml`) name the same files.
- **A defect the guard caught**: `ideas/targets.py` imported the strategies' `levels` instead of Momentum's
  `plan_levels` — the two passes of the rewrite read `from . import levels` against the wrong folder. Fixed, and the
  import graph checked whole (below).

## Proofs

- **The import graph, before and after**: for each of the 926 Python files of `src/`, `scripts/` and `tests/`, its
  imported `openinterests` modules on `main` (`025d6e10`), mapped through `MOVES`, equal its imports now — 0
  differences.
- **Every module of the package imports** (`pkgutil.walk_packages`): 0 failures.
- **`tests/service_modules.json`** rewritten by `OI_SERVICE_MODULES=write`: in each of the 18 units, the modules
  loaded before, renamed, are the modules loaded now — 0 differences: no service loads anything more or less.
- **The order path's digest**: `campaign.closure_digest` over 202 files, the same before and after the cache's change;
  the order path's fingerprint tests green.
- **`scripts/mutate_execution.py --check`**: every anchor found once.
- **`tests/test_rename_imports_step5.py`**: `research/` gone, each module at its place, the table's order, a branch's
  imports rewritten (the two `levels` kept apart), the surfaces' keys, `main` holding nothing to rewrite.
- **`tests/fixtures/ux/SURFACES.json`**: 9 message keys re-pinned, paths only (`notify/momentum.py` 7,
  `notify/recommendations.py` 2).
- The fast suite and the browser journeys, in CI.

## In the same integration: the digest's cache keeps no syntax tree

Simulated load on `025d6e10` (dev box, 2026-11-22): the load's server held 208 MB at rest; 166 MB came from building
its trading scene, about 140 MB of it from `campaign._module`, which kept every parsed file's syntax tree for the
process's life. It now keeps what the digest reads — each function's name, file access, callees, path names, the
names it calls; the module's constants, imports and calls — as plain values: 10.5 MB kept instead of 144.7 MB for the
same 202 files, the same digest (`tests/test_campaign_digest_memory.py`). The trader's own process
(`momentum-trader`, `MemoryMax=200M`) benefits the same way.
