"""Suite-wide guards.

NO TEST WRITES A PRODUCTION JOURNAL. The panel's token meter appends to
`data/metrics.jsonl`, and a test run put five kilobytes of fabricated
`product: "panel"` rows into it — invisible, because that file is
gitignored and lives only on the VPS in production. The redirect goes
through the environment, which every module object reads.

AND NO TEST REACHES THE NETWORK — voir `_the_network_is_sealed`. Même
raison, un cran plus loin : un garde posé fichier par fichier manque le
fichier jumeau.

The historical-manifest audit hook that used to live here (observed
dependency map of the historical validation, compared byte for byte at
session end) was removed on 2026-09-21 with the delivery-machine reform;
the historical validation itself left with the research engine on
2026-11-09.
"""
from __future__ import annotations

import urllib.request
from pathlib import Path

import pytest


@pytest.fixture
def r7(monkeypatch):
    """CAPITAL CONTRACT R7, THE REVISION BEFORE R8 (R8 in force since Vincent wrote it into the contract, 2026-11-29): a
    test of R7's rules — every order's stop mandatory, a position without a stop pausing new entries — sets the switch
    back (`orders.revision.CONTRACT`), so its refusals stay pinned should the contract ever return to them."""
    from openinterests.orders import revision
    monkeypatch.setattr(revision, "CONTRACT", "R7")


@pytest.fixture(autouse=True)
def _the_network_is_sealed(monkeypatch):
    """AUCUN TEST DE CETTE SUITE NE SORT SUR LE RÉSEAU.

    `urllib.request.urlopen` est la SORTIE UNIQUE du dépôt :
    `data/http.py` la résout à l'appel et tout adaptateur passe par lui
    (`hl_transport.py` et `notify/telegram.py` l'appellent directement,
    et de la même façon). La sceller ferme la CLASSE au lieu d'allonger
    une liste de noms.

    FAIL-CLOSED, SANS ÉCHAPPATOIRE. Aucun `marker` d'exemption : un test
    qui a besoin de données doit injecter un seam. L'erreur levée est une
    `OSError`, la forme exacte qu'un réseau mort produit.
    """
    def _no_network(*_a, **_k):
        raise OSError("network sealed in tests — inject a fetcher seam")

    monkeypatch.setattr(urllib.request, "urlopen", _no_network)
    #: AND THE ONE READER'S KEPT CONNECTIONS (2026-11-04, `network._post_kept`): no HTTPS connection either
    import http.client
    monkeypatch.setattr(http.client.HTTPSConnection, "connect", _no_network)


@pytest.fixture(autouse=True)
def _journals_are_scratch(tmp_path, monkeypatch):
    monkeypatch.setenv("OI_METRICS_PATH", str(tmp_path / "metrics.jsonl"))


@pytest.fixture(autouse=True)
def _the_circuit_is_testnet(monkeypatch):
    """THE SCENES TRADE ON TESTNET (Mainnet readiness plan, M1): production declares `OI_NETWORK` in each unit, without
    a default (`tests/test_units_declare_the_network.py`, with the `deploy/` change); the scenes are Testnet's. A test of
    Mainnet or of an unset network sets or removes it itself."""
    monkeypatch.setenv("OI_NETWORK", "testnet")


@pytest.fixture(autouse=True)
def _the_scenes_markets_are_quiet(request, monkeypatch):
    """THE SCENES' MARKETS ARE QUIET (Portfolio mandate rev. 3 §1.6): an order is sized on its asset's daily volatility,
    read from the kept Daily candles — a scene keeps none. Its markets move 0.0001 % a day, so the targeted daily move
    never binds and the sizes the scenes pinned stay, as their max risk never binds (`tests/profile_scene.py`). A test
    of the volatility sets its own on `profile._volatility`, or reads the candles (`@pytest.mark.real_volatility`)."""
    if request.node.get_closest_marker("real_volatility"):
        return
    from decimal import Decimal
    from openinterests.account import profile
    monkeypatch.setattr(profile, "_volatility", lambda root, coin, now_ms: Decimal("0.000001"))


