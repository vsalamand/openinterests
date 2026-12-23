"""THE SERVER'S HALF OF SIGNED TRADING — trading plan, lot L1 (§3.1, §3.2); beta Mainnet mandate rev. 3 §5, §6.

The server holds no key and signs nothing. It PREPARES each action (`orders.actions`), under a one-time id of 128 bits
bound to the exact session that asked and to the account's agent, alive until the action's own `expiresAfter` (25 s
ahead, under the signer's 30 s); the signer fetches the action itself by that id, from its own origin, without cookie
(`PREPARED_PATH`): it is given only while THAT session is live, and ONCE — given, it is in flight, its checks run
before (security review 2026-11-18, I1). The page brings the signature back (`RELAY_PATH`) WITH
THAT SESSION'S COOKIE; the server checks it is the account's agent's, sends it to Hyperliquid and reads the outcome
back. Nonces are given here, per agent key (`state.State.nonce`). « Enable trading » is the main wallet's approval
(`account.agent`) of the agent its signer registered itself (`REGISTER_PATH`, I3), checked and relayed the same way,
read back in Hyperliquid's list of agents. « Disable trading » (lot L6, mandate §5): the main wallet approves under the
same name an address no key exists for, made here (`DISABLE_PATH`) — the agent replaced, the only effective stop.

Testnet only in this lot (`OI_TRADING=testnet`): Mainnet trading is not built — it is a decision of its own, with its
own GO (contract of capital R6); any other value refuses the service's start. L1 prepared one kind of action, the
leverage of a market as Hyperliquid holds it — re-sent unchanged, the first signed action of a new key. L2 prepares the
steps of two gestures (`orders.sequences`): « Place order » — an immediate entry of the figures the ticket showed, the
desk's own (`desk.entry_plan`), its checks replayed before the entry is relayed (`desk.entry_still`) — and « Close ».
The account's one sequence is written before each step is signable (`orders.state`); the page asks the next step, has
it signed, relays it, until the sequence ends. L3 adds the limit (its stop alone, then the `Gtc` order and its attached
Target), « Cancel », « Set stop », and the pause of new entries while a position has no stop (`paused`), checked at the
press and again at the entry's relay. L4 adds the management gestures (`_manage`): « Move stop », « Move target »,
« Reduce » on a position, « Modify order » on the limit at the book — each checked here on what Hyperliquid holds now.
H3 serves a builder's market (HIP-3, `dex:COIN`) by the same steps and checks: its id numbered as the official SDK
numbers it (`_learn`), the account's state, orders and free margin read on its dex, the pause read on every dex the
account trades here; a dex whose collateral is not USDC is not entered."""
from __future__ import annotations

import contextlib
import json
import logging
import re
import secrets
import threading
import time
import urllib.request
from concurrent.futures import Future, ThreadPoolExecutor
from concurrent.futures import TimeoutError as Unanswered
from decimal import Decimal as D

from openinterests.account import agent as A
from openinterests.account import sessions
from openinterests.execution.hl_transport import CANCEL, ENDPOINTS, read_order_answers

from . import actions, budget as B, protections as P, sequences as S, state

ENV = "OI_TRADING"
AGENT_PATH, PREPARED_PATH = "/api/orders/agent", "/api/orders/prepared"
APPROVAL_PATH, APPROVE_PATH = "/api/orders/agent/approval", "/api/orders/agent/approve"
PREPARE_PATH, RELAY_PATH = "/api/orders/prepare", "/api/orders/relay"
#: THE SIGNER'S OWN POST (security review 2026-11-18, I3): the address of the key it just made, from its origin, with the
#: session's cookie — the approval is built from it alone, never from an address the page sends
REGISTER_PATH = "/api/orders/agent/register"
DISABLE_PATH = "/api/orders/agent/disable"
#: THE ACCOUNT'S POSITIONS NO STOP PROTECTS, NAMED (UX-B1 10c: « AVAX position has no stop » on every page)
NOSTOP_PATH = "/api/orders/nostop"
GETS = (AGENT_PATH, PREPARED_PATH, NOSTOP_PATH)
#: THE BANNER ASKED AGAIN WITH ITS BROWSER'S READS (lot L5, `Trading.shown`)
POSTS = (APPROVAL_PATH, APPROVE_PATH, PREPARE_PATH, RELAY_PATH, REGISTER_PATH, NOSTOP_PATH, DISABLE_PATH)
#: WHAT A SESSION'S PAGE READS OF ITS OWN ACCOUNT AT HYPERLIQUID FOR ITS VIEW (lot L5; mandate §4.3), at most this many
SHOWN = ("clearinghouseState", "frontendOpenOrders", "userAbstraction", "spotClearinghouseState", "orderStatus",
         "userFillsByTime", "userFunding",
         #: THE LEVERAGE HYPERLIQUID HOLDS FOR A MARKET ON THE ACCOUNT (framing 74, lot 4B; R8 §2.3 proposed: a ticket
         #: without a stop shows it first) — read only by a ticket without a stop, under R8 (`Desk._held_leverage`)
         "activeAssetData")
MAX_SHOWN = 48
_ADDRESS = re.compile(r"0x[0-9a-f]{40}")
#: A PREPARED ACTION'S LIFE AND ITS `expiresAfter`: 25 s from its preparation — under the signer's 30 s, five seconds
#: left for a browser's clock behind ours
LIFE_MS = 25_000
#: AN APPROVAL WAITS FOR THE WALLET'S POP-UP: five minutes, as a sign-in (`siwe.NONCE_S`)
APPROVAL_MS = 300_000
#: AN APPROVAL OF UNKNOWN OUTCOME ASKED AFTER (`_settled`): a key check waits this long for Hyperliquid's list, never more
#: — the gesture goes on with the agent as recorded —, and the list is read once in this long an account
ASKED_WAIT_S, ASKED_EVERY_MS = 2.0, 15_000
#: HOW LONG SETTINGS WAITS FOR ITS AGENT'S LISTING (`agent_listed`): a read is 0.26 s; later, the page goes without it
LISTED_WAIT_S = 0.5
#: AN ANSWER UNREAD IS DECIDED ON WHAT HYPERLIQUID HOLDS ONLY THIS LONG AFTER THE ACTION'S OWN EXPIRY
GRACE_MS = 1_000
#: HOW LONG A SIGNED ACTION'S ANSWER IS WAITED FOR: an entry's, as before; AN EXIT'S OR A PROTECTION'S, A SHORT WHILE
#: (mandate §11.4, the five seconds — track P2 of the analysis, `57-beta-mainnet-cadrage/SEUIL-5S-ANALYSE.md`; simulated
#: load on 025d6e10, 2026-11-22: an answer kept back cost a close 12.7 s, 10 of them waited here). Past it, the exit is
#: decided at once on what Hyperliquid already holds (`_landed`), else at its expiry as any answer unread. Provisional:
#: Hyperliquid's real answer times on Testnet, read in the signed campaign, confirm it — an answer slower than this
#: is never lost, only decided on what was read
ANSWER_S = 10.0
EXIT_ANSWER_S = 3.0
#: AN EXIT'S OUTCOME UNKNOWN, SETTLED BY A NOOP ON ITS OWN NONCE (option H of the « Place order » diagnosis, lot 3;
#: simulated load on a773ca86, 2026-11-22: close/protect p95 16.7 s, its slow exits all waiting for their action's
#: expiry). Hyperliquid's exchange endpoint, « Invalidate Pending Nonce »: `{"type": "noop"}` signed with a nonce
#: « causes the nonce to be marked as used » — answered `ok`, the action signed with that nonce by that agent can never
#: apply: decided at once on what Hyperliquid holds, as past its expiry; refused in Hyperliquid's own words for a nonce
#: already used or an action expired (`noop_spent`), likewise. Any other answer — another refusal, unread — decides
#: nothing: the expiry waited for, as before. A step's noops at most SETTLE_MAX; none offered
#: with less than SETTLE_MARGIN_MS of the action's life left (signed and sent in about a second)
SETTLE, SETTLE_MAX, SETTLE_MARGIN_MS = "settle", 2, 1_500
#: A NOOP REFUSED BECAUSE ITS NONCE CAN NEVER SERVE AGAIN — already used (by the action itself, landed: its answer was
#: the one lost), or its action past its `expiresAfter` (the noop carries the action's own) —: THE ACTION SIGNED WITH
#: THAT NONCE CAN NEVER LAND LATE — that, and nothing more: whether the change took effect is READ AT HYPERLIQUID, at once,
#: as on `ok` (`_decide`: the order or stop as held — moved, « Stop updated »; not, the true state said; Vincent,
#: 2026-11-24). H4 of framing 65: a stop moved, its answer lost but applied, waited 26 s for its expiry. KEYED ON HYPERLIQUID'S EXACT WORDS, observed on Testnet by the journey's
#: « H4 noop probe » (2026-11-24 12:45 UTC, D2's agent, HTTP 200): `{"status":"err","response":"Invalid nonce: duplicate
#: nonce 1795524332631"}` — the nonce it names must be THIS noop's — and `{"status":"err","response":"Action already
#: expired"}`. A full match of the whole text; any other text decides nothing
NOOP_USED, NOOP_EXPIRED = re.compile(r"Invalid nonce: duplicate nonce (\d+)"), "Action already expired"


def noop_spent(answer, nonce: int) -> bool:
    """`answer` to a noop signed with `nonce` proves that nonce can never serve again: `ok` as documented, or refused in
    Hyperliquid's observed words for THIS nonce used, or for its action expired."""
    if not isinstance(answer, dict):
        return False
    said = answer.get("response")
    if answer.get("status") == "ok":
        return isinstance(said, dict) and said.get("type") == "default"
    if answer.get("status") != "err" or not isinstance(said, str):
        return False
    used = NOOP_USED.fullmatch(said)
    return bool(used and int(used.group(1)) == int(nonce)) or said == NOOP_EXPIRED


#: THE WAIT OF THE ACTION THIS THREAD SENDS (`answer_within`), read by Hyperliquid's client alone
_ANSWER = threading.local()


@contextlib.contextmanager
def answer_within(seconds: float):
    """The `/exchange` sends made in this block wait this long for their answer."""
    before = getattr(_ANSWER, "s", None)
    _ANSWER.s = seconds
    try:
        yield
    finally:
        _ANSWER.s = before


def answer_wait() -> float:
    """How long an `/exchange` send made now, in this thread, waits for its answer."""
    return getattr(_ANSWER, "s", None) or ANSWER_S
#: HYPERLIQUID'S MARKETS (`meta`, 466 ms on Testnet, 2026-11-18), KEPT AN HOUR — read again at once for a market they do
#: not name (listed since)
META_MS = 3_600_000
#: HYPERLIQUID'S 429 (its minute for this address full; the architecture review of 2026-11-20, G8): the entries and the
#: pages held back this long (`budget.hot`), an exit's send tried again within its own life — never an outcome unknown
HOT_S = 10.0
#: THE HISTORY INSIGHTS' CONTEXT READS (S2) WAIT THIS LONG FOR THE WARM SHARE (the PRD's seams: « Reads wait; account
#: tiles show first »): one read at a time, on the pass's own thread, its account's pass held meanwhile; past it, pending
#: and continued by the next view's pass
INSIGHTS_PATIENCE_S = 30 * 60
#: A PAGE'S READS OF ITS ACCOUNT, DRAWN AGAIN FOR ITS TICKET AFTER A CHANGE (`Trading.given`): as old as its view's own
#: refresh at most — a display; the press reads Hyperliquid itself
GIVEN_MS = 60_000
#: WHAT IS KEPT OF THEM, BOUNDED (security review of 12abc8c6, resource cap): a read kept at most this large, all of them
#: within this many bytes — the oldest dropped first
GIVEN_ONE_BYTES, GIVEN_BYTES = 1_000_000, 16_000_000
#: THE READS AN ACCOUNT'S VIEWS MADE, NAMED AT ITS NEXT FIRST ASK (`said`) — those of the last five minutes: a page
#: left longer reads as before, a round at a time
ASKED_MS = 300_000
#: THE REMOVALS CHECKED AT THEIR SIGNER'S FETCH ON THE READ-BACK THEY WERE PREPARED ON (`_then`): a cancel's — its limit
#: read gone, what it placed removed — and a close's leftovers
READ_BACK_CHECKED = ("cancel", "close")
#: AT MOST THIS MANY NAMED FROM MEMORY, the newest (Codex adversarial review of b976be22: MAX_SHOWN named, then one more
#: needed, the page's next ask of them all refused): the rounds after the first fit in MAX_SHOWN
ASKED_NAMED = 24
#: A GESTURE'S LAST READ-BACK, THE VIEW ASKED RIGHT AFTER IT DRAWN FROM IT (the Testnet rehearsal: 0.8–1.5 s a view after
#: each gesture) — this long at most, never across another send of the account (`reading`)
KEPT_MS = 3_000
#: « PLACE ORDER » AND THE READ BUDGET (Fable's design of 2026-11-22; Testnet, 2026-11-22: admitted at its press against a
#: room only checked, its stop placed, its entry's relay refused « Busy », its stop removed 25 s later — 36 s, nothing
#: placed). RULE 1: the press writes R0 in the machine's minute under the entries' line BEFORE IT READS ANYTHING, the
#: gesture's one wait (`budget.PRESS_WAIT_S`) — a constant of the network's path, Mainnet's every dex read (R0_EXACT) or
#: Testnet's discovery by the account's fills and funding (R0_DISCOVERY). RULE 2: its reads made, the rest PRICED ON THEM
#: (`_entry_need`): the check set as the press just read it — the bodies `_check_bodies` names, the orders or books its
#: pause's answers call for, their rows, the desk's own reads —, twice (the entry's fetch and relay), and STEPS, what
#: depends on no account: the leverage, the protections, the sends, their read-backs, a step asked again. Short of it: one
#: top-up, never waited for (`budget.top_up`); no room, `Busy`, nothing placed. RULE 3: after it each read and send draws,
#: never asks; past the reservation, `budget.COMPLETION`, then refused at once — not sent, what it placed removed. MEASURED
#: (2026-11-22, the double of `tests/test_orders_entry_reservation.py`): the press's round 90 (Mainnet, 11 builders' dexes)
#: or 108 (Testnet's discovery), a check 70 or 88, the rest 43 — 72 with the leverage set, 96 with every step asked again
#: (STEPS); R0 the whole of it for an account holding nothing elsewhere, no top-up then: 90 + 2 × 70 + 100, 108 + 2 × 88
#: + 100 + the 125 Testnet's discovery holds while it is answered (its fills' and funding's most, `budget.charge`)
R0_EXACT, R0_DISCOVERY, STEPS = 330, 509, 100
#: MAINNET: EACH OTHER DEX WHERE THE ACCOUNT HOLDS A POSITION (Vincent, 2026-11-24: « les positions protégées sur plusieurs
#: marchés HIP-3 … un usage normal, sans exclusion implicite »; Codex adversarial review of 89221824: R0_EXACT ignored
#: them, the first entry refused at its top-up — 510 with three, 570 with four): the pause reads its orders
#: (`frontendOpenOrders`, 20) at the press and at each of the entry's two checks — 60 a dex, measured on the real press
#: (`tests/test_entry_budget_hip3.py`), never one paid twice. PRICED ON THE PRESS'S OWN READS (`_entry_need`), NEVER ON
#: ITS PAGE'S (automated security review of the patient press, 2026-11-24): short at its top-up, its checks' room waited
#: for (`_begin`'s `spread`); the account's next press reserves what its last entry learnt (`_press_room`)
#: A RESERVATION'S LEASE (Codex adversarial review of 8c38d1d7: drawn from, never renewed, it left the minute 60 s after
#: its press while its gesture's steps — 25 s each — were still valid; the third step of a change refused « Busy » on an
#: empty minute): written again at each step prepared or given to sign (`budget.renew`), while its sequence is within
#: this long of its press — its steps' lives end to end, an entry's three, « Modify order »'s cancel and placement six, and
#: its press's wait. A client asking its step again and again never holds the entries' room past it
LEASE_MS = 6 * (LIFE_MS + GRACE_MS) + int(B.PRESS_WAIT_S * 1000)
#: « MODIFY ORDER » ON A RESTING LIMIT IS « CANCEL » THEN « PLACE ORDER » AT THE NEW FIGURES (Codex adversarial reviews of
#: 8c38d1d7 and 8204fb1b, the decision of 2026-11-23): its placement refused after its cancel landed, said so — with why
NOT_AGAIN = "Cancelled — not placed again"
ONE_AT_A_TIME = "One order at a time"
#: A BUILDER'S MARKET (HIP-3, `dex:COIN`; lot H3): its id 110000 + 10000 × its dex's rank among the builders' dexes
#: (`perpDexs`, Hyperliquid's own first and unnamed) + its index in its dex's own `meta` — official SDK 0.24.0,
#: `Info.__init__`
HIP3_FIRST, HIP3_STEP = 110_000, 10_000
#: A DEX MAY TAKE ANY QUOTE TOKEN AS COLLATERAL (HIP-3): the ticket's risk and margin are in dollars — USDC's only
NOT_USDC = "Not traded here: its collateral is not USDC"
#: A BUILDER'S POSITION OPENED ELSEWHERE (Codex adversarial review of c10fa18a; no read names every dex): its dex found by
#: the account's fills since the hour three hours back — its opening — or its funding since then, paid every hour while
#: it lives. A read full to Hyperliquid's cap (2000 fills, 500 funding rows) may miss one: unread, never « not paused »
SEEN_MS, HOUR_MS, FILLS_CAP, FUNDING_CAP = 3 * 3_600_000, 3_600_000, 2000, 500
#: THE BUILDERS' DEXES THE PAUSE READS AT MOST (Codex adversarial re-pass on 9608f53a): two bodies each, within what a
#: view's browser may give (MAX_SHOWN) beside its asset's own; more, `Unseen`
DEXES_READ = 16
#: THE ACCOUNT'S MODE (`userAbstraction`, 20), KEPT THIS LONG PER ACCOUNT: a pre-check of its free margin — changed only by
#: a signed action of its owner, and Hyperliquid refuses an order without margin whatever we read (Testnet, 2026-11-22:
#: read three times in one « Place order »)
MODE_MS = 60_000
_log = logging.getLogger(__name__)
#: HYPERLIQUID'S READS OF ONE STEP, SENT TOGETHER (measured 2026-11-18: ≈ 260 ms a read from Europe, four in a row a step)
#: ONE POOL FOR EVERY ACCOUNT'S GESTURES, WIDE ENOUGH THAT ONE'S READS NEVER WAIT FOR ANOTHER'S (the simulated load,
#: 2026-11-20: eight threads — Hyperliquid answering in four seconds, ten closes' forty reads queued past their actions'
#: 25 s, all « Not closed »; in a burst of entries, closes queued behind their reads). Waiting threads: no CPU; the
#: weight of what is read is Hyperliquid's minute, not this pool's (`scripts/load/charge.py`)
_READS = ThreadPoolExecutor(max_workers=64, thread_name_prefix="hl-read")
#: THE ACCOUNT'S NEW ENTRIES PAUSED (mandate §6.6; UX-B1, 10): a position held without a stop resting
PAUSED = "New orders paused"
GESTURES = ("enter", "close", "cancel", "stop", "target", "move_stop", "move_target", "remove_stop", "remove_target",
            "reduce", "modify")
#: A STRATEGY'S STOP, NEVER REMOVED NOR UNBOUNDED (R8 §1.2, §2.1 corrected: « le stop d'un trade de stratégie jamais
#: retiré »): on the signed path, a trade taken from an idea — its origin a strategy's (a copy whose stop is emptied is
#: no longer one, `manual.save_draft`)
STRATEGY_STOP = "A strategy's trade keeps its stop"
#: « REMOVE STOP » UNDER R7, WHICH REQUIRES A STOP (§2.1)
STOP_REQUIRED = "A stop is required"


def strategy_trade(rec: "dict | None") -> bool:
    """A TRADE OF A STRATEGY'S (R8 §1.2, §2.1): its record taken from an idea."""
    return bool((rec or {}).get("idea"))
#: A SEQUENCE'S KIND BY THE GESTURE THAT BEGAN IT, where they differ
KINDS = {"enter": "entry", "move_stop": "modify", "move_target": "modify", "remove_stop": "remove",
         "remove_target": "remove"}
REVOKE = {"testnet": "https://app.hyperliquid-testnet.xyz/API", "mainnet": "https://app.hyperliquid.xyz/API"}
_N = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BBFD25E8CD0364141
_GID = re.compile(r"[0-9a-f]{16,64}")


def dex_of(coin) -> str:
    """THE DEX A MARKET'S NAME GIVES (lot H3): "" Hyperliquid's own (« AVAX »), its builder's for « xyz:TSLA » — one
    name, one dex; anything else ValueError."""
    if not isinstance(coin, str) or not coin or coin.count(":") > 1:
        raise ValueError("coin")
    dex, colon, name = coin.partition(":")
    if colon and not (dex and name):
        raise ValueError("coin")
    return dex if colon else ""


#: A HEX STRING LONGER THAN AN ADDRESS'S FIRST TEN CHARACTERS — an address, a hash, a signature's part — in Hyperliquid's
#: own words, before they reach the log: cut to its first ten
_HEX = re.compile(r"0x[0-9a-fA-F]{9,}")


def refusal_said(answer) -> "str | None":
    """HYPERLIQUID'S OWN WORDS FOR A SEND IT REFUSED (Vincent's standard account, 2026-11-19: a leverage answered
    « Refused by Hyperliquid. », its reason nowhere): « status: message » — the whole action's error (`err`), else each
    order's or cancel's error (`ok`, its statuses) —, a long hex cut to its first ten characters; None when nothing is
    refused. Never a key or a signature: only the answer is read, never the payload."""
    if not isinstance(answer, dict) or not isinstance(answer.get("status"), str):
        said = f"unreadable answer: {answer!r}"
    elif answer["status"] != "ok":
        said = f"{answer['status']}: {answer.get('response')}"
    else:
        #: A MALFORMED ANSWER NEVER RAISES (Codex adversarial review of 91761438): the action is already sent
        response = answer.get("response")
        data = response.get("data", {}) if isinstance(response, dict) else None
        statuses = data.get("statuses", []) if isinstance(data, dict) else None
        if not isinstance(statuses, list):
            return "ok: unreadable statuses"
        errors = [str(x["error"]) for x in statuses if isinstance(x, dict) and "error" in x]
        if not errors:
            return None
        said = "ok: " + "; ".join(errors)
    return _HEX.sub(lambda m: m.group(0)[:10] + "…", said)[:400]


def _on(dex: str) -> dict:
    """A read of the account on `dex`: Hyperliquid's own unnamed (its body unchanged), a builder's named."""
    return {"dex": dex} if dex else {}


def _books(account: str, dexes) -> list:
    """The account's state and orders on each of `dexes`."""
    return [{"type": kind, "user": account, **_on(d)} for d in dexes for kind in ("clearinghouseState",
                                                                                   "frontendOpenOrders")]


def network(environ=None) -> "str | None":
    """`OI_TRADING`: unset, no trading (None); `testnet`; `mainnet` ONLY ON THE RELEASE INSTALLED, PROVEN
    (`orders.mainnet_go.started`) — its GO asked at every step that enables trading or adds exposure, never to start, so
    that a position is closed after a restart whatever the GO (capital contract R7, point 2); anything else refused. ONE NETWORK
    (security review 2026-11-18, I4): the one the desk reads its book, its quotes and its folders on (`OI_NETWORK`,
    `network.current`), else no start — never figures read on one network sent to the other. The signer's page is
    served for this same network (`signer.files`)."""
    import os
    from openinterests.execution import network as N
    env = os.environ if environ is None else environ
    got = env.get(ENV)
    if got and got not in ("testnet", "mainnet"):
        raise ValueError(f"{ENV}={got!r}: testnet, or mainnet on Vincent's GO")
    if got and env.get(N.ENV) != got:
        raise ValueError(f"{ENV}={got!r} and {N.ENV}={env.get(N.ENV)!r}: trading on the network the desk reads only")
    if got == "mainnet":
        from openinterests.orders import mainnet_go
        try:
            mainnet_go.started(env)
        except mainnet_go.NotAuthorized as exc:
            raise ValueError(f"{ENV}=mainnet: {exc}") from None
    return got or None


