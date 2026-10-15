"""THE MOMENTUM TESTNET CAMPAIGN — open only by Vincent's GO, on this code.

Vincent, 2026-10-02: no Testnet order before his GO on this campaign; no
Mainnet order and no automatic switch. The gate reuses the canary's pieces,
never a second set of them:

- THE CIRCUIT BREAKER of the execution journal is armed by default; only
  the operator command (`scripts/machine/probe_unblock.py`) disarms it, in
  the name of the strategy and of the campaign the GO names. The trader
  reads it; it never disarms anything.
- THE GO is a closed-field file naming the campaign, the network (Testnet
  only), the account, the digest of the code that runs and its window. A
  module changed under an unchanged GO runs code nobody authorized.
- THE WITHDRAWAL GATE (`prelive.PreLiveGate`) is replayed when the
  campaign opens: the agent key must be refused a withdrawal (permission),
  or the trader arms the breaker and opens nothing.

Pure except `modules_digest`, which reads the source files.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from openinterests.research.machine.execution import ExecutionRefusal
from openinterests.research.machine.l4.canary_plan import _instant
from openinterests.research.machine.l4.canary_plan import modules_digest as machine_digest

from . import telegram as tg

GO_FIELDS = ("campaign", "network", "account", "modules_sha256", "not_before", "not_after")
NETWORK = "testnet"
_HERE = Path(__file__).resolve().parent
#: THE MOMENTUM MODULES THAT DECIDE AN ORDER, on top of the execution layer — and the
#: indicators the detection computes (Vincent, 2026-10-08: the RSI's defect sat outside the
#: GO's digest; a change to it now closes a campaign like any module that decides an order).
MODULES = ("testnet.py", "trader.py", "campaign.py", "intention.py", "follow.py",
           "record.py", "telegram.py", "indicators.py")


#: THE ORDER PATH'S ENTRY POINTS (review before the Testnet GO, 2026-10-10: a hand-written list missed
#: `strategies/template.py` and `momentum_breakout/targets.py`, which set prices). The GO's digest
#: covers their WHOLE IMPORT CLOSURE inside the `openinterests` package — imports inside functions
#: included — computed from the source, never listed by hand: any module they can reach closes a
#: campaign when it changes.
ORDER_PATH = ("research/momentum_breakout/trader.py", "research/momentum_breakout/testnet.py",
              "research/momentum_breakout/campaign.py", "research/momentum_breakout/notify.py",
              "research/momentum_breakout/web_decide.py", "research/recommendations.py",
              "research/recommendations_telegram.py", "research/activations.py",
              "research/strategies/engine.py", "research/machine/l4/service.py")
_PACKAGE = _HERE.parents[1]                                # src/openinterests


def _imported(path: Path, node, base: Path) -> list:
    import ast
    out = []
    if isinstance(node, ast.ImportFrom):
        if node.level:
            root = path.parent
            for _ in range(node.level - 1):
                root = root.parent
            parts = node.module.split(".") if node.module else []
        elif (node.module or "").startswith("openinterests."):
            root, parts = base, node.module.split(".")[1:]
        else:
            return out
        target = root.joinpath(*parts) if parts else root
        if target.with_suffix(".py").is_file():
            out.append(target.with_suffix(".py"))
        elif target.is_dir():
            if (target / "__init__.py").is_file():
                out.append(target / "__init__.py")
            out += [target / f"{a.name}.py" for a in node.names if (target / f"{a.name}.py").is_file()]
    elif isinstance(node, ast.Import):
        for a in node.names:
            if a.name.startswith("openinterests."):
                t = base.joinpath(*a.name.split(".")[1:])
                if t.with_suffix(".py").is_file():
                    out.append(t.with_suffix(".py"))
                elif (t / "__init__.py").is_file():
                    out.append(t / "__init__.py")
    return out


_REPO = _PACKAGE.parents[1]                                # the repository: src/, scripts/, deploy/

#: THE UNITS ON THE ORDER PATH (Vincent, 2026-10-15: the digest covered every unit, 221 files, and any page
#: fix closed the campaign). The trader sends; the approval service decides (Approve, Confirm, the web desk);
#: the detection writes a Momentum plan's prices; the follow writes the plan states that gate a proposal and an
#: exit; the notifier seals the proposal a Confirm authorizes; the engine writes the recommendations' prices.
#: Joined at every read by any unit given the Testnet key (`KEY_DIR`: it can send, whatever its name) and by any
#: unit running one of their scripts (the Scan-now unit runs the engine's). The others — the pages, the editor,
#: the admin, the collectors, the charts, the scans, the alerts — decide no order and are not pinned.
ORDER_UNITS = ("openinterests-momentum-trader.service", "openinterests-approval.service",
               "openinterests-momentum-detect.service", "openinterests-momentum-follow.service",
               "openinterests-momentum-notify.service", "openinterests-strategies-engine.service")
#: WHERE THE CAMPAIGN'S KEY FILE LIVES (in memory, for the campaign only): a unit reading a file there can sign
KEY_DIR = "/run/openinterests-momentum/"
#: THE MODULES THAT ONLY RENDER A PAGE, never entered by the closure: every module building a page of the
#: surfaces' registry (tests/ux_surfaces.py), minus any an order-path module imports at module level
#: (`ui.py`, whose formatting `strategies/trade_top.py` uses, stays pinned). Order-path modules import these
#: only inside a function that shows something — a page's address, a quote's rows, the /scan reply — and no
#: module that sizes or sends an order imports one at all (tests/test_go_digest_order_path.py).
RENDERERS = ("research/momentum_breakout/market.py", "research/momentum_breakout/pages.py",
             "research/momentum_breakout/profile_page.py", "research/momentum_breakout/trades.py",
             "research/momentum_breakout/web.py", "research/paper/dashboard.py",
             "research/strategies/builder_page.py", "research/strategies/edit_page.py",
             "research/strategies/pages.py", "research/strategies/preview_page.py")


def _scripts_of(text: str) -> set:
    import re
    return {s for line in text.splitlines() if line.startswith("ExecStart=")
            for s in re.findall(r"/openinterests/(scripts/[\w./-]+\.py)", line)}


def order_units(repo: "Path | None" = None) -> list:
    """THE UNITS PINNED, read from `deploy/` at every call: `ORDER_UNITS`, any unit given the key, and any unit
    running a script one of those runs."""
    repo = Path(repo) if repo is not None else _REPO
    texts = {u: u.read_text(encoding="utf-8") for u in sorted((repo / "deploy").glob("*.service"))}
    keyed = {u for u, t in texts.items()
             if any(l.startswith("EnvironmentFile=") and KEY_DIR in l for l in t.splitlines())}
    chosen = {u for u in texts if u.name in ORDER_UNITS} | keyed
    scripts = set()
    for unit in chosen:
        scripts |= _scripts_of(texts[unit])
    return sorted(chosen | {u for u, t in texts.items() if _scripts_of(t) & scripts})


def unit_scripts(repo: "Path | None" = None) -> list:
    """THE ENTRY POINTS EXECUTED ON THE ORDER PATH (review before the Testnet GO, 2026-10-10, BLOCKER on
    5beb1b33; narrowed to the order units on 2026-10-15): every script an order unit runs, read from its
    ExecStart — never listed by hand."""
    repo = Path(repo) if repo is not None else _REPO
    out = set()
    for unit in order_units(repo):
        out |= _scripts_of(unit.read_text(encoding="utf-8"))
    return sorted(x for x in out if (repo / x).is_file())


def order_path_closure(base: "Path | None" = None, scripts=()) -> list:
    """Every module of the package the order path — and the scripts given — can import, by its path
    under `openinterests/`; never entering a page renderer (`RENDERERS`)."""
    import ast
    base = Path(base) if base is not None else _PACKAGE
    cut = {base / r for r in RENDERERS}
    seen, todo = set(), [base / r for r in ORDER_PATH] + [Path(x) for x in scripts]
    while todo:
        f = todo.pop()
        if f in seen or f in cut or not f.is_file():
            continue
        seen.add(f)
        for node in ast.walk(ast.parse(f.read_text(encoding="utf-8"))):
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                todo += _imported(f, node, base)
    return sorted(str(p.relative_to(base)) for p in seen if p.is_relative_to(base))


def data_files(base: Path, modules: list) -> list:
    """THE VERSIONED DATA BESIDE THE CLOSURE'S MODULES (binance_usdm.json and the like): every file that is
    not Python in a module's folder, and in its sub-folders that are not packages (vendor/, examples/)."""
    out = set()
    for d in sorted({(base / m).parent for m in modules}):
        for f in d.iterdir():
            if f.is_file() and f.suffix not in (".py", ".pyc"):
                out.add(f)
            elif f.is_dir() and f.name != "__pycache__" and not (f / "__init__.py").exists():
                out |= {g for g in f.rglob("*") if g.is_file() and "__pycache__" not in g.parts and g.suffix != ".pyc"}
    return sorted(str(f.relative_to(base)) for f in out)


