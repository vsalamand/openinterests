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

from openinterests.execution.execution import ExecutionRefusal
from openinterests.execution.l4.canary_plan import _instant
from openinterests.execution.l4.canary_plan import modules_digest as machine_digest

from openinterests.notify import momentum_texts as tg

GO_FIELDS = ("campaign", "network", "account", "modules_sha256", "not_before", "not_after")
#: TESTNET, THE PRODUCT'S PERMANENT TEST ENVIRONMENT (Vincent, 2026-11-02: qualification campaigns abandoned). A
#: standing authorization names the network, the account and itself: no window, no campaign, no digest to re-pin at
#: every change. The code's traceability moves to the trader, which journals the commit and the digest it runs
#: (`code_identity`, `fingerprint`), refuses a checkout that differs from its commit, and opens nothing once its code
#: changed under it. Mainnet keeps the GO above: a standing authorization never opens it.
STANDING_FIELDS = ("authorization", "network", "account")
_HERE = Path(__file__).resolve().parent
#: THE MOMENTUM MODULES THAT DECIDE AN ORDER, on top of the execution layer — and the
#: indicators the detection computes (Vincent, 2026-10-08: the RSI's defect sat outside the
#: GO's digest; a change to it now closes a campaign like any module that decides an order).
MODULES = ("execution/testnet.py", "execution/trader.py", "execution/campaign.py", "execution/plan_intention.py",
           "ideas/follow.py", "orders/record.py", "notify/momentum_texts.py", "ideas/indicators.py")


#: THE ORDER PATH'S ENTRY POINTS (review before the Testnet GO, 2026-10-10: a hand-written list missed
#: `ideas/strategies/template.py` and `ideas/targets.py`, which set prices). The GO's digest
#: covers their WHOLE IMPORT CLOSURE inside the `openinterests` package — imports inside functions
#: included — computed from the source, never listed by hand: any module they can reach closes a
#: campaign when it changes.
ORDER_PATH = ("execution/trader.py", "execution/testnet.py",
              "execution/campaign.py", "notify/momentum.py",
              "app/web_decide.py", "ideas/recommendations.py",
              "notify/recommendations.py", "ideas/activations.py",
              "ideas/strategies/engine.py", "execution/l4/service.py")
_PACKAGE = _HERE.parent                                    # src/openinterests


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


class MissingOrderPathFile(ExecutionRefusal):
    """A FILE THE ORDER PATH LISTS IS ABSENT (beta Mainnet mandate, rev. 3, §10.3 step 1): an entry point, a renderer
    cut from the closure, an order unit or a script one runs. The fingerprint used to skip it, so a module moved to
    another folder left the fingerprint — with every module only it reached — without a sound. Now no fingerprint is
    computed, and the GO's reading and the trader close the campaign on it."""


def _refuse_absent(paths, root: Path) -> None:
    gone = sorted(str(p.relative_to(root)) if p.is_relative_to(root) else str(p) for p in paths if not p.is_file())
    if gone:
        raise MissingOrderPathFile(f"the order path lists {', '.join(gone)}, absent — no fingerprint, no order")

#: THE UNITS ON THE ORDER PATH (Vincent, 2026-10-15: the digest covered every unit, 221 files, and any page
#: fix closed the campaign). The trader sends; the approval service decides (Approve, Confirm, the web desk);
#: the follow writes the plan states that gate a proposal and an exit; the recommendations' notifier seals the
#: proposal a Confirm authorizes; the engine writes the recommendations' prices (Momentum's detection and notifier
#: retired, timeframe mandate §5, lot 6).
#: Joined at every read by any unit given the Testnet key (`KEY_DIR`: it can send, whatever its name) and by any
#: unit running one of their scripts (the Scan-now unit runs the engine's), and by any unit writing data the order
#: path reads (`data_writers`: the open-interest capture, the scans, the cards' pictures, the strategies' store…).
#: The others — the pages, the admin, the dashboard, the spot collector, the watch, the alerts — are not pinned.
ORDER_UNITS = ("openinterests-momentum-trader.service", "openinterests-approval.service",
               "openinterests-momentum-follow.service", "openinterests-recommendations-notify.service",
               "openinterests-strategies-engine.service")