class Hyperliquid:
    """Hyperliquid's two doors, as JSON: `/info` read, `/exchange` the signed action relayed."""

    def __init__(self, net: str):
        self.base = ENDPOINTS[net]

    def _post(self, path: str, body: dict, wait_s: float = ANSWER_S):
        import urllib.error
        req = urllib.request.Request(self.base + path, data=json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json"})
        try:
            answer = urllib.request.urlopen(req, timeout=wait_s)
        except urllib.error.HTTPError as exc:
            if exc.code == 429:
                raise B.RateLimited(HOT_S) from None     # its minute full: nothing done, never an unknown
            raise
        with answer:
            try:
                return json.load(answer)
            except ValueError as exc:                    # an answer unread is an outcome unknown, never a refusal
                raise OSError("unreadable answer") from exc

    def info(self, body: dict):
        return self._post("/info", body)

    def exchange(self, payload: dict):
        return self._post("/exchange", payload, answer_wait())


_stop = P.is_stop


def _filled_whole(answer, action: dict) -> bool:
    """A ONE-ORDER SEND HYPERLIQUID ANSWERED FILLED IN FULL — its `filled.totalSz` the order's size —; anything else,
    unread or malformed, False (a close's read-back then reads its orders only if `after` asks them)."""
    try:
        (w,) = action.get("orders") or ()
        (st,) = answer["response"]["data"]["statuses"]
        return D(str(st["filled"]["totalSz"])) == D(str(w["s"]))
    except (KeyError, TypeError, ValueError, ArithmeticError):
        return False


def _tp(o: dict) -> bool:
    """A TAKE-PROFIT RESTING: a reduce-only trigger of the « Take Profit » kind — the position's, or attached to a limit."""
    return bool(o.get("isTrigger") and o.get("reduceOnly") and str(o.get("orderType", "")).startswith("Take Profit"))


def at_limit(o: dict) -> bool:
    """A « STOP LIMIT », A « TAKE PROFIT LIMIT »: once triggered it rests at its own limit. « Move » places at market: never
    offered on one (`order_shown`), never sent (`_manage`, `sequences.ready`)."""
    return bool(o.get("isTrigger") and str(o.get("orderType", "")).endswith("Limit"))


def _chained(xs: list) -> list:
    """FILLS IN THE ORDER THEY HAPPENED (Codex adversarial review of c2299037: `tid` is a hash, never a sequence): by
    time, and at one instant by their positions — each the one whose `startPosition` is where the last one ended; a
    chain that does not close keeps the time's order (then a size or a price the fills do not explain says it)."""
    out = []
    i = 0
    while i < len(xs):
        j = i
        while j < len(xs) and int(xs[j]["time"]) == int(xs[i]["time"]):
            j += 1
        group = xs[i:j]
        if len(group) > 1:
            sign = lambda r: D(str(r["sz"])) * (1 if r["side"] == "B" else -1)          # noqa: E731
            ends = {D(str(r["startPosition"])) + sign(r) for r in group}
            at = (D(str(out[-1]["startPosition"])) + sign(out[-1])) if out else None
            ordered, left = [], list(group)
            while left:
                nxt = next((r for r in left if at is not None and D(str(r["startPosition"])) == at), None)
                if nxt is None:
                    nxt = next((r for r in left if D(str(r["startPosition"])) not in ends), left[0])
                ordered.append(nxt)
                left.remove(nxt)
                at = D(str(nxt["startPosition"])) + sign(nxt)
            group = ordered
        out += group
        i = j
    return out


class _Changed(OSError):
    """An exit's checks, read again before it is sent again after a 429, refused it (`Trading._sent`)."""

    def __init__(self, why: str):
        super().__init__(why)
        self.why = why


class Unseen(OSError):
    """THE ACCOUNT'S DEXES NOT ALL READ (`unprotected`): a discovery cut short by Hyperliquid's caps, or more dexes than
    DEXES_READ — its new entries refused as on any read failed; a view still draws its position and gestures."""


class Wanted(LookupError):
    """A view's read of its account that its page did not give (`Trading.shown`): named to the page, never made here."""


class NotShown(ValueError):
    """A read the page gives that is not its session's account's, or not one a view reads: refused, nothing drawn."""


def _agent_signature(sig) -> dict:
    """{r, s, v} as the signer writes it, one canonical form only — else ValueError."""
    r, s, v = (sig or {}).get("r"), (sig or {}).get("s"), (sig or {}).get("v")
    if not (isinstance(r, str) and isinstance(s, str) and r.startswith("0x") and s.startswith("0x") and v in (27, 28)
            and 1 <= int(r, 16) < _N and 1 <= int(s, 16) <= _N // 2):
        raise ValueError("signature")
    return {"r": r, "s": s, "v": v}


class Clock:
    """A REQUEST'S PHASES, TIMED (the Testnet rehearsal of 2026-11-18: a limit placed in 10.7 s, the scene's double in
    5 s — where the real path spends the rest is read in the service's journal, never guessed): each phase its start
    and its length in ms from the request's start; a read batch its bodies, each one's own time, `∥n` sent together."""

    def __init__(self):
        self.t0, self.phases, self.step, self.tag, self.kind = time.perf_counter(), [], "-", "", None

    def add(self, name: str, start: float, detail: str = "") -> None:
        at, took = (start - self.t0) * 1000, (time.perf_counter() - start) * 1000
        self.phases.append(f"{name}@{at:.0f}+{took:.0f}" + (f"[{detail}]" if detail else ""))

    def line(self) -> str:
        return f"{(time.perf_counter() - self.t0) * 1000:.0f}ms" + "".join(f" | {p}" for p in self.phases)


class _Timed:
    """An account's state (`orders.state.State`), each call a phase of the request's clock."""

    def __init__(self, inner, phase):
        self._inner, self._phase = inner, phase

    def __getattr__(self, name):
        got = getattr(self._inner, name)
        if not callable(got):
            return got

        def timed(*a, **k):
            with self._phase("state." + name):
                return got(*a, **k)
        return timed


def _kind(seq: dict) -> str:
    """A SEQUENCE'S GESTURE AS ITS LOG LINES NAME IT: « Modify order »'s cancel and placement « modify »."""
    return "modify" if seq.get("then") or seq.get("replaces") else seq["kind"]


def opened_record(was: dict) -> dict:
    """WHAT AN ENTRY PLACED KEEPS WHILE ITS POSITION LIVES (`state.opened`), from its sequence `was`: its stop, Target,
    instant and side; a limit's orders, size, price and leverage (lot L3); the risk confirmed (lot L4); its stop's cloid,
    what a stop triggered is read by (lot L5) — AND ITS ENTRY'S CLOID, what names its first fill (scene S-A, 2026-11-19: a
    Market's record kept none, only its journal line did, and an open position's fees so far stayed « unknown »)."""
    #: ITS STOP AND ITS TARGET AS IT CARRIES THEM — None when it carries none (framing 74, lot 4)
    return {"stop": was.get("stop"), "target": was.get("target")} | {k: was[k] for k in ("at", "long") + (
        ("gtc", "cloids", "qty", "limit", "leverage") if was.get("gtc") else ())} | {
        #: WITHOUT A STOP (framing 74, lot 4B, R8): no risk — none confirmed, none computed; a stop set later names one
        "risk": was.get("risk") or (f"{D(was['qty']) * abs(D(was['limit']) - D(was['stop'])):f}" if was.get("stop")
                                    else None),
        "stop_cloid": was["cloids"].get("stop"), "cloid": was["cloids"]["entry"],
        #: THE IDEA IT CAME FROM (Testnet switch, 2026-11-19): what takes the idea on the signed path (`ideas.taken`)
        **({"idea": was["idea"]} if was.get("idea") else {})}


def _positions(account_state) -> list:
    """AN ACCOUNT'S POSITIONS ON A DEX, AS HYPERLIQUID LISTS THEM, ELSE UNREAD (Codex adversarial review of bc763510: an
    answer without `assetPositions` on another dex read as flat, its orders never read — the account's pause passed):
    never a missing list taken for « no position »."""
    held = account_state.get("assetPositions") if isinstance(account_state, dict) else None
    if not isinstance(held, list):
        #: `Unseen` (Codex adversarial review of 606cfe0e): new entries refused, the view still drawn — its exits kept
        raise Unseen("clearinghouseState without its positions")
    #: EACH ROW ITS MARKET AND A FINITE SIZE (Codex adversarial review of 2c6c3fec: `[{}]` escaped as a KeyError, a view
    #: and its exits lost)
    for r in held:
        pos = r.get("position") if isinstance(r, dict) else None
        try:
            ok = isinstance(pos, dict) and isinstance(pos.get("coin"), str) and D(str(pos.get("szi"))).is_finite()
        except ArithmeticError:
            ok = False
        if not ok:
            raise Unseen("a position row malformed")
    return held


def held_positions(states: dict, book: list) -> list:
    """THE ACCOUNT'S POSITIONS FOR ITS PAGES (framing 74, lot 1, `account_read`): each dex's (`states`, by its name) as
    Hyperliquid states them — none flat —, its stop the active one that protects it (`protections.stops`, the pause's
    own rule), its Target the active take-profit that would close it; a value not stated None, never zero."""
    out = []
    for st in states.values():
        for r in _positions(st):
            p = r["position"]
            q = D(str(p["szi"]))
            if not q:
                continue
            coin = p["coin"]
            stops = P.stops(coin, q, book)
            tps = [o for o in book if o.get("coin") == coin and _tp(o) and P.state(o, q, book) == P.ACTIVE]
            num = lambda k: D(str(p[k])) if p.get(k) is not None else None                    # noqa: E731
            value = num("positionValue")
            out.append({"coin": coin, "long": q > 0, "size": abs(q), "value": value, "entry": num("entryPx"),
                        "mark": value / abs(q) if value is not None else None, "pnl": num("unrealizedPnl"),
                        "roe": num("returnOnEquity"), "liq": num("liquidationPx"),
                        "lev": (p.get("leverage") or {}).get("value"),
                        "stop": D(str(stops[0]["triggerPx"])) if stops else None,
                        "target": D(str(tps[0]["triggerPx"])) if tps else None,
                        "stop_shown": order_shown(stops[0] if stops else None),
                        "target_shown": order_shown(tps[0] if tps else None)})
    return out


def order_shown(o: "dict | None") -> "dict | None":
    """WHAT A PAGE NAMES OF THE ORDER WHOSE PRICE IT SHOWS — `shown` of « Move stop », « Move Target » —: its id, its
    trigger and its size as Hyperliquid lists them (`o`, a row of `frontendOpenOrders`); `limit`, one never moved
    (`at_limit`)."""
    return {"oid": int(o["oid"]), "px": str(o["triggerPx"]), "sz": str(o["sz"]),
            **({"limit": True} if at_limit(o) else {})} if o and o.get("oid") is not None else None


def line_gestures(rec: "dict | None", book: list, coin: "str | None" = None) -> dict:
    """WHAT A POSITION'S LINE MAY OFFER (framing 74, lot 3: « un bouton visible correspond à un geste encore possible »),
    BY THE RELAY'S OWN RULES (`Trading._manage`), never another: « Move stop » only on a trade whose risk is recorded
    here — its record's risk, or its stop (`rec`, `state.opened`); a position opened elsewhere has none, R7 §1.2 grants
    it close, protect, reduce and its Target only, and the relay refuses the move (« The risk per trade is not read »)
    —; « Move stop » and « Reduce » not while the limit it came from still fills (`AFTER_ENTRY`, its rest resting by the
    cloid its entry recorded). The relay decides each press again on what Hyperliquid holds then: this is what the line
    shows, never a check passed."""
    rec = rec or {}
    filling = bool(rec.get("gtc") and (rec.get("cloids") or {}).get("entry") in {o.get("cloid") for o in book})
    #: « SET TARGET » (framing 74, §4.3; R7 §1.2: any position may be protected) not while its limit fills — its Target
    #: attached to the limit — NOR OVER ANY TAKE-PROFIT RESTING ON ITS MARKET, active or not, the relay's own predicate
    #: (`_set_target`: « A Target is resting »; adversarial review of Set Target, finding 3). NOT MANAGED: no trade of it
    #: recorded here (Portfolio's label, Vincent 2026-11-10)
    tp = coin is not None and any(o.get("coin") == coin and _tp(o) for o in book)
    #: UNDER R8 (Vincent, 2026-11-29; R8 §2.1 corrected): A MANUAL TRADE'S STOP MOVED AT ANY TIME, bounded by the
    #: price's side alone — any position's, opened here or elsewhere —, AND REMOVED; a strategy's never removed, its
    #: move bounded by its risk; « Remove Target » any position's, under R7 too (R7 never requires a Target)
    from .revision import stop_optional
    free = stop_optional() and not strategy_trade(rec)
    return {"move_stop": (free or bool(rec.get("risk") or rec.get("stop"))) and not filling, "reduce": not filling,
            "set_target": not filling and not tp, "managed": bool(rec),
            "remove_stop": free and not filling, "remove_target": not filling}


#: WHAT CLASSIFIES A PROTECTION (`protections.is_stop`, `state`): booleans as Hyperliquid states them, never a truthy
#: string (Codex adversarial review of 2c6c3fec: « "false" » read as a stop, the pause passed)
_ORDER_FLAGS = ("isTrigger", "reduceOnly", "isPositionTpsl")


def _orders(orders) -> list:
    """An account's open orders on a dex, each naming its market, its type and its flags as booleans — else Unseen."""
    if not isinstance(orders, list) or not all(
            isinstance(o, dict) and isinstance(o.get("coin"), str) and isinstance(o.get("orderType", ""), str)
            and all(isinstance(o.get(k, False), bool) for k in _ORDER_FLAGS) for o in orders):
        raise Unseen("frontendOpenOrders malformed")
    return orders


class _Facts(dict):
    """A STEP'S FACTS (`Trading._facts`): what is not read yet (`later`) read at its first use, in the request that
    asks it — never a value made up for it."""

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.later = {}

    def __missing__(self, key):
        if key not in self.later:
            raise KeyError(key)
        self[key] = got = self.later.pop(key)()
        return got


class Trading:
    def __init__(self, root, *, net: str, signer: str, hl, clock=time.time, desk=None, cap_usd=None, go=None,
                 release=None):
        if net not in ("testnet", "mainnet"):
            raise ValueError(f"{net!r}: testnet, or mainnet on Vincent's GO")
        #: MAINNET: THE RELEASE PROVEN TO START (`mainnet_go.started`: its files the commit's, root's, not writable by this
        #: service) — NO GO ASKED HERE (Vincent's objection to #1490: a GO ended must not keep a restarted service from
        #: closing a position); THE GO READ AT EACH REQUEST THAT ENABLES TRADING OR ADDS EXPOSURE (`_not_open`,
        #: `_exposure_refused`), so that its removal or its end stops every entry at once, never an exit
        self._go = None
        if net == "mainnet":
            from openinterests.orders import mainnet_go
            if go is None:
                try:
                    first = mainnet_go.started(root=release)
                except mainnet_go.NotAuthorized as exc:
                    raise ValueError(f"mainnet: {exc}") from None
                commit, origin = first["commit"], first["origin"]

                def go():
                    return mainnet_go.read_go(commit=commit, origin=origin, now_s=self.clock())
            self._go = go
        self.root, self.net, self.signer, self.hl, self.clock, self.sleep = root, net, signer, hl, clock, time.sleep
        #: THE DESK, whose ticket's figures an entry sends (`entry_plan`, `entry_still`); `cap_usd`, a scene's bound on
        #: an entry's value (`scripts/wallet/serve_local.py`: Vincent's GO, $20 an order), none in the product
        self.desk, self.cap_usd, self._meta = desk, cap_usd, {}
        self._preps, self._approvals, self._lock, self._kept = {}, {}, threading.Lock(), {}
        #: EACH ACCOUNT'S SENDS, COUNTED (`_exchange`)
        self._sends = {}
        #: EACH ACCOUNT'S VIEWS' READS OF IT, BODIES ONLY, WHEN LAST MADE (`shown`): what its next first ask names at once
        #: (`said`) — those of ASKED_MS, MAX_SHOWN at most
        self._asked = {}
        #: ONE APPROVAL AT A TIME, sent, read back and recorded (Codex adversarial review of 2d64fcdc: a « Renew » of
        #: another session landing inside a « Disable trading » left its new agent approved and unrecorded)
        self._approving = threading.Lock()
        #: EACH SESSION'S AGENT AS ITS SIGNER REGISTERED IT (`REGISTER_PATH`), until its approval asks it, five minutes
        self._registered = {}
        #: EACH ACCOUNT'S LAST READ OF ITS APPROVALS IN DOUBT (`_settled`): when it began, and it
        self._doubts = {}
        #: THE AGENTS' LIST LAST READ FOR SETTINGS, an account's `{at, listed}` (`agent_listed`)
        self._listings = {}
        #: A REQUEST'S READS, KEPT FOR THAT REQUEST ONLY (`reading`) and forgotten at each send
        self._tl = threading.local()
        #: THE MACHINE'S ONE READ BUDGET (`orders.budget`), every request to Hyperliquid written in it; EACH ACCOUNT'S PAGE'S
        #: LAST READS (`given`)
        self.budget, self._given = B.Budget(root, clock=clock), {}
        #: EACH ACCOUNT'S MODE (`MODE_MS`)
        self._modes = {}
        #: THIS PROCESS, NAMED (`_unsure`): a step given to sign by another — before a restart — has no relay here that
        #: may still send it
        self._boot = secrets.token_hex(8)
        #: THE ACCOUNTS WHOSE JOURNAL IS BEING RECONCILED (`reconcile_soon`): one pass at a time each
        self._reconciling = set()
        #: THE ACCOUNTS WHOSE HISTORY INSIGHTS ARE BEING COMPUTED (`insights_soon`): one pass at a time each
        self._insighting = set()
        #: WHAT EACH ACCOUNT'S LAST ENTRY LEARNT ITS JOURNEY COSTS (`_press_room`)
        self._held_seen = {}
        #: THE ACCOUNTS WHOSE PRESS IS UNDER WAY (`_step`): one at a time each
        self._pressing = set()

    # -- Hyperliquid read: at once, each body once a request, never across a send ---------------------------------------

    @contextlib.contextmanager
    def reading(self, account: "str | None" = None):
        """A REQUEST'S READS, EACH BODY READ ONCE (the pause beside the facts, a view's position and orders): kept until
        the request ends, forgotten at every send (`_exchange`) — a read-back is never a read made before its action.
        `account`: a view's — its position and orders as the account's last relay read them back, within KEPT_MS and
        no send of it since (`_keep_read_back`) — FOR EVERY ROUND OF THE VIEW WITHIN IT, NEVER ITS FIRST ONLY (Testnet
        session of 2026-11-23, 08:14:32: the first round after a close, lacking the pause's reads, asked its page to
        read again and took the read-back away; the next round drew the position its page still gave): dropped by its
        age and by the account's next send (`_exchange`), never by a round that does not draw."""
        outer, back = getattr(self._tl, "memo", None), getattr(self._tl, "back", None)
        kept = self._kept.get(account) if account else None
        fresh = dict(kept[1]) if kept and self._ms() - kept[0] <= KEPT_MS else {}
        self._tl.memo = fresh if outer is None else outer
        #: WHAT THE PAGE GIVES IN THE SAME REQUEST, READ AFTER IT, IS THE VIEW'S (a page reloaded within KEPT_MS, the
        #: position changed meanwhile): the read-back fills only the bodies it does not give (`_read`)
        self._tl.back = set(fresh) if outer is None else back
        try:
            yield
        finally:
            self._tl.memo, self._tl.back = outer, back

    @contextlib.contextmanager
    def shown(self, account: str, reads, *, fill: bool = False, kept: "dict | None" = None, once=()):
        """A VIEW OF THE SESSION'S ACCOUNT FROM ITS BROWSER'S READS (lot L5; mandate §4.3: its live state read by its page
        at Hyperliquid, given here for that display only): within, a read naming the account is the one the page gave —
        never made here —; one not given is named (`wanted`) and raises `Wanted`. Each given must be `[body, answer]`, of a
        kind a view reads, naming the session's account exactly — else ValueError, nothing drawn. Kept for its page's
        next display only (`given`), never a gesture's: a gesture reads Hyperliquid itself. `fill`: one not given is read
        here (a ticket drawn after a change, from what its page last gave, `Desk._answer_view`). `kept`: reads its page
        gave lately (`given`), served for the bodies it does not give now — never named among those it used, so that its
        next view does not make them again (the browser's reads of 2026-11-20: a figure that needs them once a minute,
        not every 5 s); `once`: the kinds never named among those used, read only when asked (`want`)."""
        if reads is not None and not (isinstance(reads, list) and len(reads) <= MAX_SHOWN):
            raise NotShown("reads")
        given = {}
        for pair in reads or ():
            if not (isinstance(pair, list) and len(pair) == 2 and isinstance(pair[0], dict)
                    and pair[0].get("type") in SHOWN and pair[0].get("user") == account):
                raise NotShown("read")
            given[json.dumps(pair[0], sort_keys=True)] = pair[1]
        outer = getattr(self._tl, "shown", None)
        self._tl.shown = got = {"account": account, "given": given, "wanted": [], "used": [], "fill": fill,
                                "kept": kept or {}, "once": set(once), "took": set(), "filled": {}, "seen": set()}
        try:
            yield got
            if not got["wanted"] and got["seen"]:
                #: EVERY READ OF ITS ACCOUNT THIS VIEW MADE — given, kept, or the relay's read-back's; bodies only, never an
                #: answer —, BESIDE THOSE ITS RECENT VIEWS MADE (a close's view, the ticket's again: the reads its view of
                #: the position never made): its next first ask names them at once (`said`)
                now = self._ms()
                with self._lock:
                    mine = {k: at for k, at in (self._asked.get(account) or {}).items() if now - at <= ASKED_MS}
                    mine.update((k, now) for k in got["seen"])
                    self._asked[account] = dict(sorted(mine.items(), key=lambda kv: -kv[1])[:MAX_SHOWN])
            if not fill:
                #: ONLY WHAT THE VIEW TOOK OF THEM (security review of 12abc8c6): never a body the page sent unasked
                self._keep_given(account, {k: given[k] for k in got["took"] if k in given})
            else:
                #: WHAT A TICKET DRAWN AFTER A CHANGE READ HERE, KEPT AS ITS PAGE'S READS ARE (framing 67, « Recommandation »
                #: 4a: its free margin read again for each change — 24 a change — when its page had not given it within
                #: GIVEN_MS): its next change draws it — a display, GIVEN_MS at most, dropped by the account's next send
                self._keep_given(account, got["filled"])
        finally:
            self._tl.shown = outer

    def _keep_given(self, account: str, rows: dict) -> None:
        """`rows` kept for `account`, each aged on its own: past GIVEN_MS dropped, every account's; at most MAX_SHOWN an
        account, none larger than GIVEN_ONE_BYTES, GIVEN_BYTES in all — the oldest dropped first."""
        now = self._ms()
        sized = {k: (now, v, len(json.dumps(v))) for k, v in rows.items()}
        with self._lock:
            mine = self._given.setdefault(account, {})
            mine.update((k, row) for k, row in sized.items() if row[2] <= GIVEN_ONE_BYTES)
            every = sorted(((row[0], a, k) for a, kept in self._given.items() for k, row in kept.items()), reverse=True)
            total, mine_n = 0, {}
            for at, a, k in every:                      # newest first: what passes a bound, and anything older, dropped
                total += self._given[a][k][2]
                mine_n[a] = mine_n.get(a, 0) + 1
                if now - at > GIVEN_MS or total > GIVEN_BYTES or mine_n[a] > MAX_SHOWN:
                    del self._given[a][k]
            for a in [a for a, kept in self._given.items() if not kept]:
                del self._given[a]

    def given(self, account: str, kind: "str | None" = None) -> dict:
        """WHAT THE ACCOUNT'S PAGE LATELY GAVE OF ITS READS (`shown`), each within GIVEN_MS and no send of it since — `kind`
        alone if named — for a ticket drawn after a change, its banner, a figure read once a minute (mandate §4.3: the
        account's live state its browser's; the weights of 2026-11-20: 232 units of each ticket read by the server),
        never for a gesture."""
        now = self._ms()
        with self._lock:
            rows = dict(self._given.get(account) or {})
        return {k: v for k, (at, v, _n) in rows.items() if now - at <= GIVEN_MS and (kind is None or f'"type": "{kind}"' in k)}

    def stale(self, body: dict) -> bool:
        """A read of the request's view served from what its page gave lately (`kept`), not given now."""
        shown, key = getattr(self._tl, "shown", None), json.dumps(body, sort_keys=True)
        return shown is not None and key not in shown["given"] and key in shown["kept"]

    def want(self, body: dict) -> None:
        """A read the view needs fresh from its page (`shown`): named to it, `Wanted`."""
        shown = getattr(self._tl, "shown", None)
        if shown is not None:
            shown["wanted"] += [] if body in shown["wanted"] else [body]
            raise Wanted(body["type"])

    def said(self, got: dict, out: dict) -> dict:
        """A view of its browser's reads (`shown`): the reads still to make and where, else `out` and the reads it used —
        the page's next ones."""
        if got["wanted"]:
            wanted = got["wanted"]
            if not got["given"]:
                #: ITS FIRST ASK — NOTHING GIVEN, A VIEW AFTER A GESTURE (`oiSigned.end`) —: EVERY READ OF ITS ACCOUNT ITS
                #: LAST VIEW MADE NAMED AT ONCE (Testnet journey of 2026-11-24: 2 to 4 rounds of its page's reads,
                #: 0.45–0.69 s each, each answer naming the first read it lacked) — the relay's read-back's too: a view
                #: reads its position again after its orders (`reading`'s memo forgotten), and its page's read is now's
                now = self._ms()
                with self._lock:
                    last = [k for k, at in sorted((self._asked.get(got["account"]) or {}).items(), key=lambda kv: -kv[1])
                            if now - at <= ASKED_MS][:ASKED_NAMED]
                wanted = wanted + [b for b in (json.loads(k) for k in last) if b not in wanted]
            return {"reads": wanted, "info": ENDPOINTS[self.net] + "/info"}
        return {**out, "used": got["used"]}

    @contextlib.contextmanager
    def timed(self):
        """A REQUEST'S CLOCK (`Clock`): the phases timed within it, the outer one's if any."""
        outer = getattr(self._tl, "clock", None)
        self._tl.clock = outer or Clock()
        try:
            yield self._tl.clock
        finally:
            self._tl.clock = outer

    @contextlib.contextmanager
    def _phase(self, name: str, detail: str = ""):
        clock, start = getattr(self._tl, "clock", None), time.perf_counter()
        try:
            yield
        finally:
            if clock is not None:
                clock.add(name, start, detail)

    @contextlib.contextmanager
    def _tagged(self, tag: str):
        """The reads within named `read:<tag>` on the request's clock (`facts`, `checks`, `readback`, `pause`)."""
        clock = getattr(self._tl, "clock", None)
        was = clock.tag if clock else ""
        if clock:
            clock.tag = tag
        try:
            yield
        finally:
            if clock:
                clock.tag = was

    def _step_named(self, step, kind=None) -> None:
        clock = getattr(self._tl, "clock", None)
        if clock is not None:
            clock.step, clock.kind = clock.step if clock.step != "-" else step, clock.kind or kind

    def _info_timed(self, body: dict, held=None) -> tuple:
        start = time.perf_counter()
        #: A READ FAILED KEEPS WHAT IT HELD (Codex adversarial review of 748fe5c2: an answer lost may have been weighed by
        #: Hyperliquid in full)
        try:
            got = self.hl.info(body)
        except B.RateLimited:
            self.budget.hot(HOT_S)
            raise
        took = time.perf_counter() - start
        self.budget.answered(body, got, held)
        return got, took

    def _read(self, bodies: list, *, urgent: bool = False):
        """THE READS OF `bodies`, SENT TOGETHER: a callable that waits for them and returns their answers in order — a
        read refused raises (unread is never a fact). Those the request already made are not made again. Those sent
        written first in the machine's minute (`orders.budget`): an exit's (`urgent`) never refused, an entry's refused
        at the reserve — `Busy`, nothing read."""
        memo, clock = getattr(self._tl, "memo", None), getattr(self._tl, "clock", None)
        keys = [json.dumps(b, sort_keys=True) for b in bodies]
        start, tag = time.perf_counter(), clock and clock.tag
        #: EACH READ KEPT AS IT IS SENT (the desk's balance joins the relay's checks still in flight), never twice — the
        #: relay's read-back never over what the view's page gave (`reading`)
        shown, back = getattr(self._tl, "shown", None), getattr(self._tl, "back", None) or ()
        had = {i: memo[k] for i, k in enumerate(keys) if memo is not None and k in memo
               and not (k in back and shown is not None and k in shown["given"])}
        #: THE SAME BODY TWICE IN ONE BATCH, READ ONCE (the weights of 2026-11-20: a view's position and orders beside the
        #: pause's same two, each read twice by the server and by the page)
        first = {}
        same = {i: first.setdefault(k, i) for i, k in enumerate(keys) if i not in had}
        same = {i: j for i, j in same.items() if i != j}
        if shown is not None:
            #: A VIEW'S READ OF ITS ACCOUNT: the browser's (`shown`), else named to it — never made here
            ours = [i for i in range(len(keys)) if bodies[i].get("user") == shown["account"]]
            shown["seen"].update(keys[i] for i in ours)
            lost = [bodies[i] for i in ours if i not in had and i not in same and keys[i] not in shown["given"]
                    and keys[i] not in shown["kept"]]
            if lost and not shown["fill"]:
                for b in lost:
                    shown["wanted"] += [] if b in shown["wanted"] else [b]
                raise Wanted(lost[0]["type"])
            for i in ours:
                if bodies[i] in lost:
                    continue                            # `fill`: read here
                given = keys[i] in shown["given"]
                if given:
                    shown["took"].add(keys[i])
                if given and bodies[i]["type"] not in shown["once"]:
                    shown["used"] += [bodies[i]] if bodies[i] not in shown["used"] else []
                if i not in had and i not in same:
                    had[i] = Future()
                    had[i].set_result(((shown["given"] if given else shown["kept"])[keys[i]], 0.0))
        miss = [i for i in range(len(keys)) if i not in had and i not in same]
        held = dict(zip(miss, self.budget.charge([bodies[i] for i in miss], urgent=urgent)))
        sent = {i: _READS.submit(self._info_timed, bodies[i], held[i]) for i in miss} if len(miss) > 1 or memo is not None \
            else {}
        if memo is not None:
            memo.update((keys[i], f) for i, f in sent.items())

        def answers() -> list:
            out, took = [], []
            for i in range(len(keys)):
                if i in same:
                    out.append(out[same[i]])
                    continue
                if i in had:
                    took.append(f"{bodies[i]['type']}={'memo' if had[i].done() else 'shared'}")
                got, dt = (had.get(i) or sent[i]).result() if i in had or i in sent else self._info_timed(bodies[i],
                                                                                                         held.get(i))
                out.append(got)
                if shown is not None and shown["fill"] and i in miss and bodies[i] in lost:
                    #: `fill`: read here, kept as its page's (`shown`) — a view's context made without the cell gets one
                    #: (tests/test_orders_relay_retires.py: a KeyError escaped the read itself)
                    shown.setdefault("filled", {})[keys[i]] = got
                if i not in had:
                    took.append(f"{bodies[i]['type']}={dt * 1000:.0f}")
            if clock is not None:
                clock.add("read" + (tag and ":" + tag), start, " ".join(took) + (f" ∥{len(sent)}" if len(sent) > 1
                                                                                  else ""))
            return out
        return answers

    def _info(self, body: dict, *, urgent: bool = False):
        return self._read([body], urgent=urgent)()[0]

    def _soon(self, bodies: list, *, urgent: bool = False) -> None:
        """READS A PHASE WILL MAKE, SENT NOW, TOGETHER (Testnet journey of 2026-11-24: an exit's reads made one after
        another, 0.26 s each — Move Target 5.19 s, Close 6.09 s, Cancel order 8.36 s against the 5 s): their answers taken
        from the request's reads (`reading`) by the reads that need them, as before — none more, none fewer, each
        written in the machine's minute as that read would be (`urgent` its own). Outside a request's reads: nothing."""
        if bodies and getattr(self._tl, "memo", None) is not None:
            self._read(bodies, urgent=urgent)

    def held(self, body: dict):
        """A READ THE REQUEST ALREADY HAS — given by its view's browser (`shown`), or made in this request (`reading`) —,
        else None: never asked of the page nor made here (scene S-A rehearsal, Codex adversarial review of 3273ce2b: a
        figure for display only never makes a view wait on a read of its own)."""
        key = json.dumps(body, sort_keys=True)
        shown = getattr(self._tl, "shown", None)
        if shown is not None and body.get("user") == shown["account"] and key in shown["given"]:
            shown["used"] += [body] if body not in shown["used"] and body["type"] not in shown["once"] else []
            shown["took"].add(key)
            return shown["given"][key]
        if shown is not None and body.get("user") == shown["account"] and key in shown["kept"]:
            return shown["kept"][key]
        memo = getattr(self._tl, "memo", None)
        try:                                            # answered already, never waited for (Codex re-pass on d87fc19e)
            return memo[key].result()[0] if memo is not None and key in memo and memo[key].done() else None
        except Exception:                                   # noqa: BLE001 — a read failed: none, never a figure
            return None

    def _forget(self) -> None:
        """Every read the request kept forgotten: what follows is read anew."""
        memo = getattr(self._tl, "memo", None)
        if memo is not None:
            memo.clear()

    def _exchange(self, payload: dict, account: str, *, admitted: bool = False, wait_s: float = ANSWER_S):
        """A SIGNED ACTION SENT, every read the request kept forgotten first — its read-back is read after it; the
        account's last read-back no longer what a view draws (`reading`)."""
        self._forget()
        self._kept.pop(account, None)
        with self._lock:
            self._given.pop(account, None)
            #: ITS SENDS COUNTED (`_then`, `_serve_step`): a read-back made before the last of them never serves a check
            self._sends[account] = self._sends.get(account, 0) + 1
        a = payload.get("action") or {}
        if not admitted:
            self.budget.action(a)                        # an exit's: counted, never held back past its expiry
        kind = str(a.get("type"))
        with self._phase("exchange", kind):
            try:
                with answer_within(wait_s):
                    answer = self.hl.exchange(payload)
            except B.RateLimited:
                self.budget.hot(HOT_S)
                raise
        #: A DIAGNOSTIC NEVER REPLACES THE ANSWER (Codex adversarial reviews of 91761438 and 2fb8fe58): the action is
        #: sent — neither reading the refusal nor writing it to the log may raise past here
        try:
            said = refusal_said(answer)
            if said:
                _log.info("orders %s exchange %s refused by Hyperliquid: %s", account[:10], kind, said)
        except Exception:                               # noqa: BLE001
            pass
        return answer

    def _ms(self) -> int:
        return int(self.clock() * 1000)

    def _trader(self) -> "str | None":
        """The account whose trader this service drives, as its state on the trading network names it, lower-cased —
        none once the trader is stopped (Testnet switch, lot B: `request.no_trader`), M4's refusal then no one's."""
        from openinterests.account import request
        if request.no_trader():
            return None
        from openinterests.account.files import configured
        got = configured(self.root, self.net)
        return got.lower() if isinstance(got, str) else None

    def _state(self, account: str) -> state.State:
        return _Timed(state.State(self.root, account, self.net), self._phase)

    def _keep(self, table: dict, record: dict) -> str:
        ident = secrets.token_hex(16)
        with self._lock:
            now = self._ms()
            for k in [k for k, v in table.items() if v["end"] <= now]:
                del table[k]
            table[ident] = record
        return ident

    def _take(self, table: dict, ident) -> "dict | None":
        with self._lock:
            return table.pop(ident, None) if isinstance(ident, str) else None

    #: THE TWO RECOVERIES, methods so that test code alone replaces them in its own process (as `siwe.SignIn._recover`)
    def _recover_typed(self, typed: dict, sig: dict) -> str:
        return A.recover(typed, sig)

    def _recover_l1(self, prep: dict, sig: dict) -> str:
        from eth_account import Account
        from eth_account.messages import encode_typed_data
        from hyperliquid.utils.signing import action_hash, construct_phantom_agent, l1_payload
        digest = action_hash(prep["action"], None, prep["nonce"], prep["end"])
        data = l1_payload(construct_phantom_agent(digest, self.net == "mainnet"))
        vrs = (sig["v"], int(sig["r"], 16), int(sig["s"], 16))
        return Account.recover_message(encode_typed_data(full_message=data), vrs=vrs).lower()

    def answer(self, method: str, path: str, query: dict, body: dict, headers, store) -> tuple:
        """(status, JSON body, extra headers) of one of the routes; `store` the sessions'."""
        if method == "GET" and path == PREPARED_PATH:
            return self._prepared((query.get("id") or [""])[0], headers, store)
        if path == NOSTOP_PATH and (query.get("fresh") or [""])[0] == "1":
            #: THE ACCOUNT'S LINES READ AGAIN (framing 74, lot 3): its page's own reads now, never its last ones (`_route`)
            body = dict(body or {}, fresh=True)
        with self.timed() as clock:
            got, account = self._answer(method, path, body, headers, store)
        if account and path in (PREPARE_PATH, RELAY_PATH):
            #: ONE LINE A STEP, ITS PHASES TIMED (`Clock`): never a key, a signature, an action
            out = got[1]
            #: A STEP DONE WITHOUT A NEXT ONE — a leverage set alone, `{"ok": true}` — READS « ok » (Mainnet's first trade,
            #: 2026-11-25 14:28:40: read « refused » over its 12 bytes); a refusal says why on its own line
            said = ("wait" if out.get("wait") else "next" if out.get("next") else "id" if out.get("id") else
                    "done" if out.get("done") else "ok" if out.get("ok") is True and got[0] == 200 else "refused")
            _log.info("orders timing %s %s %s step=%s %s %s %s", account[:10], path.rsplit("/", 1)[-1],
                      clock.kind or body.get("gesture") or "leverage", clock.step, got[0], said, clock.line())
            if said == "refused":
                _log.info("orders %s %s refused: %s", account[:10], path.rsplit("/", 1)[-1],
                          str(out.get("say") or "no reason said")[:160])
        return got

    def _answer(self, method, path, body, headers, store) -> tuple:
        cookie = "; ".join(headers.get_all("Cookie") or ())
        tokens = sessions._cookie_values(cookie, sessions.COOKIE_NAME)
        key = sessions.digest(tokens[0]) if len(tokens) == 1 else None
        with self._phase("session"):
            record = store.record(key) if key else None
        if record is None:
            return (401, {"say": "Not signed in."}, []), None
        if record["address"] == self._trader():
            #: THE ACCOUNT WHOSE TRADER THIS SERVICE DRIVES KEEPS TODAY'S PATH (security review 2026-11-18, M4): never an
            #: agent of its own beside its trader's, never a signed action
            return (403, {"say": "Not available for this account."}, []), None
        account, own = record["address"], self._state(record["address"])
        why = self._not_open(path, body, account)
        if why:
            return (403, {"say": why}, []), account
        if path == REGISTER_PATH:
            return self._register(headers, key, account, body), account
        try:
            with self.reading():
                got = self._route(method, path, body, key, record, account, own)
        except ValueError:
            got = 400, {"say": "Refused."}, []
        except B.Waiting as later:                       # an entry's press still claiming its room: a wait
            got = 200, {"wait": later.ms}, []
        except B.Busy as busy:                           # an entry's reads past the read budget's reserve: none made
            got = 409, {"say": str(busy)}, []
        except (OSError, KeyError, TypeError) as exc:    # Hyperliquid unread or unanswered: nothing said done
            _log.info("orders %s %s: unavailable (%s: %s)", path, body.get("gesture"), type(exc).__name__, exc)
            got = 502, {"say": "Unavailable.", "unknown": path == RELAY_PATH}, []
        #: EACH GESTURE'S REFUSAL AND END, IN THE SERVICE'S LOG (L3 + L4 scene, 2026-11-18: a « Modify order » on the
        #: Target refused at its press left no trace of why — its toast only): never a key, a signature, an action
        if path in (PREPARE_PATH, RELAY_PATH) and (got[0] != 200 or got[1].get("done")):
            clock = getattr(self._tl, "clock", None)
            _log.info("orders %s %s %s: %s %s", account[:10], path.rsplit("/", 1)[-1],
                      body.get("gesture") or (clock and clock.kind) or "", got[0], got[1].get("say"))
        return got, account

    def _disabling(self, body) -> bool:
        """THE APPROVAL KEPT UNDER THIS ID ENDS A « DISABLE TRADING » (made by DISABLE_PATH, `off`), read without taking
        it (adversarial review of #1706: its approve was refused by its path alone, the agent left approved)."""
        ident = (body or {}).get("id")
        with self._lock:
            kept = self._approvals.get(ident) if isinstance(ident, str) else None
        return bool(kept and kept.get("off"))

    def _not_open(self, path: str, body: dict, account: str) -> "str | None":
        """ON MAINNET, WHAT ENABLES TRADING OR ENTERS ASKS THE GO IN FORCE NOW (Vincent, 2026-11-22: « mon essai privé,
        limité au compte et aux bornes de mon futur GO […] Le mot de passe ne doit pas être la seule restriction ») —
        no GO, or a trial's for other accounts: refused, said. An exit, a read, « Disable trading » never: an account
        holding a position always closes it."""
        if self._go is None:
            return None
        entering = path in (APPROVAL_PATH, REGISTER_PATH) or (path == APPROVE_PATH and not self._disabling(body)) or (
            path == PREPARE_PATH and (body or {}).get("gesture") in ("enter", "modify"))
        if not entering:
            return None
        from openinterests.orders import mainnet_go
        try:
            go = self._go()
        except mainnet_go.NotAuthorized as exc:
            _log.info("orders %s: trading not open (%s)", account[:10], exc)
            return "Trading is not open."
        if go["accounts"] is not None and account.lower() not in go["accounts"]:
            return "Trading is not open for this account."
        return None

    def _exposure_refused(self, p, seq) -> "str | None":
        """ON MAINNET, A STEP THAT ADDS EXPOSURE — an entry's order, or « Modify order » replacing the resting limit —
        ASKS THE GO IN FORCE NOW, at the signer's fetch and again at its relay: none, a trial not naming the account,
        or the step's value above its bound — refused, said. Its protections, a stop or a Target moved, any exit: never."""
        if self._go is None:
            return None
        adds = p["step"] == S.ENTRY or (p["step"] == S.MODIFY and seq.get("order")
                                       and seq["mods"][seq["i"]]["role"] == "entry")
        if not adds:
            return None
        from openinterests.orders import mainnet_go
        try:
            go = self._go()
        except mainnet_go.NotAuthorized as exc:
            _log.info("orders %s: trading not open (%s)", p["account"][:10], exc)
            return "Trading is not open."
        if go["accounts"] is not None and p["account"].lower() not in go["accounts"]:
            return "Trading is not open for this account."
        cap = self._cap()
        a = p.get("action") or {}
        wires = [w for w in a.get("orders") or ()] + [m.get("order") or {} for m in a.get("modifies") or ()]
        try:
            value = sum((D(w["s"]) * D(w["p"]) for w in wires if not w.get("r")), D(0))
        except (KeyError, TypeError, ArithmeticError, ValueError):
            return "Refused."                                # unread: never sent on a guess
        if cap is not None and value > cap:
            return f"Above ${cap} an order"
        return None

    def _cap(self):
        """THE BOUND ON AN ENTRY'S VALUE: a scene's (`cap_usd`), and on Mainnet the GO's (`max_order_usd`) — the lower."""
        caps = [D(str(self.cap_usd))] if self.cap_usd is not None else []
        if self._go is not None:
            from openinterests.orders import mainnet_go
            try:
                bound = self._go()["max_order_usd"]
            except mainnet_go.NotAuthorized:
                bound = D(0)                        # no GO in force: no entry of any value
            if bound is not None:
                caps.append(D(bound))
        return min(caps) if caps else None

    def _route(self, method, path, body, key, record, account, own) -> tuple:
        if path == NOSTOP_PATH:
            #: AN ACCOUNT TRADING HERE ONLY (its new entries are the ones paused): none enabled, nothing read; else read
            #: by its browser (lot L5, `shown`)
            if not self.enabled(account):
                #: NOR ITS TOP BAR (framing 74, lot 1): none drawn — an agent expired meanwhile takes it away
                return 200, {"coins": [], "account": None}, []
            #: FROM WHAT ITS PAGE LATELY GAVE (`given`; the browser's reads of 2026-11-20: the banner computed twice a
            #: minute beside the view's own) — only what it did not, asked of it. ITS LINES READ AGAIN (`fresh`, framing
            #: 74, lot 3, §4.3: the top bar's list at its opening, then while it is open; criterion 9 — a position closed
            #: elsewhere leaves it at that read): none of its last reads served, each read by its page now
            kept = {} if body.get("fresh") else self.given(account)
            with self.shown(account, body.get("reads"), kept=kept) as got:
                try:
                    out = {"coins": self.unprotected(account)}
                    #: AND THE ACCOUNT FOR ITS TOP BAR (framing 74, lot 1): its positions and its Available, from the
                    #: same reads and its mode and spot state — a display: not stated, none drawn, the coins kept
                    with contextlib.suppress(Unseen, ArithmeticError, KeyError, TypeError, ValueError):
                        out["account"] = self.account_read(account)
                except Wanted:
                    out = {}
            return 200, self.said(got, out), []
        if method == "GET":
            return 200, {"account": account, "signer": self.signer, "agent": self._settled(account, own),
                         "until": A.valid_until(self._ms()), "revoke": REVOKE[self.net]}, []
        if path in (APPROVAL_PATH, DISABLE_PATH):
            #: THE AGENT ITS SIGNER REGISTERED FOR THIS SESSION (I3), once — never an address the page sends; « DISABLE
            #: TRADING », AN ADDRESS NO KEY EXISTS FOR: 160 random bits, made here, kept nowhere
            #: — never late: an end one millisecond away refused it now and then (full proof of d3a130dc, 2026-12-23)
            if path == DISABLE_PATH:
                agent = "0x" + secrets.token_hex(20)
            else:
                with self._lock:
                    mine = self._registered.pop(key, None)
                if mine is None or mine["end"] <= self._ms():
                    return 409, {"say": "Refused."}, []
                agent = mine["agent"]
            action, typed = A.approval(agent, chain_id=record["chain_id"], network=self.net,
                                       now_ms=self._ms())
            ident = self._keep(self._approvals, {"key": key, "action": action, "typed": typed, "off": path == DISABLE_PATH,
                                                 "end": self._ms() + APPROVAL_MS})
            return 200, {"id": ident, "typed": typed}, []
        if path == APPROVE_PATH:
            return self._approve(self._take(self._approvals, body.get("id")), key, account, body, own)
        if path == PREPARE_PATH:
            return self._prepare(key, account, body, own)
        return self._relay(self._take(self._preps, body.get("id")), key, account, body, own)

    def _register(self, headers, key, account, body) -> tuple:
        """THE SIGNER'S AGENT, REGISTERED BY THE SIGNER ITSELF (security review 2026-11-18, I3: a page script swapped its
        own address into the approval and held an approved key, page closed): a POST from the signer's origin exactly,
        same-site (its subdomain; this Mac's other port), carrying the session's cookie — which a page script can neither
        read nor send from that origin. The account the signer was asked for is the session's; the address a key's."""
        sites = headers.get_all("Sec-Fetch-Site") or []
        agent = body.get("agent")
        if (headers.get_all("Origin") or []) != [self.signer] or sites not in ([], ["same-site"]) \
                or body.get("account") != account or not isinstance(agent, str) or not _ADDRESS.fullmatch(agent):
            return 409, {"say": "Refused."}, []
        with self._lock:
            now = self._ms()
            for k in [k for k, v in self._registered.items() if v["end"] <= now]:
                del self._registered[k]
            self._registered[key] = {"agent": agent, "end": now + APPROVAL_MS}
        return 200, {"ok": True}, [("Access-Control-Allow-Origin", self.signer),
                                   ("Access-Control-Allow-Credentials", "true"), ("Vary", "Origin")]

    def _approve(self, a, key, account, body, own) -> tuple:
        if a is None or a["key"] != key or a["end"] <= self._ms():
            return 409, {"say": "Refused."}, []
        with self._approving:
            return self._approved(a, account, body, own)

    def _approved(self, a, account, body, own) -> tuple:
        sig = A.split(body.get("signature"))
        if self._recover_typed(a["typed"], sig) != account:
            return 401, {"say": "Not signed by this account."}, []
        agent = a["action"]["agentAddress"]
        #: WRITTEN BEFORE IT IS SENT (`state.asking`): applied and never heard of, the next key check finds it. Unwritable:
        #: not sent, the agent in use stays — « DISABLE TRADING » SENT ALL THE SAME, a stop never held back by our disk
        with contextlib.suppress(*((OSError, ValueError) if a["off"] else ())):
            own.ask({"agent": agent, "off": a["off"], "at": self._ms()})
        try:
            sent = self._exchange({"action": a["action"], "nonce": a["action"]["nonce"], "signature": sig,
                                     "vaultAddress": None, "expiresAfter": None}, account)
        except B.Busy:                                   # not sent, or refused by a 429: nothing done, no doubt left
            own.unask([agent])
            raise
        except OSError:
            sent = None                                  # its answer lost: the listing says (Codex review of ae9a7ecd)
        if sent is not None and (not isinstance(sent, dict) or sent.get("status") != "ok"):
            own.unask([agent])
            return 409, {"say": "Refused by Hyperliquid."}, []
        #: ACCEPTED BY HYPERLIQUID, THE AGENT IS APPROVED (Codex adversarial review of 7c67962d): its listing read back
        #: gives its end; unread or not yet listed, the end asked — an approval accepted is never said « not enabled ».
        #: Its answer lost: approved if listed, else unknown — asked after at each key check (`_settled`)
        try:
            read = A.read_back(self._info({"type": "extraAgents", "user": account}, urgent=True), agent)
        except (OSError, KeyError, TypeError):
            read = None
        if read is None and sent is None:
            return 502, {"say": "Unavailable.", "unknown": True}, []
        read = None if a["off"] else read or {"address": agent, "valid_until": A.valid_until(a["action"]["nonce"])}
        own.set_agent(read, accepted_ms=self._ms())
        with self._lock:
            self._listings.pop(account, None)
        return 200, {"agent": read}, []

    def _settled(self, account, own) -> "dict | None":
        """THE ACCOUNT'S AGENT, AN APPROVAL OF UNKNOWN OUTCOME SETTLED FIRST by Hyperliquid's list (2026-12-22: applied
        there and its answer lost, the agent recorded was the one it had replaced). NEVER HOLDING THE GESTURE THAT ASKS
        (ASKED_WAIT_S): the list late, the agent as recorded — it settles when it comes. One read an account at a time,
        one every ASKED_EVERY_MS; no approval in doubt, none."""
        if own.asking():
            with self._lock:
                at, job = self._doubts.get(account) or (None, None)
                if job is None or job.done() and self._ms() - at >= ASKED_EVERY_MS:
                    job = _READS.submit(self._settle_asked, account)
                    self._doubts[account] = self._ms(), job
            with contextlib.suppress(Unanswered):
                job.result(timeout=ASKED_WAIT_S)
        return own.agent()

    def agent_listed(self, account) -> "dict | None":
        """THE ACCOUNT'S AGENT FOR SETTINGS' ROW ALONE (framing 107: revoked at Hyperliquid, Settings said « Enabled until »):
        as recorded, or none once Hyperliquid's list has it no more. READ ONLY: nothing written, no order path asks it.
        ITS READ A WARM ONE (`B.warming`: stopped VIEW_ROOM short of the pages' share, so that Settings left open never
        takes a cold ticket's room), its 429 kept to itself, its answer kept APPROVAL_MS from the read's start — an
        approval or a disable drops it (`_approved`). No room, unreadable, no list or later than LISTED_WAIT_S, the agent
        as recorded — so is one an approval in doubt may have replaced (`_settled`), or accepted less than APPROVAL_MS
        ago, that the list may not show yet (`state.accepted_ms`)."""
        own, now = self._state(account), self._ms()
        agent = own.agent()
        if not agent or agent["valid_until"] <= now or now - own.accepted_ms() < APPROVAL_MS or own.asking():
            return agent
        with self._lock:
            kept = self._listings.get(account)

        def read():
            with B.low(False), B.background(), B.warming():
                got = self.budget.reader(self.hl.info)({"type": "extraAgents", "user": account})
            if isinstance(got, list):
                with self._lock:
                    self._listings[account] = {"at": now, "listed": got}
            return got
        if kept and now - kept["at"] < APPROVAL_MS:
            got = kept["listed"]
        else:
            try:
                got = _READS.submit(read).result(timeout=LISTED_WAIT_S)
            except Exception as exc:                    # noqa: BLE001 — the agent as recorded, never Settings held or failed
                _log.info("orders %s: agent's listing not read (%s)", account[:10], type(exc).__name__)
                return agent
        return agent if not isinstance(got, list) or A.read_back(got, agent["address"]) else None

    def _settle_asked(self, account) -> None:
        """Listed, an approval in doubt is the account's agent — none, for « Disable trading »'s —; not listed APPROVAL_MS
        after it was sent, it never landed — an answer that is no list the same. Unread, asked again. ITS WEIGHT COUNTED,
        ITS 429 KEPT TO ITSELF: never the other accounts' entries held back for it (`budget.hot`)."""
        own, body, now = self._state(account), {"type": "extraAgents", "user": account}, self._ms()
        try:
            asking = own.asking()
            self.budget.count(B.weight(body))
            listed = self.hl.info(body)
            found = next(((w, r) for w in reversed(asking) for r in [A.read_back(listed, w["agent"])] if r), None)
            if found:
                own.landed(found[0]["agent"], None if found[0]["off"] else found[1], accepted_ms=self._ms())
                with self._lock:
                    self._listings.pop(account, None)
            else:
                own.unask([w["agent"] for w in asking if w["at"] + APPROVAL_MS <= now])
        except Exception as exc:                        # noqa: BLE001 — the agent as recorded, never a gesture failed
            _log.info("orders %s: approval in doubt not settled (%s)", account[:10], type(exc).__name__)

    def _leverage(self, account: str, coin: str, *, urgent: bool = False) -> "tuple[int, int, bool]":
        """(the market's index, its leverage, cross) as Hyperliquid holds them for the account — the first signed
        action's, read as an entry's (`budget.low`), its read-back excepted (`urgent`)."""
        with B.low(not urgent):
            got = self._market(self._markets(coin), coin)
            if got is None:
                raise StopIteration(coin)
            held = self._info({"type": "activeAssetData", "user": account, "coin": coin}, urgent=urgent)["leverage"]
        return got[0], int(held["value"]), held["type"] == "cross"

    def _prepare(self, key, account, body, own) -> tuple:
        mine = own.agent()
        if not mine or mine["valid_until"] <= self._ms():
            #: THE PAGE OFFERS « ENABLE TRADING » (trading plan rev. 2 §3), its sheet, never these words in a toast
            return 409, {"say": "Enable trading.", "enable": True}, []
        coin, gesture = body.get("coin"), body.get("gesture")
        dex_of(coin)                                    # a builder's market (lot H3) as Hyperliquid's own; else refused
        if gesture is not None:
            #: ONE PRESS, ONE GESTURE (Codex adversarial review of ff427170): its id, the page's, asked again after an
            #: answer lost, is told how it ended — never begun again
            gid = body.get("gid")
            if gesture not in GESTURES or not isinstance(gid, str) or not _GID.fullmatch(gid):
                raise ValueError("gesture")
            done, say = own.ended(gid)
            if done:
                return 200, {"done": True, "say": say}, []
            return self._step(key, account, mine, coin, gesture, body, own, gid)
        try:
            asset, leverage, cross = self._leverage(account, coin)
        except StopIteration:
            return 404, {"say": "Not traded."}, []
        now = self._ms()
        made = actions.update_leverage(asset, leverage, cross=cross, expires_after=now + LIFE_MS)
        ident = self._keep(self._preps, {"key": key, "account": account, "agent": mine["address"], "coin": coin,
                                         "action": made.action, "nonce": own.nonce(mine["address"], now),
                                         "end": made.expires_after})
        return 200, {"id": ident, "shown": ["updateLeverage", asset, leverage, cross]}, []

    # -- the sequences of « Place order » and « Close » (lot L2) -------------------------------------------------------

    def _known(self, coin: str) -> "tuple | None":
        """The markets of `coin`'s dex as kept (META_MS, `_learn`), when they name it — else None: to be read."""
        kept = self._meta.get(dex_of(coin))
        if kept and self._ms() - kept[0] <= META_MS and any(m.get("name") == coin for m in kept[1]):
            return kept
        return None

    @staticmethod
    def _meta_bodies(coin: str) -> list:
        """What numbers `coin`'s dex: Hyperliquid's own `meta`; a builder's, its own and the builders' order (lot H3)."""
        dex = dex_of(coin)
        return [{"type": "meta"}] if not dex else [{"type": "meta", "dex": dex}, {"type": "perpDexs"}]

    def _learn(self, coin: str, got: list) -> tuple:
        """THE MARKETS OF `coin`'S DEX, as read (`_meta_bodies`), kept: `(when, universe, offset, collateral)` — every
        market its own dex's, at most HIP3_STEP of them; a builder's offset from its ONE rank among `perpDexs`,
        Hyperliquid's own first (lot H3) — else ValueError: a market is never numbered on another dex's count."""
        dex, meta = dex_of(coin), got[0]
        universe = meta["universe"]
        if not isinstance(universe, list) or len(universe) > HIP3_STEP or any(
                dex_of(m.get("name")) != dex for m in universe):
            raise ValueError(f"{dex or 'the first dex'}: markets not its own")
        offset = 0
        if dex:
            dexes = got[1]
            if not isinstance(dexes, list) or not dexes or dexes[0] is not None:
                raise ValueError("perpDexs: Hyperliquid's own dex not first")
            rank = [i for i, d in enumerate(dexes) if i and isinstance(d, dict) and d.get("name") == dex]
            if len(rank) != 1:
                raise ValueError(f"{dex}: not one builder's dex")
            offset = HIP3_FIRST + HIP3_STEP * (rank[0] - 1)
        self._meta[dex] = kept = (self._ms(), universe, offset, int(meta.get("collateralToken") or 0))
        return kept

    def _markets(self, coin: str) -> tuple:
        return self._known(coin) or self._learn(coin, self._read(self._meta_bodies(coin))())

    @staticmethod
    def _market(kept: tuple, coin: str) -> "tuple | None":
        """`(its id, its listing, its dex's collateral)` in its dex's markets as kept, or None: not listed."""
        i = next((i for i, m in enumerate(kept[1]) if m.get("name") == coin), None)
        return None if i is None else (kept[2] + i, kept[1][i], kept[3])

    def universe(self, coin: str) -> list:
        """THE MARKETS OF `coin`'S DEX, its `meta`'s universe, as kept — read again when they do not name `coin` or are
        an hour old (a market listed since, its size decimals or its maximum leverage changed)."""
        return self._markets(coin)[1]

    def _facts(self, account: str, coin: str, *, later: bool = False, urgent: "bool | None" = None, full: bool = False,
               listed: bool = False):
        """WHAT HYPERLIQUID HOLDS FOR THE ACCOUNT ON THE MARKET, read now (`orders.sequences`, its `facts`) — its reads
        sent together (L3 + L4 scene, 2026-11-18: one after another, a second a step), the markets with them when they
        are to be read again (`universe`). THE MID, THE MARKET'S OWN BOOK'S (the Testnet rehearsal of 2026-11-18:
        `allMids`, every market's, 650–870 ms where each other read costs ≈ 255): its best bid and best ask halved,
        `allMids`' own definition (`Service.display_mids`) — a side empty, no mid. `later`: sent now, a callable returns
        the facts once read (an entry's relay reads them while the desk replays its checks). THE ACCOUNT'S ORDERS AND
        ITS LEVERAGE (20 each, the read budget) read only when a decision asks for them — the position and the book (2
        each) always —, unless `full` (an entry's checks: all of them, sent together). An exit's (`urgent`), unless read
        for an entry (`budget.low`); a read-back's always."""
        #: A BUILDER'S MARKET (lot H3): the account's state and orders read ON ITS DEX — its position and orders are
        #: there only —, its markets numbered on its dex's rank
        known, on = self._known(coin), _on(dex_of(coin))
        late = {"listed": ({"type": "frontendOpenOrders", "user": account, **on}, lambda x: self._listed(x, coin)),
                "leverage": ({"type": "activeAssetData", "user": account, "coin": coin}, self._lev)}
        first = [{"type": "clearinghouseState", "user": account, **on}, {"type": "l2Book", "coin": coin}] + (
            [b for b, _ in late.values()] if full else [late["listed"][0]] if listed else [])
        urgent = not B.entering() if urgent is None else urgent
        answers = self._read(first + ([] if known else self._meta_bodies(coin)), urgent=urgent)

        def build() -> dict:
            got = answers()
            market = self._market(known or self._learn(coin, got[len(first):]), coin)
            if market is None:
                raise ValueError(f"{coin} not traded")
            f = _Facts(self._facts_of(market[1], market[0], coin, got[0], got[1]), collateral=market[2])
            for i, (k, (body, made)) in enumerate(late.items()):
                if full or listed and k == "listed":
                    #: `listed`: THE ORDERS A DECISION WILL READ, IN THE SAME ROUND (`_begin`)
                    f[k] = made(got[2 + i])
                else:
                    f.later[k] = lambda body=body, made=made: made(self._read([body], urgent=urgent)()[0])
            return f
        return build if later else build()

    @staticmethod
    def _mid(book) -> "D | None":
        levels = (book or {}).get("levels") or ()
        if len(levels) != 2 or not levels[0] or not levels[1]:
            return None
        return (D(str(levels[0][0]["px"])) + D(str(levels[1][0]["px"]))) / 2

    def _facts_of(self, market: dict, asset: int, coin: str, account_state, book) -> dict:
        #: ITS POSITIONS NAMED, ELSE UNREAD (Codex adversarial review of 581910da: an answer without them read as flat)
        held, mid = account_state["assetPositions"], self._mid(book)
        if not isinstance(held, list):
            raise TypeError("clearinghouseState without its positions")
        pos = next((r["position"] for r in held if r["position"]["coin"] == coin), None) or {"szi": 0, "entryPx": 0}
        return {"asset": asset, "szd": int(market.get("szDecimals", 0)), "position": D(str(pos["szi"])),
                "entry": D(str(pos.get("entryPx") or 0)), "top": int(market.get("maxLeverage") or 0), "mark": mid}

    @staticmethod
    def _listed(listed, coin: str) -> dict:
        #: EACH ORDER'S ROLE, PRICE AND SIZE (lot L4): a trigger's price its trigger, a limit's its limit
        #: A LIST OF ORDERS EACH NAMING ITS MARKET AND ITS ID, ELSE UNREAD (Codex adversarial review of 29789a01: `{}`,
        #: `""` or `[{}]` read as « no order resting » retired a live limit's record)
        if not isinstance(listed, list) or not all(isinstance(o, dict) and o.get("coin") and "oid" in o for o in listed):
            raise TypeError("frontendOpenOrders malformed")
        return {int(o["oid"]): {"cloid": o.get("cloid"), "pos": bool(o.get("isPositionTpsl")), "sl": _stop(o),
                                "b": {"B": True, "A": False}.get(o.get("side")),
                                "tp": _tp(o), "sz": str(o.get("sz")), **({"limit": True} if at_limit(o) else {}),
                                "px": str(o["triggerPx"] if o.get("isTrigger") else o.get("limitPx"))}
                for o in listed if o.get("coin") == coin}

    @staticmethod
    def _lev(active) -> tuple:
        lev = active["leverage"]
        return int(lev["value"]), lev["type"] == "cross"

    def _put(self, own, seq, was: dict, say=None, f=None) -> tuple:
        """The sequence `was` replaced by `seq` (None: ended) — `(status, answer, headers)`: where it stands, for the
        page. Live, the page has the life of an action to ask its next step (`live`); an entry ended placed keeps what it
        opened (`state.opened`); a close ended « Closed » forgets it; a change, read in `f`, keeps what Hyperliquid now
        holds (`sequences.kept`)."""
        opened, keep = None, bool(was.get("keep"))
        if seq is None and was["kind"] == "entry" and was["step"] == S.UNPROTECT and was.get("gtc") and not keep \
                and was.get("flat") and f is not None and was["cloids"].get("entry") in (was.get("placed") or ()):
            #: A FILL DURING THE CLEANUP (the framing's rule 5; Codex adversarial review of a2eaeca9: the limit filled in
            #: part before its cancel, its stop kept over the position, the fill never attributed — held, unrecorded):
            #: its rest's removal confirmed, the cleanup ending — its own fill read by its cloid and kept as rule 4 says,
            #: recorded with the stop resting, even flat again (the Journal)
            #: — ITS OWN: flat when the cleanup began, its order filled, and the position held now its fill's (`_continuous`)
            keep = self._rest_filled(own.account, was, was["cloids"]["entry"]) == "filled" and (
                not f["position"] or self._proven(own.account, dict(was, step=S.ENTRY), f))
        if seq is None and keep:
            #: WHAT FILLED AS ITS OWN, KEPT WHEN ITS ENTRY WAS DECIDED OFF ITS HAPPY PATH (`sequences.recover`, rule 4):
            #: recorded with THE STOP OBSERVED at the cleanup's end — never the one confirmed in its place (Codex adversarial
            #: review of a2eaeca9: a stop absent recorded as the planned 10, the Journal's R computed on it) —; none resting,
            #: recorded WITHOUT a stop (the « no stop » banner says it; never one put back by us); its reason said
            #: — or, flat at the end (its stop gone with the position, or removed by this cleanup as covering nothing), the
            #: one observed at its re-read; a position still held with no stop resting: none (`covers` keeps a covering one)
            seen = (S.observed_stop(was, f) if f is not None else None) or (
                was.get("keep_stop") if f is None or not f["position"] else None)
            opened = (was["coin"], dict(opened_record(was), stop=seen, **({} if seen else {"stop_cloid": None})))
        elif seq is None and was["kind"] == "entry" and say in S.PLACED:
            #: A LIMIT'S RECORD, ITS ORDERS NAMED (lot L3): what the page shows while it rests, what « Cancel » removes
            #: THE RISK CONFIRMED, KEPT (lot L4): the ticket's, else what the order sent risks to its stop — what « Move
            #: stop » and « Modify order » are bounded by, never the risk left after a change
            #: ITS STOP'S CLOID, WHAT A STOP TRIGGERED IS READ BY (lot L5, UX-B1 20)
            opened = (was["coin"], opened_record(was))
        elif seq is None and (say == S.CLOSED or say == S.CANCELLED and (
                was.get("flat") or f is not None and not f["position"]
                #: ENDED AT ITS REST STEP, FLAT ONLY (adversarial review of lot 4, finding 1: a limit without a Target,
                #: its rest filled before its cancel was sent, ends « Cancelled » there with a position held — its record
                #: kept: its stop, its risk)
                or was["step"] == S.REST and not (f is not None and f["position"]))):
            #: « CANCELLED », READ FLAT — the attached Target gone with its parent (H1), nothing left to remove after the
            #: position's stop executed: its record forgotten as when the cleanup ran
            opened = (was["coin"], None)
        elif seq is None and say == S.STOP_SET and own.opened(was["coin"]):
            rec = own.opened(was["coin"])
            #: A TRADE ENTERED WITHOUT A STOP (framing 74, lot 4B, R8), ITS STOP SET AFTER: the risk of that stop, on the
            #: position its press confirmed, is the bound « Move stop » keeps from then on — as an entry's stop's is
            #: (`_manage`); a record with a stop keeps its own
            #: UNDER R8 ONLY, AND ONLY A RECORD WITHOUT A STOP NOR A RISK (adversarial review of lot 4, finding 2: an entry
            #: kept without its stop under R7 keeps the risk it confirmed, never one a later stop would widen); ITS LOSS AT
            #: THAT STOP, SIGNED (finding 3: a stop on the gain's side bounds a loss of nothing — 0)
            from .revision import stop_optional
            held, at, sl = (D(was["confirmed"][0]), D(was["confirmed"][1]), D(was["stop"])) if was.get("confirmed") \
                else (None, None, None)
            born = {} if rec.get("stop") or rec.get("risk") or held is None or not stop_optional() else {
                "stop": was["stop"], "risk": f"{max(D(0), abs(held) * ((at - sl) if held > 0 else (sl - at))):f}"}
            opened = (was["coin"], dict(rec, stop_cloid=was["cloids"]["stop"], **born))
        elif seq is None and was["kind"] == "remove" and say == S.REMOVED[was["role"]] and own.opened(was["coin"]) \
                and not (was.get("named") and f is not None and any(
                    o["sl" if was["role"] == "stop" else "tp"] and (o["pos"] or D(o["px"]) == D(own.opened(was["coin"]).get(was["role"]) or 0))
                    for o in f["listed"].values())):
            #: (THE ONE ITS PAGE SHOWED REMOVED, THE TRADE'S OWN STILL RESTING: its record unchanged)
            #: « STOP REMOVED », « TARGET REMOVED »: its record without it — a stop's risk with it (a stop set later names
            #: its own, R8)
            gone = {"stop": None, "risk": None, "stop_cloid": None} if was["role"] == "stop" else {"target": None}
            opened = (was["coin"], dict(own.opened(was["coin"]), **gone))
        elif seq is None and say == S.TARGET_SET and own.opened(was["coin"]):
            #: « SET TARGET » ON A TRADE RECORDED HERE: its record names it, as its line and its block show it read — its
            #: stop and its risk unchanged
            opened = (was["coin"], dict(own.opened(was["coin"]), target=was["target"]))
        elif f is not None and was["kind"] == "modify" and own.opened(was["coin"]):
            opened = (was["coin"], S.kept(own.opened(was["coin"]), was, f))
        if seq is None and was.get("over") and say == S.CANCELLED:
            say = was["over"]                           # a change filled meanwhile: its rest cancelled, the change not
        if seq is None and was["kind"] == "entry" and say == S.NOT_FILLED and was["cloids"].get("entry") \
                and self._rest_filled(own.account, was, was["cloids"]["entry"]) == "filled":
            #: « NOT FILLED » READ FLAT, ITS ORDER FILLED ALL THE SAME — closed (its stop) before its outcome was read: said
            #: as it happened, « Filled »; the trade in History from its fills (rule 7)
            say = S.FILLED
        if seq is None and was.get("then"):
            #: « MODIFY ORDER »'S CANCEL ENDED (the decision of 2026-11-23): flat, its old order gone whole — its limit
            #: placed again at the new figures, an entry's sequence under the same press and reservation; filled in
            #: part meanwhile, never placed again (its rest cancelled as « Cancel » does, the position's protections
            #: kept); not cancelled, the old order whole
            #: NEVER ONCE ITS LIMIT FILLED, WHATEVER THE POSITION NOW (Codex adversarial review of 498e828a: filled in
            #: part during the cancel, then stopped out — flat at its end, a stopped-out trade reopened at full size):
            #: a fill seen at any step (`filled`), else the original order's own fill read by its cloid — unread, never
            #: placed (UNKNOWN is never FLAT)
            fill = "filled" if was.get("filled") else self._rest_filled(own.account, was) if say == S.CANCELLED \
                and f is not None and not f["position"] else None
            if say == S.CANCELLED and f is not None and not f["position"] and fill == "none":
                seq = dict(S.entry(dict(was["then"], coin=was["coin"]), self._ms()), gid=was.get("gid"), replaces=True,
                           **{k: was[k] for k in ("rsv", "lease") if was.get(k)})
                opened, say = (was["coin"], None), None
            elif say == S.CANCELLED and fill == "unread":
                say = f"{NOT_AGAIN} · Not placed"
            elif say == S.NOT_CANCELLED:
                say = S.MOVED["order"][1]
            else:
                say = f"{NOT_AGAIN} · " + ("Filled in part" if say == S.CANCELLED else say or "Not placed")
        elif seq is None and was.get("replaces"):
            #: ITS PLACEMENT ENDED: « Order updated » once placed — else nothing of the change rests, said with why
            say = (S.MOVED["order"][0] + (f" · {say}" if say else "")) if say in S.PLACED else f"{NOT_AGAIN} · {say}"
        if seq is not None and seq.get("then") and f is not None and f["position"]:
            seq = dict(seq, filled=True)                # « Modify order »'s limit filled: never placed again
        written = seq and dict(seq, sent=False, until=self._ms() + LIFE_MS)
        if not own.put(written, was=was, say=say, opened=opened):
            return 409, {"say": ONE_AT_A_TIME}, []
        self._released(was, written)
        if seq is None and was["kind"] == "entry" and opened is not None and opened[1] is not None:
            #: THE PREPARATION ITS ENTRY TOOK, CONSUMED ONCE THE ENTRY HOLDS AT HYPERLIQUID (Vincent, 2026-11-27: « le bloc
            #: de trade ne se réinitialise pas après l'annulation d'un ordre ») — as the trader's Review order consumes it
            #: (`Desk.approve_asset`): the ticket after its order or its position is a blank one. Never the relay's
            #: answer changed by it
            consumed = getattr(self.desk, "entry_placed", None)
            if consumed is not None:
                try:
                    consumed(was["coin"])
                except Exception as exc:                # noqa: BLE001 — a preparation left as it was, said in the log
                    _log.info("orders %s: preparation not consumed (%s)", was["coin"], type(exc).__name__)
        if seq is None and was["kind"] in ("close", "reduce", "cancel") and f is not None and not f["position"]:
            #: ENDED FLAT: THE ACCOUNT'S HISTORY RECONCILED NOW, BEFORE THE RELAY ANSWERS (C1)
            self.reconcile_soon(own.account)
        elif seq is None and was["kind"] == "entry" and say not in S.PLACED:
            #: AN ENTRY ENDED ABNORMALLY, RECORD OR NOT: ITS ACCOUNT'S FILLS COLLECTED (the framing's rule 7) — whatever
            #: it filled is in History, from Hyperliquid's fills, without its R when unattributed
            self.reconcile_soon(own.account, fills=True)
        self._tl.written = written
        return 200, ({"next": True} if seq else {"done": True, "say": say}), []

    # -- the account's History, reconciled when it changed (Fable's design of 2026-11-23, C1) --------------------------

    def later(self, job) -> threading.Thread:
        """A job off the request's thread, in the request's context (its account's files): never waited for here."""
        import contextvars
        thread = threading.Thread(target=contextvars.copy_context().run, args=(job,), daemon=True, name="reconcile")
        thread.start()
        return thread

    def reconcile_soon(self, account: str, fills: bool = False) -> None:
        """THE RECONCILIATION PORTFOLIO RUNS (`journal.reconcile`), STARTED NOW IN THE BACKGROUND — Testnet session of
        2026-11-23: the morning's trades missing from the asset's History, its fills file (`account_history.kept_fills`)
        written only by a visit of Portfolio or the Journal. Started when a relay ends a sequence flat and when a signed
        view finds its market flat with a trade of it not yet final (`reconcile_unfinished`); one pass at a time an
        account. A PAGE'S READS (`budget.background`), in the pages' share — refused there (`Yielded`), nothing read,
        started again by the next view —; its fills and funding read at most once a minute each, incrementally
        (`account_history`, its own EVERY_MS). Never a gesture's reads: whatever the request held, not inherited.
        `fills`: THE ACCOUNT'S FILLS COLLECTED TOO, whatever the journal holds (the framing's rule 7; Codex adversarial
        review of 94ec11d4: an entry ended abnormally without a record left `journal.reconcile` nothing to read — History,
        which reads the fills kept, missed the trade)."""
        account = str(account).lower()
        with self._lock:
            if account in self._reconciling:
                return
            self._reconciling.add(account)

        def job():
            from openinterests.orders import journal
            try:
                with B.low(False), B.background():
                    journal.reconcile(self.root, account, self.net, now_ms=self._ms(), read=self._info)
                    if fills:
                        from openinterests.account import files as account_files, history as account_history
                        with account_files.account(account):
                            account_history.account_fills(self.root, self.net, account, now_ms=self._ms(),
                                                          read=self._info)
            except Exception as exc:                        # noqa: BLE001 — History as kept; the next event again
                _log.info("orders %s: history not reconciled (%s: %s)", account[:10], type(exc).__name__, exc)
            finally:
                with self._lock:
                    self._reconciling.discard(account)
        try:
            self.later(job)
        except Exception:                                   # noqa: BLE001 — never a relay's nor a view's failure
            with self._lock:
                self._reconciling.discard(account)

    def insights_soon(self, account: str, root=None) -> None:
        """THE HISTORY INSIGHTS' PASS (epic history report, S1: `account.insights.run`), STARTED NOW IN THE BACKGROUND by
        the account's view, never waited for; one pass at a time an account. As `reconcile_soon`: A PAGE'S READS
        (`budget.background`) in the pages' share — refused there (`Yielded`), nothing read, recorded « not read » with
        its reason, read again at the next view —, never the exits' reserve; every read and write the account's own
        (`account_files.account`). Run only when due (`insights.due`: no record, the last pass not complete, or a fill
        kept newer than its last), its fills and funding read at most once a minute each, `historicalOrders` only after a
        new fill and at most once a minute: the pages' share is not drained by a view's every visit. `root`: the view's, where its page
        reads the record (this relay's by default)."""
        account, root = str(account).lower(), self.root if root is None else root
        with self._lock:
            if account in self._insighting:
                return
            self._insighting.add(account)

        def job():
            from openinterests.account import files as account_files, insights
            try:
                with B.low(False), B.background(), account_files.account(account):
                    if insights.due(root, self.net, self._ms()):
                        #: S2'S MARKET READS WARM (`B.warming`): stopped VIEW_ROOM short of the pages' share — and
                        #: waited for there (READS WAIT, `INSIGHTS_PATIENCE_S`), this job's own daemon thread (`later`)
                        insights.run(root, self.net, account, now_ms=self._ms(), read=self._info, warm=B.warming,
                                     patience=INSIGHTS_PATIENCE_S, sleep=self.sleep, wait_clock=self.clock)
            except Exception as exc:                        # noqa: BLE001 — the record as kept; the next view again
                _log.info("orders %s: history insights not computed (%s: %s)", account[:10], type(exc).__name__, exc)
            finally:
                with self._lock:
                    self._insighting.discard(account)
        try:
            self.later(job)
        except Exception:                                   # noqa: BLE001 — never a view's failure
            with self._lock:
                self._insighting.discard(account)

    def reconcile_unfinished(self, account: str, coin: str) -> None:
        """A SIGNED VIEW FINDING `coin` FLAT — no position, no limit resting —: its History reconciled when the account's
        journal holds a trade of it not yet final (a stop or a Target triggered at Hyperliquid, a close made elsewhere) —
        decided on the account's own files, nothing read; false once the trade is reconciled, so an idle page reads
        nothing."""
        from openinterests.orders import journal
        try:
            entries, _live = self._state(account).journaled()
            got = journal.trades(self.root, str(account).lower(), self.net)
            if any(rec.get("coin") == coin and (got.get(k) or {}).get("status") not in journal.FINAL
                   for k, rec in entries.items()):
                self.reconcile_soon(account)
        except Exception as exc:                            # noqa: BLE001 — a view is never refused by it
            _log.info("orders %s: history not checked (%s: %s)", str(account)[:10], type(exc).__name__, exc)

    # -- what the desk reads of an account's signed trading -------------------------------------------------------

    def enabled(self, account: str) -> bool:
        mine = self._state(account).agent()
        return bool(mine) and mine["valid_until"] > self._ms()

    def live(self, seq: dict) -> bool:
        """A SEQUENCE UNDER WAY: relayed and awaiting its outcome, or its page within the life of its next step — else
        INTERRUPTED (the browser gone): the next gesture of the account removes first what it placed (mandate §6.2). A
        step relayed whose answer was lost is under way only until its own expiry (lot L3): past it, a page opened again
        offers « Continue », which reads where it stands (`_step`) — never a button waiting for ever."""
        return self._ms() <= seq.get("until", 0) + GRACE_MS

    def sending(self, account: str, coin: str) -> "dict | None":
        """AN ENTRY UNDER WAY ON `coin`: its figures, its button carrying the wait; INTERRUPTED with protections placed
        (Codex adversarial review of 112eec14), `resume`: they rest until « Continue » removes them (UX-B1, 11)."""
        seq = self._state(account).sequence()
        if not seq or seq["coin"] != coin or seq["kind"] != "entry" or not (self.live(seq) or seq["placed"]):
            return None
        return {**{k: seq.get(k) for k in ("long", "qty", "stop", "target", "leverage")}, "resume": not self.live(seq)}

    def opened(self, account: str, coin: str) -> "dict | None":
        return self._state(account).opened(coin)

    def paused(self, account: str) -> str:
        """THE ACCOUNT'S NEW ENTRIES PAUSED (mandate §6.6), read now on every market: a position without a stop that
        protects it — `PAUSED`, else "". A stop protects as the position's own; any other only while no entry order rests
        on its market (Codex adversarial review of 97d7a6fd: a stop attached to a limit filled in part waits for the full
        fill and protects nothing — the mandate's §6.2). A read that fails raises: unread is never « not paused »."""
        with self._tagged("pause"):
            unprotected = self.unprotected(account)
            #: UNDER R8 (framing 74, lot 4B; capital contract R8 §3.1 proposed): NO PAUSE — a position without a stop is
            #: marked « Set stop » where it is shown, it stops nothing. THE ACCOUNT STILL READ WHOLE, EVERY DEX: a read
            #: that fails (`Unseen` among them) raises here as before — an account unread is never an entry allowed
            from .revision import stop_optional
            return PAUSED if unprotected and not stop_optional() else ""

    def perp_dexes(self) -> "list | None":
        """EVERY BUILDER'S DEX (`perpDexs`, 20, kept META_MS): their names — None when more than DEXES_READ (Testnet lists
        287 on 2026-11-20, Mainnet 11): then they are found by the account's fills and funding (`pause_reads`)."""
        kept = getattr(self, "_perp", None)
        if not kept or self._ms() - kept[0] > META_MS:
            got = self._info({"type": "perpDexs"})
            if not isinstance(got, list) or not got or got[0] is not None:
                raise ValueError("perpDexs: Hyperliquid's own dex not first")
            names = [d["name"] for d in got[1:] if isinstance(d, dict) and isinstance(d.get("name"), str)]
            self._perp = kept = (self._ms(), names if len(names) <= DEXES_READ else None)
        return kept[1]

    #: WHAT AN ENTRY'S PRESS LEARNT ITS WHOLE JOURNEY COSTS (`_begin`, priced on the server's own reads), KEPT THIS LONG for
    #: the account's next press
    HELD_SEEN_MS = 600_000

    def _press_room(self, account: str, exact: bool) -> int:
        """AN ENTRY'S PRESS'S RESERVATION: Mainnet's exact path R0_EXACT, Testnet's discovery R0_DISCOVERY — at least what
        the account's last entry learnt its journey costs, ON THE SERVER'S OWN READS (`_held_seen`, HELD_SEEN_MS; never
        its page's: automated security review of the patient press, 2026-11-24 — a page inflating its dexes hogged the
        entries' line). One the line can never hold at once: its press alone, its checks spread (`_begin`)."""
        with self._lock:
            seen = self._held_seen.get(account)
        learnt = seen[1] if seen and self._ms() - seen[0] <= self.HELD_SEEN_MS else 0
        base = R0_EXACT if exact else R0_DISCOVERY
        return max(base, learnt) if learnt <= self.budget.minute - self.budget.reserve else base

    def pause_reads(self, account: str) -> list:
        """WHAT THE PAUSE READS FIRST (`unprotected`): THE ACCOUNT'S STATE ON EVERY DEX (`clearinghouseState`, 2 each; the
        architecture review of 2026-11-20, G-f: exact where the fills and funding guessed, and cheaper) — its orders then
        only where it holds a position. More dexes than DEXES_READ (Testnet): its fills and funding since the hour
        `SEEN_MS` back — the hour, not the instant: the same bodies across a view's rounds (`shown`) —, then its state and
        orders on Hyperliquid's own dex and each builder's it trades here."""
        dexes = self.perp_dexes()
        if dexes is not None:
            return [{"type": "clearinghouseState", "user": account, **_on(d)} for d in ["", *dexes]]
        known = ["", *self._state(account).dexes()[:DEXES_READ]]
        since = self._ms() // HOUR_MS * HOUR_MS - SEEN_MS
        return [{"type": "userFillsByTime", "user": account, "startTime": since},
                {"type": "userFunding", "user": account, "startTime": since}] + _books(account, known)

    def unprotected(self, account: str) -> list:
        """THE MARKETS WHOSE POSITION NO ACTIVE STOP PROTECTS (`paused`'s rule; `protections`, §6.5 — the view's own),
        read now — the reads of a step's facts, made once in a request (`reading`). A read that fails raises."""
        #: ON HYPERLIQUID'S OWN DEX, EACH BUILDER'S THE ACCOUNT TRADES HERE (lot H3) AND EACH ITS LATEST FILLS OR FUNDING
        #: NAME (`SEEN_MS`) — read together, a dex found only by them read after
        bodies = self.pause_reads(account)
        got = self._read(bodies)()
        if bodies[0]["type"] == "clearinghouseState":
            #: EVERY DEX'S STATE READ: ITS ORDERS WHERE A POSITION IS HELD
            held_on = [b.get("dex", "") for b, st in zip(bodies, got)
                       if any(D(str(r["position"]["szi"])) for r in _positions(st))]
            orders = self._read(_books(account, held_on)[1::2])() if held_on else []
            got = [x for st, b in zip(got, bodies) if b.get("dex", "") in held_on for x in (st, orders[held_on.index(
                b.get("dex", ""))])]
            return self._unprotected(got)
        found = self._discovered(account, got[0], got[1])
        got = got[2:] + (self._read(_books(account, found))() if found else [])
        return self._unprotected(got)

    def bar_orders(self, account: str) -> list:
        """THE ORDERS RESTING ON EACH OF PORTFOLIO'S DEXES, A POSITION HELD THERE OR NOT (framing 88, C21: « si j'ai un
        ordre en attente sur Google […] un endroit rapide pour voir que j'en ai un »), read by `account_read` in its first
        round beside the states — those the pause's own reads make not asked twice. A display's reads, never a check."""
        from openinterests.app.trades import DEXES
        have = {b.get("dex", "") for b in self.pause_reads(account) if b["type"] == "frontendOpenOrders"}
        return [{"type": "frontendOpenOrders", "user": account, **_on(d)} for d in DEXES if d not in have]

    def named(self, bodies: list) -> None:
        """READS A VIEW WILL NEED, NAMED TO ITS PAGE WITH THE FIRST IT LACKS (`shown`; framing 88, C21: the top bar's
        orders never a round of their own on an asset's first view): those not given nor kept added to what it is asked,
        nothing raised — a view that lacks nothing else reads them where it needs them, as before."""
        shown = getattr(self._tl, "shown", None)
        if shown is None or shown["fill"]:
            return
        for b in bodies:
            k = json.dumps(b, sort_keys=True)
            if k not in shown["given"] and k not in shown["kept"] and b not in shown["wanted"]:
                shown["wanted"].append(b)

    def account_read(self, account: str) -> dict:
        """THE ACCOUNT'S POSITIONS AND ITS AVAILABLE FOR ITS PAGES' TOP BAR AND AN ASSET'S POSITIONS TAB (framing 74, lot
        1): the pause's own reads (`pause_reads`, each dex's state; its orders where a position is held) — a display,
        never a check — and, FOR AVAILABLE, the account's mode and spot state (`userAbstraction`, `spotClearinghouseState`:
        the two reads this adds to a page of a session, once a minute). What its page draws (`app.account_bar.payload`).
        A read that fails raises, as `unprotected`'s."""
        from openinterests.app import account_bar
        from openinterests.execution import margin
        bodies, orders = self.pause_reads(account), self.bar_orders(account)
        mode, spot, *got = self._read([margin.mode_query(account), {"type": "spotClearinghouseState", "user": account}]
                                      + bodies + orders)()
        got, early_got = got[:len(bodies)], dict(zip((b.get("dex", "") for b in orders), got[len(bodies):]))
        if bodies[0]["type"] == "clearinghouseState":
            states = {b.get("dex", ""): st for b, st in zip(bodies, got)}
            held_on = [d for d, st in states.items() if any(D(str(r["position"]["szi"])) for r in _positions(st))]
            late = [d for d in held_on if d not in early_got]
            book = [o for x in (self._read(_books(account, late)[1::2])() if late else []) for o in _orders(x)]
        else:
            found = self._discovered(account, got[0], got[1])
            more = _books(account, found)
            pairs, named = got[2:] + (self._read(more)() if found else []), bodies[2:] + more
            states = {b.get("dex", ""): st for b, st in zip(named[::2], pairs[::2])}
            book = [o for x in pairs[1::2] for o in _orders(x)]
            #: A DEX READ FIRST FOR THE BAR AND FOUND SINCE (review of 73fa44c1): its orders counted once, its books'
            for d in found:
                early_got.pop(d, None)
        book += [o for x in early_got.values() for o in _orders(x)]
        #: AVAILABLE ON PORTFOLIO'S DEXES (`trades.DEXES`, and each the account trades here): Portfolio's figure, never a
        #: dex Portfolio does not read (its collateral perhaps not USDC, `NOT_USDC`)
        from openinterests.app.trades import DEXES
        mine = self._state(account)
        own = set(DEXES) | set(mine.dexes())
        #: EACH LINE'S GESTURES AS THE RELAY WOULD TAKE THEM (framing 74, lot 3, `line_gestures`): the account's own
        #: records, nothing read for them
        #: AND ITS RISK AS RECORDED, the R its row counts in as the ticket does (framing 90, C26, second review of
        #: 7f424033: never its current stop's); a position opened elsewhere has none
        held = [dict(p, may=line_gestures(rec, book, p["coin"]), risk=(rec or {}).get("risk"))
                for p, rec in ((p, mine.opened(p["coin"])) for p in held_positions(states, book))]
        return account_bar.payload(account_bar.figures(
            held, {d: st for d, st in states.items() if d in own}, mode, spot,
            net="test" if self.net == "testnet" else "main", orders=account_bar.pending(book)))

    def _discovered(self, account: str, fills, funding) -> list:
        """The builders' dexes `fills` and `funding` name, besides those the account trades here — read or `Unseen`."""
        #: THE DISCOVERY'S OWN ANSWERS, READ OR UNSEEN (Codex adversarial review of 606cfe0e: `{}` for both found no dex,
        #: a position on a dex known only by them never read): lists of rows naming their market
        if not (isinstance(fills, list) and isinstance(funding, list)
                and all(isinstance(x, dict) and isinstance(x.get("coin"), str) for x in fills)
                and all(isinstance(x, dict) and isinstance(x.get("delta"), dict)
                        and isinstance(x["delta"].get("coin"), str) for x in funding)):
            raise Unseen("the account's fills or funding malformed")
        if len(fills) >= FILLS_CAP or len(funding) >= FUNDING_CAP:
            raise Unseen("the account's fills or funding cut short")
        coins = {x.get("coin") for x in fills} | {(x.get("delta") or {}).get("coin") for x in funding}
        found = sorted({c.split(":")[0] for c in coins if isinstance(c, str) and ":" in c}
                       - {"", *self._state(account).dexes()})
        if len(self._state(account).dexes()) + len(found) > DEXES_READ:
            raise Unseen(f"more than {DEXES_READ} dexes")
        return found

    @staticmethod
    def _unprotected(got: list) -> list:
        """The markets whose position no active stop protects, from each dex's state and orders, in pairs."""
        held, book = {}, []
        for account_state, orders in zip(got[::2], got[1::2]):
            held.update((r["position"]["coin"], D(str(r["position"]["szi"]))) for r in _positions(account_state))
            book += _orders(orders)
        return sorted(c for c, q in held.items() if q and not P.stops(c, q, book))

    def free(self, account: str, coin: str = "") -> D:
        """THE ACCOUNT'S FREE MARGIN, AS ITS MODE STATES IT (mandate §8, its « Marge libre » row; lot L7 the rest): a
        unified account's USDC available in its spot balance, else its perps `withdrawable` — ON `coin`'S DEX (lot H3:
        « separate DEX balances » outside the unified mode, Hyperliquid's docs) — `margin.free_margin`, the one reader;
        portfolio margin, DEX abstraction and any mode not known refused, on every dex, and a dex whose collateral is not
        USDC too (`NOT_USDC`)."""
        from openinterests.execution import margin
        dex = dex_of(coin) if coin else ""
        if dex and self._markets(coin)[3] != 0:
            raise ValueError(NOT_USDC)
        #: ITS THREE READS SENT TOGETHER (the Testnet rehearsal of 2026-11-18: the mode, then the balance it names, ≈ 510
        #: ms in each entry's relay), the mode deciding which counts: unified, the one spot USDC whatever the dex (« perp
        #: dex user states are not meaningful »); standard, that dex's own `withdrawable`
        #: ITS MODE KEPT MODE_MS (never one its browser gave: a view's, `shown`)
        ours, kept = getattr(self._tl, "shown", None) is None, self._kept_mode(account)
        balances = self._free_bodies(account, coin)[-2:]
        if ours and kept is not None:
            return margin.free_margin(kept, *self._read(balances)())
        mode, spot, perps = self._read([margin.mode_query(account)] + balances)()
        free = margin.free_margin(mode, spot, perps)
        if ours:
            with self._lock:
                self._modes[account] = (self._ms(), mode)
        return free

    def _kept_mode(self, account: str):
        kept = self._modes.get(account)
        return kept[1] if kept and self._ms() - kept[0] <= MODE_MS else None

    def _free_bodies(self, account: str, coin: str) -> list:
        """What `free` reads: the account's mode (unless kept), its spot balance, its state on `coin`'s dex."""
        from openinterests.execution import margin
        return ([] if self._kept_mode(account) is not None else [margin.mode_query(account)]) + [
            {"type": "spotClearinghouseState", "user": account},
            {"type": "clearinghouseState", "user": account, **_on(dex_of(coin) if coin else "")}]

    def _press_reads(self, account: str, coin: str) -> None:
        """AN ENTRY'S PRESS, ITS READS SENT IN ONE ROUND (Testnet, 2026-11-22: five rounds one after the other, 1.6 s):
        its market's facts, its orders and leverage, the pause's first reads and the desk's balance — each kept for the
        request (`reading`), where each check takes it in its order. The desk's book is not among them: read after its
        balance and after its idea's check, as ever (`desk.entry_press`). Its check set (`_check_bodies`), what its
        reservation is priced on."""
        self._read(self._check_bodies(account, coin) + ([] if self._known(coin) else self._meta_bodies(coin)))

    def _begin(self, account, coin, gesture, quote, own, now, gid, rsv=None) -> "tuple[dict | None, str]":
        """A GESTURE'S SEQUENCE BEGUN, the account's only one: a close of the position read now; an entry of the figures
        the ticket showed, on a market without a position nor an order (one trade per market, mandate §6.2), none while the
        account's entries are paused (§6.6), still sendable as they are on the book read at the press — else none, the
        new figures shown (`desk.entry_press`); « Cancel » of the limit resting; « Set stop » on a position without one."""
        from openinterests.execution.testnet import ONE_PER_MARKET
        rec = own.opened(coin) or {}
        with self._tagged("facts"):
            if gesture == "enter" and getattr(self._tl, "memo", None) is not None:
                self._press_reads(account, coin)
            #: ITS ORDERS READ WITH ITS POSITION, ONE ROUND, WHEN THE GESTURE DECIDES ON THEM (Testnet, 2026-11-24: the
            #: preparation of « Move stop », « Move target » and « Cancel » read them 0.26 s after the facts): « Set stop »,
            #: « Move stop » and « Move target » always; any other gesture but an entry's (its press reads them,
            #: `_press_reads`) when a limit's record names its rest
            f = self._facts(account, coin, listed=gesture in ("stop", "target", "move_stop", "move_target", "remove_stop",
                                                            "remove_target")
                            or gesture != "enter" and bool(rec.get("gtc")))
        if rec:
            f = self._retire_if_gone(account, coin, rec, f, own)
        rest = rec if rec.get("gtc") and rec["cloids"]["entry"] in {o["cloid"] for o in f["listed"].values()} else None
        if gesture == "close":
            if not f["position"]:
                return None, "Nothing to close"
            #: THE POSITION ITS PRESS CONFIRMED, KEPT WITH THE GESTURE (Codex adversarial review of 00fa9b00): every step
            #: sized on what remains of it, never on another (`_next`)
            seq = dict(S.close(coin, now, rest=rest), confirmed=[f"{f['position']}", f"{f['entry']}"])
        elif gesture == "cancel":
            if rest is None:
                return None, "Nothing to cancel"
            seq = S.cancel(coin, rest, now)
        elif gesture in ("stop", "target", "remove_stop", "remove_target"):
            seq, why = (self._set_stop(f, coin, quote.get("price"), now) if gesture == "stop"
                        else self._set_target(f, rest, coin, quote.get("price"), now) if gesture == "target"
                        else self._remove(f, rec, rest, coin, gesture[len("remove_"):], now, quote.get("price"),
                                          quote.get("shown")))
            if seq is None:
                return None, why
            seq = dict(seq, confirmed=[f"{f['position']}", f"{f['entry']}"])
        elif gesture != "enter":
            seq, why = self._manage(account, f, rec, rest, gesture, quote, coin, now)
            if seq is None:
                return None, why
            if rsv and seq.get("then"):
                #: « MODIFY ORDER » OWNS ITS PRESS'S RESERVATION, ITS PLACEMENT TO COME (A2)
                seq = dict(seq, rsv=rsv)
        else:
            if self.desk is None:
                return None, "Not available"
            if f["collateral"] != 0:
                return None, NOT_USDC
            if f["position"] or f["listed"]:
                return None, f"{ONE_PER_MARKET} · {'a position is open' if f['position'] else 'an order is live'} on {coin}"
            if self.paused(account):
                return None, PAUSED
            #: RE-QUOTED AT THE PRESS, BEFORE ANY STEP (Vincent, 2026-11-19: « New price - confirm again »): the figures
            #: the ticket showed judged on the book read now — sendable, sent; else nothing prepared, nothing sent, the
            #: new figures shown for one press (`desk.entry_press`). The quote it names is the one the entry sends
            with self._phase("desk.entry_press"), B.counting() as desk:
                ident, why = self.desk.entry_press(coin, quote.get("quote"))
            if ident is None:
                return None, why
            with self._phase("desk.entry_plan"):
                plan, why = self.desk.entry_plan(coin, ident)
            if plan is None:
                return None, why
            cap = self._cap()
            if cap is not None and D(plan["qty"]) * D(plan["limit"]) > cap:
                return None, f"Above ${cap} an order"
            #: ITS RESERVATION, ITS OWN (`rsv`): what its steps draw from, given back when it no longer enters
            seq = dict(S.entry(dict(plan, coin=coin), now), **({"rsv": rsv} if rsv else {}))
        seq = dict(seq, gid=gid)
        if rsv and seq.get("rsv") == rsv:
            #: ITS LEASE'S BOUND, THE PRESS'S, CARRIED ACROSS « Modify order »'s handoff (Codex adversarial review of
            #: 498e828a: the placement's own instant restarted it)
            seq = dict(seq, lease=now + LEASE_MS)
            #: RULE 2: THE REST OF IT PRICED ON WHAT ITS PRESS JUST READ — one top-up, never waited for; no room, `Busy`
            #: before anything is begun
            #: « MODIFY ORDER »'S PLACEMENT: AN ENTRY'S CHECKS WITHOUT THE DESK'S (no ticket, no free margin read)
            need = self._entry_need(account, coin, desk[0]) if seq["kind"] == "entry" else \
                self._entry_need(account, coin, 0)
            press, left = getattr(self._tl, "press", None), self.budget.held(rsv)
            entry = bool(press and press.get("entry") and seq["kind"] == "entry")
            change = bool(press and press.get("changing"))
            #: WHAT ITS WHOLE JOURNEY COSTS, ON THE SERVER'S OWN READS: what its press drew and what is still needed
            total = press["r0"] - left + need if entry or change else None
            try:
                self.budget.top_up(rsv, need)
            except B.Busy:
                if change and total <= self.budget.minute - self.budget.reserve:
                    #: « MODIFY ORDER » SHORT AT ITS TOP-UP (Codex adversarial review of b1863bd8: « Busy » though the
                    #: line holds it): nothing begun — its limit resting, never cancelled —, the whole of it learnt for
                    #: its next press (`_press_room`), its page told to wait
                    with self._lock:
                        self._held_seen[account] = (self._ms(), total)
                    raise B.Waiting(self.budget._room_in(total))
                #: A PRESS SHORT OF WHAT ITS READS PRICED (Mainnet: positions on other builders' dexes; Testnet: a
                #: builder's dex its discovery found): never refused while the line can hold it (framing 67, « Décision
                #: consolidée », 2026-11-24)
                if total is None or need > self.budget.minute - self.budget.reserve:
                    raise
                #: ITS CHECKS' ROOM WAITED FOR, ITS PRESS'S READS KEPT (`spread`, `_spread`): claimed as the minute's
                #: spends leave — its press's own among them once a minute has passed (Mainnet, eight builders' dexes
                #: and more held: never whole within one, SPREAD OVER TWO) —, the wait said, the background and the
                #: pages held back meanwhile; its checks, the entry's fetch and relay, read right before the send as
                #: ever. Never its press asked again: its reads would stay in the minute beside the second's (replay of
                #: 2026-11-23/24, Mainnet four dexes held: 60 s each time). Begun now, alive while its page asks again
                #: (`until`, a step's life)
                seq = dict({k: v for k, v in seq.items() if k != "rsv"}, spread=need, until=now + LIFE_MS)
            if (entry or change) and total > press["base"]:
                with self._lock:                            # the account's next press sized on it at once
                    self._held_seen[account] = (self._ms(), total)
        return (seq, "") if own.begin(seq, now) else (None, ONE_AT_A_TIME)

    def _spread(self, own, seq: dict, now: int) -> tuple:
        """`(the sequence, None)` ONCE AN ENTRY SPREAD OVER TWO MINUTES IS ADMITTED FOR ITS CHECKS' ROOM (`_begin`'s
        `spread`) — through the queue as any press (its ticket's target its checks), its whole reservation written under
        a new id and named by its sequence only then (`rsv`), its lease from now — else `(None, the answer)`: its page
        told to wait, nothing written but its ticket, its sequence alive while it asks again; « Busy » when the line can
        never hold its checks, the sequence ended — nothing placed."""
        account = own.account
        with self._lock:                                    # an economy: one request of the account at a time
            if account in self._pressing:
                return None, (200, {"wait": 1000}, [])
            self._pressing.add(account)
        try:
            if own.sequence() != seq:                       # changed since this request read it: dispatched again
                return None, (200, {"wait": 1000}, [])
            try:
                rid = self.budget.reservation(seq["spread"], patient=True, account=account)
            except B.Waiting as later:
                if not own.put(dict(seq, until=now + LIFE_MS), was=seq):
                    return None, (409, {"say": ONE_AT_A_TIME}, [])
                return None, (200, {"wait": later.ms}, [])
            except B.Busy as busy:
                return None, self._put(own, None, seq, str(busy))
            #: ALIVE WHILE ITS FIRST STEP IS PREPARED (Codex adversarial review of 443011e1): `_next` writes its own
            new = dict({k: v for k, v in seq.items() if k != "spread"}, rsv=rid, until=self._ms() + LIFE_MS,
                       lease=now + LEASE_MS)
            if not own.put(new, was=seq):
                self.budget.release(rid)                    # its own, named by no sequence
                return None, (409, {"say": ONE_AT_A_TIME}, [])
            return new, None
        finally:
            with self._lock:
                self._pressing.discard(account)

    def _retire_if_gone(self, account, coin, rec, f, own):
        """THE RECORD OF A TRADE GONE WHILE ITS USER WAS AWAY, RETIRED AT THE NEXT GESTURE ON ITS MARKET (lot L4; Fable's
        plan of 2026-11-20, B-2: a limit cancelled elsewhere, filled then stopped page closed — what the journal's fills
        cannot prove left the book): its position read flat, NO ORDER resting on its market (Codex adversarial review of
        581910da: a Market's record never named its Target — one trade a market, any order there may be its own), then
        its position read flat AGAIN, after its orders — a limit filled between the two reads is never taken for gone —,
        and its orders read again, none (Codex adversarial review of b6fd37be: the gesture's own reads all made before
        anything is retired). Read here, never from a browser's reads (`shown`); a read failed or malformed raises —
        UNKNOWN is never FLAT. Returns the facts the gesture is judged on — the latest read, never the flat one read
        before it. Retired, the record changes nothing the gesture decides: nothing rests, nothing is held."""
        if f["position"] or getattr(self._tl, "shown", None) is not None or f["listed"]:
            return f
        self._forget()                                  # its position read again, after its orders: never the memo's
        with self._tagged("facts"):
            again = self._facts(account, coin)
            if not again["position"] and not again["listed"]:
                own.retire_as_read(coin, rec)
        return again

    @staticmethod
    def _set_stop(f, coin, typed_px, now) -> tuple:
        """« SET STOP » (§6.6, UX-B1 10): a position held without a stop, the price typed on the closing side of the mid,
        rounded as every stop (`sizing.stop_price`)."""
        from openinterests.app import typed
        from .sizing import stop_price
        if not f["position"]:
            return None, S.NOTHING
        if any(o["sl"] and o["pos"] for o in f["listed"].values()):         # the position's own: « Move stop » (L4)
            return None, "A stop is resting"
        short = f["position"] < 0
        try:
            px = D(str(stop_price(D(typed.plain(typed_px)), f["szd"], short=short)))
        except (ArithmeticError, TypeError, ValueError):
            return None, "The stop is not a price"
        if f["mark"] is None or (px <= f["mark"] if short else px >= f["mark"]):
            return None, "The stop is past the price"
        return S.stop(coin, not short, f"{px.normalize():f}", now), ""

    def _remove(self, f, rec, rest, coin, role, now, price=None, shown=None) -> tuple:
        """« REMOVE STOP », « REMOVE TARGET » ON A POSITION HELD (Vincent, 2026-11-29; R8 §1.2 corrected: « voir son stop
        et sa Target posés, déplacés ou retirés par les gestes de l'utilisateur — le stop d'un trade de stratégie jamais
        retiré »): any position, whatever its origin; the stop only under R8 (R7 requires one), never a strategy's; not
        while the limit it came from still fills. The trigger Hyperliquid lists for the position (`find`: the position's
        stop; its Target), cancelled by its oid — THE ONE ITS PAGE SHOWED when it names it (`shown`, `_picked`: « Move »'s
        own check), else, a page from before, by the `price` it shows."""
        from openinterests.app.asset_page import AFTER_ENTRY
        from .revision import stop_optional
        if not f["position"]:
            return None, S.NOTHING
        if role == "stop" and not stop_optional():
            return None, STOP_REQUIRED
        if role == "stop" and strategy_trade(rec):
            return None, STRATEGY_STOP
        if rest is not None:
            return None, AFTER_ENTRY
        got = self._picked(f, role, shown, f["position"])
        if shown is not None:
            return (S.remove(coin, f["position"] > 0, role, got[0], now) | {"named": True}, "") if got else (
                None, S.CHANGED[role])
        if price not in (None, ""):
            #: THE ONE ITS PAGE SHOWED (adversarial review of these gestures, finding 5: of several Targets, another
            #: cancelled): its role's order at the price shown — the position's first —, else changed, nothing sent
            try:
                px = D(str(price))
            except ArithmeticError:
                raise ValueError("shown") from None
            same = sorted((x for x in f["listed"].items() if (x[1]["sl"] if role == "stop" else x[1].get("tp"))
                           and D(str(x[1]["px"])) == px), key=lambda x: (not x[1]["pos"], x[0]))
            got = same[0] if same else None
            if got is None:
                return None, S.CHANGED[role]
        if got is None:
            return None, S.MOVED[role][1]
        return S.remove(coin, f["position"] > 0, role, got[0], now), ""

    @staticmethod
    def _set_target(f, rest, coin, typed_px, now) -> tuple:
        """« SET TARGET » (framing 74, §4.3): a position held without a Target — any position, whatever its origin (R7
        §1.2: « fermée, protégée, réduite ou voir sa Target déplacée ») —, the price typed on the profit side of the mid,
        rounded never against the trader (a long's sale up, a short's buy-back down: `sizing.target_price`'s rule). Not
        while the limit it came from still fills (its Target attached to the limit), not over a Target resting (« Move
        Target » then)."""
        from openinterests.app import typed
        from openinterests.app.asset_page import AFTER_ENTRY
        from openinterests.execution.l4.intention import BUY, SELL, representable_price
        from . import moves
        if not f["position"]:
            return None, S.NOTHING
        if rest is not None:
            return None, AFTER_ENTRY
        if S.find(f, "target") is not None:
            return None, "A Target is resting"
        short = f["position"] < 0
        try:
            got = representable_price(float(D(typed.plain(typed_px))), side=BUY if short else SELL, sz_decimals=f["szd"],
                                      ecart=D(0))
        except (ArithmeticError, TypeError, ValueError):
            got = None
        if got is None:
            return None, "The Target is not a price"
        px = D(str(got))
        if f["mark"] is None:
            raise OSError("the mid is not read")                # unread is never a check passed
        why = moves.target_refusal(short=short, new=px, mark=f["mark"])
        if why:
            return None, why[:1].upper() + why[1:]
        return S.target(coin, not short, f"{px.normalize():f}", now), ""

    @staticmethod
    def _picked(f, role, shown, held) -> "tuple | None":
        """THE ORDER « MOVE STOP », « MOVE TARGET » AND THEIR « REMOVE » ACT ON: the one its page showed (`shown`, `order_shown`) — listed now
        under its id, of its role, closing the position held, at the trigger and size shown —, else None: never another.
        None shown (a page from before): `find`'s."""
        if shown is None:
            return S.find(f, role)
        try:
            oid, px, sz = shown["oid"], D(str(shown["px"])), D(str(shown["sz"]))
        except (ArithmeticError, KeyError, TypeError):
            raise ValueError("shown") from None
        if type(oid) is not int or not px.is_finite() or not sz.is_finite():
            raise ValueError("shown")
        o = f["listed"].get(oid)
        same = o is not None and o["sl" if role == "stop" else "tp"] and o["b"] is (held < 0) \
            and D(o["px"]) == px and D(o["sz"]) == sz
        return (oid, o) if same else None

    def _manage(self, account, f, rec, rest, gesture, ask, coin, now) -> tuple:
        """THE MANAGEMENT GESTURES (lot L4; mandate §6.3, §6.4), `(sequence, "")` or `(None, why)`, on what Hyperliquid
        holds now. On a position: « Move stop » on its side of the price, its loss within the risk per trade (`moves`,
        the trader's checks); « Move target » on its side; « Reduce » by quarters, of the position the page showed, never
        under Hyperliquid's $10 — « Move stop » and « Reduce » refused while the limit still fills, « Move target » not.
        « Modify order » on a limit with nothing filled: its size the risk confirmed at the new prices (`modify_plan`),
        resting on its side of the price, each size it passes through above $10, the liquidation beyond the new stop at
        the leverage held — never while new entries are paused."""
        from openinterests.app import typed
        from openinterests.execution.l4.intention import BUY, SELL, representable_price
        from openinterests.execution import margin
        from . import moves, sizing
        from openinterests.app.asset_page import AFTER_ENTRY
        from openinterests.app.web_decide import NEW_FIGURES
        held, szd = f["position"], f["szd"]

        def price(buy) -> "D | None":
            try:
                got = representable_price(float(D(typed.plain(ask.get("price")))), side=BUY if buy else SELL,
                                          sz_decimals=szd, ecart=D(0))
            except (ArithmeticError, TypeError, ValueError):
                return None
            return None if got is None else D(str(got))
        if gesture == "modify":
            if rest is None or held:
                return None, "Nothing to modify"
            long, k = rest["long"], ask.get("key")
            if k not in ("entry", "stop", "target"):
                raise ValueError("key")
        elif not held:
            return None, "No position"
        else:
            long, k = held > 0, {"move_stop": "stop", "move_target": "target"}.get(gesture)
            if rest is not None and gesture != "move_target":
                return None, AFTER_ENTRY
        if f["mark"] is None:
            raise OSError("the mid is not read")                # unread is never a check passed
        if gesture == "reduce":
            part = str(ask.get("part"))
            if part not in moves.FRACTIONS:
                return None, "A reduce is by quarters"
            try:
                if abs(D(str(ask.get("shown")))) != abs(held):
                    return None, NEW_FIGURES
            except ArithmeticError:
                raise ValueError("shown") from None
            size = sizing.floor_size(abs(held) * D(part), szd)
            if size * f["mark"] < 10:
                return None, S.MIN_TEN
            #: WHAT THE PRESS CONFIRMED (Codex adversarial review of 8e90c1ee): a part of the position the page showed
            return dict(S.reduce(coin, abs(held), size, now), confirmed=[f"{held}", f"{f['entry']}"]), ""
        px = price(long if k == "entry" else not long)
        #: AN ORDER ON THE BOOK'S STOP OR TARGET REMOVED (Vincent, 2026-11-29): no price
        removing = gesture == "modify" and bool(ask.get("remove"))
        if px is None and not removing:
            return None, "Give a price."
        shown = ask.get("shown") if gesture != "modify" else None
        picked = self._picked(f, k, shown, held) if gesture != "modify" else None
        if shown is not None and picked is None:
            return None, S.CHANGED[k]
        if picked is not None and picked[1].get("limit"):
            #: A « STOP LIMIT », A « TAKE PROFIT LIMIT » (`at_limit`): never sent again as one at market — nothing sent
            return None, S.MOVED[k][1]
        if gesture == "move_stop":
            if picked is None:
                return None, "No stop resting"
            from .revision import stop_optional
            risk = rec.get("risk") or (abs(held) * abs(f["entry"] - D(rec["stop"])) if rec.get("stop") else None)
            if stop_optional() and not strategy_trade(rec):
                #: UNDER R8, A MANUAL TRADE'S STOP ON A POSITION HELD (R8 §2.1 corrected: « sur une position tenue, la
                #: perte maximum par trade ne borne plus son déplacement »): the price's side alone — any position's
                risk = D("Infinity")
            why = "The risk per trade is not read" if risk is None else moves.stop_refusal(
                short=not long, qty=held, entry=f["entry"], new=px, mark=f["mark"], max_loss=risk)
        elif gesture == "move_target":
            why = moves.target_refusal(short=not long, new=px, mark=f["mark"]) if picked else \
                S.MOVED["target"][1]
        if gesture != "modify":
            if why:
                return None, why[:1].upper() + why[1:]
            oid, o = picked
            size = None
            if shown is not None and not o["pos"] and D(o["sz"]):
                #: A FIXED SIZE KEPT, ITS OWN, ABOVE THE POSITION LEFT OR NOT: reduce-only, Hyperliquid caps what it closes
                size = o["sz"]
            seq = S.change(coin, long, [{"role": k, "px": f"{px.normalize():f}", "sz": size}], now, says=S.MOVED[k])
            if gesture == "move_target" and shown is None:
                #: WHAT THE PRESS CONFIRMED (Codex adversarial review of 8e90c1ee): the position its Target protects
                seq = dict(seq, confirmed=[f"{held}", f"{f['entry']}"])
            else:
                #: WHAT THE PRESS CONFIRMED (O2): the position and its stop — its id, trigger and size; THE ORDER ITS PAGE
                #: SHOWED (`named`), a Target's too: that id only, and those beside it, never taken for it (`S.moving`)
                seq = dict(seq, held=f"{held}", held_entry=f"{f['entry']}",
                           stop_was={"oid": oid, "cloid": o.get("cloid"), "px": o["px"], "sz": o["sz"],
                                     **({"named": True, "pos": o["pos"], "beside": sorted(set(f["listed"]) - {oid})}
                                        if shown is not None else {})})
            return seq, ""
        e, s, t = (S.find(f, r, rest["cloids"]["entry"]) for r in ("entry", "stop", "target"))
        #: A LIMIT ENTERED WITHOUT A STOP (framing 74, lot 4B, R8) has none to find; one entered with a stop and none
        #: resting now is not modified, as before
        if e is None or s is None and rest.get("stop") or any(o.get("limit") and o.get("cloid") and o["cloid"] in (
                rest["cloids"].get("stop"), rest["cloids"].get("target")) for o in f["listed"].values()):
            #: ITS OWN LEVEL OF THE LIMIT KIND (`at_limit`): never sent again as one at market
            return None, S.MOVED["order"][1]
        #: ONE OF THE LIMIT KIND PLACED ELSEWHERE ON THE MARKET IS NOT ITS TARGET (`find` gives it only when there is no other)
        t = None if t and t[1].get("limit") else t
        lim, qty, stop = D(e[1]["px"]), D(e[1]["sz"]), (D(s[1]["px"]) if s else None)
        risk = D(str(rest.get("risk") or qty * abs(lim - stop))) if stop is not None else None
        #: ITS TARGET AS IT RESTS, ELSE ITS RECORD'S — NONE WHEN IT CARRIES NONE (lot 4A)
        target = D(t[1]["px"]) if t else (D(rest["target"]) if rest.get("target") else None)
        if removing or k == "stop" and stop is None or k == "target" and target is None:
            #: ITS STOP OR ITS TARGET SET WHERE IT HAS NONE, OR REMOVED (Vincent, 2026-11-29: « Même en pending order »;
            #: R8 §2.1 corrected) — « CANCEL », THEN THE LIMIT PLACED AGAIN, AS ANY CHANGE OF ITS STOP (below): its size
            #: the one it rests with; a stop set judged against the max loss as at the entry (a size typed: « Max $x »), a
            #: stop removed against the trading capital ÷ the price (R8 §2.2). The stop only under R8 (R7 requires one),
            #: never a strategy's removed; the Target under R7 too
            from .revision import stop_optional
            if k == "entry":
                return None, S.MOVED["order"][1]
            if k == "stop" and not stop_optional():
                return None, STOP_REQUIRED
            if k == "stop" and removing and strategy_trade(rest):
                return None, STRATEGY_STOP
            figures, why = S.relevel(long=long, limit=lim, stop=stop, target=target, key=k,
                                     px=None if removing else px, qty=qty)
            if figures is None:
                return None, why
            if k == "stop":
                risk = qty * abs(lim - D(figures["stop"])) if figures["stop"] is not None else None
                limit_loss = self._profile_bounds(account)[1]
                if risk is not None and limit_loss is not None and risk > limit_loss:
                    from openinterests.account.profile import money
                    return None, f"Max {money(limit_loss)}"
            return self._replace(account, f, rest, figures, risk, long, lim, qty, coin, now)
        if k == "target" and stop is None:
            #: NO STOP, ITS ATTACHED TARGET ALONE (lot 4B): one modification, on its side of the limit, no risk to keep
            if t is None:
                return None, S.MOVED["order"][1]
            if (1 if long else -1) * (px - lim) <= 0:
                return None, "The stop and the Target must be either side of the entry."
            if self.paused(account):
                return None, PAUSED
            return S.change(coin, long, [{"role": "target", "px": f"{px.normalize():f}", "sz": None}], now,
                            says=S.MOVED["order"], order=rest, risk=""), ""
        if k == "target":
            #: ITS TARGET ALONE: one modification of the attached Target, a protection's (lot L4)
            mods, why = S.modify_plan(long=long, limit=lim, qty=qty, stop=stop, key=k, px=px, szd=szd, risk=risk,
                                      target=target, tsz=D(t[1]["sz"]) if t else None)
            if mods is None:
                return None, why
            if self.paused(account):
                return None, PAUSED
            return S.change(coin, long, mods, now, says=S.MOVED["order"], order=rest, risk=risk), ""
        #: ITS LIMIT OR ITS STOP: « CANCEL », THEN THE LIMIT PLACED AGAIN AT THE NEW FIGURES — ITS STOP, THEN THE LIMIT AND
        #: ITS ATTACHED TARGET IN ONE `order`, as « Place order » sends a limit (Codex adversarial reviews of 8c38d1d7 and
        #: 8204fb1b: `batchModify` steps stopped half-way left a Target sized for another order; Hyperliquid cancels an
        #: unfilled limit's attached Target with it, signed trials of 2026-11-16): stopped anywhere, the old order whole or
        #: no order of the change. Its size the risk confirmed at the new prices, never more
        figures, why = S.replaced(long=long, limit=lim, stop=stop, target=target, key=k, px=px, risk=risk, szd=szd,
                                  qty=qty)
        if figures is None:
            return None, why
        return self._replace(account, f, rest, figures, risk, long, lim, qty, coin, now)

    def _profile_bounds(self, account) -> tuple:
        """THE ACCOUNT'S TRADING CAPITAL AND ITS MAX LOSS PER TRADE, AS ITS PROFILE SAYS THEM NOW — each None unset."""
        from openinterests.account import files as account_files, profile
        with account_files.account(account):
            mine, r = profile.read_profile(self.root), profile.read_risk(self.root)
            #: A PROFILE THAT DOES NOT READ IS NEVER « NOT SET » (the second adversarial pass on R8's correction 1): its
            #: bound unread, the change refused as unread — never placed without it. ONE READ WITHOUT A CAPITAL IS « NOT
            #: SET », AS NO FILE (adversarial review of 7c1d3e70, finding B: the watchlist's star writes a profile with no
            #: capital); only a file that is not read refuses
            path = profile.profile_path(self.root)
            if mine is None and path.exists():
                try:
                    import json
                    if not isinstance(json.loads(path.read_text()), dict):
                        raise TypeError("not a profile")
                except (OSError, ValueError, TypeError) as exc:
                    raise OSError("the Profile is not read") from exc
        capital = D(str(mine["allocated_usd"])) if mine else None
        loss = None if r is None or (r["mode"] != "usd" and capital is None) else \
            profile.max_usd(r, capital).quantize(D("0.01"))
        return capital, loss

    def _replace(self, account, f, rest, figures, risk, long, lim, qty, coin, now) -> tuple:
        """« CANCEL », THEN THE LIMIT PLACED AGAIN AT `figures` — the checks of « Place order » first, nothing cancelled
        before they pass."""
        from openinterests.execution import margin
        from openinterests.execution.testnet import ONE_PER_MARKET
        from . import moves
        from .revision import stop_optional
        if figures["stop"] is None and not stop_optional():
            #: NEVER CANCELLED TO BE PLACED AGAIN WITHOUT A STOP UNDER R7 (adversarial review of these gestures, finding
            #: 3: an order placed under R8, R8 reverted — its cancel sent, its placement refused, the account stuck)
            return None, STOP_REQUIRED
        entry, size = D(figures["limit"]), D(figures["qty"])
        new_stop = D(figures["stop"]) if figures["stop"] is not None else None
        #: AT THE LEVERAGE ITS PLACEMENT SETS — the order's own, its record's — never the account's now (review of
        #: 1e44dbb6: changed elsewhere, the liquidation was judged at a leverage the placement does not send)
        lev = int(rest.get("leverage") or f["leverage"][0])
        #: A LIMIT ON THE WRONG SIDE OF THE PRICE (`moves.limit_refusal`, the ticket's rule and words): it would fill at
        #: once — judged on the mid, as it always was here and at its placement (`_entry_refusal`)
        why = moves.limit_refusal(short=not long, limit=entry, price=f["mark"])
        if why:
            return None, why
        if size * entry < 10:
            return None, S.MIN_TEN
        cap = self._cap()
        if cap is not None and size * entry > cap:
            return None, f"Above ${cap} an order"
        if new_stop is None:
            #: A LIMIT WITHOUT A STOP (lot 4B, R8 §2.2): ITS ONE BOUND THE TRADING CAPITAL ÷ THE PRICE, judged again at the
            #: new price on the Profile as it is now (adversarial review of R8's final text, finding 1: kept at its size,
            #: moved up, it rested above it) — refused above it, « Max $x », never a smaller size in silence: the size
            #: typed is the trader's, as the ticket's own rule (`sizing._typed_size`)
            from openinterests.account.profile import money
            capital = self._profile_bounds(account)[0]
            if capital is not None and size * entry > capital:
                return None, f"Max {money(capital)}"
        #: ITS LIQUIDATION AND ITS MARGIN JUDGED BEFORE ANYTHING IS CANCELLED, AS « PLACE ORDER »'S (`margin.choose`;
        #: review of 1e44dbb6: the old limit cancelled, then the new one refused for want of margin): the new size at that
        #: leverage, against the account's free margin and what the old order holds — given back by its cancel
        #: THAT GIVEN BACK ESTIMATED AT THE MOST PRUDENT OF THE ORDER'S LEVERAGE AND THE ACCOUNT'S NOW (Codex adversarial
        #: review of 556c77f6; the framing's H6, open: the margin of an order on the book after a leverage changed)
        free = self.free(account, coin) + qty * lim / max(lev, int(f["leverage"][0]))
        got, why = margin.choose(notional=size * entry, limit=entry, stop=new_stop, short=not long, free=free,
                                 max_leverage=f.get("top"), at_most=lev)
        if got is None and margin.figures(why) is not None:
            return None, "Insufficient margin"
        if got is None:
            return None, f"Beyond the liquidation at the order's {lev}× leverage — cancel the order and place a new one."
        if self.paused(account):
            return None, PAUSED
        if any(o.get("cloid") not in rest["cloids"].values() for o in f["listed"].values()):
            #: AN ORDER PLACED ELSEWHERE ON ITS MARKET: its placement would be refused (`_begin`, one trade per market) once
            #: its limit is cancelled, the limit lost — refused before, in the same words
            return None, f"{ONE_PER_MARKET} · an order is live on {coin}"
        #: ITS IDEA KEPT (adversarial review of these gestures, finding 2: re-placed, a strategy's order lost its idea —
        #: its stop then removable, R8 §1.2)
        plan = dict(figures, long=long, leverage=lev, gtc=True, quote=None,
                    **({"risk": f"{risk}"} if risk is not None else {}), **({"idea": rest["idea"]} if rest.get("idea") else {}))
        return dict(S.cancel(coin, rest, now), then=plan), ""

    def _step(self, key, account, mine, coin, gesture, quote, own, gid) -> tuple:
        """THE NEXT STEP OF THE ACCOUNT'S SEQUENCE, prepared — begun if none —, or where it ended. A step relayed whose
        answer was unread waits for its expiry, then is decided on what Hyperliquid holds. An interrupted entry's
        removal comes before any other gesture, whatever its market; an interrupted close is over."""
        now = self._ms()
        seq = own.sequence()
        if seq and seq.get("sent"):
            #: ITS NONCE PROVED SPENT BY OUR NOOP (`_settle`, kept on disk): decided now, never another noop, never the wait
            spent = self._spent(seq)
            if now <= seq["until"] + GRACE_MS and not spent and not self._landed_since(account, seq):
                #: AN EXIT'S OUTCOME UNKNOWN — its relay unanswered, or a restart since it was given to sign —: the noop
                #: on its nonce offered (`_settle_offer`); else, or a relay of this process that may still send it,
                #: its expiry waited for
                offer = self._settle_offer(key, account, own, seq, mine) if self._unsure(seq) else None
                #: NEVER A WAIT OF 0 (the page reads 0 as no wait, and would sign a step it was not given)
                return offer or (200, {"wait": max(seq["until"] + GRACE_MS - now, 1)}, [])
            status, out, _h = self._decide(account, seq, own)[0]
            if status != 200 or out.get("done"):
                return status, out, []
            return self._step(key, account, mine, coin, gesture, quote, own, gid)   # the recovered state, dispatched anew
        elif seq and not self.live(seq) and seq.get("then") and seq["step"] == S.UNPROTECT:
            #: « MODIFY ORDER » INTERRUPTED IN ITS CANCEL, ITS LIMIT'S REST GONE: that cancel finished by the next gesture,
            #: nothing placed again (its page gone)
            new = {k: v for k, v in seq.items() if k != "then"}
            if not own.put(new, was=seq):
                return 409, {"say": ONE_AT_A_TIME}, []
            self._released(seq, new)
            seq = new
        elif seq and not self.live(seq) and seq["step"] != S.UNPROTECT:
            #: AN INTERRUPTED ENTRY'S PROTECTIONS REMOVED; ANY OTHER GESTURE INTERRUPTED IS OVER — never undone: a cancel's
            #: or a « Set stop »'s orders protect what is held
            new, _say = (None, None) if seq["kind"] != "entry" else \
                S.undo(seq, self._facts(account, seq["coin"], urgent=True), S.NOT_PLACED)
            new = new and dict(new, until=now + LIFE_MS)
            #: « MODIFY ORDER »'S PLACEMENT INTERRUPTED: ITS END SAID (review of 1e44dbb6) — its old order is gone
            said = f"{NOT_AGAIN} · {S.NOT_PLACED}" if seq.get("replaces") and new is None else None
            if not own.put(new, was=seq, say=said):
                return 409, {"say": ONE_AT_A_TIME}, []
            self._released(seq, new)
            seq = new
        held = own.lone(now) if seq is None else 0
        if held:
            #: A FIRST LEVERAGE GIVEN TO SIGN, ITS SIGNATURE ALIVE (`hold_lone`): the gesture waits for the last of them
            return 200, {"wait": max(held - now, 1)}, []
        if seq is None:
            #: AN ENTRY BEGUN ONLY ON ITS RESERVATION, R0 WRITTEN BEFORE ANY READ OF THE ACCOUNT (rule 1; `perpDexs`, 20 an
            #: hour, names the network's path): no room within a few seconds, `Busy` — nothing read, nothing placed —; its
            #: press's reads drawn from it, and what it does not use given back at once when nothing begins. A change of
            #: the limit within the entries' share (`budget`)
            #: A LIMIT'S CHANGE LIKEWISE (Fable's design of 2026-11-23, A2; the session's change admitted read by read
            #: against a minute its own entry had just filled, refused half-way): its class decided before any read,
            #: from the account's own record — a limit resting there, its change not of the Target alone (a protection's);
            #: else « Modify order » finds nothing to modify, read as an exit's
            exact = None if gesture not in ("enter", "modify") else self.perp_dexes() is not None
            changing = gesture == "modify" and quote.get("key") != "target" and bool((own.opened(coin) or {}).get("gtc"))
            #: AN ENTRY'S PRESS WAITS FOR ITS PLACE, NEVER REFUSED WHILE THE LINE CAN HOLD IT (framing 67, « Reprise de
            #: conception », 2026-11-24 — Vincent's journey of 06:39: the first entry « Busy 35 s » beside the Markets
            #: pass and its own page; « ni une première entrée qui se bloque elle-même »): short of room, A TICKET IN THE
            #: QUEUE under its account, nothing written (Fable's review of #1514), its page told to wait
            #: (`budget.Waiting`); the head admitted whole, the background, the pages and the other presses held back
            #: while it lives; « Busy » only past the line. At least what the account's last entry learnt it costs
            #: (`_press_room`, the server's own reads)
            r0 = self._press_room(account, bool(exact)) if gesture == "enter" or changing else \
                R0_EXACT if exact else R0_DISCOVERY
            #: « MODIFY ORDER »'S PLACEMENT IN THE SAME QUEUE (Vincent's Testnet journey of 2026-11-24 12:47:30: « Busy —
            #: try again in 48 s » at its press, its reservation outside the queue): every gesture needing the entries'
            #: room waits for it, said, never « Busy » while the line can hold it
            patient = (gesture == "enter" or changing) and isinstance(gid, str) and bool(gid)
            #: ONE PRESS OF AN ACCOUNT AT A TIME — AN ECONOMY (its reads made once): another under way, told to wait a
            #: second, nothing read; each reservation is its own request's (a new id), never another's. ONLY BETWEEN
            #: PRESSES THAT RESERVE (Codex adversarial review of b1863bd8: a change waiting for its room held « Cancel »
            #: and « Close » of the account up to 12 s): an exit never waits behind one — it begins, and the press,
            #: admitted after, finds the account's gesture under way (`own.begin`)
            reserving = gesture == "enter" or changing
            with self._lock:
                if reserving and account in self._pressing:
                    return 200, {"wait": 1000}, []
                if reserving:
                    self._pressing.add(account)
            try:
                if own.sequence() is not None or own.lone(now):
                    #: BEGUN SINCE THIS REQUEST READ THE ACCOUNT (an economy: its reads not made for nothing): told to
                    #: wait a second, the gesture dispatched again
                    return 200, {"wait": 1000}, []
                #: ITS WAIT FOR ROOM NAMED IN ITS TIMING LINE (the same journey: 7.6 s and 11.7 s read as `state.dexes`)
                with self._phase("budget.reservation"):
                    rid = self.budget.reservation(r0, patient=patient, account=account if patient else None) \
                        if gesture == "enter" or changing else None
                self._tl.press = {"r0": r0, "entry": gesture == "enter", "changing": changing,
                                  "base": R0_EXACT if exact else R0_DISCOVERY}
                try:
                    with B.low(gesture == "enter" or changing, draw=rid):
                        seq, why = self._begin(account, coin, gesture, quote, own, now, gid, rid)
                finally:
                    self._tl.press = None
                    if rid and (seq or {}).get("rsv") != rid:     # its own, never begun: given back
                        self.budget.release(rid)
            finally:
                if reserving:
                    with self._lock:
                        self._pressing.discard(account)
            if seq is None:
                return 409, {"say": why}, []
        elif seq["step"] == S.UNPROTECT and not seq.get("then") and gesture != "close":
            #: WHAT A SEQUENCE PLACED IS REMOVED BEFORE ANY OTHER GESTURE — « CLOSE » ASIDE (the framing's rule 6; Codex
            #: adversarial review of a2eaeca9: absorbed by an entry's recovery, « done » with its reason, the position
            #: still open): it takes the recovery over below
            pass
        elif seq["coin"] != coin or (gesture != "close" and seq.get("gid") != gid and (
                seq["kind"] in ("modify", "reduce", "target", "remove") or seq.get("then") or seq.get("replaces")
                or seq["kind"] != KINDS.get(gesture, gesture))):
            #: ANOTHER GESTURE UNDER WAY: its own press only continues it — a change or a reduce, by its own id only (lot
            #: L4; Codex adversarial review of 6e8b1a89: a second tab's Reduce never takes the first one's part) —
            #: « MODIFY ORDER »'S CANCEL AND ITS PLACEMENT TOO (Codex adversarial reviews of 14fc8481 and 3e294f1f: a
            #: Cancel taking them over could lead to an order placed; the decision of 2026-11-23: « One order at a
            #: time » for every other gesture, « Close » aside, as before this branch) — what a waiting press of another
            #: tab claimed already given back above
            return 409, {"say": ONE_AT_A_TIME}, []
        elif gesture == "close" and seq["kind"] != "close":
            rec = own.opened(coin) or {}
            new = dict(S.close(coin, now, prior=seq, rest=rec if rec.get("gtc") else None), gid=gid)
            if not own.put(new, was=seq):
                return 409, {"say": ONE_AT_A_TIME}, []
            self._released(seq, new)
            seq = new
        if seq.get("spread"):
            seq, said = self._spread(own, seq, now)
            if seq is None:
                return said
        #: READ NOW — a step begun in this request reads nothing twice (`reading`)
        with self._tagged("facts"), self._low(seq):
            try:
                f = self._facts(account, seq["coin"])
                return self._next(key, account, mine, seq, f, own)      # its orders read there, when asked
            except B.Busy as busy:
                if not self._ended_on_busy(seq):
                    raise
                #: « MODIFY ORDER »'S PLACEMENT REFUSED AT A STEP'S PREPARATION: UNDONE, SAID (A3, as at its signer's
                #: fetch) — nothing written before its reads: `_next` writes only once they are made; what it placed
                #: removed by the steps that follow, an exit's
                new, say = S.undo(seq, {"listed": {}}, str(busy))
                if new is None:
                    return self._put(own, None, seq, say)
            if not own.put(new, was=seq):
                return 409, {"say": ONE_AT_A_TIME}, []
            self._released(seq, new)
            with B.low(False):
                return self._next(key, account, mine, new, self._facts(account, new["coin"]), own)

    def _decide(self, account: str, seq: dict, own) -> tuple:
        """`(the answer, the facts read or None)`: A STEP SENT DECIDED ON WHAT HYPERLIQUID HOLDS NOW — past its expiry, or
        once nothing of it can land any more (its order landed, `_landed_since`; its nonce spent by our noop, `_settle`):
        no late arrival can change it."""
        #: « SET TARGET » AS « SET STOP » (adversarial review of Set Target, finding 2): its signature perhaps posted by
        #: the page — what Hyperliquid holds decides
        if seq.get("why") in S.CONFIRM_AGAIN and seq["kind"] not in ("stop", "target", "remove", "entry"):
            #: REFUSED AT ITS RELAY ON WHAT THE PRESS CONFIRMED (`_confirmed`): never sent by us — the gesture ends,
            #: said; never sent again on what is held now (O2). AN ENTRY'S NEVER (Codex adversarial review of 3e294f1f:
            #: its stop changed between its fetch and its relay — ended there, its protections left resting): its undo
            #: below, what it placed removed, its reason said
            return self._put(own, None, seq, seq["why"]), None
        with self._low(seq, back=True):
            f = self._facts(account, seq["coin"], urgent=True)
            self._attribute(account, seq, None, f)
            new, say = S.after(seq, None, f)
        if seq["kind"] == "entry" and seq["step"] == S.ENTRY:
            #: AN ENTRY DECIDED PAST ITS EXPIRY — refused at its relay for any reason, its answer lost, posted by its page
            #: despite a refusal —: THE ONE RULE (`sequences.recover`; the framing's « Règle de remise en ordre d'une
            #: entrée »), re-read against its plan; its own position by its order (`_attribute`) or its limit resting
            new, say = self._recovered(seq, f, seq.get("why"), new, say)
            return self._put(own, new, seq, say, f), f
        if seq.get("why") in S.CONFIRM_AGAIN and seq["kind"] != "entry":
            #: « SET STOP » REFUSED AT ITS RELAY, ITS SIGNATURE PERHAPS POSTED BY THE PAGE (Codex adversarial review of
            #: 08039892): what Hyperliquid holds decides — a stop placed on an account flat since, removed; one placed
            #: on a position held, kept and said; none placed, the refusal said
            if new is not None and new["step"] == S.UNPROTECT:
                new = dict(new, say=seq["why"])
            elif new is None and say not in (S.STOP_SET, S.TARGET_SET, *S.REMOVED.values()):
                say = seq["why"]
        elif seq.get("why") and (seq["kind"] == "entry" and seq["step"] in (S.LEVERAGE, S.PROTECT, S.ENTRY)
                                 or seq["why"].startswith(B.BUSY)):
            #: AN ENTRY REFUSED AT ITS RELAY, NEVER POSTED BY US (`_relay_step`): not placed, its reason said — never
            #: « Not filled »; placed after all (its signature posted by the page), what Hyperliquid holds — its stop
            #: changed included (review of 1e44dbb6: said « not placed » over a limit landed, left unrecorded)
            if new is not None and new["step"] == S.UNPROTECT:
                new = dict(new, say=seq["why"])
            elif new is None and say not in S.PLACED:
                say = seq["why"]
        return self._put(own, new, seq, say, f), f

    @staticmethod
    def _recovered(seq: dict, f: dict, why, new, say) -> tuple:
        """AN ENTRY DECIDED OFF ITS HAPPY PATH — refused for any reason (`why`), its answer lost, posted by its page
        despite a refusal —: THE ONE RULE (`sequences.recover`; the framing's « Règle de remise en ordre d'une entrée »)
        over what `after` decided — re-read against its plan, its own position by its order (`_attribute`) or its limit
        resting. Nothing refused and placed as planned: `after`'s answer stands."""
        if not why and not (new is None and say in S.PLACED):
            return new, say
        listed = {o.get("cloid") for o in f["listed"].values()}
        got = S.recover(seq, f, why, own=bool(f.get("ours")) or seq["cloids"].get("entry") in listed)
        return got or (new, say)

    def _unsure(self, seq: dict) -> bool:
        """AN EXIT'S STEP SENT WHOSE OUTCOME NO RELAY OF THIS PROCESS WILL READ: its relay answered unknown, or refused to
        post it (its signature the page's), or the service started again since it was given to sign (`_boot`) — never
        a step whose relay may still send it (a second tab, the page between its signature and its relay: a noop then
        would cancel the user's own exit). An entry's steps: never (its GO, its reservation — out of this lot)."""
        signed = seq.get("signed") or {}
        return (bool(seq.get("sent")) and not self._entering(seq) and signed.get("prep") == seq.get("prep")
                and bool(signed.get("unsure") or signed.get("boot") != self._boot))

    def _landed_since(self, account: str, seq: dict) -> bool:
        """A STEP GIVEN TO SIGN BEFORE A RESTART, LANDED (P2, `_landed`: its orders known by their cloids, its cancel's
        order no longer open) — its answer never read by the relay that sent it: decided now, as that relay would
        have. Only after a restart: a relay that answered has read it already."""
        signed = seq.get("signed") or {}
        if not self._unsure(seq) or signed.get("unsure"):
            return False
        with self._low(seq, back=True):
            return self._landed(account, seq["step"], signed.get("action") or {})

    def _settle_offer(self, key, account, own, seq, mine) -> "tuple | None":
        """THE NOOP ON THE NONCE OF `seq`'S STEP, PREPARED FOR THE PAGE TO SIGN (`SETTLE`) — by the agent that signed the
        step, nonces being each signer's own —, the step marked unsure; None when none may be: an entry's step, another
        agent recorded since, SETTLE_MAX given already, too little of its life left."""
        signed = seq.get("signed") or {}
        n = int(seq.get("settle") or 0)
        if (not seq.get("sent") or self._entering(seq) or signed.get("prep") != seq.get("prep") or n >= SETTLE_MAX
                or self._spent(seq)
                or not mine or mine.get("address") != signed.get("agent")
                or self._ms() + SETTLE_MARGIN_MS >= int(signed.get("end") or 0)):
            return None
        made, ident = actions.noop(expires_after=int(signed["end"])), secrets.token_hex(16)
        if not own.put(dict(seq, signed=dict(signed, unsure=True), settle=n + 1, settling=ident), was=seq):
            return None
        with self._lock:
            self._preps[ident] = {"key": key, "account": account, "agent": signed["agent"], "coin": seq["coin"],
                                  "action": made.action, "nonce": signed["nonce"], "end": made.expires_after,
                                  "seq": seq["id"], "step": seq["step"], "ident": ident, "noop": seq["prep"]}
        self._step_named(SETTLE, _kind(seq))
        return 200, {"id": ident, "shown": S.shown(made.action), "step": SETTLE}, []

    @staticmethod
    def _spent(seq: dict) -> bool:
        """THE NONCE OF `seq`'S CURRENT STEP PROVED SPENT BY OUR NOOP (`State.mark_spent`): only that very step, sent —
        never an earlier step's mark carried over to its retry (Codex adversarial review of 7d501563)."""
        signed = seq.get("signed") or {}
        return bool(seq.get("sent") and signed.get("spent") and signed.get("prep") == seq.get("prep"))

    @staticmethod
    def _settling(seq, p) -> bool:
        """`seq` still at the step whose noop `p` is, sent, that noop its last offered."""
        return bool(seq) and bool(seq.get("sent")) and (seq["id"], seq["step"], seq.get("prep"), seq.get("settling")) == (
            p["seq"], p["step"], p["noop"], p["ident"])

    def _settle(self, p, sig, account, own, key, mine) -> tuple:
        """THE NOOP RELAYED (`_settle_offer`): answered `ok` — `{"status": "ok", "response": {"type": "default"}}`, as
        Hyperliquid documents it — or refused in its own words for a nonce already used or an action expired (`noop_spent`),
        the step's nonce can never serve again: its action can never apply later, decided now on what Hyperliquid holds
        (`_decide`), its next step prepared. Any other answer, or none: nothing concluded — never
        « applied » from a refusal (the nonce may be used for another reason, or the noop not allowed) —, no other noop
        for the step, its expiry waited for as before. An exit's: counted in the machine's minute, never refused."""
        seq = own.sequence()
        self._step_named(SETTLE, seq and _kind(seq))
        if not self._settling(seq, p):
            return 409, {"say": "Refused."}, []
        if self._spent(seq):
            #: ANOTHER NOOP ALREADY SPENT THE NONCE (another tab's): not sent again — decided from that evidence
            put, f = self._decide(account, seq, own)
            return self._then(key, account, mine, put, f, own) if f is not None else put
        try:
            with self._low(seq, back=True):
                answer = self._exchange({"action": p["action"], "nonce": p["nonce"], "signature": sig,
                                         "vaultAddress": None, "expiresAfter": p["end"]}, account, wait_s=EXIT_ANSWER_S)
        except OSError:
            answer = None
        #: `ok`, OR ITS NONCE SAID UNUSABLE IN HYPERLIQUID'S OWN WORDS (`noop_spent`): the action can never apply later
        spent = noop_spent(answer, p["nonce"])
        if not spent:
            _log.info("orders %s settle %s: nothing concluded (%s), its expiry waited for", account[:10], seq["kind"],
                      "unanswered" if answer is None else refusal_said(answer) or "answered")
            own.put(dict(seq, settle=SETTLE_MAX), was=seq)
            return 200, {"next": True, "wait": max(int(seq["until"]) + GRACE_MS - self._ms(), 0)}, []
        _log.info("orders %s settle %s: its nonce spent, decided now", account[:10], seq["kind"])
        #: THE EVIDENCE WRITTEN FIRST, ON THE STEP'S OWN RECORD (Codex adversarial review of 5c43f22e: another tab's noop
        #: offered meanwhile replaced `settling`, this one's decision failed its compare-and-swap and the next noop, its
        #: nonce used, sent the exit to its expiry; a read-back failing after the `ok` lost it): whatever happens next,
        #: the next ask decides from it at once (`_step`)
        marked = own.mark_spent(p["seq"], p["noop"], p["nonce"])
        if marked is None:
            #: A LATE `ok` — its step recovered at its expiry and its retry prepared meanwhile (Codex adversarial review
            #: of 7d501563): dropped, decides nothing; the retry has its own nonce, and its own noop if it is unsure
            _log.info("orders %s settle %s: its step no longer the one sent, the noop's ok dropped", account[:10],
                      seq["kind"])
            return 409, {"say": "Refused."}, []
        put, f = self._decide(account, marked, own)
        return self._then(key, account, mine, put, f, own) if f is not None else put

    @staticmethod
    def _entering(seq: dict) -> bool:
        """AN ENTRY'S STEP — its leverage, protections, entry — or, IN A CHANGE OF THE LIMIT, THE LIMIT'S OWN STEP (what
        can fill): its reads refused at the read budget's reserve (`orders.budget`); every other step an exit's or a
        protection's, never refused. A STEP IS CLASSED BY WHAT IT DOES, NEVER BY ITS SEQUENCE (Testnet session of
        2026-11-23, 08:05:25: « Modify order »'s second step, the attached Target resized, read at the entries' line and
        refused « Busy », the change stopped half-way — the budget's own text puts « a Target moved » among the
        protections): a stop's or a Target's step in a limit's change is a protection's."""
        if seq["kind"] == "entry":
            return seq["step"] != S.UNPROTECT
        mods, i = seq.get("mods") or (), seq.get("i", 0)
        return seq["kind"] == "modify" and bool(seq.get("order")) and i < len(mods) and mods[i]["role"] == "entry"

    def _ended_on_busy(self, seq: dict) -> bool:
        """A STEP WHOSE `Busy` ENDS ITS SEQUENCE, NOTHING IN FLIGHT (Fable's design of 2026-11-23, A3): « Modify order »'s
        placement, at any of its steps — undone, what it placed removed, said (`NOT_AGAIN`); never left live for the page
        to ask again while the account holds nothing of it. An exit's are never ours."""
        return seq["kind"] == "entry" and bool(seq.get("replaces")) and self._entering(seq) and not seq.get("sent")

    def _check_bodies(self, account: str, coin: str, free: bool = True) -> list:
        """THE BODIES AN ENTRY'S CHECK READS ON HYPERLIQUID, IN ONE PLACE (Fable's design, rule 2): its market's facts —
        position, book, orders, leverage (`_facts`, `full`) —, the pause's first reads on every dex (`pause_reads`) and the
        desk's free margin (`_free_bodies`). The press reads them (`_press_reads`), the entry's checks too
        (`_entry_refusal`), and its reservation is priced on them (`_entry_need`)."""
        on = _on(dex_of(coin))
        return [{"type": "clearinghouseState", "user": account, **on}, {"type": "l2Book", "coin": coin},
                {"type": "frontendOpenOrders", "user": account, **on},
                {"type": "activeAssetData", "user": account, "coin": coin}] + self.pause_reads(account) + (
            self._free_bodies(account, coin) if free else [])

    def _entry_need(self, account: str, coin: str, desk: int, free: bool = True) -> int:
        """WHAT THE REST OF AN ENTRY COSTS, PRICED ON ITS PRESS'S OWN READS (Fable's design, rule 2): its check set as just
        answered — each body `_check_bodies` names, the orders (Mainnet) or the state and orders (Testnet) of every dex
        its pause's answers name, at their documented weight and the rows they returned —, and `desk`, the desk's own
        reads at the press (its book, its idea's prices); twice — the entry's fetch and its relay —, STEPS, and the most
        their answers may add, held one round at a time (Testnet's discovery: 125). One the
        press no longer holds (read again after a record retired, `_retire_if_gone`): read now — never priced on a guess."""
        check, most = self._priced(account, self._check_bodies(account, coin, free))
        return STEPS + 2 * (check + desk) + most

    def _priced(self, account: str, bodies: list) -> "tuple[int, int]":
        """`(what a check reading `bodies` costs, the most its answers may add)`, PRICED ON THEM AS JUST ANSWERED (Fable's
        design, rule 2): each body at its documented weight and the rows it returned, with the orders (Mainnet) or the
        state and orders (Testnet) of every dex its pause's answers name. One the request no longer holds: read now —
        never priced on a guess."""
        missing = [b for b in bodies if self.held(b) is None]
        if missing:
            self._read(missing)()
        got = {json.dumps(b, sort_keys=True): (b, self.held(b)) for b in bodies}
        pause = self.pause_reads(account)
        answers = [got[json.dumps(b, sort_keys=True)][1] for b in pause]
        if pause[0]["type"] == "clearinghouseState":
            more = _books(account, [b.get("dex", "") for b, st in zip(pause, answers)
                                    if any(D(str(r["position"]["szi"])) for r in _positions(st))])[1::2]
        else:
            more = _books(account, self._discovered(account, answers[0], answers[1]))
        for b in more:
            got.setdefault(json.dumps(b, sort_keys=True), (b, self.held(b)))
        check = sum(B.weight(b) + B.extra(b, a) for b, a in got.values())
        #: AND THE MOST ITS ANSWERS MAY ADD, HELD WHILE A CHECK'S ROUND IS ANSWERED (Codex adversarial review of
        #: 84288d76; `budget.charge`): given back after it — the peak, one round at a time, never a sum
        return check, sum(B.most(b) for b, _a in got.values())

    def _low(self, seq: dict, back: bool = False):
        """THE READS AND SENDS OF `seq`'S STEP: an entry's, or a limit's step in a change, drawn from the reservation of
        its press (`rsv`), never refused by us; any other step's an exit's."""
        return B.low(self._entering(seq), draw=seq.get("rsv"), back=back)

    @staticmethod
    def _reserving(seq: dict) -> bool:
        """A SEQUENCE WHOSE RESERVATION STILL SERVES: an entry still entering; « Modify order »'s cancel, its placement to
        come — kept across the cancel's steps, an exit's, never drawn."""
        if seq.get("then"):
            return True                                 # « Modify order »'s cancel: its placement to come
        return seq["kind"] == "entry" and seq["step"] != S.UNPROTECT

    def _proven(self, account: str, seq: dict, f: dict) -> bool:
        """THE POSITION HELD NOW PROVEN THE ENTRY'S FILL (`_continuous`) — ITS READ FAILED OR MALFORMED: NOT PROVEN (the
        framing's rule 7; Codex adversarial review of 94ec11d4: it raised out of `_put`, the cleanup never ended): the
        cleanup ends as an attribution unproven — no record, no R, the stop covering the position kept; the trade in
        History all the same, from Hyperliquid's fills."""
        try:
            return self._continuous(account, seq, f)
        except (OSError, KeyError, TypeError, ValueError, ArithmeticError) as exc:
            _log.info("orders %s: a fill's continuity unread (%s: %s), not proven", account[:10], type(exc).__name__, exc)
            return False

    def _rest_filled(self, account: str, was: dict, cloid: "str | None" = None) -> str:
        """A LIMIT'S OWN FILL READ BY ITS CLOID (`orderStatus`, 2) once its cancel ended — « Modify order »'s original
        limit (`cloids.rest`), or an entry's own (`cloid`): "none" — read, nothing of it filled —, "filled", or
        "unread"."""
        try:
            got = self._info({"type": "orderStatus", "user": account, "oid": cloid or was["cloids"]["rest"]},
                             urgent=True)
            o = got["order"]
            whole, left = D(str(o["order"]["origSz"])), D(str(o["order"]["sz"]))
            return "filled" if o.get("status") == "filled" or whole != left else "none"
        except (OSError, KeyError, TypeError, ArithmeticError, ValueError):
            return "unread"

    def _renew(self, seq: dict) -> None:
        """ITS RESERVATION KEPT 60 s MORE (`LEASE_MS`): a sequence that still draws from it, within its lease."""
        deadline = int(seq.get("lease") or int(seq.get("at") or 0) + LEASE_MS)
        if seq.get("rsv") and self._reserving(seq) and self._ms() <= deadline:
            #: AN ABSOLUTE EXPIRY, THE PRESS'S DEADLINE (Codex adversarial review of 556c77f6): gone from the minute then
            self.budget.renew(seq["rsv"], until=deadline / 1000)

    def _released(self, was: "dict | None", new: "dict | None") -> None:
        """A RESERVATION GIVEN BACK once its sequence no longer needs it — an entry placed, undone, ended, given way to a
        close; a limit's change past its limit's last step, ended, taken over —: what it did not use, at once (else it
        leaves the minute with its instant)."""
        rid = (was or {}).get("rsv")
        if rid and not (new and new.get("rsv") == rid and self._reserving(new)):
            self.budget.release(rid)

    def _next(self, key, account, mine, seq, f, own) -> tuple:
        """THE STEP AFTER `seq`, PREPARED ON `f` — read at a preparation, or read back by the relay that answers it (the
        Testnet rehearsal of 2026-11-18: a preparation asked between two relays, its facts read again a few ms after the
        read-back) —; ended, said. Every step prepared is read again at its relay before it is sent (`_relay_step`,
        `sequences.still`): a fill between its read-back and its signature changes what is sent, never sends it stale."""
        now = self._ms()
        new, say = S.ready(seq, f)
        if new is None:
            #: « MODIFY ORDER »'S CANCEL ENDED: ITS PLACEMENT BEGUN THERE (`_put`), ITS FIRST STEP PREPARED AT ONCE
            return self._then(key, account, mine, self._put(own, None, seq, say, f), f, own)
        if new["step"] == S.CLOSE and not S.remains(new, f):
            return self._put(own, None, seq, S.POSITION_CHANGED, f)
        made, new = S.action(new, f, expires_after=now + LIFE_MS)
        if new.get("then") and f["position"]:
            new = dict(new, filled=True)                # « Modify order »'s limit filled: never placed again
        self._step_named(new["step"], _kind(new))
        ident = secrets.token_hex(16)
        if not own.put(dict(new, until=made.expires_after, sent=False, prep=ident), was=seq):
            return 409, {"say": ONE_AT_A_TIME}, []
        self._released(seq, new)
        self._renew(new)
        with self._lock:
            self._preps[ident] = {"key": key, "account": account, "agent": mine["address"], "coin": seq["coin"],
                                  "action": made.action, "nonce": own.nonce(mine["address"], now),
                                  "end": made.expires_after, "seq": new["id"], "step": new["step"], "ident": ident,
                                  #: A CLOSE'S POSITION AS IT WAS SIZED ON, ITS ENTRY PRICE WITH IT (`_confirmed`)
                                  **({"entry": f"{f['entry']}"} if new["step"] == S.CLOSE else {})}
        return 200, {"id": ident, "shown": S.shown(made.action), "step": new["step"]}, []

    def _then(self, key, account, mine, put: tuple, f, own) -> tuple:
        """A RELAY'S ANSWER: its sequence written (`_put`) — ended, said; else its next step prepared on `f`."""
        status, out, _h = put
        if status != 200 or not out.get("next") or out.get("id"):
            return put                                  # ended, refused — or its next step prepared already
        status, out, h = self._next(key, account, mine, self._tl.written, f, own)
        new = self._tl.written
        memo, read_at = getattr(self._tl, "memo", None), getattr(self._tl, "read_back_at", None)
        self._tl.read_back_at = None
        if status == 200 and out.get("id") and memo and read_at is not None and new and new.get("step") == S.UNPROTECT \
                and new.get("kind") in READ_BACK_CHECKED:
            #: A REMOVAL PREPARED ON THIS RELAY'S READ-BACK — made after its send —, CHECKED AT ITS SIGNER'S FETCH ON THAT
            #: VERY READ (Fable's lever D; journey of 2026-11-24 18:32: Cancel 5.06 s, its second step's fetch a read
            #: round of its own): never past a later send of the account, never older than KEPT_MS; its relay reads anew
            with self._lock:
                p = self._preps.get(out["id"])
                if p is not None:
                    p["read_back"] = (read_at, self._sends.get(account, 0),
                                      {k: v for k, v in memo.items() if v.done() and not v.exception()})
        return status, ({"next": True, **out} if status == 200 and out.get("id") else out), h

    def _serve_step(self, p) -> str:
        """A STEP GIVEN TO SIGN — "" — OR WHY NOT (security review 2026-11-18, I1: the checks lived at the relay only, and
        a page script that signed what it was given and posted it to Hyperliquid itself went around them, again and
        again). An action given to sign is in flight, whatever the page does with its signature: still its sequence's
        current step, never given before; an entry's checks replayed now (§6.4: the idea alive, the order sendable on the
        book now, the figures unchanged, still no position nor order on the market, its protections resting, its leverage
        set, the account's entries not paused) — refused, what was placed is removed —; a change of the order on the book
        likewise; every other step read again — what is held now calls for this very action, else nothing is given (the
        page asks its next step again, prepared on what is read then). Passed, the sequence marked sent BEFORE the action
        leaves: a step prepared again waits for its expiry and its read-back (`_step`)."""
        own = self._state(p["account"])
        seq = own.sequence()
        if p.get("noop"):
            #: A NOOP ON THE STEP'S NONCE (`_settle_offer`): no check — it engages nothing, adds no exposure (never the
            #: GO's) —, given while its step is still the one sent and it is its last offered
            self._step_named(SETTLE, seq and _kind(seq))
            return "" if self._settling(seq, p) and not self._spent(seq) else "Refused."
        self._step_named(p["step"], seq and _kind(seq))
        if not seq or (seq["id"], seq["step"], seq.get("prep")) != (p["seq"], p["step"], p["ident"]) or seq.get("sent"):
            return "Refused."
        self._renew(seq)
        back = p.get("read_back")
        if back and back[1] == self._sends.get(p["account"], 0) and self._ms() - back[0] <= KEPT_MS \
                and getattr(self._tl, "memo", None) is not None:
            #: ITS PREPARING RELAY'S READ-BACK, NO SEND OF THE ACCOUNT SINCE (`_then`): its checks read on it
            self._tl.memo.update(back[2])
        with self._low(seq):
            try:
                why, become = self._refusal(p, seq)
            except B.Busy as busy:
                if not self._ended_on_busy(seq):
                    raise
                #: A LIMIT'S STEP THE BUDGET REFUSES ENDS ITS CHANGE, SAID — NOTHING IN FLIGHT (`sent` still false):
                #: never left live for the page to ask again (Testnet session of 2026-11-23: six asks in four seconds,
                #: each writing the change live for 25 s, « Cancel » refused meanwhile), as an entry's is undone: what it
                #: placed removed, its next ask preparing that removal
                new, say = S.undo(seq, {"listed": {}}, str(busy))
                why, become = str(busy), (new, say or str(busy), None)
        if not why:
            why, become = self._go_last(p, seq)
        if why:
            if become is not None:
                new, say, f = become
                self._put(own, new, seq, say, f)
            return why
        #: WHAT SETTLES IT IF ITS OUTCOME IS NEVER READ (`_settle_offer`, `_landed_since`), kept with it on disk: its nonce,
        #: its agent, its expiry, its action, this process — a step's own, never the last step's
        signed = {"prep": p["ident"], "nonce": p["nonce"], "agent": p["agent"], "end": p["end"], "action": p["action"],
                  "boot": self._boot}
        if not own.put(dict(seq, sent=True, signed=signed, settle=0, settling=None), was=seq):
            return ONE_AT_A_TIME
        return ""

    def _go_last(self, p, seq) -> tuple:
        """THE GO ASKED AGAIN LAST (Fable's design, rule 5; Codex adversarial review of f071a103: it ended while the checks
        read) — after the network's reads, right before the step is given to sign and before it is posted; a local read,
        nothing spent. `(why, what the sequence becomes)` as `_refusal`."""
        why = self._exposure_refused(p, seq)
        if not why:
            return "", None
        if p["step"] == S.ENTRY:
            new, say = S.undo(seq, {"listed": {}}, why)
            return why, (new, say or why, None)
        return why, (None, why, None)

    def _refusal(self, p, seq) -> tuple:
        """`(why, what the sequence becomes)`: why the step may not go now — "" when it may —, and then `(new, say, f)`,
        or None when it stays as it is (another step is due: prepared anew on the next ask). THE SAME CHECKS, ALL OF
        THEM, when the signer fetches it and again at its relay (mandate §6.4; Codex adversarial review of bf7fd6fa: a
        stop removed between the two; Vincent's objection to #1417: the idea, the Profile, the book — the desk's own
        checks — replayed at the relay too)."""
        account = p["account"]
        why = self._exposure_refused(p, seq)
        if why:
            #: THE GO, AGAIN, AT THE STEP THAT ADDS EXPOSURE (Codex adversarial review of b9c44969: an entry prepared
            #: before the GO ended was fetched and relayed after it): an entry's undone as any check refused at its relay,
            #: a limit's change stopped where it stands
            if p["step"] == S.ENTRY:
                new, say = S.undo(seq, {"listed": {}}, why)
                return why, (new, say or why, None)
            return why, (None, why, None)
        #: AN EXIT'S CHECKS READ IN ONE ROUND (`_check_round`): what the branches below read, sent together first
        self._soon(self._check_round(account, p, seq))
        if p["step"] == S.ENTRY:
            try:
                return self._entry_refusal(p, seq)
            except B.Busy as busy:
                #: THE MINUTE FULL FOR ITS CHECKS (`orders.budget`): not sent, what it placed removed, the minute said
                new, say = S.undo(seq, {"listed": {}}, str(busy))
                return str(busy), (new, say or str(busy), None)
        if p["step"] == S.MODIFY and seq.get("order"):
            #: « MODIFY ORDER » IS AN ENTRY'S CHANGE: none given once entries are paused (§6.6) — stopped where it stands,
            #: within the risk confirmed; NONE ONCE A PART FILLED (Codex adversarial review of 6e8b1a89: the limit
            #: replaced at its full new size beside the part held would risk more) — its rest cancelled instead. The facts
            #: read first, the pause from the same reads
            with self._tagged("checks"):
                f = self._facts(account, p["coin"])
            if self.paused(account):
                return PAUSED, (None, PAUSED, None)
            if f["position"]:
                new, say = S.ready(seq, f)
                return "Filled meanwhile", (new, say, f)
            if seq["mods"][seq["i"]]["role"] != "target" and not S.bounded(seq, f):
                new, say = S.stopped(seq)
                return say or "Stopped", (new, say, f)
        if seq["kind"] == "entry" and p["step"] in (S.LEVERAGE, S.PROTECT):
            #: AN ENTRY'S LEVERAGE AND PROTECTIONS (the architecture review of 2026-11-20, G-h): they engage nothing while no
            #: position is held — its position alone read before each is given and relayed (one per market, §6.2): held
            #: meanwhile, what it placed removed, said
            from openinterests.execution.testnet import ONE_PER_MARKET
            with self._tagged("checks"):
                if not self._position(account, p["coin"])[0]:
                    return "", None
                f = self._facts(account, p["coin"])
            why = f"{ONE_PER_MARKET} · a position is open on {p['coin']}"
            new, say = S.undo(seq, f, why)
            return why, (new, say or why, f)
        if p["step"] == S.CLOSE or S.moving_stop(seq) or S.on_position(seq):
            #: EVERY GESTURE ON A POSITION ACTS ON WHAT ITS PRESS CONFIRMED ONLY (Vincent's objection to #1445, O2: a
            #: position closed and opened again elsewhere, a stop moved or cancelled elsewhere, between two reads; Codex
            #: adversarial review of 8e90c1ee: « Reduce », « Set stop », « Move target » too) — read now, at the signer's
            #: fetch and again at the relay, only what that decision uses; changed, the gesture ends, said
            with self._tagged("checks"):
                why = self._confirmed(account, p, seq)
            if why or p["step"] == S.CLOSE or S.moving_stop(seq):
                return (why, (None, why, None)) if why in S.CONFIRM_AGAIN else (why, None)
        if not S.fixed(seq):
            #: EVERY STEP READ AGAIN BEFORE IT IS GIVEN (the next one prepared on the previous relay's read-back): what is
            #: held now calls for this very action, else nothing is given — the page asks again, the step that is due
            #: prepared on that read (`test_orders_limit`: flat between the rest's cancel and the position's Target, no
            #: Target sent)
            with self._tagged("checks"):
                #: AN EXIT PREPARED IS NEVER HELD BACK BY ITS CHECKS (Codex adversarial review of d2d8275c: waits at its
                #: fetch and its relay passed its 25 s): counted, never waited for — an entry's change refused as ever
                f = self._facts(account, p["coin"], urgent=False)
            if not S.still(seq, p["action"], f):
                return "Changed.", None
        return "", None

    @staticmethod
    def _was_id(was: dict):
        """THE ID AN ORDER MOVED IS CHECKED BY BEFORE IT IS SENT: the oid its page named — its cloid may name one that
        replaced it since —, else its cloid's."""
        return int(was["oid"]) if was.get("named") or not was.get("cloid") else was["cloid"]

    def _check_round(self, account: str, p, seq) -> list:
        """THE READS `_refusal` MAKES FOR AN EXIT'S STEP, EXACTLY (Testnet journey of 2026-11-24: one after another, 0.26 s
        each — Move Target's checks three rounds): a close's position alone (one read, nothing to group); a stop moved,
        its position and its stop by its id (`_confirmed`); any other exit's step, its position and its book (`_facts`)
        and, for the steps decided on the orders listed — a cancel's rest or removal, a modification —, those orders
        (`sequences.still`). An entry's steps and « Modify order »'s change: none (their own checks, `_entry_refusal`).
        THE READS OF THE PATH THAT PASSES: a check refused on its first read — the position changed elsewhere since the
        press (Codex adversarial review of 8ef71478) — has spent the rest of its round all the same, at most its book (2)
        and its orders (20) or its stop by id (2), counted as an exit's, never waited for: a rare path, one round."""
        coin = p["coin"]
        on = _on(dex_of(coin))
        if seq["kind"] == "entry" or seq.get("order") or seq.get("then") or p["step"] == S.CLOSE:
            return []
        position = {"type": "clearinghouseState", "user": account, **on}
        if S.moving_stop(seq):
            return [position, {"type": "orderStatus", "user": account, "oid": self._was_id(seq["stop_was"])}]
        if S.fixed(seq):
            return []
        listed = [{"type": "frontendOpenOrders", "user": account, **on}] if p["step"] in (S.REST, S.UNPROTECT, S.MODIFY,
                                                                                         S.REMOVE) \
            else []
        return [position, {"type": "l2Book", "coin": coin}] + listed

    def _position(self, account: str, coin: str) -> "tuple[D, D]":
        """The account's signed position on `coin` and its entry price, read now on its dex (`clearinghouseState`, 2)."""
        got = self._info({"type": "clearinghouseState", "user": account, **_on(dex_of(coin))})
        pos = next((r["position"] for r in got.get("assetPositions") or () if r["position"]["coin"] == coin), None) or {}
        return D(str(pos.get("szi") or 0)), D(str(pos.get("entryPx") or 0))

    def _attribute(self, account: str, seq: dict, got, f: dict) -> None:
        """AN ENTRY'S POSITION, ITS ANSWER UNREAD, IS ITS OWN ONLY BY ITS ORDER (Codex adversarial review of bd5fdd70;
        Vincent, 2026-11-21: « n'adopte pas silencieusement l'ancien plan pour cette nouvelle position »): a position held
        and its order not listed — refused at its relay, its signature perhaps posted by the page; or its answer lost —,
        `f["ours"]` its order read by its cloid (`orderStatus`, 2): filled, open or triggered, or a part of it filled.
        Never received, or ended without a fill: not its own — what it placed removed, its stop kept over the position
        it protects (`sequences.covers`), no record written. A read that fails raises: unread is never decided."""
        c = seq["cloids"].get("entry")
        if seq["kind"] != "entry" or seq["step"] != S.ENTRY or not f["position"] or not c:
            return
        #: A LIMIT STILL LISTED IS ITS OWN ORDER RESTING — an `Ioc` never rests: its book never read for it. ITS REST
        #: PROVES ITS ORDER, NEVER THE POSITION HELD (Codex adversarial review of 1f963f8e): a part filled, closed and
        #: opened again elsewhere since — its continuity read all the same
        if seq.get("gtc") and any(o.get("cloid") == c for o in f["listed"].values()):
            f["continuous"] = self._continuous(account, seq, f)
            return
        if got is not None:
            #: ITS ANSWER READ, « filled »: the position must still be the one it opened (`_continuous`)
            if got and got[0]["outcome"] == "accepted":
                f["continuous"] = self._continuous(account, seq, f)
            return
        (x,) = self._read([{"type": "orderStatus", "user": account, "oid": c}])()
        if isinstance(x, dict) and x.get("status") == "unknownOid":
            f["ours"] = False
            return
        if not isinstance(x, dict) or x.get("status") != "order" or not isinstance(x.get("order"), dict):
            raise TypeError("orderStatus malformed")
        o = x["order"].get("order") if isinstance(x["order"].get("order"), dict) else {}
        try:
            part = D(str(o["sz"])) < D(str(o["origSz"]))
        except (KeyError, ArithmeticError, TypeError, ValueError):
            part = False
        f["ours"] = x["order"].get("status") in ("filled", "open", "triggered") or part
        if f["ours"]:
            f["continuous"] = self._continuous(account, seq, f)

    def _continuous(self, account: str, seq: dict, f: "dict | None" = None) -> bool:
        """THE POSITION HELD NOW IS THE ONE THE ENTRY OPENED (Vincent, 2026-11-21, objection to #1466: « une position
        rouverte dans le même sens peut encore hériter de l'ancien plan — l'exécution passée de l'entrée ne prouve pas la
        continuité de la position actuelle »): the account's fills on its market since the sequence began
        (`userFillsByTime`, 20), each with the position it started from — after the entry's first fill, none that brings
        the position to zero or across it. Its own fill not read, or more fills than one page holds: not proved — not
        its own (the safe side: its stop kept over the position it protects, no record). A read that fails or answers
        malformed raises: unread is never decided. THE FILLS MUST EXPLAIN THE POSITION READ (Codex adversarial review of
        1f963f8e: a history behind the position, its close and its new opening not listed yet): their last position the
        size held now, and the entry price their adds make Hyperliquid's own (within 0.01 %) — else not proved. Not told
        apart: one opened again at the same size and the same price while the history lags."""
        from openinterests.account.history import FILLS_CAP
        body = {"type": "userFillsByTime", "user": account, "startTime": max(int(seq.get("at") or 0) - 60_000, 0)}
        (rows,) = self._read([body])()
        if not isinstance(rows, list):
            raise TypeError("userFillsByTime malformed")
        if len(rows) >= FILLS_CAP:
            return False
        c, coin = seq["cloids"]["entry"], seq["coin"]
        try:
            xs = _chained(sorted((r for r in rows if isinstance(r, dict) and r.get("coin") == coin),
                                 key=lambda r: int(r["time"])))
            first = next((i for i, r in enumerate(xs) if r.get("cloid") == c), None)
            if first is None:
                return False
            #: A CLOSE ELSEWHERE AT THE ENTRY'S VERY INSTANT OR AFTER, WHATEVER ORDER ITS INSTANT'S FILLS ARE GIVEN IN
            #: (Codex adversarial review of cefca700: one instant's chain can be ambiguous): never continuous
            at = int(xs[first]["time"])
            for r in xs:
                if r.get("cloid") != c and int(r["time"]) >= at:
                    start = D(str(r["startPosition"]))
                    end = start + D(str(r["sz"])) * (1 if r["side"] == "B" else -1)
                    if not end or (start > 0) != (end > 0):
                        return False
            end, cost, held = None, D(0), D(0)
            for r in xs[first:]:
                start = D(str(r["startPosition"]))
                end = start + D(str(r["sz"])) * (1 if r["side"] == "B" else -1)
                if r.get("cloid") != c and (not end or (start > 0) != (end > 0)):
                    return False
                if abs(end) > abs(start):                       # an add: the entry price its weighted average
                    cost += D(str(r["px"])) * (abs(end) - abs(start))
                    held += abs(end) - abs(start)
                elif held:
                    #: A REDUCE KEEPS THE AVERAGE ENTRY (Codex adversarial review of c2299037): what remains, at it
                    cost, held = cost / held * abs(end), abs(end)
            if f is not None:
                if end is None or end != f["position"]:
                    return False
                entry = f.get("entry")
                if held and entry is not None and abs(cost / held - D(str(entry))) > D(str(entry)) * D("0.0001"):
                    return False
        except (KeyError, ArithmeticError, TypeError, ValueError) as exc:
            raise TypeError(f"userFillsByTime malformed: {exc}") from exc
        return True

    def _stops(self, account: str, coin: str, ids) -> dict:
        """THE ORDERS NAMED BY `ids` (an oid, or a cloid) AS HYPERLIQUID STATES THEM NOW (`orderStatus`, 2 each), those
        still open, as `facts` lists them (`_listed`)."""
        got = self._read([{"type": "orderStatus", "user": account, "oid": i} for i in ids])()
        open_ = [x["order"]["order"] for x in got if isinstance(x, dict) and x.get("status") == "order"
                 and (x.get("order") or {}).get("status") == "open"]
        #: A CLOID ANSWERED BY THE ORDER IT REPLACED (Testnet, 2026-11-23 09:01: « Move stop » applied, said « Stop not
        #: updated »): a modify cancels the order and rests its replacement under the same cloid, both at one
        #: `statusTimestamp`, and `orderStatus` by that cloid may answer the cancelled one — those cloids not answered
        #: open looked for among the open orders (`frontendOpenOrders`, 20), never said gone on that answer alone
        unsure = {i for i, x in zip(ids, got) if isinstance(i, str) and not (
            isinstance(x, dict) and (x.get("order") or {}).get("status") == "open")}
        if unsure:
            listed = self._read([{"type": "frontendOpenOrders", "user": account, **_on(dex_of(coin))}])()[0]
            if not isinstance(listed, list):
                raise TypeError("frontendOpenOrders malformed")
            open_ += [o for o in listed if isinstance(o, dict) and o.get("cloid") in unsure]
        return self._listed(open_, coin)

    def _replaced_by(self, account: str, coin: str, seq: dict, oid: "int | None", f: dict) -> None:
        """A STOP OR A TARGET WITHOUT A CLOID, MOVED, ACCEPTED: what `sequences.after` decides on (`f["listed"]`), read in
        this request, never waited for. The order that replaces it BY THE ID ITS ANSWER GIVES (`oid`; `orderStatus`, 2);
        no id, or not open under it yet: the orders listed, and, still as they were (`sequences.unlisted`), ONE MORE LOOK
        (`frontendOpenOrders`, 20) as `_stops` takes; as they were still, the answer itself: Hyperliquid took the change
        and replaces the order at once — never « not updated » on an old listing, never a later one waited for."""
        by_id = self._stops(account, coin, [oid]) if oid is not None else None
        if by_id:
            f["listed"] = by_id
        elif S.unlisted(seq, f):
            body, memo = {"type": "frontendOpenOrders", "user": account, **_on(dex_of(coin))}, getattr(self._tl, "memo", None)
            if memo is not None:
                memo.pop(json.dumps(body, sort_keys=True), None)
            rows = self._read([body], urgent=True)()[0]
            f["listed"] = self._listed(rows, coin)
            if S.unlisted(seq, f):
                m, was = seq["mods"][seq["i"]], seq["stop_was"]["oid"]
                o = f["listed"][was]
                f["listed"] = {**f["listed"], was: dict(o, px=m["px"], sz=m["sz"] or o["sz"])}
                if memo is not None:
                    #: AND THE LISTING KEPT FOR THE VIEW ASKED NEXT (`_keep_read_back`): never the old line under « updated »
                    late = memo[json.dumps(body, sort_keys=True)] = Future()
                    late.set_result(([dict(x, oid=oid if oid is not None else was, triggerPx=str(m["px"]),
                                           sz=str(m["sz"] or x["sz"])) if x["oid"] == was else x for x in rows], 0.0))

    def _confirmed(self, account: str, p, seq) -> str:
        """"" when the step acts on what its press confirmed, read now; else why not. A CLOSE: the position its order
        was sized on, side and size (`clearinghouseState`) — flat, "Changed.": the next step decided on that read
        (« Closed », its leftovers removed); another, `POSITION_CHANGED`. A STOP MOVED: the position as confirmed, and
        its stop still resting at the trigger and size confirmed (`orderStatus` by its id) — else `STOP_CHANGED`. ITS
        ENTRY PRICE TOO (the architecture review of 2026-11-20, §6: the same read): it tells apart a position closed and
        opened again elsewhere at another price — it never proves the same position: the same side, size and entry price
        are indistinguishable, and such a one is acted on (a close stays reduce-only)."""
        held, entry = self._position(account, p["coin"])
        if p["step"] == S.CLOSE:
            w = p["action"]["orders"][0]
            sized = -D(w["s"]) if w["b"] else D(w["s"])
            if not held:
                return "Changed."
            return "" if held == sized and entry == D(p.get("entry") or entry) else S.POSITION_CHANGED
        if not S.moving_stop(seq):
            #: « REDUCE », « SET STOP », « MOVE TARGET »: the position as confirmed, side, size and entry price; then the
            #: action itself judged on what is held (`S.still`)
            c = seq["confirmed"]
            return "" if held == D(c[0]) and entry == D(c[1]) else S.POSITION_CHANGED
        was = seq["stop_was"]
        if held != D(seq["held"]) or entry != D(seq.get("held_entry") or entry):
            return S.POSITION_CHANGED
        role = seq["mods"][0]["role"]
        now = self._stops(account, p["coin"], [self._was_id(was)])
        same = [o for o in now.values() if o["sl" if role == "stop" else "tp"] and not o.get("limit")
                and o["pos"] == was.get("pos", True)
                and D(o["px"]) == D(was["px"]) and D(o["sz"]) == D(was["sz"])]
        return "" if same else S.CHANGED[role]

    def _entry_refusal(self, p, seq) -> tuple:
        """An entry's checks replayed now (`_refusal`): the desk's, its protections, its leverage, one per market, the
        pause."""
        from openinterests.execution.testnet import ONE_PER_MARKET
        account = p["account"]
        with self._phase("desk.entry_still"):
            #: « MODIFY ORDER »'S PLACEMENT: NO TICKET OF THE DESK'S — ITS FIGURES ITS PRESS'S (`_manage`), judged again
            #: on the book read below (its limit never past the price)
            why = "" if seq.get("replaces") else self.desk.entry_still(p["coin"], seq["quote"]) \
                if self.desk is not None else "Not available"
        #: ITS FACTS AND THE PAUSE READ TOGETHER, AFTER THE DESK'S CHECKS (Codex adversarial review of 757451ef: another
        #: market's stop gone while the desk replayed its checks) — the position and orders read once for both
        self._forget()
        with self._tagged("checks"):
            pause = None if why else self._read(self.pause_reads(account))
            f = self._facts(account, p["coin"], full=True)
            if pause:
                pause()
        listed = {o["cloid"]: o for o in f["listed"].values()}
        if not why and seq.get("replaces") and (f["mark"] is None or (
                D(seq["limit"]) >= f["mark"] if seq["long"] else D(seq["limit"]) <= f["mark"])):
            why = "The entry is past the price"
        #: ITS STOP AND TARGET STILL RESTING AS THE POSITION'S, ITS LEVERAGE STILL THE ONE SET (Codex adversarial review
        #: of 4a3b40a6: a protection gone since its read-back never lets an unprotected entry leave) — a limit's, its
        #: stop alone (lot L3); THE ACCOUNT'S ENTRIES NOT PAUSED SINCE (§6.6), read now on every market
        if not why and (not all((listed.get(seq["cloids"][k]) or {}).get("pos") for k in S.guard(seq))
                        or f["leverage"] != (int(seq["leverage"]), False)):
            why = S.NOT_PLACED
        elif not why and not all(S.as_planned(listed.get(seq["cloids"][k]), seq, k) for k in S.guard(seq)):
            #: EACH PROTECTION THE PLANNED ONE, NOT ONLY ITS CLOID (Codex adversarial review of c726a7ce: the stop moved
            #: under its cloid by another client between the protections' step and the entry's — bought at 10.2, the
            #: risk confirmed 0.3, the stop at 9.5: 0.7): its trigger the one confirmed, on the side that closes the
            #: position, the position's own, its size the position's (0) — else nothing placed, what was placed removed
            why = S.STOP_CHANGED
        elif not why and (f["position"] or set(listed) - set(seq["placed"])):
            why = f"{ONE_PER_MARKET} · an order is live on {p['coin']}"
        elif not why:
            why = self.paused(account)
        if why:
            new, say = S.undo(seq, f, why)
            return why, (new, say or why, f)
        return "", None

    def _relay_step(self, p, sig, account, own, key, mine) -> tuple:
        """A STEP RELAYED: in flight since its signer fetched it (`_serve_step`: its checks passed then, the sequence
        marked sent before it was given) and still its sequence's current one; ITS CHECKS READ AGAIN (Codex adversarial
        review of bf7fd6fa) — refused, nothing posted by us: its signature is the page's, so the step stays in flight
        until its expiry, then is decided on what Hyperliquid holds (`_step`), its reason kept; else posted, each order's
        outcome read."""
        seq = own.sequence()
        self._step_named(p["step"], seq and _kind(seq))
        self._tl.read_back_at = None                    # this request's read-back only (`_then`)
        if not seq or (seq["id"], seq["step"], seq.get("prep")) != (p["seq"], p["step"], p["ident"]) \
                or not seq.get("sent"):
            return 409, {"say": "Refused."}, []
        try:
            with self._low(seq):
                why, _become = self._refusal(p, seq)
        except (OSError, KeyError, TypeError) as exc:
            #: AN ENTRY'S CHECKS UNREAD — Hyperliquid's minute full, down —: not posted by us, its reason kept (the
            #: simulated load, 2026-11-20: read back after its expiry it was said « Not filled », never sent); its
            #: leverage's or protections' at the reserve, the wait said; any other step's stays unknown, as before
            if isinstance(exc, B.Busy) and self._entering(seq):
                why = str(exc)
            elif p["step"] != S.ENTRY:
                raise
            else:
                why = S.NOT_PLACED
        if not why and self._ms() >= p["end"]:
            #: ITS CHECKS ENDED PAST ITS OWN EXPIRY (the same run: queued behind other accounts' checks, entries posted
            #: seconds late, refused by Hyperliquid, then said « Not filled »): never posted — Hyperliquid would refuse it
            why = S.NOT_PLACED if p["step"] == S.ENTRY else "Expired."
        if not why:
            why = self._go_last(p, seq)[0]
        if not why and self._entering(seq):
            #: AN ENTRY'S SEND ADMITTED AT THE RESERVE TOO (Codex adversarial review of f38f1cc0): its leverage, its
            #: protections and its entry, whose relay reads nothing of their own, never sent past the line
            try:
                with self._low(seq):
                    self.budget.action(p["action"])
            except B.Busy as busy:
                why = str(busy)
        if why:
            _log.info("orders %s relay %s: not posted, %s", account[:10], seq["kind"], why)
            own.put(dict(seq, why=why), was=seq)
            return self._unsettled(key, account, own, mine, p)
        sent = seq
        a = p["action"]
        answer = None
        try:
            answer = self._sent(p, sig, account, seq)
            got = (read_order_answers(answer, len(a.get("orders") or a.get("modifies")))
                   if a["type"] in ("order", "batchModify") else
                   read_order_answers(answer, len(a["cancels"]), verb=CANCEL) if a["type"] == "cancel" else
                   [] if isinstance(answer, dict) and answer.get("status") in ("ok", "err") else None)
        except _Changed as changed:
            #: CHANGED ELSEWHERE WHILE A 429 WAS WAITED OUT: nothing more sent, its reason kept for its expiry (`_step`)
            own.put(dict(seq, why=changed.why), was=seq)
            got = None
        except B.RateLimited as busy:
            #: REFUSED BY HYPERLIQUID'S MINUTE (429): nothing done — an entry's said as the budget says it; an exit's tried
            #: again until its life's last second, then decided past its expiry as any send unanswered
            if self._entering(seq):
                own.put(dict(seq, why=str(busy)), was=seq)
            got = None
        except OSError:
            got = None
        if got is None or any(o["outcome"] not in ("accepted", "rejected") for o in got):
            if not self._landed(account, p["step"], a, entering=self._entering(seq)):
                return self._unsettled(key, account, own, mine, p)
            got = None                                  # landed: decided on what Hyperliquid holds, as past its expiry
        with self._tagged("readback"), self._low(sent, back=True):
            #: ITS READS SENT IN ONE ROUND (Testnet, 2026-11-22: the facts, then the orders by their cloids, 0.57 s): the
            #: orders it decides on and, an entry's accepted, its fills since it began — with the facts
            #: ITS READS' AGE, FROM THEIR SENDING (Codex adversarial review of 4f4cf734: stamped once the next step was
            #: prepared, a book answered late made them look fresh): what a removal's fetch is checked on (`_then`)
            self._tl.read_back_at = self._ms()
            self._soon(self._read_back_bodies(account, p, sent, got, whole=_filled_whole(answer, a)), urgent=True)
            f = self._facts(account, p["coin"], urgent=True)
            cloid = (sent.get("stop_was") or {}).get("cloid") if S.moving_stop(sent) else None
            if cloid:
                #: A STOP MOVED READ BACK BY ITS CLOID (`orderStatus`, 2; Hyperliquid may give the modified order another
                #: oid, never another cloid) — what `after` decides on: that stop, at its new trigger
                f["listed"] = self._stops(account, p["coin"], [cloid])
            elif S.moving_stop(sent) and got and got[0]["outcome"] == "accepted":
                self._replaced_by(account, p["coin"], sent, got[0].get("oid"), f)
            elif sent["kind"] == "entry" and p["step"] == S.PROTECT:
                #: AN ENTRY'S PROTECTIONS READ BACK BY THEIR CLOIDS (`orderStatus`, 2 each, its answer the order whole —
                #: `isPositionTpsl` among it, Hyperliquid's « info endpoint »; the architecture review, G-d): what `after`
                #: decides on — each resting, as the position's
                f["listed"] = self._stops(account, p["coin"], [sent["cloids"][k] for k in S.guard(sent)])
            self._attribute(account, sent, got, f)
            new, say = S.after(sent, got, f)                # its lazy reads (the leverage) the read-back's too
            if got is None and sent["kind"] == "entry" and p["step"] == S.ENTRY:
                #: ITS ANSWER LOST, LANDED (`_landed`): decided off its happy path — the one rule (`_recovered`)
                new, say = self._recovered(sent, f, None, new, say)
        self._keep_read_back(account, p["coin"])
        return self._then(key, account, mine, self._put(own, new, sent, say, f), f, own)

    def _unsettled(self, key, account, own, mine, p) -> tuple:
        """A RELAYED STEP WHOSE OUTCOME IS UNKNOWN — unanswered, or not posted by us while the page holds its signature
        —: an exit's, the noop on its nonce prepared at once (`_settle_offer`); else its expiry waited for."""
        seq = own.sequence()
        ours = seq and (seq["id"], seq["step"], seq.get("prep")) == (p["seq"], p["step"], p["ident"])
        offer = self._settle_offer(key, account, own, seq, mine) if ours else None
        return (200, {"next": True, **offer[1]}, []) if offer else (
            200, {"next": True, "wait": max(p["end"] + GRACE_MS - self._ms(), 0)}, [])

    @staticmethod
    def _read_back_bodies(account: str, p, sent: dict, got, whole: bool = False) -> list:
        """What a relay's read-back reads beside its facts (`_stops`, `_continuous`), known before them."""
        cloid = (sent.get("stop_was") or {}).get("cloid") if S.moving_stop(sent) else None
        ids = [cloid] if cloid else [sent["cloids"][k] for k in S.guard(sent)] if (
            sent["kind"] == "entry" and p["step"] == S.PROTECT) else [got[0]["oid"]] if (
            S.moving_stop(sent) and got and got[0].get("oid") is not None) else []
        bodies = [{"type": "orderStatus", "user": account, "oid": i} for i in ids]
        if sent["kind"] == "entry" and p["step"] == S.LEVERAGE:
            bodies.append({"type": "activeAssetData", "user": account, "coin": sent["coin"]})   # what `after` reads
        if sent["kind"] == "entry" and p["step"] == S.ENTRY and got and got[0].get("outcome") == "accepted":
            bodies.append({"type": "userFillsByTime", "user": account,
                           "startTime": max(int(sent.get("at") or 0) - 60_000, 0)})
        #: THE ORDERS LISTED, WITH THE FACTS, FOR THE STEPS `sequences.after` DECIDES ON THEM (Testnet journey of
        #: 2026-11-24: read 0.27 s after the facts): a cancel's rest and a removal — a close's remains once its answer
        #: says it filled whole (`whole`; flat, `leftover` decides on them — Codex adversarial review of b976be22: one
        #: filled in part or not at all retries on its position alone) —, a modification but a stop's (read by its id,
        #: `_stops`), « Set stop »'s and a cancel's Target placed (`ours`)
        kind, step = sent["kind"], p["step"]
        if step in (S.UNPROTECT, S.REMOVE) or kind != "entry" and (
                step == S.CLOSE and whole or step == S.REST and kind != "close" or step == S.PROTECT
                or step == S.MODIFY and not S.moving_stop(sent)):
            bodies.append({"type": "frontendOpenOrders", "user": account, **_on(dex_of(sent["coin"]))})
        return bodies

    def _sent(self, p, sig, account, seq):
        """THE STEP'S ACTION SENT; AN EXIT'S REFUSED BY HYPERLIQUID'S MINUTE (429, nothing done) sent again, a second
        apart, while its life leaves room — the same signed bytes, its nonce never spent — ITS CHECKS READ AGAIN BEFORE
        EACH SEND (Codex adversarial review of b4b69db3: a position opened again elsewhere during the wait): changed,
        `_Changed`, nothing more sent; unread, the 429 stands — decided past its expiry."""
        while True:
            try:
                return self._exchange({"action": p["action"], "nonce": p["nonce"], "signature": sig,
                                       "vaultAddress": None, "expiresAfter": p["end"]}, account,
                                      admitted=self._entering(seq),
                                      wait_s=ANSWER_S if self._entering(seq) else EXIT_ANSWER_S)
            except B.RateLimited as busy:
                if self._entering(seq) or self._ms() + 2_000 >= p["end"]:
                    raise
                self.sleep(1.0)
                try:
                    why, _become = self._refusal(p, seq)
                except (OSError, KeyError, TypeError):
                    raise busy from None
                if why:
                    raise _Changed(why) from None

    def _landed(self, account: str, step: str, a: dict, *, entering: bool = False) -> bool:
        """AN ACTION WHOSE ANSWER WAS LOST, KNOWN TO HYPERLIQUID AS DONE — it landed, its nonce spent, nothing of it can
        land later —, decided now on what Hyperliquid holds, as past its expiry (the simulated load, L3: a lost answer
        cost the action's whole 25 s; P2, 2026-11-22: an exit decided within seconds):
        - the orders of a close, a reduce, an entry, or a protection set on a position held (« Set stop »; an entry's own
          protections keep waiting for their expiry, as before), every one known by its cloid (`orderStatus`, 2 each);
        - a cancel, its order known and NO LONGER OPEN — cancelled, filled or triggered, a cancel landing later changes
          nothing.
        Any unknown (« unknownOid »: not landed yet, or never), an order still open, unread, another action — A STOP OR
        A TARGET MOVED among them: False, its expiry waited for. A modification keeps the order's cloid, so an order found
        at the asked trigger and size does not prove THIS signed change ran (Codex adversarial reviews of fbd81596 and
        60af4ed2: another client may have set the same; this one, still valid, could run later over a newer change)."""
        kind = a.get("type")
        try:
            if kind == "order":
                cloids = [w.get("c") for w in a.get("orders") or ()]
                steps = (S.CLOSE, S.REDUCE, S.ENTRY) + (() if entering else (S.PROTECT,))
                if step not in steps or not cloids or not all(cloids):
                    return False
                got = self._read([{"type": "orderStatus", "user": account, "oid": c} for c in cloids], urgent=True)()
                return all(isinstance(x, dict) and x.get("status") == "order" for x in got)
            if kind == "cancel":
                oids = [c.get("o") for c in a.get("cancels") or ()]
                if not oids or not all(isinstance(o, int) and not isinstance(o, bool) for o in oids):
                    return False
                got = self._read([{"type": "orderStatus", "user": account, "oid": o} for o in oids], urgent=True)()
                return all(isinstance(x, dict) and x.get("status") == "order"
                           and (x.get("order") or {}).get("status") not in (None, "open") for x in got)
        except (OSError, KeyError, TypeError):
            return False
        return False

    def _keep_read_back(self, account: str, coin: str) -> None:
        """The account's position and orders as this relay read them back — on the market's dex —, for the view asked
        after it (`reading`)."""
        memo, on = getattr(self._tl, "memo", None) or {}, _on(dex_of(coin))
        bodies = ({"type": "clearinghouseState", "user": account, **on},
                  {"type": "frontendOpenOrders", "user": account, **on})
        got = {k: memo[k] for k in (json.dumps(b, sort_keys=True) for b in bodies) if k in memo}
        if got:                                         # its orders read back only when a decision asked them
            self._kept[account] = (self._ms(), got)

    def _prepared(self, ident, headers, store) -> tuple:
        """THE ACTION, TO THE SIGNER ONLY (its `Origin`), while the session that asked for it is live — ONCE (security
        review 2026-11-18, I1): an action given to sign is in flight, whatever the page does with its signature. A
        sequence's step only once its checks passed now, its sequence marked sent (`_serve_step`)."""
        if headers.get_all("Origin") != [self.signer]:
            return 403, {"say": "Refused."}, []
        cors = [("Access-Control-Allow-Origin", self.signer), ("Vary", "Origin")]
        with self._lock:
            p = self._preps.get(ident) if isinstance(ident, str) else None
            fresh = p is not None and not p.get("served")
            if fresh:
                p["served"] = True                       # claimed under the lock: two fetches never both given it
        live = fresh and p["end"] > self._ms() and (store.record(p["key"]) or {}).get("address") == p["account"]
        if not live:
            return 404, {"say": "Not prepared."}, cors
        #: ITS AGENT STILL THE ONE RECORDED (Codex adversarial review of 4024ae92): another browser enabled trading since,
        #: its new agent replacing this one under the same name — the action is never given to the replaced key to sign
        mine = self._state(p["account"]).agent()
        if not mine or mine["address"] != p["agent"]:
            return 409, {"say": "Enable trading."}, cors
        if "seq" in p:
            from openinterests.account import files as account_files
            #: THE DESK'S CHECKS ARE THE ACCOUNT'S: its quotes and plans kept under it (`Desk._per_account`) — this route
            #: comes from the signer's origin, without the session's cookie
            with self.timed() as clock, self.reading(), account_files.serving(p["account"]):
                try:
                    why = self._serve_step(p)
                except (OSError, KeyError, TypeError, ValueError) as exc:
                    #: HYPERLIQUID UNREAD (Codex code review of 0da60ac1): not given, said as any refusal — the page
                    #: asks its step again; unread is never a check passed
                    why = f"Unavailable ({type(exc).__name__})"
            #: ONE LINE A STEP GIVEN OR NOT, ITS PHASES TIMED (`Clock`), WHY NOT ON ITS OWN: never a key, a signature,
            #: an action
            _log.info("orders timing %s prepared %s step=%s %s %s %s", p["account"][:10], clock.kind or "-",
                      clock.step, 404 if why else 200, "refused" if why else "given", clock.line())
            if why:
                _log.info("orders %s prepared %s: not given, %s", p["account"][:10], clock.kind or "", why)
                return 404, {"say": "Not prepared."}, cors
        else:
            #: THE FIRST SIGNED ACTION, THE LEVERAGE AS HELD RE-SENT (Codex adversarial review of bf7fd6fa): given only
            #: while Hyperliquid still holds it — never one that would put back a leverage changed since — and never
            #: beside a sequence under way
            try:
                with self.reading():
                    held = self._leverage(p["account"], p["coin"])[1:]
            except (OSError, KeyError, TypeError, ValueError, StopIteration):
                held = None
            #: GIVEN, IT HOLDS THE ACCOUNT (Codex adversarial re-pass on 9b65e7be): no gesture begins until its nonce is
            #: spent by our relay or its expiry is past — its signature never lands on a position opened meanwhile
            if held != (p["action"]["leverage"], p["action"]["isCross"]) \
                    or not self._state(p["account"]).hold_lone(ident, p["end"] + GRACE_MS, now_ms=self._ms()):
                return 404, {"say": "Not prepared."}, cors
        return 200, {"account": p["account"], "agent": p["agent"], "action": p["action"], "nonce": p["nonce"],
                     "expiresAfter": p["end"], "isMainnet": self.net == "mainnet"}, cors

    def _relay(self, p, key, account, body, own) -> tuple:
        """ONE USE, THIS SESSION'S COOKIE, THE ACCOUNT'S AGENT'S SIGNATURE — then Hyperliquid, then the outcome read."""
        if p is None or p["key"] != key or p["account"] != account or p["end"] <= self._ms() or not p.get("served"):
            return 409, {"say": "Refused."}, []
        mine = own.agent()
        sig = _agent_signature(body.get("signature"))
        if not mine or mine["address"] != p["agent"]:
            return 401, {"say": "Enable trading."}, []
        with self._phase("recover"):
            signer = self._recover_l1(p, sig)
        if signer != p["agent"]:
            return 401, {"say": "Enable trading."}, []
        if p.get("noop"):
            return self._settle(p, sig, account, own, key, mine)
        if "seq" in p:
            return self._relay_step(p, sig, account, own, key, mine)
        #: THE LEVERAGE STILL THE ONE PREPARED (Codex adversarial review of 567ebbce): one changed meanwhile — another tab,
        #: Hyperliquid's app — is never reverted by us; the race left is the instant between this read and Hyperliquid's
        held = (p["action"]["leverage"], p["action"]["isCross"])
        if self._leverage(account, p["coin"])[1:] != held:
            return 409, {"say": "Changed."}, []
        with B.low():
            self.budget.action(p["action"])              # an entry's, at the reserve: `Busy`, nothing sent
        sent = self._exchange({"action": p["action"], "nonce": p["nonce"], "signature": sig, "vaultAddress": None,
                                 "expiresAfter": p["end"]}, account, admitted=True)
        if not isinstance(sent, dict) or sent.get("status") != "ok":
            return 409, {"say": "Refused by Hyperliquid."}, []
        own.release_lone(body.get("id"))                 # accepted: its nonce spent, its signature dead — its hold alone
        if self._leverage(account, p["coin"], urgent=True)[1:] != held:
            return 502, {"say": "Unavailable.", "unknown": True}, []
        return 200, {"ok": True}, []