_CLOSURES: dict = {}


def closure_digest(base: "Path | None" = None, repo: "Path | None" = None) -> dict:
    """The order path's files and their digests: the order units, the scripts they run (by their repository
    path), the package modules they and the order path import, and the data beside those modules. The LIST
    is computed once per process; the CONTENTS are hashed at every call: a file changed — an import added
    included — changes the digest."""
    base = Path(base) if base is not None else _PACKAGE
    repo = Path(repo) if repo is not None else (base.parents[1] if base != _PACKAGE else _REPO)
    #: THE UNITS ARE READ AT EVERY CALL, and the order units' files are part of the digest (review before the
    #: Testnet GO, BLOCKER on 5f88b8f4): a unit given the key added, or an order unit's ExecStart changed,
    #: while the trader runs changes the digest at once; only the import closure is cached, keyed by the very
    #: scripts the order units run
    units = order_units(repo)
    scripts = tuple(unit_scripts(repo))
    key = (base, repo, scripts)
    if key not in _CLOSURES:
        modules = order_path_closure(base, scripts=[repo / x for x in scripts])
        _CLOSURES[key] = ([(x, repo / x) for x in scripts] + [(m, base / m) for m in modules]
                          + [(f, base / f) for f in data_files(base, modules)])
    files = [(str(u.relative_to(repo)), u) for u in units] + _CLOSURES[key]
    return {name: hashlib.sha256(path.read_bytes()).hexdigest() for name, path in files}


