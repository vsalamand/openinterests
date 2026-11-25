"""THE ACCOUNT'S OWN FILES, UNDER ITS ADDRESS (beta Mainnet mandate rev. 3, §4.1; plan A2, lot L2).

Every file that belongs to one account — its Profile, its preparations and manual trades, the events of its trades, the
strategies it follows, its history as Hyperliquid keeps it, what Markets says of its positions — lives under
`<root>/<network>/accounts/<address>/` (`account_root`, the address lower-cased): never at the bare root, where two
accounts would write one file. The account is the one the request or the render names (`account`, a context variable,
lot L1), or the one a process without a request names at its entry — the trader its key's account, the others the
trader's (`configured`). None named: no personal file at all — `NoAccount`, an OSError, so every reader takes it for
unread (never for empty settings: no Profile, no size, no order) and every writer fails.

The trader's own state, journal and trades stay where they are (`trader.paths`), as do the common files — positioning,
the funding rates, the read budget, the listing, the strategies' recommendations and waits. The move from the bare
layout is one command run with the writers stopped (`scripts/machine/migrate_account_files.py`), never a start: a
process refuses to start while the bare layout holds any (`refuse_bare_layout`)."""
from __future__ import annotations

import json
import os
import re
from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path

ACCOUNTS = "accounts"
#: WHAT MARKETS SAYS OF THE ACCOUNT'S MARKETS, written by the minute's render, read by the desk and Ideas
MARKET_STATES = "markets-states.json"
#: THE ACCOUNT NAMED — its address and how many of the three risk settings are set (`ui.risk_incomplete`) —, each
#: thread's own and carried by the jobs a request starts (lot L1); unset, no account
_ACCOUNT: ContextVar = ContextVar("oi_account", default=(None, None))

#: THE BARE LAYOUT'S PERSONAL FILES AND WHERE EACH LIVES IN THE ACCOUNT'S FOLDER: (bare path under the root, `{net}`
#: the network; path under the account's folder). A glob moves each file it matches into that folder. The one list
#: the migration, the start's refusal and the tests read.
MOVES = (
    ("profile.json", "profile.json"), ("profile.json.lock", "profile.json.lock"),
    ("profile-account.json", "profile-account.json"),
    ("recommendations/manual", "recommendations/manual"),          # the manual trades, their drafts with them
    ("recommendations/*.events.jsonl", "recommendations"),          # what the account did with each record
    ("strategies/following.json", "strategies/following.json"),
    ("markets-states.json", "markets-states.json"),
    ("web-fills.json", "web-fills.json"), ("web-funding.json", "web-funding.json"),
    ("web-margin.json", "web-margin.json"),
    ("{net}/web-portfolio.json", "web-portfolio.json"), ("{net}/web-ledger.json", "web-ledger.json"),
    ("{net}/web-account-fills.json", "web-account-fills.json"), ("{net}/web-spot.json", "web-spot.json"),
    #: PORTFOLIO'S FUNDING PAGES, apart from the Journal's `web-funding.json` they were kept apart from
    ("{net}/web-funding.json", "portfolio/web-funding.json"),
)


class NoAccount(FileNotFoundError):
    """No account named: no personal file is read or written. A bug, never a missing file: a site that takes any
    error for « nothing » re-raises it (`unnamed_account`), and its every occurrence is said in the journal."""
    unnamed_account = True


class BareLayout(RuntimeError):
    """Personal files at the bare root: not moved yet, or written there by an old writer — no process reads them."""


@contextmanager
def account(address, risk_steps=None):
    """Within, the account named is `address` — in this thread and in the jobs it starts only; the former one after.
    `risk_steps` may be a function: then it is read with the account named, its own Profile counted."""
    token = _ACCOUNT.set((address, None))
    try:
        #: NO ADDRESS, NO PROFILE READ (Mainnet's first day, 2026-11-25: each visitor of a strategy's page logged « no
        #: account named for a personal file » at ERROR): a visitor's risk profile is unread, never asked
        if risk_steps is not None and address:
            _ACCOUNT.set((address, risk_steps() if callable(risk_steps) else risk_steps))
        yield
    finally:
        _ACCOUNT.reset(token)


