"""NO ORDER PATH READS A STRATEGY DOCUMENT (mandate §6, §8.6): the detection, the plans,
the Testnet trader, the campaign and the approval service import nothing from the
strategies package — a document never sizes, issues or gates an order."""
from __future__ import annotations

import ast
from pathlib import Path

PKG = Path(__file__).resolve().parents[1] / "src" / "openinterests"
#: THE STRATEGIES' PACKAGE (code organisation, step 5: docs/machine/ORG-STEP-5.md: the former strategies folder, whole)
STRATEGIES = PKG / "ideas" / "strategies"
#: THE MODULES THE CODE ORGANISATION'S STEP 2 MOVED TO `market/` (docs/machine/ORG-STEP-2.md), still guarded as in
#: their former folders: the order path's, out of `momentum_breakout/`; the strategies', out of `watchlist/`
MARKET = PKG / "market"
FROM_MOMENTUM = [MARKET / f for f in ("capture.py", "ws.py", "volume.py")]
FROM_STRATEGIES = [MARKET / f for f in ("daily_cache.py", "markets_facts.py", "markets_sources.py", "binance.py")]
#: THE ORDERS' MODULES (step 4, docs/machine/ORG-STEP-4.md): the sizes and prices, the quotes, the gestures, the RR at
#: entry, the prepared entries' states moved out of `momentum_breakout/`, and the signed trading's own
ORDERS = sorted((PKG / "orders").rglob("*.py"))
#: and the account's (O4b): its Profile, its risk, its files and its history, moved out of `momentum_breakout/`
ACCOUNT = sorted((PKG / "account").glob("*.py"))
#: STEP 3 (docs/machine/ORG-STEP-3.md): the pages moved to `app/` — those from `momentum_breakout/` still guarded as
#: the order path's; those from `strategies/` still the strategies'
APP = PKG / "app"
APP_FROM_MOMENTUM = [APP / f for f in ("asset_page.py", "market_page.py", "pages.py", "portfolio_page.py",
                                       "profile_page.py", "trades.py", "ui.py", "web.py", "web_decide.py")]
APP_FROM_STRATEGIES = [APP / f for f in ("builder_page.py", "edit_page.py", "notifications_page.py",
                                         "strategy_pages.py", "playbook.py", "preview_page.py")]
#: STEP 5 (docs/machine/ORG-STEP-5.md): the rest of `momentum_breakout/` where it went, still guarded as the order
#: path's — the execution (with the former `machine/`, whole), the plan's fiche, its fees and funding, the pages'
#: pieces, Momentum's detection, the market's readings, its Telegram texts
FROM_MOMENTUM_5 = [*(PKG / "execution" / f for f in ("trader.py", "testnet.py", "margin.py", "plan_intention.py",
                                                     "network.py", "campaign.py", "watch.py")),
                   *(PKG / "orders" / f for f in ("record.py", "fees.py", "funding.py")),
                   *(APP / f for f in ("columns.py", "markets_filters.py", "history_figures.py", "trade_view.py",
                                       "idea_card.py", "idea_list.py", "policy.py", "wallet.py")),
                   *(PKG / "ideas" / f for f in ("plans.py", "scan.py", "pivot4h.py", "targets.py", "indicators.py",
                                                 "facts.py", "sessions.py", "follow.py", "follow_service.py",
                                                 "condition_words.py", "idea_dead.py", "plan_levels.py")),
                   *(MARKET / f for f in ("candles.py", "chart.py", "metrics.py", "readings.py")),
                   *(PKG / "notify" / f for f in ("momentum.py", "momentum_texts.py"))]
GUARDED = [*FROM_MOMENTUM_5, *sorted((PKG / "execution").rglob("*.py")),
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
    assert all(p.is_file() for p in GUARDED)
    readers = {str(p.relative_to(PKG)): sorted(n for n in _imports(p) if "strategies" in n)
               for p in set(GUARDED)}
    assert {k: v for k, v in readers.items() if v} == {}


def test_no_message_path_exists_from_a_strategy():
    """Mandate §7, §8.5: an alert is shown in the preview, never sent — nothing in the
    strategies package or the editor's process imports a message sender."""
    mine = [*sorted(STRATEGIES.glob("*.py")), *FROM_STRATEGIES, *APP_FROM_STRATEGIES,
            PKG.parents[1] / "scripts" / "machine" / "strategy_editor.py"]
    assert len(mine) > 15
    senders = {str(p.name): sorted(n for n in _imports(p) if "notify" in n or "telegram" in n.lower() or "smtplib" in n)
               for p in mine}
    assert {k: v for k, v in senders.items() if v} == {}


def test_no_order_path_reads_a_composition():
    """Builder v3 §1bis.7: a composed plan is a preview exploration — no detection, order path
    or message reads the composition, its module or its key."""
    readers = {str(p.relative_to(PKG)) for p in GUARDED if "composition" in p.read_text(encoding="utf-8")}
    assert readers == set()