#: WHERE THE CAMPAIGN'S KEY FILE LIVES (in memory, for the campaign only): a unit reading a file there can sign
KEY_DIR = "/run/openinterests-momentum/"
#: THE MODULES THAT ONLY RENDER A PAGE, never entered by the closure: every module building a page of the
#: surfaces' registry (tests/ux_surfaces.py), minus any an order-path module imports at module level
#: (`ui.py`, whose formatting `strategies/trade_top.py` uses, stays pinned). Order-path modules import these
#: only inside a function that shows something — a page's address, a quote's rows, the /scan reply — and no
#: module that sizes or sends an order imports one at all (tests/test_go_digest_order_path.py).
RENDERERS = ("app/asset_page.py",
             "app/market_page.py", "app/pages.py",
             "app/profile_page.py", "app/trades.py",
             "app/web.py", "app/dashboard.py",
             "app/builder_page.py", "app/edit_page.py",
             "app/notifications_page.py", "app/strategy_pages.py",
             "app/playbook.py",
             "app/preview_page.py", "app/home_page.py")


def _scripts_of(text: str) -> set:
    import re
    return {s for line in text.splitlines() if line.startswith("ExecStart=")
            for s in re.findall(r"/openinterests/(scripts/[\w./-]+\.py)", line)}


def order_units(repo: "Path | None" = None) -> list:
    """THE UNITS PINNED, read from `deploy/` at every call: `ORDER_UNITS`, any unit given the key, any unit
    running a script one of those runs, and any unit that WRITES DATA THE ORDER PATH READS (`data_writers`)."""
    repo = Path(repo) if repo is not None else _REPO
    _refuse_absent([repo / "deploy" / u for u in ORDER_UNITS], repo)
    texts = {u: u.read_text(encoding="utf-8") for u in sorted((repo / "deploy").glob("*.service"))}
    keyed = {u for u, t in texts.items()
             if any(l.startswith("EnvironmentFile=") and KEY_DIR in l for l in t.splitlines())}
    chosen = {u for u in texts if u.name in ORDER_UNITS} | keyed
    scripts = set()
    for unit in chosen:
        scripts |= _scripts_of(texts[unit])
    chosen |= {u for u, t in texts.items() if _scripts_of(t) & scripts}
    return sorted(chosen | data_writers(repo, texts, chosen))


# -- THE DATA THE ORDER PATH READS (Vincent, 2026-10-15) --------------------------------------------------------
# An order is decided from files as much as from code: the 4h detection filters on the open interest the 5-minute
# capture wrote three days before; the notifier reads the scans' records; the engine reads the strategies' store.
# A unit is pinned when the code its script RUNS writes a file the order path READS — read from the source, never
# listed by hand, by one rule:
# - WRITTEN: the functions the unit's script reaches by its calls (through the package, function by function —
#   never a whole import closure: nearly every module imports half the package inside some function) that write;
# - READ: every function of the order path's closure that reads a file;
# - THE SAME FILE: a name both build their path from (a string operand of `/` or a glob pattern, or the module
#   constant it names: « asset-ctx- », « scans », « strategies »…), or a module whose writing function the unit
#   reaches and whose reading function the order path calls (a path built from variables only).

_MODE = __import__("re").compile(r"[rwaxbt+]{1,3}")


def _io_of_call(node) -> set:
    import ast
    f = node.func
    name = f.attr if isinstance(f, ast.Attribute) else getattr(f, "id", "")
    if name in ("write_text", "write_bytes"):
        return {"w"}
    if name in ("read_text", "read_bytes"):
        return {"r"}
    if name in ("replace", "rename") and isinstance(f, ast.Attribute) and getattr(f.value, "id", None) == "os":
        return {"w"}
    if name == "open":
        modes = [a.value for a in [*node.args, *(k.value for k in node.keywords if k.arg == "mode")]
                 if isinstance(a, ast.Constant) and isinstance(a.value, str) and _MODE.fullmatch(a.value)]
        return {"w"} if any(set(m) & set("wax+") for m in modes) else {"r"}
    return set()