def carried(fn):
    """`fn` AS SUBMITTED NOW, RUN LATER ON ANY THREAD (Codex review of 1651738e): a thread, a pool's worker, a queue's
    consumer starts with no account; this runs `fn` in a copy of the submitter's context, a fresh copy per call — a
    pool may run it on several threads at once."""
    import contextvars
    ctx = contextvars.copy_context()
    return lambda *a, **kw: ctx.copy().run(fn, *a, **kw)


def named() -> "str | None":
    return _ACCOUNT.get()[0]


#: A REQUEST IS BEING SERVED (plan A2, lot L3): its account is the one it named — none included, never the trader's
_SERVING: ContextVar = ContextVar("oi_serving", default=False)


@contextmanager
def serving(address):
    """WITHIN, A REQUEST IS SERVED FOR `address` — None when it names none (`account_of(request)`, lot L3)."""
    token = _SERVING.set(True)
    try:
        with account(address):
            yield
    finally:
        _SERVING.reset(token)


#: THE COMMON PAGES' PASS (plan A3, lot 2): served for nobody, in either mode
_COMMON: ContextVar = ContextVar("oi_common", default=False)


@contextmanager
def common():
    """WITHIN, THE COMMON PAGES ARE RENDERED (plan A3, lot 2): served for no account (`serving(None)`), in either mode."""
    token = _COMMON.set(True)
    try:
        with serving(None):
            yield
    finally:
        _COMMON.reset(token)


def nobody() -> bool:
    """A PAGE OR AN ANSWER FOR NOBODY (plan A3, lot 2): served for no account — the common pages' pass (`common`) in
    either mode, a visitor's request in « session » mode —: no personal file is asked, every account value is absent,
    never the trader's in its place. In « single » mode a request is the configured account's, as before."""
    if not _SERVING.get() or named() is not None:
        return False
    from openinterests.account import request
    return _COMMON.get() or request.mode() == request.SESSION


def signs(root) -> bool:
    """A REQUEST OF AN ACCOUNT TRADING BY ITS OWN SIGNATURE (trading plan §2; Testnet switch, live 2026-11-19), as the
    desk's switch says it (`web_decide.Desk._signed`): signed trading configured (`OI_TRADING`, checked at the desk's start
    by `orders.relay.network`), « session » mode, an account named, not the trader's — the trader's files in its folder
    (lot L2: its manual records, the minute's render's words) are never its state: a record the stopped trader never
    ended stays « under way » forever. Outside a request, and on the trader's own path, False: today's reads."""
    if not _SERVING.get() or not named() or not os.environ.get("OI_TRADING"):
        return False
    from openinterests.account import request
    return request.mode() == request.SESSION and not request.is_trader(named(), root)


def asking(root) -> "str | None":
    """THE ACCOUNT A PAGE OR AN ANSWER IS FOR: a request's own, None when it named none — never the trader's in its
    place; outside any request (the process's own calls), the account named, else the configured one."""
    if _SERVING.get():
        return named()
    return named() or configured(root)


def _unnamed(root, net) -> str:
    """NO ACCOUNT NAMED: no personal file (the one seam the test scenes replace, `tests/conftest.py`) — said at ERROR
    with where it was asked, so that no reader swallowing it hides it."""
    import logging
    logging.getLogger("openinterests.account").error("no account named for a personal file under %s", root,
                                                     stack_info=True)
    raise NoAccount("no account named: a personal file is read or written for the account a request, a render or a "
                    "process names only")


def account_root(root, address, net: "str | None" = None) -> Path:
    """THE ACCOUNT'S FOLDER: `<root>/<network>/accounts/<address lower-cased>/`."""
    if not address:
        raise NoAccount("no account address")
    from openinterests.execution import network
    return Path(root) / (net or network.current()) / ACCOUNTS / str(address).lower()


def mine(root, net: "str | None" = None) -> Path:
    """The folder of the account named now."""
    return account_root(root, named() or _unnamed(root, net), net)


