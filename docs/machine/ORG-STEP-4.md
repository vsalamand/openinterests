# Code organisation, step 4 — `orders/` and `account/` at their place (2026-11-19)

Beta Mainnet mandate, revision 3, §10.3, step 4: « `account/` et `orders/` naissent à leur place ; les tailles et prix y
viennent de `testnet.py`, avec leurs entrées de mutation ». Plan `57-beta-mainnet-cadrage/BASCULE-TESTNET.md`, row 11
(O4), in the calm window: no PR open on the moved files but #1435 (`beta/margin-bounds-refused`, parked with `stop`).
Moves and splits only: no behaviour changes, no server name (data folder, unit, variable) is renamed.

**Estimate, given before the first commit:** two pieces of about an hour and a half each — O4a (`orders/`), O4b
(`account/`) — each its own PR, plus the local suite, the browser journeys and one Codex pass per piece: about four
hours in all.

## The rule each move passed

As step 2 (`docs/machine/ORG-STEP-2.md`), on `main` at `e9423964`, except that these modules are mutated and on the
order path: their mutations follow them (`scripts/mutate_execution.py`, `--check` green), and the order path's
fingerprint reaches them by its closure (`campaign.ORDER_PATH` lists none of them by name).

1. **Its role is in `orders/` or `account/`** of the target tree (§10.3).
2. **No screen**: not a page renderer (`campaign.RENDERERS`), no key in `tests/fixtures/ux/SURFACES.json`; no
   validated screen's key or golden names it.
3. **No server name changes**: no unit of `deploy/` names a module, no stored file names one.

## O4a — `orders/`

| Old path (under `src/openinterests/`) | New path | What it is |
|---|---|---|
| `research/momentum_breakout/testnet.py`, the sizes and prices only | `orders/sizing.py` (new) | The size rule (`size_at`, `size_for`, `quantity_cap`, `target_share`, the forced size), the representable prices (`max_price`, `target_price`, `stop_price`, `order_limit`, `entry_limit` and the short's), Hyperliquid's minimum and the rule's refusals. Moved as written |
| `research/momentum_breakout/quotes.py` | `orders/quotes.py` | Shown = sent: an order's figures computed once, confirmed, sent as they are |
| `research/momentum_breakout/entry_rr.py` | `orders/entry_rr.py` | The RR of an order at a price, and a strategy's minimum at entry |
| `research/momentum_breakout/moves.py` | `orders/moves.py` | The gestures on a position: their checks and their figures |
| `research/momentum_breakout/prepared.py` | `orders/prepared.py` | A prepared entry's state, read |

`testnet.py` keeps its texts, its results, the one-trade-per-market rule and the sealed fiche (`fiche_for`, which
imports the sizes it needs from `orders/sizing.py`).

### What stays, and why

| Module | Why it does not move now |
|---|---|
| `research/momentum_breakout/margin.py` | The isolated margin and the leverage, sent before every order: the execution (step 5); and #1435, open, rewrites it |
| `research/momentum_breakout/order_funding.py`, `fees.py` | A display figure built with `ui.py` (the pages, step 3); the plan's reference fees (`ideas/`) |
| `research/momentum_breakout/testnet.py` (the rest), `trader.py`, `intention.py`, `network.py` | The texts of validated messages, the trader, the approval chain's fiche, the circuit's network: step 5 |
| `research/manual.py` | `CLAUDE.md` §2 names it, and `CLAUDE.md` is outside an autonomous merge |

## O4b — `account/`

| Old path (under `src/openinterests/`) | New path | What it is |
|---|---|---|
| `research/momentum_breakout/profile.py` | `account/profile.py` | Profile › Capital and risk, its data: the trading capital, the drawdown, the max loss per trade |
| `research/momentum_breakout/risk.py` | `account/risk.py` | The risk at approval, pure |
| `research/momentum_breakout/account_files.py` | `account/files.py` | The account's own files, under its address. Renamed: `account/account_files.py` would say the word twice; the code keeps reading `account_files.…` (`from openinterests.account import files as account_files`) |
| `research/momentum_breakout/account_history.py` | `account/history.py` | The account's history as Hyperliquid keeps it. Renamed likewise (`… import history as AH`, as before) |

The files they write keep their names and folders (`profile.json`, `web-portfolio.json`, `<root>/<network>/accounts/
<address>/`): only the modules moved. `scripts/machine/migrate_account_files.py` keeps its name (an operator command).

## Old import paths: none kept

No unit, script path, data folder or stored file names a moved module, so no re-export shim: every caller is updated in
the same commit, and `testnet.py` imports from `orders/sizing.py` only what its own fiche uses. A shim would have kept
`testnet.size_at` readable but left two names for one rule, and a test patching `testnet.MIN_NOTIONAL_USD` would patch
a value no size reads. A branch open when this lands runs, after merging `main`, with Python 3.12:

```
python3.12 scripts/rename_imports_step4.py            # rewrites the imports, the uses and the mentions, says which files
python3.12 scripts/rename_imports_step4.py --check    # writes nothing; exit 1 if a file would change
```

then `scripts/mutate_execution.py --check`: a mutation the branch added on a moved part keeps its old file, and the check
names it.

## Proofs

- `tests/service_modules.json` rewritten by `OI_SERVICE_MODULES=write`: in each of the 15 units that reach them, the four
  moved modules found under their new names, none left; `orders/sizing.py` joins every unit that reaches `testnet.py`,
  and nothing else changes.
- The order path's fingerprint tests (`tests/test_order_path_listed_files.py`, `tests/test_go_digest_order_path.py`):
  green; no listed file moved.
- `scripts/mutate_execution.py --check`: green — the 14 mutations of the size rule now name `orders/sizing.py`, the ones
  of the quotes, the gestures and the RR follow their constants, and the three whose anchor held a rewritten import or
  call are re-anchored on the code as it now reads.
- `tests/test_rename_imports_step4.py`: the script's forms and `main` holding nothing left to rewrite.
- The guard that no order path imports the strategies (`tests/test_strategies_guard.py`) now reads all of `orders/`.
- O4b: `tests/service_modules.json` rewritten — the four account modules found under their new names in every unit that
  reached them (16 for `account/files.py`, 15 for the others), none left, nothing joins; the mutation constant `PF` names
  `account/profile.py`, `--check` green; the personal files' guard (`tests/test_account_files.py`) names
  `account/files.py`; the strategies' and the former links' guards read `account/`.
- The fast suite, the pinned screens compared to the pixel, the browser journeys of the signed trading path.
