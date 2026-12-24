"""DECIDING ON THE WEB — Approve, Confirm and Reject on the plan's page (Vincent, 2026-10-04).

« Je veux Approve, Confirm et Reject directement sur le web. Telegram demeure
une autre interface sur la même décision. Garde les deux appuis explicites,
l'état partagé, l'absence de double ordre et les verrous de campagne. Le
Mainnet reste hors de ce mandat. »

- ONE DECISION, TWO INTERFACES. A web press IS a press of the approval
  service's own responder (`Repondeur.repondre`), under the service's lock,
  on the plan's Telegram card — opened silently first if it was not. The same
  two presses (Approve, then Confirm), the same registries, the same
  refusals; the Telegram card follows every web press, and a press begun on
  one interface can be finished on the other.
- NO DOUBLE ORDER. The decision is written once (`decisions.jsonl`); the
  trader alone consumes it and sends one order per approved intention; the
  campaign's GO and breaker stay its locks. Nothing here sends an order.
- ONE WEB, THE SAME EVERYWHERE (Vincent, 2026-10-05): the Mac and the phone
  decide alike, with no sign-in — the dashboard is reached through Vincent's
  own tunnel; accounts come with a production deployment. Every press carries
  a header a foreign page cannot add without a preflight this API never
  answers. (`/web` and its pairing, 2026-10-04, decide nothing any more; they
  leave the approval service at its next change, which reopens the GO.)
- DECIDING AGAIN (Vincent, 2026-10-05, frozen UX D4a): a plan rejected, or
  approved but never executed, still valid, is proposed again by ONE press
  (`again`): a request beside the decisions, which the notifier turns into a
  new proposal under a new number within a minute. Nothing is decided by
  it; the new card is decided by the same two presses.
- CLOSE POSITION (Vincent, 2026-10-05, frozen UX D3): two presses here —
  Close position, then Confirm close within a minute — write ONE durable
  request (`trader.CLOSES`, beside the decisions); the trader reads it once
  and sells what Testnet holds. Nothing here sends an order; a request
  already being carried out is never written twice, and the page says
  « Closed » only once the trader read the position flat.
- MAINNET IS OUT. A proposal that is not a Testnet order (a recommendation)
  is never approvable here; its page says why no order can be sent.

The HTTP side (`serve`) listens on 127.0.0.1 only; the dashboard's own
server forwards `/api/` to it (`scripts/machine/dashboard_server.py`).
"""
from __future__ import annotations

import gzip
import hashlib
import json
import logging
import os
import secrets
import sys
import threading
import time
import uuid
from contextlib import contextmanager, nullcontext, suppress
from decimal import Decimal, InvalidOperation
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, urlparse

from openinterests.account.routes import ME_PATH, POSTS as ACCOUNT_POSTS
from openinterests.orders.relay import AGENT_PATH, GETS as ORDER_GETS, NOSTOP_PATH, POSTS as ORDER_POSTS, PREPARED_PATH
from openinterests.orders.relay import NotShown
from openinterests.orders.relay import REGISTER_PATH as ORDER_REGISTER_PATH
from openinterests.account import files as account_files
from openinterests.account.files import mine
#: A REQUEST FROM THIS MACHINE ITSELF — the one rule of every operator's switch
from openinterests.account.limits import from_machine


def _said() -> str:
    """« Testnet » or « Mainnet »: the circuit's network, as the pages and the messages say it (Mainnet readiness
    plan, M1)."""
    from openinterests.execution import network
    return network.label(network.current())


def _shown() -> "str | None":
    """« Testnet » on Testnet, None on Mainnet: Mainnet is never named (Vincent, 2026-10-19)."""
    from openinterests.execution import network
    return network.shown()


def _where() -> str:
    """Where an order goes, in a sentence: « Testnet », or « Hyperliquid » on Mainnet."""
    from openinterests.execution import network
    return network.where()


def _pre() -> str:
    """« Testnet » before a noun on Testnet, nothing on Mainnet."""
    from openinterests.execution import network
    return network.prefix()

log = logging.getLogger(__name__)
D = Decimal

HEADER = "X-OI-Decide"
SESSION_DAYS = 30
CODE_S = 600
SESSIONS = "web-sessions.json"
GESTURES = {"approve": "a", "confirm": "c", "reject": "r"}
AGAIN_GESTURE = "again"
#: THE CLOSE'S TWO PRESSES, and the press that withdraws the first.
CLOSE_GESTURES = ("close", "close_confirm", "close_keep")
#: THE GESTURES ON A POSITION (swing trader experience mandate, lot 4): a first press shows the sheet's figures, its
#: Confirm within a minute asks the trader (`moves.REQUESTS`), Keep sends nothing
MOVE_GESTURES = ("move_stop", "move_target", "reduce", "move_confirm", "move_keep")
#: CANCEL (Mainnet readiness plan, M3, lot P4): one press revokes a prepared entry — before its trigger nothing is
#: sent; an order resting is cancelled by the trader, verified (`recommendations.revoke`)
CANCEL_GESTURE = "cancel"
#: WATCHING'S ONE GESTURE (Builder cadrage 42, § 1): the Setup no longer watched, never entered
DISMISS_GESTURE = "dismiss"
#: THE ENTRY SHEET OF THE TRADE PAGE (M3, lot P4): this trade's price, within the plan — its figures shown, then used
#: `entry_choose`: the entry chosen at the trade, Market or a limit (Builder cadrage 42)
ENTRY_GESTURES = ("entry_price", "entry_use", "entry_choose")
MOVE_KINDS = {"move_stop": "stop", "move_target": "target", "reduce": "reduce"}
CLOSE_CONFIRM_S = 60
#: THE ALLOCATED CAPITAL'S ONE WRITE (Profile › Capital and risk), behind the same header
ALLOCATED_PATH, RISK_PATH = "/api/profile/allocated", "/api/profile/risk"
#: THE TOLERATED DRAWDOWN (Portfolio mandate rev. 3 §1.5), Set my risk's second question
DRAWDOWN_PATH = "/api/profile/drawdown"
#: THE TWO DAY LIMITS (epic-spotting-notifications, S3): the daily loss limit and trades per day, each change appended
LIMITS_PATH = "/api/profile/limits"
#: THE PROFILE'S STYLE (epic-pre-order-review S5, PO-REQ-82): Swing or Intraday, from Portfolio › Risk's « Style » sheet
STYLE_PATH = "/api/profile/style"
NOTIFICATIONS_PATH = "/api/profile/notifications"
#: THE WATCHLIST ALERTS SWITCH (epic-spotting-notifications, story 7.4, SP-REQ-51): On or Off, the account's own
ALERTS_PATH = "/api/profile/alerts"
#: MARKETS' COLUMNS, kept on the server (manual trade process mandate, revision 6, §0quinquies.5)
COLUMNS_PATH = "/api/markets/columns"
#: MARKETS' GLOBAL FILTERS (lot L1): the scope, kept apart from the columns
SCOPE_PATH = "/api/markets/scope"
#: THE ACCOUNT'S WATCHLIST (framing 90, lot 2): read by the Home, written by an asset page's star
WATCHLIST_PATH = "/api/watchlist"


def _not_saved() -> tuple:
    """A SETTING NOT WRITTEN OVER A PROFILE THAT IS NOT READ (framing 90, lot 2; second adversarial pass on bfdb43a3,
    R1): the capital, the risk, the drawdown, Notifications, Markets and the star alike — never the read's own words."""
    return 503, {"ok": False, "say": "Not saved"}


def _watchlist(root) -> dict:
    """The account's watchlist as the star and the Home read it (`watchlist.load`)."""
    from openinterests.app import watchlist
    return watchlist.load(root)
#: AN ASSET'S PAGE (manual trade process mandate, revision 6, §0quinquies.7 and .8, lot 2): its state, its preparation
ASSET_PATH, PREPARE_PATH, WARM_PATH = "/api/asset", "/api/asset/prepare", "/api/warm"
#: AN ASSET PAGE'S MARKET DATA SERIES, READ AFTER ITS CHART (framing 88, lot 2): the open interest over a period
PANE_PATH = "/api/asset/pane"
#: AN ASSET'S PANES UNDER ITS CHART, PER CANDLE AT THE CHART'S UNIT (framing 88, lot 5): its open interest and its funding
SERIES_PATH = "/api/asset/series"
#: AN ASSET'S OPEN INTEREST BY PRICE AND ITS LIQUIDATION LEVELS (framing 106, lot 7): read after its chart, from the
#: documents the pull keeps (`oi_levels.page`), for anyone
LEVELS_PATH = "/api/asset/levels"
#: THE HOME'S OPEN INTEREST, TOTAL, CRYPTO, TRADFI AND BTC IN DOLLARS PER HOUR (framing 90, lot 3): read from the files the
#: capture keeps (`home_oi`), for anyone
HOME_OI_PATH = "/api/home/oi"
#: THE HOME'S ACCOUNT PART (framing 90, lot 4): its watchlist on its own period and its Markets cards at its setting —
#: an account's own; A VISITOR'S MARKETS CARDS AT ANOTHER PERIOD, the product's setting — anyone's
HOME_PART_PATH, HOME_MARKETS_PATH = "/api/home/part", "/api/home/markets"
#: USAGE COUNTED PER ACCOUNT (framing 93-markets-levels, lot 5; `app/usage.py`): the account's own, a visitor refused
USAGE_PATH = "/api/usage"
#: A PROFILE NAMED BY THE USER (history report S3, HR-REQ-59): the account's own names file, a visitor refused
HISTORY_NAME_PATH = "/api/history/name"
#: THE GREEN DOT ON « PORTFOLIO » (history report S5, HR-REQ-100 to HR-REQ-104): read by every page with the bars (GET),
#: cleared by the Portfolio tab and « Last month » (POST) — the account's own, a visitor refused
HISTORY_DOT_PATH = "/api/history/dot"
#: THE LONG / SHORT POSITION TOOL'S SIZE (framing 88, lot 4, B1): the ticket's own at the tool's three prices, nothing
#: written
TOOL_PATH = "/api/asset/tool"
#: THE PRE-ORDER REVIEW OF THE TICKET AS THE SERVER KEPT IT (epic-pre-order-review, S1.4; AD-33, AD-34, AD-43): the
#: account's own, computed with no read and under no lock of the desk, recorded in the account's folder; « Place order »
#: neither calls nor waits for it
REVIEW_PATH = "/api/asset/review"
#: A REVIEW'S REASONS (contract `review_request.why`): a change drawn, the same state still shown 3 s later, a pending
#: review asked again
REVIEW_WHY = ("change", "held", "ready")
#: THE TICKET FILLED FROM A LIVE EVENT (epic-spotting-notifications, story 7.3; AD-16, contract `ticket_fill`): one press
#: sets the ticket's stop and target for its own side, through its one save path (`Desk.prepare`) — never an order
SPOTTING_FILL_PATH = "/api/asset/spotting-fill"
#: THE REVIEW'S OWN LEAF LOCK, the press's never (its worker's start, each account's lock of its record)
_PREORDER_START = threading.Lock()
#: THE BOOKS' BUILD (S5.4, `Desk._books`): a leaf lock held only while the object is built, nothing called under it
_BOOKS_START = threading.Lock()
#: ITS « PREPARE » REFUSED: a position or an order on the asset (A3, B5)
OPEN_ON_ASSET = "A position or an order is open on this market"

#: AN ASSET PAGE'S SERVER TIME BY PHASE, ON DEMAND (Vincent, 2026-11-15: « diagnostic ciblé du temps serveur restant :
#: lectures et décompression, appels Testnet, rendu et attente du verrou »): wall times in ms for a request asked
#: `timing=1` — the profiler overstated a phase about three times —, nothing measured otherwise
from contextvars import ContextVar as _CV
_LAPS: "_CV[dict | None]" = _CV("oi_laps", default=None)
#: THE SIDE OF THE IDEA THE PAGE WAS OPENED FROM (Vincent, 2026-11-21: « Oui sur un ticket vierge, sans écraser une
#: préparation »): read by `_preparation` alone, for a ticket with nothing saved — set by the page and its view only
_IDEA_SIDE: "_CV[str | None]" = _CV("oi_idea_side", default=None)


#: THE ALERT THE PAGE WAS OPENED FROM (`?spot=<event_id>`, sixteen hex digits; story 7.3, SP-REQ-15, SP-REQ-33): read by
#: the event card alone, never a value of the event — the record is read by its id (AD-7)
_SPOT: "_CV[str | None]" = _CV("oi_spot", default=None)


@contextmanager
def spot_link(event_id):
    """Within, the page's alert is `event_id` when it is one (sixteen hex digits), else none."""
    import re
    ok = isinstance(event_id, str) and re.fullmatch(r"[0-9a-f]{16}", event_id)
    token = _SPOT.set(event_id if ok else None)
    try:
        yield
    finally:
        _SPOT.reset(token)


@contextmanager
def idea_side(idea: "dict | None"):
    """Within, a blank ticket takes `idea`'s side; None, the desk's default."""
    token = _IDEA_SIDE.set((idea or {}).get("direction") if (idea or {}).get("direction") in ("long", "short") else None)
    try:
        yield
    finally:
        _IDEA_SIDE.reset(token)


@contextmanager
def laps():
    """The phases timed while it holds: `{phase: ms}`."""
    got: dict = {}
    token = _LAPS.set(got)
    try:
        yield got
    finally:
        _LAPS.reset(token)


@contextmanager
def _lap(name: str):
    got = _LAPS.get()
    if got is None:
        yield
        return
    t = time.perf_counter()
    try:
        yield
    finally:
        got[name] = round(got.get(name, 0) + (time.perf_counter() - t) * 1000, 1)


def asset_page_facts_path() -> str:
    """Where an asset's pane reads the rest of Markets' facts (`asset_page.FACTS_PATH`)."""
    from .asset_page import FACTS_PATH
    return FACTS_PATH
#: LEAVING AN ASSET'S PAGE (Vincent's test, 2026-11-08): its preparation dropped
LEAVE_PATH = "/api/asset/leave"
#: WHERE A MOVE STANDS (manual trade mandate §0decies, M3/M7): the page follows its request until the exchange holds it
MOVE_STATUS_PATH = "/api/move_status"
#: AN ORDER ON THE BOOK MODIFIED (manual trade mandate §0decies, lot B3): its size at a price, the change, where it stands
MODIFY_PREVIEW_PATH = "/api/modify_preview"
MODIFY_ORDER_PATH = "/api/modify_order"
MODIFY_STATUS_PATH = "/api/modify_status"
ASSET_VIEW_PATH = "/api/asset/view"
#: A STRATEGY'S PLAN NOT ENGAGED YET: proposed, watched, not proposed or not executed — not presented on its asset's page
STRATEGY_PROPOSALS = ("to_decide", "recommendation", "watching", "not_proposed", "not_executed")
ASSET_PAGE_PATH, APPROVE_ASSET_PATH, CANCEL_ASSET_PATH = "/api/page/asset", "/api/asset/approve", "/api/asset/cancel"
#: RISK AND SET MY RISK RENDERED NOW, AND THE PROFILE'S STEPS (Vincent, 2026-11-10: the Profile saved shows at once)
RISK_PAGE_PATH, STEPS_PATH = "/api/page/risk", "/api/profile/steps"
#: THE PANELS OF A MANUAL TRADE STILL A PREPARATION — before Confirm (mandate §1.4: « Préparation : Cancel ; Confirm »)
_PREPARING = ("to_decide", "confirming", "not_proposed")
#: ONE PRESS SENDS THE FIGURES SHOWN (§0octies): the block's quote, named
PLACE_ASSET_PATH = "/api/asset/place"
#: WHAT MARKETS SAYS OF EACH MARKET, written by the minute's render for the asset's page (`pages.render_live`)
MARKET_STATES = account_files.MARKET_STATES              # the account's (plan A2, lot L2)
STATE_PATH = "/api/state"
#: WHETHER THE MINUTE'S PAGES OF AN ACCOUNT ARE THIS REQUEST'S (plan A2, lot L3): the dashboard asks it before serving
#: Portfolio, the Journal, a trade's page — rendered for the trader's account — in « session » mode
PAGES_PATH = "/api/account/pages"
#: PORTFOLIO AND ITS TRADE JOURNAL RENDERED NOW FOR THE REQUEST'S ACCOUNT, AND A TRADE PAGE'S ADDRESS (Testnet switch, lot
#: P2; amendment 3.3 point 5): what the dashboard asks for any other account than the trader's (`portfolio_page`)
ACCOUNT_PAGE_PATH = "/api/page/account"
#: THE ACCOUNT'S PART OF A COMMON PAGE (plan A3, lot 1): its chip, its risk steps, Markets' setting and words, its ideas
#: taken, its follows, its own strategies — one request, the files the minute's render reads, no network read
PART_PATH = "/api/account/part"
#: A PAGE'S ROUTES, THE SERVER'S READS OUTSIDE ANY GESTURE (Vincent's objection to #1445, O1): within the pages' share of
#: the minute (`orders.budget.background`), never the entries' nor the exits'
PAGE_ROUTES = (ASSET_PAGE_PATH, ASSET_VIEW_PATH, PREPARE_PATH, WARM_PATH, PANE_PATH, SERIES_PATH, LEVELS_PATH, TOOL_PATH,
               "/api/orders/nostop", REVIEW_PATH, SPOTTING_FILL_PATH)
#: A SIGNED ASSET PAGE OPEN (framing 67, « Recommandation » 2): a signed session's request on an asset's page, its view or
#: its preparation says so (`budget.Budget.present`) — on Testnet the background then reads at its lower level, so that an
#: entry's whole reservation fits beside it. A visitor's never
PRESENT_ROUTES = (ASSET_PAGE_PATH, ASSET_VIEW_PATH, PREPARE_PATH)
#: A PREPARATION NOT READ FOR WANT OF THE PAGES' SHARE: its page asks its view this many seconds later (`_pressed`)
PREPARE_WAIT_S = 1
#: EVERY PRESS ON A PLAN'S PAGE, AT /api/<press>
PRESSES = (*GESTURES, AGAIN_GESTURE, *CLOSE_GESTURES, *MOVE_GESTURES, CANCEL_GESTURE, DISMISS_GESTURE, *ENTRY_GESTURES)


def _routes() -> dict:
    """EVERY ROUTE OF THE DESK AND WHOM IT ANSWERS (plan A2, lot L3; `openinterests.account.request`): the market's
    facts anyone; the Profile, Markets' setting, Risk, an asset's Markets column and the reads kept warm a signed-in
    account, on its own files; every page, view and press of a trade only the account whose trader this service drives.
    A route this table does not name is not found."""
    from openinterests.account.request import MARKET, OWN, TRADER
    #: AN ASSET'S PAGE IS THE MARKET'S, FOR ANYONE (plan A3, lot 3): its account's part the view's (`ASSET_VIEW_PATH`)
    get = {**dict.fromkeys((ASSET_PATH, STATE_PATH, PAGES_PATH), TRADER), ASSET_PAGE_PATH: MARKET, ASSET_VIEW_PATH: OWN,
           **dict.fromkeys((RISK_PAGE_PATH, STEPS_PATH, COLUMNS_PATH, PART_PATH, WATCHLIST_PATH), OWN),
           HOME_PART_PATH: OWN, HOME_MARKETS_PATH: MARKET, HISTORY_DOT_PATH: OWN,
           #: AN ASSET'S MARKETS COLUMN, A VISITOR'S TOO (Vincent, 2026-11-20: « il n'y a pas de markets dans la colonne
           #: de gauche de l'actif » — nobody's page asked it and was refused, 401): at the product's setting for nobody
           PANE_PATH: MARKET, SERIES_PATH: MARKET, LEVELS_PATH: MARKET, HOME_OI_PATH: MARKET,
           #: THE PRICES KEPT WARM ARE THE MARKET'S, FOR ANYONE (plan A3, lot 3; review of the plan, blocker 2)
           asset_page_facts_path(): MARKET, ME_PATH: MARKET, WARM_PATH: MARKET,
           #: PORTFOLIO, ITS JOURNAL, A TRADE PAGE'S ADDRESS: each account's own (Testnet switch, lot P2)
           ACCOUNT_PAGE_PATH: OWN,
           #: SIGNED TRADING (trading plan, lot L1): the account's agent its own; a prepared action the signer's, whose
           #: origin sends no cookie — given only while the session that asked for it is live (`orders.relay`)
           AGENT_PATH: OWN, NOSTOP_PATH: OWN, PREPARED_PATH: MARKET}
    post = {**dict.fromkeys((ALLOCATED_PATH, RISK_PATH, DRAWDOWN_PATH, LIMITS_PATH, STYLE_PATH, NOTIFICATIONS_PATH,
                             ALERTS_PATH, COLUMNS_PATH, SCOPE_PATH, WATCHLIST_PATH, USAGE_PATH, HISTORY_NAME_PATH, HISTORY_DOT_PATH),
                            OWN),
            **dict.fromkeys((PLACE_ASSET_PATH, APPROVE_ASSET_PATH, CANCEL_ASSET_PATH, MODIFY_PREVIEW_PATH,
                             MODIFY_ORDER_PATH, MODIFY_STATUS_PATH, MOVE_STATUS_PATH,
                             *("/api/" + p for p in PRESSES)), TRADER), **dict.fromkeys(ACCOUNT_POSTS, MARKET),
            #: AN ASSET'S VIEW ASKED AGAIN WITH THE READS ITS BROWSER MADE OF ITS ACCOUNT (trading plan, lot L5)
            **dict.fromkeys(ORDER_POSTS + (LEAVE_PATH, PREPARE_PATH, ASSET_VIEW_PATH, TOOL_PATH, REVIEW_PATH,
                                           SPOTTING_FILL_PATH), OWN)}
    return {**{("GET", p): k for p, k in get.items()}, **{("POST", p): k for p, k in post.items()}}


ROUTES = _routes()
#: AN ASSET'S VIEW AND ITS PREPARATION, THE ONE SWITCH (trading plan §2, lot L2): the trader's account keeps today's path,
#: byte for byte; any other account its own, signed (`Desk._signed`) — only where signed trading is configured, else
#: refused as before (403)
SIGNED_ROUTES = (ASSET_VIEW_PATH, LEAVE_PATH, PREPARE_PATH, TOOL_PATH, REVIEW_PATH, SPOTTING_FILL_PATH)


def _sig(html: str, ident: str) -> str:
    """A block's `data-sig` (`idea_card.block`, `idea_list.section`): what it says; none, no block."""
    import html as _html
    import re
    got = re.search(rf'id="{ident}" data-sig="([^"]*)"', html)
    return _html.unescape(got.group(1)) if got else ""


def _account_tab(view: dict, account: dict) -> None:
    """AN ASSET'S VIEW WITH ITS ACCOUNT (framing 74, lot 1, `account_bar.payload`): the top bar's part and the Positions
    tab drawn from it (`ui.LIVE_JS`, `oiAccountDraw`) — the asset's own position never written over it —, the tab's count
    the account's positions, the tab the page opens on Positions while it holds one; from the Journal, History."""
    view["account"] = account
    if "panes" in view:
        view["panes"].pop("Positions", None)
        view.setdefault("counts", {})["Positions"] = account["n"]
        if view.get("active") != "History":
            view["active"] = "Positions" if account["n"] else "Orders" if view["counts"].get("Orders") else "Positions"


#: A PRESS ON FIGURES NOT SHOWN — or no longer — sends nothing; the new ones are shown (the service's own words)
#: A TRADE SIGNAL'S ORDER ON THE TRADER'S OWN PATH (« single » mode, never Mainnet's): refused at Approve
SIGNAL_SIGNED_ONLY = "Not placed — a Trade Signal's order is placed by signed trading only"
NEW_FIGURES = "New figures — confirm again."
#: A SIGNED « PLACE ORDER » RE-QUOTED AT ITS PRESS, its figures no longer sendable as shown: nothing sent, the new ones
#: shown for one press (Vincent, 2026-11-19 — his words, exactly; `Desk.entry_press`)
NEW_PRICE = "New price - confirm again"
#: AN ORDER'S FIGURES, those a press sends: its limit, its size, its risk, its leverage
ORDER_FIGURES = ("limit_px", "qty", "risk_usd", "leverage")


def same_order(a: dict, b: dict) -> bool:
    """Two quotes of the same order: one side, and the same limit, size, risk and leverage (`ORDER_FIGURES`)."""
    try:
        return a.get("side") == b.get("side") and all(D(str(a[k])) == D(str(b[k])) for k in ORDER_FIGURES)
    except (KeyError, TypeError, ArithmeticError):
        return False
#: What the page says of a close, at each step the trader reports.
CLOSING = "Closing…"
UNKNOWN = "Outcome unknown — protection kept; nothing new until Testnet confirms"
#: THE TESTNET PRICE MAY NOT STRAY FROM MAINNET'S BY MORE (the trader's own bound).
DIVERGENCE = D("0.01")


def _seconds(text) -> int:
    from openinterests.simulation.model import parse_utc
    return parse_utc(text)


#: WHAT A FILL MUST NAME FOR A POSITION'S FEES SO FAR (`DeskWeb._signed_net`, `journal._segment`'s chaining)
_FILL_KEYS = ("tid", "time", "coin", "sz", "side", "startPosition", "fee")


def _fills_since(account, opened) -> dict:
    """THE ACCOUNT'S FILLS SINCE ITS RECORD'S PRESS (`orders.state`): one body for the view's reads — its stop triggered,
    its fees so far —, the same across a page's rounds (`Trading.shown`)."""
    return {"type": "userFillsByTime", "user": account, "startTime": int(opened.get("at") or 0)}


class Server(ThreadingHTTPServer):
    """THE WEB DESK'S SERVER: A BURST OF CONNECTIONS QUEUED, NEVER REFUSED (the simulated load, 2026-11-20: twenty pages
    pressing in the same second found `socketserver`'s default backlog of five full — refused at once on macOS, on Linux
    the connection retried one second later, then three)."""
    request_queue_size = 128


def press_lock():
    """THE ONE LOCK of the approval service's presses, Telegram's and the
    web's: the web's thread lives here, outside L4, and every entry into the
    responder takes this lock — L4 never runs twice at once."""
    return threading.RLock()


def order_status(*, qty, filled, events, closed, limit, rejected) -> str:
    """WHERE AN ORDER STANDS, in Hyperliquid's Order History words (manual trade mandate §0decies, M5): Filled, Rejected
    (the exchange refused it), Cancelled, Cancelling (asked, not read ended), « On the book » (Hyperliquid's « Open »;
    decision 6, 2026-11-21: one word for an order resting) — a part filled said with it. A Market order (IOC) is never
    on the book: what did not fill at once is gone; « Sent » until its outcome is read."""
    part = f" · {filled.normalize():f} filled" if 0 < filled < qty else ""
    if filled >= qty:
        return "Filled"
    if rejected and not filled:
        return "Rejected"
    if not limit:
        return ("Cancelled" + part) if filled > 0 or "entry_end" in events or closed else "Sent"
    if "entry_end" in events or closed.get("outcome") == "not filled":
        return "Cancelled" + part
    if "entry_cancel" in events:
        return "Cancelling" + part
    from openinterests.app.ui import ON_BOOK
    return ON_BOOK + part


# -- the paired phones ------------------------------------------------------------------

class Sessions:
    """One-time pairing codes (in memory) and the sessions they open (on
    disk, hashed). A token is never written, logged or returned twice."""

    def __init__(self, path, *, clock=time.time):
        self.path, self.clock = Path(path), clock
        self._codes, self._lock, self._failures = {}, threading.Lock(), []

    def _load(self) -> dict:
        try:
            return json.loads(self.path.read_text())
        except (OSError, ValueError):
            return {}

    def _save(self, doc) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_name(self.path.name + ".tmp")
        tmp.write_text(json.dumps(doc))
        os.chmod(tmp, 0o600)
        os.replace(tmp, self.path)

    @staticmethod
    def _hash(token: str) -> str:
        return hashlib.sha256(token.encode()).hexdigest()

    def issue_code(self) -> str:
        code = secrets.token_urlsafe(9)
        with self._lock:
            now = self.clock()
            self._codes = {c: t for c, t in self._codes.items() if t > now}
            self._codes[code] = now + CODE_S
        return code

    def pair(self, code) -> "str | None":
        """The new session's token for a valid code, used once; None else —
        and after ten failures in a minute, None for every code."""
        with self._lock:
            now = self.clock()
            self._failures = [t for t in self._failures if now - t < 60]
            if len(self._failures) >= 10:
                return None
            if not isinstance(code, str) or self._codes.pop(code, 0) <= now:
                self._failures.append(now)
                return None
            token = secrets.token_urlsafe(32)
            doc = {h: s for h, s in self._load().items() if s["expires"] > now}
            doc[self._hash(token)] = {"created": int(now), "expires": int(now + SESSION_DAYS * 86400)}
            self._save(doc)
            return token

    def valid(self, token) -> bool:
        if not isinstance(token, str) or not token:
            return False
        s = self._load().get(self._hash(token))
        return bool(s) and s["expires"] > self.clock()


# -- the desk: the plan's decision, read and pressed ---------------------------------------

class _Muted:
    """The transport, as a web press sees it: the press's own answer is kept
    for the page instead of a Telegram toast; a card opened for it arrives
    without a notification; every edit reaches the Telegram card."""

    def __init__(self, inner):
        self.inner, self.answers = inner, []

    def answer_callback_query(self, jeton, appui_id, texte, *, alert=False):
        self.answers.append(texte)
        return {"ok": True}

    def send_message(self, *a, **k):
        return self.inner.send_message(*a, **dict(k, silent=True))

    def send_photo(self, *a, **k):
        return self.inner.send_photo(*a, **dict(k, silent=True))

    def __getattr__(self, name):
        return getattr(self.inner, name)


def _facts_doc(root) -> dict:
    """THE FACTS PASS'S DOCUMENT, WITH SPOTTING'S NEWER CLOSED-HOUR ROWS (epic-spotting-notifications, AD-15)."""
    from openinterests.app import columns
    try:
        doc = json.loads((Path(root) / "markets-facts.json").read_text())
    except (OSError, ValueError, TypeError):
        doc = {}
    return columns.with_held(columns.with_closed_hours(doc if isinstance(doc, dict) else {}, root), root)


#: THE TAKER'S FEE A CLOSE ESTIMATES ON EACH LEG, A CLOSE'S ESTIMATES AND ITS SIGNED REVIEW: `balances`' (framing 74,
#: lot 3 — the position's line draws the block's review on the decisions service's account route, which reaches no
#: renderer)
from openinterests.app.balances import TAKER, close_estimates, close_review  # noqa: E402,F401


def recs_plan(m: dict) -> dict:
    from openinterests.ideas import recommendations as recs
    return recs.as_plan(m)


class _Blind:
    """THE TRANSPORT OF A MANUAL TRADE'S PRESSES (arbitrage A, ratified 2026-11-02: no Telegram message for a manual
    trade): nothing reaches Telegram — its card is recorded under a number of its own, never sent; the press's answer
    is kept for the page."""

    #: A CARD NUMBER NO TELEGRAM MESSAGE HAS: far above any message of the chat, one per card
    BASE = 1_000_000_000

    def __init__(self, inner):
        self.inner, self.answers = inner, []

    def answer_callback_query(self, jeton, appui_id, texte, *, alert=False):
        self.answers.append(texte)
        return {"ok": True}

    def send_message(self, *a, **k):
        return {"message_id": self.BASE + int(time.time() * 1000) % 1_000_000_000}

    send_photo = send_message

    def __getattr__(self, name):
        return lambda *a, **k: {}


def ui_slug(coin: str) -> str:
    from .ui import slug
    return slug(coin)


def ui_short(coin: str) -> str:
    from .ui import short
    return short(coin)


def unbroken(text: str) -> str:
    """A signed amount never cut between its sign and its digits (independent review, 2026-10-18: « this trade − » /
    « $99.96 » on the desktop Confirm): a word joiner after each minus."""
    return text.replace("\u2212", "\u2212\u2060")


def stops_after(desk, f, q) -> str:
    """« AT THE STOPS AFTER » (swing trader experience mandate, D1; review 2026-10-18): the OTHER positions at what
    their resting stops really cover — the book as Positions reads it, every DEX (`trades.book`, `trades.covered`) —
    plus this trade from its limit to its stop. None other: nothing (Risk says this trade). One without a stop or
    partly protected: said beside the sum. A DEX unread: « Not read » — never a guess."""
    from openinterests.orders import moves as mv
    from openinterests.execution import testnet as tn
    from openinterests.app import trades
    from openinterests.orders import sizing
    from openinterests.app.market_page import money
    mine = mv.this_trade(short=sizing.is_short(f), qty=q["qty"], limit=q["limit_px"], stop=q.get("stop") or f["initial_stop"])
    post = desk.service._testnet_info
    if getattr(desk, "_signed", lambda: False)():
        #: A SIGNED ACCOUNT'S BOOK, READ AS ITS VIEW READS IT (mandate §4.3; the weights of 2026-11-20: 44 units of each
        #: ticket read by the server): by its browser (`Trading.shown`), each body once beside the view's own, here, in
        #: the request's thread — `trades.book` reads in threads of its own
        #: ITS ORDERS ONLY WHERE A POSITION IS HELD (the browser's reads of 2026-11-20): a stop protects a position
        account = desk._account()
        states = [{"type": "clearinghouseState", "user": account, **({"dex": d} if d else {})}
                  for d in sorted(set(trades.DEXES) | {trades._dex(f["instrument"])})]
        got = dict(zip((json.dumps(b, sort_keys=True) for b in states), desk.trading._read(states)()))
        held = [dict(b, type="frontendOpenOrders") for b in states
                if any(Decimal(str(r["position"].get("szi") or 0)) for r in got[json.dumps(b, sort_keys=True)].get(
                    "assetPositions") or ())]
        got.update(zip((json.dumps(b, sort_keys=True) for b in held), desk.trading._read(held)() if held else []))
        post = lambda body: got.get(json.dumps(body, sort_keys=True), [])                    # noqa: E731
    try:
        b = trades.book(None, desk._account(), coins=(f["instrument"],), now_ms=int(desk.clock() * 1000), post=post)
    except Exception:                                       # noqa: BLE001 — unread: said
        b = None
    if not b or not all(x["read"] for x in b["dexes"].values()):
        return "Not read"
    others = {c: p for c, p in b["positions"].items() if c != f["instrument"] and p["size"]}
    if not others:
        return ""
    total, without, partly = mine, 0, 0
    for coin, p in others.items():
        at, left = trades.covered(p, b["stops"].get(coin))
        total += at
        without += 1 if left == abs(p["size"]) else 0
        partly += 1 if 0 < left < abs(p["size"]) else 0
    said = [money(total)] + ([f"{without} without a stop"] if without else []) + (
        [f"{partly} partly protected"] if partly else [])
    return unbroken(" · ".join(said))


def _sent_at_once(proposition) -> bool:
    """B (M3): an Ioc sent after its trigger — its leverage is the margin rule's on the order then sent."""
    return bool(proposition and proposition.get("send_after") and proposition.get("tif") == "Ioc")


class _Listing(frozenset):
    """THE MARKETS THE ORDER'S NETWORK TRADES, A BUILDER'S DEX INCLUDED (lot H3; scene S-A rehearsal, 2026-11-19: every
    `dex:COIN` read « Not traded on Testnet », Hyperliquid's own listing naming none): a `dex:COIN` is in it when ITS
    dex's listing names it, read once per dex and kept; that dex unread is unknown, never « not traded »."""

    def __new__(cls, names, info):
        self = super().__new__(cls, names)
        self._info, self._dexes = info, {}
        return self

    def __contains__(self, coin) -> bool:
        if not isinstance(coin, str) or ":" not in coin:
            return frozenset.__contains__(self, coin)
        dex = coin.partition(":")[0]
        #: A DEX THE NETWORK DOES NOT HAVE (Vincent, 2026-11-20, `io:SNDK` blurred for good): absent from its
        #: `perpDexs`, not traded here — its `meta` is a 500 on Testnet, never « unknown » for that
        if dex not in self._dexes and self._absent(dex):
            self._dexes[dex] = frozenset()
        if dex not in self._dexes:
            try:
                uni = self._info({"type": "metaAndAssetCtxs", "dex": dex})[0]["universe"]
                self._dexes[dex] = frozenset(a["name"] for a in uni if not a.get("isDelisted"))
            except Exception:                               # noqa: BLE001 — unread: unknown, never « not traded »
                self._dexes[dex] = None
        names = self._dexes[dex]
        return names is None or coin in names

    def _absent(self, dex: str) -> bool:
        """`dex` absent from the network's builders' dexes (`perpDexs`, read once and kept); that list unread: not said
        absent — unknown, never « not traded »."""
        if not hasattr(self, "_named"):
            try:
                self._named = frozenset(d["name"] for d in self._info({"type": "perpDexs"}) if isinstance(d, dict))
            except Exception:                               # noqa: BLE001 — unread: unknown
                self._named = None
        return self._named is not None and dex not in self._named


def _risk_of(size, at, stop) -> str:
    """THE RISK OF A SIZE TYPED (Vincent, 2026-11-19): the size × the distance from `at` to the stop, exact — sized back
    by the rule (`sizing.size_at`, the risk ÷ the distance, rounded down), it is that size."""
    return format((Decimal(str(size)) * abs(Decimal(str(at)) - Decimal(str(stop)))).normalize(), "f")


class Desk:
    """The web's view of a plan's decision and its three presses, over the
    approval service (`service`): its responder, registries, prices."""
    #: THE SIGN-IN (plan A5, lot L1), built by `serve` in « session » mode; none in « single » mode
    signin = None
    #: SIGNED TRADING (trading plan, lot L1), built by `serve` in « session » mode with OI_TRADING; none otherwise
    trading = None
    #: THE SIGN-IN'S LIMITS PER CLIENT (`openinterests.account.limits`), built by `serve`; and the asset page's renders
    limits = renders = None
    #: THE PRE-ORDER REVIEW'S MAP WORKER (epic-pre-order-review, AD-31, AD-49), one thread of this service, started at
    #: the first review (`_preorder_worker`): no map is wanted before one
    preorder = None
    #: THE BOOKS THE TICKET'S QUOTE READ, kept a minute, and their refresh while a review wants them (S5.4, AD-96):
    #: built at the first note or review (`_books`), its thread at the first want
    books = None
    #: THE BOOK'S DEPTH KEPT 24 HOURS FOR I5 SWING (S6, design 2.8.0, AD-115): built and started with the service when
    #: the packaged catalogue version holds an I5 swing row (`serve`), else never
    depth = None

    def __init__(self, service, sessions: Sessions):
        self.service, self.sessions = service, sessions
        #: ONE LOCK PER SIGNED ACCOUNT (lot L2, `lock`), and a leaf lock for the caches every page shares (`_left_table`).
        #: THE ORDER: an account's lock OR the press lock — never both in a request — then `_caches`, then the relay's
        #: `Trading._lock`, then `orders.state`'s; none of them calls back to the left
        self._accounts_locks, self._accounts_guard, self._caches = {}, threading.Lock(), threading.Lock()
        #: THE SERVICE'S CLOCK, the one its decisions and the trader's state are dated by
        self.clock = lambda: _seconds(service._now())
        #: THE WRITERS OF THE TRADER'S OWN REGISTERS (again, closes, moves): one each, as one file has one writer —
        #: reached by the trader's account's requests only (`ROUTES`)
        self._again = None
        self._closes = None
        self._moves = None

    def _per_account(self, name: str) -> dict:
        """THIS ACCOUNT'S OWN MEMORY (plan A2, lot L3): a first press, a quote shown — kept under the account the desk
        serves (`_account`: the request's, else the process's configured one), never read by another's."""
        return self.__dict__.setdefault("_kept", {}).setdefault((name, (self._account() or "").lower()), {})

    @property
    def _close_first(self) -> dict:
        """{trade: when Close position was pressed} — the first of the two presses, the account's own."""
        return self._per_account("close_first")

    @property
    def _move_first(self) -> dict:
        """{trade: (when, kind, value)} — a gesture's first press, the account's own."""
        return self._per_account("move_first")

    # -- reading ------------------------------------------------------------------------

    def _plan(self, plan_id):
        from openinterests.orders import record
        try:
            return record.Store(self.service._momentum).load(plan_id)
        except (OSError, ValueError, KeyError):
            return self._recommendation(plan_id)

    def _mainnet(self, f):
        """Mainnet's price: the follow's mark for a Momentum plan; for a recommendation, whose market the
        follow may not watch, the capture's last mark — local files, no market call."""
        got = self.service._prix(f["instrument"])
        if got is None and f.get("is_recommendation"):
            got = (self.service._recommendation(f["plan_id"]) or {}).get("price")
        return got

    def _recommendation(self, rec_id):
        """A RECOMMENDATION'S DECISION, on the page (execution mandate lot 3): its plan view, read from
        its record at each request, with its latest proposal as its approval; or None."""
        import json as _json
        from openinterests.ideas import recommendations as recs
        from openinterests.notify import recommendations as rt
        from openinterests.execution.l4 import registry
        from openinterests.simulation.model import signal_number
        root = Path(self.service._momentum)
        try:
            r = _json.loads(recs.path_of(root, rec_id).read_text())     # a wait (M3) where it is kept
        except (OSError, ValueError):
            return None
        if not isinstance(r, dict) or r.get("schema") != recs.SCHEMA:
            return None
        lines = registry.read(self.service.repondeur._intentions).get("lines", ())
        last = next((l for l in reversed(lines) if l.get("event") == "proposée"
                     and rt.is_recommendation(l) and rt.rec_id_of(l) == rec_id), None)
        ident = None if last is None else last["intention_id"]
        events = recs.events_of(root, rec_id)
        if last is not None and not last.get("tif") and (
                self._decided(ident) is not None
                or (last["nonce"], self.service._approbateur) in self.service.repondeur._premiers):
            #: « APPROVE MARKET » DECIDED ON ITS CARD (Builder cadrage 42, § 5): an order at once is Market, whatever
            #: limit the page had chosen and not proposed — the trader reads it so
            events = [e for e in events if e.get("kind") != recs.ENTRY_CHOICE]
        #: THE ENTRY CHOSEN AT THE TRADE (Builder cadrage 42): its limits, the one chosen — an entry at once's only
        if r.get("entry_options") is not None and not (r.get("waiting") or r.get("order")):
            options, picked = r["entry_options"], (recs.choice(events) or {}).get("name") or recs.MARKET
        else:
            options = picked = None
        r = recs.chosen(r, events)
        v = recs.as_plan(r, int(self.clock() * 1000), events, attempt=ident)
        if options is not None:
            #: `entry_chosen`: an entry was chosen on the page — Approve then proposes the sheet it gives
            v.update(entry_options=options, entry_choice=picked, entry_chosen=recs.choice(events) is not None)
        v["approval"] = None if ident is None else {"intention_id": ident, "number": signal_number(ident)}
        v["entry"] = {"at": r["issued_at"]}
        v["is_recommendation"] = True
        #: A MANUAL TRADE (lot 2): proposed at its Approve, as a prepared entry is; no Telegram ever (arbitrage A)
        v["is_manual"] = r.get("origin") == recs.MANUAL
        if r.get("waiting"):
            v["wait"] = recs.wait_view(r)
        elif r.get("order"):
            v["limit_order"] = r["order"]                   # A · a limit resting from Confirm (M3, lot P4)
        if last is not None and last.get("tif"):
            from openinterests.orders import prepared
            #: A PART FILLED IS A POSITION (M3, lot P4): its gestures, its page's position view
            v = prepared.held(root, self.service._approval_dir, v, last)
        return v

    def _proposal(self, f):
        from openinterests.execution.l4 import registry
        approval = f.get("approval") or {}
        ident = approval.get("intention_id")
        lines = registry.read(self.service.repondeur._intentions).get("lines", ())
        return next((l for l in lines if l.get("event") == "proposée"
                     and l.get("intention_id") == ident), None)

    def _decided(self, ident):
        from openinterests.execution.l4 import registry
        path = Path(self.service.repondeur._intentions).with_name("decisions.jsonl")
        for l in reversed(registry.read(path).get("lines", ())):
            if l.get("intention_id") == ident and l.get("event") in ("approuvée", "refusée"):
                return l
        return None

    def testnet_refusal(self, f, proposition) -> "str | None":
        """Why Testnet would refuse this order now — the trader's own reasons
        that can be read without a key: the campaign, a trade already active,
        the contract on Testnet, its price against the plan's levels and
        against Mainnet's (Vincent, 2026-10-04: « affiche clairement pourquoi
        Testnet refuse l'exécution »)."""
        from openinterests.execution import testnet as tn
        from openinterests.orders import sizing
        s = self.service
        busy = s._testnet_busy(proposition) or s._not_in_service(f)
        if busy:
            return busy
        try:
            got = s._prix_testnet(f["instrument"])
        except Exception:                                   # noqa: BLE001
            return f"{_where()} could not be read"
        if got is None:
            return f"{f['instrument']} is not listed on {_where()}"
        #: TESTNET'S OWN RULE (M1): on Mainnet, one price — no second price read, no match to check; a manual trade's
        #: prices are Testnet's own (Vincent's test, 2026-11-03, SOL)
        on_testnet = _said() == "Testnet" and not f.get("is_manual")
        mainnet = self._mainnet(f) if on_testnet else None
        return tn.why_no_trade(plan=f, mark=got[0], positions=[], open_orders=[],
                               undetermined=False, in_flight=[], listed=True,
                               mainnet=None if mainnet is None else mainnet[0],
                               divergence=DIVERGENCE if on_testnet else None)

    def _recommendation_reason(self, f, proposition) -> str:
        """Why a recommendation sends no order NOW: a contract absent from Testnet
        first (lasting), then the trader's state, then the reason it was proposed
        with (CRV, 2026-10-05: sealed « the campaign is not open », still shown
        once the campaign had reopened)."""
        from openinterests.notify import momentum_texts as tg
        s = self.service
        try:
            listed = s._prix_testnet(f["instrument"]) is not None
        except Exception:                                   # noqa: BLE001
            listed = True
        if not listed:
            return f"{f['instrument']} is not listed on {_where()}"
        return s._testnet_busy(proposition) or tg.no_order_reason(proposition)

    def _testnet_price_refusal(self, f) -> "str | None":
        """Testnet's own price against the plan's levels, said plainly."""
        from openinterests.execution import testnet as tn
        from openinterests.orders import sizing
        s = self.service
        try:
            got = s._prix_testnet(f["instrument"])
        except Exception:                                   # noqa: BLE001
            return None
        if got is None:
            return None
        #: TESTNET'S OWN RULE (M1): on Mainnet, one price — no second price read, no match to check; a manual trade's
        #: prices are Testnet's own (Vincent's test, 2026-11-03, SOL)
        on_testnet = _said() == "Testnet" and not f.get("is_manual")
        mainnet = self._mainnet(f) if on_testnet else None
        return tn.why_no_trade(plan=f, mark=got[0], positions=[], open_orders=[],
                               undetermined=False, in_flight=[], listed=True,
                               mainnet=None if mainnet is None else mainnet[0],
                               divergence=DIVERGENCE if on_testnet else None)

    def state(self, plan_id) -> dict:
        """What the plan's page shows in its decision panel, read now — Testnet's prices for display may serve
        again for a few seconds (`Service.display_reads`); a press always reads them afresh."""
        with self.service.display_reads():
            got = self._state(plan_id)
        #: WITHDRAWN BY THE ENGINE (Builder cadrage 42, § 2; R1): its Setup or its Confirmation failed, or its price passed
        #: its stop or its Target — the engine's words alone under Approve, and nothing left to choose
        gone = got.get("panel") == "to_decide" and self._withdrawn(plan_id)
        if gone:
            got = {k: v for k, v in got.items() if k not in ("entry", "entry_editable")}
            got.update(refusal=gone, block=gone)
        return got

    def _withdrawn(self, plan_id) -> "str | None":
        from openinterests.ideas import recommendations as recs
        return recs.setup_refusal(self._plan(plan_id))

    def _state(self, plan_id) -> dict:
        from openinterests.orders import entry_rr
        from openinterests.execution import testnet as tn
        from openinterests.orders import sizing
        from openinterests.notify import momentum_texts as tg
        from openinterests.execution.l4.rendering import refus_d_entree
        s = self.service
        f = self._plan(plan_id)
        if f is None or not f.get("entry_window"):
            return {"panel": "none"}
        out = {"plan_id": plan_id, "coin": f["instrument"],
               "number": (f.get("approval") or {}).get("number")}
        if f["execution"]["state"] == "declared":
            d = f["execution"]["declared"]
            #: THE FILL, AT ONCE (2026-10-06), then each protection as Testnet holds it (2026-10-12), then
            #: the position's block in place — no page reload
            proposition = self._proposal(f)
            steps = self._steps(f, proposition) if proposition else None
            got = {**out, "panel": "filled", "say": "Filled — the position is followed below.",
                   "fill": {"price": d["entry_price"], "size": d["size"]}, **self._close_view(f)}
            #: A PART FILLED (M3, lot P4): the position's gestures, and its rest's cancel beside them
            if f.get("partial") and not f["partial"]["cancelling"]:
                got["cancel"] = "Cancel the rest"
            #: A GESTURE'S SHEET IN PROGRESS (lot 4): its figures, recomputed at each read
            pending = self._move_first.get((f.get("approval") or {}).get("intention_id"))
            if pending and self.clock() - pending[0] <= CLOSE_CONFIRM_S:
                facts = self._move_facts(f)
                if facts:
                    got["move"] = self._move_sheet(facts, pending[1], pending[2])
            #: CLOSE: WHAT IS CLOSED, BEFORE ITS EXPLICIT CONFIRM (Vincent, 2026-10-18) — the quantity and the side
            if got.get("close") == "confirming":
                facts = self._move_facts(f)
                #: ITS PRICE BOUND, AS EXECUTION APPLIES IT (review, 2026-10-18): an IOC limit 1 % from the mid
                from openinterests.execution.hl_transport import SLIPPAGE
                bound = f"limit {Decimal(str(SLIPPAGE)) * 100:.0f}% from mid"
                got["close_rows"] = ([["Close", f"{abs(facts['qty']).normalize():f} {ui_short(facts['coin'])} · "
                                       f"{'Short' if facts['short'] else 'Long'} · {bound}", ""]]
                                     + close_estimates(facts, Decimal(1)) if facts else
                                     [["Close", "Size not read", "amb"]])
            if steps:
                got["steps"] = steps
                if steps["protected"]:
                    got.update(self._position_view(f, proposition))
            return got
        proposition = self._proposal(f)
        prepared_ = bool(f.get("wait") or f.get("limit_order") or f.get("is_manual"))
        #: THE ENTRY CHOSEN AT THE TRADE (Builder cadrage 42): Market buy · Limit buy, and the limit chosen — never a
        #: price typed on its sheet
        chooser = f.get("entry_options") is not None
        if (f.get("wait") or {}).get("watch_only"):
            #: WATCHING (Builder cadrage 42, § 1): its Confirmation awaited — no Approve, no authorisation: Dismiss alone
            return {**out, "panel": "watching", "dismissed": bool(f["wait"].get("ended"))}
        if (prepared_ or f.get("entry_chosen")) and not self._wait_live(f, proposition):
            #: A PREPARED ENTRY TO DECIDE (M3, lot P4): Approve proposes it — its figures are its own, no book read;
            #: its Entry set on the page first, if one wants (`entry`)
            why = self._wait_refusal(f)
            x = self._entry_facts(f)
            #: THE CHART FOLLOWS THE PRICE APPLIED (independent review of 29cfa67c, 2026-10-21): its line and its box
            got = {**out, "panel": "to_decide", "refusal": why, "entry_editable": not chooser, "card": self._entry_card(f),
                   "plan_entry": None if isinstance(x, str) else str(x["now"]),
                   "block": (why[:1].lower() + why[1:]).rstrip(".") if why else None, "until": f["signal_expires_at"]}
            if chooser:
                got.update(self._chooser(f, None if isinstance(x, str) else x["now"], got["card"]))
            return got
        if proposition is None:
            return {**out, "panel": "not_proposed", "say": "Not proposed yet."}
        ident = proposition["intention_id"]
        done = self._decided(ident)
        if done is not None and done["event"] == "approuvée" and proposition.get("tif"):
            #: A PREPARED ENTRY AFTER CONFIRM (M3, lot P4): its state read, never deduced from an absence
            seen = self._prepared_view(f, proposition)
            if seen is not None:
                return {**out, **seen}
        if done is not None:
            got = {**out, "panel": "approved" if done["event"] == "approuvée" else "rejected",
                   "at": done.get("at") or done.get("decided_at"),
                   **self._again_view(f, ident, done["event"], proposition)}
            if done["event"] == "approuvée":
                got.update(self._quote_view(f, proposition, "confirmed"))
                got["steps"] = self._steps(f, proposition)
            return got
        if f["status"] == "closed" or f["entry_window"]["state"] in tg.CLOSED_WHY:
            return {**out, "panel": "closed", "say": tg.approval_refusal(f, None) or "Closed."}
        from openinterests.execution.l4.rendering import est_testnet
        if not est_testnet(proposition):
            #: THE REASON NOW, not the one written when it was proposed (BRENTOIL,
            #: proposed while the campaign was closed, 2026-10-04).
            if ":" in f["instrument"]:
                now = (f"builder-deployed markets (« xyz: ») are not executed on {_where()} yet; "
                       "the plan stays a recommendation")
            else:
                now = self._recommendation_reason(f, proposition)
            #: ONE SHORT LINE BESIDE THE DISABLED APPROVE (Vincent, 2026-10-13)
            short = (f"Not listed on {_where()}" if ":" in f["instrument"] or f"not listed on {_where()}" in now
                     else now[:1].upper() + now[1:])
            return {**out, "panel": "recommendation", "short": short,
                    "say": f"Recommendation only — no order can be sent: {now}.",
                    "testnet": self._testnet_price_refusal(f)}
        prix = s.repondeur._prix_de(proposition)
        fenetre = s._fenetre(proposition)
        testnet = self.testnet_refusal(f, proposition)
        #: THE STRATEGY'S MINIMUM RR AT ENTRY IN ITS OWN WORDS (Vincent, 2026-10-16): « RR 1.7 under this strategy's
        #: minimum 2 », at Testnet's price here, at the quote's exact limit below
        refusal = (testnet if entry_rr.is_rr_refusal(testnet)
                   else f"{_where()} refuses this order now: {testnet}." if testnet
                   else refus_d_entree(proposition, prix=prix, fenetre=fenetre))
        pending = (proposition["nonce"], s._approbateur) in s.repondeur._premiers
        #: SHOWN = SENT (Vincent, 2026-10-12): before Approve, the order the size rule gives now (« peek »);
        #: at Confirm, exactly the figures Approve showed — those Confirm submits
        view = self._quote_view(f, proposition, "shown" if pending else "peek")
        #: THE MARGIN REFUSAL BEFORE THE PRESS, IN ONE LINE (Vincent, 2026-10-13): the rule's own figures
        from openinterests.execution import margin as mg
        why = view.get("quote_why")
        #: and the quote refused at its exact limit by the strategy's minimum RR at entry, like the margin's
        refusal = refusal or mg.short_line(why) or (why if entry_rr.is_rr_refusal(why) else None)
        #: THE DECISION HEADER'S STATUS (v6, Vincent 2026-10-13): the first blocking reason in its own words, and
        #: the leverage the margin rule gives — the quote's, else the refusal's
        block = (mg.status_words(why) if refusal and refusal == mg.short_line(why)
                 else refusal if entry_rr.is_rr_refusal(refusal)
                 else (refusal[:1].lower() + refusal[1:]).rstrip(".") if refusal else None)
        lev = (view.get("quote") or {}).get("leverage") or (mg.figures(why) or (None, None, None))[2]
        if _sent_at_once(proposition):
            lev = None                                      # B: its leverage is set on the order sent at its trigger
        got = {**out, "panel": "confirming" if pending else "to_decide",
               "refusal": refusal, "block": block, "lev": lev, **view, "until": f["signal_expires_at"],
               #: A PREPARED ENTRY'S PRICE IS SET ON ITS PAGE BEFORE APPROVE (M3, lot P4)
               **({"entry_editable": True} if prepared_ and not pending and not chooser else {}),
               #: ITS ACT ON ITS BUTTON: the order placed now, or the trade prepared for its condition
               **({"confirm_label": "Prepare trade" if f.get("wait") else "Place order"} if prepared_ and pending
                  else {})}
        if chooser:
            q = view.get("quote") or {}
            got.update(self._chooser(f, Decimal(str(q["limit_px"])) if q.get("limit_px") else None, got.get("card"),
                                     lev=lev, frozen=pending))
        return got

    def _chooser(self, f, price, card, *, lev=None, frozen: bool = False) -> dict:
        """THE CHOOSER'S PART OF A PAGE'S STATE (Builder cadrage 42): the options and the one chosen — none once
        Approve was pressed, the entry is then the one confirmed —, and the card's Target and RR at the entry's
        price; a limit's leverage, the margin rule's at its price."""
        from openinterests.execution import margin as mg
        from openinterests.app import trade_view
        from openinterests.app import ui
        out = {} if frozen else {"entry": self._entry_view(f)}
        if card is not None:
            #: « CANCELLED IF » UNDER THE PLAN, A LIMIT'S ONLY (Builder cadrage 42, § 1): its ends, before Approve
            card.update(self._ends(f) or {"ends": ""})
        if card is not None and price is not None:
            card["target"] = trade_view.price_text(Decimal(str(f["target"]["price"])))
            card["rr"] = str(ui.rr_now(f, price) or "—")
        if lev is None and price is not None and f.get("limit_order"):
            lev = mg.leverage(price, Decimal(str(f["initial_stop"])), self._max_leverage(f["instrument"]),
                              short=f.get("direction") == "short")
        #: THE CHART'S ENTRY AT THE ENTRY CHOSEN: the limit, or Market's max
        return dict(out, **({"lev": lev} if lev else {}), **({"plan_entry": str(price)} if price is not None else {}))

    # -- a wait (Mainnet readiness plan, M3, lot P4) --------------------------------------------------

    def _wait_live(self, f, proposition) -> bool:
        """Its latest proposal decided, or still open and stating the wait's figures now — else Approve proposes it
        anew (the proposer invalidates the former)."""
        if proposition is None:
            return False
        if self._decided(proposition["intention_id"]) is not None:
            return True
        from openinterests.notify import recommendations as rt
        from openinterests.execution.l4 import registry
        from openinterests.execution.l4.lifecycle import VIVANTE, fin_locale
        if fin_locale(registry.read(self.service.repondeur._intentions), proposition["intention_id"])["fin"] != VIVANTE:
            return False
        got = self._wait_circuit(f)
        if isinstance(got, str):
            return True                                 # unread: the proposal stands, its own refusals apply
        return rt.wait_sheet_current(proposition, got["w"], now_s=int(self.clock()), account=got["account"],
                                     sz_decimals=got["szd"], root=Path(self.service._momentum))

    def _traded_here(self) -> "frozenset | None":
        """THE MARKETS THE ORDER'S NETWORK TRADES (D1, Vincent 2026-11-07): on Testnet, its listing less the markets it
        retired (`isDelisted`, ZEC) — one absent (XRP) is not in it; every market on Mainnet (None); None also when the
        listing is not read: never taken for « not traded »."""
        from openinterests.execution import network
        if not network.shown():
            return None
        try:
            uni = self.service._testnet_info({"type": "metaAndAssetCtxs"})[0]["universe"]
        except Exception:                                   # noqa: BLE001 — unread: unknown, never « not traded »
            return None
        return _Listing((a["name"] for a in uni if not a.get("isDelisted")), self.service._testnet_info)

    def _circuit(self, coin):
        """What an order on `coin` is written with now — the trader's account, the contract's size decimals — or why
        it cannot be, in the notifier's words and order: orders off, the campaign closed, Testnet unread, the market
        not listed."""
        from openinterests.execution import trader
        s = self.service
        #: A BETA ACCOUNT'S ORDERS ARE ITS OWN, SIGNED (trading plan, lot L2): no trader's state to read
        state = {"account": self._account(), "open": True} if self._signed() else \
            trader.read_state(s._momentum, int(self.clock() * 1000))
        if not state:
            return f"{_pre()}orders are off"
        if not state.get("open"):
            return f"{_pre()}orders are not authorized"
        try:
            #: A BETA ACCOUNT'S, THE MARKETS ITS TRADING KEEPS (`Trading.universe`, an hour; 251 ms a read on Testnet)
            universe = self._universe_of(coin)
            sizes = {a["name"]: int(a["szDecimals"]) for a in universe}
        except Exception:                                   # noqa: BLE001
            return f"{_where()} could not be read"
        if coin not in sizes:
            return f"{coin} is not listed on {_where()}"
        return {"account": state["account"], "szd": sizes[coin]}

    # -- an asset's preparation (manual trade process mandate, revision 6, §0quinquies.8, lot 2) -------------------

    def _state_now(self, coin) -> dict:
        """THE ASSET'S STATE AT A PRESS, a signed account's read at Hyperliquid now (adverse review of b577f428, 1: never
        what its page gave lately, `given`, up to GIVEN_MS old — a position or an order opened on Hyperliquid's own
        interface within that minute would be missed): its position and its orders read afresh, as a gesture reads."""
        if not self._signed():
            return self.asset(coin)
        with self.trading.reading():
            return self.asset(coin)

    def tool_size(self, coin, given) -> dict:
        """THE LONG / SHORT POSITION TOOL'S SIZE (framing 88, lot 4, B1: « la taille de l'outil est celle du serveur, par
        `sizing.size_at`, avec la même lecture du Profil »): THE TICKET'S OWN VERDICT (`_preparation`) on the preparation
        « Prepare » would write — a Limit at the tool's entry, its stop and its Target, nothing typed (B2) —, its quote
        included (reviews of b577f428: a size the ticket refuses, « Insufficient margin », never shown). Its quantity, its
        risk, its leverage, the trading capital; or why there is none, in the ticket's words. Nothing written, nothing
        sent."""
        from openinterests.orders import manual
        given = given if isinstance(given, dict) else {}
        if not isinstance(coin, str) or not coin:
            return {"ok": False, "say": "Not available"}
        try:
            price = Decimal(str(given.get("entry")))
            if not price.is_finite() or price <= 0:
                raise InvalidOperation
            d = {"coin": coin, "direction": given.get("direction"), "kind": "limit", "entry": format(price, "f"),
                 "stop": str(Decimal(str(given.get("stop")))), "target": str(Decimal(str(given.get("target"))))}
            manual.build(coin=coin, direction=d["direction"], entry={"kind": "limit", "price": d["entry"]},
                         stop=d["stop"], target=d["target"], now_ms=int(self.clock() * 1000))
        except manual.Refused as exc:                       # a ValueError: its own reason first
            return {"ok": False, "say": str(exc)[:1].upper() + str(exc)[1:]}
        except (InvalidOperation, ValueError, TypeError):
            return {"ok": False, "say": "Not a price"}
        #: READ AS THE TICKET DRAWN AFTER A CHANGE IS (`_answer_view`): a signed account's from what its page last gave of
        #: its reads, those it never gave read here, within the pages' share — a display, the press judging it anew
        #: ITS PUBLIC READS A DISPLAY'S (`display_reads`: Testnet's answers served again for a few seconds, as the view's)
        with self.service.display_reads():
            if self._signed():
                account = self._account()
                with self.trading.reading(account), self.trading.shown(account, None, fill=True,
                                                                       kept=self.trading.given(account)):
                    out = self._preparation(coin, d)
            else:
                out = self._preparation(coin, d)
        fig, why = out.get("figures") or {}, out.get("why")
        if not why and not fig.get("qty"):
            why = "Not available"
        return {"ok": True, "qty": None if why else fig.get("qty"), "risk": None if why else fig.get("risk"),
                "lev": fig.get("lev"), "cap": fig.get("cap"),
                "why": (why[:1].upper() + why[1:]) if why else None}

    def _manual_figures(self, m: dict, price: Decimal, szd: int) -> dict:
        """THE PREPARATION'S FIGURES, its record's (`manual.build`) at `price`: RR, Risk — the effective risk, size ×
        |entry − stop| (§1.2) —, Size, Leverage; or why there is no size."""
        from openinterests.ideas import recommendations as recs
        from openinterests.execution import margin as mg, testnet as tn
        from openinterests.app import ui
        from openinterests.account import profile
        from openinterests.orders import sizing
        plan = profile.attach(self.service._momentum, recs.as_plan(m))
        if not m.get("stop"):
            return self._typed_figures(m, plan, price, szd)
        short, stop = m["direction"] == "short", Decimal(m["stop"])
        #: NO RISK YET — none typed, no max loss set (R6 §2.2): its Risk line says « Set › »
        #: WHAT THE SIZE SHEET COMPUTES WITH BEFORE ANY QUOTE (Vincent, 2026-11-19): the size decimals, the price and the
        #: stop — a size typed with no risk set, or one under the minimum, corrected there
        out = {"rr": str(ui.rr_now(plan, price) or "—"), "no_risk": plan.get("risk_unset") == profile.NO_RISK,
               "szd": szd, "at": format(price, "f"), "stop": str(m["stop"])}
        #: THE RISK SHEET'S TWO AMOUNTS (Portfolio mandate rev. 3 §1.6): the Profile's — the risk of the size it gives
        #: unforced — and the max loss, the most a forced risk can be; a forced risk said so
        unforced = profile.attach(self.service._momentum, recs.as_plan({k: v for k, v in m.items()
                                                                         if k not in ("forced_risk_usd", "forced_qty")}))
        auto, _no = sizing.size_at(unforced, price, szd)
        b = unforced.get("risk_budget") or {}
        out.update({"risk_max": profile.money(Decimal(b["max_usd"])) if b.get("max_usd") else None,
                    #: THE TRADING CAPITAL, the value a size typed is bounded by (R6 §2.2)
                    "cap": (profile.allocated(Path(self.service._momentum)) or {}).get("amount"),
                    "risk_auto": f"${(Decimal(str(auto)) * abs(price - stop)).quantize(Decimal('0.01')):,}"
                    if auto is not None else None, "forced": bool(m.get("forced_risk_usd"))})
        #: THE LEVERAGE DOES NOT DEPEND ON THE SIZE (Portfolio mandate rev. 3 §1.6): said even when no size is given —
        #: the margin rule's, or the one chosen for this trade, up to the asset's maximum on Hyperliquid
        out.update(self._leverages(m, price, stop, short))
        lev = out.get("lev")
        qty, no = sizing.size_at(plan, price, szd)
        if qty is None:
            #: NO SIZE, NO LIQUIDATION (the built screens under R8: « Liq. price » beside a Size of 0): « — »
            return dict(out, why=no)
        #: ITS ESTIMATED LIQUIDATION (lot 4, « Liq. price »): at the leverage, once a size exists
        out["liq"] = self._liq(price, lev, out.get("lev_max"), short)
        if lev is None or out.get("lev_auto") is None:
            return dict(out, why="no leverage keeps the liquidation beyond the stop")
        q = Decimal(str(qty))
        out = dict(out, qty=f"{q.normalize():f}", lev=lev,
                   risk=f"${(q * abs(price - stop)).quantize(Decimal('0.01')):,}",
                   value=f"${(q * price).quantize(Decimal(1)):,}")
        if lev > out["lev_auto"]:
            #: A LEVERAGE CHOSEN WHOSE LIQUIDATION COMES BEFORE THE STOP: its button says it, the figures stay
            return dict(out, why=f"{mg.LIQUIDATION_FIRST}: at {lev}× isolated the liquidation is not beyond the stop")
        return out

    def _leverages(self, m: dict, price, stop, short: bool) -> dict:
        """THE LEVERAGE LINE'S FIGURES: in force (`lev`) — the one chosen for this trade, else the margin rule's —, the
        margin rule's (`lev_auto`: the highest whose liquidation is beyond the stop) and the asset's maximum on
        Hyperliquid (`lev_max`, never one of ours: Vincent, 2026-11-10), the Leverage sheet's bound. Nothing unread."""
        from openinterests.execution import margin as mg
        top = self._max_leverage(m["instrument"])
        if not top:
            return {}
        #: WITHOUT A STOP (framing 74, lot 4B): no rule's leverage — the one chosen, else Hyperliquid's held, read
        auto = None if stop is None else mg.leverage(price, stop, top, short=short)
        lev = min(int(m["forced_leverage"]), int(top)) if m.get("forced_leverage") else auto
        return {"lev_auto": auto, "lev_max": int(top), **({"lev": lev} if lev else {})}

    @staticmethod
    def _liq(price, lev, top, short: bool) -> "str | None":
        """THE TICKET'S « LIQ. PRICE » (framing 74, lot 4, §4.4: the one row added — without a stop, the one bound, seen
        before the button): the estimated isolated liquidation at `price` and the leverage in force, the margin rule's
        own estimate (`margin.liquidation`), at the price's decimals; None without a leverage or the asset's maximum."""
        from openinterests.execution import margin as mg
        from openinterests.app import ui
        if not lev or not top or price is None:
            return None
        return ui.price_text(mg.liquidation(Decimal(str(price)), int(lev), int(top), short=short))

    def _typed_figures(self, m: dict, plan: dict, price: Decimal, szd: int) -> dict:
        """A TICKET WITHOUT A STOP (framing 74, lot 4B; capital contract R8 §2.1–§2.3 proposed): its size typed — none,
        no size and the button says it —, its value, its leverage (chosen, else Hyperliquid's held, read: `_preparation`),
        its estimated liquidation; no RR, no Risk: there is no stop to measure them by."""
        from openinterests.account import profile
        from openinterests.orders import sizing
        short = m["direction"] == "short"
        out = {"rr": "—", "no_risk": False, "szd": szd, "at": format(price, "f"), "stop": None, "unstopped": True,
               "cap": (profile.allocated(Path(self.service._momentum)) or {}).get("amount"),
               **self._leverages(m, price, None, short)}
        lev = out.get("lev")
        qty, no = sizing.size_at(plan, price, szd)
        if qty is None:
            #: NO SIZE TYPED, NO LIQUIDATION: « — » (a liquidation is a position's, never one of nothing)
            return dict(out, why=no)
        out["liq"] = self._liq(price, lev, out.get("lev_max"), short)
        if lev is None:
            from openinterests.execution import margin as mg
            return dict(out, why=mg.NO_LEVERAGE)
        q = Decimal(str(qty))
        return dict(out, qty=f"{q.normalize():f}", value=f"${(q * price).quantize(Decimal(1)):,}")

    def _held_leverage(self, coin) -> "int | None":
        """THE LEVERAGE HYPERLIQUID HOLDS FOR `coin` ON THE ACCOUNT (`activeAssetData`, `Trading._leverage`), read — the
        one a ticket without a stop shows first (R8 §2.3); unread, None: never a value of the product. A PAGE'S READ, AS
        THE TICKET'S OTHERS (`_signed_asset_read`): never through `Trading._leverage`, whose reads are an entry's
        (`budget.low`) — the view's read would draw on the entries' compartment and leave the background less than its
        ceiling (`tests/test_entry_budget_compartments.py`, CI on f762720e)."""
        from openinterests.orders.relay import Wanted
        trading = getattr(self, "trading", None)
        account = self._account()
        if trading is None or not account:
            return None
        try:
            held = trading._info({"type": "activeAssetData", "user": account, "coin": coin})["leverage"]
            return int(held["value"]) or None
        except Wanted:
            raise                                           # a view's read its page makes (`Trading.shown`): named to it
        except Exception:                                   # noqa: BLE001 — unread: none, never a value of the product
            return None

    def asset(self, coin) -> dict:
        """AN ASSET'S PAGE, ITS STATE (lot 2): its manual trade under way, as the desk follows it (`state`); else its
        preparation — side, Market or Limit, the prices set — with the figures they give and the reason Approve
        refuses, if any. A figure not computable yet is « — » (arbitrage C)."""
        if self._signed():
            return self._signed_asset(coin)
        from openinterests.orders import manual
        root = Path(self.service._momentum)
        m = manual.live(root, coin, self.service._approval_dir)
        if m is not None:
            from . import ui
            #: AS LAST MODIFIED ON THE BOOK (§0decies): its limit, its stop, its Target
            from openinterests.ideas import recommendations as recs
            m = recs.modified(m, recs.events_of(root, m["id"]))
            plan = recs_plan(m)
            limit = (m.get("order") or {}).get("price")
            return {"coin": coin, "plan_id": m["id"], **self._follow(m["id"]),
                    #: BEFORE CONFIRM IT IS THE PAGE'S PREPARATION (2026-11-09, SOL): its asset's revision, and whether
                    #: a new visit resets it — the panel says it only while it is one (`_PREPARING`)
                    "rev": manual.revision(root, coin), "visit_reset": m.get("page", True) is not False,
                    #: ITS IDEA'S NAME, said on its order and its position (Trade Ideas mandate §7)
                    **({"origin": m["idea"]["name"]} if (m.get("idea") or {}).get("name") else {}),
                    #: THE TRADE AS ITS RECORD STATES IT, for the page's words: side, Market or Limit, its prices, its RR
                    "trade": {"direction": m["direction"], "kind": "limit" if limit else "market", "limit": limit,
                              "stop": m["stop"], "target": m["target"]["price"],
                              "rr": str(ui.rr_now(plan, Decimal(limit or m["entry"]["reference_price"])) or "—")}}
        sp = self._strategy_plan(coin)
        if sp is not None:
            got = self._strategy_view(coin, sp)
            if got is not None:
                return got
        return self._preparation(coin)

    def _preparation(self, coin, draft: "dict | None" = None) -> dict:
        """AN ASSET'S PREPARATION, ITS FIGURES AND WHY ITS PRESS WAITS (`asset`), the trader's and a beta account's.
        `draft`: a preparation not saved, drawn as the ticket would draw it (the Long / Short Position tool, `tool_size`).
        THE SAVED PREPARATION AS DRAWN IS KEPT, the account's own, for its pre-order review (`review`): the ticket the
        review is of is the server's, never the page's; nothing of the answer changes."""
        out = self._drawn_preparation(coin, draft)
        if draft is None and isinstance(coin, str) and isinstance(out, dict) and out.get("panel") == "prepare":
            self._per_account("ticket")[coin] = {k: out.get(k) for k in ("rev", "draft", "figures", "now")}
        return out

    def _drawn_preparation(self, coin, draft: "dict | None" = None) -> dict:
        from openinterests.orders import manual
        root = Path(self.service._momentum)
        d = manual.draft(root, coin) if draft is None else draft
        #: A BLANK TICKET OPENED FROM AN IDEA TAKES ITS SIDE (Vincent, 2026-11-21: « Oui sur un ticket vierge, sans écraser
        #: une préparation »): Market still — the idea has no entry type of its own, its bound is « Copy trade »'s Limit,
        #: with its levels. A preparation saved is never changed: its side stays its own
        side = _IDEA_SIDE.get() if d is None else None
        d = d or {"coin": coin, "direction": side or "long", "kind": "market"}
        blank = {"side": side} if side else {}
        live = self._traded_here()
        if live is not None and coin not in live:
            #: A MARKET THE ORDER'S NETWORK DOES NOT TRADE (D1): the block greyed, its press says why
            return {"coin": coin, "panel": "prepare", "draft": d, "rev": manual.revision(root, coin), "now": None,
                    "figures": None, "why": None,
                    "not_traded": True}
        got = self.service._prix_testnet(coin)
        now = None if got is None else Decimal(str(got[0]))
        price = Decimal(d["entry"]) if d.get("kind") == "limit" and d.get("entry") else (
            now if d.get("kind") == "market" else None)
        out = {"coin": coin, "panel": "prepare", "draft": d, "rev": manual.revision(root, coin),
               "now": None if now is None else str(now),
               "figures": None, "why": None, **blank}
        #: THE LEVELS A TICKET NEEDS (framing 74, lot 4): a SIGNED ticket's Target is optional (4A, no revision), its stop
        #: too under R8 (4B, `revision.stop_optional`) — then its size typed sizes it; the trader's own ticket keeps both
        #: (mandate §6.7: its circuit exits by them)
        #: THE TARGET REQUIRED ON THE TRADER'S TICKET ONLY (spotting story 7.3, AD-16's target rule; Vincent, 2026-12-17,
        #: `spot-manual-no-target`): any other account's ticket with a stop sizes from the stop alone (capital contract
        #: R8), signed or not — the trader's path byte for byte (`request.is_trader`; « single » mode is the trader's)
        from openinterests.account import request
        from openinterests.orders.revision import stop_optional
        signed = self._signed()
        unstopped = signed and stop_optional() and not d.get("stop")
        trader = request.is_trader(self._account(), root)
        if price is None or not d.get("stop") and not unstopped or not d.get("target") and trader:
            return out
        try:
            rec = manual.build(coin=coin, direction=d["direction"], entry={"kind": d["kind"], "price": str(price)},
                               stop=d.get("stop"), target=d.get("target"), now_ms=int(self.clock() * 1000))
            #: ITS RISK AND ITS LEVERAGE CHOSEN FOR THIS TRADE (R6 §2.2), as Approve will write them
            if d.get("risk"):
                rec["forced_risk_usd"] = d["risk"]
            #: A SIZE TYPED (Vincent, 2026-11-19): the size itself, its risk forced at each quote's limit
            #: (`sizing.size_at`) — the risk at this price the budget it is read with
            if d.get("size"):
                rec["forced_qty"] = d["size"]
                if d.get("stop"):
                    rec["forced_risk_usd"] = _risk_of(d["size"], price, d["stop"])
                else:
                    rec.pop("forced_risk_usd", None)        # no stop, no risk: the size alone (lot 4B)
            if d.get("lev"):
                rec["forced_leverage"] = int(d["lev"])
            elif unstopped:
                #: NO STOP, NO LEVERAGE CHOSEN (R8 §2.3 proposed): the one Hyperliquid holds for this market on the
                #: account, read — never a value of the product; unread, none (no order, its button says it)
                held = self._held_leverage(coin)
                if held:
                    rec["forced_leverage"] = held
        except manual.Refused as exc:
            return dict(out, why=str(exc)[:1].upper() + str(exc)[1:])
        circuit = self._circuit(coin)
        if isinstance(circuit, str):
            #: NEW ORDERS PAUSED, OR TESTNET UNREAD: the trade's own figures stay — its RR, its leverage (Portfolio mandate
            #: rev. 3 §1.6: the Leverage line stays) —, no size and no order
            from openinterests.execution import margin as mg
            from openinterests.app import ui
            from openinterests.ideas import recommendations as recs
            short, stop = rec["direction"] == "short", (Decimal(rec["stop"]) if rec.get("stop") else None)
            fig = {"rr": str(ui.rr_now(recs.as_plan(rec), price) or "—"), **self._leverages(rec, price, stop, short)}
            return dict(out, figures=fig, why=circuit[:1].upper() + circuit[1:])
        fig = self._manual_figures(rec, price, circuit["szd"])
        #: WHAT THE QUOTE READ OF THE ACCOUNT (its free margin), for the size gauge (`_gauge`): no second read
        seen: dict = {}
        #: A LIMIT ENTRY ON THE WRONG SIDE OF THE PRICE IS REFUSED (Vincent, 2026-11-25: « il faut refuser un limit buy
        #: s'il ne correspond à ce qui est voulu par le user »): it would fill at once, a taker's — never its idea's bound
        #: (« Copy trade », `manual.at_its_bound`, the bound as the server holds it: `_at_its_bound`). On the book the quote
        #: reads (the ask for a buy, the bid for a sell); without a quote, on the price the page read — nothing read for it
        from openinterests.orders import moves
        crossing = None if d.get("kind") != "limit" or self._at_its_bound(coin, d) else (
            lambda limit, at: moves.limit_refusal(short=d["direction"] == "short", limit=limit, price=at))
        if crossing and not fig.get("qty") and now is not None and crossing(d["entry"], now):
            #: AN ASSISTED ENTRY NO LONGER USABLE says it in its own words first (`manual.unusable`)
            return dict(out, figures=fig, why=manual.unusable(d) or crossing(d["entry"], now))
        if not fig.get("qty") and d.get("kind") == "limit" and now is not None:
            #: NO SIZE, NO QUOTE — no risk set (the whole-product review of 2026-11-21, SOL: the idea's card « ≈ 5.2 » at
            #: the price now, its ticket « 2.0 » at the bound): A LIMIT THE PRICE ALREADY REACHES FILLS AT ONCE all the
            #: same — its RR estimated at that price, « ≈ », as the card (`idea_card.rr_now`) and the quote's own rule below;
            #: one past its stop, the bound's, the quote refusing it when a size comes
            from openinterests.ideas import recommendations as recs
            from openinterests.app import ui
            short, lim = d["direction"] == "short", Decimal(d["entry"])
            stop = Decimal(rec["stop"]) if rec.get("stop") else None
            if ((now >= lim) if short else (now <= lim)) and not (
                    stop is not None and ((now >= stop) if short else (now <= stop))):
                fig = dict(fig, at_quote=True, rr=str(ui.rr_now(recs.as_plan(rec), now) or "—"))
        if fig.get("qty"):
            #: THE BLOCK SHOWS ITS QUOTE (manual trade mandate §0septies.2, §0octies): the trader's own rule at the book
            #: read for the page — what one press sends, as it is, or nothing
            from openinterests.execution import testnet as tn
            from openinterests.orders import sizing
            q, refused = self._draft_quote(coin, rec, d, seen)
            if d.get("size") and rec.get("forced_risk_usd"):
                fig = dict(fig, forced_usd=rec["forced_risk_usd"])
            if q is None:
                #: THE RULE REFUSES THE ORDER SHOWN — the free margin short (« Insufficient margin »), the book past
                #: the limit, a read that failed —: its button says it, never a size to press without its reason
                fig = dict(fig, why=refused or f"{_where()} could not be read")
                if sizing.unsized(refused):
                    #: NO SIZE THE ORDER WOULD SEND (scene S-A, 2026-11-19): the size at the quote's limit under
                    #: Hyperliquid's minimum — the Size line « — », as when the page's price gives none
                    fig = {k: v for k, v in fig.items() if k not in ("qty", "value", "risk")}
            #: NO QUOTE (the free margin short, a read failed): the Entry on the page's price, its side said first
            if q is None and crossing and now is not None and crossing(d["entry"], now):
                return dict(out, figures=fig, why=manual.unusable(d) or crossing(d["entry"], now))
            if q is not None:
                lim, est, qty = Decimal(q["limit_px"]), Decimal(q["book"]), Decimal(q["qty"])
                at = lim if d.get("kind") == "limit" else est
                short = d["direction"] == "short"
                #: ITS LIQ. PRICE AT THE QUOTE'S LEVERAGE AND PRICE (lot 4): what is sent, never the page's estimate
                fig = dict(fig, quote=q, qty=f"{qty.normalize():f}", lev=q["leverage"],
                           value=f"${(qty * at).quantize(Decimal(1)):,}",
                           liq=self._liq(at, q["leverage"], fig.get("lev_max"), short) or fig.get("liq"),
                           #: NO STOP, NO RISK (lot 4B): the quote carries none, the line says « — »
                           **({"risk": f"${Decimal(q['risk_usd']):,}"} if q.get("risk_usd") is not None else {}))
                #: A RISK CONFIRMED THE TRADING CAPITAL LOWERS AT THIS QUOTE (adversarial review of 8f3b0595, 3): the
                #: stop moved closer, or the price away, since it was confirmed: the size the capital's (`sizing.size_at`),
                #: less than the risk asks. Said by its Risk line, in place, at each quote; never a smaller risk in silence
                cap = fig.get("cap")
                if d.get("risk") and not d.get("size") and rec.get("stop") and cap and fig.get("risk"):
                    dist = abs(lim - Decimal(rec["stop"]))
                    top = sizing.floor_size(Decimal(str(cap)) / lim, circuit["szd"])
                    if dist and qty == top and sizing.floor_size(Decimal(str(d["risk"])) / dist, circuit["szd"]) > qty:
                        from openinterests.account import profile as _pf
                        fig = dict(fig, capped=_pf.money(Decimal(str(cap))))
                #: A LIMIT THE BOOK ALREADY REACHES FILLS AT ONCE, never beyond it (Trade Ideas mandate §5.3, the plan's
                #: bound held until the book): its RR, risk and value estimated at the quote read — « ≈ » —; its size the
                #: limit's, as any limit's; the fill itself read on the position
                if d.get("kind") == "limit" and ((est >= lim) if short else (est <= lim)) and not rec.get("stop"):
                    #: A LIMIT WITHOUT A STOP THE BOOK REACHES (lot 4B): its side said as any limit's; its value at the
                    #: quote read
                    side = crossing(q["limit_px"], q["book"]) if crossing else None
                    if side:
                        return dict(out, figures=dict(fig, quote=None), why=manual.unusable(d) or side)
                    fig = dict(fig, at_quote=True, value=f"${(qty * est).quantize(Decimal(1)):,}")
                elif d.get("kind") == "limit" and ((est >= lim) if short else (est <= lim)):
                    from openinterests.ideas import recommendations as recs
                    from . import ui
                    stop = Decimal(rec["stop"])
                    if (est >= stop) if short else (est <= stop):
                        #: A LIMIT THAT WOULD FILL BEYOND ITS STOP (mandate §5.4; independent review, UX-I2): refused with
                        #: the existing reason, never an order that opens past its own stop
                        return dict(out, figures=dict(fig, quote=None),
                                    why=f"the price is not {'below' if short else 'above'} the stop {rec['stop']}")
                    #: THE LIMIT THE QUOTE SENDS, ON THE BOOK IT READ — the ask for a buy, the bid for a sell
                    side = crossing and crossing(q["limit_px"], q["book"])
                    if side:
                        return dict(out, figures=dict(fig, quote=None), why=manual.unusable(d) or side)
                    fig = dict(fig, at_quote=True, rr=str(ui.rr_now(recs.as_plan(rec), est) or "—"),
                               risk=f"${(qty * abs(est - stop)).quantize(Decimal('0.01')):,}",
                               value=f"${(qty * est).quantize(Decimal(1)):,}")
        #: AN ASSISTED PRICE NO LONGER USABLE says why first: Review order waits for the trader's choice
        fig = self._gauge(coin, fig, rec, price, circuit["szd"], seen)
        return dict(out, figures=fig, why=manual.unusable(d) or fig.get("why"))

    def _gauge(self, coin, fig: dict, rec: dict, price, szd: int, seen: dict) -> dict:
        """THE SIZE GAUGE'S 100 % (framing 88, C15, Vincent 2026-12-08: « une sorte de jauge […] max, 50 %, 25 % »): the
        largest size the ticket accepts, by the served rules only — with a stop, `sizing.size_at` unforced (the Profile's
        max loss at this stop, the trading capital, the daily move), without one the trading capital —, then the margin
        `margin.choose` asks at the leverage in force (value ÷ leverage at most `HEADROOM` × the free margin), rounded
        down to the asset's step; the bound it is, named (`size_max_by`), said nowhere (C17: no ⓘ beside the gauge). At the
        quote's limit when there is one, else at the ticket's price. NO GAUGE WITHOUT THE FREE MARGIN READ, nor a leverage: never a
        100 % the margin would refuse. Nothing here bounds an order: a size the gauge gives is a size typed, judged by the
        quote as any other (`sizing._forced_size`, `_typed_size`, `margin.choose`)."""
        from openinterests.ideas import recommendations as recs
        from openinterests.account import profile
        from openinterests.orders import sizing
        from openinterests.orders.relay import Wanted
        from openinterests.execution import margin as mg
        q = fig.get("quote") or {}
        lev = q.get("leverage") or fig.get("lev")
        #: AT THE PRICE THE SERVER JUDGES THE SIZE AT (adversarial review of 9661b0df, 2): the quote's limit, else the
        #: limit the quote would take (`sizing.entry_limit`: a Market long 0.2 % over the ask, a short under the bid), read
        #: by the quote's attempt or here — never the page's price, which a Market's limit is above
        free = seen.get("free")
        if free is None and self._signed() and lev:
            try:
                free = self.trading.free(self._account(), coin)
            except Wanted:
                raise
            except Exception:                               # noqa: BLE001 — unread: no gauge, never a guess
                free = None
        if free is None or not lev:
            return fig
        at = (Decimal(str(q["limit_px"])) if q.get("limit_px") else seen["at"] if seen.get("at")
              else self._entry_at(coin, rec, szd))
        if at is None or at <= 0:
            return fig
        root = Path(self.service._momentum)
        top, by, auto = None, None, False
        if rec.get("stop"):
            unforced = profile.attach(root, recs.as_plan({k: v for k, v in rec.items()
                                                          if k not in ("forced_risk_usd", "forced_qty")}))
            top, by = sizing.size_by(unforced, at, szd)
            if top is not None:
                #: THE PROFILE'S OWN SIZE: a size cleared is sized again to it at each quote (`size_max_auto`)
                auto = True
            elif unforced.get("risk_unset") != profile.NO_RISK:
                return fig                                  # under the minimum, or no price above the stop: none
        if top is None and fig.get("cap"):
            #: WITHOUT A STOP, OR NO MAX LOSS SET: a size typed, the trading capital its one bound (`_typed_size`)
            top = sizing.floor_size(Decimal(str(fig["cap"])) / at, szd)
            by = sizing.BY_CAPITAL
        room = sizing.floor_size(Decimal(str(free)) * mg.HEADROOM * int(lev) / at, szd) if free > 0 else Decimal(0)
        if top is None or room < top:
            top, by, auto = room, "margin", False
        if top <= 0:
            return fig
        qty = Decimal(str(fig["qty"])) if fig.get("qty") else Decimal(0)
        pct = min(100, int((qty * 100 / top).to_integral_value(rounding="ROUND_HALF_UP")))
        return dict(fig, size_max=f"{top.normalize():f}", size_max_by=by, size_pct=pct, size_max_auto=auto)

    def _entry_at(self, coin, rec: dict, szd: int) -> "Decimal | None":
        """THE LIMIT A QUOTE OF THIS TICKET WOULD TAKE NOW (`quotes.quote`): a prepared limit's own price; a Market's
        `sizing.entry_limit` over the ask read now (a short's `short_entry_limit` under the bid), never past its sheet's
        limit; None when it cannot be read — no gauge, never a 100 % at another price."""
        from openinterests.ideas import recommendations as recs
        from openinterests.notify import recommendations as rt
        from openinterests.orders import sizing
        from openinterests.orders.relay import Wanted
        account = self._account()
        if not account:
            return None
        try:
            fiche, why = rt.prepared_sheet(rec, 0, int(self.clock()), account=account, sz_decimals=szd,
                                           root=Path(self.service._momentum))
            if fiche is None and why == sizing.NO_SIZE:
                #: NO STOP AND NO SIZE YET (framing 88, C17, Vincent 2026-12-08: « Ça, ça doit être toujours le même
                #: bloc »): the sheet's limit asked with a nominal size — twice Hyperliquid's minimum at the ticket's
                #: price, on the asset's step —, its limit the plan's (`sizing.max_price`, a limit's own price), which
                #: no size changes; the gauge's 100 % then sized at it as any other
                fiche, _why = rt.prepared_sheet(dict(rec, forced_qty=str(self._nominal(rec, szd))), 0, int(self.clock()),
                                                account=account, sz_decimals=szd, root=Path(self.service._momentum))
            if fiche is None:
                return None
            if fiche.get("tif"):
                return Decimal(str(fiche["limit_px"]))
            short = sizing.is_short(recs.as_plan(rec))
            levels = self._noting(coin, self.service._read_testnet)({"type": "l2Book", "coin": coin})["levels"]
            book = Decimal(str(levels[0][0]["px"] if short else levels[1][0]["px"]))
            return self._limit_of(book, szd, fiche["limit_px"], short)
        except Wanted:
            raise
        except Exception:                                   # noqa: BLE001 — unread: no gauge, never a guess
            return None

    @staticmethod
    def _nominal(rec: dict, szd: int) -> Decimal:
        """A SIZE ONLY TO READ A SHEET'S LIMIT (`_entry_at`): twice Hyperliquid's minimum at the ticket's price, rounded
        up to the asset's step — never sent, never shown."""
        from openinterests.ideas import recommendations as recs
        from openinterests.orders import sizing
        px = Decimal(str(recs.as_plan(rec)["execution"]["suggested"]["entry_price"]))
        step = Decimal(1).scaleb(-szd)
        return (2 * sizing.MIN_NOTIONAL_USD / px / step).to_integral_value(rounding="ROUND_CEILING") * step

    @staticmethod
    def _limit_of(book, szd: int, limit_px, short: bool) -> "Decimal | None":
        """`quotes.quote`'s limit at `book`, as it computes it."""
        from openinterests.orders import sizing
        lim = (sizing.short_entry_limit(book, szd, limit_px) if short else sizing.entry_limit(book, szd, limit_px))
        return None if lim is None else Decimal(str(lim))

    #: THE QUOTES THE BLOCK SHOWED, by coin, kept a little while: one press sends the one it names (§0octies)
    SHOWN_KEPT_MS, SHOWN_KEPT_N = 120_000, 16

    @staticmethod
    def _draft_key(d: dict) -> tuple:
        """A QUOTE IS ITS PREPARATION'S: its prices, its risk, its size, its leverage — AND ITS IDEA, its origin and the
        bound « Copy trade » set (Codex adversarial review of 10075c88: a limit quoted without an idea, an origin then
        attached, kept its quote, whose plan carries no idea levels — the bound's pass granted, the dead-idea guard
        reading nothing)."""
        return tuple(str(d.get(k) or "") for k in ("direction", "kind", "entry", "stop", "target", "risk", "size",
                                                   "lev", "bound")) + (json.dumps(d.get("origin"), sort_keys=True),)

    def _at_its_bound(self, coin, d: dict) -> bool:
        """« COPY TRADE »'S LIMIT AT ITS IDEA'S BOUND (`manual.at_its_bound`), THE BOUND AS THE SERVER HOLDS IT (Codex
        adversarial review of #1540: the origin and the bound in the preparation are the page's, a page can forge them):
        the live idea its origin names, read from the ideas' book by a renderer (`pages.live_idea`: the order path never
        imports the ideas), judged here on the order path (`manual.idea_bound`: its market, its side, its end now, its
        levels in the origin). A preparation claiming no pass reads nothing."""
        from openinterests.orders import manual
        if not (d.get("origin") and d.get("kind") == "limit" and d.get("bound")):
            return False
        origin = d.get("origin") or {}
        if manual.is_signal(origin):
            #: A TRADE SIGNAL'S « COPY TRADE » (its bound the zone's worst price): the registry's, read here — files only;
            #: what decides whether it may be sent now is the pre-send control (`_signal_refusal`), never this pass
            from openinterests.ideas import hypotheses_pass as hp
            held = hp.signal_bound(Path(self.service._momentum), coin, origin["signal"], d.get("direction"))
            return manual.at_its_bound(d, held)
        from . import pages
        held = manual.idea_bound(pages.live_idea(Path(self.service._momentum), origin.get("idea")), origin, coin=coin,
                                 direction=d.get("direction"), now_ms=int(self.clock() * 1000))
        return manual.at_its_bound(d, held)

    def _draft_quote(self, coin, rec, d, seen: "dict | None" = None) -> "tuple[dict | None, str]":
        """THE PREPARATION'S QUOTE: its sheet as Approve would propose it (`prepared_sheet`), its plan as the send reads
        it (`trader.plan_of`, at the send), quoted by the trader's rule (`quotes.quote`) on the reads the page holds —
        a Market's estimate (the book) and ceiling (its limit), the size at the ceiling, the isolated leverage. Kept
        under its id for the press; `(None, why)` when it cannot be computed — the rule's refusal, the free margin short
        among them, said by the block's button —, nothing kept."""
        import uuid
        from openinterests.ideas import recommendations as recs
        from openinterests.notify import recommendations as rt
        from openinterests.account import profile
        from openinterests.orders import quotes, sizing
        root = Path(self.service._momentum)
        now_ms = int(self.clock() * 1000)
        #: NO REASON DROPPED (scene S-A, 2026-11-19: the sheet's « under Hyperliquid's minimum » was, and « Place
        #: order » stood greyed with no word): every way to no quote says why — a read that failed, in its own words
        unread = f"{_where()} could not be read"
        account = self._account()
        if not account:
            return None, unread
        try:
            circuit = self._circuit(coin)
            if isinstance(circuit, str):
                return None, circuit
            fiche, why = rt.prepared_sheet(rec, 0, now_ms // 1000, account=account, sz_decimals=circuit["szd"],
                                           root=root)
            if fiche is None:
                return None, why or unread
            #: AS THE SEND READS IT (`trader.plan_of`): a manual trade is sized without a trading capital (R6 §2.2)
            cap = profile.allocated(root)
            signed = self._signed()
            #: SIGNED, ITS IDEA'S ORIGIN AND LEVELS IN ITS PLAN: what judges the idea dead at the relay (`entry_still`)
            raw = recs.as_plan(dict(rec, idea=d["origin"]) if signed and d.get("origin") else rec, now_ms, (),
                               attempt=None)
            plan = dict(raw)
            if cap:
                plan["reference_capital_usd"] = cap["amount"]
            plan = profile.attach(root, plan)
            if plan.get("risk_unset"):
                return None, plan["risk_unset"]
            got = self._quote_inputs(coin, plan)
            if isinstance(got, str):
                return None, got or unread
            book, szd, top, free = got
            if seen is not None:
                seen["free"] = free
                #: THE LIMIT THIS QUOTE TAKES, for the gauge's 100 % when the quote is refused (`_gauge`)
                seen["at"] = (Decimal(str(fiche["limit_px"])) if fiche.get("tif")
                              else self._limit_of(book, szd, fiche["limit_px"], sizing.is_short(plan)))
            q, why = quotes.quote(plan, book=book, sz_decimals=szd, limit_px=fiche["limit_px"], free=free,
                                   max_leverage=top, sealed_qty=fiche.get("quantity"), prepared=fiche.get("tif"))
        except Exception:                                   # noqa: BLE001 — no quote, nothing kept, nothing sent
            return None, unread
        if q is None:
            return None, why or unread
        q = dict(q, id=uuid.uuid4().hex)
        if signed:
            plans = self._per_account("plans")
            plans[q["id"]] = (raw, fiche.get("quantity"))
            while len(plans) > 4 * self.SHOWN_KEPT_N:
                plans.pop(next(iter(plans)))
        kept = self._per_account("shown").setdefault(coin, {})
        kept[q["id"]] = (q, self._draft_key(d), now_ms)
        for old in [k for k, (_q, _d, at) in kept.items() if now_ms - at > self.SHOWN_KEPT_MS]:
            kept.pop(old, None)
        while len(kept) > self.SHOWN_KEPT_N:
            kept.pop(next(iter(kept)))
        return q, ""

    def place(self, coin, quote_id) -> dict:
        """ONE PRESS (manual trade mandate §0septies.2, §0octies): the figures the block showed (`quote_id`), sent as
        they are while they can be (`quotes.sendable`, at Confirm); else nothing is sent and the new figures are shown,
        for the next press. A quote not known — older, another preparation's, the service restarted — sends nothing:
        the block shows its figures again. A trade already live is never sent twice."""
        from openinterests.orders import manual
        from openinterests.orders import quotes
        root = Path(self.service._momentum)
        if not isinstance(coin, str) or not coin:
            return {"ok": False, "say": "Nothing to place.", "state": {}}
        if manual.live(root, coin, self.service._approval_dir) is not None:
            return {"ok": False, "say": "Already placed.", "state": self.asset(coin)}
        d = manual.draft(root, coin) or {}
        got = (self._per_account("shown").get(coin) or {}).get(quote_id) if isinstance(quote_id, str) else None
        if got is None or got[1] != self._draft_key(d) or int(self.clock() * 1000) - got[2] > self.SHOWN_KEPT_MS:
            return {"ok": False, "say": NEW_FIGURES, "state": self.asset(coin)}
        shown = got[0]
        out = self.approve_asset(coin)
        st = out.get("state") or {}
        f = self._plan(st["plan_id"]) if out.get("ok") and st.get("plan_id") else None
        proposition = self._proposal(f) if f else None
        if proposition is None:
            return out
        #: THE FIGURES THE BLOCK SHOWED, recorded as shown under their own id: Confirm sends them as they are, or
        #: shows new ones (`Service.coter`)
        quotes.record(self.service._approval_dir, proposition["intention_id"], shown, quotes.SHOWN, via="press",
                      now_ms=int(self.clock() * 1000))
        self._per_account("shown")[coin].pop(quote_id, None)
        sent = self.press(st["plan_id"], "confirm", quote_at=shown["id"])
        return {**sent, "state": self.asset(coin)}

    # -- a beta account's own trading, signed by its browser (trading plan, lot L2) ------------------------------------

    def lock(self):
        """THE LOCK A REQUEST'S DESK WORK TAKES (lot L2; the simulated load of 2026-11-20: 19 of 20 entries « Not placed »,
        their checks read one account after another under the one press lock): a signed account's, its own — two
        tabs of one account never cross, two accounts never wait on each other —; the trader's, a visitor's, « single »
        mode's, the press lock itself, byte for byte (mandate §6.7). Never a lock dropped: one may be held."""
        key = (self._account() or "").lower()
        if not key or not self._signed():
            return self.service._verrou
        with self._accounts_guard:
            return self._accounts_locks.setdefault(key, threading.RLock())

    def _signed(self) -> bool:
        """THE REQUEST'S ACCOUNT TRADES BY ITS OWN SIGNATURE (trading plan §2, the one switch): signed trading configured
        and an account other than the trader's — the trader's keeps today's path, byte for byte (mandate §6.7)."""
        from openinterests.account import request
        return (self.trading is not None and request.mode() == request.SESSION
                and not request.is_trader(self._account(), self.service._momentum))

    def shown_view(self, coin, *, reads=None, held=False, fill=False, kept=None, **asked) -> dict:
        """AN ASSET'S VIEW AS ITS PAGE ASKS IT (lot L5; mandate §4.3): a beta account's drawn by today's code from what its
        browser read of its account at Hyperliquid (`Trading.shown`: the reads it lacks named to the page, never made
        here), with its positions no stop protects (the banner, `ui.LIVE_JS`). `held`: the page was following a position
        — found flat, its stop triggered is said (Codex's review of 7c09d8e8). The trader's: today's view."""
        #: THE ALERT'S LINK OPENED (`?spot=`, AD-17): logged before anything the view draws or leaves out
        self.spot_opened(coin)
        if not self._signed():
            return self.asset_view(coin, **asked)
        from openinterests.orders.relay import Unseen, Wanted
        account = self._account()
        #: ITS FILLS AS ITS PAGE LATELY GAVE THEM (the browser's reads of 2026-11-20: 20 units every 5 s for its fees so
        #: far): read again once they no longer add up to the position (`_signed_net`) or past GIVEN_MS
        kept = self.trading.given(account, "userFillsByTime") if kept is None else kept
        with self.trading.shown(account, reads, fill=fill, kept=kept, once=("userFillsByTime",)) as got:
            got["held"] = held
            try:
                #: THE TOP BAR'S ORDERS (framing 88, C21) NAMED WITH THE VIEW'S FIRST READS: never a round of their own
                if not fill and self.trading.enabled(account):
                    self.trading.named(self.trading.bar_orders(account))
                out = self.asset_view(coin, **asked)
                #: THE ACCOUNT'S DEXES NOT ALL READ (`Unseen`; Codex adversarial re-pass on 9608f53a): the view drawn,
                #: its position's gestures with it — the banner as it was
                with suppress(Unseen):
                    out["nostop"] = self.trading.unprotected(account) if self.trading.enabled(account) else []
                #: THE ACCOUNT'S POSITIONS UNDER THE CHART AND IN THE TOP BAR (framing 74, lot 1): from the same reads,
                #: never the asset's alone — its Positions tab the account's, its count theirs, the tab it opens on
                #: Positions while the account holds one (else Orders with an order open, else Data; History from the
                #: Journal)
                #: A VIEW ITS PAGE ASKED ONLY (`fill` False): a ticket drawn after a change reads here what its page did
                #: not give — never the bar's figures, the read budget's ticket kept (`tests/test_entry_budget_compartments`)
                if self.trading.enabled(account):
                    #: UNREAD, OR A TICKET'S ANSWER (`fill`), WHAT IS SHOWN STAYS: the asset's own position never written
                    #: over the account's (second review of lot 1)
                    out.get("panes", {}).pop("Positions", None)
                    out.get("counts", {}).pop("Positions", None)
                    if not fill:
                        try:
                            _account_tab(out, self.trading.account_read(account))
                        except (Unseen, ArithmeticError, KeyError, TypeError, ValueError):
                            #: NOT READ, SAID (framing 74, lot 3, criterion 9): its lines greyed, none of their gestures
                            #: offered on figures no longer known (`ui.LIVE_JS`, `oiAccountUnread`)
                            out["account_unread"] = True
                else:
                    out["account"] = None                        # no top bar for an account not trading here
            except Wanted:
                out = {}
        return self.trading.said(got, out)

    def _quote_inputs(self, coin, plan):
        """A QUOTE'S INPUTS (`Service.quote_inputs`); a beta account's free margin its own, as its mode states it (its
        reads sent together, `Trading.free`), its market's size decimals and maximum leverage Hyperliquid's markets as
        its trading keeps them (`Trading.universe`: `meta`, the first half of `metaAndAssetCtxs`, kept an hour) — THE
        BOOK READ LAST (Codex adversarial re-pass on 69f34794: read beside a slow balance, an entry was approved on a
        book read before the market crossed its stop)."""
        if not self._signed():
            return self.service.quote_inputs(coin, plan, self._noting(coin, self.service._read_testnet), free=None)
        universe = self.trading.universe(coin)
        free = self.trading.free(self._account(), coin)       # on its dex (lot H3)

        def read(body):
            if body == {"type": "metaAndAssetCtxs"}:
                return {"universe": universe}, None
            return self.service._read_testnet(body)
        return self.service.quote_inputs(coin, plan, self._noting(coin, read), free=free)

    def _books(self):
        """THE DESK'S BOOKS (S5.4, AD-96), built once: the refresh reads through the order network's raw reader — the
        service's `_reader` unwrapped of `budget.reader` (its `__wrapped__`), resolved at each read — so the pages'
        share never pays for it; it spends on the background's pacer instead (`preorder.book`)."""
        if self.books is None:
            from openinterests.preorder import book
            service = self.service

            def raw(body):
                reader = service._reader
                return getattr(reader, "__wrapped__", reader)(body)
            with _BOOKS_START:
                if self.books is None:
                    self.books = book.Books(service._momentum, post=raw)
        return self.books

    def _raw_info(self):
        """The order network's raw info reader, resolved at each read (`_books`' own): the pages' share never pays."""
        service = self.service

        def raw(body):
            reader = service._reader
            return getattr(reader, "__wrapped__", reader)(body)
        return raw

    def _depth(self):
        """THE KEPT DEPTH (S6, AD-115), built and its thread started once, only when the packaged catalogue version holds
        an I5 swing row; None otherwise (I5 swing then reads no depth: not applicable)."""
        if self.depth is None:
            from openinterests.preorder import catalogue as cm, depth
            if cm.load().row("I5", "swing") is None:
                return None
            with _BOOKS_START:
                if self.depth is None:
                    self.depth = depth.Depth(self.service._momentum, post=self._raw_info())
            self.depth.start()
        return self.depth

    def _noting(self, coin, read):
        """`read`, each `l2Book` answer of `coin` it gives kept in the desk's books (S5.4: the review's book is the
        quote's own read, AD-96); the answer given back as read, a note that fails never felt by the quote."""
        def noted(body):
            got = read(body)
            if isinstance(body, dict) and body.get("type") == "l2Book" and body.get("coin") == coin:
                try:
                    self._books().note(coin, got, int(self.clock() * 1000), body.get("nSigFigs"))
                except Exception:                           # noqa: BLE001 — the quote never pays for its note
                    log.exception("book not noted: %s", coin)
            return got
        return noted

    def _signed_asset(self, coin) -> dict:
        """A BETA ACCOUNT'S ASSET: its position as Hyperliquid holds it, read now; else its preparation as today's, its
        press « Enable trading » until the account's agent is approved and alive."""
        from openinterests.execution import margin
        account = self._account()
        #: ITS POSITION AND ORDERS READ AT ONCE, EACH ONCE FOR THE WHOLE VIEW (L3 + L4 scene, 2026-11-18: read three
        #: times, one after another — the block's, the position's, the pause's)
        #: AFTER A GESTURE, ITS LAST READ-BACK (`Trading.reading`): the position and orders its relay read after its send
        #: WITH THE PAUSE'S FIRST READS (lot H3, `Trading.pause_reads`): a view's browser asked them in its first round
        #: AND ITS FILLS SINCE ITS ENTRY, an open record's (its fees so far, `_signed_net`; read before by the pause)
        rec = self.trading.opened(account, coin) or {}
        with self.trading.reading(account):
            self.trading._read([margin.state_query(account, coin), margin.orders_query(account, coin)] + (
                self.trading.pause_reads(account) if self.trading.enabled(account) else []) + (
                [_fills_since(account, rec)] if rec.get("at") else []))()
            return self._signed_asset_read(coin, account)

    def _signed_asset_read(self, coin, account) -> dict:
        from openinterests.app import asset_page
        from openinterests.execution import margin
        book =[o for o in self.trading._info(margin.orders_query(account, coin)) if o.get("coin") == coin]
        #: ITS LIMIT RESTING (lot L3), by the cloid its entry recorded: the order on the book (08), or the rest of a part
        #: filled (09)
        rec = self.trading.opened(account, coin) or {}
        resting = next((o for o in book if rec.get("gtc") and o.get("cloid") == rec["cloids"]["entry"]), None)
        held = self._signed_position(coin, book, resting)
        if held is not None:
            return held
        go = self.trading.sending(account, coin)
        if go is not None:
            #: ITS ENTRY UNDER WAY: what is sent, its button carrying the wait (Vincent, 2026-11-18) — any redraw says so
            return {"coin": coin, "panel": "sending", "signed": True, "resume": go["resume"],
                    "trade": {"direction": "long" if go["long"] else "short", "stop": go["stop"], "target": go["target"]},
                    "quote": {"qty": go["qty"], "leverage": go["leverage"]}}
        if resting is not None:
            #: UX-B1 08, « no change »: today's order on the book, its size the rest read now; « Cancel order »; ITS PRICES
            #: AS HYPERLIQUID HOLDS THEM, each open to « Modify order » (lot L4) — after a change half applied, the truth
            stops = [o for o in book if o.get("isPositionTpsl") and str(o.get("orderType", "")).startswith("Stop")]
            #: EACH LEVEL AS IT RESTS, ELSE ITS RECORD'S — NONE WHEN THE ORDER CARRIES NONE (framing 74, lot 4): « — »
            tps = [o for o in book if rec["cloids"].get("target") and o.get("cloid") == rec["cloids"]["target"]]
            qty, lim = Decimal(str(resting["sz"])), Decimal(str(resting["limitPx"]))
            stop = Decimal(str(stops[0]["triggerPx"])) if stops else (Decimal(rec["stop"]) if rec.get("stop") else None)
            target = Decimal(str(tps[0]["triggerPx"])) if tps else (Decimal(rec["target"]) if rec.get("target") else None)
            px = lambda x: None if x is None else f"{x.normalize():f}"                         # noqa: E731
            from openinterests.orders.relay import strategy_trade
            return {"coin": coin, "panel": "prepared", "signed": True, "cancel": "Cancel", "lev": rec["leverage"],
                    "on_book": True,
                    #: A STRATEGY'S ORDER, ITS OWN KEY (Mainnet, 2026-11-29: under `strategy`, the header's signal line
                    #: read the relay's `True` as a strategy's dict and every view of the page failed)
                    "idea_order": strategy_trade(rec),
                    #: A LIMIT, SAID SO (review 85, Vincent, 2026-12-01: « je ne vois pas l'entry de l'order sur le
                    #: chart »): without its `kind` the chart took the order for no entry — its stop and Target drawn,
                    #: its price never (`asset_page.chart_payload`)
                    "trade": {"direction": "long" if rec["long"] else "short", "kind": "limit", "limit": px(lim),
                              "stop": px(stop), "target": px(target), "rr": asset_page._rr_text(lim, stop, target)},
                    "risk": None if stop is None else asset_page._usd(qty * abs(lim - stop)),
                    "size": f"{qty.normalize():f} {ui_short(coin)} · ${(qty * lim).quantize(Decimal(1)):,}"}
        #: FLAT, NOTHING RESTING: ITS HISTORY RECONCILED WHEN A TRADE OF IT IS NOT YET FINAL (Fable's design of
        #: 2026-11-23, C1 — a stop triggered at Hyperliquid, a close made elsewhere; nothing read otherwise)
        self.trading.reconcile_unfinished(account, coin)
        #: A NEW PRICE AT THE PRESS (Vincent, 2026-11-19: « New price - confirm again »): its block until pressed or
        #: cancelled — while the account trades here, its entries not paused
        again = self._requoted(coin)
        if again is not None and self.trading.enabled(account) and not self._entries_why(account):
            return again
        out = dict(self._preparation(coin), signed=True)
        #: FLAT AFTER A POSITION THE PAGE FOLLOWED: its stop triggered, all sold, said once (UX-B1 20)
        if (getattr(self.trading._tl, "shown", None) or {}).get("held"):
            said = self._triggered(account, coin, book, rec)
            out.update({"said": said} if said else {})
        if not out.get("not_traded") and not self.trading.enabled(account):
            out["why"] = asset_page.ENABLE
        elif not out.get("not_traded") and (refused := self._entries_why(account)):
            #: UX-B1 10: a position without a stop, on any market (R7) — or the account not read whole, its own word (R8)
            out["why"] = refused
        elif not out.get("not_traded") and not out.get("why"):
            #: A LEVEL NOT SET IS NAMED BY THE BUTTON (manual-trade mandate §1.3, « motif court »; live on Testnet,
            #: 2026-11-19: a Limit without its Target, « Place order » greyed with no word) — the first row missing, in
            #: the ticket's order. Signed only: the trader's validated references keep their greyed « Place order »
            out["why"] = asset_page.missing_level(out.get("draft") or {})
        return out

    def _entries_why(self, account) -> str:
        """THE TICKET'S REFUSAL OF AN ENTRY, "" none: a position without a stop on any market (`PAUSED`) — or the
        account's dexes not all read (`Unseen`, Codex adversarial re-pass on 9608f53a), refused as its press would be,
        never a view refused: under R7 the pause, as ever; under R8, which has no pause, its true cause (`ACCOUNT_UNREAD`;
        adversarial review of R8's final text, finding 2)."""
        from openinterests.app import asset_page
        from openinterests.orders.relay import Unseen
        from openinterests.orders.revision import stop_optional
        try:
            return asset_page.PAUSED if self.trading.paused(account) else ""
        except Unseen:
            return asset_page.ACCOUNT_UNREAD if stop_optional() else asset_page.PAUSED

    def _signed_net(self, account, coin, hl, opened, pos) -> dict:
        """A SIGNED POSITION'S FEES AND FUNDING SO FAR (scene S-A rehearsal, 2026-11-19: « unknown » on an open position;
        mockup UX-B1 07 shows them): its fees the fills since it opened — from its entry's, by the cloid its record keeps,
        until now (`orders.journal`'s own chaining) —, the account's fills since its press (`_fills_since`, the read
        « Stop triggered » makes too) as the request already holds them, never read for this figure alone; its funding Hyperliquid's `cumFunding.sinceOpen` (`testnet.provisional`).
        Its opening not among them, or no record of ours: {} — « unknown », never a figure made up."""
        from openinterests.orders import journal
        from openinterests.account import history as account_history
        from openinterests.app import market_page as market
        from openinterests.execution import testnet
        from openinterests.orders import sizing
        cloid = opened.get("cloid") or (opened.get("cloids") or {}).get("entry")
        if not cloid or not opened.get("at"):
            return {}
        #: A FIGURE FOR DISPLAY ONLY NEVER MAKES THE VIEW WAIT (Codex adversarial review of 3273ce2b and its re-pass): the
        #: fills the request already holds — given by its browser, or read and answered in it —, never a read of its own;
        #: ITS FILLS SINCE ITS ENTRY, read with the view's first reads (`_signed_asset`), as its page lately gave them.
        #: ITS LIMIT, ACCEPTED (Codex re-pass on d87fc19e, proportionate review: a figure for display): the page reads the
        #: fills and the position together, not at one instant — a reduce and re-add of the same size between the two
        #: snapshots leaves their fee unseen until the next read, five seconds on
        body = _fills_since(account, opened)
        rows = self.trading.held(body)
        #: A PAGE AT HYPERLIQUID'S CAP MAY MISS A FILL OF THE POSITION (Codex adversarial review of 3273ce2b): unknown
        if not isinstance(rows, list) or len(rows) >= account_history.FILLS_CAP:
            return {}
        #: A FILL WITHOUT WHAT ITS FEE IS CHAINED BY (`journal._segment`): « unknown » — a figure for display never
        #: breaks the view it is drawn in (journey of a stop triggered in part, 2026-11-19: its fill named no `tid`, the
        #: asset's view answered 500 and the page never drew « Stop triggered »)
        rows = [x for x in rows if isinstance(x, dict) and x.get("coin") == coin]
        if any(any(x.get(k) is None for k in _FILL_KEYS) for x in rows):
            return {}
        rows = sorted({x["tid"]: x for x in rows}.values(), key=lambda x: int(x["time"]))
        xs, flat = journal._segment({"coin": coin, "long": hl["size"] > 0, "at": opened["at"], "cloid": cloid}, rows, set())
        if not xs or flat is not False or sum((Decimal(str(x["sz"])) * (1 if x["side"] == "B" else -1) for x in xs),
                                              Decimal(0)) != hl["size"]:
            if self.trading.stale(body):
                self.trading.want(body)                 # its page's fills of earlier: not the position's now — asked
            return {}
        fees = sum((Decimal(str(x["fee"])) for x in xs), Decimal(0))
        got = testnet.provisional(unrealized=hl.get("pnl"), since_open=hl.get("since_open"), entry_fees=fees,
                                  risk=pos["risk"])
        return dict(got, fees_usd=market._q(fees))

    def _signed_position(self, coin, book, resting=None) -> "dict | None":
        """A BETA ACCOUNT'S POSITION ON THE ASSET, read now at Hyperliquid — size, entry, P&L, leverage, liquidation, and
        its stop and Target as they rest (the position's TP/SL, its whole size) —, drawn by today's renderers
        (`_held_view`; mockup 07, « no change »). Its initial stop the entry's (`orders.state`), else the stop resting.
        Its fees and funding so far read (`_signed_net`). None flat."""
        from openinterests.execution import margin
        from openinterests.app import market_page as market, web
        account, read = self._account(), self.trading._info
        hl = market.parse_account(read(margin.state_query(account, coin)))["positions"].get(coin)
        if not hl or not hl["size"]:
            return None
        from openinterests.orders import protections as P
        size, short = abs(hl["size"]), hl["size"] < 0
        #: ITS STOPS AS HYPERLIQUID MARKS THEM (lot L5, §6.5): only an active one protects — one attached to a limit not
        #: yet filled waits, and the position is « Not protected »
        stops = P.stops(coin, hl["size"], book)
        tps = [o for o in book if o.get("reduceOnly") and o.get("isTrigger")
               and str(o.get("orderType", "")).startswith("Take Profit")]
        from datetime import datetime, timezone
        opened = self.trading.opened(account, coin) or {}
        #: SAID TO A PAGE THAT WAS FOLLOWING IT PROTECTED (`held`; Codex adversarial review of 5a90aa3c: never again on a
        #: later visit — the lasting state is « Set stop › » and the banner)
        held_ = (getattr(self.trading._tl, "shown", None) or {}).get("held")
        said = None if stops or not held_ else self._triggered(account, coin, book, opened)
        at_ms = opened.get("at") or int(self.clock() * 1000)
        #: OPENED ELSEWHERE, NO STOP RESTING: no R, no stop shown — never one made up (the computation's stop is its
        #: liquidation, or half or twice its entry, and nothing of it is shown)
        unknown = not opened.get("stop") and not stops
        first = opened.get("stop") or (stops[-1]["triggerPx"] if stops else hl["liq"] or hl["entry"] * Decimal(2 if short else "0.5"))
        fiche = {"instrument": coin, "direction": "short" if short else "long", "status": "active",
                 "target": {"price": tps[-1]["triggerPx"] if tps else opened.get("target") or str(hl["entry"])},
                 "initial_stop": str(first), "execution": {"state": "declared", "declared": {
                     "at": datetime.fromtimestamp(at_ms / 1000, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                     "entry_price": str(hl["entry"]), "size": str(size)}}}
        if resting is not None:
            #: A LIMIT FILLED IN PART (UX-B1, 09): its rest, today's « Order » row and « Cancel the rest »
            fiche["partial"] = {"qty": str(resting["origSz"]), "rest": str(resting["sz"]), "px": str(resting["limitPx"])}
        orders = ([{"intent": "protect", "open": True, "trigger": Decimal(str(o["triggerPx"])),
                    "qty": size if o.get("isPositionTpsl") else Decimal(str(o["sz"]))} for o in stops]
                  + [{"intent": "take_profit", "open": True} for o in tps])
        got = self.service._prix_testnet(coin)
        pos = web.position(fiche, None if got is None else Decimal(str(got[0])))
        held = self._held_view(fiche, pos, hl, orders, self._signed_net(account, coin, hl, opened, pos))
        if not tps:
            held["block"]["target"] = None
        #: ITS PLANNED LOSS (framing 114-trade-alerts), what the message's `?stop=plan` fills « Move stop » from
        from openinterests.spotting import store
        held["block"]["planned"] = store.planned_loss(account_files.account_root(self.service._momentum, account), coin,
                                                      "Short" if short else "Long")
        if unknown:
            import re
            held["block"].update(stop=None, initial_stop=None)
            held["held"]["risk"] = "0"
            held["rows"][0][1] = re.sub(r"<span data-r>.*?</span>", "<span data-r></span>", held["rows"][0][1])
        facts = {"qty": hl["size"], "coin": coin, "short": short, "mark": pos["mark"], "entry": hl["entry"]}
        #: ITS GESTURES AS THE RELAY TAKES THEM (Vincent, 2026-11-29: « Remove stop », « Remove Target » — the lines' own
        #: rule, `relay.line_gestures`)
        from openinterests.orders.relay import line_gestures, order_shown
        #: THE ORDERS WHOSE PRICES THE BLOCK SHOWS (`trade_view.position_figures`: the last of each), its moves name them
        held["block"]["shown"] = {"stop": order_shown(stops[-1] if stops else None), "target": order_shown(tps[-1] if tps else None)}
        return {"coin": coin, "panel": "filled", "signed": True, "plan_id": "", "held": held, "guarded": bool(stops),
                "may": line_gestures(opened or None, book, coin),
                **({"said": said} if said else {}),
                "trade": {"direction": fiche["direction"]}, "cancel": "Cancel" if resting is not None else None,
                "close_rows": close_review(ui_short(coin), size, short, facts)}

    def _triggered(self, account, coin, book, opened) -> "dict | None":
        """ITS STOP TRIGGERED, ONCE NO STOP PROTECTS IT (UX-B1 20; §6.5): the stop its entry or « Set stop » placed, by
        the cloid its record keeps, no longer listed — read by that cloid; stated triggered or filled by Hyperliquid, what
        its own fills sold since the entry: « Stop triggered · 1.7 of 2.5 AVAX sold ». Never deduced from its absence."""
        from openinterests.orders import protections as P
        cl = opened.get("stop_cloid")
        if not cl or any(o.get("cloid") == cl for o in book):
            return None
        status = self.trading._info({"type": "orderStatus", "user": account, "oid": cl})
        if P.exited(status, ()) is None:
            return None
        body = _fills_since(account, opened)
        if self.trading.stale(body):
            self.trading.want(body)                     # what it sold: its page's fills read now, never earlier ones
        fills = self.trading._info(body)
        sold, of, oid = P.exited(status, fills)
        n = lambda x: f"{x.normalize():f}"                                                  # noqa: E731
        return {"id": str(oid), "title": "Stop triggered", "line": f"{n(sold)} of {n(of)} {ui_short(coin)} sold"}

    def entry_plan(self, coin, quote_id) -> tuple:
        """THE FIGURES THE TICKET SHOWED, AS AN ENTRY'S (`orders.relay`): the quote it named — this account's, of its
        preparation unchanged, within its time —, a Market or a limit resting until cancelled (`gtc`, lot L3), its stop
        and Target as Hyperliquid takes them. `(plan, "")` or `(None, why)`."""
        from openinterests.orders import manual
        from openinterests.execution import testnet as tn
        from openinterests.orders import sizing
        d = manual.draft(Path(self.service._momentum), coin) or {}
        got = (self._per_account("shown").get(coin) or {}).get(quote_id) if isinstance(quote_id, str) else None
        if (got is None or quote_id not in self._per_account("plans") or got[1] != self._draft_key(d)
                or int(self.clock() * 1000) - got[2] > self.SHOWN_KEPT_MS):
            return None, NEW_FIGURES
        q, gtc = got[0], d.get("kind") == "limit"
        if d.get("kind") not in ("market", "limit"):
            return None, NEW_FIGURES
        circuit = self._circuit(coin)
        if isinstance(circuit, str):
            return None, circuit[:1].upper() + circuit[1:]
        szd, short = circuit["szd"], d["direction"] == "short"
        px = lambda x: f"{Decimal(str(x)).normalize():f}"                                                   # noqa: E731
        #: THE RISK CONFIRMED (lot L4): what « Move stop » and « Modify order » are bounded by, the Profile's at the quote
        risk = {"risk": str(q["risk_budget_usd"])} if q.get("risk_budget_usd") is not None else {}
        #: EACH LEVEL THE TICKET CARRIES, NONE MADE UP (framing 74, lot 4): no Target (4A), no stop (4B, R8) — the
        #: quote's own stop decides (a quote without one was sized without one: `quotes.quote`)
        stop = d.get("stop") or None
        if (stop is None) != (q.get("stop") is None):
            return None, NEW_FIGURES                                    # the ticket's stop and its quote's disagree
        return {**risk, "long": not short, "qty": str(q["qty"]), "limit": str(q["limit_px"]), "leverage": int(q["leverage"]),
                "stop": px(sizing.stop_price(stop, szd, short=short)) if stop else None, "quote": quote_id,
                "target": px(sizing.target_price({"target": {"price": d["target"]}, "direction": d["direction"]}, szd))
                if d.get("target") else None,
                **({"gtc": True} if gtc else {}),
                #: THE IDEA IT COMES FROM (« Use this plan »), kept with what it opens: what takes the idea (`ideas.taken`)
                **({"idea": d["origin"]["idea"]} if (d.get("origin") or {}).get("idea") else {}),
                #: A TRADE SIGNAL'S COPY AS AN IDEA'S (adversarial review of 8f3ff675, I3): its signal named with what it
                #: opens — its stop kept as an idea's copy keeps it (`relay.strategy_trade`), never removed
                **({"idea": d["origin"]["signal"]} if manual.is_signal(d.get("origin")) else {})}, ""

    def entry_still(self, coin, quote_id) -> str:
        """AN ENTRY'S CHECKS REPLAYED AT ITS RELAY (mandate §6.4), as Confirm replays them (`Service.coter`): the same
        figures (`entry_plan`), its idea alive (`idea_dead`), the order still sendable as it is on the book read now —
        never opened past its stop (`quotes.sendable`, on the quote's frozen volatility) under the Profile AS IT IS NOW
        (Codex adversarial review of 4a3b40a6: a capital or a max risk lowered since is applied). "" or why not.
        THE BOOK PAST THE CONFIRMED LIMIT AT THE ENTRY'S OWN STEP, ITS PROTECTIONS PLACED (framing 66, revision 3: « la
        page dit « New price - confirm again » et redessine le ticket aux prix du moment »): refused all the same — the
        ticket quoted again on the book read now and shown for one press, as at the press (`entry_press`), and
        `NEW_PRICE` said — EVEN WHEN ITS FIGURES CAME BACK THE SAME MEANWHILE (Codex adversarial review of 53f47239:
        past the limit at this check, back while quoted again, the raw « above the confirmed limit » was said): its
        protections are being removed, the ticket of now is confirmed again; no quote of now, its own reason."""
        why, again, past = self._entry_check(coin, quote_id)
        if not past:
            return why
        return self._requote(coin, quote_id, why, always=True)[1]

    def _entry_check(self, coin, quote_id, *, press: bool = False) -> "tuple[str, bool, bool]":
        """`entry_still`'s checks: `(why, again, past)` — `again` when a quote of now may be shown instead
        (`entry_press`): the figures no longer the ticket's or no longer sendable as they are; never an idea ended, a
        market not traded or a read failed; `past` when the reason is the book past the confirmed limit
        (`quotes.past_limit`). AT THE PRESS (`press`), a limit on the wrong side of the book it reads is refused
        (`moves.limit_refusal`) — never at the entry's own step: a limit the price reaches after its press fills there."""
        from openinterests.ideas import idea_dead
        from openinterests.execution import network
        from openinterests.account import profile
        from openinterests.orders import quotes
        #: ITS QUOTE AND ITS PLAN COPIED UNDER ITS ACCOUNT'S LOCK (lot L2): a view of the same account prunes them under it —
        #: one pruned meanwhile is « New figures », never a KeyError said « Unavailable », its outcome unknown, at the relay
        from openinterests.orders import manual, moves
        with self.lock():
            plan, why = self.entry_plan(coin, quote_id)
            if plan is None:
                return why, why == NEW_FIGURES, False
            got = (self._per_account("shown").get(coin) or {}).get(quote_id)
            kept = self._per_account("plans").get(quote_id)
            if got is None or kept is None:
                return NEW_FIGURES, True, False
            (q, _key, _at), (rec, sealed) = got, kept
            #: THE PREPARATION THE QUOTE WAS SHOWN FOR (`entry_plan`: unchanged since), its idea's bound read below
            d = manual.draft(Path(self.service._momentum), coin) or {}
        #: ITS IDEA'S BOUND (« Copy trade »), AS THE SERVER HOLDS IT (`_at_its_bound`): read under no lock, files only
        bound = self._at_its_bound(coin, d)
        root = self.service._momentum
        cap, rec = profile.allocated(root), dict(rec)
        if cap:
            rec["reference_capital_usd"] = cap["amount"]
        rec = profile.attach(root, rec)
        if rec.get("risk_unset"):
            return NEW_FIGURES, True, False
        #: THE IDEA CHECKED BEFORE THE BOOK IS READ (Codex adversarial review of ed181fac: read beside it, a slow idea
        #: check approved an entry on a book read before it, the market past the stop meanwhile)
        dead = idea_dead.why(root, rec, coin, clock=lambda: int(self.clock() * 1000),
                             mainnet=lambda body, timeout: network.reader(network.MAINNET, timeout=timeout)(body),
                             count=self._idea_count)
        if dead:
            return (dead if dead == idea_dead.UNREAD else f"Not placed — {dead}"), False, False
        #: A TRADE SIGNAL'S ORDER, THE SERVER'S PRE-SEND CONTROL (O59; `hypotheses_pass.pre_send`): at the press and again
        #: at the entry's own step, before the book is read — out of its zone, ended, not read or outside the published
        #: universes, refused: nothing prepared, nothing signed. The display never enters it
        refused = self._signal_refusal(coin, d)
        if refused:
            return refused, False, False
        #: HYPERLIQUID READ UNDER NO LOCK (lot L2): its book and balance, this account's alone — `_quote_inputs` changes
        #: nothing of the desk's
        got = self._quote_inputs(coin, rec)
        if isinstance(got, str):
            return got, False, False
        book, szd, top, free = got
        #: A LIMIT ENTRY ON THE WRONG SIDE OF THE PRICE (Vincent, 2026-11-25), at its press, on the book read for it: the
        #: ticket showed it resting, the price came to it before the press — nothing prepared, nothing signed
        why = quotes.sendable(q, quotes.frozen(rec, q), book=book, sz_decimals=szd, free=free, max_leverage=top,
                              sealed_qty=sealed)
        if why:
            return why[:1].upper() + why[1:], True, quotes.past_limit(q, book)
        #: ITS OTHER CHECKS FIRST (the price past its stop says so); the rest re-quoted shows the ticket's own refusal
        crossed = press and plan.get("gtc") and not bound and moves.limit_refusal(short=not plan["long"],
                                                                                   limit=plan["limit"], price=book)
        return (crossed, False, False) if crossed else ("", False, False)

    #: A SIGNAL'S PRICES READ FOR ITS PRE-SEND CONTROL, BOUNDED as an idea's (`idea_dead`): each read at most READ_S, all
    #: of them DEADLINE_S — late is unread, and unread is refused
    SIGNAL_READ_S, SIGNAL_DEADLINE_S = 3.0, 5.0
    #: THE HOURS READ: a Ready lives six 4h candles (`v1.json`, its validity) — its whole life and its close's block
    SIGNAL_HOURS = 26

    def _signal_refusal(self, coin, d: dict) -> "str | None":
        """A TRADE SIGNAL'S ORDER JUDGED BY THE SERVER'S PRE-SEND CONTROL (D6, D7, O59; `hypotheses_pass.pre_send`): the
        Ready its origin names (`manual.is_signal`), on the registry the engine's passes wrote, the market's closed 1h and
        4h candles and its mark, READ HERE by the server on the signal's own network — never a price a page sent. Refused
        (« Not placed — <why> »): out of its zone, ended (stop, far edge, target, invalidation, validity), a candle or the
        price not read, outside the published universes, or another side than the signal's. None for any other order: a
        manual trade is never judged here. It grants nothing: the order's own checks follow, and the user's press (R8)."""
        from openinterests.orders import manual
        origin = d.get("origin")
        if not manual.is_signal(origin):
            return None
        from openinterests.ideas import hypotheses_pass as hp
        now_ms = int(self.clock() * 1000)
        try:
            price, candles, minutes = self._signal_reads(coin, now_ms)
        except Exception:                                   # noqa: BLE001 — unread is never fine
            price, candles, minutes = None, None, None
        if candles is None:
            def candles(*_a):
                raise hp.NotRead("the signal's candles could not be read in time")
        got = hp.pre_send(Path(self.service._momentum), coin, origin["signal"], price, now_ms=now_ms, candles=candles)
        if not got.get("allowed"):
            #: IN THE RETAIL'S WORDS (« Trade Signals »): the engine's « idea » is the user's signal
            why = str(got.get("why") or "the signal is not executable").replace("the idea ended", "the signal ended")
            return f"Not placed — {why}"
        if got.get("side") != d.get("direction"):
            return "Not placed — not the signal's side"
        #: NEVER BEYOND ITS ZONE'S WORST PRICE (O58: the RR is counted from it): a limit the page moved past W is not the
        #: signal's order (adversarial review of 8f3ff675, M1); a Market drops the signal's origin (`manual.update`)
        long, far = d.get("direction") == "long", Decimal(str(got["zone"]["far"]))
        try:
            entry = Decimal(str(d.get("entry")))
        except (InvalidOperation, ValueError, TypeError):
            return "Not placed — the entry is not the signal's"
        if d.get("kind") != "limit" or (entry > far if long else entry < far):
            return "Not placed — beyond the signal's entry zone"
        #: THE HOUR UNDER WAY (adversarial review of 8f3ff675, I1): `pre_send` reads the closed hours only — a stop touched
        #: or the far edge passed since the hour began, the price back in the zone at the press, ends the idea all the
        #: same (D6: « on ne court pas après le prix »); read on the minutes closed since and the mark, as the engine's
        #: own touch (`hypotheses._touch_of`). Not read whole: refused
        if minutes is None:
            return "Not placed — not read: the hour under way"
        hour = now_ms // 3_600_000 * 3_600_000
        ts = [k["t"] for k in minutes]
        if ts != list(range(hour, now_ms // 60_000 * 60_000, 60_000)):
            return "Not placed — not read: the hour under way"
        k = {"h": max([Decimal(str(m["h"])) for m in minutes] + [price]),
             "l": min([Decimal(str(m["l"])) for m in minutes] + [price])}
        from openinterests.ideas import hypotheses as hx
        pl = {"worst": far, "stop": Decimal(str(got["stop"])), "target": Decimal(str(got["target"]))}
        ended = hx._touch_of(k, pl, hx.SIDES[got["side"]])
        if ended:
            return f"Not placed — the signal ended: {ended}"
        return None

    def _signal_reads(self, coin, now_ms: int) -> tuple:
        """THE SIGNAL'S OWN PRICES, read now on Mainnet (the engine's network: its candles and the mark its zone is judged
        on, Q-CURRENT-PRICE), each read bounded and counted as an idea's (`_idea_count`): `(mark, candles, minutes)` —
        `candles(coin, interval, now_ms)` the 1h and 4h candles of the last `SIGNAL_HOURS`, as `pre_send` asks them; the
        1m candles closed since the hour began. Raises when a read fails or is late."""
        import time
        from openinterests.execution import network
        from openinterests.market import candles as cd
        read = network.reader(network.MAINNET, timeout=self.SIGNAL_READ_S)
        stop_at = time.monotonic() + self.SIGNAL_DEADLINE_S

        def timed(body):
            if time.monotonic() > stop_at:
                raise TimeoutError("the signal's prices are late")
            got = read(body)
            if time.monotonic() > stop_at:
                raise TimeoutError("the signal's prices are late")
            return got
        got = {}
        for iv in ("1h", "4h"):
            step = cd.INTERVAL_MS[iv]
            end = now_ms // step * step
            start = (now_ms - self.SIGNAL_HOURS * cd.INTERVAL_MS["1h"]) // step * step
            self._idea_count(cd.weight((end - start) // step + 1))
            got[iv] = cd.read(coin, iv, start, end, post=timed)
        #: THE HOUR UNDER WAY, ITS MINUTES CLOSED SO FAR (as `idea_dead` reads them)
        hour, minute = now_ms // cd.INTERVAL_MS["1h"] * cd.INTERVAL_MS["1h"], now_ms // cd.INTERVAL_MS["1m"] * cd.INTERVAL_MS["1m"]
        minutes = []
        if minute > hour:
            self._idea_count(cd.weight((minute - hour) // cd.INTERVAL_MS["1m"]))
            minutes = [k for k in cd.read(coin, "1m", hour, minute, post=timed) if k["t"] < minute]
        self._idea_count(20)
        meta, ctxs = timed({"type": "metaAndAssetCtxs", **({"dex": coin.split(":")[0]} if ":" in coin else {})})
        mark = next(c for a, c in zip(meta["universe"], ctxs) if a["name"] == coin)["markPx"]
        return Decimal(str(mark)), (lambda c, iv, _now: got[iv] if c == coin else []), minutes

    def _idea_count(self, w: int) -> None:
        """AN IDEA'S PRICES, READ FOR AN ENTRY'S CHECKS, IN THE MACHINE'S MINUTE BEFORE THEY ARE READ (Codex adversarial
        review of bfbf3236): with signed trading, admitted at the exits' reserve (`orders.budget`) — `Busy`, unread, the
        entry refused —; else counted, as the trader's confirm counts them."""
        trading = getattr(self, "trading", None)
        if trading is not None:
            #: ONE MORE: its candles asked up to an end Hyperliquid includes (Codex adversarial review of d2c8fad2) — never
            #: admitted under what it costs
            trading.budget.spend(w + 1)
        else:
            from openinterests.market import candles as cd
            cd.pacer_for(self.service._momentum, "confirm").count(w)

    def entry_press(self, coin, quote_id) -> tuple:
        """« PLACE ORDER » PRESSED, SIGNED, BEFORE ANY STEP IS PREPARED (Vincent, 2026-11-19: « New price - confirm
        again » — the press used to place the leverage and the protections, then the entry's check refused the ask
        above the limit and removed them). The figures the ticket showed judged AS THE TRADER'S CONFIRM JUDGES THEM
        (`Service.coter`; `entry_still`, the book read now): sendable as they are, their quote is sent, as today. Else
        the ticket quoted again on the book read now (`_preparation`, its own rule and refusals): the same order's
        figures (`same_order` — the one shown only timed out), that quote of now is sent, its checks replayed first;
        other figures, NOTHING IS SENT — they are what the block shows (`_requoted`), the former struck, for ONE press,
        which judges them again: one quote a press, never a loop. `(quote id to send, "")` or `(None, why)`. The relay
        replays every check at the entry's own step (`entry_still`, defence in depth)."""
        kept = self._per_account("requoted")
        why, again, _past = self._entry_check(coin, quote_id, press=True)
        if not why:
            kept.pop(coin, None)
            return quote_id, ""
        if not again:
            return None, why
        fresh, why = self._requote(coin, quote_id, why)
        if fresh is None:
            return None, why
        why = self._entry_check(coin, fresh, press=True)[0]
        if why:
            return None, why
        kept.pop(coin, None)
        return fresh, ""

    def _requote(self, coin, quote_id, why, *, always: bool = False) -> tuple:
        """THE TICKET QUOTED AGAIN ON THE BOOK READ NOW (`_preparation`, its own rule and refusals), the figures `quote_id`
        named refused for `why`: the same order's figures (`same_order` — the one shown only timed out), `(its quote id,
        "")`; other figures, `(None, NEW_PRICE)` — kept as what the block shows (`_requoted`), the former struck, for
        ONE press — the same figures too when `always` (an entry's own step, `entry_still`); no quote of now, `(None,
        the preparation's own reason)` — else `why`."""
        from openinterests.orders import manual
        kept = self._per_account("requoted")
        with self.lock():
            d = manual.draft(Path(self.service._momentum), coin) or {}
            #: THE FIGURES THE BLOCK SHOWED, read before the new quote prunes those timed out: its preparation's only
            got = (self._per_account("shown").get(coin) or {}).get(quote_id) if isinstance(quote_id, str) else None
            was = got[0] if got is not None and got[1] == self._draft_key(d) else None
            st = self._preparation(coin)
            fresh = (st.get("figures") or {}).get("quote")
            if fresh is None or st.get("why"):
                kept.pop(coin, None)
                return None, st.get("why") or why
            if always or was is None or not same_order(was, fresh):
                kept[coin] = {"id": fresh["id"], "was": was}
                return None, NEW_PRICE
        return fresh["id"], ""

    def _requoted(self, coin) -> "dict | None":
        """THE NEW PRICE A PRESS SHOWED (`entry_press`), as the trader's Confirm shows new figures (§0septies.2,
        `asset_page._confirm_block`): the quote of the press in full, the one the block showed before, Vincent's words —
        while that quote may be sent (its preparation unchanged, within its time); else forgotten, the ticket back."""
        from openinterests.orders import manual
        memo = self._per_account("requoted").get(coin)
        if memo is None:
            return None
        root = Path(self.service._momentum)
        d = manual.draft(root, coin) or {}
        got = (self._per_account("shown").get(coin) or {}).get(memo["id"])
        from openinterests.orders.revision import stop_optional
        #: ITS LEVELS AS A TICKET NEEDS THEM (lot 4): the Target optional, the stop too under R8
        if (got is None or got[1] != self._draft_key(d) or int(self.clock() * 1000) - got[2] > self.SHOWN_KEPT_MS
                or not (d.get("stop") or stop_optional())):
            self._per_account("requoted").pop(coin, None)
            return None
        limit = d.get("kind") == "limit"
        now = self.service._prix_testnet(coin)
        return {"coin": coin, "panel": "confirming", "signed": True, "plan_id": "", "draft": d,
                "rev": manual.revision(root, coin),
                #: A VISIT'S END RESETS IT AS IT RESETS THE TICKET (`asset_page.prepare_panel`)
                "visit_reset": bool(d.get("at_ms") and (d.get("page") or not d.get("rev"))),
                "now": None if now is None else str(now[0]),
                "trade": {"direction": d.get("direction"), "kind": d.get("kind"), "limit": d.get("entry") if limit else None,
                          "stop": d.get("stop"), "target": d.get("target")},
                "quote_full": got[0], "was": memo.get("was"), "again": NEW_PRICE}

    def listed(self, coin: str) -> bool:
        """`coin` is a market of the latest capture."""
        cap = self.service._capture_now(int(self.clock() * 1000)) or {}
        return coin in (cap.get("ctx") or {})

    def coin_of(self, slug) -> "str | None":
        """THE ASSET A PAGE'S ADDRESS NAMES (`ui.asset_href`): the market of the latest capture whose slug it is."""
        cap = self.service._capture_now(int(self.clock() * 1000)) or {}
        return next((c for c in sorted(cap.get("ctx", {})) if ui_slug(c) == slug), None)

    def _orders(self, coin) -> list:
        """AN ASSET'S ORDER HISTORY (manual trade mandate §0decies, M5), newest first — Hyperliquid's Order History: every
        entry sent on it, when, its type, its entry, stop and Target, its size, and where it stands: Open, Cancelling,
        Cancelled or Filled, a part filled said with it."""
        if self._signed():
            return self._signed_orders(coin)            # the trader's registers: never a beta account's
        from openinterests.notify import recommendations as rt
        from openinterests.execution.l4 import registry
        from openinterests.execution import testnet as tn, trader
        from openinterests.app import ui
        from openinterests.orders import sizing
        root = Path(self.service._momentum)
        props = {l["intention_id"]: l for l in registry.read(self.service.repondeur._intentions).get("lines", ())
                 if l.get("event") == "proposée" and l.get("coin") == coin}
        lines = list(registry.read(trader.paths(root)["trades"]).get("lines", ()))
        summary = tn.by_intention(lines)
        #: REFUSED BY THE EXCHANGE: the executor's own « closed · rejected » line, by the order's client id
        #: (the executor's journal is plain lines, not a chained registry: read as `_held` reads it)
        from openinterests.app import market_page as market
        rejected = {l.get("cloid") for l in market.read_lines(trader.paths(root)["journal"])
                    if l.get("event") == "closed" and l.get("reason") == "rejected"}
        mods: dict = {}
        for l in lines:
            if l.get("event") == "entry_modified":
                mods.setdefault(l.get("intention_id"), []).append(l)
        events = {}
        for l in lines:
            events.setdefault(l.get("intention_id"), set()).add(l["event"])
        out = []
        for l in lines:
            ident = l.get("intention_id")
            if l["event"] != "sent" or ident not in props:
                continue
            p, ev = props[ident], events.get(ident, set())
            qty = Decimal(str(l.get("quantity") or p.get("quantity")))
            filled = Decimal(str(((summary.get(ident) or {}).get("entry") or {}).get("filled") or 0))
            closed = (summary.get(ident) or {}).get("closed") or {}
            limit = p.get("tif") == "Gtc"
            status = order_status(qty=qty, filled=filled, events=ev, closed=closed, limit=limit,
                                  rejected=p.get("cloid") in rejected)
            short = str(p.get("side")) == "sell"
            f = self._plan(l.get("plan_id")) if l.get("plan_id") else None
            #: AS SENT: its stop attached, its Target the record's own (before any change) — a change on the book its
            #: own version (manual trade mandate §0decies, M5; Hyperliquid's Order History: the version modified
            #: « Cancelled » at its time, the new one after it)
            first_target = self._record_target(l.get("plan_id")) or ((f or {}).get("target") or {}).get("price")
            versions = [(int(l["at_ms"]), l.get("limit_px"), l.get("attached_stop") or (f or {}).get("initial_stop"),
                         first_target, qty)]
            for m in mods.get(ident, ()):
                versions.append((int(m["at_ms"]), m["limit_px"], m["stop"], m["target"], Decimal(str(m["quantity"]))))
            #: A TRADE WITHOUT A STRATEGY SAYS NOTHING THERE (framing 61, N2: « Manual » leaves the product)
            who = "" if rt.is_manual(p) else (rt.strategy_name_of(p) or "Strategy")
            for i, (at, px, stop, target, size) in enumerate(versions):
                last = i == len(versions) - 1
                st_ = order_status(qty=size, filled=filled, events=ev, closed=closed, limit=limit,
                                   rejected=p.get("cloid") in rejected) if last else "Cancelled"
                out.append({"at_ms": at, "open": last and st_.startswith((ui.ON_BOOK, "Cancelling", "Sent")),
                            "type": f"{'Limit' if limit else 'Market'} {'sell' if short else 'buy'}",
                            "entry": ui.price_text(Decimal(str(px))) if limit and px else "Market",
                            "stop": ui.price_text(Decimal(str(stop))) if stop is not None else "—",
                            "target": ui.price_text(Decimal(str(target))) if target is not None else "—",
                            "size": f"{size.normalize():f} {ui.short(coin)}", "status": ui.status_text(st_), "who": who})
        return sorted(out, key=lambda r: -r["at_ms"])

    def _signed_orders(self, coin) -> list:
        """A BETA ACCOUNT'S ORDERS OPEN ON THE ASSET (Vincent, 2026-11-19: « tous les ordres ouverts du compte, y compris
        ceux passés sur Hyperliquid »), as Hyperliquid states them on its dex — the view's own read (`_signed_asset`):
        each order, its own limit's stop and Target the record's; one the app did not place « Not managed », no gesture
        of ours on it. A protection (reduce-only) is its position's, never listed here. Newest first."""
        from openinterests.execution import margin
        from openinterests.app import ui
        account = self._account()
        rec = self.trading.opened(account, coin) or {}
        mine = (rec.get("cloids") or {}).get("entry") if rec.get("gtc") else None
        px = lambda x: ui.price_text(Decimal(str(x)))                                     # noqa: E731
        out = []
        for o in self.trading._info(margin.orders_query(account, coin)):
            if o.get("coin") != coin or o.get("reduceOnly"):
                continue
            ours = mine is not None and o.get("cloid") == mine
            size, left = Decimal(str(o.get("origSz") or o["sz"])), Decimal(str(o["sz"]))
            part = f" · {(size - left).normalize():f} filled" if left < size else ""
            out.append({"at_ms": int(o.get("timestamp") or 0), "open": True,
                        "type": f"{o.get('orderType') or 'Limit'} {'buy' if o.get('side') == 'B' else 'sell'}".capitalize(),
                        "entry": px(o["triggerPx"] if o.get("isTrigger") else o["limitPx"]),
                        "stop": px(rec["stop"]) if ours and rec.get("stop") else "—",
                        "target": px(rec["target"]) if ours and rec.get("target") else "—",
                        "size": f"{size.normalize():f} {ui.short(coin)}",
                        "status": " · ".join(x for x in (ui.status_text(ui.ON_BOOK + part), "" if ours else "Not managed")
                                              if x), "who": ""})
        return sorted(out, key=lambda r: -r["at_ms"])

    def _record_target(self, plan_id) -> "str | None":
        """A record's own Target, as written — before any change on the book."""
        from openinterests.ideas import recommendations as recs
        try:
            return str(json.loads(recs.path_of(Path(self.service._momentum), plan_id).read_text())["target"]["price"])
        except (OSError, ValueError, KeyError, TypeError):
            return None

    def _closed(self, coin) -> tuple:
        """AN ASSET'S CLOSED TRADES, the Journal's (D2): read by the renderer (`asset_page.closed_of`), never here — a
        beta account's its own, its Journal's (Testnet switch, lot P2: every Journal line opens its trade here)."""
        from openinterests.app import asset_page
        from openinterests.execution import network
        return asset_page.closed_of(Path(self.service._momentum), coin, network.current())

    def _closed_review(self, trips, chosen) -> "dict | None":
        """THE REVIEW AT THE PRESS OF THE CLOSED TRADE THE ADDRESS MARKS (pre-order review S3.6, AD-84), from the account's
        own files (`asset_page.closed_review`), kept in memory once read; none for no trade marked or not reviewed."""
        from openinterests.app import asset_page
        from openinterests.execution import network
        return asset_page.closed_review(Path(self.service._momentum), network.current(), trips, chosen)

    def _background(self, job) -> None:
        """A job off the request's thread, in the request's context: the account it was started for, never none and never
        another request's (plan A2, lot L1: a bare thread started with an empty context)."""
        import contextvars
        import threading
        threading.Thread(target=contextvars.copy_context().run, args=(job,), daemon=True).start()

    def warm(self, dex: "str | None" = None, *, coin: "str | None" = None) -> bool:
        """THE PAGES KEEP TESTNET'S PRICES WARM (Vincent, 2026-11-03), AND ALL A PAGE READS (2026-11-04: 0.67 s of an
        asset's page waiting on its four reads, none of them the asset's own): each read due run in the background
        (`Service.warm_job`), together; True when one was started."""
        jobs = [j for j in (self.service.warm_job(body=b) for b in self._page_bodies(dex, coin)) if j is not None]
        if not jobs:
            return False

        def together():
            import contextvars
            from concurrent.futures import ThreadPoolExecutor
            with ThreadPoolExecutor(max_workers=len(jobs)) as pool:
                for job in jobs:
                    pool.submit(contextvars.copy_context().run, job)
        self._background(together if len(jobs) > 1 else jobs[0])
        return True

    def prime_display(self, coin) -> None:
        """AN ASSET PAGE'S READS, ASKED BEFORE THE PRESS LOCK (manual trade mandate §0septies.5, « lectures d'affichage
        hors du verrou des appuis »; 2026-11-04: a page and its view waited 0.3–0.7 s on Testnet under the lock, a
        press meanwhile waited for them): into the display's few-seconds cache, which the page reads under the lock.
        Never raises — the page reads again and says why."""
        if not coin:
            return
        try:
            with self.service.display_reads():
                self._prime(coin)
        except Exception:                                   # noqa: BLE001
            log.warning("priming %s's page failed", coin, exc_info=True)

    def _page_bodies(self, dex: "str | None", coin: "str | None" = None) -> list:
        """The market, its contracts, the account's positions and its orders on each DEX the book reads
        (`trades.book`): the Testnet reads every page makes."""
        from . import trades
        #: ITS MARKETS' LISTING THE FIRST HALF OF `metaAndAssetCtxs` (`_traded_here`, `_universe_of`): never a `meta` read
        #: of its own every few seconds (the weights of 2026-11-20: 20 units a warm read)
        bodies = [{"type": "metaAndAssetCtxs", **({"dex": dex} if dex else {})}]
        #: AN ACCOUNT'S DISPLAY READS FOR THE TRADER'S ACCOUNT ONLY (plan A3, lot 3; mandate §4.3: the server reads an
        #: account only to check a gesture): another account's, or a visitor's, page reads the market alone — its own
        #: state its browser's (chantier 1)
        from openinterests.account import request
        account = self._account()
        if account and request.is_trader(account, Path(self.service._momentum)):
            for d in sorted(set(trades.DEXES) | {dex or ""}):
                bodies += [{"type": kind, "user": account, **({"dex": d} if d else {})}
                           for kind in ("clearinghouseState", "frontendOpenOrders")]
        if coin:
            #: THE ASSET'S BOOK: the block's quote is computed on it (§0octies)
            bodies.append({"type": "l2Book", "coin": coin})
        return bodies

    #: THE READS EVERY ASSET PAGE MAKES (Vincent, 2026-11-04: « lectures réseau … concurrence »): the market, its
    #: contracts, the account's position and its orders — asked together at the page's start, into the display's cache
    def _prime(self, coin) -> None:
        import contextvars
        from concurrent.futures import ThreadPoolExecutor
        dex = coin.split(":", 1)[0] if ":" in coin else None
        if dex is not None:
            #: A MARKET THE ORDER'S NETWORK DOES NOT TRADE IS NEVER READ THERE (2026-11-20, `io:SNDK`: no `io` dex on
            #: Testnet — its markets and its book failed, were never kept, and were asked twice at every view, 0.6 s)
            live = self._traded_here()
            if live is not None and coin not in live:
                dex = coin = None
        #: THE PAGE FOR NOBODY HAS NO QUOTE IN ITS TICKET (plan A3, lot 3): it never reads the asset's book (2026-11-20:
        #: 0.25–0.8 s of a cold page) — an account's view, quoted on it, does
        bodies = self._page_bodies(dex, None if account_files.nobody() else coin)
        if account_files.nobody():
            #: NOBODY'S PAGE NEVER WAITS FOR A MARKET READ IT KEEPS (measured on Mainnet, 2026-12-21: 64 opens; one more
            #: than DISPLAY_STALE_MS after its dex's last read waited for `metaAndAssetCtxs`, 0.49 s median, 0.79 s at
            #: worst, about 70 % of its time; warm, 0.04 to 0.08 s): the page drawn on the read kept, at any age (its
            #: render within `display_kept`), and one older than WARM_MS read again in the background. Its prices unchanged: a page
            #: shows one only from a read younger than TESTNET_FRESH_MS (`display_mids`), else its stream's
            kept = getattr(self.service, "_testnet_seen", None) or {}
            spawn = getattr(self.service, "spawn", None)
            held = [b for b in bodies if json.dumps(b, sort_keys=True) in kept]
            for body in held if spawn is not None else ():
                job = self.service.warm_job(body=body)
                if job is not None:
                    spawn(job)
            bodies = [b for b in bodies if b not in held]
            if not bodies:
                return

        def ask(body):
            try:
                self.service._testnet_info(body)
            except Exception:                               # noqa: BLE001 — the page reads it again and says why
                pass
        with ThreadPoolExecutor(max_workers=len(bodies)) as pool:
            for body in bodies:
                pool.submit(contextvars.copy_context().run, ask, body)

    def risk_page(self, which: str) -> str:
        """RISK, OR SET MY RISK (`which` « set »), RENDERED NOW (Vincent, 2026-11-10: « il a fallu que je recharge la
        page »): the Profile read now, never the minute's render; the account's value as Portfolio's render last read
        it (`account_history`'s kept answer — no read here), its share unsaid when that read is old."""
        from . import profile_page
        return profile_page.now(Path(self.service._momentum), which, address=self._account(),
                                now_ms=int(self.clock() * 1000), session=self.session_rows() if which == "settings" else None)

    def session_rows(self) -> "dict | None":
        """SETTINGS' ROWS OF A SESSION (UX-B1 mockup 12; trading plan, lot L6) — none in « single » mode: Hyperliquid's
        network for « Withdraw », and for an account trading by this browser's signature (never the trader's) its agent
        as recorded, read back at Hyperliquid by its approval and still in its list now (`orders.relay.agent_listed`)."""
        from openinterests.account import request
        from openinterests.orders import relay
        from openinterests.execution import network
        if request.mode() != request.SESSION:
            return None
        t, who = self.trading, self._account()
        if t is None or request.is_trader(who, self.service._momentum):
            return {"net": network.current()}
        return {"net": t.net, "agent": t.agent_listed(who), "now_ms": t._ms(), "revoke": relay.REVOKE[t.net]}

    def asset_page(self, slug, origin=None, trade=None, idea=None, closed=None, *, visit=None) -> "str | None":
        """AN ASSET'S PAGE, RENDERED NOW (§0quinquies.7, lot 2): from the latest capture, the user's columns, what the
        minute's render says of each market, the asset's state; None for an address that names no market. FOR NOBODY
        (plan A3, lot 3; `account_files.nobody`, the route's own pass): the market's alone — the same bytes for every
        account and a visitor —, its account's part read by the page (`/api/asset/view`, `/api/asset/pane`)."""
        from openinterests.account import files as account_files, profile
        from openinterests.app import ui
        root = Path(self.service._momentum)
        coin = self.coin_of(slug)
        if coin is None:
            return None
        common = account_files.nobody()
        #: THE PAGE IS A DISPLAY (Vincent, 2026-11-03): Testnet's prices from the few-seconds cache the pages keep warm
        #: ITS ACCOUNT CHIP AND ITS DOT, as every page of the minute's render (Portfolio mandate rev. 3 §1.1) — for nobody,
        #: its place (`ui.CHIP_SLOT`), the chip the view's
        with self.service.display_reads(), (nullcontext() if common else
                                             ui.account(self._account(), profile.risk_steps(root))):
            self._prime(coin)
            page = (self._common_asset_page(coin, root, origin, idea, trade is not None or closed is not None, visit=visit)
                    if common else
                    self._asset_page(coin, root, origin, trade, idea, closed))
        return ui.seed_now(page, int(self.clock() * 1000))

    def _asset_page(self, coin, root, origin, trade, idea=None, closed=None) -> str:
        from openinterests.market.spot import lists
        from openinterests.app import asset_page
        from openinterests.market import chart
        from openinterests.app import columns, idea_list
        from openinterests.execution import network
        now_ms = int(self.clock() * 1000)
        cap, bases, extra, left = self._left_table(root, now_ms, per=False)
        try:
            seen = {} if account_files.signs(root) else json.loads((mine(root) / MARKET_STATES).read_text())
        except (OSError, ValueError):
            seen = {}
        states, hrefs = dict(seen.get("words") or {}), dict(seen.get("hrefs") or {})
        books = " ".join(f"{v}:{pair}" for v, (pair, _scale) in sorted(lists.sources(coin).items()))
        #: OPENED FROM STRATEGIES › IDEAS (Strategies › Ideas mandate §5.1) NO MORE: the Watchlist out of the interface
        from_ideas = False                              # `?from=ideas` ignored: no Ideas pane (lot H1, RETRAIT-SURFACES §3)
        try:
            o = int(origin) if origin not in (None, "") and not from_ideas else None
        except (TypeError, ValueError):
            o = None
        #: THE CLOSED TRADE THE ADDRESS NAMES (the Journal's `?closed=`, an app trade's former `?trade=N`), in History
        with _lap("closed"):
            trips, numbers = self._closed(coin)
            history = asset_page.history_rows(trips, numbers, coin)
            chosen = asset_page.chosen_of(trips, numbers, coin, trade=trade, closed=closed)
            review = self._closed_review(trips, chosen)
        #: ONE SOURCE OF PRICES FOR A MARKET THE ORDER'S NETWORK DOES NOT TRADE (D1): its row, its page, the main network's
        live = self._traded_here()
        off = frozenset(c for c in (*left[0], coin) if c not in live) if live is not None else frozenset()
        #: THE TRADE IDEAS, read by the renderer — never here, on the order path (Trade Ideas §7)
        #: THE NETWORK'S LISTING THE DESK ALREADY KEEPS (`_traded_here`), never read again here
        with _lap("ideas"):
            ideas = asset_page.trade_ideas(root, now_ms, listing=lambda _r, _n: live)
            fate = self._idea_fate(root, coin, idea, ideas)
        with _lap("orders"):
            orders = self._orders(coin)
        with _lap("state"):
            from openinterests.app import idea_card
            #: OPENED FROM AN IDEA, A BLANK TICKET ON ITS SIDE (Vincent, 2026-11-21)
            with idea_side(idea_card.named(ideas[0], coin, idea)):
                state = self.asset(coin)
            order_mark, now_px = self._order_mark(coin, live), self._now_px(coin)
        with _lap("candles"):
            candles = chart.load_candles(root, coin)
        signal, context = self._signal_of(coin, now_ms, candles)
        with _lap("render"):
            return asset_page.page(coin, capture=cap, bases=bases, config=columns.load(root), origin=o, states=states,
                               signal=signal, context=context,
                               history=history, orders=orders, trade=chosen, review=review, extra=extra, left=left,
                               hrefs=hrefs, state=state, candles=candles,
                               now_ms=now_ms, net="test" if network.shown() else "main", off=off,
                               cvd_pair=(lists.source(coin, "binance-spot") or (None,))[0], books=books or None,
                               ideas=ideas, idea=idea, **fate,
                               from_ideas=from_ideas, followed=idea_list.followed(root),
                               order_mark=order_mark, now_px=now_px, prev_day=self._now_prev_day(coin),
                               #: THE MARKET DATA COLUMN'S OPEN INTEREST SERIES, READ AFTER THE CHART (framing 88, lot 2)
                               series_url=f"{PANE_PATH}?coin={quote(ui_slug(coin))}",
                               #: AND THE PANES' SERIES PER CANDLE, READ ONCE A PANE IS OPENED (lot 5)
                               panes_url=f"{SERIES_PATH}?coin={quote(ui_slug(coin))}",
                               levels_url=self._levels_url(coin))

    def _common_asset_page(self, coin, root, origin, idea, on_trade=False, *, visit=None) -> str:
        """THE ASSET'S PAGE FOR NOBODY (plan A3, lot 3): the market's alone — its header, chart, Data, ideas — at the
        product's setting; its ticket a preparation's place, its tabs empty, its Markets column read apart, all blurred
        and inert until the account's view fills them. Nothing of an account read: no personal file, no account's read."""
        from openinterests.market.spot import lists
        from openinterests.app import asset_page
        from openinterests.market import chart
        from openinterests.app import columns
        from openinterests.execution import network
        now_ms = int(self.clock() * 1000)
        cap, bases, extra, left = self._left_table(root, now_ms, per=False)
        books = " ".join(f"{v}:{pair}" for v, (pair, _scale) in sorted(lists.sources(coin).items()))
        from_ideas = False                              # `?from=ideas` ignored: no Ideas pane (lot H1, RETRAIT-SURFACES §3)
        try:
            o = int(origin) if origin not in (None, "") and not from_ideas else None
        except (TypeError, ValueError):
            o = None
        live = self._traded_here()
        off = frozenset(c for c in (*left[0], coin) if c not in live) if live is not None else frozenset()
        with _lap("ideas"):
            ideas = asset_page.trade_ideas(root, now_ms, listing=lambda _r, _n: live)
        with _lap("candles"):
            candles = chart.load_candles(root, coin)
        signal, context = self._signal_of(coin, now_ms, candles)
        #: A PREPARATION'S PLACE, nobody's: the ticket a page opens on, its figures unread — opened from an idea, on its
        #: side (Vincent, 2026-11-21), as the account's view draws it (`_preparation`)
        from openinterests.app import idea_card
        side = (idea_card.named(ideas[0], coin, idea) or {}).get("direction")
        state = {"coin": coin, "panel": "prepare", "draft": {"coin": coin, "direction": side or "long", "kind": "market"},
                 "rev": 0, "now": None, "figures": None, "why": None,
                 #: A MARKET THE ORDER'S NETWORK DOES NOT TRADE (D1), A VISITOR'S TICKET TOO (served fa90c91c, 2026-11-20:
                 #: `io:SNDK` offered « Connect to trade » and a Testnet price) — the account's own rule (`_preparation`)
                 **({"not_traded": True} if coin in off else {})}
        with _lap("render"):
            return asset_page.page(coin, capture=cap, bases=bases, config=columns.default(), origin=o, states={},
                                   history=(), orders=(), trade=None, extra=extra, left=left, hrefs={}, state=state,
                                   candles=candles, now_ms=now_ms, net="test" if network.shown() else "main", off=off,
                                   cvd_pair=(lists.source(coin, "binance-spot") or (None,))[0], books=books or None,
                                   ideas=ideas, idea=idea, asked=None, ended=None, from_ideas=from_ideas, followed=None,
                                   order_mark=self._order_mark(coin, live), now_px=self._now_px(coin),
                                   prev_day=self._now_prev_day(coin),
                                   series_url=f"{PANE_PATH}?coin={quote(ui_slug(coin))}",
                                   panes_url=f"{SERIES_PATH}?coin={quote(ui_slug(coin))}",
                                   levels_url=self._levels_url(coin), common=True, on_trade=on_trade, signal=signal, context=context)

    def asset_pane(self, coin, period=None) -> dict:
        """THE MARKET DATA COLUMN'S OPEN INTEREST OVER ITS PERIOD (`PANE_PATH`; framing 88, §9 ter, C3): Hyperliquid's,
        from the captures kept seven days (`capture.samples`) — 24 points over 1h, 4h and 24h, 42 over 7d, each the
        capture nearest its instant —, read by the page after its chart. Never Binance's open interest. The market's,
        for anyone; no account read."""
        from openinterests.market import capture
        coin = self.coin_of(coin) if coin else None
        span = {"1h": 3_600_000, "4h": 14_400_000, "24h": 86_400_000, "7d": 7 * 86_400_000}.get(period or "24h")
        if coin is None or span is None:
            return {"oi": []}
        n = 42 if period == "7d" else 24
        now_ms = int(self.clock() * 1000)
        root = Path(self.service._momentum)
        got = capture.samples(root, coin, [now_ms - span + span * i // n for i in range(n + 1)])
        return {"oi": [[t, float(v)] for t, v in got]}

    def asset_series(self, coin, unit=None, start=None) -> dict:
        """THE PANES' SERIES PER CANDLE AT THE CHART'S UNIT (`SERIES_PATH`; framing 88, lot 5): Hyperliquid's open
        interest `[t, open, high, low, close]` in dollars, and on 4h, D and W the mean hourly funding paid within each
        candle, from `start` (the chart's first candle) — each with its first instant kept (`kept_series.candles`). Read
        from the files the capture keeps, nothing from the network; the market's, for anyone. The asset asked is kept to
        the hour from then on (`kept_series.want`)."""
        from openinterests.market import kept_series
        coin = self.coin_of(coin) if coin else None
        unit = kept_series.unit_of(unit)
        if coin is None or unit is None:
            return {"oi": []}
        try:
            start = int(start) if start not in (None, "") else None
        except ValueError:
            start = None
        now_ms = int(self.clock() * 1000)
        root = Path(self.service._momentum)
        try:
            kept_series.want(root, coin, now_ms=now_ms)
        except OSError:
            log.warning("asset series: %s not marked wanted", coin, exc_info=True)
        return kept_series.candles(root, coin, unit, start_ms=start, now_ms=now_ms)

    def _levels_url(self, coin) -> "str | None":
        """WHERE THE ASSET'S PAGE READS ITS LEVELS, None on a market not collected (`oi_levels.collected`): neither OI
        profile, nor Liquidations, nor Positioning there."""
        from openinterests.market import oi_levels
        return (f"{LEVELS_PATH}?coin={quote(ui_slug(coin))}"
                if oi_levels.collected(oi_levels.load(self.service._momentum, coin)) else None)

    def asset_levels(self, coin) -> dict:
        """THE MARKET'S OPEN INTEREST BY PRICE AND ITS LIQUIDATION LEVELS (`LEVELS_PATH`; framing 106, lot 7): the
        document the pull keeps, nothing from the network; no account of ours read, no address in it."""
        from openinterests.market import oi_levels
        coin = self.coin_of(coin) if coin else None
        if coin is None:
            return {"state": "none"}
        return oi_levels.page(oi_levels.load(self.service._momentum, coin), int(self.clock() * 1000))

    def home_oi(self, w=None) -> dict:
        """THE HOME'S OPEN INTEREST OVER A PERIOD (`HOME_OI_PATH`; framing 90, lot 3): Total, Crypto, TradFi and BTC in
        dollars, from the files the capture keeps (`home_oi.window`), nothing from the network; the market's, for
        anyone."""
        from openinterests.market import home_oi
        return home_oi.window(Path(self.service._momentum), w)

    def _home_table(self) -> tuple:
        """`(table, categories read, capture late, figures read)`: Markets' facts as the asset pages keep them
        (`_left_table`, one computation a minute for every page), never read from the network. A capture late gives no
        figure (`columns.facts`): UNKNOWN, never « None right now »."""
        from openinterests.app import columns
        now_ms = int(self.clock() * 1000)
        cap, _bases, _extra, (table, _per) = self._left_table(Path(self.service._momentum), now_ms, per=False)
        late = columns.is_stale(cap, now_ms) or not cap
        return table, columns.categories_read(cap), late, not late

    def home_part(self) -> dict:
        """THE HOME'S ACCOUNT PART (`HOME_PART_PATH`; framing 90, lot 4): the account's watchlist on its own period, its
        Markets cards ranked at its setting (`columns.load`: its themes, scope and filters — Markets' own), and the scope
        its menu writes back; from its own files and the minute's table."""
        from openinterests.app import columns, home_page, watchlist
        root = Path(self.service._momentum)
        table, cats, late, read = self._home_table()
        watch = dict(watchlist.load(root), tf=watchlist.period(root))
        return {**home_page.part(table, columns.load(root), watch, cats=cats, late=late, read=read,
                                 marks=self._home_marks(root, watch.get("coins") or [])), **self._agent_said(root)}

    def _agent_said(self, root) -> dict:
        """THE AGENT'S MARKETS, ITS LAST 7 DAYS AND THEIR UNSEEN COUNT (story 8.2, AD-10), as data: nothing for a list it
        never kept; its log unread, nothing — never the Home's part lost."""
        from openinterests.app import watchlist
        try:
            return watchlist.digest(root, int(self.clock() * 1000))
        except Exception:                                   # noqa: BLE001 — the watchlist stays, without its digest
            log.exception("web home agent")
            return {}

    def _home_marks(self, root, coins) -> dict:
        """THE EVENTS ALIVE ON THE ACCOUNT'S WATCHED MARKETS (spotting, story 7.6, AD-21): `live`, `state` and `checked`
        read from their files, nothing asked of Hyperliquid; unreadable, no mark — never the Home's part lost."""
        from openinterests.spotting import live
        who = account_files.named()
        try:
            return live.marks(root, who, account_files.account_root(root, who) if who else None, list(coins),
                              int(self.clock() * 1000))
        except Exception:                                   # noqa: BLE001 — the watchlist stays, unmarked
            log.exception("web home marks")
            return {}

    def home_markets(self, tf=None) -> dict:
        """A VISITOR'S MARKETS CARDS AT ANOTHER PERIOD (`HOME_MARKETS_PATH`): the product's setting, the market's own."""
        from openinterests.app import home_page
        table, cats, _late, read = self._home_table()
        return home_page.visitor_markets(table, tf, cats=cats, read=read)

    def _now_px(self, coin) -> "tuple | None":
        """THE ORDER NETWORK'S MIDS JUST READ FOR THIS PAGE, dated (`Service.display_mids`) — on Testnet only, where the
        page's prices are the order network's; on Mainnet the page keeps its own (Vincent, 2026-11-15: « issu du bon
        réseau »). Never a read of its own."""
        from openinterests.execution import network
        if not network.shown():
            return None
        #: NONE READ YOUNG ENOUGH, STILL THE DESK'S TIME (Codex's adversarial review of 5da09c8d): a price a redraw brings
        #: later is judged on it, never on the browser's own clock — no mid, the skeleton
        return (self.service.display_mids(coin.split(":", 1)[0] if ":" in coin else None)
                or ({}, int(self.clock() * 1000)))

    def _now_prev_day(self, coin) -> "dict | None":
        """THE ORDER NETWORK'S PREVIOUS DAY PRICES, FROM THE READ ITS MIDS COME FROM (`Service.display_prev_day`): the
        base of the 24h change beside Testnet's mark — on Testnet only, never a read of its own."""
        from openinterests.execution import network
        if not network.shown():
            return None
        return self.service.display_prev_day(coin.split(":", 1)[0] if ":" in coin else None)

    def _idea_fate(self, root, coin, idea, ideas) -> dict:
        """WHAT BECAME OF THE IDEA THE ADDRESS NAMES, read only when it is not live on the asset (§5.2): `asked`, and
        `ended`, the idea when it ended (its « Ended » card)."""
        from . import pages
        if not idea or any(i["id"] == idea and i["coin"] == coin for i in ideas[0]):
            return {"asked": None, "ended": None}
        fate, ended = pages.requested(root, idea, coin)
        return {"asked": fate, "ended": ended}

    def _left_table(self, root, now_ms: int, *, per: bool = True) -> tuple:
        """`(capture, bases, facts, (table, per_market))` for the asset's page and its view, kept while their inputs hold.
        `per=False`: the column's own figures only if ready — None otherwise, never computed here (Vincent, 2026-11-15:
        the page opens without waiting for its column)."""
        #: EVERY PAGE'S, ONE AT A TIME (lot L2): pages of several accounts no longer wait on the press lock — twenty views
        #: of a cold minute compute these once, not twenty times (a leaf lock: calculation and files only)
        with self._caches:
            return self._left_table_kept(root, now_ms, per=per)

    def _left_table_kept(self, root, now_ms: int, *, per: bool = True) -> tuple:
        from openinterests.app import columns
        #: THE LAST CAPTURE KEPT WHILE ITS FILE IS UNCHANGED (2026-11-04: 0.16 s of a warm page decompressing it twice)
        with _lap("capture"):
            seen, cap = self.service._capture_snapshot(now_ms)
        #: THE BASES OF THE CHANGES, KEPT WITH THEIR CAPTURE (measured 2026-11-03: 0.55 s a page on the VPS): the captures
        #: each window before the capture's own time (`columns.bases`), as Markets reads them — never the render's
        anchor = (cap or {}).get("t_ms")
        kept = getattr(self, "_bases", None)
        if kept is None or kept[0] != anchor:
            with _lap("bases"):
                kept = self._bases = (anchor, columns.bases(root, cap))
        bases = kept[1]
        #: THE LEFT PANE'S FIGURES KEPT WHILE THEIR INPUTS HOLD (2026-11-04: 0.15 s of a warm page): the capture, its
        #: bases, the facts file
        with _lap("facts_file"):
            extra = _facts_doc(root)
        facts_key = []
        for p in (root / "markets-facts.json", root.joinpath(*columns.CLOSED_HOURS), root / columns.HELD_FILE):
            try:
                st_facts = p.stat()
                facts_key.append((st_facts.st_mtime_ns, st_facts.st_size))
            except OSError:
                facts_key.append(None)
        facts_key = tuple(facts_key)
        #: AND THE MINUTE (D4, independent review of L3): a capture late, a facts pass older than its two hours, judged
        #: against now — never a pane kept as current past it
        #: THE CAPTURE'S KEY FROM THE SNAPSHOT THIS TABLE IS COMPUTED FROM — never read again after (Codex, 796a0372)
        key = (seen, kept[0], facts_key, now_ms // 60_000)
        left = getattr(self, "_left", None)
        if key[0] is None or left is None or left[0] != key:
            with _lap("table"):
                left = (key, (columns.facts(cap, bases, extra, now_ms=now_ms), None))
            if key[0] is not None:
                self._left = left
        if per and left[1][1] is None:
            left = (left[0], (left[1][0], columns.per_market(left[1][0])))
            if key[0] is not None:
                self._left = left
        return cap, bases, extra, left[1]

    def markets_facts(self) -> dict:
        """MARKETS' FACTS WHOLE, AS AN ASSET'S PANE DRAWS FROM THEM (`asset_page.FACTS_PATH`): the kept left table's
        (`_left_table`), read when the pane is about to change — its page carries its column's only. AND EACH MINUTE THE
        PAGE IS OPEN (Vincent, 2026-11-27: « au bout d'un moment la colonne de gauche se vide et affiche data delayed »):
        with its capture's lateness (D4), as Markets' minute brings it — `stale`, `late_at`."""
        from openinterests.app import columns
        now_ms = int(self.clock() * 1000)
        cap, _bases, _extra, (table, per) = self._left_table(Path(self.service._momentum), now_ms)
        late = columns.late_at(cap)
        return {"facts": per if per is not None else columns.per_market(table),
                **({"stale": True} if columns.is_stale(cap, now_ms) else {}),
                **({"late_at": late} if late is not None else {})}

    def _follow(self, plan_id) -> dict:
        """A TRADE'S STATE FOR ITS ASSET'S PAGE, manual or a strategy's: the desk's own (`state`), with its position's
        rows and a close's estimated fees once filled, its size and risk while its limit rests."""
        st = self.state(plan_id)
        f = self._plan(plan_id)
        proposition = self._proposal(f) if f else None
        if st.get("panel") == "filled" and proposition is not None:
            st["held"] = self._asset_position(f, proposition)
            held = (st["held"] or {}).get("held") or {}
            #: A GESTURE CHOSEN, NOT SENT (manual trade mandate §0octies): the block shows what follows, and its press
            pending = self._pending_move(f, proposition)
            if pending:
                st["pending"] = pending
        if st.get("panel") == "prepared" and proposition is not None:
            from openinterests.app import market_page as market
            from openinterests.app import trade_view
            from openinterests.execution import trader
            from openinterests.orders import quotes
            q = quotes.last(self.service._approval_dir, proposition["intention_id"], quotes.CONFIRMED) or {}
            #: AS LAST MODIFIED ON THE BOOK (§0decies): its limit, its size and its stop, the figures the book holds
            mods = [l for l in market.read_lines(trader.paths(Path(self.service._momentum))["trades"])
                    if l.get("intention_id") == proposition["intention_id"] and l.get("event") == "entry_modified"]
            if q.get("qty") and mods:
                q = dict(q, qty=mods[-1]["quantity"], limit_px=mods[-1]["limit_px"], stop=mods[-1]["stop"])
            if q.get("qty"):
                fig = trade_view.quote_figures(f, q)
                st["size"], st["risk"] = fig["size"], fig["risk"]
        if st.get("panel") == "confirming" and proposition is not None:
            #: NEW FIGURES SHOWN AFTER A PRESS (§0septies.2): the quote in full, and the one the block showed before
            shown = self._shown_lines(proposition["intention_id"])
            if shown:
                st["quote_full"] = shown[-1]
                if len(shown) > 1:
                    st["was"] = shown[-2]
        #: ITS LAST ANOMALY, DATED (manual trade mandate §0septies.6): what Telegram no longer says
        if proposition is not None:
            from openinterests.execution import trader
            seen = trader.anomalies(Path(self.service._momentum)).get(proposition["intention_id"])
            #: WHILE IT HOLDS (independent review of C2): a protection the exchange accepted since — a stop, a Target —
            #: ends it; the block then says what rests, never an old alert beside a ✓
            if seen and not self._protected_since(f, seen[-1][0]):
                st["anomaly"] = seen[-1]
        return st

    def _protected_since(self, f, at_ms) -> bool:
        """Whether a protection of this trade — a stop, a Target's sale — was accepted by the exchange after `at_ms`."""
        from openinterests.app import market_page as market
        from openinterests.execution import trader
        n = (f.get("approval") or {}).get("number")
        if n is None:
            return False
        ours, acked = set(), []
        for e in market.read_lines(trader.paths(Path(self.service._momentum))["journal"]):
            if e.get("event") == "target" and e.get("intent") in ("protect", "take_profit") \
                    and (e.get("boundary") == n or (e.get("boundary") or 0) // 1000 == n):
                ours.add(e.get("cloid"))
            elif e.get("event") == "ack" and e.get("cloid") in ours:
                acked.append(int(float(e.get("t") or 0) * 1000))
        return any(t > at_ms for t in acked)

    def _shown_lines(self, ident) -> list:
        """The quotes shown for an intention, in order (`quotes.SHOWN`)."""
        from openinterests.orders import quotes
        try:
            text = (Path(self.service._approval_dir) / quotes.FILE).read_text(encoding="utf-8")
        except OSError:
            return []
        out = []
        for raw in text.splitlines():
            try:
                l = json.loads(raw)
            except ValueError:
                continue
            if l.get("intention_id") == ident and l.get("event") == quotes.SHOWN:
                out.append(l)
        return out

    def _pending_move(self, f, proposition) -> "dict | None":
        """THE GESTURE CHOSEN AND NOT SENT (`_move_first`, a minute): its kind and price or part, why it cannot be sent
        if so, and a Reduce's estimates — what the block shows above its press."""
        first = self._move_first.get(proposition["intention_id"])
        if first is None or self.clock() - first[0] > CLOSE_CONFIRM_S:
            return None
        facts = self._move_facts(f)
        if facts is None:
            return None
        sheet = self._move_sheet(facts, first[1], first[2])
        out = {"kind": first[1], "value": str(first[2]), "refused": sheet["refused"]}
        if first[1] == "reduce" and not sheet["refused"]:
            out["estimates"] = close_estimates(facts, Decimal(str(first[2])))
        return out

    def _strategy_plan(self, coin) -> "str | None":
        """THE STRATEGY'S TRADE A MARKET HOLDS, as the minute's render wrote it (`markets-states.json`): a plan to
        decide, its order or its position; None."""
        try:
            return (json.loads((mine(self.service._momentum) / MARKET_STATES).read_text()).get("plans") or {}).get(coin)
        except (OSError, ValueError, AttributeError):
            return None

    def _engaged(self, f) -> bool:
        """A STRATEGY'S TRADE ENGAGED — filled, its proposal decided, or its first press awaiting its confirmation —,
        read from the records alone (no network): what an asset's page still presents of a strategy."""
        if f["execution"]["state"] == "declared":
            return True
        p = self._proposal(f)
        if p is None:
            return False
        return (self._decided(p["intention_id"]) is not None
                or (p["nonce"], self.service._approbateur) in self.service.repondeur._premiers)

    def _strategy_view(self, coin, plan_id) -> "dict | None":
        """A STRATEGY'S TRADE ON ITS ASSET'S PAGE (arbitrages G and L, UX-M1 v2 — a preview, the strategy pages' detail
        later): its decision and its follow in the same panel as a manual trade's; its name and its signal's age under
        the header. None when the desk has nothing to show for it."""
        from . import ui
        f = self._plan(plan_id)
        #: A PROPOSAL IS NOT EVEN READ (2026-11-03: the page waited on its quote's Testnet reads to drop it)
        if f is None or not self._engaged(f):
            return None
        st = self._follow(plan_id)
        if st.get("panel") in (None, "none", "closed", "rejected"):
            return None
        #: ONLY THE MANUAL TRADES ARE PRESENTED (Vincent, 2026-11-03): a strategy's proposal is not shown — the market
        #: shows its manual preparation —; its trade once engaged (approved, on the book, held) stays, never a hidden
        #: exposure
        if st.get("panel") in STRATEGY_PROPOSALS:
            return None
        limit = (f.get("limit_order") or {}).get("price")
        basis = Decimal(str(limit or f["execution"]["suggested"]["entry_price"]))
        return {"coin": coin, "plan_id": plan_id, **st, "is_strategy": True,
                "trade": {"direction": f.get("direction") or "long", "kind": "limit" if limit else "market",
                          "limit": limit, "stop": f["initial_stop"], "target": f["target"]["price"],
                          "rr": str(ui.rr_now(f, basis) or "—")},
                "strategy": {"name": ui.strategy_name(f), "at": (f.get("entry") or {}).get("at"),
                             "until": f.get("signal_expires_at")}}

    def _stale_manual(self, plan_id) -> "tuple | None":
        """`(coin, unit)` when `plan_id` is a manual trade whose assisted price is older than its unit's last close."""
        from openinterests.orders import manual
        path = manual.folder(Path(self.service._momentum)) / f"{plan_id}.json"
        try:
            m = json.loads(path.read_text())
        except (OSError, ValueError):
            return None
        late = manual.stale(m.get("assisted") or {}, int(self.clock() * 1000))
        return (m["instrument"], late) if late else None

    def approve_asset(self, coin) -> dict:
        """APPROVE ON AN ASSET'S PAGE (§0quinquies.8, lot 2): its manual trade written from its preparation
        (`manual.create`, refused in its own words), proposed and shown as a prepared entry is — the fresh quote, the
        figures Confirm then submits —, without any Telegram message (arbitrage A); the preparation then lives in the
        record."""
        from openinterests.orders import manual
        root = Path(self.service._momentum)
        m = manual.live(root, coin, self.service._approval_dir)
        sp = self._strategy_plan(coin) if m is None else None
        if sp is not None and self._strategy_view(coin, sp) is not None:
            #: A STRATEGY'S TRADE: its own Approve, as on its card and its trade page
            out = self.press(sp, "approve")
            return {**out, "state": self.asset(coin)}
        created = m is None
        if m is None:
            st = self.asset(coin)
            d, fig = st.get("draft") or {}, st.get("figures") or {}
            #: A TRADE SIGNAL'S ORDER IS SIGNED TRADING'S ONLY (adversarial review of 8f3ff675, I2): the trader's own path
            #: confirms and sends later, where the server's pre-send control (`_signal_refusal`) is not replayed — never
            #: a record written for it here
            if manual.is_signal(d.get("origin")):
                return {"ok": False, "say": SIGNAL_SIGNED_ONLY, "state": st}
            if st.get("why") or not fig.get("qty"):
                return {"ok": False, "say": st.get("why") or "Set the stop and the Target first.", "state": st}
            price = d.get("entry") if d.get("kind") == "limit" else st.get("now")
            #: AN ASSISTED PRICE OLDER THAN ITS UNIT'S LAST CLOSE is recomputed first (§1.3: until Confirm)
            options = manual.assisted(d)
            late = manual.stale(options, int(self.clock() * 1000))
            if late:
                return {"ok": False, "say": f"Updated at the {late} close", "stale": True, "state": st}
            try:
                m = manual.create(root, coin=coin, direction=d["direction"], entry={"kind": d["kind"], "price": price},
                                  stop=d["stop"], target=d["target"], now_ms=int(self.clock() * 1000),
                                  approval_dir=self.service._approval_dir, assisted_prices=options or None,
                                  #: a page's preparation, or one older than revisions — as the draft's reset reads it
                                  page=d.get("page") is True or not d.get("rev"),
                                  #: A SIZE TYPED, KEPT THROUGH EVERY QUOTE, its risk at the price shown (Vincent, 2026-11-19)
                                  risk_usd=d.get("risk") or fig.get("forced_usd"), size=d.get("size"),
                                  leverage=d.get("lev"), origin=d.get("origin"))
            except manual.Refused as exc:
                return {"ok": False, "say": str(exc)[:1].upper() + str(exc)[1:], "state": st}
            manual.drop_draft(root, coin)
        out = self.press(m["id"], "approve")
        if created and not out.get("ok"):
            #: A REVIEW ORDER REFUSED LEAVES NOTHING WRITTEN (Vincent's phone, 2026-11-03, HYPE): the trade just written
            #: is withdrawn and its preparation given back as it was, the refusal said
            self._give_back(m)
        return {**out, "state": self.asset(coin)}

    def cancel_asset(self, coin) -> dict:
        """CANCEL BEFORE CONFIRM (lot 2): the manual trade approved but not confirmed is withdrawn — its proposal
        rejected, its record revoked — and its preparation given back as it was; after Confirm, Cancel order is the
        order's own gesture (`cancel`)."""
        from openinterests.orders import manual
        from openinterests.ideas import recommendations as recs
        root = Path(self.service._momentum)
        m = manual.live(root, coin, self.service._approval_dir)
        if m is None or self.state(m["id"]).get("panel") not in _PREPARING:
            return {"ok": False, "say": "Nothing to cancel here.", "state": self.asset(coin)}
        self._give_back(m)
        return {"ok": True, "state": self.asset(coin)}

    def _withdraw(self, m) -> None:
        """A MANUAL TRADE NOT CONFIRMED, WITHDRAWN — Cancel's own act: its record revoked FIRST (the trader never sends
        a revoked trade; failed, nothing changed — independent review of #1243), then its proposal rejected if pressed."""
        from openinterests.ideas import recommendations as recs
        pressed = self.state(m["id"]).get("panel") == "confirming"
        recs.revoke(Path(self.service._momentum), m["id"], at_ms=int(self.clock() * 1000))
        if pressed:
            self.press(m["id"], "reject")

    def _still_preparing(self, m) -> bool:
        """A MANUAL TRADE STILL ITS PAGE'S PREPARATION, PROVED (independent review of #1243: a decisions' register
        broken read a confirmed order « to decide », and a visit cancelled it): every register read whole — the
        proposals, the decisions, the trader's —, its proposal read, no decision on it, nothing from the trader for it.
        Unread or absent is never « a preparation »: the state is kept, Cancel stays its gesture."""
        from openinterests.notify import recommendations as rt
        from openinterests.execution.l4 import registry
        from openinterests.execution import trader
        try:
            reads = [registry.read(Path(self.service.repondeur._intentions)),
                     registry.read(Path(self.service.repondeur._intentions).with_name("decisions.jsonl")),
                     registry.read(trader.paths(Path(self.service._momentum))["trades"])]
        except Exception:                                   # noqa: BLE001 — unread: not proved
            return False
        #: ABSENT IS NOT EMPTY (consolidated review of #1243 at e339ba5c: the proposals' register gone, a confirmed
        #: order withdrawn): every register present and whole, and the trade's own proposal read in it
        if any(r.get("verdict") != registry.INTACT for r in reads):
            return False
        idents = {l.get("intention_id") for l in reads[0].get("lines") or () if l.get("event") == "proposée"
                  and rt.is_recommendation(l) and rt.rec_id_of(l) == m["id"]}
        if not idents:
            return False
        return not any(l.get("intention_id") in idents for r in reads[1:] for l in r.get("lines") or ())

    def _give_back(self, m) -> None:
        """A MANUAL TRADE NOT CONFIRMED, WITHDRAWN: its proposal rejected if pressed, its record revoked, its preparation
        given back as it was — each assisted price with its origin (recomputed at the page's next read)."""
        from openinterests.orders import manual
        from openinterests.ideas import recommendations as recs
        root = Path(self.service._momentum)
        self._withdraw(m)
        limit = (m.get("order") or {}).get("price")
        given = {"direction": m["direction"], "kind": "limit" if limit else "market", "entry": limit, "stop": m["stop"],
                 "target": m["target"]["price"]}
        for k, o in (m.get("assisted") or {}).items():
            given.update({f"{k}_from": o.get("words") or o["name"], f"{k}_opt": o})
        #: AND WHAT WAS CHOSEN FOR THIS TRADE (Codex adversarial, 2026-11-19: a typed size given back as the Profile's):
        #: its size typed, else its risk forced, and its leverage
        if m.get("forced_qty"):
            given["size"] = m["forced_qty"]
        elif m.get("forced_risk_usd"):
            given["risk"] = m["forced_risk_usd"]
        if m.get("forced_leverage"):
            given["lev"] = m["forced_leverage"]
        #: given back to the page that cancelled it: a visit's end resets it as any page's preparation
        manual.save_draft(root, m["instrument"], dict(given, page=True), now_ms=int(self.clock() * 1000))

    def _manual_live(self, coin) -> "dict | None":
        """THE ASSET'S MANUAL TRADE UNDER WAY (`manual.live`), the trader's path's alone. A SIGNED ACCOUNT HAS NONE
        (Testnet switch, live 2026-11-19: the operator's folder holds the trader's records, one left « under way » by
        the trader stopped before writing its end, and BTC said « Nothing to prepare. »): its trades are its relay's and
        Hyperliquid's, never a manual record — none read as its own."""
        if self._signed():
            return None
        from openinterests.orders import manual
        return manual.live(Path(self.service._momentum), coin, self.service._approval_dir)

    def prepare(self, coin, changes) -> dict:
        """THE PREPARATION KEPT AS THE PAGE LEAVES IT (`manual.save_draft`), then the asset's state; a manual trade
        under way is not prepared again; a price refused is said, nothing written."""
        from openinterests.orders import manual
        root = Path(self.service._momentum)
        #: ANY CHANGE OF THE PREPARATION — the signed « Cancel » of a new price its own (`ui.SIGNED_JS`) — forgets the new
        #: price a press showed (`entry_press`): the ticket back
        if isinstance(coin, str):
            self._per_account("requoted").pop(coin, None)
        if not isinstance(coin, str) or not coin or self._manual_live(coin) is not None:
            return {"ok": False, "say": "Nothing to prepare.", "state": self.asset(coin) if coin else {}}
        from openinterests.orders import budget
        #: « PREPARE » OF THE LONG / SHORT POSITION TOOL (framing 88, lot 4, A3 and B5: « Prepare relit l'état du compte à
        #: l'appui. Le serveur refuse l'écriture d'un brouillon quand une position ou un ordre au repos existe sur
        #: l'actif »): the asset's state read at Hyperliquid now (`_state_now`, never the page's reads kept) — anything but
        #: a preparation (a position, an order resting, an entry under way, a new price to confirm) refuses it, nothing
        #: written; one opened on Hyperliquid's own interface or another tab included
        if isinstance(changes, dict) and changes.get("tool") is True:
            changes = {k: v for k, v in changes.items() if k != "tool"}
            if self._state_now(coin).get("panel") != "prepare":
                return {"ok": False, "say": OPEN_ON_ASSET, "rev": manual.revision(root, coin)}
            #: NO SIZE THE TICKET WOULD SEND, NOTHING WRITTEN (adverse review of b577f428, 3): a stop on the wrong side,
            #: a size under the minimum, the free margin short — the tool's own verdict, the ticket's
            sized = self.tool_size(coin, changes)
            if not sized.get("ok") or not sized.get("qty"):
                return {"ok": False, "say": sized.get("why") or sized.get("say") or "Not available",
                        "rev": manual.revision(root, coin)}
        #: THE SAVE'S OUTCOME AND ITS REVISION SAID APART FROM ITS DRAWING (Codex adversarial review of 72df03e2 against
        #: framing 67: a change saved and its ticket not read answered « ok » with no revision — the page's next change,
        #: on its former revision, refused « changed in another page », and that refusal, its drawing refused too,
        #: answered « ok »): the page takes its next change's base from `rev`, drawn or not; a refusal stays one
        try:
            manual.save_draft(root, coin, changes if isinstance(changes, dict) else {}, now_ms=int(self.clock() * 1000))
        except manual.Refused as exc:
            said = {"ok": False, "say": str(exc)[:1].upper() + str(exc)[1:], "rev": manual.revision(root, coin)}
            try:
                return {**said, **self._answer_view(coin)}
            except budget.Yielded:
                return said
        saved = {"ok": True, "rev": manual.revision(root, coin)}
        try:
            return {**saved, **self._answer_view(coin)}
        except budget.Yielded as busy:
            #: ITS TICKET NOT READ, THE PAGES' SHARE SPENT: its page asks its view (`PREPARE_WAIT_S`), which draws it
            log.info("web prepare %s: %s", coin, busy)
            return {**saved, "say": str(busy), "wait": PREPARE_WAIT_S}

    def entry_placed(self, coin) -> None:
        """A SIGNED ENTRY HELD AT HYPERLIQUID (`relay.Trading._put`): the preparation it was sent from dropped, as Review
        order drops the trader's (`approve_asset`) — its order cancelled or its position closed, the ticket is a blank one
        (Vincent, 2026-11-27: « il garde les chiffres précédents »); the new price a press showed forgotten with it. NO LOCK
        TAKEN (adversarial review of 902f1d3d: the relay's answer waited on a view holding the account's): a file removed
        and a memo forgotten, each whole on its own — a change saved meanwhile lands before or after, either a ticket."""
        from openinterests.orders import manual
        self._per_account("requoted").pop(coin, None)
        manual.drop_draft(Path(self.service._momentum), coin)

    # -- the pre-order review (epic-pre-order-review, S1.4) -------------------------------------------------------------

    def _preorder_worker(self):
        """The map's worker, started once at the first review (AD-49): it builds a coin's map only when a review wants
        it. Under its own lock, never `_caches`, which a press takes (adversarial review of 1de0a541)."""
        with _PREORDER_START:
            if self.preorder is None:
                from openinterests.preorder import worker
                #: ON THE CLOCK THE ENTRIES' MINUTE IS COUNTED ON (`orders.budget`), a spend dated by another being unreadable
                #: to them — never `self.clock`, whole seconds, on which a wait of a fraction of one never ends
                budget = getattr(self.trading, "budget", None)
                self.preorder = worker.Worker(self.service._momentum,
                                              clock=budget.clock if budget else time.time).start()
            return self.preorder

    def _review_ahead(self, coin) -> list:
        """The candles the pre-order review of the coin lacks, named to the page, which reads them at Hyperliquid on its
        own minute (Vincent, 2026-12-23: « les données sont déjà dispo puisqu'elles sont affichées dans la page »); a
        failure never touches the view."""
        try:
            return self._preorder_worker().needs(str(self._account()), coin)
        except Exception:                               # noqa: BLE001 — the review reads it itself later
            import logging
            logging.getLogger(__name__).warning("the review of %s not prepared", coin, exc_info=True)
            return []

    def review_order(self, coin: str, base) -> "tuple[str, dict | None]":
        """THE ORDER A REVIEW IS OF: the account's ticket as its last drawing kept it (`_preparation`), at the revision
        the page holds. `("pending", None)`: no ticket drawn yet at that revision; `("none", None)`: the ticket holds no
        entry — a side, a price and a size (PO-REQ-55: nothing computed then); else `("order", {coin, side, type, entry,
        stop, target, size, leverage, liquidation})`, the liquidation the ticket's « Liq. price » rule
        (`margin.liquidation` at the leverage in force, AD-71) at the price the ticket's figures are at."""
        from openinterests.execution import margin as mg
        kept = self._per_account("ticket").get(coin)
        if kept is None or str(kept.get("rev")) != str(base):
            return "pending", None
        d, fig = kept.get("draft") or {}, kept.get("figures") or {}
        if d.get("direction") not in ("long", "short") or not fig.get("qty"):
            return "none", None
        short, q = d["direction"] == "short", fig.get("quote") or {}
        try:
            if q:
                at = Decimal(str(q["limit_px"] if d.get("kind") == "limit" else q["book"]))
            elif fig.get("at"):
                at = Decimal(str(fig["at"]))
            else:
                return "none", None
            lev, top = fig.get("lev"), fig.get("lev_max")
            liq = mg.liquidation(at, int(lev), int(top), short=short) if lev and top else None
        except (ArithmeticError, KeyError, TypeError, ValueError):
            return "none", None
        return "order", {"coin": coin, "side": d["direction"], "type": "limit" if d.get("kind") == "limit" else "market",
                         "entry": format(at, "f"), "stop": d.get("stop") or None, "target": d.get("target") or None,
                         "size": str(fig["qty"]), "size_typed": bool(d.get("size")), "leverage": lev,
                         "risk_typed": d.get("risk") or None, "leverage_typed": d.get("lev") or None,
                         "liquidation": None if liq is None else format(liq, "f")}

    def _journaled(self, account) -> "dict | None":
        """THE ENTRIES THE APP JOURNALED ON THE ACCOUNT (`orders.state.State.journaled`, its file): a signed account's;
        the trader's path keeps its own, not read here — None, never « no entry »."""
        if not self._signed():
            return None
        try:
            #: THE RELAY'S OWN FILE (its root, its network): the one its entries are journaled in
            entries, _live = self.trading._state(account).journaled()
        except account_files.NoAccount:
            raise
        except (OSError, ValueError):
            return None
        return entries

    def _scan_s(self, root, asked: str, now_ms: int) -> bool:
        """IS `asked` A MESSAGE OF THE SCAN (`spotting.ring`), no alert of the watchlist: Portfolio's « From alerts », the
        week's and the month's lines and the effects read every `alert_id` as an alert's, whatever its kind. Written before
        its link exists, so known once for all."""
        known = self.__dict__.setdefault("_scan_ids", {})
        if asked not in known:
            from openinterests.spotting import store
            if len(known) >= 1000:                              # the id is the request's own words
                known.clear()
            try:
                known[asked] = store.ring(root, asked, now_ms) is not None
            except Exception:                                   # noqa: BLE001 — a review never waits on it
                log.exception("web review: the scan's messages not read")
                return False
        return known[asked]

    def review(self, coin, body) -> "tuple[int, dict]":
        """THE PRE-ORDER REVIEW OF THE TICKET (S1.4; AD-33, AD-43; contracts `review_request`, `review_answer`,
        `trace_line`): computed from the map of the last close, the account's files and the ticket the server kept, with
        no read of the network and under no lock of the desk; recorded in the account's folder — a drawn state when the
        ticket, the facts fired or the rows change, a held one when the same state is still shown 3 s later, the
        outcome of each session ended (AD-42). The account the request names; none named, `NoAccount` raised, never a
        review of « nobody ». The rows are S1.5's to draw."""
        import re
        from openinterests.account import history
        from openinterests.execution import network
        from openinterests.preorder import account as paccount, catalogue as cm, record, review as rv
        body = body if isinstance(body, dict) else {}
        if "candles" in body:
            #: THE CANDLES ITS PAGE READ (`_review_ahead`), its account's review's alone; nothing reviewed here
            taken = isinstance(coin, str) and self._signed() and self._preorder_worker().take(
                str(self._account()), coin, body["candles"])
            return 200, {"taken": bool(taken)}
        base, why, alert = body.get("base"), body.get("why") or "change", body.get("alert")
        if (not isinstance(coin, str) or not coin or isinstance(base, bool) or not isinstance(base, int)
                or why not in REVIEW_WHY):
            return 400, {"say": "Refused."}
        alert = alert if isinstance(alert, str) and re.fullmatch(r"[0-9a-f]{16}", alert) else None
        kind, order = self.review_order(coin, base)
        if kind == "pending":
            return 200, {"base": base, "pending": True}
        if order is None:
            return 200, {"base": base, "hash": None, "html": ""}
        root, net, account = Path(self.service._momentum), network.current(), self._account()
        folder = history.folder(root, net)                      # NoAccount: no account named, raised
        now_ms = int(self.clock() * 1000)
        if alert and self._scan_s(root, alert, now_ms):
            alert = None
        journal = self._journaled(account)
        #: THE LAST ENTRY JOURNALED, the fills' freshness bound (AD-66); the journal not read: now — fills not read
        #: since are « not read », never an entry missed
        journaled_ms = now_ms if journal is None else max((int(e["at"]) for e in journal.values() if e.get("at")),
                                                          default=None)
        given = self.trading.given(account) if self._signed() else None
        acc = paccount.inputs(root, net, coin, given, now_ms, journaled_ms=journaled_ms)
        guard = self.__dict__.setdefault("_review_guards", {})
        with _PREORDER_START:
            lock = guard.setdefault((str(account or "")).lower(), threading.Lock())
            tail = self.__dict__.setdefault("_review_tail", record.Tail())
        t0 = time.monotonic()
        with lock:
            lines = tail.lines(folder, now_ms - record.LOOKBACK_MS, now_ms)
            #: EACH SESSION ENDED, ITS OUTCOME, at the account's next review request (AD-42)
            for o in record.outcomes(lines, journal, now_ms):
                if o["outcome"] != record.OPEN:
                    record.append(folder, {"kind": record.OUTCOME, "v": record.V, "t_ms": now_ms,
                                           "coin": o["session"].rpartition("@")[0], **o})
            #: THE PERSON'S CATALOGUE (S3, AD-78): the version the night wrote for the account's person, its ranks,
            #: colours and thresholds; none yet, the packaged one
            from openinterests.coach import person
            #: THE BOOK AS KEPT AT THIS INSTANT (S5.4, AD-96): the quote's reads and the refresh's, no read here
            books = self._books()
            #: AND THE DEPTH KEPT 24 HOURS (S6, AD-116), from memory, no read here
            kept = self._depth()
            live = {"book": books.of(coin, now_ms), **({"depth": kept.of(coin, now_ms)} if kept is not None else {})}
            got = rv.run(order, now_ms, maps=self._preorder_worker(), account=acc,
                         who=str(account) if self._signed() else None,
                         catalogue=cm.load(person_dir=person.folder(root, net, account)),
                         said=record.said_today(lines, coin, journal, now_ms), live=live)
            if got["pending"]:
                return 200, {"base": base, "pending": True}
            if got.get("book_needs") is not None:
                #: WANTED WHILE THE TICKET ASKS ITS REVIEW (75 s after the last request): the refresh reads it again
                books.want(coin, got["book_needs"], now_ms)
            last = record.last_drawn(lines, coin)
            same = last is not None and last.get("hash") == got["hash"]
            if why == "held" and same:
                if not record.held_already(lines, coin, last):
                    #: THE JOURNAL NOT READ: no session — whether the last one ended is unknown (review of 1de0a541)
                    session = None if journal is None else record.open_session(lines, coin, journal, now_ms) or (
                        f"{coin}@{last['t_ms']}" if record.flagged(last.get("shown")) else None)
                    record.append(folder, {"kind": record.HELD, "v": record.V, "t_ms": now_ms, "coin": coin,
                                           "session": session, "hash": got["hash"]})
            elif not (same and last.get("fired") == record.fired_ids(got["facts"]) and last.get("alert_id") == alert):
                record.append(folder, {
                    "kind": record.DRAWN, "v": record.V, "t_ms": now_ms, "coin": coin, "net": net, "base": base,
                    "why": why, "alert_id": alert, "catalogue": got["catalogue"], "horizon": got["horizon"],
                    "ticket": got["ticket"], "map_close_ms": got["map_close_ms"], "inputs": got["inputs"],
                    "facts": got["facts"], "shown": got["shown"], "dropped": got["dropped"], "said": got["said"],
                    "worst_fill": got["worst_fill"], "session": record.open_session(lines, coin, journal, now_ms),
                    "hash": got["hash"], "duration_ms": int((time.monotonic() - t0) * 1000)})
        return 200, {"base": base, "hash": got["hash"], "html": got["html"]}

    def leave(self, coin, base=None) -> dict:
        """AN ASSET'S NEW VISIT (Vincent's test, 2026-11-08: « à chaque fois que je change de page, il faut reset »): its
        preparation dropped before any change in it — never a manual trade under way, its order or its position."""
        from openinterests.orders import manual
        root = Path(self.service._momentum)
        if not isinstance(coin, str) or not coin:
            return {"ok": False}
        m = self._manual_live(coin)
        if m is not None:
            #: A TRADE WRITTEN AT « REVIEW ORDER » AND NOT CONFIRMED IS THE PREPARATION (2026-11-09, SOL: kept six days,
            #: its stop passed): withdrawn as Cancel withdraws it — only the one this visit's page saw (its revision),
            #: made in a page; confirmed, its order or its position, never
            if (m.get("page", True) is False or base is None or str(base) != str(manual.revision(root, coin))
                    or not self._still_preparing(m)):
                return {"ok": False}
            self._withdraw(m)
            manual.drop_draft(root, coin, base=base)
            return {"ok": True, "rev": manual.revision(root, coin)}
        #: THE PREPARATION THE VISIT SAW, and no newer one (GPT review of #1223's closure: a late reset dropped it); a
        #: reset naming none — a page served before — drops nothing (consolidated review of #1227)
        if base is None or not manual.drop_draft(root, coin, base=base):
            return {"ok": False, "rev": manual.revision(root, coin)}
        return {"ok": True, "rev": manual.revision(root, coin)}

    def _answer_view(self, coin) -> dict:
        """THE TICKET DRAWN AFTER A CHANGE (mandate §4.3; the weights of 2026-11-20: 232 units of each ticket read by the
        server): a signed account's from what its page last gave of its reads (`Trading.given`), those it never gave read
        here, within the pages' share."""
        if not self._signed():
            return self.asset_view(coin)
        return self.shown_view(coin, fill=True, kept=self.trading.given(self._account()))

    def asset_view(self, coin, *, closed=None, trade=None, idea=None, ideas: bool = False, listing: bool = False) -> dict:
        """The view below, drawn as the account's page draws itself (plan A3, lot 3: the page for nobody takes its ticket,
        tabs and ideas from it at its opening): within the account and its risk steps — the ticket's « Set my risk »,
        the chip's dot — as `asset_page`."""
        from openinterests.account import profile
        from openinterests.app import ui
        #: A SIGNED ACCOUNT'S READS ONCE FOR THE WHOLE VIEW, ITS ORDERS' TAB INCLUDED (`reading`)
        signed = self.trading.reading(self._account()) if self._signed() else nullcontext()
        with signed, ui.account(self._account(), profile.risk_steps(Path(self.service._momentum))):
            out = self._asset_view(coin, closed=closed, trade=trade, idea=idea, ideas=ideas, listing=listing)
        #: ONCE THE VIEW IS READ: a market that does not exist never gets here
        if self._signed():
            named = self._review_ahead(coin)
            if named:
                out["candles"] = named
        return out

    def _asset_view(self, coin, *, closed=None, trade=None, idea=None, ideas: bool = False, listing: bool = False) -> dict:
        """AN ASSET'S PAGE, WHAT CHANGES WITH ITS TRADE, FOR THE PAGE TO REDRAW IN PLACE (Vincent, 2026-11-03: « il faut
        que ça se fasse directement dans la page »): the state, its panel rendered, the chart's prices, the Orders,
        Position and History tabs and their counts — read as a display (the few-seconds prices cache), never a press.
        `ideas`, asked with the page's idea (`?idea=`): its ideas read again (Strategies › Ideas mandate §5.2) — the card
        gives way to the trade, the one asked stays the one asked — and the open idea's lines on the chart, as the page
        draws them; an action's answer, which knows no address, says nothing of them. `listing`, the page opened from
        Ideas: its list on the left read again too."""
        from openinterests.app import asset_page
        from openinterests.market import chart
        from openinterests.app import idea_card
        from openinterests.execution import network
        #: THE WHOLE VIEW IS A DISPLAY (2026-11-03): its history and its tabs read with its state, each answer once
        with self.service.display_reads():
            with _lap("view.prime"):
                self._prime(coin)
            #: THE IDEA THE PAGE WAS OPENED FROM (Vincent, 2026-11-21): its side for a blank ticket, its unit for Data —
            #: read only for an address naming one, the first view's too
            born = self._born_of(coin, idea) if idea else None
            with _lap("view.state"), idea_side(born):
                st = self.asset(coin)
            trips, numbers = self._closed(coin)
            history = asset_page.history_rows(trips, numbers, coin)
            #: THE TRADE THE PAGE WAS OPENED ON, KEPT THROUGH ITS REFRESH (independent review of 989672ec)
            chosen = asset_page.chosen_of(trips, numbers, coin, trade=trade, closed=closed)
            rows = self._orders(coin)
        orders, position = asset_page.orders_tab(st, rows), asset_page.position_tab(st)
        now_ms = int(self.clock() * 1000)
        with _lap("view.chart"):
            p = asset_page.chart_payload(coin, st, chart.load_candles(Path(self.service._momentum), coin),
                                         now_ms=now_ms, net="test" if network.shown() and not st.get("not_traded") else
                                         "main")
        said = {}
        if ideas:
            from openinterests.app import idea_card
            #: READ AS THE VIEW'S DISPLAY (the Testnet rehearsal of 2026-11-18: Testnet's markets read afresh for the
            #: cards' mark, 1.2 s of each view after a gesture) — `_order_mark`'s own rule, the display's few seconds
            with _lap("view.ideas"), self.service.display_reads():
                html, opened, pane = self._ideas_now(coin, idea, st, now_ms, listing=listing)
            said = {"ideas": {"html": html, "sig": _sig(html, "oiideas"),
                              **({"list": pane, "list_sig": _sig(pane, "oilist")} if pane else {})}}
            if opened and not p.get("held"):
                p = dict(p, held=idea_card.lines(opened))
        #: A TRADE SIGNAL OF THE MARKET (`signal_card`): its levels on the chart while nothing of the ticket is drawn, its
        #: context under the header (the page for nobody takes it from here, `asset_page.SCRIPT` `fill`)
        signal, context = self._signal_of(coin, now_ms)
        if ideas and signal is not None and not p.get("held"):
            from openinterests.app import signal_card
            p = dict(p, held=signal_card.lines(signal), abc=signal_card.marks(signal))
        #: THE TICKET AS THE PAGE DRAWS IT, its « Funding » row included (served a77eac4f, 2026-11-14: gone at a redraw)
        root = Path(self.service._momentum)
        with _lap("view.left"):
            cap, bases, extra, (table, _per) = self._left_table(root, now_ms)
            row = asset_page.centre_table(cap, bases, extra, table, now_ms).get(coin)
        hist = asset_page.history_tab(history, chosen=chosen, review=self._closed_review(trips, chosen))
        #: WHAT THE PAGE FOR NOBODY TAKES AT ITS OPENING (plan A3, lot 3), as the account's page drew it: the chip and its
        #: dot, the header's word, the strategy's line, the tab it opens on, Data's period — the account's setting
        from openinterests.app import columns
        from openinterests.app import ui
        try:
            word = None if account_files.signs(root) else (
                json.loads((mine(root) / MARKET_STATES).read_text()).get("words") or {}).get(coin)
        except (OSError, ValueError, AttributeError):
            word = None
        chip = ui.account_chip(network.shown())
        with _lap("view.ticket"):
            #: THE EVENT'S CARD ABOVE THE TICKET (spotting story 7.3, AD-16, AD-21): from `live`, the event store and
            #: the account's `state` — files only, nothing asked of Hyperliquid
            spot = self._spot_card(root, coin, st, now_ms)
            panel = asset_page.ticket(dict(st, now_px=self._now_px(coin), **({"spot": spot} if spot else {})), row)
        return {"state": st, "panel": panel, "chart": p, **said,
                "chip": chip, "pill": asset_page.pill(asset_page.side_of(word, st)),
                #: NO DATE AND TREND LINE OVER THE UNITS (Vincent, 2026-12-06: « retirer ligne date/tendance au-dessus
                #: des timeframes »): the strategy's line alone — the signal's `context` was drawn again here by the
                #: first view (`asset_page.SCRIPT`, `fill`) once the page had left it out
                "signal": asset_page.signal_line(st.get("strategy"), now_ms),
                "active": asset_page.opened_tab(chosen, hist, position, rows),
                "tf": (idea_card.DATA_PERIOD.get(born["unit"]) if born else None)
                or (columns.load(root).get("scope") or {}).get("tf") or "24h",
                "panes": {"Orders": orders, "Positions": position, "History": hist},
                #: ASKED WITH THE PAGE'S ADDRESS: its History marks the trade opened, and the page draws it
                "kept": closed is not None or trade is not None,
                "counts": {"Orders": sum(1 for r in rows if r["open"]), "Positions": 1 if position else 0,
                           "History": len(history)},
                #: THE ACCOUNT'S WATCHLIST, FOR THE STAR (framing 90, lot 2): read with the view, no request of its own
                "watchlist": _watchlist(root),
                #: ITS TRADES ON THIS MARKET, FIRST OF MARKET DATA (history report S3, HR-REQ-95)
                "mine": self.history_tile(coin),
                #: ALERTS QUIET OR HELD (epic-spotting-notifications, S3, SP-REQ-62): the banner, "" when none — the
                #: account spotting follows only, its counters' files read, nothing asked of Hyperliquid
                "spotting": self._spotting_banner(root, now_ms)}

    def _spotting_banner(self, root, now_ms) -> str:
        from . import limits_view
        who = account_files.named()
        #: EVERY SIGNED-IN ACCOUNT HAS ITS NOTIFICATIONS (story 7.4): the held banner leads there
        return limits_view.for_page(root, who, now_ms, notifications=bool(who))

    # -- the ticket filled from a live event (epic-spotting-notifications, story 7.3; AD-16, AD-17, AD-21) -------------

    def _spot_kept(self, root, coin, record, now_ms) -> tuple:
        """`(candles, funding, daily)`: the market's kept closed 1h candles, its kept funding over the event's life and
        its kept Daily candles — files the spotting run and the passes keep, nothing asked of Hyperliquid."""
        from openinterests.market import daily_cache, kept_series
        from openinterests.market.kept_candles import stored
        from openinterests.spotting import detect as dt
        close = int(record["close_ms"])
        funding = (kept_series.funding_hours(root, coin, close - 2 * dt.DAY, int(now_ms))
                   if record["kind"] == dt.FUNDING_FLIP else {})
        daily = (daily_cache._load(root, coin) or {}).get("rows") or []
        return stored(root, coin, "1h"), funding, daily

    #: THE MOST A PRESS WAITS FOR HYPERLIQUID'S 1H CANDLES OF ITS COIN (AD-16 step 2)
    SPOT_READ_S = 5.0

    #: ONE REFRESH OF A COIN'S 1H SERIES AT A TIME IN THIS PROCESS (security review of 8e09c3bc): two accounts pressing
    #: on one coin never write its file together; the file itself replaced whole (`kept_candles._save`: a temporary file
    #: of this writer's own name in the same folder, then `os.replace`), so the run's writes, under their own temporary
    #: name, never meet a half file. Keyed by `(data folder, coin)`
    _SPOT_GUARD = threading.Lock()
    _SPOT_LOCKS: dict = {}
    #: A COIN WHOSE LAST CLOSE COULD NOT BE READ, NOT READ AGAIN BEFORE THE NEXT MINUTE: `{(data folder, coin): until_ms}`
    _SPOT_COOLING: dict = {}

    def _spot_hours(self, root, coin, now_ms) -> list:
        """THE COIN'S 1H SERIES BROUGHT TO ITS LAST CLOSED HOUR AT THE PRESS (AD-16 step 2, AD-21; review of 9a06df9a):
        the kept file is brought there by spotting's run a few minutes after the close and by the facts pass at :50 —
        between them, the close that undid an event is read here, by the run's own path (`kept_candles.kept`, its tail
        appended to the same file), for this one coin, one refresh at a time (the file read again once its lock is held).
        THE READ A PAGE'S (security review of 8e09c3bc): spent from the pages' share of the machine's minute
        (`orders.budget`, `background`) — the share spent, `Yielded`, nothing read. A read refused, failed or not served
        yet: the coin not read again before the next minute. Raises when its closes cannot be had."""
        from openinterests.market import candles as cd, hl_info
        from openinterests.market.kept_candles import kept, stored
        from openinterests.orders import budget as B
        now_ms = int(now_ms)
        last_closed = now_ms // cd.INTERVAL_MS["1h"] * cd.INTERVAL_MS["1h"] - cd.INTERVAL_MS["1h"]
        key = (str(root), coin)
        with Desk._SPOT_GUARD:
            lock = Desk._SPOT_LOCKS.setdefault(key, threading.Lock())
        with lock:
            rows = stored(root, coin, "1h")
            if rows and int(rows[-1]["t"]) >= last_closed:
                return rows                                 # another press, or the run, brought it meanwhile
            if Desk._SPOT_COOLING.get(key, 0) > now_ms:
                raise cd.Unavailable("read a moment ago, not served")
            trading = getattr(self, "trading", None)
            bud = trading.budget if trading is not None else B.Budget(root, clock=self.clock)
            post = bud.reader(lambda body: hl_info.post_json(body, timeout=self.SPOT_READ_S))
            try:
                with B.background():
                    rows = kept(root, coin, "1h", now_ms=now_ms, renew=False, writer="ticket-fill",
                                read=lambda c, iv, start, end, **_k: cd.read(c, iv, start, end, post=post))
                if not rows or int(rows[-1]["t"]) < last_closed:
                    raise cd.Unavailable("the last close not served yet")
                return rows
            except Exception:
                Desk._SPOT_COOLING[key] = (now_ms // 60_000 + 1) * 60_000
                raise

    def spot_opened(self, coin, now_ms=None) -> None:
        """AD-17: THE ALERT'S LINK OPENED (`?spot=<event_id>`) BY THE ACCOUNT IT REACHED — `opened`, once, whatever the
        page then draws (a position or an order held, the account quiet or held, the market not traded, a newer event
        live: review of 9a06df9a), only for an account whose log holds `sent` for that event. A message of the scan
        (`spotting.ring`) names up to four markets under one id: once each."""
        from openinterests.spotting import store
        asked, who = _SPOT.get(), self._account()
        if not asked or not who:
            return
        seen = self._per_account("spot_opened")
        if seen.get((asked, coin)):
            return
        try:
            root = Path(self.service._momentum)
            now_ms = int(self.clock() * 1000) if now_ms is None else int(now_ms)
            record = store.event(root, asked, now_ms) or store.ring(root, asked, now_ms)
            if record is None or coin not in (record.get("coin"), *(x["coin"] for x in record.get("also") or ())):
                return
            folder = account_files.account_root(root, who)
            fates = store.fates(folder, asked, int(record["close_ms"]))
            seen[(asked, coin)] = True
            if any(x.get("fate") == "sent" for x in fates) and not any(
                    x.get("fate") == "opened" and x.get("coin") == coin for x in fates):
                store.log(folder, {"t_ms": now_ms, "event_id": asked, "fate": "opened", "coin": coin,
                                   "kind": record["kind"]})
        except Exception:                                   # noqa: BLE001 — the page drawn, its line not
            log.exception("web spotting opened %s", coin)

    def _spot_pressed(self, coin, record, side, draft) -> "dict | None":
        """THE PRESS STILL ON THE TICKET (SP-REQ-69; review of 9a06df9a): the account's last press for this event and
        side, while the draft holds the stop and target it wrote — a draft dropped (a visit left, an entry placed) or its
        levels changed, the button is back."""
        done = self._per_account("spot_filled").get(coin) or {}
        if done.get("id") != record["id"] or done.get("side") != side or not draft:
            return None
        try:
            same = (Decimal(str(draft.get("stop"))) == Decimal(done["stop"])
                    and (Decimal(str(draft["target"])) == Decimal(done["target"]) if done.get("target")
                         else not draft.get("target")))
        except Exception:                                   # noqa: BLE001 — not the press's levels
            return None
        return done if same else None

    def _spot_card(self, root, coin, st, now_ms) -> "dict | None":
        """THE EVENT'S CARD ABOVE THE TICKET (SP-REQ-24, SP-REQ-33, SP-REQ-67 to SP-REQ-69): on a preparation of a
        signed-in account whose spotting `state` is active, the coin's live event (`live`), its line and its close time,
        and the button for the ticket's own side — hidden once a press set this side, back on another; the alert the
        page was opened from (`?spot=`), not live, said ended. An event this account's press found ended: ended, its
        button's place kept. None otherwise; unreadable, none — never the ticket lost."""
        from openinterests.app import ui
        from openinterests.orders import manual
        from openinterests.spotting import counters as ct, detect as dt, fill as sf, live, store, texts
        who = self._account()
        if not who or not isinstance(st, dict) or st.get("panel") != "prepare" or st.get("not_traded"):
            return None
        try:
            folder = account_files.account_root(root, who)
            if ct.state(folder, now_ms) != ct.ACTIVE:
                return None
            entry, asked = live.live(root, now_ms).get(coin), _SPOT.get()
            record = store.event(root, entry["id"], int(entry["close_ms"])) if entry else None
            if record is None and asked:
                record = store.event(root, asked, now_ms)
                entry = None
            if record is None or record.get("coin") != coin:
                return None
            level = record.get("levels") or []
            line = texts.mark(record) + ("" if record["kind"] == dt.FUNDING_FLIP or not level
                                         else " " + ui.price_text(Decimal(str(level[0]["price"]))))
            card = {"id": record["id"], "coin": coin, "line": line, "time": f"{texts.close_time(int(record['close_ms']))} UTC"}
            ended = self._per_account("spot_ended").get(coin)
            if ended and ended.get("id") == record["id"]:
                #: A PRESS AFTER THE END (SP-REQ-33, `spot-ended-at-press`): « Ended » with its end, the button's place
                #: kept empty at its height so nothing under the card moves
                return dict(card, time=f"Ended {ended['end']}", ended=True, gap=True)
            if entry is None:
                #: OPENED BY ITS LINK, NOT LIVE (AD-21): ended, no button and nothing in its place (`asset-ended`) —
                #: with its end as the kept closes give it; none known, no card (an exact time or nothing)
                candles, funding, _daily = self._spot_kept(root, coin, record, now_ms)
                end = sf.ended_at(record, candles, funding, now_ms)
                if end is None:
                    return None
                return dict(card, time=f"Ended {sf.end_text(end, now_ms)}", ended=True)
            #: THE SIDE THE BUTTON SAYS IS THE TICKET'S OWN, AS DRAWN (contract `ticket_fill`: « the side is the ticket's
            #: own »; adversarial review of 9034205d, D2): the draft's; on a blank ticket its idea's, else its default —
            #: never the event's move (« never shown; spot agreement only »)
            saved = manual.draft(root, coin)
            side = ((saved or {}).get("direction") or st.get("side") or (st.get("draft") or {}).get("direction"))
            if side not in ("long", "short"):
                return dict(card, side=None)
            done = self._spot_pressed(coin, record, side, saved)
            return dict(card, side=side, set=done is not None,
                        none=("None above" if side == "long" else "None below")
                        if done is not None and not done.get("target") else None)
        except Exception:                                   # noqa: BLE001 — the ticket stays, without its card
            log.exception("web spotting card %s", coin)
            return None

    def spotting_fill(self, coin, body) -> "tuple[int, dict]":
        """THE ONE PRESS (AD-16, contract `ticket_fill`): `{event_id, base}`, the ticket's revision as the page holds it.
        In this order: `changed` (another page changed the ticket), `ended` (judged now on the kept 1h closes and funding
        means, the 1h series read to the last closed hour first), the side (its draft's; on a blank ticket the side it
        drew, `side`, its button's), the stop and the target computed (`spotting.fill`, a Limit's entry judged too) —
        `stop_passed`, `no_stop_level` —, then `Desk.prepare` with `{base, stop, target}` (and `direction` on a blank
        ticket): what it answers, its own refusals included. Never `kind`, `entry`, `size`, `risk`, `lev` nor `origin`;
        never an order. Each refusal writes nothing; anything unread, « Not available », nothing written."""
        import re
        from openinterests.spotting import detect as dt, store
        b = body if isinstance(body, dict) else {}
        event_id, base = b.get("event_id"), b.get("base")
        if (not isinstance(coin, str) or not coin or not isinstance(event_id, str)
                or not re.fullmatch(r"[0-9a-f]{16}", event_id) or isinstance(base, bool) or not isinstance(base, int)):
            return 400, {"say": "Refused."}
        root, now_ms = Path(self.service._momentum), int(self.clock() * 1000)
        record = store.event(root, event_id, now_ms)
        if record is None or record.get("coin") != coin:
            return 400, {"say": "Refused."}
        unread = {"ok": False, "say": "Not available"}
        last_closed = now_ms // dt.H * dt.H - dt.H
        #: 0. THE LAST CLOSE READ BEFORE ANY LOCK IS TAKEN (security review of 8e09c3bc): a level event's kept 1h series
        #: brought to the last closed hour — the file waits for spotting's run after a close — from the pages' share;
        #: unread, nothing filled (review of 9a06df9a: never a fill on a blind judgement)
        if now_ms < int(record["close_ms"]) + dt.LIFE_MS and record["kind"] != dt.FUNDING_FLIP:
            candles = self._spot_kept(root, coin, record, now_ms)[0]
            if not candles or int(candles[-1]["t"]) < last_closed:
                try:
                    self._spot_hours(root, coin, now_ms)
                except Exception as exc:                    # noqa: BLE001 — the closes unread: nothing filled
                    log.warning("web spotting fill %s: the 1h closes unread: %s", coin, exc)
                    return 200, unread
        with self.lock():
            return self._spot_press(coin, b, record, root, now_ms)

    def _spot_press(self, coin, b, record, root, now_ms) -> "tuple[int, dict]":
        """`spotting_fill` under the desk's lock: the ticket's revision checked again there, then the event judged on
        the files as they are, the levels computed and the ticket saved."""
        from openinterests.orders import manual
        from openinterests.spotting import detect as dt, fill as sf, send as sd, store
        from openinterests.app import ui
        event_id, base = b["event_id"], b["base"]
        unread = {"ok": False, "say": "Not available"}
        #: 1. ANOTHER PAGE CHANGED THE TICKET (judged under the lock, the read made before it)
        if str(base) != str(manual.revision(root, coin)):
            return 200, {"refused": sf.CHANGED}
        #: 2. THE EVENT ENDED, JUDGED NOW ON EVERY CLOSE SINCE IT (AD-16 step 2, AD-21): the 1h series as the read before
        #: the lock left it, and the funding's 24-hour mean judged at the last close; either short, nothing filled
        candles, funding, daily = self._spot_kept(root, coin, record, now_ms)
        last_closed = now_ms // dt.H * dt.H - dt.H
        if now_ms < int(record["close_ms"]) + dt.LIFE_MS:
            if record["kind"] == dt.FUNDING_FLIP:
                if dt.funding_mean(funding, last_closed + dt.H)[0] is None:
                    return 200, unread
            elif not candles or int(candles[-1]["t"]) < last_closed:
                return 200, unread
        end = sf.ended_at(record, candles, funding, now_ms)
        if end is not None:
            said = sf.end_text(end, now_ms)
            self._per_account("spot_ended")[coin] = {"id": event_id, "end": said}
            return 200, {"refused": sf.ENDED, "end": f"Ended {said}"}
        #: 3. THE SIDE, THE TICKET'S OWN (contract `ticket_fill`): the draft's; on a blank ticket the side it drew and its
        #: button said (`side`) — never the event's move, never a default (review of 9a06df9a: a « Set Short » press
        #: wrote a Long; adversarial review of 9034205d, D2)
        d = manual.draft(root, coin)
        asked_side = b.get("side") if b.get("side") in ("long", "short") else None
        if d is None:
            side = asked_side
            if side is None:
                return 400, {"say": "Refused."}
        else:
            side = d.get("direction")
            if side not in ("long", "short") or asked_side not in (None, side):
                return 200, {"refused": sf.CHANGED}
        #: 4. THE PRICE THE TICKET READS (`_preparation`'s, never a read of its own) AND THE MARKET'S SIZE DECIMALS
        with self.service.display_reads():
            got = self.service._prix_testnet(coin)
        try:
            szd = {a["name"]: int(a["szDecimals"]) for a in self._universe_of(coin)}[coin]
        except Exception:                                   # noqa: BLE001 — unread: nothing set, said
            szd = None
        #: THE KEY LEVELS IN FORCE NOW, as spotting judges them (`detect.levels_at`): none without yesterday's Daily
        levels = dt.levels_at(daily, now_ms)
        if got is None or szd is None or levels is None:
            return 200, {"ok": False, "say": "Not available"}
        mid = Decimal(str(got[0]))
        #: A LIMIT'S OWN PRICE: its stop under (a Long) or over (a Short) the entry too, as the ticket's rule wants it
        entry = None
        if d is not None and d.get("kind") == "limit" and d.get("entry"):
            try:
                entry = Decimal(str(d["entry"]))
            except Exception:                               # noqa: BLE001 — an entry unread: nothing filled
                return 200, unread
        res = sf.fill(record, side, mid, levels, szd, candles, entry=entry)
        #: 5. THE STOP PASSED, OR NO LEVEL TO STOP A FUNDING FLIP: one neutral line, nothing written
        if res.get("refused") == sf.STOP_PASSED:
            return 200, {"refused": sf.STOP_PASSED, "say": f"Price passed the stop {ui.price_text(res['stop'])}"}
        if res.get("refused") == sf.NO_STOP_LEVEL:
            return 200, {"refused": sf.NO_STOP_LEVEL,
                         "say": f"No previous high or low {'under' if side == 'long' else 'over'} {ui.price_text(mid)}"}
        if res.get("unread"):
            return 200, {"ok": False, "say": "Not available"}
        changes = {"base": base, "stop": format(res["stop"], "f"),
                   "target": "" if res["target"] is None else format(res["target"], "f"), "page": True}
        if d is None:
            changes["direction"] = side
        #: THE PRESS NOTED BEFORE THE TICKET IS DRAWN (SP-REQ-69): its answer's card already without its button; a save
        #: refused gives the former note back
        filled = self._per_account("spot_filled")
        was = filled.get(coin)
        filled[coin] = {"id": event_id, "side": side, "stop": changes["stop"], "target": changes["target"]}
        out = {}
        try:
            out = self.prepare(coin, changes)
        finally:
            if not out.get("ok"):
                filled.pop(coin, None)
                if was is not None:
                    filled[coin] = was
        if out.get("ok"):
            #: AD-8: `filled` IN THE ACCOUNT'S LOG AT THE PRESS, its line as contract `account_log_line` names it
            #: (`direction`, filled only). The alert still leaves after it: the send counts only its own fates
            #: (`send.decided`; adversarial review of 9034205d, D1). A line not written never turns the ticket saved into
            #: a refusal (review of 9a06df9a)
            try:
                who = self._account()
                if who:
                    store.log(account_files.account_root(root, who),
                              {"t_ms": now_ms, "event_id": event_id, "fate": sd.FILLED, "coin": coin,
                               "kind": record["kind"], "direction": side})
            except Exception:                               # noqa: BLE001 — the ticket saved, its line not
                log.exception("web spotting fill %s: the filled line not written", coin)
        return 200, out

    def set_history_name(self, body) -> tuple:
        """A PROFILE NAMED FROM ITS FILTERED TRADE JOURNAL (history report S3, HR-REQ-59 to HR-REQ-62): `{key: its
        definition, name}` written to the account's own names file (`insights.rename`), an empty name clearing it; a key
        not listed, a name over 40 characters or with a control character refused (400), nothing written."""
        from openinterests.account import insights
        from openinterests.execution import network
        b = body if isinstance(body, dict) else {}
        if not account_files.named():
            return 401, {"ok": False, "say": "Not signed in."}
        try:
            return 200, {"ok": True, **insights.rename(Path(self.service._momentum), network.current(), b.get("key"),
                                                       b.get("name"))}
        except ValueError as exc:
            return 400, {"ok": False, "say": str(exc)}
        except OSError:
            return _not_saved()

    def history_dot(self, body=None) -> tuple:
        """THE GREEN DOT ON « PORTFOLIO » AND BESIDE « LAST MONTH » (history report S5, HR-REQ-100 to HR-REQ-104,
        HR-REQ-112): `{portfolio, month}` decided from the account's history record at this read (`usage.dot`), each
        dot raised and cleared counted in its usage. GET (`body` None) reads; POST `{seen: "portfolio" | "month"}`
        clears that dot — anything else refused (400), nothing written; no account named, 401; not written, 503."""
        from openinterests.account import insights
        from openinterests.app import usage
        from openinterests.execution import network
        if not account_files.named():
            return 401, {"ok": False, "say": "Not signed in."}
        seen = None
        if body is not None:
            seen = body.get("seen") if isinstance(body, dict) else None
            if not isinstance(seen, str) or seen not in usage.SEEN:
                return 400, {"ok": False, "say": "unknown event"}
        root = Path(self.service._momentum)
        try:
            return 200, {"ok": True, **usage.dot(root, insights.record(root, network.current()),
                                                 now_ms=int(self.clock() * 1000), seen=seen)}
        except OSError:
            return _not_saved()
        except Exception:                               # noqa: BLE001 — a record that does not read: no dot, said
            log.exception("history dot not read")
            return 200, {"ok": True, "portfolio": False, "month": False}

    def history_tile(self, coin) -> str:
        """« YOUR <COIN> TRADES » FOR THE ASSET'S VIEW (history report S3, HR-REQ-95): the account's history record's
        trades on this market (`your_trades.asset_tile`), none for nobody, none unread. The view only: the page itself
        is the common one, kept and served to every session (`_common_asset_page`), never an account's figure in it."""
        if not account_files.named():
            return ""
        try:
            from openinterests.account import insights
            from openinterests.app import your_trades
            from openinterests.execution import network
            return your_trades.asset_tile(insights.record(Path(self.service._momentum), network.current()), coin)
        except Exception:                               # noqa: BLE001 — the view served without it
            log.exception("history tile not drawn for %s", coin)
            return ""

    def count_usage(self, body) -> tuple:
        """ONE USE COUNTED (framing 93-markets-levels, lot 5): a theme opened or a Levels row opened, in the account's
        own `usage.json` (`usage.count`); an event not named refused (400), nothing written."""
        from openinterests.app import usage
        b = body if isinstance(body, dict) else {}
        try:
            return 200, {"ok": True, "day": usage.count(Path(self.service._momentum), b.get("what"), b.get("v"),
                                                         b.get("where"), at_ms=int(self.clock() * 1000))}
        except ValueError as exc:
            return 400, {"ok": False, "say": str(exc)}
        except OSError:
            return _not_saved()

    def set_watchlist(self, body) -> tuple:
        """THE STAR OF AN ASSET'S PAGE (framing 90, lot 2): the asset added to the account's watchlist or taken out,
        written to its own `profile.json` and nowhere else; refused when built on an older version (409, the list kept
        returned), or for a market the desk does not list (400)."""
        from openinterests.app import columns, watchlist
        root = Path(self.service._momentum)
        if set(body or {}) == {"tf"}:
            #: THE WATCHLIST'S OWN PERIOD (framing 90, lot 4: the Home's menu), kept with the list, the list untouched
            try:
                return 200, {"ok": True, **watchlist.set_tf(root, body["tf"])}
            except ValueError as exc:
                return 400, {"ok": False, "say": str(exc)}
            except OSError:
                return _not_saved()
        now_ms = int(self.clock() * 1000)
        if (body or {}).get("seen") is True and len(body) == 1:
            #: THE AGENT'S CHANGES SEEN (story 8.2, AW-REQ-43): the digest's opening, the list untouched
            try:
                return 200, {"ok": True, **watchlist.seen(root, at_ms=now_ms)}
            except OSError:
                return _not_saved()
        undo, coin, on = (body or {}).get("undo"), (body or {}).get("coin"), (body or {}).get("on")
        if not isinstance(undo, str) and (not isinstance(coin, str) or not isinstance(on, bool)
                                          or (on and not self.listed(coin))):
            return 400, {"ok": False, "say": "Unknown market"}
        root = Path(self.service._momentum)
        try:
            #: ONE CHANGE UNDONE (AW-REQ-44 to AW-REQ-46), refused on an older version as the star
            doc = (watchlist.undo(root, undo, base=body.get("v"), at_ms=now_ms, listed=self.listed)
                   if isinstance(undo, str)
                   else watchlist.star(root, coin, on, base=body.get("v"), at_ms=now_ms))
        except columns.Stale:
            return 409, {"ok": False, "say": "Not saved", "stale": True, **watchlist.load(root)}
        except (ValueError, TypeError) as exc:
            return 400, {"ok": False, "say": str(exc)}
        except OSError:
            return _not_saved()
        return 200, {"ok": True, **doc}

    def _signal_of(self, coin, now_ms: int, candles=None) -> tuple:
        """THE MARKET'S TRADE SIGNAL AS ITS PAGE SHOWS IT (`signal_card.read`: the engine's view, its registry; its closed
        4h candles the page's own) and its context line (`signal_card.context`, the Market Outlook's): `(signal, html)`,
        `(None, "")` without one. A display: unread is none, never a signal guessed."""
        from openinterests.app import signal_card
        from openinterests.market import chart
        root = Path(self.service._momentum)
        try:
            k = chart.load_candles(root, coin) if candles is None else candles
            sig = signal_card.read(root, coin, now_ms=now_ms, four_hours=k)
            return (sig, signal_card.context(root, coin, sig["close_ms"])) if sig else (None, "")
        except Exception:                                  # noqa: BLE001 — a display: unread is none
            return None, ""

    def _order_mark(self, coin, live):
        """THE ORDER NETWORK'S PRICE OF `coin` for its ideas' cards (Ideas mandate §5.4): the mark the ticket prices a
        market order at (`_prix_testnet`, the circuit's network, the display's few-seconds read); None for a market the
        network does not trade, or unread — never Mainnet's in its place."""
        if live is not None and coin not in live:
            return None
        try:
            got = self.service._prix_testnet(coin)
        except Exception:                                  # noqa: BLE001 — a display: unread is « — », never a guess
            return None
        if got is None:
            return None
        #: NEVER FROM A READ OLDER THAN A DISPLAY SERVES (adversarial review of 1ad3d105: nobody's page is drawn on the
        #: read kept at any age, `display_kept`; a card's « RR · gross » would be computed on a price hours old, undated)
        from openinterests.execution.l4 import service as l4
        from openinterests.simulation.model import parse_utc
        return None if parse_utc(self.service._now()) * 1000 - got[1] > l4.DISPLAY_STALE_MS else got[0]

    def _born_of(self, coin, idea) -> "dict | None":
        """THE LIVE IDEA OF `coin` THE PAGE'S ADDRESS NAMES (`idea_card.named`), read as the page reads its ideas
        (`asset_page.trade_ideas`, the network's listing the desk keeps); unread, none — the page as before."""
        from openinterests.app import asset_page
        from openinterests.app import idea_card
        live = self._traded_here()
        got = asset_page.trade_ideas(Path(self.service._momentum), int(self.clock() * 1000),
                                     listing=lambda _r, _n: live)
        return idea_card.named(got[0], coin, idea)

    def _ideas_now(self, coin, idea, st, now_ms, *, listing: bool = False) -> tuple:
        """The asset's ideas as its page draws them (`asset_page.ideas_html`), read now, and its list from Ideas when
        `listing` (`idea_list.section`): `(html, the idea open, the list or None)`."""
        from openinterests.app import asset_page
        from openinterests.app import columns, idea_list
        root = Path(self.service._momentum)
        cap, bases, extra, (table, _per) = self._left_table(root, now_ms)
        centre = columns.facts(cap, bases, extra) if columns.is_stale(cap, now_ms) else table
        live = self._traded_here()
        ideas = asset_page.trade_ideas(root, now_ms, listing=lambda _r, _n: live)
        signal, _context = self._signal_of(coin, now_ms)
        html, opened = asset_page.ideas_html(coin, ideas, centre.get(coin), idea=idea,
                                             prepare=st.get("panel") == "prepare", mark=self._order_mark(coin, live),
                                             followed=idea_list.followed(root), **self._idea_fate(root, coin, idea, ideas),
                                             signal=signal, fresh=not columns.is_stale(cap, now_ms))
        if not listing:
            return html, opened, None
        try:
            states = {} if account_files.signs(root) else dict(
                json.loads((mine(root) / MARKET_STATES).read_text()).get("words") or {})
        except (OSError, ValueError):
            states = {}
        return html, opened, idea_list.section(ideas[0], table, strategies=ideas[1], states=states, untraded=ideas[2],
                                               opened=(opened or {}).get("id"), follows=idea_list.followed(root),
                                               now_ms=now_ms)

    def _wait_circuit(self, f):
        """What a wait's proposal is written with — its record, the trader's account, the contract's size decimals —
        or why it cannot be now, in the notifier's words and order."""
        from openinterests.ideas import recommendations as recs
        from openinterests.execution import trader
        s = self.service
        try:
            w = json.loads(recs.path_of(Path(s._momentum), f["plan_id"]).read_text())
        except (OSError, ValueError):
            return "this wait could not be read"
        #: THE ENTRY CHOSEN AT THE TRADE (Builder cadrage 42): its limit is what Approve proposes
        w = recs.chosen(w, recs.events_of(Path(s._momentum), w["id"]))
        if w.get("status") != (recs.WAITING if w.get("waiting") else "open"):
            return "this wait has ended" if w.get("waiting") else "this recommendation has ended"
        state = trader.read_state(s._momentum, int(self.clock() * 1000))
        if not state:
            return f"{_pre()}orders are off"
        if not state.get("open"):
            return f"{_pre()}orders are not authorized"
        try:
            sizes = {a["name"]: int(a["szDecimals"]) for a in self._universe_of(f["instrument"])}
        except Exception:                                   # noqa: BLE001
            return f"{_where()} could not be read"
        if f["instrument"] not in sizes:
            return f"{f['instrument']} is not listed on {_where()}"
        return {"w": w, "account": state["account"], "szd": sizes[f["instrument"]]}

    def _wait_refusal(self, f) -> "str | None":
        got = self._wait_circuit(f)
        if isinstance(got, str):
            return got[:1].upper() + got[1:]
        return self.service._testnet_busy({"coin": f["instrument"]})

    def _wait_proposal(self, f):
        """A WAIT PROPOSED AT ITS FIRST APPROVE (M3, lot P4), under the service's lock: its latest proposal while it
        states the wait's figures, else a new one; ITS ONE TELEGRAM MESSAGE IS ITS CARD — sent silently, recorded
        and armed as the responder opens a card (`Repondeur._ouvrir`); the card recorded is what a press is judged
        on (`approval_click.juger_appui`), so a press on Telegram decides it as one here. A card that did not leave
        is sent at the next Approve. `(proposal, "")` or `(None, why)`."""
        from openinterests.notify import recommendations as rt
        from openinterests.execution.l4 import registry
        from openinterests.execution.l4.cards import cartes_ouvertes
        from openinterests.execution.l4.emission import _identifiant
        s, r = self.service, self.service.repondeur
        line = self._proposal(f)
        if not self._wait_live(f, line):
            got = self._wait_circuit(f)
            if isinstance(got, str):
                return None, got[:1].upper() + got[1:] + "."
            try:
                line = rt.propose_wait(s._momentum, s._approval_dir, got["w"], account=got["account"],
                                       sz_decimals=got["szd"], now_ms=int(self.clock() * 1000),   # a wait, or A
                                       #: its page named, so its order's messages link it as A's do (2026-10-29)
                                       url=getattr(s, "_dashboard_url", None))
            except Exception as exc:                        # noqa: BLE001 — refused: nothing proposed, said
                return None, str(exc)
            self._fold_replaced(line)
        if line["intention_id"] not in cartes_ouvertes(registry.read(s._cartes.path)):
            #: A MANUAL TRADE'S CARD IS NEVER WRITTEN NOR SENT (arbitrage A): recorded under its own number alone
            text = "" if rt.is_manual(line) else r._ecran_initial(line)
            rendu = r._transport.send_message(r._jeton, r._chat, text, reply_markup=None, html=True)
            mid = _identifiant(rendu)
            s._cartes.enregistrer(line["intention_id"], line["nonce"], mid, instant=s._now())
            r._emetteur.armer({**line, "message_id": mid})
        return line, ""

    def _prepared_view(self, f, proposition) -> "dict | None":
        """A PREPARED ENTRY'S STATE ON ITS PAGE (M3, lot P4; Vincent's simplification of 2026-10-19 and the independent
        review of 2026-10-20), read by `prepared.state` — the reading Positions › Orders shows too. ONE PLACE PER FACT:
        the header says the state and its one end — Prepared, Order resting (« cancelling » once asked), Cancelled or
        Not sent with the reason and what is really held; Entry the price, Size the quantity; Stop and Target the
        levels planned « at the fill », never shown as protections. One Cancel when it can be. Sending, a part filled
        (a position, `prepared.held`) or a fill declared: their own views."""
        from html import escape
        from openinterests.orders import prepared, quotes
        from openinterests.app import trade_view
        s = prepared.state(self.service._momentum, self.service._approval_dir, f, proposition)
        if s is None or s["state"] in (prepared.SENDING, prepared.PARTLY):
            return None
        n = (f.get("approval") or {}).get("number")
        number = f" · #{n}" if n else ""
        now = int(self.clock() * 1000)
        until = [f"<span>until {trade_view.until_text(s['until_ms'], now)}</span>"] if s["until_ms"] else []
        rule = trade_view.target_words(f)
        at_fill = {"stop": f"{trade_view.price_text(Decimal(str(f['initial_stop'])))} · at the fill",
                   "target": rule or f"{trade_view.price_text(Decimal(str(f['target']['price'])))} · at the fill",
                   "order": "", "after": "",
                   #: THE TRIGGER WHILE IT IS AWAITED (review of cf158885): « » once triggered, a resting order's own
                   "trigger": trade_view.wait_trigger(f)}
        if s["state"] == prepared.CANCELLED:
            #: THE RESULT REALLY ESTABLISHED: nothing was sent, or the order read ended without a fill
            word = "Cancelled" if s.get("revoked") or s["placed"] else "Not sent"
            why = s["why"] or ""
            why = why[len("cancelled "):] if why.startswith("cancelled ") else why
            tail = "nothing filled" if s["placed"] else f"nothing was on {_where()}"
            #: SAID IN THE PAST (independent review, 2026-10-20): the price and the way it had, no moment to come, no
            #: level « at the fill » — nothing will fill
            short = f.get("direction") == "short"
            limit = (f.get("limit_order") or (f.get("wait") or {}).get("order") or {}).get("price")
            past = {"entry": (f"{trade_view.price_text(Decimal(str(limit)))} · limit" if limit else
                              f"{'≥' if short else '≤'} {trade_view.price_text(s['px'])}"),
                    "stop": trade_view.price_text(Decimal(str(f["initial_stop"]))),
                    "target": (rule.replace(" from the fill", "") if rule
                               else trade_view.price_text(Decimal(str(f["target"]["price"])))), "order": "", "after": "",
                    "trigger": ""}
            w = f.get("wait")
            #: ITS CONDITION, SAID AT ONCE IN WHY (independent review of 29cfa67c): Entry no longer carries it
            cond = trade_view.trigger_words(w, trade_view.price_text) if w else None
            return {"panel": "prepared", "head": trade_view._sep(f'<b class="no">{word}{number}</b>',
                                                                  *(f"<span>{escape(x)}</span>" for x in (why, tail) if x)),
                    "card": past, "cancel": None, "condition": cond}
        conf = quotes.last(self.service._approval_dir, proposition["intention_id"], quotes.CONFIRMED) or {}
        if s["state"] == prepared.PREPARED:
            #: B'S LEVERAGE IS THE MARGIN RULE'S ON THE ORDER SENT AT ITS TRIGGER: not determined yet, not shown
            lev = None if _sent_at_once(proposition) else conf.get("leverage")
            #: WHAT IS AWAITED, IN THE HEADER (the four journeys' review, 2026-10-29): a wait its trigger, a limit from
            #: Confirm its placing — never one word, « Prepared », for both
            after = proposition.get("send_after") or {}
            unit = {"1h": "1H", "4h": "4H", "1d": "Daily"}.get(after.get("timeframe"), after.get("timeframe"))
            word = f"Waiting for its {unit} trigger" if after else "Limit being placed"
            return {"panel": "prepared", "head": trade_view._sep(f'<b class="ok">{word}{number}</b>', *until),
                    "card": dict(at_fill, **self._ends(f)), "cancel": "Cancel", "lev": lev}
        busy = ["<span>cancelling</span>"] if s["cancelling"] else []
        return {"panel": "prepared", "head": trade_view._sep(f'<b class="ok">Order resting{number}</b>', *(busy or until)),
                #: ITS LIMIT ON THE BOOK, drawn so (the four journeys' review, 2026-10-29)
                "on_book": s["state"] == prepared.RESTING and not s["cancelling"],
                "card": dict(at_fill, **self._ends(f), entry=trade_view.limit_text(f["limit_order"], s["px"])
                             if (f.get("limit_order") or {}).get("chosen") else f"{trade_view.price_text(s['px'])} · limit"),
                "cancel": None if s["cancelling"] else "Cancel", "lev": conf.get("leverage")}

    def _fold_replaced(self, line) -> None:
        """EVERY CARD THIS PROPOSAL REPLACED, FOLDED AND DISARMED (independent review, 2026-10-20): its text the number
        that replaced it, its buttons gone — the proposer invalidated it already, so a press on it is refused anyway; a
        card that cannot be edited now stays refused, never actionable."""
        from openinterests.execution.l4 import registry
        from openinterests.execution.l4.cards import cartes_ouvertes
        from openinterests.simulation.model import signal_number
        from openinterests.execution import testnet
        from openinterests.orders import sizing
        s, r = self.service, self.service.repondeur
        lines = registry.read(Path(r._intentions)).get("lines") or ()
        cards = cartes_ouvertes(registry.read(s._cartes.path))
        props = {l["intention_id"]: l for l in lines if l.get("event") == "proposée"}
        for l in lines:
            old = l.get("intention_id")
            if l.get("event") != "invalidée" or l.get("remplacee_par") != line["intention_id"] or old not in cards:
                continue
            try:
                r._transport.edit_message_text(r._jeton, r._chat, cards[old], testnet.replaced_card(
                    props[old], signal_number(old), signal_number(line["intention_id"])), html=True)
                r._transport.edit_message_reply_markup(r._jeton, r._chat, cards[old], reply_markup=None)
            except Exception:                               # noqa: BLE001 — refused at a press regardless
                log.exception("card %s not folded", old)

    def _card_cancelled(self, proposition) -> None:
        """Its card folded to « cancelled » (M3, lot P4) — before its trigger nothing was placed; a card that cannot be
        edited now keeps its state, the page says it."""
        from openinterests.execution.l4 import registry
        from openinterests.execution.l4.cards import cartes_ouvertes
        from openinterests.simulation.model import signal_number
        from openinterests.execution import testnet
        from openinterests.orders import sizing
        s, r = self.service, self.service.repondeur
        mid = cartes_ouvertes(registry.read(s._cartes.path)).get(proposition["intention_id"]) \
            or proposition.get("message_id")
        if mid is None:
            return
        try:
            r._transport.edit_message_text(r._jeton, r._chat, mid, testnet.cancelled_card(
                proposition, signal_number(proposition["intention_id"])), html=True)
        except Exception:                                   # noqa: BLE001 — the decision is written; the page says it
            log.exception("card of %s not folded to cancelled", proposition["intention_id"])

    def _entry_facts(self, f):
        """What this trade's price is judged on: its plan with the Profile, the contract's size decimals, the price
        it has now — the one set on its page, else its rule's (C's and A's limit, B's cap); or why not."""
        from openinterests.ideas import recommendations as recs
        from openinterests.account import profile
        got = self._wait_circuit(f)
        if isinstance(got, str):
            return got[:1].upper() + got[1:] + "."
        w = got["w"]
        plan = profile.attach(self.service._momentum, recs.as_plan(w))
        now = recs.entry_price(self.service._momentum, w["id"])
        rule = (w.get("order") or {}).get("price") or plan["entry_window"]["max_price"]
        return {"plan": plan, "szd": got["szd"], "now": Decimal(str(now if now is not None else rule)),
                "cap": Decimal(str(plan["entry_window"]["max_price"])), "w": w}

    def _entry_sheet(self, f, price) -> dict:
        """THE ENTRY SHEET'S FIGURES (M3, lot P4; restitution 35 `entry-sheet`, the gestures' grammar): Entry old →
        new, the risk and the size it gives, its RR — C's and A's; B's Target is its rule —; the bounds checked, their
        reason said only on a refusal: beyond the stop, within the plan's cap, the strategy's minimum RR."""
        from openinterests.orders import entry_rr
        from openinterests.execution import testnet as tn
        from openinterests.app import trade_view
        from openinterests.app import ui
        from openinterests.orders import sizing
        from openinterests.app.market_page import money
        x = self._entry_facts(f)
        if isinstance(x, str):
            return {"rows": [], "refused": x}
        plan, short, stop = x["plan"], f.get("direction") == "short", Decimal(str(f["initial_stop"]))
        px = lambda v: trade_view.price_text(Decimal(str(v)))                     # noqa: E731
        why = None
        if (price >= stop) if short else (price <= stop):
            why = f"at or {'above' if short else 'under'} the stop {px(stop)}"
        elif (price < x["cap"]) if short else (price > x["cap"]):
            why = f"{'under' if short else 'above'} the plan's {'floor' if short else 'max'} {px(x['cap'])}"
        rule = trade_view.target_words(f)
        if why is None and not rule:
            why = entry_rr.rr_refusal(plan, price)
        qty, no = sizing.size_at(plan, price, x["szd"]) if why is None else (None, None)
        why = why or (None if qty is not None else no)
        rows = [["Entry", f"{px(x['now'])} → {px(price)}", ""]]
        if qty is not None:
            q = Decimal(str(qty))
            #: THE CARD'S OWN WORDS: the risk as an amount, unsigned, as its Risk row says it
            rows += [["Risk", f"${(q * abs(price - stop)).quantize(Decimal('0.01')):,}", ""],
                     ["Max size" if rule else "Size", f"{q.normalize():f} {ui_short(f['instrument'])}", ""]]
            if not rule:
                rows.append(["RR", str(ui.rr_now(plan, price) or "—"), ""])
        rows = [[r[0], unbroken(r[1]), r[2]] for r in rows]
        return {"rows": rows, "value": str(price), "refused": why[:1].upper() + why[1:] if why else None}

    def _entry_card(self, f) -> dict:
        """A prepared entry's card at the price it has now — set on its page, else its rule's (M3, lot P4)."""
        from openinterests.execution import testnet as tn
        from openinterests.app import trade_view
        from openinterests.app import ui
        from openinterests.orders import sizing
        x = self._entry_facts(f)
        if isinstance(x, str):
            return {}
        qty, _no = sizing.size_at(x["plan"], x["now"], x["szd"])
        if qty is None:
            return {}
        q, stop, rule = Decimal(str(qty)), Decimal(str(f["initial_stop"])), trade_view.target_words(f)
        fig = {"limit_px": x["now"], "qty": q, "stop": stop}
        card = trade_view.quote_figures(dict(f, **({"wait": f["wait"]} if f.get("wait") else {})), fig)
        if f.get("wait") and f["wait"].get("order"):
            card["entry"] = trade_view.wait_entry(dict(f, wait=dict(f["wait"], order=dict(f["wait"]["order"],
                                                                                         price=str(x["now"])))), x["now"])
        if not rule:
            card["rr"] = str(ui.rr_now(x["plan"], x["now"]) or "—")
        card["after"] = ""                                  # the book after it is read at Approve, with its figures
        return card

    # -- the entry chosen at the trade (Builder cadrage 42, § 1 and § 2) --------------------------------------------

    def _option_figures(self, raw: dict, o: dict, szd: int, max_lev: int) -> dict:
        """ONE LIMIT AT THE TRADE, ITS ORDER'S FIGURES: its price on the contract's grid and its Target as the engine
        priced them (`entry_options`; a Target in R measured from that price, a level's unchanged), its RR, size, value
        and leverage — or why it cannot live by its own ends now (§ 2, admissibility): under the stop, at or beyond the
        price now (that is Market), the Target passed or not beyond it, the strategy's minimum RR, the size or the
        leverage refused."""
        from openinterests.ideas import recommendations as recs
        from openinterests.execution.l4.intention import BUY, SELL, representable_price
        from openinterests.orders import entry_rr
        from openinterests.execution import margin as mg, testnet as tn
        from openinterests.app import trade_view
        from openinterests.app import ui
        from openinterests.account import profile
        from openinterests.orders import sizing
        short, stop = raw["direction"] == "short", Decimal(str(raw["stop"]))
        px = representable_price(float(Decimal(str(o["price"]))), side=SELL if short else BUY, sz_decimals=szd,
                                 ecart=Decimal(0))
        if px is None or o.get("why"):
            return {"why": o.get("why") or "not representable on this contract"}
        px = Decimal(str(px))
        t = Decimal(str(o.get("target") or raw["target"]["price"]))
        target = dict(raw["target"], price=str(t))
        out = {"price": str(px), "text": trade_view.price_text(px), "target": str(t)}
        now = self.service._prix_testnet(raw["instrument"])
        now = None if now is None else Decimal(str(now[0]))
        if (px >= stop) if short else (px <= stop):
            return dict(out, why=f"{'above' if short else 'under'} the stop")
        if now is None:
            return dict(out, why=f"{_where()} price not read")
        if (px <= now) if short else (px >= now):
            return dict(out, why=f"{'under' if short else 'above'} the price")
        if (t >= now) if short else (t <= now):
            return dict(out, why="Target already passed")
        if (t >= px) if short else (t <= px):
            return dict(out, why=f"{'under' if short else 'above'} the Target")
        plan = profile.attach(self.service._momentum, recs.as_plan(dict(raw, target=target)))
        out["rr"] = str(ui.rr_now(plan, px) or "—")
        why = entry_rr.rr_refusal(plan, px)
        if why:
            return dict(out, why=why)
        qty, no = sizing.size_at(plan, px, szd)
        if qty is None:
            return dict(out, why=no)
        lev = mg.leverage(px, stop, max_lev, short=short)
        if lev is None:
            return dict(out, why="no leverage keeps the liquidation beyond the stop")
        q = Decimal(str(qty))
        return dict(out, qty=str(q), lev=lev, risk=str((q * abs(px - stop)).quantize(Decimal("0.01"))),
                    value=str((q * px).quantize(Decimal(1))))

    def _entry_view(self, f) -> "dict | None":
        """THE ENTRY CHOSEN AT THE TRADE ON ITS PAGE: Market, or a limit among those the engine priced, each with its
        price and RR now — greyed with its reason when it cannot live — and the one chosen; None for a page without
        them (a wait, a strategy's own limit, a Momentum plan)."""
        from openinterests.ideas import recommendations as recs
        from openinterests.app import trade_view
        if f.get("entry_options") is None:
            return None
        got = self._wait_circuit(f)
        if isinstance(got, str):
            return {"chosen": f["entry_choice"], "short": f.get("direction") == "short", "options": [],
                    "why": got[:1].upper() + got[1:]}
        raw = json.loads(recs.path_of(Path(self.service._momentum), f["plan_id"]).read_text())
        max_lev = self._max_leverage(f["instrument"])
        out = []
        for o in f["entry_options"]["options"]:
            x = self._option_figures(raw, o, got["szd"], max_lev)
            out.append({"name": o["name"], "text": x.get("text") or trade_view.price_text(Decimal(str(o["price"]))),
                        "rr": x.get("rr"), "why": x.get("why"),
                        #: AN EMA'S CURVE, drawn on the chart once it is chosen (maquette j6)
                        **({"curve": o["curve"]} if o.get("curve") else {})})
        return {"chosen": f["entry_choice"], "short": f.get("direction") == "short", "options": out}

    def _ends(self, f) -> dict:
        """A LIMIT CHOSEN AT THE TRADE, WHAT ENDS IT NOT FILLED (`recommendations_telegram.cancelled_if`): `{"ends"}`, or
        {} for any other entry."""
        from openinterests.ideas import recommendations as recs
        from openinterests.notify import recommendations as rt
        if not (f.get("limit_order") or {}).get("chosen"):
            return {}
        try:
            return {"ends": rt.cancelled_if(json.loads(recs.path_of(Path(self.service._momentum), f["plan_id"]).read_text()))}
        except (OSError, ValueError, KeyError):
            return {}

    def _universe_of(self, coin) -> list:
        """THE MARKETS OF `coin`'S DEX ON THE ORDER'S NETWORK (lot H3; scene S-A rehearsal, 2026-11-19: a builder's market
        read in Hyperliquid's own listing had no size decimals and no maximum leverage, « no leverage keeps the
        liquidation beyond the stop »): a beta account's as its trading keeps them (`Trading.universe`, an hour), else
        that dex's `meta`. A read that fails raises."""
        if self._signed():
            return self.trading.universe(coin)
        dex = coin.partition(":")[0] if isinstance(coin, str) and ":" in coin else ""
        return self.service._testnet_info({"type": "metaAndAssetCtxs", **({"dex": dex} if dex else {})})[0]["universe"]

    def _max_leverage(self, coin) -> int:
        try:
            meta = self._universe_of(coin)
        except Exception:                                   # noqa: BLE001 — unread: no leverage, no limit
            return 0
        return next((int(a.get("maxLeverage") or 0) for a in meta if a["name"] == coin), 0)

    def choose(self, plan_id, value) -> dict:
        """THE ENTRY CHOSEN (Builder cadrage 42, § 1): « Market », or a limit the engine priced — judged now by its own
        ends, written beside the recommendation at the contract's step with the Target it was judged with; before
        Approve only. Approve then proposes the order it gives."""
        from openinterests.ideas import recommendations as recs
        f = self._plan(plan_id)
        if f is None or f.get("entry_options") is None:
            return {"ok": False, "say": "This trade's entry is its strategy's.", "state": self.state(plan_id)}
        proposition = self._proposal(f)
        #: ONCE APPROVED (or decided), THE ENTRY IS THE ONE CONFIRMED: never changed under a pending Confirm
        if f["execution"]["state"] == "declared" or (proposition is not None and (
                self._decided(proposition["intention_id"]) is not None
                or (proposition["nonce"], self.service._approbateur) in self.service.repondeur._premiers)):
            return {"ok": False, "say": "This trade's entry is decided.", "state": self.state(plan_id)}
        gone = recs.setup_refusal(f)
        if gone:
            return {"ok": False, "say": gone[:1].upper() + gone[1:] + ".", "state": self.state(plan_id)}
        name = str(value or "")
        if name == recs.MARKET:
            event = {"kind": recs.ENTRY_CHOICE, "name": recs.MARKET}
        else:
            o = next((x for x in f["entry_options"]["options"] if x["name"] == name), None)
            if o is None:
                return {"ok": False, "say": "No such entry.", "state": self.state(plan_id)}
            got = self._wait_circuit(f)
            if isinstance(got, str):
                return {"ok": False, "say": got[:1].upper() + got[1:] + ".", "state": self.state(plan_id)}
            raw = json.loads(recs.path_of(Path(self.service._momentum), f["plan_id"]).read_text())
            x = self._option_figures(raw, o, got["szd"], self._max_leverage(f["instrument"]))
            if x.get("why"):
                return {"ok": False, "say": f"{name}: {x['why']}.", "state": self.state(plan_id)}
            event = {"kind": recs.ENTRY_CHOICE, "name": name, "price": x["price"], "target": x["target"]}
        with self.service._verrou:
            recs.note(self.service._momentum, f["plan_id"], dict(event, at_ms=int(self.clock() * 1000)))
        log.info("web entry %s on %s", name, plan_id)
        return {"ok": True, "state": self.state(plan_id)}

    def entry(self, plan_id, gesture, value) -> dict:
        """THE ENTRY SHEET (M3, lot P4): `entry_price` shows a price's figures; `entry_use` writes it — this trade's
        price, beside the recommendation —, before Approve only; Approve then proposes the sheet at that price."""
        from openinterests.ideas import recommendations as recs
        f = self._plan(plan_id)
        #: AN ENTRY CHOSEN AT THE TRADE IS NEVER A PRICE TYPED (Builder cadrage 42, Vincent: no number to type)
        if f is None or not (f.get("wait") or f.get("limit_order")) or f.get("entry_options") is not None \
                or f["execution"]["state"] == "declared" \
                or self._wait_live(f, self._proposal(f)) and self._decided(self._proposal(f)["intention_id"]):
            return {"ok": False, "say": "This trade's price is decided.", "state": self.state(plan_id)}
        #: A PRICE AS IT IS SHOWN IS READ (« 76,541 », manual trade mandate §0septies.1)
        from openinterests.orders import manual
        price = manual.read_price(value)
        if price is None:
            return {"ok": False, "say": "Give a price.", "state": self.state(plan_id)}
        with self.service._verrou:
            sheet = self._entry_sheet(f, price)
            if gesture == "entry_price" or sheet["refused"]:
                return {"ok": not sheet["refused"], "say": sheet["refused"] or "", "entry": sheet,
                        "state": self.state(plan_id)}
            recs.note(self.service._momentum, f["plan_id"], {"kind": recs.ENTRY_PRICE, "price": str(price),
                                                              "at_ms": int(self.clock() * 1000)})
        log.info("web entry price on %s", plan_id)
        return {"ok": True, "state": self.state(plan_id)}

    def dismiss(self, plan_id) -> dict:
        """DISMISS, ONE PRESS (Builder cadrage 42, § 1): a Setup watched without a Confirmation yet — its watching ends,
        written once beside it; the engine never enters it and no longer lists it."""
        from openinterests.ideas import recommendations as recs
        f = self._plan(plan_id)
        if f is None or not (f.get("wait") or {}).get("watch_only"):
            return {"ok": False, "say": "Nothing watched.", "state": self.state(plan_id)}
        root = Path(self.service._momentum)
        w = next((x for x in recs.waiting(root) if x["id"] == f["plan_id"]), None)
        if w is None or w["status"] != recs.WAITING:
            return {"ok": False, "say": "No longer watched.", "state": self.state(plan_id)}
        at = int(self.clock() * 1000)
        with self.service._verrou:
            w["status"] = "ended"
            from openinterests.orders import record as rec_
            w["events"] += [{"at": rec_.iso(at), "kind": recs.DISMISSED}, {"at": rec_.iso(at), "kind": "ended",
                                                                           "why": "dismissed by you"}]
            recs.write_waiting(root, w)
        log.info("web dismiss on %s", plan_id)
        return {"ok": True, "state": self.state(plan_id)}

    def cancel(self, plan_id) -> dict:
        """CANCEL, ONE PRESS (M3, lot P4): a prepared entry's authorisation revoked — written once beside the
        recommendation; the trader sends nothing before its trigger, or cancels its order resting, verified."""
        from openinterests.ideas import recommendations as recs
        f = self._plan(plan_id)
        proposition = self._proposal(f) if f else None
        seen = self.state(plan_id)
        if proposition is None or not proposition.get("tif") or not seen.get("cancel"):
            return {"ok": False, "say": "Nothing to cancel.", "state": seen}
        with self.service._verrou:
            recs.revoke(self.service._momentum, f["plan_id"], at_ms=int(self.clock() * 1000))
            if any(w in (seen.get("head") or "") for w in (">Waiting for its", ">Limit being placed")):
                #: nothing was placed: its card folds now
                self._card_cancelled(proposition)
        log.info("web cancel on %s", plan_id)
        return {"ok": True, "state": self.state(plan_id)}

    # -- shown = sent: the block's figures, the steps, the position in place (2026-10-12) ---------------

    def _quote_view(self, f, proposition, phase) -> dict:
        """The block's rows from a quote — computed now (« peek »), or the one shown or confirmed — and its side
        tag: the side alone before Approve, with the quote's isolated leverage from Approve on (2026-10-13)."""
        from openinterests.app import market_page as market
        from openinterests.orders import quotes
        if phase == "peek":
            got = self.service.coter(proposition, "peek")
            q = got["quote"]
            if q is None:
                return {"quote_why": got["why"], "side": market.side_text(f)}
        else:
            q = quotes.last(self.service._approval_dir, proposition["intention_id"],
                            quotes.SHOWN if phase == "shown" else quotes.CONFIRMED)
            if q is None:
                return {}
        view = dict(f, reference_capital_usd=q.get("base") or f["reference_capital_usd"])
        from openinterests.app import trade_view
        card = trade_view.quote_figures(f, q)
        #: « AT THE STOPS AFTER », A STRATEGY'S TRADE CARD ONLY: the manual ticket no longer says it (Vincent, 2026-12-08:
        #: « il faut le supprimer, ça »), its book never read for it (adversarial review of 8f3b0595, 4)
        from openinterests.notify import recommendations as rt
        card["after"] = "" if rt.is_manual(proposition) else stops_after(self, f, q)
        return {"rows": market.quote_rows(view, q), "limit": q["limit_px"], "card": card,
                "side": market.side_text(f, None if phase == "peek" else q),
                "quote": {"limit_px": q["limit_px"], "qty": q["qty"], "id": q.get("id"), "leverage": q.get("leverage")}}

    def _account(self):
        """THE ACCOUNT THE REQUEST NAMES (plan A2, lot L3) — never read in the trader's state to serve a page."""
        return account_files.asking(self.service._momentum)

    def _steps(self, f, proposition) -> dict:
        """ORDER, STOP, TARGET as they stand: from the trader's journal (sent, acknowledged, filled) and — for
        the two protections — resting on Testnet now. Protected only when both are."""
        from openinterests.app import market_page as market
        from openinterests.execution import trader
        from openinterests.simulation.model import signal_number
        root, coin = self.service._momentum, f["instrument"]
        ident = proposition["intention_id"]
        number = signal_number(ident)
        journal = market.read_lines(trader.paths(root)["journal"])
        mine = lambda l, intent: (l.get("event") == "target" and l.get("coin") == coin and l.get("intent") == intent
                                  and int(l.get("boundary", -1)) // trader.PER_TRADE == number)
        stop_ids = {l["cloid"] for l in journal if mine(l, "protect")}
        tp_ids = {l["cloid"] for l in journal if mine(l, "take_profit")}
        d = f["execution"].get("declared")
        stop_ok = any(l.get("event") == "stop" and l.get("cloid") in stop_ids for l in journal)
        tp_ok = any(l.get("event") == "ack" and l.get("cloid") in tp_ids for l in journal)
        resting = self._resting(coin) if (stop_ok or tp_ok) else {}
        stop_ok, tp_ok = stop_ok and resting.get("stop", False), tp_ok and resting.get("target", False)
        order = ("ok", f"✓ {d['size']} at ${d['entry_price']}") if d else ("wait", "Sending…")
        stop = ("ok", f"✓ ${f['initial_stop']}") if stop_ok else (("wait", "Placing…") if d else ("no", "—"))
        target = ("ok", f"✓ ${f['target']['price']}") if tp_ok else (("wait", "Placing…") if d else ("no", "—"))
        return {"order": order, "stop": stop, "target": target, "protected": bool(d and stop_ok and tp_ok)}

    def _resting(self, coin) -> dict:
        """The trade's two protections as Testnet holds them now: a reduce-only trigger (the stop) and a
        reduce-only limit (the Target sale) on this market."""
        account = self._account()
        if not account:
            return {}
        try:
            orders = self.service._display_read({"type": "frontendOpenOrders", "user": account})
        except Exception:                                   # noqa: BLE001 — unread is not resting
            return {}
        mine = [o for o in orders if o.get("coin") == coin and o.get("reduceOnly")]
        return {"stop": any(o.get("isTrigger") for o in mine), "target": any(not o.get("isTrigger") for o in mine)}

    def _held(self, f, proposition) -> "dict | None":
        """WHAT A POSITION IS READ FROM, once for its card and its asset's page: its fiche (a recommendation's or a
        manual trade's, its part filled), the position at Testnet's price now, Hyperliquid's own figures, its orders,
        the trader's journal; None without a position."""
        from openinterests.ideas import recommendations as recs
        from openinterests.app import market_page as market, web
        from openinterests.execution import testnet, trader
        from openinterests.orders import sizing
        from openinterests.simulation.model import signal_number
        root, coin, ident = Path(self.service._momentum), f["instrument"], proposition["intention_id"]
        fiche = f
        if f.get("is_recommendation"):
            r = json.loads(recs.path_of(root, f["plan_id"]).read_text())
            fiche = recs.as_fiche(r, events=recs.events_of(root, r["id"]), attempt=ident, number=signal_number(ident),
                                  now_ms=int(self.clock() * 1000))
            from openinterests.orders import prepared
            fiche = prepared.held(root, self.service._approval_dir, fiche, proposition)
        got = self.service._prix_testnet(coin)
        mark = None if got is None else Decimal(str(got[0]))
        pos = web.position(fiche, mark)
        if pos is None:
            return None
        journal = market.read_lines(trader.paths(root)["journal"])
        summary = testnet.by_intention(market.read_lines(trader.paths(root)["trades"]))
        avg = ((summary.get(ident) or {}).get("entry") or {}).get("avg")
        orders = market.orders_of(journal, fiche, entry_avg=avg)
        acct = self._hl_account(coin)
        return {"fiche": fiche, "pos": pos, "hl": (acct or {}).get("positions", {}).get(coin), "orders": orders,
                "journal": journal}

    def _hl_account(self, coin) -> "dict | None":
        """THE ACCOUNT ON THE MARKET'S OWN DEX (Vincent, 2026-11-13, on HIP-3): an xyz: position is xyz's — read on the main
        DEX alone it had none of Hyperliquid's figures, its P&L not D1's (`margin.state_query`, the order path's)."""
        from openinterests.execution import margin
        from openinterests.app import market_page as market
        try:                                                #: through the service's reader, as every read here
            return market.parse_account(self.service._testnet_info(margin.state_query(self._account(), coin)))
        except Exception:                                   # noqa: BLE001 — the block without Hyperliquid's figures
            return None

    def _asset_position(self, f, proposition) -> "dict | None":
        """THE ASSET PAGE'S POSITION (lot 2): its rows (`trade_view.position_figures`, the trade page's card's own),
        what the live P&L is computed from, its chart lines; None without a position."""
        from openinterests.app import market_page as market
        from openinterests.app import trade_view
        from . import trades as tr
        got = self._held(f, proposition)
        if got is None:
            return None
        fiche, pos, hl, orders = got["fiche"], got["pos"], got["hl"], got["orders"]
        net = market.provisional_net(pos, hl, orders, tr.fills(Path(self.service._momentum), None, got["journal"]))
        from openinterests.execution import trader as tr_
        moved = [l for l in market.read_lines(tr_.paths(Path(self.service._momentum))["trades"])
                 if l.get("event") == "target_level" and l.get("intention_id") == proposition["intention_id"]]
        return self._held_view(fiche, pos, hl, orders, net, Decimal(str(moved[-1]["target"])) if moved else None)

    def _held_view(self, fiche, pos, hl, orders, net, moved=None) -> dict:
        """A POSITION'S ROWS, FACTS AND LINES (`_asset_position`), the trader's and a beta account's alike (lot L2:
        mockup 07, « no change »)."""
        from openinterests.app import market_page as market
        from openinterests.app import trade_view
        rows, held = trade_view.position_figures(fiche, pos, hl, orders, net=net, now_ms=int(self.clock() * 1000))
        #: THE TRADE BLOCK'S FACTS (manual trade mandate §0octies): the stop and Target as they stand — a Target moved on
        #: the page, the trader's own —, each stop order resting, the Target's sale, the leverage Hyperliquid holds
        fx = {k: held.pop(k) for k in ("stop", "target", "mark", "stop_sizes", "attached_sizes", "sale", "leverage",
                                       "cross", "initial_stop")}
        if moved is not None:
            fx["target"] = moved
        block = {"stop": None if fx["stop"] is None else str(fx["stop"]), "target": str(fx["target"]),
                 "mark": None if fx["mark"] is None else str(fx["mark"]),
                 "stop_sizes": [str(x) for x in fx["stop_sizes"]], "attached_sizes": [str(x) for x in fx["attached_sizes"]],
                 "sale": fx["sale"], "leverage": fx["leverage"], "cross": fx["cross"],
                 "initial_stop": None if fx["initial_stop"] is None else str(fx["initial_stop"])}
        return {"rows": [list(r) for r in rows], "held": {k: None if v is None else str(v) for k, v in held.items()},
                "lines": market.held_lines(pos, orders, fiche, liq=(hl or {}).get("liq")),
                "partial": fiche.get("partial") or None, "block": block}

    def _position_view(self, f, proposition) -> dict:
        """The position's card, rendered by the renderer of the page it replaces in place once both protections
        rest — a recommendation's v6 trade page by its position page's card and status line (`trade_view`), a
        Momentum plan's page by `market.position_block` — and its chart lines. ITS OWN KEYS (NIL, 2026-10-16: under
        `block`, the decision header's status reason, the page wrote the position's HTML as the reason)."""
        from openinterests.app import market_page as market
        from openinterests.app import trade_view
        from . import trades as tr
        got = self._held(f, proposition)
        if got is None:
            return {}
        fiche, pos, hl, orders, journal = got["fiche"], got["pos"], got["hl"], got["orders"], got["journal"]
        root, coin = Path(self.service._momentum), f["instrument"]
        lines = market.held_lines(pos, orders, fiche)
        if fiche.get("rec_signal") is None:
            return {"position": market.position_block(fiche, pos, hl, orders, coin=coin), "lines": lines}
        now_ms = int(self.clock() * 1000)
        #: THE NET SO FAR, as the position's page reads it: the entry's fills as kept, no read here
        net = market.provisional_net(pos, hl, orders, tr.fills(root, None, journal))
        return {"position": trade_view.position_card(fiche, pos, hl, orders, net, now_ms),
                "head": trade_view.position_status(fiche, now_ms), "lines": lines}

    # -- deciding again -----------------------------------------------------------------

    def _again_path(self) -> Path:
        from openinterests.notify.momentum import AGAIN
        return Path(self.service.repondeur._intentions).with_name(AGAIN)

    def _again_view(self, f, ident, decided, proposition) -> dict:
        """Whether the plan can be proposed again, and what the page says."""
        if f.get("is_recommendation"):
            return self._again_view_rec(f, ident, decided)
        from openinterests.execution.l4 import registry
        from openinterests.notify import momentum as notify
        from openinterests.execution import trader as T
        root = self.service._momentum
        now_ms = int(self.clock() * 1000)
        trades = registry.read(T.paths(root)["trades"]).get("lines") or ()
        mine = [l for l in trades if l.get("intention_id") == ident]
        view = {}
        if decided == "approuvée":
            dead = [l for l in mine if l["event"] == "no_trade"
                    or (l["event"] == "closed" and l.get("outcome") == "not filled")]
            if not dead:
                return {}
            view = {"panel": "not_executed",
                    "say": (f"Nothing was sent: {dead[-1]['why']}." if dead[-1]["event"] == "no_trade"
                            else "Nothing filled at once within the buy limit; nothing is held.")}
        asked = [l for l in registry.read(self._again_path()).get("lines", ())
                 if l.get("event") == "again_requested" and l.get("intention_id") == ident]
        try:
            handled = json.loads((Path(root) / notify.STATE).read_text()).get("again", {})
        except (OSError, ValueError):
            handled = {}
        if asked and asked[-1]["request_id"] not in handled:
            return {**view, "panel": "reopening"}
        why = notify.again_refusal(f, decided=decided, trades=trades, now_ms=now_ms)
        if why is None:
            state = T.read_state(root, now_ms)
            why = (f"{_pre()}orders are off" if not state else
                   None if state.get("open") else f"{_pre()}orders are not authorized")
        if why is None and ":" in f["instrument"]:
            why = f"builder-deployed markets are not executed on {_where()} yet"
        last = handled.get(asked[-1]["request_id"]) if asked else None
        return {**view, "again": why is None, "again_why": why,
                **({"again_said": last[0].upper() + last[1:] + "."}
                   if last and last.startswith("not proposed") else {})}

    def _again_view_rec(self, f, ident, decided) -> dict:
        """A RECOMMENDATION'S ATTEMPTS (execution mandate §3.5): the same view as a plan's, by the
        attempts' rule — never after a fill, never while the outcome is unknown."""
        import json as _json
        from openinterests.ideas import recommendations as recs
        from openinterests.notify import recommendations as rt
        from openinterests.execution.l4 import registry
        from openinterests.execution import trader as T
        root = Path(self.service._momentum)
        now_ms = int(self.clock() * 1000)
        trades = registry.read(T.paths(root)["trades"]).get("lines") or ()
        mine = [l for l in trades if l.get("intention_id") == ident]
        view = {}
        if decided == "approuvée":
            dead = [l for l in mine if l["event"] == "no_trade" or (l["event"] == "closed" and l.get("outcome") == "not filled")]
            if not dead:
                return {}
            view = {"panel": "not_executed",
                    "say": (f"Nothing was sent: {dead[-1]['why']}." if dead[-1]["event"] == "no_trade"
                            else "Nothing filled at once within the buy limit; nothing is held.")}
        asked = [l for l in registry.read(self._again_path()).get("lines", ())
                 if l.get("event") == "again_requested" and l.get("intention_id") == ident]
        try:
            handled = _json.loads((root / recs.DIR / rt.AGAIN_STATE).read_text())
        except (OSError, ValueError):
            handled = {}
        if asked and asked[-1]["request_id"] not in handled:
            return {**view, "panel": "reopening"}
        r = _json.loads(recs.path_of(root, f["plan_id"]).read_text())
        why = rt.again_refusal(r, recs.events_of(root, f["plan_id"]), decided=decided, trades=trades,
                               now_ms=now_ms, attempt=ident)
        last = handled.get(asked[-1]["request_id"]) if asked else None
        return {**view, "again": why is None, "again_why": why,
                **({"again_said": last[0].upper() + last[1:] + "."} if last and last.startswith("not proposed") else {})}

    def again(self, plan_id) -> dict:
        """One press: the plan proposed again under a new number, within a minute."""
        from openinterests.execution.l4 import registry
        f = self._plan(plan_id)
        proposition = self._proposal(f) if f else None
        if proposition is None:
            return {"ok": False, "say": "This plan has nothing to decide."}
        with self.service._verrou:
            st = self.state(plan_id)
            if st.get("panel") == "reopening":
                return {"ok": False, "say": "This was already asked: the new card follows within "
                                            "a minute.", "state": st}
            if st.get("again") is not True:
                why = st.get("again_why") or "it is not rejected nor unexecuted"
                return {"ok": False, "say": f"It cannot be proposed again: {why}.", "state": st}
            if self._again is None:
                self._again = registry.Writer(self._again_path())
            self._again.append({"event": "again_requested", "plan_id": plan_id,
                                "intention_id": proposition["intention_id"],
                                "request_id": uuid.uuid4().hex,
                                "at_ms": int(self.clock() * 1000)})
        log.info("web again on %s", plan_id)
        return {"ok": True, "say": "Proposed again within a minute, under a new number.",
                "state": self.state(plan_id)}
    # -- close position -----------------------------------------------------------------

    def _moves_path(self) -> Path:
        from openinterests.orders.moves import REQUESTS
        return Path(self.service.repondeur._intentions).with_name(REQUESTS)

    def _move_facts(self, f) -> "dict | None":
        """WHAT A GESTURE'S SHEET READS (lot 4): the position's size, entry and side, the price now (Testnet's), the
        stop and the Target resting, the initial risk and the risk per trade the order used. None without a position."""
        from openinterests.ideas import recommendations as recs
        from openinterests.app import market_page as market, web
        from openinterests.execution import testnet, trader
        from openinterests.orders import quotes
        from openinterests.orders import sizing
        from openinterests.simulation.model import signal_number
        proposition = self._proposal(f)
        if proposition is None:
            return None
        root, coin, ident = Path(self.service._momentum), f["instrument"], proposition["intention_id"]
        fiche = f
        if f.get("is_recommendation"):
            r = json.loads(recs.path_of(root, f["plan_id"]).read_text())
            fiche = recs.as_fiche(r, events=recs.events_of(root, r["id"]), attempt=ident, number=signal_number(ident),
                                  now_ms=int(self.clock() * 1000))
            from openinterests.orders import prepared
            fiche = prepared.held(root, self.service._approval_dir, fiche, proposition)
        got = self.service._prix_testnet(coin)
        mark = None if got is None else Decimal(str(got[0]))
        pos = web.position(fiche, mark)
        if pos is None:
            return None
        summary = testnet.by_intention(market.read_lines(trader.paths(root)["trades"]))
        avg = ((summary.get(ident) or {}).get("entry") or {}).get("avg")
        orders = market.orders_of(market.read_lines(trader.paths(root)["journal"]), fiche, entry_avg=avg)
        stops = [o for o in orders if o.get("intent") == "protect" and o.get("open") and o.get("trigger")]
        sales = [o for o in orders if o.get("intent") == "take_profit" and o.get("open")]
        q = quotes.last(self.service._approval_dir, ident, quotes.CONFIRMED) or {}
        #: A PART FILLED: a stop moved is bounded on the whole sealed quantity at its worst entry — the rest may still
        #: fill at the moved stop (M3, lot P4; the trader checks the same)
        part = fiche.get("partial")
        bound = {} if not part else {
            "bound_qty": Decimal(part["qty"]),
            "bound_entry": (min if sizing.is_short(fiche) else max)(pos["entry"], Decimal(part["px"]))}
        return {**bound, "ident": ident, "short": sizing.is_short(fiche), "qty": pos["size"], "entry": pos["entry"],
                "mark": mark, "initial_risk": pos["risk"], "budget": q.get("risk_budget_usd"),
                "coin": fiche["instrument"], "stop": Decimal(str(stops[-1]["trigger"])) if stops else None,
                "target": Decimal(str(sales[-1].get("limit") or fiche["target"]["price"])) if sales else
                Decimal(str(fiche["target"]["price"]))}

    def _move_sheet(self, facts, kind, value) -> dict:
        """THE SHEET'S FIGURES (§1, 2bis — « after » kept, the page's words): its rows and, refused, why."""
        from openinterests.orders import moves as mv
        from openinterests.app.market_page import money
        from .ui import price_text, short as coin_word
        x = facts
        px = lambda v: "—" if v is None else price_text(Decimal(str(v)))
        unit = coin_word(x.get("coin") or "")
        rows, why = [], None
        if kind == "stop":
            why = (None if x["budget"] is not None else "the risk per trade the order used is not read") or \
                mv.stop_refusal(short=x["short"], qty=x.get("bound_qty", x["qty"]),
                                entry=x.get("bound_entry", x["entry"]), new=value, mark=x["mark"], max_loss=x["budget"])
            a = mv.stop_after(short=x["short"], qty=x["qty"], entry=x["entry"], new=value, mark=x["mark"],
                              initial_risk=x["initial_risk"])
            #: THE CHANGE AND ITS EFFECT, NOTHING ELSE (Vincent, 2026-10-18): the stop old → new, and the result at
            #: the new stop from the entry; the bound is checked, its reason said only on a refusal
            rows = [["Stop", f"{px(x['stop'])} → {px(value)}", ""],
                    ["At the stop", money(a["at_stop_after"]), "neg" if a["at_stop_after"] < 0 else "pos"]]
        elif kind == "target":
            why = mv.target_refusal(short=x["short"], new=value, mark=x["mark"])
            rows = [["Target", f"{px(x['target'])} → {px(value)}", ""]]
        else:
            why = None if str(value) in mv.FRACTIONS else "a reduce is by quarters"
            part = abs(x["qty"]) * Decimal(str(value)) if not why else Decimal(0)
            rest = abs(x["qty"]) - part
            side = -1 if x["short"] else 1
            at = None if x["stop"] is None else side * rest * (x["stop"] - x["entry"])
            rows = [["Reduce", f"{part.normalize():f} {unit} · {int(Decimal(str(value)) * 100)}%".strip(), ""],
                    ["Left", f"{rest.normalize():f} {unit}".rstrip(), ""],
                    ["At the stop", "No stop resting" if at is None else money(at),
                     "amb" if at is None else "neg" if at < 0 else "pos"]]
            #: ITS ESTIMATES, AS A CLOSE'S (mandate §0quinquies.9: Close in a part of 25 to 100 % is this Reduce)
            if not why:
                rows += close_estimates(x, Decimal(str(value)))
        #: THE POSITION NAMED FIRST: during a confirmation the card shows the gesture alone (review, 2026-10-18)
        rows = [["Position", f"{abs(x['qty']).normalize():f} {unit} · {'Short' if x['short'] else 'Long'}".strip(), ""]] + rows
        rows = [[r[0], unbroken(r[1]), r[2]] for r in rows]
        return {"kind": kind, "value": str(value), "rows": rows, "refused": why[:1].upper() + why[1:] if why else None}

    def move(self, plan_id, gesture, value=None, *, shown=None) -> dict:
        """A POSITION'S GESTURE. On the asset's page Move stop and Move Target send at their one press (manual trade
        mandate §0decies, M7: no old → new step), checked as the page showed the position (`shown`, its quantity:
        changed since, nothing sent and its new figures shown) and against the sheet's own refusals; the request's id
        given back for the page to follow (`move_status`). Reduce — and a move from a page without `shown` — keeps its
        sheet: chosen, then Confirm within a minute; Keep sends nothing."""
        from openinterests.execution.l4 import registry
        from openinterests.orders import moves as mv
        f = self._plan(plan_id)
        if f is None or f["execution"]["state"] != "declared" or not (f.get("approval") or {}).get("intention_id"):
            return {"ok": False, "say": "No open position on this plan."}
        ident = f["approval"]["intention_id"]
        with self.service._verrou:
            now = self.clock()
            if self._close_view(f)["close"] not in ("open", "stalled"):
                return {"ok": False, "say": "Not now: the position is being closed.", "state": self.state(plan_id)}
            if gesture in ("move_stop", "move_target") and shown is not None:
                #: A PRICE AS IT IS SHOWN IS READ (« 76,541 », manual trade mandate §0septies.1)
                from openinterests.orders import manual
                value = manual.read_price(value)
                if value is None:
                    return {"ok": False, "say": "Give a price.", "state": self.state(plan_id)}
                facts = self._move_facts(f)
                if facts is None:
                    return {"ok": False, "say": "The position is not read.", "state": self.state(plan_id)}
                if Decimal(str(shown)) != abs(facts["qty"]):
                    return {"ok": False, "say": NEW_FIGURES, "state": self.state(plan_id)}
                #: ONE CHANGE AT A TIME (§0decies, M3): a move not answered by the trader yet, two minutes at most
                if self._move_unanswered(ident, now):
                    return {"ok": False, "say": "A change is under way.", "state": self.state(plan_id)}
                kind = MOVE_KINDS[gesture]
                sheet = self._move_sheet(facts, kind, value)
                if sheet["refused"]:
                    return {"ok": False, "say": sheet["refused"], "state": self.state(plan_id)}
                return self._ask_move(plan_id, ident, kind, value, now)
            if gesture in MOVE_KINDS:
                #: THE SHEET FIRST (Reduce; Move stop and Move Target where a page shows no quantity: the plan's page)
                if gesture != "reduce":
                    from openinterests.orders import manual
                    value = manual.read_price(value)
                    if value is None:
                        return {"ok": False, "say": "Give a price.", "state": self.state(plan_id)}
                else:
                    value = str(value)
                facts = self._move_facts(f)
                self._move_first[ident] = (now, MOVE_KINDS[gesture], value, abs(facts["qty"]) if facts else None)
                return {"ok": True, "say": "", "state": self.state(plan_id)}
            first = self._move_first.pop(ident, None)
            if gesture == "move_keep":
                return {"ok": True, "say": "Kept — nothing was sent.", "state": self.state(plan_id)}
            if first is None or now - first[0] > CLOSE_CONFIRM_S:
                return {"ok": False, "say": "Show the figures first.", "state": self.state(plan_id)}
            facts = self._move_facts(f)
            sheet = self._move_sheet(facts, first[1], first[2]) if facts else {"refused": "the position is not read"}
            if sheet["refused"]:
                return {"ok": False, "say": sheet["refused"], "state": self.state(plan_id)}
            if abs(facts["qty"]) != first[3]:
                #: THE POSITION CHANGED SINCE THE CHOICE (a fill, a close): nothing sent; its new figures shown, and the
                #: next press sends them
                self._move_first[ident] = (now, first[1], first[2], abs(facts["qty"]))
                return {"ok": False, "say": NEW_FIGURES, "state": self.state(plan_id)}
            return self._ask_move(plan_id, ident, first[1], first[2], now)

    def _ask_move(self, plan_id, ident, kind, value, now) -> dict:
        """The request written for the trader, its id given back."""
        from openinterests.execution.l4 import registry
        from openinterests.orders import moves as mv
        if self._moves is None:
            self._moves = registry.Writer(self._moves_path())
        event, key = {"stop": (mv.STOP_MOVE, "stop"), "target": (mv.TARGET_MOVE, "target"),
                      "reduce": (mv.REDUCE, "fraction")}[kind]
        request = uuid.uuid4().hex
        self._moves.append({"event": event, "intention_id": ident, "plan_id": plan_id,
                            "request_id": request, key: str(value), "at_ms": int(now * 1000)})
        log.info("web %s asked on %s", kind, plan_id)
        return {"ok": True, "say": "", "request": request, "state": self.state(plan_id)}

    def _move_unanswered(self, ident, now) -> bool:
        """A stop or Target move of this trade the trader has neither set nor refused, asked less than two minutes ago."""
        from openinterests.app import market_page as market
        from openinterests.execution import trader
        asks = [l for l in market.read_lines(self._moves_path()) if l.get("intention_id") == ident
                and ("stop" in l or "target" in l) and now * 1000 - int(l.get("at_ms") or 0) < 120_000]
        if not asks:
            return False
        answered = {l.get("request_id") for l in market.read_lines(trader.paths(Path(self.service._momentum))["trades"])
                    if l["event"] in ("level", "stop_move_refused", "target_level", "target_move_refused")}
        return any(a["request_id"] not in answered for a in asks)

    def move_status(self, plan_id, request) -> dict:
        """WHERE A MOVE STANDS (§0decies, M3): « refused » with the trader's reason; « done » once THE EXCHANGE holds it —
        read in its open orders, at the price as the exchange rounds it (the stop up for a Long's sale, down for a
        Short's; the Target's sale likewise): a reduce-only trigger at the new stop covering the position, or a
        reduce-only limit at the new Target —, its price given back; else « pending » (independent review of #1225:
        never the trader's own line, never any sale resting)."""
        from openinterests.app import market_page as market
        from openinterests.execution import testnet as tn, trader
        from openinterests.orders import sizing
        f = self._plan(plan_id)
        if f is None or not request:
            return {"state": "refused", "say": "Nothing to follow."}
        root = Path(self.service._momentum)
        ask = next((l for l in market.read_lines(self._moves_path()) if l.get("request_id") == request), None)
        if ask is None:
            return {"state": "refused", "say": "Nothing to follow."}
        lines = [l for l in market.read_lines(trader.paths(root)["trades"]) if l.get("request_id") == request]
        no = next((l for l in lines if l["event"] in ("stop_move_refused", "target_move_refused")), None)
        if no is not None:
            why = str(no.get("why") or "refused")
            return {"state": "refused", "say": why[:1].upper() + why[1:]}
        if not any(l["event"] in ("level", "target_level") for l in lines):
            return {"state": "pending", "say": "", "answered": False}
        coin, short = f["instrument"], sizing.is_short(f)
        try:
            szd = {a["name"]: int(a["szDecimals"]) for a in self._universe_of(coin)}[coin]
            orders = self.service._display_read({"type": "frontendOpenOrders", "user": self._account()})
        except Exception:                                   # noqa: BLE001 — not read is never done
            return {"state": "pending", "say": "", "answered": True}
        mine = [o for o in orders if o.get("coin") == coin and o.get("reduceOnly")]
        if "stop" in ask:
            px = Decimal(str(sizing.stop_price(Decimal(ask["stop"]), szd, short=short)))
            facts = self._move_facts(f)
            stops = [o for o in mine if o.get("isTrigger")]
            covers = sum(Decimal(str(o["sz"])) for o in stops)
            #: THE NEW STOP ALONE (confirmation review of #1225): an old one still resting at another price would
            #: trigger first — every reduce-only trigger at the new price, together covering the position
            done = facts is not None and {Decimal(str(o["triggerPx"])) for o in stops} == {px} and covers >= abs(facts["qty"])
        else:
            px = Decimal(str(sizing.target_price(dict(f, target={"price": ask["target"]}), szd)))
            sales = {Decimal(str(o["limitPx"])) for o in mine if not o.get("isTrigger")}
            #: THE NEW SALE ALONE: an old one still resting at another price would sell first
            done = sales == {px}
        return ({"state": "done", "say": "", "price": f"{px.normalize():f}"} if done
                else {"state": "pending", "say": "", "answered": True})

    def _order_on_book(self, plan_id) -> "dict | str":
        """AN ORDER ON THE BOOK, AS IT STANDS: its proposal, its plan (as modified), its limit and size as the book holds
        them, the contract's size decimals — or why it cannot be modified now."""
        from openinterests.app import market_page as market
        from openinterests.execution import trader
        from openinterests.orders import prepared
        from openinterests.execution import testnet as tn
        from openinterests.orders import sizing
        f = self._plan(plan_id)
        proposition = self._proposal(f) if f else None
        s = prepared.state(self.service._momentum, self.service._approval_dir, f, proposition) if proposition else None
        if s is None or s["state"] == prepared.PARTLY or s.get("filled"):
            return "filled first — nothing changed" if s is None or s.get("filled") else "not on the book"
        if s["state"] != prepared.RESTING or s["cancelling"]:
            return "the order is being cancelled" if s["cancelling"] else "not on the book yet"
        circuit = self._circuit(f["instrument"])
        if isinstance(circuit, str):
            return circuit
        root = Path(self.service._momentum)
        try:
            plan = trader.plan_of(root, None, proposition, int(self.clock() * 1000), at_send=True)
        except Exception as exc:                            # noqa: BLE001 — nothing asked on an unread plan
            return f"the plan is not read ({type(exc).__name__})"
        return {"f": f, "prop": proposition, "plan": plan, "limit": s["px"], "qty": s["qty"], "szd": circuit["szd"],
                "short": sizing.is_short(plan), "coin": f["instrument"]}

    def _modified_prices(self, o, key, value) -> "tuple | str":
        from openinterests.orders import manual
        px = manual.read_price(value)
        if px is None or key not in ("entry", "stop", "target"):
            return "Give a price."
        limit = Decimal(str(px)) if key == "entry" else Decimal(str(o["limit"]))
        stop = Decimal(str(px)) if key == "stop" else Decimal(str(o["plan"]["initial_stop"]))
        target = Decimal(str(px)) if key == "target" else Decimal(str(o["plan"]["target"]["price"]))
        side = -1 if o["short"] else 1
        if side * (stop - limit) >= 0 or side * (target - limit) <= 0:
            return "The stop and the Target must be either side of the entry."
        return limit, stop, target

    def _beyond_liquidation(self, o, limit, stop) -> "str | None":
        """THE ORDER'S LEVERAGE MUST KEEP THE LIQUIDATION BEYOND THE NEW STOP (consolidated review of lot B, BLOCKER;
        §0decies M2): the leverage set at the send — the trader's « margin » line —, the contract's maximum read."""
        from openinterests.execution import margin as mg, trader
        from openinterests.app import market_page as market
        held = next((int(l["leverage"]) for l in reversed(market.read_lines(trader.paths(
            Path(self.service._momentum))["trades"])) if l.get("event") == "margin"
            and l.get("intention_id") == o["prop"]["intention_id"] and l.get("leverage")), None)
        try:
            top = {a["name"]: int(a.get("maxLeverage") or 0)
                   for a in self._universe_of(o["coin"])}[o["coin"]]
        except Exception:                                   # noqa: BLE001 — unread: nothing asked
            return "The contract's maximum leverage is not read."
        allowed = mg.leverage(float(limit), stop, top, short=o["short"])
        if held is None or allowed is None or held > allowed:
            return f"Beyond the liquidation at the order's {held}× leverage — cancel the order and place a new one."
        return None

    def modify_preview(self, plan_id, key, value) -> dict:
        """THE ORDER AT A NEW PRICE, BEFORE CONFIRM (§0decies, M1–M2): the size the Profile gives there — the trader's
        own sizing, at the send —, its value, the RR; or why not."""
        from openinterests.execution import testnet as tn
        from openinterests.app import trade_view
        from openinterests.app import ui
        from openinterests.orders import sizing
        o = self._order_on_book(plan_id)
        if isinstance(o, str):
            return {"ok": False, "say": o[:1].upper() + o[1:]}
        got = self._modified_prices(o, key, value)
        if isinstance(got, str):
            return {"ok": False, "say": got}
        limit, stop, target = got
        if key == "target":
            qty = Decimal(str(o["qty"]))
        else:
            size, why = sizing.size_at(dict(o["plan"], initial_stop=str(stop)), float(limit), o["szd"])
            if size is None:
                return {"ok": False, "say": (why or "No size at this price.")[:1].upper() + (why or "No size at this price.")[1:]}
            qty = Decimal(str(size))
        if key != "target":
            why = self._beyond_liquidation(o, limit, stop)
            if why:
                return {"ok": False, "say": why}
        rr = ui.rr_now(dict(o["plan"], initial_stop=str(stop), target=dict(o["plan"]["target"], price=str(target))), limit)
        return {"ok": True, "qty": f"{qty.normalize():f}", "rr": str(rr) if rr is not None else "—",
                "size": f"{qty.normalize():f} {ui.short(o['coin'])} · ${trade_view._q(qty * limit, '1'):,}",
                "limit": str(limit), "stop": str(stop), "target": str(target)}

    def modify_order(self, plan_id, key, value) -> dict:
        """THE CHANGE ASKED (§0decies, M1): checked as its preview, one at a time; written for the trader, which checks it
        again and sends it; its id given back for the page to follow (`modify_status`)."""
        from openinterests.execution.l4 import registry
        from openinterests.orders import moves as mv
        pre = self.modify_preview(plan_id, key, value)
        if not pre["ok"]:
            return dict(pre, state=self.state(plan_id))
        f = self._plan(plan_id)
        ident = f["approval"]["intention_id"]
        now = self.clock()
        if self._modify_unanswered(ident, now):
            return {"ok": False, "say": "A change is under way.", "state": self.state(plan_id)}
        if self._moves is None:
            self._moves = registry.Writer(self._moves_path())
        request = uuid.uuid4().hex
        self._moves.append({"event": mv.ORDER_MODIFY, "intention_id": ident, "plan_id": plan_id, "request_id": request,
                            "limit_px": pre["limit"], "stop": pre["stop"], "target": pre["target"],
                            "quantity": pre["qty"], "key": key, "at_ms": int(now * 1000)})
        log.info("web order change asked on %s", plan_id)
        return {"ok": True, "say": "", "request": request, "state": self.state(plan_id)}

    def _modify_unanswered(self, ident, now) -> bool:
        from openinterests.app import market_page as market
        from openinterests.execution import trader
        from openinterests.orders import moves as mv
        asks = [l for l in market.read_lines(self._moves_path()) if l.get("event") == mv.ORDER_MODIFY
                and l.get("intention_id") == ident and now * 1000 - int(l.get("at_ms") or 0) < 120_000]
        answered = {l.get("request_id") for l in market.read_lines(trader.paths(Path(self.service._momentum))["trades"])
                    if l["event"] in ("entry_modified", "entry_modify_refused")}
        return any(a["request_id"] not in answered for a in asks)

    def modify_status(self, plan_id, request) -> dict:
        """WHERE A CHANGE STANDS (§0decies, M3): « refused » with the trader's reason; « done » once THE EXCHANGE holds
        the new order — the limit at its price and size, its stop at the new trigger (as the exchange rounds it) —, its
        line for the toast; else « pending » (« answered » once the trader sent it)."""
        from openinterests.app import market_page as market, ui
        from openinterests.execution import trader
        from openinterests.execution import testnet as tn
        from openinterests.orders import sizing
        f = self._plan(plan_id)
        if f is None or not request:
            return {"state": "refused", "say": "Nothing to follow."}
        lines = [l for l in market.read_lines(trader.paths(Path(self.service._momentum))["trades"])
                 if l.get("request_id") == request]
        no = next((l for l in lines if l["event"] == "entry_modify_refused"), None)
        if no is not None:
            why = str(no.get("why") or "refused")
            return {"state": "refused", "say": why[:1].upper() + why[1:]}
        done = next((l for l in lines if l["event"] == "entry_modified"), None)
        if done is None:
            return {"state": "pending", "say": "", "answered": any(l["event"] == "entry_modify_sent" for l in lines)}
        coin, short = f["instrument"], f.get("direction") == "short"
        try:
            szd = {a["name"]: int(a["szDecimals"]) for a in self._universe_of(coin)}[coin]
            orders = self.service._display_read({"type": "frontendOpenOrders", "user": self._account()})
        except Exception:                                   # noqa: BLE001 — not read is never done
            return {"state": "pending", "say": "", "answered": True}
        mine = [o for o in orders if o.get("coin") == coin]
        limit, qty, stop = Decimal(done["limit_px"]), Decimal(done["quantity"]), Decimal(done["stop"])
        trigger = Decimal(str(sizing.stop_price(stop, szd, short=short)))
        held = any(not o.get("reduceOnly") and Decimal(str(o["limitPx"])) == limit and Decimal(str(o["sz"])) == qty
                   for o in mine)
        stops = [o for o in mine if o.get("isTrigger")]
        #: ITS ATTACHED STOP AT THE NEW TRIGGER (GPT review of 65889511): an entry without its stop is never « done »
        guarded = bool(stops) and {Decimal(str(o["triggerPx"])) for o in stops} == {trigger}
        if not (held and guarded):
            return {"state": "pending", "say": "", "answered": True}
        word = {"entry": ("Entry", limit), "stop": ("Stop", stop), "target": ("Target", Decimal(done["target"]))}
        ask = next((l for l in market.read_lines(self._moves_path()) if l.get("request_id") == request), {})
        name, px = word[ask.get("key") if ask.get("key") in word else "stop"]
        key = ask.get("key")
        return {"state": "done", "say": "",
                "line": f"{name} {ui.price_text(px)}" + ("" if key == "target" else f" · {qty.normalize():f} {ui.short(coin)}")}

    def _closes_path(self) -> Path:
        from openinterests.execution.trader import CLOSES
        return Path(self.service.repondeur._intentions).with_name(CLOSES)

    def _requests(self, ident) -> list:
        from openinterests.execution.l4 import registry
        return [l for l in registry.read(self._closes_path()).get("lines", ())
                if l.get("event") == "close_requested" and l.get("intention_id") == ident]

    def _close_view(self, f) -> dict:
        """The close of the plan's trade, as the page shows it: `close` is
        open, confirming, closing, partly, unknown, stalled or closed."""
        from openinterests.execution.l4 import registry
        from openinterests.execution import trader as T
        ident = (f.get("approval") or {}).get("intention_id")
        if not ident:
            return {}
        root = self.service._momentum
        lines = registry.read(T.paths(root)["trades"]).get("lines", ())
        closed = next((l for l in lines if l.get("event") == "closed"
                       and l.get("intention_id") == ident), None)
        asked = self._requests(ident)
        if closed is not None:
            outcome = closed.get("outcome")
            if outcome == "closed by you":
                return {"close": "closed", "say": "Closed · by you"}
            #: THE REAL EXIT, NAMED (swing trader experience mandate, lot 1b): Target, Thesis exit, Time exit, Stop…
            word = T.tn.MOTIFS.get(outcome) or str(outcome or "").capitalize() or "Stop"
            return {"close": "closed", "say": f"Already closed · {word}" if asked else f"Closed · {word}"}
        first = self._close_first.get(ident)
        confirming = first is not None and self.clock() - first <= CLOSE_CONFIRM_S
        view = ((T.read_state(root, int(self.clock() * 1000)) or {}).get("closing") or {}).get(ident)
        if view and asked and view.get("request_id") != asked[-1].get("request_id") and not view.get("rule"):
            view = None                                     # the trader has not read the new one yet
        kept = f" · stop kept at {view['stop']}" if (view or {}).get("stop") else ""
        stalled = (view or {}).get("state") == "stalled"
        #: A RULE CLOSING IT (thesis, time): said, its Close button gone until it stalls (lot 1b)
        if view and view.get("rule") and not asked and not stalled:
            if view.get("state") == "unknown":
                return {"close": "unknown", "say": UNKNOWN}
            word = T.tn.MOTIFS.get(view["rule"], view["rule"])
            return {"close": "closing", "say": f"Closing · {word}" + (f" · {view['left']} left{kept}"
                                                                      if view.get("state") == "partly" else "")}
        if not asked or stalled:
            if confirming:
                return {"close": "confirming"}
            if not stalled:
                return {"close": "open"}
            left = view["left"]
            return {"close": "stalled", "say": (
                f"Not closed after {T.MAX_CLOSE_ATTEMPTS} attempts · {left} left{kept} — press Close position again")}
        state = (view or {}).get("state", "closing")
        if state == "partly":
            left = view["left"]
            return {"close": "partly", "say": f"Partly closed · {left} left{kept}"}
        if state == "unknown":
            return {"close": "unknown", "say": UNKNOWN}
        return {"close": "closing", "say": CLOSING}

    def close(self, plan_id, gesture) -> dict:
        """One of the close's presses; the page's new state with it."""
        from openinterests.execution.l4 import registry
        f = self._plan(plan_id)
        if f is None or f["execution"]["state"] != "declared" \
                or not (f.get("approval") or {}).get("intention_id"):
            return {"ok": False, "say": "No open position on this plan."}
        ident = f["approval"]["intention_id"]
        with self.service._verrou:
            now = self.clock()
            view = self._close_view(f)["close"]
            if view == "closed":
                return {"ok": False, "say": "This position is closed.", "state": self.state(plan_id)}
            if view not in ("open", "confirming", "stalled"):
                return {"ok": False, "say": "The close is already asked; nothing more is sent.",
                        "state": self.state(plan_id)}
            if gesture == "close":
                self._close_first[ident] = now
                return {"ok": True, "say": "", "state": self.state(plan_id)}
            first = self._close_first.pop(ident, None)
            if gesture == "close_keep":
                return {"ok": True, "say": "Kept — nothing was sent.", "state": self.state(plan_id)}
            if first is None or now - first > CLOSE_CONFIRM_S:
                return {"ok": False, "say": "Press Close position first.",
                        "state": self.state(plan_id)}
            if self._closes is None:
                self._closes = registry.Writer(self._closes_path())
            self._closes.append({"event": "close_requested", "intention_id": ident,
                                 "plan_id": plan_id, "request_id": uuid.uuid4().hex,
                                 "at_ms": int(now * 1000)})
        log.info("web close asked on %s", plan_id)
        return {"ok": True, "say": CLOSING, "state": self.state(plan_id)}

    # -- pressing -----------------------------------------------------------------------

    @contextmanager
    def _muted(self):
        r = self.service.repondeur
        muted = _Muted(r._transport)
        saved = (r._transport, r._emetteur._transport)
        r._transport = r._emetteur._transport = muted
        try:
            yield muted
        finally:
            r._transport, r._emetteur._transport = saved

    @contextmanager
    def _blind(self):
        r = self.service.repondeur
        blind = _Blind(r._transport)
        saved = (r._transport, r._emetteur._transport)
        r._transport = r._emetteur._transport = blind
        try:
            yield blind
        finally:
            r._transport, r._emetteur._transport = saved

    def _card(self, proposition, muted) -> "int | None":
        """The plan's Telegram card, opened now — without a notification — if
        it was not: every web press lands on it, so Telegram shows it too."""
        from openinterests.execution.l4 import registry
        from openinterests.execution.l4.cards import cartes_ouvertes
        s = self.service
        ident = proposition["intention_id"]
        card = cartes_ouvertes(registry.read(s._cartes.path)).get(ident)
        if card is not None:
            return card
        s.repondeur.repondre(self._appui(proposition, "o", proposition["message_id"]))
        return cartes_ouvertes(registry.read(s._cartes.path)).get(ident)

    def _appui(self, proposition, geste, message_id) -> dict:
        s = self.service
        return {"id": f"web-{uuid.uuid4().hex}", "from": {"id": s._approbateur},
                "message": {"chat": {"id": s._chat}, "message_id": message_id},
                "data": f"{geste}:{proposition['nonce']}"}

    def set_allocated(self, amount) -> tuple:
        """PROFILE › CAPITAL AND RISK (capital profile mandate, lot 1): the allocated capital, a positive amount,
        written to `profile.json` and nowhere else — no order, no plan, no size reads it."""
        from openinterests.account import profile
        try:
            doc = profile.write_profile(self.service._momentum, "" if amount is None else amount,
                                        at_ms=int(self.clock() * 1000))
        except ValueError:
            return 400, {"ok": False, "say": "Positive amount only"}
        except OSError:
            return _not_saved()
        return 200, {"ok": True, **doc}

    def set_risk(self, mode, value) -> tuple:
        """THE MAX RISK PER TRADE (Vincent, 2026-10-12): `usd` a positive amount, `pct` within (0, 100] of the
        allocated capital — written to `profile.json`; the next quote reads it."""
        from openinterests.account import profile
        try:
            doc = profile.write_risk(self.service._momentum, str(mode or ""), "" if value is None else value,
                                     at_ms=int(self.clock() * 1000))
        except ValueError:
            return 400, {"ok": False, "say": "$ amount, or % up to 100"}
        except OSError:
            return _not_saved()
        return 200, {"ok": True, **doc}

    def set_drawdown(self, value) -> tuple:
        """THE TOLERATED DRAWDOWN (Portfolio mandate rev. 3 §1.5): a percentage within (0, 100] of the trading capital,
        written to `profile.json`; the next quote reads it."""
        from openinterests.account import profile
        try:
            doc = profile.write_max_drawdown(self.service._momentum, "" if value is None else value,
                                             at_ms=int(self.clock() * 1000))
        except ValueError:
            return 400, {"ok": False, "say": "% up to 100"}
        except OSError:
            return _not_saved()
        return 200, {"ok": True, **doc}

    def set_style(self, value) -> tuple:
        """PORTFOLIO › RISK, THE STYLE (epic-pre-order-review S5, PO-REQ-82): « swing » or « intraday », written to
        `profile.json`; the next review reads it (`preorder.account`, `horizon.read`, G1). No order, size or limit
        reads it."""
        from openinterests.account import profile
        try:
            doc = profile.write_style(self.service._momentum, value, at_ms=int(self.clock() * 1000))
        except ValueError:
            return 400, {"ok": False, "say": "Swing or Intraday"}
        except OSError:
            return _not_saved()
        return 200, {"ok": True, profile.STYLE: doc[profile.STYLE]}

    def set_limit(self, which, value) -> tuple:
        """PORTFOLIO › RISK, A DAY LIMIT (epic-spotting-notifications, S3): the daily loss limit (% of the trading
        capital) or trades per day, set or turned off (`value` empty), appended dated to `profile.json`; a lower one
        applies at once, a higher one from 00:00 UTC (`spotting.limits`). Nothing else reads it but spotting."""
        from openinterests.account import profile
        try:
            doc = profile.write_limit(self.service._momentum, str(which or ""), value, at_ms=int(self.clock() * 1000))
        except ValueError as exc:
            if str(exc) == profile.NO_CAPITAL:
                return 400, {"ok": False, "say": profile.NO_CAPITAL}
            return 400, {"ok": False, "say": "% up to 100" if which == "day_loss" else "Whole number"}
        except OSError:
            return _not_saved()
        return 200, {"ok": True, **{k: v for k, v in doc.items() if k == "spotting"}}

    def set_notifications(self, body) -> tuple:
        """PROFILE › NOTIFICATIONS (Notifications framing, rev 2.1): when the opportunity recaps leave — written to
        `profile.json` and nowhere else; no order, card or alert reads it, no strategy's activation either."""
        from openinterests.ideas import recaps
        try:
            doc = recaps.write(self.service._momentum, body if isinstance(body, dict) else {},
                               at_ms=int(self.clock() * 1000))
        except OSError:
            return _not_saved()
        except (ValueError, TypeError) as exc:
            return 400, {"ok": False, "say": str(exc)}
        return 200, {"ok": True, **doc, "summary": recaps.summary(doc)}

    def set_alerts(self, body) -> tuple:
        """NOTIFICATIONS › WATCHLIST ALERTS (epic-spotting-notifications, story 7.4, SP-REQ-51): On or Off in one tap,
        `spotting.on` written to the request's own account; refused while no chat is linked (the switch is disabled
        then) or without a boolean. No order, card or approval reads it: the hourly run and the counters job only."""
        from openinterests.spotting import link
        #: « TRADE ALERTS », THE SWITCH UNDER IT (framing 114-trade-alerts): `{"trades": …}`, one switch a request
        body = body if isinstance(body, dict) and len(body) == 1 else {}
        key = "trades" if "trades" in body else "on"
        on = body.get(key)
        if not isinstance(on, bool) or not account_files.named():
            return 400, {"ok": False, "say": "Not saved"}
        root, address = self.service._momentum, account_files.named()
        try:
            got = (link.set_trades(root, on, address=address) if key == "trades" else
                   link.set_on(root, on, at_ms=int(self.clock() * 1000), address=address))
        except OSError:
            return _not_saved()
        if got is None:
            return 409, {"ok": False, "say": "Not saved"}
        return 200, {"ok": True, "on": got[key]}

    def set_columns(self, body) -> tuple:
        """MARKETS' COLUMNS (manual trade process mandate, revision 6, §0quinquies.5): the user's configuration,
        written to `profile.json` and nowhere else — no order, card or strategy reads it."""
        from openinterests.app import columns
        try:
            doc = columns.save(self.service._momentum, body if isinstance(body, dict) else {},
                               at_ms=int(self.clock() * 1000))
        except columns.Stale:
            return 409, {"ok": False, "say": "Not saved", "stale": True, **columns.load(self.service._momentum)}
        except OSError:
            return _not_saved()
        except (ValueError, TypeError) as exc:
            return 400, {"ok": False, "say": str(exc)}
        return 200, {"ok": True, **doc}

    def set_scope(self, body) -> tuple:
        """MARKETS' GLOBAL FILTERS (lot L1): the scope — timeframe, asset types, criteria —, written to `profile.json`
        beside the columns and nowhere else; refused when built on an older version (409, the setting kept returned)."""
        from openinterests.app import columns
        try:
            doc = columns.save_scope(self.service._momentum, body if isinstance(body, dict) else {},
                                     at_ms=int(self.clock() * 1000))
        except columns.Stale:
            return 409, {"ok": False, "say": "Not saved", "stale": True, **columns.load(self.service._momentum)}
        except OSError:
            return _not_saved()
        except (ValueError, TypeError) as exc:
            return 400, {"ok": False, "say": str(exc)}
        return 200, {"ok": True, **doc}

    def press(self, plan_id, gesture, *, quote_at=None, value=None, shown=None) -> dict:
        """One press, as on the Telegram card; the page's new state with it. A Confirm names the figures the
        page showed (`quote_at`): others shown since are shown here first (review 2026-10-12)."""
        from openinterests.execution import testnet as tn
        from openinterests.orders import sizing
        if gesture == AGAIN_GESTURE:
            return self.again(plan_id)
        if gesture == "confirm":
            #: A MANUAL TRADE'S ASSISTED PRICE OLDER THAN ITS UNIT'S LAST CLOSE: Confirm gives the preparation back to be
            #: recomputed (§1.3: until Confirm, frozen after it)
            late = self._stale_manual(plan_id)
            if late:
                coin = late[0]
                self.cancel_asset(coin)
                return {"ok": False, "say": f"Updated at the {late[1]} close", "stale": True, "state": self.asset(coin)}
        if gesture in CLOSE_GESTURES:
            return self.close(plan_id, gesture)
        if gesture in MOVE_GESTURES:
            return self.move(plan_id, gesture, value, shown=shown)
        if gesture == CANCEL_GESTURE:
            return self.cancel(plan_id)
        if gesture == DISMISS_GESTURE:
            return self.dismiss(plan_id)
        if gesture == "entry_choose":
            return self.choose(plan_id, value)
        if gesture in ENTRY_GESTURES:
            return self.entry(plan_id, gesture, value)
        if gesture not in GESTURES:
            return {"ok": False, "say": "Unknown action."}
        f = self._plan(plan_id)
        quiet = self._blind if f is not None and f.get("is_manual") else self._muted
        #: AN ENTRY CHOSEN AT THE TRADE IS PROPOSED THE SAME WAY (Builder cadrage 42): its sheet, under a new number
        #: unless the proposal open states it already
        if f is not None and (f.get("wait") or f.get("limit_order") or f.get("entry_chosen") or f.get("is_manual")) \
                and gesture == "approve" and f["execution"]["state"] != "declared":
            #: A WAIT'S FIRST APPROVE PROPOSES IT (M3, lot P4), its card opened in place, silently
            with self.service._verrou, quiet():
                proposition, why = self._wait_proposal(f)
            if proposition is None:
                return {"ok": False, "say": why, "state": self.state(plan_id)}
            f = self._plan(plan_id)
        proposition = self._proposal(f) if f else None
        if proposition is None:
            return {"ok": False, "say": "This plan has nothing to decide."}
        from openinterests.execution.l4.rendering import est_testnet
        if not est_testnet(proposition):
            #: MAINNET IS OUT OF THIS MANDATE, and a recommendation sends nothing.
            return {"ok": False, "say": "Recommendation only: no order can be sent from here."}
        with self.service._verrou, quiet() as muted:
            card = self._card(proposition, muted)
            if card is None:
                return {"ok": False, "say": "The Telegram card could not be opened; nothing "
                                            "was decided.", "state": self.state(plan_id)}
            self.service.web_quote = (proposition["intention_id"], quote_at) if gesture == "confirm" else None
            try:
                verdict = self.service.repondeur.repondre(
                    self._appui(proposition, GESTURES[gesture], card))
            finally:
                self.service.web_quote = None
        say = muted.answers[-1] if muted.answers else verdict.get("reponse", "")
        log.info("web %s on %s: %s", gesture, plan_id, verdict.get("verdict"))
        from openinterests.execution.l4.approval_click import REFUSE
        return {"ok": verdict.get("verdict") != REFUSE, "verdict": verdict.get("verdict"),
                "say": say, "state": self.state(plan_id)}


# -- the HTTP side ----------------------------------------------------------------------

def _handler(desk: Desk):
    class API(BaseHTTPRequestHandler):
        server_version = "oi-web-decide"

        def log_message(self, fmt, *args):            # quiet: no request lines in the journal
            return

        def _serve(self, method: str, run):
            """EACH REQUEST NAMES ITS ACCOUNT, ITS FILES WITH IT, BEFORE ANYTHING IS READ (plan A2, lots L1–L3): the
            one seam (`openinterests.account.request.ask`) — the configured account in « single » mode, the session's in
            « session » mode, never an address the page sends —, or the route refused: a route the table does not name,
            not found; an account's route without an account, 401; a trader's route asked by another account, 403."""
            from openinterests.account import request
            path = urlparse(self.path).path
            kind = ROUTES.get((method, path))
            if kind is None:
                return self._send(404, {"say": "Not found."})
            who, refused = request.ask(self.headers, desk.service._momentum, kind)
            if (refused is None and path in SIGNED_ROUTES and desk.trading is None
                    and not request.is_trader(who, desk.service._momentum)):
                refused = 403
            if refused is not None:
                say = "Not signed in." if refused == 401 else "Not available for this account."
                if path in (ASSET_PAGE_PATH, RISK_PAGE_PATH, ACCOUNT_PAGE_PATH):
                    #: FOR WANT OF A SESSION, THE PAGE'S FRAME AND THE CONNECT WINDOW (plan A5, lot L4; mockup 22)
                    from openinterests.account.routes import refused_page
                    from . import ui
                    return self._html(refused, ui.connect_page() if refused == 401 else refused_page(refused, say))
                return self._send(refused, {"say": say})
            with account_files.serving(who), self._whose(path, who):
                return run()

        @contextmanager
        def _whose(self, path, who):
            """A PAGE'S READS BY WHO ASKS (framing 67, « Recommandation » 2 and 3): a VISITOR'S (no session) with the reads
            kept warm (`budget.warming`), VIEW_ROOM short of the pages' share — the signed sessions keep that room —; a
            SIGNED SESSION'S on an asset's page says it is open (`PRESENT_ROUTES`)."""
            from openinterests.orders import budget
            if who is not None and path in PRESENT_ROUTES and getattr(desk, "trading", None) is not None:
                desk.trading.budget.present()
            with budget.warming() if who is None and path in PAGE_ROUTES else nullcontext():
                yield

        def do_GET(self):
            with self._page():
                return self._serve("GET", self._get)

        def do_POST(self):
            with self._page():
                return self._serve("POST", self._pressed)

        @contextmanager
        def _page(self):
            """A REQUEST'S READS ARE ITS PAGE'S, counted (plan A3, lot 4a); a press's keep their own scope, uncounted. A
            PAGE'S ROUTE READS WITHIN THE PAGES' SHARE (`orders.budget.background`; O1): its view, its ticket, its prices
            kept warm — and what it starts in the background, in its context."""
            from openinterests.orders import budget
            scope = getattr(desk.service, "page_reads", None)
            with scope("page") if scope else nullcontext(), budget.background(urlparse(self.path).path in PAGE_ROUTES):
                yield

        def _send(self, code, body):
            data = json.dumps(body).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def _body(self) -> dict:
            n = int(self.headers.get("Content-Length") or 0)
            #: A VIEW'S OR THE BANNER'S READS OF THE ACCOUNT, AS ITS BROWSER GOT THEM (lot L5): its orders, its fills; the
            #: review's candles
            if n <= 0 or n > (1 << 20 if urlparse(self.path).path in (ASSET_VIEW_PATH, NOSTOP_PATH, REVIEW_PATH) else 4096):
                return {}
            try:
                got = json.loads(self.rfile.read(n))
            except ValueError:
                return {}
            return got if isinstance(got, dict) else {}

        def _render_page(self, q, key, profiling) -> tuple:
            """`(status, the kept page or None)`: THE PAGE FOR NOBODY RENDERED WITHIN THIS REQUEST'S PAGE_WAIT_S — admitted
            (PAGE_ADMIT), else answered at once; its priming, its follow of the same page in flight, its duty pause, its
            turn (`_PAGE_ONE`, PAGE_LINE waiting) and the press lock each within what remains of it; past it the kept bytes
            else None (« Busy »). The turn is never held by a pause nor past the press lock's wait."""
            timing = (q.get("timing") or [""])[0] == "1"
            deadline = time.monotonic() + PAGE_WAIT_S

            def left() -> float:
                return max(0.0, deadline - time.monotonic())
            #: A RENDER'S PAUSE LONGER THAN THE WAIT ANSWERS FIRST (Codex adversarial review of 28f3b332): before any
            #: admission, priming or follow — the same rule as before the turn (kept below for the race)
            if desk.__dict__.get("_next_render", 0.0) - _duty_clock() >= left():
                return 200, _kept_page(desk, key)
            if not _PAGE_ADMITTED.acquire(blocking=False):
                return 200, _kept_page(desk, key)
            #: A PRIMING STILL RUNNING WHEN THE REQUEST ENDS KEEPS ITS ADMISSION UNTIL IT ENDS: the bound counts it
            hand, admitted = threading.Lock(), {"handed": False, "primed": False}

            def release_unless_handed():
                #: HANDED (its priming still running when it answered): the priming releases it, exactly once
                with hand:
                    return not admitted["handed"]
            try:
                lead, mine = _leader(desk, key, not profiling)
                if lead is not None:
                    #: THE SAME PAGE RENDERING FOR ANOTHER REQUEST: its bytes once kept, within what remains
                    lead.wait(left())
                    return 200, _kept_page(desk, key)
                try:
                    with (laps() if timing else nullcontext({})) as got, account_files.common():
                        t0 = time.perf_counter()
                        #: ITS PRIMING (network) BOUNDED BY WHAT REMAINS: slower, the request answered, the priming going
                        #: on with this admission until it ends
                        import contextvars

                        def prime():
                            try:
                                desk.prime_display(desk.coin_of((q.get("slug") or [""])[0]))
                            finally:
                                with hand:
                                    admitted["primed"] = True
                                    give = admitted["handed"]
                                if give:
                                    _PAGE_ADMITTED.release()
                        done = threading.Thread(target=contextvars.copy_context().run, args=(prime,), daemon=True)
                        with _lap("testnet_prime"):
                            done.start()
                            done.join(left())
                        with hand:
                            if not admitted["primed"]:
                                admitted["handed"] = True
                                return 200, _kept_page(desk, key)
                        with _PAGES_LOCK:
                            room = _PAGE_WAITING[0] < PAGE_LINE
                            _PAGE_WAITING[0] += room
                        turn = False
                        try:
                            with _lap("render_wait"):
                                while room:
                                    #: THE LAST RENDER'S PAUSE WAITED HERE, NEVER HOLDING THE TURN
                                    pause = desk.__dict__.get("_next_render", 0.0) - _duty_clock()
                                    if pause >= left():
                                        break
                                    if pause > 0:
                                        time.sleep(pause)
                                    turn = _PAGE_ONE.acquire(timeout=left())
                                    if turn and desk.__dict__.get("_next_render", 0.0) > _duty_clock():
                                        _PAGE_ONE.release()             # a render ended meanwhile: its pause first
                                        turn = False
                                        continue
                                    break
                        finally:
                            if room:
                                with _PAGES_LOCK:
                                    _PAGE_WAITING[0] -= 1
                        if not turn:
                            return 200, _kept_page(desk, key)
                        try:
                            kept = None if profiling else _kept_page(desk, key)      # rendered while it waited
                            if kept is not None:
                                return 200, kept
                            #: THE PRESS LOCK WITHIN WHAT REMAINS (Codex adversarial review of 166c61ca: a close or a
                            #: modification holding it kept the turn without end): past it, the turn released
                            with _lap("lock_wait"):
                                if not desk.service._verrou.acquire(timeout=left()):
                                    return 200, _kept_page(desk, key)
                            began = _duty_clock()                       # the render's own time, never the lock's
                            try:
                                *_, visit = key
                                page = lambda: desk.asset_page(
                                    (q.get("slug") or [""])[0], (q.get("from") or [None])[0],
                                    (q.get("trade") or [None])[0], (q.get("idea") or [None])[0],
                                    (q.get("closed") or [None])[0], **({"visit": visit} if visit else {}))
                                #: `profile=1` writes this page's costliest functions to the service's journal
                                #: ITS MARKET READS THE ONES ITS PRIMING KEPT, AT ANY AGE (`Desk._prime`, nobody's page)
                                kept_display = getattr(desk.service, "display_kept", None)
                                with _lap("page"), kept_display() if kept_display else nullcontext():
                                    text = (_profiled(f"asset page {(q.get('slug') or [''])[0]}", page)
                                            if profiling else page())
                            finally:
                                desk.service._verrou.release()
                                ended = _duty_clock()
                                desk.__dict__["_next_render"] = ended + (ended - began) * PAGE_PAUSE
                            if text is None:
                                return 404, None
                            from openinterests.app import policy
                            kept = [_page_now(), text, policy.strict(text, desk.trading and desk.trading.signer), None]
                            _keep_page(desk, key, kept)
                            return 200, kept
                        finally:
                            _PAGE_ONE.release()
                            if timing:
                                got["total"] = round((time.perf_counter() - t0) * 1000, 1)
                                log.info("timing asset page %s: %s", (q.get("slug") or [""])[0], json.dumps(got))
                finally:
                    if mine is not None:
                        _led(desk, key, mine)
            finally:
                if release_unless_handed():
                    _PAGE_ADMITTED.release()

        def _kept_html(self, kept: list):
            """A KEPT ASSET PAGE (`_kept_page`): its policy as made with it; its gzip, made once, to a client that
            accepts it (the dashboard passes `Accept-Encoding` on and relays it as it is)."""
            zipped = "gzip" in (self.headers.get("Accept-Encoding") or "")
            data = _page_gzip(kept) if zipped else kept[1].encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Security-Policy", kept[2])
            if zipped:
                self.send_header("Content-Encoding", "gzip")
                self.send_header("Vary", "Accept-Encoding")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def _html(self, code, text, signs=False):
            data = text.encode()
            self.send_response(code)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            if signs:
                #: A PAGE THAT CARRIES THE SIGNER (trading plan, lot L6): its policy enforced, its inline scripts ours
                from openinterests.app import policy
                self.send_header("Content-Security-Policy", policy.strict(text, desk.trading and desk.trading.signer))
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def _account(self, path, body=None):
            """The sign-in's routes (plan A5, lot L1; `openinterests.account.routes`)."""
            from openinterests.account import request, routes
            self._reply(*routes.answer(path, self.headers, body or {}, desk.signin,
                                       request.store(desk.service._momentum), limits=desk.limits,
                                       peer=self.client_address[0]))

        def _orders(self, method, url, body=None):
            """SIGNED TRADING (trading plan, lots L1, L2; `openinterests.orders.relay`): in « session » mode, configured;
            its POSTs from our own pages only, as the sign-in's."""
            from openinterests.account import request, routes
            q = parse_qs(url.query)
            if request.mode() != request.SESSION or desk.trading is None or desk.signin is None:
                return self._reply(409, {"say": "Not available."}, [])
            if method == "POST" and url.path != ORDER_REGISTER_PATH and not routes._ours(self.headers, desk.signin.uri):
                return self._reply(403, {"say": "Refused."}, [])
            status, out, more = desk.trading.answer(method, url.path, q, body or {}, self.headers,
                                                    request.store(desk.service._momentum))
            #: THE ACCOUNT'S LINES SAY WHOSE THEY ARE (framing 107): a page drawn for another draws none of them
            if url.path == NOSTOP_PATH:
                out = dict(out, who=account_files.named())
            return self._reply(status, out, more)

        def _reply(self, status, out, headers):
            data = b"" if out is None else json.dumps(out).encode()
            self.send_response(status)
            for k, v in [("Cache-Control", "no-store"), *headers, *([("Content-Type", "application/json")] if data else [])]:
                self.send_header(k, v)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def _get(self):
            url = urlparse(self.path)
            if url.path == ME_PATH:
                return self._account(url.path)
            if url.path in ORDER_GETS:
                return self._orders("GET", url)
            if url.path == PAGES_PATH:
                #: VOUCHED FOR IN « SESSION » MODE ONLY (Codex adversarial review of aa3c993d): a desk left in « single »
                #: mode beside a « session » dashboard would answer everyone; else, this request's account is the one
                #: the minute's account pages are rendered for
                from openinterests.account import request
                if request.mode() != request.SESSION:
                    return self._send(409, {"say": "Not in session mode."})
                self.send_response(204)
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                return None
            if url.path == ASSET_PAGE_PATH:
                q = parse_qs(url.query)
                #: `profile=1` FROM THIS MACHINE ONLY (the public door's review, 2026-11-24: real Caddy 2.8.4 let
                #: `…&profile=1&x=;` and `…&x=%zz` through its matcher): from anyone else, ignored — rendered as ever
                profiling = (q.get("profile") or [""])[0] == "1" and from_machine(self.client_address[0], self.headers)
                key = _page_key(desk, q)
                if key is None:
                    return self._html(404, "<!doctype html><title>Not found</title><p>Not found.")
                kept = None if profiling else _kept_page(desk, key)
                if kept is None and not from_machine(self.client_address[0], self.headers):
                    #: A RENDER ASKED, COUNTED PER ADDRESS (`limits.RENDERS`), before any place in the line: past its
                    #: share, « Busy » as the line answers — the kept bytes never count, this machine's requests neither
                    from openinterests.account import limits
                    try:
                        desk.renders.take(limits.client_of(self.client_address[0], self.headers))
                    except limits.Limited:
                        return self._html(503, BUSY_PAGE)
                if kept is None:
                    try:
                        status, kept = self._render_page(q, key, profiling)
                    except Exception as exc:                    # noqa: BLE001
                        log.exception("web asset page %s", url.query)
                        return self._html(500, f"<!doctype html><title>Unavailable</title><p>Unavailable ({type(exc).__name__}).")
                    if status == 404:
                        return self._html(404, "<!doctype html><title>Not found</title><p>Not found.")
                    if kept is None:
                        return self._html(503, BUSY_PAGE)
                return self._kept_html(kept)
            if url.path == RISK_PAGE_PATH:
                which = (parse_qs(url.query).get("which") or [""])[0]
                try:
                    text = desk.risk_page(which)
                except Exception as exc:                    # noqa: BLE001
                    log.exception("web risk page %s", url.query)
                    return self._html(500, f"<!doctype html><title>Unavailable</title><p>Unavailable ({type(exc).__name__}).")
                return self._html(200, text, signs=which == "settings")
            if url.path == ACCOUNT_PAGE_PATH:
                from . import pages
                q = parse_qs(url.query)
                try:
                    return self._html(*pages.account_page(
                        Path(desk.service._momentum), (q.get("which") or [""])[0], trade=(q.get("trade") or [""])[0],
                        address=account_files.asking(desk.service._momentum), now_ms=int(desk.clock() * 1000),
                        trading=desk.trading))
                except Exception as exc:                    # noqa: BLE001
                    log.exception("web account page %s", url.query)
                    return self._html(500, f"<!doctype html><title>Unavailable</title><p>Unavailable ({type(exc).__name__}).")
            if url.path == PART_PATH:
                from . import pages
                try:
                    return self._send(200, pages.account_part(Path(desk.service._momentum), desk.service._approval_dir))
                except Exception as exc:                    # noqa: BLE001 — the page keeps its common state
                    log.exception("web account part")
                    return self._send(500, {"say": f"Unreadable ({type(exc).__name__})."})
            if url.path == STEPS_PATH:
                from openinterests.account import profile
                return self._send(200, {"ok": True, "steps": profile.risk_steps(Path(desk.service._momentum))})
            if url.path == WARM_PATH:
                #: THE PAGES KEEP THE PRICES WARM WHILE BROWSED: a background read at most every few seconds
                coin = (parse_qs(url.query).get("coin") or [""])[0]
                #: ANYONE MAY ASK IT (security review of 98d60ec6): a market of the latest capture only — any other value
                #: is no coin, never a read nor a cache entry of its own
                coin = coin if coin and desk.listed(coin) else ""
                desk.warm(coin.split(":", 1)[0] if ":" in coin else None, coin=coin or None)
                self.send_response(204)
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                return None
            #: MARKETS' SETTING AS KEPT (Vincent, 2026-11-09: a column changed, back from an asset, shown as before): a
            #: page served before a save asks it at its opening and adopts it when newer
            if url.path == COLUMNS_PATH:
                from openinterests.app import columns
                return self._send(200, {"ok": True, **columns.load(desk.service._momentum)})
            #: THE GREEN DOT ON « PORTFOLIO » (history report S5): the account's own, a visitor refused (401)
            if url.path == HISTORY_DOT_PATH:
                return self._send(*desk.history_dot())
            #: THE ACCOUNT'S WATCHLIST, FOR THE HOME (framing 90, lots 2 and 4): its own, a visitor refused (401)
            if url.path == WATCHLIST_PATH:
                return self._send(200, {"ok": True, **_watchlist(Path(desk.service._momentum))})
            if url.path == asset_page_facts_path():
                return self._send(200, desk.markets_facts())
            if url.path == PANE_PATH:
                q = parse_qs(url.query)
                try:
                    with desk.service.display_reads():
                        return self._send(200, desk.asset_pane((q.get("coin") or [None])[0], (q.get("p") or [None])[0]))
                except Exception:                                   # noqa: BLE001 — the curve stays empty
                    log.exception("web asset series %s", url.query)
                    return self._send(500, {"oi": []})
            if url.path == HOME_OI_PATH:
                try:
                    return self._send(200, desk.home_oi((parse_qs(url.query).get("w") or [None])[0]))
                except Exception:                                   # noqa: BLE001 — the chart stays empty
                    log.exception("web home open interest %s", url.query)
                    return self._send(500, {})
            if url.path in (HOME_PART_PATH, HOME_MARKETS_PATH):
                try:
                    if url.path == HOME_PART_PATH:
                        return self._send(200, desk.home_part())
                    return self._send(200, desk.home_markets((parse_qs(url.query).get("tf") or [None])[0]))
                except Exception:                                   # noqa: BLE001 — the page keeps the product's setting
                    log.exception("web home part %s", url.path)
                    return self._send(500, {})
            if url.path == SERIES_PATH:
                q = parse_qs(url.query)
                try:
                    return self._send(200, desk.asset_series((q.get("coin") or [None])[0], (q.get("u") or [None])[0],
                                                             (q.get("start") or [None])[0]))
                except Exception:                                   # noqa: BLE001 — the panes stay empty
                    log.exception("web asset panes %s", url.query)
                    return self._send(500, {"oi": []})
            if url.path == LEVELS_PATH:
                try:
                    return self._send(200, desk.asset_levels((parse_qs(url.query).get("coin") or [None])[0]))
                except Exception:                                   # noqa: BLE001 — « Not available »
                    log.exception("web asset levels %s", url.query)
                    return self._send(500, {"state": "na"})
            if url.path == ASSET_VIEW_PATH:
                return self._view(url)
            if url.path == ASSET_PATH:
                coin = (parse_qs(url.query).get("coin") or [""])[0]
                try:
                    with desk.lock():
                        return self._send(200, desk.asset(coin))
                except Exception as exc:                    # noqa: BLE001
                    log.exception("web asset %s", coin)
                    return self._send(500, {"say": f"State unreadable ({type(exc).__name__})."})
            if url.path != STATE_PATH:
                return self._send(404, {"say": "Not found."})
            plan = (parse_qs(url.query).get("plan") or [""])[0]
            try:
                with desk.service._verrou:
                    state = desk.state(plan)
            except Exception as exc:                        # noqa: BLE001
                log.exception("web state %s", plan)
                return self._send(500, {"say": f"State unreadable ({type(exc).__name__})."})
            return self._send(200, state)

        def _view(self, url, reads=None):
            """AN ASSET'S VIEW (`Desk.shown_view`): a beta account's drawn from the reads its page gives (POST, lot L5) —
            a read not its session's refused (400)."""
            from openinterests.orders import budget
            q = parse_qs(url.query)
            coin = (q.get("coin") or [""])[0]
            try:
                #: ITS PHASES TIMED, ONE LINE (the Testnet rehearsal of 2026-11-18: 0.8–1.3 s after each gesture's
                #: end): the display's priming, the wait for the press lock, the view, a signed account's reads
                from openinterests.orders.relay import Clock
                trading = getattr(desk, "trading", None)
                #: THE VIEW AFTER A GESTURE (`after`, `ui.LIVE_JS`'s `oiFreshView`; Fable's decision of 2026-11-24 —
                #: journey of 38d64a11: 655 ms of priming, 728 ms of ideas before « Closed »): no server work of its own
                #: — nothing primed, the market's last read served at any age (`display_kept`), no ideas; its account's
                #: figures its page's reads made after the gesture, as ever
                after = "after" in q
                with trading.timed() if trading is not None else nullcontext(Clock()) as clock, laps() as lap:
                    start = time.perf_counter()
                    if not after:
                        desk.prime_display(coin)
                    clock.add("prime", start)
                    start = time.perf_counter()
                    with desk.lock():
                        clock.add("lock", start)
                        #: PROFILED ON DEMAND (2026-11-04: where an asset's view spends its time, on the VPS
                        #: itself): `profile=1` writes this request's costliest functions to the service's journal
                        kept = {"closed": (q.get("closed") or [None])[0], "trade": (q.get("trade") or [None])[0],
                                #: THE IDEA THE PAGE WAS OPENED FROM, its first view's too (Vincent, 2026-11-21): a
                                #: blank ticket on its side, Data on its unit
                                "idea": (q.get("idea") or [None])[0] or None}
                        #: THE PAGE'S IDEAS, asked with its idea (Strategies › Ideas mandate §5.2)
                        if "ideas" in q and not after:
                            kept.update(ideas=True, listing="list" in q)
                        #: FROM THIS MACHINE ONLY, as the asset page's (amendment 3.7: any fresh key signs in)
                        if (q.get("profile") or [""])[0] == "1" and from_machine(self.client_address[0], self.headers):
                            return self._send(200, _profiled(f"asset view {coin}",
                                                             lambda: desk.shown_view(coin, reads=reads, **kept)))
                        start = time.perf_counter()
                        kept_display = getattr(desk.service, "display_kept", None) if after else None
                        #: THE ALERT THE PAGE WAS OPENED FROM (`?spot=`, story 7.3): its event card, by the event's id
                        with budget.yields() as yielded, kept_display() if kept_display else nullcontext(), \
                                spot_link((q.get("spot") or [None])[0]):
                            out = desk.shown_view(coin, reads=reads, held="held" in q, **kept)
                        clock.add("view", start)
                        #: DRAWN AROUND A READ REFUSED FOR WANT OF THE PAGES' SHARE (framing 67, « États »: a cold
                        #: ticket's market read, « could not be read », nothing asked again): the view as drawn, and the
                        #: wait — its page asks it again then; a round naming its browser's reads goes on
                        if yielded[0] and "reads" not in out:
                            out = dict(out, wait=yielded[0])
                log.info("asset view timing %s %s | laps %s", coin, clock.line(),
                         " ".join(f"{k}={v:.0f}" for k, v in lap.items()))
                return self._send(200, out)
            except NotShown:
                return self._send(400, {"say": "Refused."})
            except budget.Yielded as busy:
                #: ITS READ NOT MADE, THE PAGES' SHARE SPENT (Testnet, 2026-11-20: said « State unreadable », 500, five
                #: times in 7 s, the ticket left blurred): the page waits the seconds said and asks again
                log.info("web asset view %s: %s", coin, busy)
                return self._send(503, {"say": str(busy), "wait": busy.seconds})
            except Exception as exc:                    # noqa: BLE001
                log.exception("web asset view %s", coin)
                return self._send(500, {"say": f"State unreadable ({type(exc).__name__})."})

        def _pressed(self):
            #: ONE PRESS, ITS READS SHARED (Vincent's phone, 2026-11-03: Review order made 24 Testnet reads): each
            #: answer read afresh once while the press lasts
            import contextlib
            #: A PLAN CHANGE IS A DISPLAY (2026-11-04: 0.36–0.76 s, Testnet read afresh under the press lock): it keeps the
            #: draft and shows the block — nothing sent; the press verifies the figures again (§0septies.2)
            if urlparse(self.path).path in (PREPARE_PATH, ASSET_VIEW_PATH, TOOL_PATH, REVIEW_PATH, SPOTTING_FILL_PATH,
                                            *ACCOUNT_POSTS):
                return self._post()
            scope = getattr(desk.service, "press_reads", None)
            with (scope() if scope else contextlib.nullcontext()):
                return self._post()

        def _post(self):
            url = urlparse(self.path)
            if url.path == ORDER_REGISTER_PATH:
                #: THE SIGNER'S OWN POST (security review 2026-11-18, I3): a simple request from its origin, with the
                #: session's cookie — its origin, its site and the account checked by the relay (`Trading._register`)
                return self._orders("POST", url, self._body())
            if self.headers.get(HEADER) != "1":
                return self._send(403, {"say": "Refused."})
            body = self._body()
            if url.path in ACCOUNT_POSTS:
                return self._account(url.path, body)
            if url.path in ORDER_POSTS:
                return self._orders("POST", url, body)
            if url.path == ASSET_VIEW_PATH:
                return self._view(url, body.get("reads"))
            if url.path == ALLOCATED_PATH:
                return self._send(*desk.set_allocated(body.get("amount")))
            if url.path == RISK_PATH:
                return self._send(*desk.set_risk(body.get("mode"), body.get("value")))
            if url.path == DRAWDOWN_PATH:
                return self._send(*desk.set_drawdown(body.get("value")))
            if url.path == LIMITS_PATH:
                return self._send(*desk.set_limit(body.get("which"), body.get("value")))
            if url.path == STYLE_PATH:
                return self._send(*desk.set_style(body.get("value")))
            if url.path == NOTIFICATIONS_PATH:
                return self._send(*desk.set_notifications(body))
            if url.path == ALERTS_PATH:
                return self._send(*desk.set_alerts(body))
            if url.path == COLUMNS_PATH:
                return self._send(*desk.set_columns(body))
            if url.path == SCOPE_PATH:
                return self._send(*desk.set_scope(body))
            if url.path == WATCHLIST_PATH:
                return self._send(*desk.set_watchlist(body))
            if url.path == USAGE_PATH:
                return self._send(*desk.count_usage(body))
            if url.path == HISTORY_NAME_PATH:
                return self._send(*desk.set_history_name(body))
            if url.path == HISTORY_DOT_PATH:
                return self._send(*desk.history_dot(body if isinstance(body, dict) else {}))
            if url.path == PLACE_ASSET_PATH:
                return self._send(200, desk.place(body.get("coin"), body.get("quote")))
            if url.path == APPROVE_ASSET_PATH:
                return self._send(200, desk.approve_asset(body.get("coin")))
            if url.path == CANCEL_ASSET_PATH:
                return self._send(200, desk.cancel_asset(body.get("coin")))
            if url.path in (MODIFY_PREVIEW_PATH, MODIFY_ORDER_PATH, MODIFY_STATUS_PATH):
                plan, key, value = str(body.get("plan") or ""), str(body.get("key") or ""), body.get("value")
                with desk.service._verrou:
                    if url.path == MODIFY_PREVIEW_PATH:
                        return self._send(200, desk.modify_preview(plan, key, value))
                    if url.path == MODIFY_ORDER_PATH:
                        return self._send(200, desk.modify_order(plan, key, value))
                    return self._send(200, desk.modify_status(plan, str(body.get("request") or "")))
            if url.path == MOVE_STATUS_PATH:
                return self._send(200, desk.move_status(str(body.get("plan") or ""), str(body.get("request") or "")))
            if url.path == TOOL_PATH:
                from openinterests.orders import budget
                #: A PAGE'S READ, AS THE TICKET'S (`_page`, O1): within the pages' share, nothing written
                coin = body.get("coin") if isinstance(body.get("coin"), str) else None
                desk.prime_display(coin)
                try:
                    with budget.yields():
                        return self._send(200, desk.tool_size(coin, body))
                except budget.Yielded as busy:
                    return self._send(200, {"ok": False, "say": str(busy), "wait": PREPARE_WAIT_S})
            if url.path == LEAVE_PATH:
                with desk.lock():
                    return self._send(200, desk.leave(body.get("coin"), body.get("base")))
            if url.path == REVIEW_PATH:
                #: UNDER NO LOCK OF THE DESK (AD-43): a press during a review completes; a review that fails is said
                #: apart, the ticket and « Place order » as they are
                try:
                    return self._send(*desk.review(body.get("coin"), body))
                except account_files.NoAccount:
                    log.error("web review %s: no account named", body.get("coin"))
                    return self._send(403, {"say": "Not available for this account."})
                except Exception as exc:                    # noqa: BLE001
                    log.exception("web review %s", body.get("coin"))
                    return self._send(500, {"say": f"Review unavailable ({type(exc).__name__})."})
            if url.path == SPOTTING_FILL_PATH:
                from openinterests.orders import budget
                #: THE TICKET'S SAVE, AS « PREPARE »'S (spotting story 7.3, AD-16): its reads a page's, under the press lock;
                #: never an order
                coin = body.get("coin") if isinstance(body.get("coin"), str) else None
                desk.prime_display(coin)
                try:
                    #: THE DESK'S LOCK TAKEN INSIDE (`Desk.spotting_fill`), AFTER ITS ONE READ OF HYPERLIQUID
                    with budget.yields(), spot_link(body.get("spot")):
                        return self._send(*desk.spotting_fill(coin, body))
                except budget.Yielded as busy:
                    log.info("web spotting fill %s: %s", coin, busy)
                    return self._send(200, {"ok": False, "say": str(busy), "wait": PREPARE_WAIT_S})
                except Exception as exc:                    # noqa: BLE001
                    log.exception("web spotting fill %s", coin)
                    return self._send(500, {"say": f"State unreadable ({type(exc).__name__})."})
            if url.path == PREPARE_PATH:
                from openinterests.orders import budget
                #: A TICKET'S READS ARE A PAGE'S (`_page`, O1): within their share — not read, the page keeps the ticket
                #: it shows (the change kept); the press judges it anew
                desk.prime_display(body.get("coin") if isinstance(body.get("coin"), str) else None)
                #: A READ FAILED IS ANSWERED, NEVER A CONNECTION CLOSED WITHOUT ONE (the simulated load, 2026-11-20:
                #: Hyperliquid's 429 escaped this handler) — said as an asset's view says it (`_view`)
                try:
                    with desk.lock(), budget.yields() as yielded, spot_link(body.get("spot")):
                        out = desk.prepare(body.get("coin"), body.get("changes"))
                    #: DRAWN AROUND A READ REFUSED FOR WANT OF THE PAGES' SHARE (framing 67, « États »: a cold ticket on a
                    #: builder's market of Testnet without its quote, « could not be read », nothing asked again): the
                    #: ticket as drawn, and the wait — its page asks its view again then
                    #: (NOT READ AT ALL, `Desk.prepare` says its own wait, saved or not, with its revision)
                    drawn = yielded[0] and out.get("ok") and "panel" in out
                    return self._send(200, dict(out, wait=yielded[0]) if drawn else out)
                except budget.Yielded as busy:
                    #: REFUSED BEFORE ITS CHANGE WAS SAVED (`Desk.prepare` answers a refused drawing itself, with the
                    #: revision saved): nothing saved — never « ok » (Codex adversarial review of 72df03e2)
                    log.info("web prepare %s: %s", body.get("coin"), busy)
                    return self._send(200, {"ok": False, "say": str(busy), "wait": PREPARE_WAIT_S})
                except Exception as exc:                    # noqa: BLE001
                    log.exception("web prepare %s", body.get("coin"))
                    return self._send(500, {"say": f"State unreadable ({type(exc).__name__})."})
            #: a plan's presses, a prepared entry's Cancel and Entry sheet (M3, lot P4), Watching's Dismiss (cadrage 42)
            if not url.path.startswith("/api/") or url.path[5:] not in PRESSES:
                return self._send(404, {"say": "Not found."})
            try:
                out = desk.press(str(body.get("plan") or ""), url.path[5:], quote_at=body.get("quote_at"),
                                 value=body.get("value"), shown=body.get("shown"))
            except Exception as exc:                        # noqa: BLE001
                log.exception("web press %s", url.path)
                return self._send(500, {"say": f"Nothing decided: {type(exc).__name__}."})
            return self._send(200, out)
    return API


#: THE ASSET PAGE FOR NOBODY, ONE RENDER AT A TIME, ITS BYTES KEPT A FEW SECONDS (Fable's decision of 2026-11-24; the
#: local stack's measure, each render made to cost the VPS's 0.7 s of CPU: one sessionless page a second took Cancel from
#: 3.84 s to 5.01 s, two a second to 10.37 s): at most one render at a time, process-wide (`_PAGE_ONE`) — an exit shares
#: the CPU with one render, never with K —; its bytes, its policy and its gzip kept PAGE_KEPT_S per exact query (slug,
#: from, trade, idea, closed: the page is rendered for nobody, `account_files.common()` — never a cookie, never an
#: account), a third of the display prices' own freshness (`TESTNET_FRESH_MS`, 15 s): nothing it shows gets older for
#: it. A request waits for its turn PAGE_WAIT_S at most; past it, the bytes kept within the window, else « Busy » (503)
#: AND A LINE OF AT MOST PAGE_LINE WAITERS (Fable's decision of 2026-11-24: distinct pages on a cold cache, where keeping
#: does nothing): one past it is answered at once — the kept bytes, else « Busy »
PAGE_KEPT_S, PAGE_WAIT_S, PAGES_KEPT_MAX, PAGE_LINE = 5.0, 4.0, 256, 4
#: AT MOST PAGE_ADMIT REQUESTS HANDLED AT ONCE BEYOND THE KEPT BYTES — their priming, the followers of a page in flight
#: and the waiters for the turn among them (Codex adversarial review of 166c61ca: followers and priming ran unbounded);
#: one past them answered at once, the kept bytes else « Busy ». Each within its own PAGE_WAIT_S from its admission:
#: its priming, its follow, its pause, its turn and the press lock all within it
PAGE_ADMIT = 8
_PAGE_ADMITTED = threading.BoundedSemaphore(PAGE_ADMIT)
#: A DUTY CEILING ON THE RENDERS (Fable's decision of 2026-11-24; the local measure, each render 0.7 s of CPU: one
#: distinct page a second, one at a time, still took Close from 2.06 s to 3.07 s and Cancel from 4.0 s to 5.27 s — the
#: GIL's convoy: every request of an exit, its file and socket operations each waiting for the interpreter a render
#: holds): after a render of d seconds — its own time, from the press lock taken — the next begins PAGE_PAUSE × d later
#: at the earliest, THE DEBT KEPT WHOLE (independent adversarial review of e8a8a077, [medium]: capped at 3 s, a render
#: slower than 1 s took more than a quarter of the time — 2 s: 40 %, 5 s: 62.5 % — when the machine is slow): the renders
#: take a quarter of the time at most, whatever they cost. THE PAUSE IS NEVER WAITED HOLDING THE TURN (security review
#: of the duty ceiling, MEDIUM), AND NEVER PAST A REQUEST'S OWN WAIT: a request sleeps it before taking the turn only
#: when it ends within what remains of its PAGE_WAIT_S; longer, it is answered at once (the kept bytes, else « Busy »)
PAGE_PAUSE = 3.0
_PAGE_ONE, _PAGES_LOCK = threading.Lock(), threading.Lock()
_PAGE_WAITING = [0]
PAGE_KEYS = ("slug", "from", "trade", "idea", "closed")
BUSY_PAGE = "<!doctype html><title>Busy</title><p>Busy — try again in a few seconds."


def _page_now() -> float:
    return time.monotonic()


def _duty_clock() -> float:
    """The clock the duty ceiling counts renders and their pauses on (`_render_page`)."""
    return time.monotonic()


def _page_key(desk, q: dict) -> "tuple | None":
    """THE PAGE'S KEY, WHAT ITS RENDER READS (security review of the duty ceiling: arbitrary values never force a fresh
    render): the market the address names (`coin_of`; None: no page), the column it was opened from as the render reads
    it (a number, « ideas », else none), whether a trade is named, the idea, and the canonical Markets visit."""
    from openinterests.app import columns
    first = {k: (q.get(k) or [None])[0] for k in PAGE_KEYS}
    coin = desk.coin_of(first["slug"] or "")
    if coin is None:
        return None
    origin = first["from"]
    if origin != "ideas":
        try:
            origin = int(origin) if origin not in (None, "") else None
        except (TypeError, ValueError):
            origin = None
    return (coin, origin, first["trade"] is not None or first["closed"] is not None,
            (first["idea"] or None) and first["idea"][:80], columns.market_visit(q))


def _pages(desk) -> dict:
    """THE DESK'S KEPT PAGES — its own, never another desk's (a process serving two desks, the tests)."""
    with _PAGES_LOCK:
        return desk.__dict__.setdefault("_kept_pages", {})


def _leader(desk, key, lead: bool) -> "tuple":
    """`(the request rendering `key` now, its own if it now leads)`: one request a key renders — the others for that key
    wait for it, outside the line (`PAGE_LINE`), then take its kept bytes."""
    with _PAGES_LOCK:
        rendering = desk.__dict__.setdefault("_rendering_pages", {})
        got = rendering.get(key)
        if got is None and lead:
            rendering[key] = threading.Event()
            return None, rendering[key]
        return got, None


def _led(desk, key, mine) -> None:
    with _PAGES_LOCK:
        desk.__dict__.setdefault("_rendering_pages", {}).pop(key, None)
    mine.set()


def _kept_page(desk, key) -> "list | None":
    """`[at, text, policy, gzip or None]` of `key`, kept within PAGE_KEPT_S — else None."""
    pages = _pages(desk)
    with _PAGES_LOCK:
        got = pages.get(key)
    return got if got is not None and _page_now() - got[0] < PAGE_KEPT_S else None


def _keep_page(desk, key, entry: list) -> None:
    pages = _pages(desk)
    with _PAGES_LOCK:
        now = _page_now()
        for k in [k for k, v in pages.items() if now - v[0] >= PAGE_KEPT_S]:
            del pages[k]
        while len(pages) >= PAGES_KEPT_MAX:
            pages.pop(next(iter(pages)))
        pages[key] = entry


def _page_gzip(entry: list) -> bytes:
    """The kept page's gzip, made once."""
    with _PAGES_LOCK:
        if entry[3] is None:
            entry[3] = gzip.compress(entry[1].encode(), 5)
        return entry[3]


def _profiled(what: str, call):
    """`call()`, its costliest functions said in the journal — wall time, and the time spent waiting on the network
    apart — for a request asked `profile=1`."""
    import cProfile
    import io
    import pstats
    pr = cProfile.Profile()
    t0 = time.perf_counter()
    pr.enable()
    try:
        return call()
    finally:
        pr.disable()
        buf = io.StringIO()
        pstats.Stats(pr, stream=buf).sort_stats("cumulative").print_stats(25)
        log.info("profile %s: %.0f ms\n%s", what, (time.perf_counter() - t0) * 1000, buf.getvalue()[-6000:])


#: THE INTERPRETER HANDED BETWEEN THREADS EVERY HALF MILLISECOND, NOT FIVE (Fable's decision of 2026-11-24; the local
#: measure: a page's render holding the interpreter, each file or socket operation of an exit's request waited for it up
#: to the switch interval — the GIL's convoy). Process-wide, set where the desk is served (`serve`): the relay's bursts
#: are short, a render loses a little throughput
SWITCH_INTERVAL_S = 0.0005


def serve(desk: Desk, port: int) -> ThreadingHTTPServer:
    """The API on 127.0.0.1:`port`, in a daemon thread — refused at its start with an account mode it does not know."""
    from openinterests.account import request, routes
    sys.setswitchinterval(SWITCH_INTERVAL_S)
    #: IN « SESSION » MODE, NO START WITHOUT ITS SIGN-IN (plan A5 §4.1): OI_PUBLIC_ORIGIN and the Ethereum library.
    #: Only test code, in its own process, sets one before (the strict test table, plan A5 §8, I3)
    if request.mode() == request.SESSION and desk.signin is None:
        desk.signin = routes.signin()
    if desk.limits is None:
        from openinterests.account import limits
        desk.limits = limits.SignInLimits()
    if desk.renders is None:
        from openinterests.account import limits
        desk.renders = limits.renders()
    if request.mode() == request.SESSION and desk.trading is None:
        from openinterests.orders import relay, signer
        net = relay.network()                                      # OI_TRADING: unset, none; anything but testnet, no start
        if net:
            desk.trading = relay.Trading(desk.service._momentum, net=net, signer=signer.origin(), hl=relay.Hyperliquid(net),
                                         desk=desk)
    reader = getattr(desk.service, "_reader", None)
    if getattr(desk, "trading", None) is not None and reader is not None and not hasattr(reader, "budget"):
        #: THE DESK'S READS IN THE MACHINE'S ONE READ BUDGET (`orders.budget`): a view's counted, a ticket's refused at its
        #: reserve
        desk.service._reader = desk.trading.budget.reader(reader)
    #: A DISPLAY READ SHOWN AT ONCE UP TO 60 S, READ AGAIN ON THE WEB'S THREADS (Vincent, 2026-11-17)
    desk.service.spawn = desk._background
    desk.service.warm_lock = threading.Lock()                      # ONE WARM READ PER ANSWER, WARM_JOBS AT MOST
    #: THE DEPTH KEPT FROM THE SERVICE'S START (S6, AD-115): I5 swing asks 12 hours of it; never for a version without
    #: an I5 swing row
    desk._depth()
    server = Server(("127.0.0.1", port), _handler(desk))
    threading.Thread(target=server.serve_forever, name="web-decide", daemon=True).start()
    log.info("web decisions on 127.0.0.1:%s", port)
    return server