def _constants(tree) -> dict:
    """A module's string constants, `A = "x"` and `A, B = "x", "y"`."""
    import ast
    out = {}
    for n in tree.body:
        for t in (n.targets if isinstance(n, ast.Assign) else ()):
            pairs = zip(t.elts, n.value.elts) if isinstance(t, ast.Tuple) and isinstance(n.value, ast.Tuple) \
                else [(t, n.value)]
            out.update({a.id: b.value for a, b in pairs if isinstance(a, ast.Name) and isinstance(b, ast.Constant)
                        and isinstance(b.value, str)})
    return out


def _path_names(fn, consts: dict) -> set:
    """The names a function builds paths from: the strings (and module constants) of a `/` operand or of a glob
    pattern — never a dictionary key. A bare suffix (« .json ») names no file and is dropped."""
    import ast
    found = set()
    for n in ast.walk(fn):
        if isinstance(n, ast.BinOp) and isinstance(n.op, ast.Div):
            parts = [n.right]
        elif isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr in ("glob", "rglob"):
            parts = list(n.args)
        else:
            continue
        for part in parts:
            keys = {id(x) for s in ast.walk(part) if isinstance(s, ast.Subscript) for x in ast.walk(s.slice)}
            for x in ast.walk(part):
                if id(x) in keys:
                    continue
                if isinstance(x, ast.Constant) and isinstance(x.value, str):
                    found.add(x.value)
                elif isinstance(x, ast.Name) and x.id in consts:
                    found.add(consts[x.id])
    names = {t.strip("/").split("*")[0] for t in found}
    return {t for t in names if len(t) >= 4 and any(ch.isalpha() for ch in t)
            and not (t.startswith(".") and "-" not in t and "_" not in t)}


_MODULES: dict = {}


def _module(path: Path) -> dict:
    """A module's functions (methods included), what each does to files — through the functions of the same
    module it calls — and its constants. Parsed once per process and per content.

    WHAT IS KEPT, NOT THE TREE (simulated load on 025d6e10, dev box, 2026-11-22: about 140 MB of syntax trees kept
    for the process's life, `tests/test_campaign_digest_memory.py`): each function by its index — its name, what it
    does to files, the names it calls (`self.x` and bare), every name a call inside it names, the path names it
    builds —; the module's string constants, its imports and its calls, as plain values."""
    import ast
    source = path.read_bytes()
    key = hashlib.sha256(source).digest()
    if key not in _MODULES:
        tree = ast.parse(source.decode("utf-8"))
        nodes = [n for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]
        fns = list(range(len(nodes)))
        by: dict = {}
        for i, f in enumerate(nodes):
            by.setdefault(f.name, []).append(i)
        io = {i: set().union(*[_io_of_call(x) for x in ast.walk(f) if isinstance(x, ast.Call)])
              for i, f in enumerate(nodes)}
        callees = {i: {x.func.id if isinstance(x.func, ast.Name) else x.func.attr for x in ast.walk(f)
                       if isinstance(x, ast.Call) and (isinstance(x.func, ast.Name) or (
                           isinstance(x.func, ast.Attribute) and isinstance(x.func.value, ast.Name)
                           and x.func.value.id == "self"))} for i, f in enumerate(nodes)}
        changed = True
        while changed:
            changed = False
            for f in fns:
                more = io[f].union(*[io[g] for k in callees[f] for g in by.get(k, ())])
                if more != io[f]:
                    io[f], changed = more, True
        consts = _constants(tree)
        imports = []
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom):
                imports.append(("from", node.module, node.level, tuple((a.name, a.asname) for a in node.names)))
            elif isinstance(node, ast.Import):
                imports.append(("import", None, 0, tuple((a.name, a.asname) for a in node.names)))
        calls = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                f = node.func
                if isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name):
                    calls.append(("attr", f.value.id, f.attr))
                elif isinstance(f, ast.Name):
                    calls.append(("name", f.id, None))
        _MODULES[key] = {"fns": fns, "by": by, "io": io, "callees": callees, "consts": consts,
                         "paths": {i: _path_names(f, consts) for i, f in enumerate(nodes)},
                         "called": {i: {getattr(x.func, "attr", None) or getattr(x.func, "id", None)
                                        for x in ast.walk(f) if isinstance(x, ast.Call)} for i, f in enumerate(nodes)},
                         "imports": imports, "calls": calls}
    return _MODULES[key]


