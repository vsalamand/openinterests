"""WHO ASKS, PER REQUEST — beta Mainnet mandate (rev. 3) §4.1, §4.2, §11.1; plan A2, lot L3.

One seam, `ask(headers, root, kind)`: the account a request of the decisions service, of the strategy editor or of a
static account page acts for, and whether its route answers it. Two modes, the server's environment's (`MODE_ENV`):

- `single`, the default: the configured Testnet account — the trader's (`account_files.configured`). Today's behaviour
  for Vincent, no sign-in existing yet in the pages; nothing is refused.
- `session`: the session cookie of A5, resolved by its store (`sessions.account_of`); no cookie, an unknown, closed,
  paused or expired session: no account.

Never an address the page sends. Every route is of one kind: `MARKET` answers anyone (nothing of an account in it);
`OWN` a signed-in account, on its own files only; `TRADER` only the account whose trader the service drives and whose
store of strategies it is — no other account has one here until the beta's own (A3, A6).

NO TRADER (Testnet switch, lot B): `NO_TRADER_ENV` set to « 1 », in « session » mode only, says the trader's process is
stopped — no account is the trader's: its routes refused to every account, every account on the signed path, the one its
state names included. Unset, or « 0 »: the trader's account keeps today's path, byte for byte (mandate §6.7)."""
from __future__ import annotations

import os
from pathlib import Path

from . import sessions

#: THE MODE, the same variable for the desk, the editor and the dashboard's server (which imports nothing of ours)
MODE_ENV = "OI_ACCOUNT_MODE"
SINGLE, SESSION = "single", "session"
#: WHERE THE SESSIONS ARE KEPT: this variable, else beside the trader's root — never under an account's folder: a
#: session is how a request finds its account
STORE_ENV, STORE_FILE = "OI_SESSION_STORE", "account-sessions.json"
MARKET, OWN, TRADER = "market", "own", "trader"
#: NO ACCOUNT IS THE TRADER'S (Testnet switch, lot B): « 1 » on, unset or « 0 » off — set by the switch's deployment beside
#: `OI_ACCOUNT_MODE=session`, on the decisions service and the strategy editor, once the trader's process is stopped
NO_TRADER_ENV = "OI_NO_TRADER"
#: THE MODE THE DASHBOARD FORWARDS IN, said on every request it forwards (Codex adversarial review of 0e99963f): a
#: service in another mode refuses it, 409, before anything is read or written — never a « session » gate in front of a
#: « single » service that answers the configured account to whoever asks
MODE_HEADER = "X-OI-Account-Mode"
#: THE ACCOUNT A PAGE WAS DRAWN FOR, said by its requests (`ui.LIVE_JS`): compared with the session's, never believed
EXPECTED_HEADER = "X-OI-Account"


def mode() -> str:
    """`single` or `session`; any other value is refused — never read as one of them."""
    got = os.environ.get(MODE_ENV) or SINGLE
    if got not in (SINGLE, SESSION):
        raise ValueError(f"{MODE_ENV}={got!r}: {SINGLE} or {SESSION} only")
    #: NO TRADER IN « SINGLE » MODE, whose one account is the trader's: a misconfiguration, refused as a misspelling
    if _no_trader_said() and got != SESSION:
        raise ValueError(f"{NO_TRADER_ENV}=1 in {SESSION} mode only")
    return got


def _no_trader_said() -> bool:
    """`NO_TRADER_ENV` as said: « 1 » on, unset, empty or « 0 » off; any other value refused — never read as either."""
    got = os.environ.get(NO_TRADER_ENV) or "0"
    if got not in ("0", "1"):
        raise ValueError(f"{NO_TRADER_ENV}={got!r}: 1 or 0 only")
    return got == "1"


def no_trader() -> bool:
    """WHETHER NO ACCOUNT IS THE TRADER'S HERE (Testnet switch, lot B): said, in « session » mode."""
    return mode() == SESSION and _no_trader_said()


def store(root) -> sessions.SessionStore:
    return sessions.SessionStore(os.environ.get(STORE_ENV) or Path(root) / STORE_FILE)


def trader(root) -> "str | None":
    """The account whose trader and strategies this service holds, lower-cased — none without a trader (`no_trader`)."""
    if no_trader():
        return None
    from openinterests.research.momentum_breakout.account_files import configured
    got = configured(root)
    return got.lower() if isinstance(got, str) and got else None


def is_trader(who, root) -> bool:
    """Whether `who` is the account whose trader and strategies this service holds — always, in « single » mode; never
    without a trader (`no_trader`)."""
    return mode() == SINGLE or (isinstance(who, str) and who.lower() == trader(root))


def ask(headers, root, kind: str) -> "tuple[str | None, int | None]":
    """`(account, refusal)`: the account the request acts for — None, none — and None to serve it, 401 when no account
    signed in asks an account's route, 403 when another account than the trader's asks a trader's route, 409 when the
    request was forwarded in another mode than this service's, or comes from a page drawn for another account."""
    if kind not in (MARKET, OWN, TRADER):
        raise ValueError(f"no such kind of route: {kind!r}")
    from openinterests.research.momentum_breakout.account_files import configured
    said = headers.get(MODE_HEADER) if hasattr(headers, "get") else None
    if said is not None and said != mode():
        return None, 409
    if mode() == SINGLE:
        return configured(root), None
    #: THE COOKIE HEADERS AS SENT, ALL OF THEM (an `http.client` message is no mapping): two session cookies, nobody
    cookie = "; ".join(headers.get_all("Cookie") or ()) if hasattr(headers, "get_all") else headers
    who = sessions.account_of(cookie, store(root))
    if kind == MARKET:
        return who, None
    if who is None:
        return None, 401
    if kind == TRADER and not is_trader(who, root):
        return who, 403
    #: A PAGE DRAWN FOR ANOTHER ACCOUNT (plan A5, lot L3; Codex adversarial review of #1390): a tab left on A while
    #: another signed in as B would act under B's cookie — its requests say the account they were drawn for, a
    #: condition only, never an identity: another than the session's, refused
    said = headers.get(EXPECTED_HEADER) if hasattr(headers, "get") else None
    if said is not None and said.lower() != who:
        return who, 409
    return who, None