#: THE SCENES' ACCOUNT (plan A2, lot L2): the account whose files a scene's helpers read and write when no request,
#: render or process names one — the Testnet double's (`tests/momentum_testnet_double.py`), the one its trader names
SCENE_ACCOUNT = "0x" + "c3" * 20


@pytest.fixture(autouse=True)
def _the_scenes_have_an_account(request, monkeypatch):
    """A SCENE'S PERSONAL FILES ARE ITS ACCOUNT'S (plan A2, lot L2): production names the account in each request, render
    and process (`account_files`), and none named reaches no personal file; a scene calls the helpers bare, so its files
    are the account its trader's state names — as the desk names it — or `SCENE_ACCOUNT`. A test of an unnamed account
    removes the seam (`@pytest.mark.real_account`)."""
    if request.node.get_closest_marker("real_account"):
        return
    from openinterests.account import files as account_files
    monkeypatch.setattr(account_files, "_unnamed",
                        lambda root, net: account_files.configured(root, net) or SCENE_ACCOUNT)


@pytest.fixture(autouse=True)
def _a_common_page_is_read_with_its_part_in_place(request):
    """A BROWSER TEST READS A COMMON PAGE AS ITS USER SEES IT (plan A3, lot 2): Markets, Search, Ideas and Library are
    everybody's bytes, their account's part put in place one round trip after the page — each navigation waits for it
    (`tests/part_wait.py`). A test of the wait itself reads the page as it opens (`@pytest.mark.part_unwaited`)."""
    if request.node.get_closest_marker("part_unwaited"):
        yield
        return
    from tests import part_wait
    with part_wait.patched():
        yield


def _drives_playwright(cache: dict, func) -> bool:
    if func not in cache:
        import inspect
        try:
            cache[func] = "playwright" in inspect.getsource(func)
        except (OSError, TypeError):
            cache[func] = False
    return cache[func]


#: HOW THE SDK FORM CONTRACT IS FOUND (CI budget, CADRAGE-r3 §2.1): the step « Verify the SDK form contract in its exact
#: environment » of tests.yml and of the proof (browser-nightly.yml) plays `-m sdk_contract` on the test files whose text
#: carries this — `grep -rlF --include='test_*.py' '<this>' tests`. Not on the whole tree: its collection was once
#: interrupted there by an import that environment lacks.
SDK_CONTRACT_SEARCH = "mark.sdk_contract"


def _found_by_the_sdk_search(path: Path, root: Path) -> bool:
    """Whether the step's search finds this file: a `test_*.py` under tests/ whose text carries the marker."""
    try:
        rel = path.resolve().relative_to(root.resolve())
    except ValueError:
        return False
    return (rel.parts[:1] == ("tests",) and path.name.startswith("test_") and path.suffix == ".py"
            and SDK_CONTRACT_SEARCH in path.read_text(encoding="utf-8", errors="replace"))


def _sdk_contract_outside_its_search(config, items) -> None:
    """A TEST MARKED `sdk_contract` THAT THE STEP WOULD NEVER PLAY STOPS EVERY SUITE (CADRAGE-r3 §2.1): its marker given
    another way (a helper's decorator, a hook) — every run excludes it from its own selection (`not sdk_contract`), and
    the step's search never finds its file. Read before any `-m` deselects it, whatever the selection."""
    root, seen, outside = Path(str(config.rootpath)), {}, []
    for item in items:
        if not item.get_closest_marker("sdk_contract"):
            continue
        path = Path(str(getattr(item, "fspath", "")))
        if path not in seen:
            seen[path] = _found_by_the_sdk_search(path, root)
        if not seen[path]:
            outside.append(item.nodeid)
    if outside:
        pytest.exit("sdk_contract on tests the SDK step's search never finds (their file must carry "
                    f"`{SDK_CONTRACT_SEARCH}`): " + ", ".join(outside[:10]), returncode=pytest.ExitCode.USAGE_ERROR)


#: THE TESTS IN QUARANTINE (the lighter delivery circuit, Vincent 2026-12-15): one line each, `<YYYY-MM-DD> <node id>`,
#: the day it entered; out of every run for 14 days, then played again (review 1 of the circuit: a quarantine that never
#: ends is a test removed). A line without a date is played.
QUARANTINE = Path(__file__).resolve().parent / "quarantine.txt"
QUARANTINE_DAYS = 14