def modules_digest() -> dict:
    """The digest of every module that decides an order, read NOW: the machine layer, and the order
    path's whole import closure."""
    out = dict(machine_digest())
    out.update(closure_digest())
    return out


def read_go(path, *, account: str, now_s: float, digest=None) -> dict:
    """The GO, checked against the account, the code and the instant; a
    refusal otherwise. `digest` defaults to the code read now."""
    path = Path(path)
    try:
        go = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ExecutionRefusal(f"no readable GO at {path} ({type(exc).__name__})") from None
    if not isinstance(go, dict) or set(go) != set(GO_FIELDS):
        raise ExecutionRefusal(
            f"the GO names {sorted(go) if isinstance(go, dict) else go!r} instead of "
            f"{sorted(GO_FIELDS)} — a field too many is an authority nobody read")
    if go["network"] != NETWORK:
        raise ExecutionRefusal("the GO names another network than Testnet — no order")
    if not isinstance(go["campaign"], str) or not go["campaign"].strip():
        raise ExecutionRefusal("the GO names no campaign")
    if go["account"] != account:
        raise ExecutionRefusal("the GO names another account than the trader's — no order")
    if go["modules_sha256"] != (digest if digest is not None else modules_digest()):
        raise ExecutionRefusal("the GO authorizes another code than the one running")
    start, end = _instant(go["not_before"]), _instant(go["not_after"])
    if start is None or end is None or not start < end:
        raise ExecutionRefusal("the GO's window is unreadable or empty")
    if not start <= now_s <= end:
        raise ExecutionRefusal("the GO is outside its window — no new order")
    return go


def disarmed_for(lines: list, campaign: str) -> "tuple[bool, str]":
    """Is the journal's circuit breaker disarmed by the operator, for THIS
    strategy and campaign? `(True, "")` or `(False, why)`."""
    toggles = [l for l in lines if l.get("event") in ("block", "unblock")]
    if not toggles or toggles[-1].get("event") != "unblock":
        return False, "the circuit breaker is armed — the operator has not opened the campaign"
    last = toggles[-1]
    if (last.get("candidate"), last.get("run")) != (tg.STRATEGY_ID, campaign):
        return False, ("the last disarming names another strategy or campaign than the GO's "
                       "— it is never recycled")
    return True, ""
