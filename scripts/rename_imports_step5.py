#!/usr/bin/env python3
"""REWRITE THE IMPORTS OF A BRANCH FOR STEP 5 OF THE CODE ORGANISATION (beta Mainnet mandate, rev. 3, §10.3 step 5;
the moves and their reasons: `docs/machine/ORG-STEP-5.md`).

Step 5 empties `openinterests.research`: the execution — the trader, the approval chain, the transport — into
`openinterests.execution`; the strategies, the engine and the ideas into `openinterests.ideas`; and what was left of
the pages, the market, Telegram, the orders and the simulation into `app`, `market`, `notify`, `orders` and
`simulation`. Nothing changes but the paths; the keys of the visible surfaces' registry naming a moved file are
re-pinned in the same commit. The mandate asks each move to hand a renaming script to the branches open when it lands:
after merging `main`, run this from the branch's root, with Python 3.12.

    python3.12 scripts/rename_imports_step5.py            # rewrites the tracked code in place, says what it changed
    python3.12 scripts/rename_imports_step5.py --check    # writes nothing; exits 1 if anything would change

It rewrites what step 3's script rewrites (`scripts/rename_imports_step3.py`, whose machinery it reuses with this
step's `MOVES`): the import statements naming a moved module, absolute or relative, and every other mention of its
dotted name or of its file path, `SURFACES.json`'s keys included. It moves no file: git carries the moves when the
branch merges `main`. A mutation of `scripts/mutate_execution.py` whose anchor moved keeps its old file: its `--check`
says which.
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("_rename_step3_for_step5", ROOT / "scripts" / "rename_imports_step3.py")
step3 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(step3)
step4 = step3.step4

R = "openinterests.research"
MB = f"{R}.momentum_breakout"
MA = f"{R}.machine"
ST = f"{R}.strategies"
#: OLD DOTTED MODULE → NEW DOTTED MODULE. ORDER MATTERS: a module named on its own comes before the package that
#: holds it (`research.machine.execution` before `research.machine`), the first match wins
MOVES = {
    #: THE EXECUTION — the trader, the approval chain (`l4/`), the transport, the GO and the code's identity
    MA: "openinterests.execution",
    f"{MB}.trader": "openinterests.execution.trader",
    f"{MB}.testnet": "openinterests.execution.testnet",
    f"{MB}.margin": "openinterests.execution.margin",
    f"{MB}.intention": "openinterests.execution.plan_intention",   # beside `l4/intention.py`, which it builds
    f"{MB}.network": "openinterests.execution.network",
    f"{MB}.campaign": "openinterests.execution.campaign",
    f"{MB}.watch": "openinterests.execution.watch",
    #: THE ORDERS — the plan's fiche and its schema, its reference fees, the funding before the order, a manual trade
    f"{MB}.record": "openinterests.orders.record",
    f"{MB}.fees": "openinterests.orders.fees",
    f"{MB}.order_funding": "openinterests.orders.funding",
    f"{R}.manual": "openinterests.orders.manual",
    #: THE PAGES left by step 3 — they write what a page shows, no key of the registry
    f"{MB}.columns": "openinterests.app.columns",
    f"{MB}.markets_filters": "openinterests.app.markets_filters",
    f"{MB}.history_figures": "openinterests.app.history_figures",
    f"{MB}.trade_view": "openinterests.app.trade_view",
    f"{MB}.idea_card": "openinterests.app.idea_card",
    f"{MB}.idea_list": "openinterests.app.idea_list",
    f"{MB}.policy": "openinterests.app.policy",
    f"{MB}.wallet": "openinterests.app.wallet",
    f"{R}.typed": "openinterests.app.typed",
    #: THE STRATEGIES (their package whole, its page writers included), THE ENGINE, THE IDEAS
    ST: "openinterests.ideas.strategies",                    # the guard draws its boundary by this package
    f"{R}.ideas": "openinterests.ideas.trade_ideas",         # `ideas/ideas.py` would say the word twice
    f"{R}.activations": "openinterests.ideas.activations",
    f"{R}.exit_rules": "openinterests.ideas.exit_rules",
    f"{R}.observed": "openinterests.ideas.observed",
    f"{R}.recommendations": "openinterests.ideas.recommendations",
    f"{R}.recaps": "openinterests.ideas.recaps",              # sends nothing: the recaps' preference and times
    f"{MB}.plans": "openinterests.ideas.plans",
    f"{MB}.scan": "openinterests.ideas.scan",
    f"{MB}.pivot4h": "openinterests.ideas.pivot4h",
    f"{MB}.targets": "openinterests.ideas.targets",
    f"{MB}.indicators": "openinterests.ideas.indicators",
    f"{MB}.facts": "openinterests.ideas.facts",
    f"{MB}.sessions": "openinterests.ideas.sessions",
    f"{MB}.follow": "openinterests.ideas.follow",
    f"{MB}.follow_service": "openinterests.ideas.follow_service",
    f"{MB}.condition_words": "openinterests.ideas.condition_words",
    f"{MB}.idea_dead": "openinterests.ideas.idea_dead",
    f"{MB}.levels": "openinterests.ideas.plan_levels",       # the strategies' own `levels.py` is already there
    #: THE MARKET — candles, the chart, the metrics' registry, the standard readings
    f"{MB}.candles": "openinterests.market.candles",
    f"{MB}.chart": "openinterests.market.chart",
    f"{MB}.metrics": "openinterests.market.metrics",
    f"{MB}.readings": "openinterests.market.readings",
    #: TELEGRAM
    f"{MB}.notify": "openinterests.notify.momentum",
    f"{MB}.telegram": "openinterests.notify.momentum_texts",
    f"{R}.recommendations_telegram": "openinterests.notify.recommendations",
    #: THE SIMULATION — the paper model and its messages, experiment #1's fill models
    f"{R}.paper.model": "openinterests.simulation.model",
    f"{R}.paper.telegram_text": "openinterests.simulation.telegram_text",
    f"{R}.exp1": "openinterests.simulation.exp1",
}
#: THESE SCRIPTS AND THEIR TESTS name the old modules on purpose: never rewritten
EXEMPT = ("scripts/rename_imports_step5.py", "tests/test_rename_imports_step5.py",
          "scripts/rename_imports_step3.py", "tests/test_rename_imports_step3.py",
          "scripts/rename_imports_step4.py", "tests/test_rename_imports_step4.py",
          "scripts/rename_imports_step2.py", "tests/test_rename_imports_step2.py")

step4.MOVES = MOVES
step4.SPLITS = {}
step4.EXEMPT = EXEMPT
step4.base.MOVES = MOVES
step4.base.EXEMPT = EXEMPT
#: FILES BESIDE A MOVED MODULE, read by its own path: they follow it
step4.base.DATA_MOVES = {
    "research/momentum_breakout/plan.schema.json": "orders/plan.schema.json",
    "research/momentum_breakout/vendor/lightweight-charts.standalone.production.js":
        "market/vendor/lightweight-charts.standalone.production.js",
    "research/momentum_breakout/vendor/wagmi.js": "app/vendor/wagmi.js",
}
step3.MOVES, step3.EXEMPT = MOVES, EXEMPT

rewrite, rewrite_text, tracked = step4.rewrite, step4.rewrite_text, step4.tracked


def main(argv=None) -> int:
    return step3.main(argv)


if __name__ == "__main__":
    sys.exit(main())