def quarantine_lines(path: Path = QUARANTINE, today=None) -> tuple:
    """`(held, expired)`: the node ids out of the runs today, and those whose 14 days are over or that carry no date."""
    import datetime as dt
    import re
    today = today or dt.datetime.now(dt.timezone.utc).date()
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return [], []
    held, expired = [], []
    for x in lines:
        x = x.strip()
        if not x or x.startswith("#"):
            continue
        m = re.match(r"(\d{4}-\d\d-\d\d)\s+(\S+)$", x)
        try:
            day = dt.date.fromisoformat(m.group(1)) if m else None
        except ValueError:
            day = None
        if day is not None and 0 <= (today - day).days <= QUARANTINE_DAYS:
            held.append(m.group(2))
        else:
            expired.append(m.group(2) if m else x)
    return held, expired


def quarantined(path: Path = QUARANTINE, today=None) -> list:
    return quarantine_lines(path, today)[0]


#: NEVER IN QUARANTINE (review 1 of the circuit, 2026-12-15: the former rule matched a test's path against the capital
#: list's src/ lines, and never fired): the harness rules, and a test file that DIRECTLY imports a module the capital
#: list names or a guardrail script, or names one in a string (`_load("deliver.py")`), read from its syntax tree.
#: Direct imports only (Vincent, 2026-12-15, on the scope of the fast lane: « Non, je préfère que ça couvre plus de
#: choses, l'avoir rapide. J'accepte le risque. »)
NEVER_QUARANTINED = {"test_harness_rules.py"}       # by file name: a path here reads as a file the mutation tree must carry
ROOT_DIR = Path(__file__).resolve().parents[1]
CAPITAL_LIST = ROOT_DIR / "deploy" / "capital-paths.txt"


def _in_list(path: str, listed: list) -> bool:
    """The rule of `inside_list` in deploy/mainnet-env.sh: a line ending in `/` a folder, `*` crossing `/`."""
    import fnmatch
    return any(fnmatch.fnmatchcase(path, e + "*" if e.endswith("/") else e) for e in listed)


def _imported_files(source: str, path: str) -> set:
    """The repository files a test imports directly (`openinterests.x.y` under src/, a bare module under scripts/), or
    names in a string ending in `.py` or `.sh`. Raises SyntaxError."""
    import ast
    names, out = set(), set()
    for node in ast.walk(ast.parse(source, filename=path)):
        if isinstance(node, ast.Import):
            names |= {a.name for a in node.names}
        elif isinstance(node, ast.ImportFrom) and not node.level and node.module:
            names |= {node.module} | {f"{node.module}.{a.name}" for a in node.names if a.name != "*"}
        elif isinstance(node, ast.Constant) and isinstance(node.value, str) and node.value.endswith((".py", ".sh")) \
                and "\n" not in node.value and len(node.value) < 200:
            out |= {node.value, f"scripts/{node.value}"}
    for m in names:
        rel = m.replace(".", "/")
        out |= ({f"src/{rel}.py", f"src/{rel}/__init__.py"} if m.split(".")[0] == "openinterests"
                else {f"{rel}.py", f"scripts/{rel}.py"})
    return out


def never_quarantined(held, capital: Path = CAPITAL_LIST, root: Path = ROOT_DIR) -> set:
    """The node ids of `held` whose file may never leave a run. The list or the guardrails unread: every one; a test
    file that does not parse: held too."""
    import importlib.util
    try:
        listed = [x.strip() for x in capital.read_text(encoding="utf-8").splitlines()
                  if x.strip() and not x.strip().startswith("#")]
        #: THE NAME IN PIECES: written whole, the CI selection would tie the script to every test (ci_select's needles)
        spec = importlib.util.spec_from_file_location("_quarantine_gate", ROOT_DIR / "scripts" / ("pr_" + "says.py"))
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        gate = set(mod.GATE)
    except Exception:                                   # noqa: BLE001 — fails closed
        return set(held)
    if not listed:
        return set(held)
    out, seen = set(), {}
    for node in held:
        path = node.split("::", 1)[0]
        if path not in seen:
            try:
                source = (root / path).read_text(encoding="utf-8")
            except OSError:
                seen[path] = False                      # no such file: nothing of it runs, nothing to hold
            else:
                try:
                    files = _imported_files(source, path)
                except (SyntaxError, ValueError):
                    files = None
                seen[path] = (Path(path).name in NEVER_QUARANTINED or files is None
                              or any(f in gate or _in_list(f, listed) for f in files))
        if seen[path]:
            out.add(node)
    return out