_CALLS: dict = {}


def _calls_into(path: Path, base: Path) -> set:
    """The (module, function) pairs of the package this file calls: `alias.function(...)` on an imported module,
    `function(...)` imported from one. Kept once per content and place in the repository."""
    repo = base.parents[1]
    key = (hashlib.sha256(path.read_bytes()).digest(), path.relative_to(repo))
    if key not in _CALLS:
        _CALLS[key] = {(p.relative_to(repo), n) for p, n in _resolved_calls(path, base)}
    return {(repo / p, n) for p, n in _CALLS[key]}


def _resolved_calls(path: Path, base: Path) -> set:
    import ast
    m = _module(path)
    modules, functions = {}, {}
    for kind, module, level, names in m["imports"]:
        for name, asname in names:
            if kind == "from":
                one = ast.ImportFrom(module=module, names=[ast.alias(name=name, asname=asname)], level=level)
                targets = _imported(path, one, base)
                named = [t for t in targets if t.stem == name]
                if named:
                    modules[asname or name] = named[0]
                elif targets:
                    functions[asname or name] = (targets[0], name)
            else:
                for t in _imported(path, ast.Import(names=[ast.alias(name=name, asname=asname)]), base):
                    modules[asname or name.split(".")[-1]] = t
    out = set()
    for kind, value, attr in m["calls"]:
        if kind == "attr" and value in modules:
            out.add((modules[value], attr))
        elif kind == "name" and value in functions:
            out.add(functions[value])
    return out


def _written(script: Path, base: Path) -> "tuple[set, set]":
    """What the code a script runs writes: the path names, and the modules whose writing functions it reaches —
    from the script's calls, function by function, through the package."""
    import ast
    m = _module(script)
    names = {t for f in m["fns"] if "w" in m["io"][f] for t in m["paths"][f]}
    stores, todo, done = set(), list(_calls_into(script, base)), set()
    while todo:
        path, name = todo.pop()
        if (path, name) in done or not path.is_file():
            continue
        done.add((path, name))
        m = _module(path)
        reached, stack = set(), list(m["by"].get(name, ()))
        while stack:
            f = stack.pop()
            if f not in reached:
                reached.add(f)
                stack += [g for k in m["callees"][f] for g in m["by"].get(k, ())]
        for f in reached:
            if "w" in m["io"][f]:
                names |= m["paths"][f]
                stores.add(path)
        called = set().union(*[m["called"][f] for f in reached])
        todo += [(p, n) for p, n in _calls_into(path, base) if n in called and p != path]
    return names, stores


def _read(files, base: Path) -> "tuple[set, set]":
    """What these files read: the path names of their reading functions, and the modules whose reading function
    they call."""
    names, stores = set(), set()
    for f in files:
        m = _module(f)
        names |= {t for g in m["fns"] if "r" in m["io"][g] for t in m["paths"][g]}
        stores |= {p for p, n in _calls_into(f, base) if p.is_file()
                   and any("r" in _module(p)["io"][g] for g in _module(p)["by"].get(n, ()))}
    return names, stores


_WRITERS: dict = {}


def data_writers(repo: Path, texts: dict, chosen: set) -> set:
    """The units, outside `chosen`, whose script's code writes a file the order path reads. Computed once per
    process for a given set of units and scripts (the contents are hashed at every call)."""
    base = repo / "src" / "openinterests"
    key = (repo, tuple(sorted((u.name, tuple(sorted(_scripts_of(t)))) for u, t in texts.items())),
           tuple(sorted(u.name for u in chosen)))
    if key not in _WRITERS:
        order_scripts = [repo / s for u in chosen for s in _scripts_of(texts[u])]
        read_names, read_stores = _read(
            [base / m for m in order_path_closure(base, scripts=order_scripts)] + order_scripts, base)
        out = set()
        for u, t in texts.items():
            for script in (repo / s for s in _scripts_of(t)):
                if u not in chosen and script.is_file():
                    names, stores = _written(script, base)
                    if names & read_names or stores & read_stores:
                        out.add(u)
        _WRITERS[key] = out
    return set(_WRITERS[key])