def configured(root, net: "str | None" = None) -> "str | None":
    """THE ACCOUNT A PROCESS WITHOUT A REQUEST NAMES until the session names it (plan A2: A5): the trader's, as its state
    on the network says it; None before the trader ever wrote it."""
    from openinterests.execution import network
    try:
        return json.loads((Path(root) / (net or network.current()) / "state.json").read_text()).get("account") or None
    except (OSError, ValueError, AttributeError):
        return None


#: THE OPERATOR'S ACCOUNT, ONE SOURCE (plans A4 §5 and A6 lot 1): `<root>/operator.json`, `{"address": "0x…"}`, written
#: once by the deployment command
OPERATOR = "operator.json"
_ADDRESS = re.compile(r"0x[0-9a-fA-F]{40}")


def operator(root, net: "str | None" = None) -> "str | None":
    """THE OPERATOR'S ACCOUNT — whose catalogue and whose Telegram the notifier serves (beta Mainnet mandate rev. 3,
    §4.4): the address `<root>/operator.json` names, lower-cased. Without that file, the configured account in « single »
    mode (today's behaviour), none in « session » mode, where the trader's account is one account among others. A file
    there that names no address is a misconfiguration (`ValueError`), never read as none."""
    path = Path(root) / OPERATOR
    try:
        text = path.read_text()
    except FileNotFoundError:
        from openinterests.account import request
        return configured(root, net) if request.mode() == request.SINGLE else None
    except (OSError, UnicodeDecodeError) as exc:
        #: THERE BUT UNREAD (its rights, a folder in its place): a misconfiguration, never the trader in its place
        raise ValueError(f"{path} cannot be read: {exc.__class__.__name__}") from None
    try:
        address = json.loads(text).get("address")
    except (ValueError, AttributeError):
        address = None
    if not isinstance(address, str) or not _ADDRESS.fullmatch(address):
        raise ValueError(f"{path} names no account address")
    return address.lower()


def _has_data(p: Path) -> bool:
    return p.is_file() and p.stat().st_size > 0 or p.is_dir() and any(q.is_file() for q in p.rglob("*"))


def bare(root, net: "str | None" = None, *, data: bool = True) -> list:
    """The personal files and folders still at the bare layout — with data in them only, unless `data` is False:
    `[(bare path, path under the account's folder)]`."""
    from openinterests.execution import network
    net, out = net or network.current(), []
    for old, new in MOVES:
        for p in sorted(Path(root).glob(old.format(net=net))):
            if not data or _has_data(p):
                out.append((p, Path(new) / p.name if "*" in old else Path(new)))
    return out


def accounts_with_data(root, net: "str | None" = None) -> list:
    from openinterests.execution import network
    d = Path(root) / (net or network.current()) / ACCOUNTS
    return sorted(p for p in d.iterdir() if _has_data(p)) if d.is_dir() else []


def pending(root) -> Path:
    """AN INTERRUPTED MOVE'S MANIFEST, outside the live root, beside the backups: its planned moves, kept from before the
    first rename until after the last (`scripts/machine/migrate_account_files.py`)."""
    return Path(root).parent / "account-migration" / f"{Path(root).name}.pending.json"


def refuse_bare_layout(root, net: "str | None" = None) -> None:
    """A PROCESS REFUSES TO START WHILE THE BARE LAYOUT HOLDS DATA — both layouts at once (a move half done, an old
    writer run after it: which file is the account's is unknown), and the move forgotten: a process run then would read
    an empty Profile and write the account's first files, and the move would then meet both layouts."""
    if pending(root).is_file():
        raise BareLayout(f"a move of the account's files was interrupted ({pending(root)}): run "
                         "scripts/machine/migrate_account_files.py forward to finish it, or reverse to undo it")
    left, moved = bare(root, net), accounts_with_data(root, net)
    if left:
        raise BareLayout(f"personal files at the bare root ({', '.join(str(p) for p, _ in left[:3])})"
                         + (f" and under {', '.join(map(str, moved))}" if moved else "")
                         + ": run scripts/machine/migrate_account_files.py with the writers stopped")


@contextmanager
def acting(root, address=None):
    """A PROCESS WITHOUT A REQUEST NAMES ITS ACCOUNT (plan A2, lots L1–L2): `address`, else the trader's — after
    refusing to start on both layouts."""
    refuse_bare_layout(root)
    with account(address or configured(root)):
        yield