def _out_of_quarantine(config, items) -> None:
    """A FLAKY TEST NEVER STOPS A DELIVERY: the node ids of tests/quarantine.txt are deselected from every run, the full
    proof's collection and its parts alike, so its verification counts the same tests, for 14 days from the date of
    its line; `OI_QUARANTINE=play` keeps them."""
    import os
    held = set(quarantined())
    never = never_quarantined(held)
    if never:
        pytest.exit("tests/quarantine.txt holds tests that are never quarantined (tests/test_harness_rules.py, or a "
                    "test that imports or names a capital module of deploy/capital-paths.txt or a guardrail script): "
                    + ", ".join(sorted(never)),
                    returncode=pytest.ExitCode.USAGE_ERROR)
    if not held or os.environ.get("OI_QUARANTINE") == "play":
        return
    out = [i for i in items if i.nodeid in held]
    if out:
        config.hook.pytest_deselected(items=out)
        items[:] = [i for i in items if i.nodeid not in held]


def pytest_collection_modifyitems(config, items):
    """EVERY BROWSER TEST NAMED (`browser`), FOR THE NIGHTLY LANE (Vincent, 2026-11-15: « la voie nocturne des 428 tests
    navigateur […] Aucun échec ne doit être masqué par une exclusion large »): a test whose own body or one of whose
    fixtures drives Playwright — the shared `browser` fixture, a page fixture, a Chromium it launches itself. Read from the
    code, never from a list; a unit test beside them in the same module is not one. AND NO SDK CONTRACT OUTSIDE ITS
    STEP'S SEARCH (`_sdk_contract_outside_its_search`). AND NO TEST IN QUARANTINE (`_out_of_quarantine`)."""
    _sdk_contract_outside_its_search(config, items)
    _out_of_quarantine(config, items)
    cache: dict = {}
    modules: dict = {}
    for item in items:
        #: AND EVERY TEST OF A MODULE THAT DRIVES PLAYWRIGHT ITSELF (a helper that is no fixture launches it): a few unit
        #: tests ride along at night, never a browser test left out
        path = str(getattr(item, "fspath", ""))
        if path not in modules:
            try:
                modules[path] = "playwright" in Path(path).read_text(encoding="utf-8")
            except OSError:
                modules[path] = False
        #: AND EVERY `render` TEST — « launches a real headless browser » by its own definition (one did through
        #: another module's helper, the only launch the audit of 2026-11-15 found outside the code's reading)
        render = item.get_closest_marker("render") is not None
        func = getattr(item, "function", None)
        defs = getattr(getattr(item, "_fixtureinfo", None), "name2fixturedefs", None) or {}
        drives = (func is not None and _drives_playwright(cache, func)) or any(
            _drives_playwright(cache, d.func) for ds in defs.values() for d in ds
            if d.argname != "_browsers_never_reach_hyperliquid")       # every test's guard, never a browser of its own
        if modules[path] or render or drives:
            item.add_marker(pytest.mark.browser)
        #: A TEST THAT DRIVES A BROWSER ITSELF (`drives_browser`: its code or a fixture, or a `render` or `journey` test),
        #: never one riding along in its module: what `scripts/local_tests.py` may sample, every other test run there
        if render or drives or item.get_closest_marker("journey") is not None:
            item.add_marker(pytest.mark.drives_browser)


#: A WAITED-FOR EXPRESSION AS PLAYWRIGHT POLLS IT: a bare one by `eval` at each poll — which the pages that sign refuse,
#: their content policy enforced (trading plan, lot L6) —, a function evaluated once. Bare ones are waited for as an arrow
#: function; anything that may already be one is left as written (wrapped, it would be truthy at once)
_FUNCTION_LIKE = r"\s*\(*\s*(async\s+)?(function\b|\([^()]*\)\s*=>|[\w$]+\s*=>)"