def unit_scripts(repo: "Path | None" = None) -> list:
    """THE ENTRY POINTS EXECUTED ON THE ORDER PATH (review before the Testnet GO, 2026-10-10, BLOCKER on
    5beb1b33; narrowed to the order units on 2026-10-15): every script an order unit runs, read from its
    ExecStart — never listed by hand."""
    repo = Path(repo) if repo is not None else _REPO
    out = set()
    for unit in order_units(repo):
        out |= _scripts_of(unit.read_text(encoding="utf-8"))
    _refuse_absent([repo / x for x in out], repo)
    return sorted(out)


def order_path_closure(base: "Path | None" = None, scripts=()) -> list:
    """Every module of the package the order path — and the scripts given — can import, by its path
    under `openinterests/`; never entering a page renderer (`RENDERERS`)."""
    import ast
    base = Path(base) if base is not None else _PACKAGE
    _refuse_absent([base / r for r in (*ORDER_PATH, *RENDERERS)], base)
    _refuse_absent([Path(x) for x in scripts], base.parents[1])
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
    #: AT EVERY CALL, NOT ONLY WHEN THE LIST IS COMPUTED: a pinned file gone under a running trader is the same refusal
    _refuse_absent([p for _, p in files], repo)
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
    from . import network
    if standing(go):
        if go["network"] != network.TESTNET or network.current() != network.TESTNET:
            raise ExecutionRefusal("a standing authorization opens Testnet only — no order")
        if not isinstance(go["authorization"], str) or not go["authorization"].strip():
            raise ExecutionRefusal("the authorization names no authorization")
        if go["account"] != account:
            raise ExecutionRefusal("the authorization names another account than the trader's — no order")
        return go
    if not isinstance(go, dict) or set(go) != set(GO_FIELDS):
        raise ExecutionRefusal(
            f"the GO names {sorted(go) if isinstance(go, dict) else go!r} instead of "
            f"{sorted(GO_FIELDS)} or {sorted(STANDING_FIELDS)} — a field too many is an authority nobody read")
    #: THE GO NAMES THE CIRCUIT'S NETWORK (Mainnet readiness plan, M1): the one the units declare, never another
    if go["network"] != network.current():
        raise ExecutionRefusal(f"the GO names another network than the trader's ({network.current()}) — no order")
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


def standing(go) -> bool:
    """Is this Testnet's standing authorization (rather than a campaign's GO)?"""
    return isinstance(go, dict) and set(go) == set(STANDING_FIELDS)


def authority(go: dict) -> str:
    """The name the operator's disarming must carry: the campaign's, or the standing authorization's."""
    return go["authorization"] if standing(go) else go["campaign"]


def fingerprint(digest: dict) -> str:
    """One sha256 for the order path's digest, as journaled: the same files and contents, the same fingerprint."""
    return hashlib.sha256(json.dumps(digest, sort_keys=True).encode()).hexdigest()


def code_identity(repo: "Path | None" = None) -> dict:
    """The commit the code runs from, and why it is not that commit's code: `{"commit", "why"}`, `why` empty when the
    tracked files under `src/` and `scripts/` are the commit's. Unread is never a clean checkout."""
    import subprocess
    repo = repo or _PACKAGE.parents[1]

    def git(*args) -> str:
        return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, timeout=20,
                              check=True).stdout.strip()
    try:
        commit = git("rev-parse", "HEAD")
        changed = git("status", "--porcelain", "--untracked-files=no", "--", "src", "scripts")
    except (OSError, subprocess.SubprocessError) as exc:
        return {"commit": None, "why": f"the running commit could not be read ({type(exc).__name__})"}
    if changed:
        return {"commit": commit, "why": f"tracked files differ from the running commit ({changed.splitlines()[0]})"}
    return {"commit": commit, "why": ""}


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
