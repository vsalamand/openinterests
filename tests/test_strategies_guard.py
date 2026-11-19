"""NO ORDER PATH READS A STRATEGY DOCUMENT (mandate §6, §8.6): the detection, the plans,
the Testnet trader, the campaign and the approval service import nothing from the
strategies package — a document never sizes, issues or gates an order."""
from __future__ import annotations

import ast
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "src" / "openinterests" / "research"
#: THE MODULES THE CODE ORGANISATION'S STEP 2 MOVED TO `market/` (docs/machine/ORG-STEP-2.md), still guarded as in
#: their former folders: the order path's, out of `momentum_breakout/`; the strategies', out of `watchlist/`
MARKET = SRC.parent / "market"
FROM_MOMENTUM = [MARKET / f for f in ("capture.py", "ws.py", "volume.py")]
FROM_STRATEGIES = [MARKET / f for f in ("daily_cache.py", "markets_facts.py", "markets_sources.py", "binance.py")]
#: THE ORDERS' MODULES (step 4, docs/machine/ORG-STEP-4.md): the sizes and prices, the quotes, the gestures, the RR at
#: entry, the prepared entries' states moved out of `momentum_breakout/`, and the signed trading's own
ORDERS = sorted((SRC.parent / "orders").rglob("*.py"))
#: and the account's (O4b): its Profile, its risk, its files and its history, moved out of `momentum_breakout/`
ACCOUNT = sorted((SRC.parent / "account").glob("*.py"))
#: STEP 3 (docs/machine/ORG-STEP-3.md): the pages moved to `app/` — those from `momentum_breakout/` still guarded as
#: the order path's; those from `strategies/` still the strategies'
APP = SRC.parent / "app"
APP_FROM_MOMENTUM = [APP / f for f in ("asset_page.py", "market_page.py", "pages.py", "portfolio_page.py",
                                       "profile_page.py", "trades.py", "ui.py", "web.py", "web_decide.py")]
APP_FROM_STRATEGIES = [APP / f for f in ("builder_page.py", "edit_page.py", "notifications_page.py",
                                         "strategy_pages.py", "playbook.py", "preview_page.py")]
GUARDED = [*sorted((SRC / "momentum_breakout").glob("*.py")), *sorted((SRC / "machine").rglob("*.py")),
           *FROM_MOMENTUM, *ORDERS, *ACCOUNT, *APP_FROM_MOMENTUM]


def _imports(path: Path) -> set:
    names = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            names |= {a.name for a in node.names}
        elif isinstance(node, ast.ImportFrom):
            names.add(("." * node.level) + (node.module or ""))
            names |= {f"{node.module}.{a.name}" for a in node.names if node.module}
    return names


def test_no_order_path_imports_the_strategies_package():
    assert GUARDED and len(GUARDED) > 30
    readers = {str(p.relative_to(SRC.parent)): sorted(n for n in _imports(p) if "strategies" in n)
               for p in GUARDED}
    assert {k: v for k, v in readers.items() if v} == {}


def test_no_message_path_exists_from_a_strategy():
    """Mandate §7, §8.5: an alert is shown in the preview, never sent — nothing in the
    strategies package or the editor's process imports a message sender."""
    mine = [*sorted((SRC / "strategies").glob("*.py")), *FROM_STRATEGIES, *APP_FROM_STRATEGIES,
            SRC.parents[2] / "scripts" / "machine" / "strategy_editor.py"]
    assert len(mine) > 15
    senders = {str(p.name): sorted(n for n in _imports(p) if "notify" in n or "telegram" in n.lower() or "smtplib" in n)
               for p in mine}
    assert {k: v for k, v in senders.items() if v} == {}


def test_no_order_path_reads_a_composition():
    """Builder v3 §1bis.7: a composed plan is a preview exploration — no detection, order path
    or message reads the composition, its module or its key."""
    readers = {str(p.relative_to(SRC.parent)) for p in GUARDED if "composition" in p.read_text(encoding="utf-8")}
    assert readers == set()