def _waits_without_eval():
    import re
    try:
        from playwright.sync_api import Frame, Page
    except ImportError:
        return

    def wrap(wait):
        def wait_for_function(self, expression, *args, **kwargs):
            if isinstance(expression, str) and not re.match(_FUNCTION_LIKE, expression):
                expression = f"() => ({expression})"
            elif isinstance(expression, str) and not args and "arg" not in kwargs:
                #: A FUNCTION CALLED WITHIN AN EXPRESSION (`PLACE + "() && …"`, scene S-A's integration of L5 and L6):
                #: function-like at its start, an expression whole — waited for as one, a function called once
                expression = f"() => {{ const v = ({expression}); return typeof v === 'function' ? v() : v; }}"
            return wait(self, expression, *args, **kwargs)
        return wait_for_function
    for cls in (Frame, Page):
        cls.wait_for_function = wrap(cls.wait_for_function)


_waits_without_eval()


#: HOW OFTEN A TEST'S SERVER LOOKS FOR ITS STOP, in seconds (lot C, measured on #1634's first pass, 2026-12-06: 340 s of
#: 597 s were teardowns — `socketserver`'s loop looks every half second by default and `shutdown()` waits for that look,
#: 477 teardowns of half a second and 99 of a whole one). The loop is the standard library's, served as before; only the
#: wait before a stop is seen changes. An interval a caller names is kept (`tests/test_servers_stop_at_once.py`)
SERVER_POLL = 0.02


def _servers_stop_when_asked():
    import socketserver
    serve = socketserver.BaseServer.serve_forever

    def serve_forever(self, poll_interval=None):
        return serve(self, SERVER_POLL if poll_interval is None else poll_interval)
    socketserver.BaseServer.serve_forever = serve_forever


_servers_stop_when_asked()


#: A JOURNEY NEVER READS HYPERLIQUID ITSELF (PR #1436's CI, 2026-11-19: `test_the_close_review_estimates_its_net_…`
#: failed twice — the scene's mark 10.6 overwritten by Testnet's real AVAX ≈ 7.03). Tests abort outside HTTP with
#: `page.route`, but a WebSocket is not a request a route sees: the live price stream (`ui.py` `stream`, per dex since
#: lot H3) reached `wss://api.hyperliquid*.xyz` from CI. Every Chromium the suite launches resolves Hyperliquid's hosts
#: to nothing; a test that serves Hyperliquid itself (`page.route`, `route_web_socket`) is answered before any lookup.
_NO_HYPERLIQUID = ("--host-resolver-rules=MAP api.hyperliquid.xyz ~NOTFOUND, MAP api.hyperliquid-testnet.xyz ~NOTFOUND, "
                   "MAP api-ui.hyperliquid.xyz ~NOTFOUND, MAP api-ui.hyperliquid-testnet.xyz ~NOTFOUND")


@pytest.fixture(autouse=True, scope="session")
def _browsers_never_reach_hyperliquid():
    try:
        from playwright.sync_api import BrowserType
    except ImportError:
        yield
        return
    launch = BrowserType.launch

    def hermetic(self, *a, **k):
        k["args"] = [*(k.get("args") or ()), _NO_HYPERLIQUID]
        return launch(self, *a, **k)
    BrowserType.launch = hermetic
    try:
        yield
    finally:
        BrowserType.launch = launch


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    """A JOURNEY THAT FAILS SAYS WHERE EVERY THREAD OF ITS PROCESS STANDS (lot L2, 2026-11-20: three journeys timed out
    on CI, each a page or a view that never answered, none reproduced on the Mac): its report carries each thread's
    stack — the test server's included — at the failure, so that a request waiting on a lock is seen, never guessed."""
    outcome = yield
    rep = outcome.get_result()
    if rep.when == "call" and rep.failed and item.get_closest_marker("journey"):
        import sys
        import threading
        import traceback
        names = {t.ident: t.name for t in threading.enumerate()}
        text = "\n".join(f"--- thread {names.get(ident, ident)}\n" + "".join(traceback.format_stack(frame))
                         for ident, frame in sys._current_frames().items())
        rep.sections.append(("threads at the failure", text))
