"""THE MOMENTUM TESTNET TRADER — from a confirmed approval to the exit.

Vincent, 2026-10-02: the MVP executes on Hyperliquid Testnet, through the
EXISTING execution layer — no second executor:

- the order a confirmation authorizes is sent by `ApprovedOrderRunner`
  (consume the approval once, then one signed limit IOC at the fiche's
  maximum price, journal first);
- the protection, the Target sale, the stop's replacement and the
  reconciliation are `Executor`'s verbs on the same journal;
- the campaign opens only by Vincent's GO on this code (`campaign.py`).

A CLICK IS NEVER A FILL. Only the Testnet fills set the entry, the size,
the risk taken and the result; a Target touched is a sale only once its
order is filled; a stop is an exit only once Testnet says so.

ONE CYCLE, every two seconds:
1. SEND what was just confirmed: a Momentum Testnet approval, consumable,
   seen while this process runs (an approval confirmed while it was stopped
   or paused sends nothing). Before sending: the campaign is open, and the
   contract holds no position, no live order and no uncertain order outcome
   on the Testnet account and in the journal, and the Testnet price is
   above the stop and under the Target — otherwise nothing is sent, and the
   reason is said.
2. MANAGE each open trade (every ten seconds, or at once after a send):
   reconcile with Testnet; protect any filled quantity — a partial fill
   included — with a stop sized to the position; place the sale of the
   whole position at the Target (Vincent, 2026-10-07: « tout vendre à la
   Target », no trailing stop any more); at the exit, cancel what is left,
   and say the result from the fills once every order is confirmed.

CLOSE POSITION (Vincent, 2026-10-05, frozen UX D3): a request the web writes
after two presses (`close-requests.jsonl`, beside the decisions) is read once
per request by this trader, at its next cycle. It sells what Testnet holds —
reduce-only, sized by a fresh reading, never by the journal — and repeats
while some is left, at most `MAX_CLOSE_ATTEMPTS` times per request; the rest
stays under its stop, resized to it. The stop and the Target sale are
cancelled only once the position reads flat (the exit, as for any other).
An unknown order outcome does not stop it: the fresh reading sizes it, and
the protection is kept. The exit is « closed by you ».

TWO NETWORKS, ONE CONTRACT (Vincent, 2026-10-02): the LEVELS are Mainnet's
— the plan's stop, Target and maximum price; the ORDERS, their crossings
and their fills are Testnet's — the stop and the Target sale rest on
Testnet and execute on its prices. The same contract name on both; nothing is sent when Testnet
does not list it or when the two prices differ by more than 1 %; an open
trade whose prices drift apart by more than 2 % raises an alert, its
levels unchanged.

THE MESSAGES are the real cycle. Each is noted before it is sent and its
delivery recorded: sent, failed (retried), or unknown (a stop between the
note and the send). A CRITICAL ALERT whose delivery is unknown is sent
again after a restart, marked as a possible repeat — a duplicate is
identifiable, a lost alert is not; another message is never repeated, its
unknown delivery stays recorded.
"""
from __future__ import annotations

import json
import logging
import os
import html
import re
import time
from decimal import Decimal
from pathlib import Path

from openinterests.research.machine.execution import (_EPS, ACCEPTED, RECONCILED, UNDETERMINED,
                                                      UNKNOWN, ExecutionRefusal, Journal,
                                                      client_id, is_a_stop, read_oid)
from openinterests.research.machine.l4 import registry
from openinterests.research.machine.l4.approved_order import ApprovedOrderRunner
from openinterests.research.machine.l4.consumable import juger
from openinterests.research.machine.l4.lifecycle import PROPOSEE, VIVANTE, fin_locale
from openinterests.research.paper.model import signal_number, utc

from openinterests.research import activations
from openinterests.research import exit_rules as xr
from openinterests.research import recommendations as recs
from openinterests.research import recommendations_telegram as rt

from . import campaign
from . import intention as l4
from . import margin as mg
from . import moves as mv
from . import record as rec
from . import telegram as tg
from . import testnet as tn


def _said() -> str:
    """« Testnet » or « Mainnet »: the circuit's network, as the pages and the messages say it (Mainnet readiness
    plan, M1)."""
    from openinterests.research.momentum_breakout import network
    return network.label(network.current())


def _shown() -> "str | None":
    """« Testnet » on Testnet, None on Mainnet: Mainnet is never named (Vincent, 2026-10-19)."""
    from openinterests.research.momentum_breakout import network
    return network.shown()


def _where() -> str:
    """Where an order goes, in a sentence: « Testnet », or « Hyperliquid » on Mainnet."""
    from openinterests.research.momentum_breakout import network
    return network.where()


def _pre() -> str:
    """« Testnet » before a noun on Testnet, nothing on Mainnet."""
    from openinterests.research.momentum_breakout import network
    return network.prefix()

log = logging.getLogger(__name__)

D = Decimal
INTENTIONS, DECISIONS = "intentions.jsonl", "decisions.jsonl"
#: THE WEB'S CLOSE REQUESTS, written by the approval service beside its
#: decisions — which their readers ignore — and read here.
CLOSES = "close-requests.jsonl"
#: A CLOSE IS REPEATED while some of the position is left, this many times
#: per request at most; then it is said, and a new press asks again.
MAX_CLOSE_ATTEMPTS = 5
#: THE CLOSE OF A POSITION REOPENED AFTER THE EXIT (framing 61 §5.1, S3): never the trade's exit reason
REOPENED = "reopened after the exit"
TESTNET_DIR = "testnet"
JOURNAL, TRADES, STATE, GO = "journal.jsonl", "trades.jsonl", "state.json", "go.json"
POLL_S, MANAGE_S = 2, 10
#: A TRADE THE TRADER CANNOT MANAGE is said once it has failed this long
#: without a success (Vincent, 2026-10-04: a 502 of Testnet's at 12:05 UTC
#: raised an alert for nothing — the next cycle managed the trade again).
ERROR_ALERT_S = 180
#: The boundaries of a trade's own orders: entry at `number`, the others at
#: `number × 1000 + k` — so an order is attributed to its trade by its
#: journal line, never by a resemblance of coin, size or side.
PER_TRADE = 1000
#: A MARGIN THAT COULD NOT BE READ after the fill (swing trader experience mandate, lot 1a): neither « holds » nor a fault
NOT_READ = "not read"
TARGET_K, CLOSE_K = 500, 900
#: A REDUCE'S BOUNDARIES in the trade's range (swing trader experience mandate, lot 4)
REDUCE_K = 800
#: THE ENDS OF A RESTING ENTRY THAT LOT 5a ADDS (framing 61 §5.2, §5.5), each said once
IDEA_ENDED, TARGET_TOUCHED = "the idea ended", "the Target was reached while the entry filled"
#: The state file is fresh this long: older, the trader is not running.
FRESH_MS = 120_000
#: THE TWO NETWORKS' PRICES MUST MATCH: at the send, within 1 %; an open
#: trade beyond 2 % raises an alert (Vincent's objection, 2026-10-02).
SEND_DIVERGENCE, ALERT_DIVERGENCE = Decimal("0.01"), Decimal("0.02")
REPEAT = "(sent again after a restart — it may repeat an earlier message) "


def anomalies(root, net: "str | None" = None) -> dict:
    """THE ANOMALIES OF EACH MANUAL TRADE (manual trade mandate §0septies.6, 2026-11-03), `{intention_id: [(at_ms,
    text), …]}` oldest first, read from the trades log: what its critical alerts said, shown on Trade and Positions
    instead of Telegram. Unreadable: none."""
    out: dict = {}
    try:
        lines = paths(root, net)["trades"].read_text().splitlines()
    except OSError:
        return out
    for raw in lines:
        try:
            l = json.loads(raw)
        except ValueError:
            continue
        if l.get("event") == "anomaly" and l.get("intention_id"):
            out.setdefault(l["intention_id"], []).append((int(l.get("at_ms") or 0), str(l.get("text") or "")))
    return out


def paths(root, net: "str | None" = None) -> dict:
    """The circuit's files, apart per network (Mainnet readiness plan, M1): `testnet/` (`TESTNET_DIR`) or
    `mainnet/` — the GO, the journal, the trades log and the state of that network only."""
    from . import network
    base = Path(root) / (net or network.current())
    return {"dir": base, "journal": base / JOURNAL, "trades": base / TRADES,
            "state": base / STATE, "go": base / GO}


#: A WAIT NOT TRIGGERED YET: its authorisation is kept, nothing said
WAIT = object()


class ElsewhereUnread(ExecutionRefusal):
    """The other network's trades log exists and cannot be read: whether a trade is open there is UNKNOWN."""


def open_elsewhere(root, net: str) -> list:
    """THE TRADES STILL OPEN ON THE OTHER NETWORK (Mainnet readiness plan, M1): filled and never closed in that
    network's trades log. A position is managed on the network it was opened on — never on the other: while one is
    open there, this network opens no new entry (`open_campaign`). NO LOG is no trade; a log that EXISTS AND DOES
    NOT READ is `ElsewhereUnread` — UNKNOWN is never FLAT (independent review, 2026-10-19)."""
    from . import network
    path = paths(root, network.other(net))["trades"]
    if not path.exists() and not path.is_symlink():
        return []
    try:
        lines = [json.loads(l) for l in path.read_text().splitlines() if l.strip()]
    except (OSError, ValueError) as exc:
        raise ElsewhereUnread(f"the {network.other(net)} trades log could not be read ({type(exc).__name__}): "
                              "whether a trade is open there is unknown — no new entry here") from None
    closed = {l.get("intention_id") for l in lines if l.get("event") == "closed"}
    return sorted({l["intention_id"] for l in lines if l.get("event") == "entry" and l["intention_id"] not in closed})


def read_state(root, now_ms: int) -> "dict | None":
    """The trader's latest state, if fresh: who reads it (the notifier, the
    approval service) learns whether Testnet orders can be sent now and
    which contracts are busy. None when absent, unreadable or stale."""
    try:
        state = json.loads(paths(root)["state"].read_text())
    except (OSError, ValueError):
        return None
    if not isinstance(state, dict) or now_ms - int(state.get("at_ms", 0)) > FRESH_MS:
        return None
    return state


class Trader:
    def __init__(self, *, root, approval_dir, executor, send, clock=time.time,
                 runner_factory=None, gate=None, mainnet_post=None, pacer=None,
                 agent_address=None, edit=None, network=None):
        self.root, self.approval = Path(root), Path(approval_dir)
        self.p = paths(root, network)
        self.p["dir"].mkdir(parents=True, exist_ok=True)
        self.ex = executor
        self.tx = executor.transport
        self.account = self.tx.account_address
        self.store = rec.Store(root)
        #: `send(text)` returns the message's id; `edit(id, text)` rewrites it —
        #: the trade's one message after Confirm (`_cycle`).
        self.send, self.edit, self.clock = send, edit, clock
        #: {trade: when its management first failed, without a success since}
        self._failing = {}
        self.gate = gate
        #: THE AGENT THE KEY SIGNS AS (`Wiring.agent_address`), checked at start
        #: against the account on Testnet: a key put back after a reboot must
        #: be the campaign's agent.
        self._agent_address = agent_address
        #: MAINNET'S PUBLIC INFO, the recommendation's own source (no key),
        #: under the Momentum read budget when a pacer is given.
        from . import candles as cd
        self._mainnet_post = mainnet_post or cd.post_json
        self._pacer = pacer
        self._runner_factory = runner_factory or self._runner
        #: THE SINGLE WRITER of the trade log: a second trader does not start.
        self.log = registry.Writer(self.p["trades"])
        self._last_poll = None
        self._last_manage = 0.0
        #: {trade: what its close shows now}, written in the state the web reads
        self._closing = {}
        self._closes_seen = None
        self._meta_cache = None
        #: {coin: the contract's max leverage on Testnet}, read with the meta (margin.py)
        self._max_leverage = {}
        #: {coin: its two bounds — its taker, its first margin tier}, read with the meta (`margin.market_bounds`)
        self._bounds = {}
        self.go = None
        #: THE ORDER PATH'S DIGEST RECORDED AT OPENING under a standing Testnet authorization: a change under the
        #: running trader opens nothing until a restart journals the new code
        self._running = None
        self.opened = False
        self.why_closed = "orders are not authorized"

    # -- the trade log ---------------------------------------------------------------

    def _lines(self) -> list:
        etat = registry.read(self.p["trades"])
        if etat["verdict"] == registry.ABSENT:
            return []
        if etat["verdict"] != registry.INTACT:
            raise ExecutionRefusal(f"trade log {etat['verdict']}: {etat['why']}")
        return list(etat["lines"])

    def _note(self, event: str, **fields) -> dict:
        return self.log.append({"event": event, "at_ms": self._now_ms(), **fields})

    def _done(self, event: str, ident: str) -> bool:
        return any(l["event"] == event and l.get("intention_id") == ident
                   for l in self._lines())

    def _manual(self, ident: str) -> bool:
        """A MANUAL TRADE'S INTENTION (manual trade process mandate, revision 6, §0quinquies.10): its proposal under
        the manual key. Unread: not manual — a message is never lost to a doubt."""
        try:
            lines = registry.read(self.approval / INTENTIONS).get("lines") or ()
        except Exception:                                   # noqa: BLE001
            return False
        return any(l.get("intention_id") == ident and rt.is_manual(l) for l in lines)

    def _say(self, key: str, text: str, *, alert: bool = False) -> bool:
        """Noted BEFORE it is sent, its delivery recorded after. A send that
        raised is retried at the next cycle; a note left « sending » (a stop
        before the answer) is « unknown »: a critical alert is then sent
        again, marked as a possible repeat; another message is not. A MANUAL TRADE SAYS NOTHING ON TELEGRAM (arbitrage
        A, ratified 2026-11-02): its follow is read on its asset's page; its critical alerts (« ⚠️ ») still leave.
        EVERY TRADE'S CRITICAL ALERT IS ALSO AN ANOMALY ITS PAGES SHOW (manual trade mandate §0septies.6, 2026-11-03),
        noted once; on Testnet the process's `send` keeps every message from Telegram (`momentum_trader.kept`)."""
        ident = key.split(":", 1)[0]
        alert_text = text.startswith(("⚠️", REPEAT + "⚠️"))
        if alert_text and not any(l["event"] == "anomaly" and l.get("key") == key for l in self._lines()):
            plain = html.unescape(re.sub(r"<[^>]+>", "", text.replace(REPEAT, "", 1))).replace("⚠️", "", 1).strip()
            self._note("anomaly", intention_id=ident, key=key, text=plain)
        if not alert_text and self._manual(ident):
            return False
        states = [l["state"] for l in self._lines()
                  if l["event"] == "message" and l.get("key") == key]
        last = states[-1] if states else None
        if last in ("sent", "unknown"):
            return False
        if last == "sending" and not alert:
            self._note("message", key=key, state="unknown")
            return False
        if last is not None and not text.startswith(REPEAT):
            text = REPEAT + text
        self._note("message", key=key, state="sending", alert=alert, text=text)
        try:
            self.send(text)
        except Exception as exc:                            # noqa: BLE001
            log.error("message %s not sent: %s", key, exc)
            self._note("message", key=key, state="failed", why=str(exc)[:200])
            return False
        self._note("message", key=key, state="sent")
        return True

    def _cycle(self, ident: str, number: int, coin: str, stage: str, **facts) -> bool:
        """THE TRADE'S ONE MESSAGE (Vincent, 2026-10-04): sent once, then edited
        at each stage — a notification when the order leaves, the rest in
        place. Each stage once; its facts are kept with it, so a restart
        composes the same text. An edit that fails is retried at the stage's
        next call; a message whose id is unknown is sent anew."""
        key = f"{ident}:cycle"
        if self._manual(ident):
            return False                                    # arbitrage A: no follow on Telegram for a manual trade
        prior = [l for l in self._lines() if l["event"] == "message" and l.get("key") == key]
        if any(l.get("stage") == stage and l["state"] in ("sent", "edited") for l in prior):
            return False
        merged = {}
        for l in prior:
            merged.update(l.get("facts") or {})
        merged.update({k: str(v) if isinstance(v, D) else v for k, v in facts.items()}, stage=stage)
        if "ask" not in merged:
            #: A TRADE SENT BEFORE THE ONE MESSAGE (2026-10-04) keeps the
            #: messages it already had: nothing to rewrite.
            return False
        text = tn.cycle(number, coin, merged)
        mid = next((l["message_id"] for l in reversed(prior) if l.get("message_id") is not None), None)
        self._note("message", key=key, state="sending", stage=stage,
                   facts={k: v for k, v in merged.items() if k != "stage"}, text=text)
        try:
            if mid is not None and self.edit is not None:
                self.edit(mid, text)
                self._note("message", key=key, state="edited", stage=stage, message_id=mid)
            else:
                self._note("message", key=key, state="sent", stage=stage,
                           message_id=self.send(text))
        except Exception as exc:                            # noqa: BLE001
            log.error("message %s (%s) not delivered: %s", key, stage, exc)
            self._note("message", key=key, state="failed", stage=stage, why=str(exc)[:200])
            return False
        return True

    def _cycle_said(self, ident: str, number: int, coin: str, stage: str, **facts) -> bool:
        """A late stage — a part sold, the exit — said on the trade's one message: True
        once it is there (edited now or before). False for a trade without that message
        (sent before it existed) or an edit that failed: the caller then says it apart,
        so that an exit is never lost."""
        key = f"{ident}:cycle"
        prior = [l for l in self._lines() if l["event"] == "message" and l.get("key") == key]
        if not prior:
            return False
        done = lambda: any(l.get("stage") == stage and l["state"] in ("sent", "edited")
                           for l in self._lines() if l["event"] == "message" and l.get("key") == key)
        if done():
            return True
        self._cycle(ident, number, coin, stage, **facts)
        return done()

    def _recover_messages(self) -> None:
        """At start: every message left « sending » by a stop of the process.
        A critical alert is sent again, marked as a possible repeat; another
        message is recorded « unknown » — never silently dropped."""
        last = {}
        for l in self._lines():
            if l["event"] == "message":
                last[l["key"]] = l if l["state"] == "sending" else dict(last.get(l["key"], {}),
                                                                        state=l["state"])
        for key, l in sorted(last.items()):
            #: THE ONE MESSAGE is rewritten at its next stage, never repeated.
            if key.endswith(":cycle"):
                continue
            if l.get("state") == "sending":
                self._say(key, l["text"], alert=bool(l.get("alert")))

    # -- the clock and the market --------------------------------------------------------

    def _now_ms(self) -> int:
        return int(self.clock() * 1000)

    def _ask(self, coin: str) -> Decimal:
        """The best ask of the Testnet book now — where the order executes."""
        book = self.tx._info({"type": "l2Book", "coin": coin})
        return D(str(book["levels"][1][0]["px"]))

    def _bid(self, coin: str) -> Decimal:
        """The best bid of the Testnet book now — where a SHORT's sale executes."""
        book = self.tx._info({"type": "l2Book", "coin": coin})
        return D(str(book["levels"][0][0]["px"]))

    def _meta(self) -> dict:
        """`{coin: (szDecimals, mark)}` on Testnet, read once per cycle."""
        if self._meta_cache is None:
            meta, ctxs = self.tx._info({"type": "metaAndAssetCtxs"})
            out = {}
            self._max_leverage = {a["name"]: int(a.get("maxLeverage") or 0) for a in meta["universe"]}
            self._bounds = {a["name"]: mg.market_bounds(meta, a["name"]) for a in meta["universe"]}
            for asset, ctx in zip(meta["universe"], ctxs):
                mark = ctx.get("markPx")
                out[asset["name"]] = (int(asset["szDecimals"]),
                                      None if mark is None else D(str(mark)))
            self._meta_cache = out
        return self._meta_cache

    def _mainnet_mid(self, coin: str) -> "Decimal | None":
        """Mainnet's mid price of the contract now, or None."""
        try:
            if self._pacer is not None:
                self._pacer.count(2)
            mids = self._mainnet_post({"type": "allMids"})
            return D(str(mids[coin])) if coin in mids else None
        except Exception as exc:                            # noqa: BLE001
            log.error("Mainnet price of %s unreadable: %s", coin, exc)
            return None

    def _fills(self) -> list:
        return self.tx._info({"type": "userFills", "user": self.account})

    # -- the campaign ----------------------------------------------------------------------

    def open_campaign(self) -> dict:
        """At start: the GO, the operator's disarming, then the withdrawal
        gate replayed. Anything else leaves the campaign closed and the
        breaker armed; open trades are still managed (reduce-only)."""
        try:
            self.go = campaign.read_go(self.p["go"], account=self.account,
                                       now_s=self.clock())
        except ExecutionRefusal as exc:
            return self._close_campaign(str(exc))
        ok, why = campaign.disarmed_for(self.ex.journal.read(), campaign.authority(self.go))
        if not ok:
            return self._close_campaign(why)
        why = self._undeclared()
        if why:
            return self._close_campaign(why)
        why = self._elsewhere()
        if why:
            return self._close_campaign(why)
        why = self._code_running()
        if why:
            return self._close_campaign(why)
        why = self._agent_is_the_accounts()
        if why:
            return self._close_campaign(why)
        if self.gate is None:
            return self._close_campaign("no withdrawal gate to replay — nothing is opened")
        issue = self.gate.withdrawal_is_refused()
        self._note("withdrawal_gate", outcome=issue["outcome"], why=str(issue["why"])[:300])
        from openinterests.research.machine.prelive import REFUSED_PERMISSION
        if issue["outcome"] != REFUSED_PERMISSION:
            self.ex.journal.append({"event": "block", "candidate": tg.STRATEGY_ID,
                                    "why": f"withdrawal gate {issue['outcome']}"})
            return self._close_campaign(f"withdrawal gate {issue['outcome']}: {issue['why']}")
        self.opened, self.why_closed = True, ""
        self._note("campaign_open", campaign=campaign.authority(self.go))
        return {"open": True}

    def _code_running(self) -> "str | None":
        """UNDER A STANDING TESTNET AUTHORIZATION, THE CODE IS TRACED HERE (Vincent, 2026-11-02): a commit whose
        tracked files are unchanged, journaled with the order path's digest; otherwise why nothing opens."""
        if not campaign.standing(self.go):
            self._running = None
            return None
        ident = campaign.code_identity()
        if ident["why"] or not ident["commit"]:
            return ident["why"] or "the running commit could not be read"
        try:
            self._running = campaign.modules_digest()
        except campaign.MissingOrderPathFile as exc:
            self._running = None
            return str(exc)
        self._note("code_running", commit=ident["commit"], modules_sha256=campaign.fingerprint(self._running),
                   files=len(self._running))
        return None

    def _elsewhere(self) -> "str | None":
        """A TRADE OPEN, OR UNKNOWN, ON THE OTHER NETWORK closes this network's campaign: no new entry here; the
        positions admitted on this network are still managed and closed (Mainnet readiness plan, M1)."""
        from . import network
        net = self.p["dir"].name
        try:
            left = open_elsewhere(self.root, net)
        except ElsewhereUnread as exc:
            return str(exc)
        if left:
            return (f"{len(left)} trade(s) still open on {network.other(net)} ({', '.join(left)}): a position is "
                    f"managed on its own network — no new entry on {net}")
        return None

    def _agent_is_the_accounts(self) -> "str | None":
        """The key signs as an agent of THIS account, on Testnet (public
        `userRole`); otherwise why not. Nothing is signed to learn it."""
        try:
            agent = self._agent_address() if self._agent_address else None
        except Exception as exc:                            # noqa: BLE001
            return f"the key's agent could not be read ({type(exc).__name__})"
        if not agent:
            return "the key's agent address is unknown"
        try:
            role = self.tx._info({"type": "userRole", "user": agent})
        except Exception as exc:                            # noqa: BLE001
            return f"the agent's role could not be read on {_where()} ({type(exc).__name__})"
        user = (role.get("data") or {}).get("user", "") if isinstance(role, dict) else ""
        if role.get("role") != "agent" or user.lower() != self.account.lower():
            return f"the key is not an agent of the {_pre()}account named by the GO"
        return None

    def _close_campaign(self, why: str) -> dict:
        self.opened, self.why_closed = False, why
        return {"open": False, "why": why}

    def _campaign_still_open(self) -> bool:
        if not self.opened:
            return False
        try:
            campaign.read_go(self.p["go"], account=self.account, now_s=self.clock())
        except ExecutionRefusal as exc:
            self.ex.journal.append({"event": "block", "candidate": tg.STRATEGY_ID,
                                    "why": f"campaign closed: {exc}"})
            self._close_campaign(str(exc))
            return False
        ok, why = campaign.disarmed_for(self.ex.journal.read(), campaign.authority(self.go))
        if not ok:
            self._close_campaign(why)
            return False
        if self._running is not None:
            try:
                changed = campaign.modules_digest() != self._running
            except campaign.MissingOrderPathFile as exc:
                self._close_campaign(str(exc))
                return False
            if changed:
                self._close_campaign("the code changed since the trader started — restart it to journal the new code")
                return False
        why = self._elsewhere()
        if why:
            #: A TRADE OPENED, OR A LOG UNREADABLE, ON THE OTHER NETWORK SINCE: no new entry here (M1)
            self._close_campaign(why)
            return False
        why = self._undeclared()
        if why:
            #: A STRATEGY OF ANOTHER DIRECTION ACTIVATED WHILE OPEN closes the campaign: no new order
            self._close_campaign(why)
            return False
        return True

    # -- one cycle -------------------------------------------------------------------------

    def cycle(self) -> dict:
        now = self.clock()
        stalled = self._last_poll is not None and now - self._last_poll > tn.CONFIRM_TO_SEND_S
        first = self._last_poll is None
        self._meta_cache = None
        out = {"sent": [], "no_trade": [], "managed": False}
        if first:
            self._recover_messages()
        self._send_confirmed(out, stale=first or stalled)
        if out["sent"] or self._close_asked_now() or now - self._last_manage >= MANAGE_S:
            self._manage(out)
            self._last_manage = now
        self._last_poll = self.clock()
        self._write_state()
        return out

    # 1 · send what was just confirmed ---------------------------------------------------

    def _proposals(self, intentions) -> dict:
        return {l["intention_id"]: l for l in intentions["lines"]
                if l.get("event") == PROPOSEE and _is_order(l)}

    # -- the common circuit (execution mandate lot 4): a Momentum plan's or a recommendation's ----------

    def _plan_id(self, prop) -> "str | None":
        return l4.plan_id_of(prop) or (rt.rec_id_of(prop) if rt.is_recommendation(prop) else None)

    def _plan_of(self, prop, *, at_send: bool = False) -> dict:
        """The plan the circuit reads: a Momentum plan's fiche, or a recommendation's plan view — built
        from its record and its events at each read, never stored. AT THE SEND, a recommendation's base
        is RE-READ AND DATED (mandate §3.3): the reference amount entered now, refused when unreadable."""
        return plan_of(self.root, self.store, prop, self._now_ms(), at_send=at_send)

    def _page(self, prop):
        return rt.page_of(prop) if rt.is_recommendation(prop) else tn.page_of(prop)

    def _undeclared(self) -> "str | None":
        """THE DIRECTION INVARIANT (execution mandate §2, decision 4): no order while an active strategy's
        direction is one the circuit cannot confirm."""
        bad = activations.undeclared(self.root)
        if bad:
            return (f"an active strategy goes {bad[0][1]} ({bad[0][0]}): the circuit confirms "
                    f"{' and '.join(activations.DIRECTIONS)} orders only")
        return None

    def _send_confirmed(self, out, *, stale: bool) -> None:
        intentions = registry.read(self.approval / INTENTIONS)
        decisions = registry.read(self.approval / DECISIONS)
        if intentions["verdict"] != registry.INTACT or decisions["verdict"] != registry.INTACT:
            return
        sent_cloids = {l["cloid"] for l in self.ex.journal.read() if l.get("event") == "target"}
        for ident, prop in sorted(self._proposals(intentions).items()):
            if prop["cloid"] in sent_cloids or self._done("no_trade", ident):
                continue
            if fin_locale(intentions, ident)["fin"] != VIVANTE:
                continue
            if not juger(intentions, decisions, ident, utc(int(self.clock())))["consommable"]:
                continue
            number = signal_number(ident)
            #: THE IMMEDIATE PATH'S RULE ONLY (Mainnet readiness plan, M3): its price is gone after a stop; a prepared
            #: limit's price IS its order — the authorisation survives the restart, every check of the send applied
            if prop.get("send_after"):
                #: B AND C WAIT FOR THEIR TRIGGER (Mainnet readiness plan, M3): sent at the trigger close only
                why = self._trigger_refusal(prop)
                if why is WAIT:
                    continue
                if why:
                    #: A WAIT CANCELLED BY ITS OWNER (M3, lot P4): its card says it, no second message
                    self._no_trade(prop, why, out, say=not (rt.is_recommendation(prop)
                                                            and recs.revoked(self.root, rt.rec_id_of(prop))))
                    continue
            if stale and prop.get("tif") is None:
                self._no_trade(prop, f"it was confirmed while the {_pre()}trader was not "
                                     "running; confirm a new card", out)
                continue
            self._send_one(prop, number, out)

    def _trigger_refusal(self, prop):
        """WHEN A WAIT'S AUTHORISATION IS SENT (Mainnet readiness plan, M3; review 2026-10-20): `WAIT` while its wait is
        not `triggered`; why not — the trigger close at or before the authorisation (Confirm's figures), or a close
        that has passed (a stop of the trader: never sent on a past close) —; None: send now, once."""
        from . import candles, quotes
        path = Path(self.root) / recs.DIR / recs.WAITING / f"{rt.rec_id_of(prop)}.json"
        try:
            w = json.loads(path.read_text())
        except (OSError, ValueError):
            return WAIT
        why = recs.revoked(self.root, w["id"])
        if why:
            return why                                  # revoked before its trigger: nothing is ever sent
        trig = next((e for e in w.get("events") or () if e.get("kind") == "triggered"), None)
        if trig is None:
            return WAIT
        q = quotes.last(self.approval, prop["intention_id"], quotes.CONFIRMED)
        if q is None or int(trig["close_ms"]) <= int(q["at_ms"]):
            return "the trigger close came before its authorisation"
        #: A CLOSE THAT HAPPENED AND IS STILL CURRENT (review of #1083): 0 ≤ age < one entry unit
        age = self._now_ms() - int(trig["close_ms"])
        if age < 0:
            return "the trigger close is in the future"
        tf = prop["send_after"]["timeframe"]
        if age >= candles.INTERVAL_MS["1d" if tf == "Daily" else tf]:
            return "the trigger close has passed"
        return None

    def _no_trade(self, prop, why: str, out, *, say: bool = True) -> None:
        ident = prop["intention_id"]
        self._note("no_trade", intention_id=ident, coin=prop["coin"], why=why,
                   plan_id=self._plan_id(prop))
        out["no_trade"].append((ident, why))
        if say:
            self._say(f"{ident}:no_trade", tn.no_trade(signal_number(ident), prop["coin"],
                                                       why_text=why))

    def _send_one(self, prop, number: int, out) -> None:
        ident, coin = prop["intention_id"], prop["coin"]
        if not self._campaign_still_open():
            return self._no_trade(prop, f"{_pre()}orders are not authorized ({self.why_closed})",
                                  out)
        plan_id = self._plan_id(prop)
        try:
            plan = self._plan_of(prop, at_send=True)
        except BaseUnread as exc:
            return self._no_trade(prop, str(exc), out)
        except Exception as exc:                            # noqa: BLE001
            return self._no_trade(prop, f"the plan could not be read ({type(exc).__name__})", out)
        if plan.get("direction", "long") not in activations.DIRECTIONS:
            return self._no_trade(prop, f"{plan['direction']} orders are not delivered", out)
        #: THE VERSION IN SERVICE ONLY, ONE RULE FOR EVERY STRATEGY (Vincent, 2026-10-15): no order unless the
        #: register has this plan's version in service — the approval service shows the same reason before Confirm
        why = admissible(self.root, plan) or recs.setup_refusal(plan)
        if why:
            return self._no_trade(prop, why, out)
        #: AN IDEA DEAD BETWEEN CONFIRM AND THE SEND (framing 61 §5.3): nothing sent, said — its prices read once
        from . import idea_dead
        why = idea_dead.why(self.root, plan, coin, clock=self._now_ms, mainnet=self._mainnet_post,
                            count=self._pacer.count if self._pacer is not None else None)
        if why == idea_dead.UNREAD:
            #: LATE OR UNREAD: not sent THIS cycle, tried again at the next while the idea lasts — said once (Codex)
            if not self._done("idea_late", ident):
                self._note("idea_late", intention_id=ident, coin=coin, why=why)
                self._say(f"{ident}:idea_late", tn._head(number, coin, f"not sent yet: {why}"))
            return None
        if why:
            return self._no_trade(prop, why, out)
        try:
            reading = self.ex.reading()
            orders = self.ex.orders()
            exposure = self.ex.exposure()
            listed = coin in self._meta()
            mark = self._meta().get(coin, (None, None))[1]
        except Exception as exc:                            # noqa: BLE001
            return self._no_trade(prop, f"the state could not be read ({type(exc).__name__})",
                                  out)
        #: THE TWO NETWORKS' PRICE MATCH IS TESTNET'S OWN RULE (Mainnet readiness plan, M1): on Mainnet, one price.
        #: A MANUAL TRADE'S PRICES ARE TESTNET'S OWN (Vincent's test, 2026-11-03, SOL): no Mainnet level to match
        on_testnet = _said() == "Testnet" and plan.get("origin") != recs.MANUAL
        main = self._mainnet_mid(coin) if on_testnet else None
        in_flight = [c for c, o in orders.items() if o["coin"] == coin
                     and o["closed"] is None and o["phase"] != RECONCILED]
        why = tn.why_no_trade(plan=plan, mark=mark, positions=reading["positions"],
                              open_orders=reading["open"],
                              undetermined=exposure.get(coin) is UNDETERMINED,
                              in_flight=in_flight, listed=listed, mainnet=main,
                              divergence=SEND_DIVERGENCE if on_testnet else None,
                              numbers={t["coin"]: t["number"] for t in self._trades()})
        if why:
            return self._no_trade(prop, why, out)
        #: SHOWN = SENT (Vincent, 2026-10-12, TIA #70): the order is exactly the quote Confirm submitted —
        #: its limit and its size, computed by the size rule when Approve showed them — re-checked against
        #: the book now; one that would change is not sent: Confirm again
        from . import quotes
        q = quotes.last(self.approval, ident, quotes.CONFIRMED)
        if q is None:
            return self._no_trade(prop, "no confirmed figures — confirm again", out)
        #: THE VOLATILITY FROZEN WITH THE QUOTE (R6 §2.2; framing 61 §5.1, S5): the send sizes on the one Confirm accepted
        plan = quotes.frozen(plan, q)
        short = tn.is_short(plan)
        if q.get("side", "long") != ("short" if short else "long"):
            return self._no_trade(prop, "the confirmed figures are another side's — confirm again", out)
        try:
            ask = self._bid(coin) if short else self._ask(coin)
        except Exception as exc:                            # noqa: BLE001
            return self._no_trade(prop, f"the {_pre()}book could not be read ({type(exc).__name__})",
                                  out)
        szd = self._meta()[coin][0]
        #: THE FREE MARGIN, read once: the quote's leverage is checked on it, then set on it (2026-10-13)
        try:
            free = self._free_margin(coin)
            #: THE AUTHORISATIONS NOTHING HOLDS YET (M3): their margin is not free; unread, nothing sent
            engaged = quotes.engaged_margin(self.approval, root=self.root, exclude=ident)
            if engaged is None:
                return self._no_trade(prop, "the authorisations prepared could not be read", out)
            free -= engaged
        except Exception as exc:                            # noqa: BLE001
            return self._no_trade(prop, f"the free margin could not be read ({type(exc).__name__})", out)
        if prop.get("send_after") and prop.get("tif") == "Ioc":
            #: B · AT ONCE AFTER THE TRIGGER (M3): an Ioc at the book read now, within the sealed CAPS — the price at
            #: most the cap, the size the smaller of the sealed one and the rule's at that price; beyond: refused, said
            first = tn.short_order_limit(ask, szd) if short else tn.order_limit(ask, szd)
            if first is None or ((first < float(prop["limit_px"])) if short else (first > float(prop["limit_px"]))):
                return self._no_trade(prop, f"the {_pre()}{'bid' if short else 'ask'} {tn._px(ask)} is beyond the "
                                            f"cap {tn._px(prop['limit_px'])}", out)
            entry = (tn.short_entry_limit if short else tn.entry_limit)(ask, szd, prop["limit_px"])
            #: THE STRATEGY'S MINIMUM RR AT THE LIMIT ACTUALLY SENT (Vincent, 2026-10-16; review of #1083): never on the
            #: mark — under a fixed Target it only rises from the cap Confirm checked, and the check holds it whatever
            from . import entry_rr
            why = entry_rr.rr_refusal(plan, entry)
            if why:
                return self._no_trade(prop, why, out)
            at, why = tn.size_at(plan, entry, szd)
            if at is None:
                return self._no_trade(prop, why, out)
            limit, size = float(entry), min(Decimal(str(prop["quantity"])), Decimal(str(at)))
        else:
            moved = quotes.sendable(q, plan, book=ask, sz_decimals=szd, free=free,
                                    max_leverage=self._max_leverage.get(coin, 0), sealed_qty=prop.get("quantity"),
                                    bounds=self._bounds.get(coin))
            if moved:
                return self._no_trade(prop, f"{moved} — confirm again", out)
            limit, size = float(q["limit_px"]), Decimal(q["qty"])
        if (limit < float(prop["limit_px"])) if short else (limit > float(prop["limit_px"])):
            return self._no_trade(prop, f"the confirmed limit {tn._px(limit)} is beyond the plan's "
                                        f"{tn._px(prop['limit_px'])}", out)
        #: ISOLATED MARGIN (margin.py): set at the quote's leverage and read back before the order — the quote unchanged
        #: B'S SEALED CAPS ARE ITS PRICE, ITS SIZE AND ITS RISK (M3): its leverage is the margin rule's on the order
        #: actually sent — isolated, the liquidation beyond the stop, read back; A and C send their confirmed one
        b_after_trigger = prop.get("send_after") and prop.get("tif") == "Ioc"
        why = self._isolate(ident, coin, size * D(str(limit)), limit, plan, short, free=free,
                            confirmed=None if b_after_trigger else q["leverage"])
        if why:
            return self._no_trade(prop, why, out)
        try:
            runner = self._runner_factory()
        except ExecutionRefusal:
            return                                          # the registry is busy: next cycle
        #: A PREPARED LIMIT (Mainnet readiness plan, M3) leaves with the plan's stop attached, rounded as the trader's
        #: own protection rounds it; the immediate path attaches nothing
        prepared = prop.get("tif") == "Gtc"
        attached = tn.stop_price(plan["initial_stop"], szd, short=short) if prepared else None
        if prepared and attached is None:
            return self._no_trade(prop, "the stop is not representable on this contract", out)
        try:
            #: THE IDEA'S END ON A FRESH CLOCK, THE LAST CHECK BEFORE THE ORDER LEAVES (framing 61 §5.3; Codex,
            #: 2026-11-14): the reads above take time — an idea that ended meanwhile sends nothing
            why = idea_dead.ended(plan, self._now_ms())
            if why:
                return self._no_trade(prop, why, out)
            issue = runner.envoyer(ident, boundary=number,
                                   within={"qty": float(size), "limit_px": limit},
                                   **({"stop": attached} if prepared else {}))
        except ExecutionRefusal as exc:
            if any(l.get("event") == "target" and l.get("cloid") == prop["cloid"]
                   for l in self.ex.journal.read()):
                self._say(f"{ident}:uncertain", tn.alert(number, coin, (
                    f"order outcome uncertain — nothing new on this contract until {_where()} "
                    "confirms it")), alert=True)
                return
            return self._no_trade(prop, str(exc)[:200], out)
        finally:
            runner.close()
        if issue.get("nature") != "exchange":
            #: CONSUMED, NOTHING SENT: the runner proved it (the window closed,
            #: or the breaker refused the order before the network).
            return self._no_trade(prop, f"nothing reached {_where()} ({issue.get('raison') or issue.get('issue')})", out)
        out["sent"].append(ident)
        #: THE THREE PRICES KEPT APART (2026-10-04): the ask read, the limit sent
        #: and — later — the fill.
        self._note("sent", intention_id=ident, coin=coin, plan_id=plan_id, number=number,
                   issue=issue.get("issue"), ask=str(ask), limit_px=str(limit), quantity=str(size),
                   **({"tif": "Gtc", "attached_stop": str(attached)} if prepared else {}),
                   #: THE ALLOCATED CAPITAL THE ORDER'S RISK WAS TAKEN ON (2026-10-13): the fill's share is of it
                   allocated_usd=plan["risk_budget"]["allocated_usd"],
                   **({"base": plan["base_read"]} if plan.get("base_read") else {}))
        #: A LIMIT PLACED (M3, lot P4): « Order resting », its one deadline — A's validity, C's rest from now
        resting = {}
        if prepared:
            from ..machine.l4.approved_order import millisecondes
            #: NO DURATION IN THE CONTRACT'S FORM (Builder cadrage 42, § 2): GTC, its « no end » marker never said « Until »
            until = None if plan.get("contract") else millisecondes(prop.get("not_after"))
            if prop.get("send_after") and not plan.get("contract"):
                try:
                    until = self._now_ms() + int(json.loads(recs.path_of(self.root, rt.rec_id_of(prop)).read_text())
                                                 ["order"]["rests_ms"])
                except (OSError, ValueError, KeyError, TypeError):
                    until = None
            resting = {"tif": "Gtc", **({"until_ms": until} if until else {})}
        self._cycle(ident, number, coin, "sent", ask=ask, limit=limit, qty=size, **resting,
                    stop_plan=plan["initial_stop"], target=(plan.get("target") or {}).get("price"),
                    #: THE RISK'S SHARE OF THE ALLOCATED CAPITAL it was taken on (swing product mandate, lot 4)
                    capital=plan["risk_budget"]["allocated_usd"], page=self._page(prop))

    def _free_margin(self, coin: str) -> D:
        """The account's free margin ON THE ORDER'S DEX, as Testnet states it (`withdrawable`; swing trader experience
        mandate, lot 1a: a builder's market draws on its own DEX's margin, never the main one's)."""
        return D(str(self.tx._info(mg.state_query(self.account, coin))["withdrawable"]))

    def _isolate(self, ident, coin, notional, limit, plan, short, *, free, confirmed) -> "str | None":
        """THE NEW POSITION'S MARGIN (margin.py, Vincent 2026-10-08): isolated, at the highest whole leverage
        (at most 10×) whose estimated liquidation lies beyond the stop, its margin covered by the free margin
        with 2 % kept (2026-10-13) — the confirmed quote's —, set on Testnet and READ BACK before any order.
        Why not, or None."""

        def read_leverage(c):
            got = self.tx._info({"type": "activeAssetData", "user": self.account, "coin": c})["leverage"]
            return got["type"], got["value"]
        facts, why = mg.isolate(coin=coin, notional=notional, limit=limit, stop=plan["initial_stop"],
                                short=short, free=free, max_leverage=self._max_leverage.get(coin, 0),
                                set_leverage=self.tx.set_isolated_leverage,
                                read_leverage=read_leverage, confirmed=confirmed,
                                at_most=plan.get("forced_leverage"), bounds=self._bounds.get(coin))
        if why:
            return why
        self._note("margin", intention_id=ident, coin=coin, mode=facts["mode"],
                   leverage=facts["leverage"], free=str(free), notional=str(notional),
                   liquidation=str(facts["liquidation"]), stop=str(plan["initial_stop"]))
        return None

    def _margin_holds(self, t, level, short) -> bool:
        """THE FILLED POSITION'S MARGIN, read once its stop protects it: isolated, and the liquidation
        Hyperliquid reports strictly beyond the stop (2026-10-13). A position without it is closed,
        with an alert, the close tried again while some is held. A failed read is read again next
        cycle — the stop already protects.
        THREE STATES (swing trader experience mandate §1, lot 1a): verified (« holds »), NOT READ — written once while it
        stays so, `holds: null`, never « holds », never a close, read again next cycle —, at fault (closed, alerted)."""
        checked = [l for l in t["log"] if l["event"] == "margin_checked"]
        if checked and checked[-1]["holds"]:
            return True
        if not checked or checked[-1]["holds"] is None:
            try:
                state = self.tx._info(mg.state_query(self.account, t["coin"]))
                pos = next(p["position"] for p in state["assetPositions"]
                           if p["position"]["coin"] == t["coin"])
                why = mg.position_fault(pos, stop=level, short=short)
            except Exception as exc:                        # noqa: BLE001
                log.error("margin of %s unread: %s", t["ident"], exc)
                if not (checked and checked[-1]["holds"] is None):
                    t["log"].append(self._note("margin_checked", intention_id=t["ident"], coin=t["coin"],
                                               stop=str(level), holds=None, why=NOT_READ))
                return False
            line = self._note("margin_checked", intention_id=t["ident"], coin=t["coin"],
                              mode=pos["leverage"]["type"], liquidation=pos.get("liquidationPx"),
                              stop=str(level), entry=str(pos["entryPx"]), holds=why is None, why=why)
            t["log"].append(line)
            if why is None:
                return True
            self._say(f"{t['ident']}:margin", tn.alert(t["number"], t["coin"], (
                f"{why} — the position is closed")), alert=True)
        why = [l for l in t["log"] if l["event"] == "margin_checked"][-1]["why"]
        #: A CLOSE REFUSED BEFORE ANY SEND IS NOT AN ATTEMPT (review of #894): only those that left count
        refused = {l.get("boundary") for l in t["log"] if l["event"] == "close_refused"}
        tries = [l for l in t["log"] if l["event"] == "close" and l.get("why", "").startswith("margin: ")
                 and l.get("boundary") not in refused]
        in_flight = any(o.get("intent") == "close" and o["closed"] is None and o["phase"] != RECONCILED
                        for c, o in self.ex.orders().items() if c in t["own"])
        if not in_flight and len(tries) < MAX_CLOSE_ATTEMPTS:
            boundary = self._close_boundary(t)
            t["log"].append(self._note("close", intention_id=t["ident"], why=f"margin: {why}",
                                       boundary=boundary))
            try:
                self.ex.close_position(coin=t["coin"], boundary=boundary)
            except ExecutionRefusal as exc:
                log.error("close of %s refused: %s", t["ident"], exc)
                t["log"].append(self._note("close_refused", intention_id=t["ident"], boundary=boundary,
                                           why=str(exc)[:200]))
        elif not in_flight:
            self._say(f"{t['ident']}:margin_stalled", tn.alert(t["number"], t["coin"], (
                f"the margin close is not complete after {MAX_CLOSE_ATTEMPTS} attempts — the position "
                f"stays under its stop; close it")), alert=True)
        return False

    def _runner(self) -> ApprovedOrderRunner:
        return ApprovedOrderRunner(self.approval / INTENTIONS,
                                   decisions_path=self.approval / DECISIONS,
                                   journal_path=self.ex.journal.path, transport=self.tx,
                                   now=lambda: utc(int(self.clock())))

    # 2 · manage each open trade -------------------------------------------------------------

    def _trades(self) -> list:
        """Every trade sent and not closed: its proposal, number, plan, the
        journal orders that are its own, and its log lines."""
        intentions = registry.read(self.approval / INTENTIONS)
        if intentions["verdict"] != registry.INTACT:
            return []
        props = self._proposals(intentions)
        lines = self._lines()
        closed = {l["intention_id"] for l in lines if l["event"] == "closed"}
        journal = self.ex.journal.read()
        targets = {l["cloid"]: l for l in journal if l.get("event") == "target"}
        out = []
        for ident, prop in sorted(props.items()):
            if prop["cloid"] not in targets or ident in closed:
                continue
            number = signal_number(ident)
            #: THE STOP ATTACHED TO A PREPARED ENTRY IS THE TRADE'S (M3): journaled under the trade's number itself
            own = {c for c, l in targets.items() if l.get("coin") == prop["coin"] and (
                c == prop["cloid"] or int(l.get("boundary", -1)) // PER_TRADE == number
                or (l.get("intent") == "attached_stop" and l.get("boundary") == number))}
            out.append({"ident": ident, "number": number, "coin": prop["coin"],
                        "prop": prop, "plan_id": self._plan_id(prop), "own": own,
                        "log": [l for l in lines if l.get("intention_id") == ident]})
        return out

    def _manage(self, out) -> None:
        trades = self._trades()
        if not trades:
            return
        out["managed"] = True
        try:
            self.ex.reconcile()
        except ExecutionRefusal as exc:
            log.error("reconciliation refused: %s", exc)
        for t in trades:
            try:
                self._manage_one(t)
                self._failing.pop(t["ident"], None)
            except Exception as exc:                        # noqa: BLE001
                log.exception("trade %s: %s", t["ident"], exc)
                first = self._failing.setdefault(t["ident"], self.clock())
                if self.clock() - first < ERROR_ALERT_S:
                    continue                                # a passing failure: said only if it lasts
                self._say(f"{t['ident']}:error:{int(first)}", tn.alert(t["number"], t["coin"], (
                    f"the trader has not managed this trade for {int(self.clock() - first) // 60} "
                    f"min ({type(exc).__name__}) — check the {_pre()}position")), alert=True)

    def _manage_one(self, t) -> None:
        ident, number, coin = t["ident"], t["number"], t["coin"]
        orders = {c: o for c, o in self.ex.orders().items() if c in t["own"]}
        entry = orders[t["prop"]["cloid"]]
        net = self.ex.exposure().get(coin, 0.0)
        plan = self._plan_of(t["prop"])
        if coin not in self._meta():
            self._say(f"{ident}:unlisted", tn.alert(number, coin, (
                f"the contract is not served on {_where()} any more — its orders are left as "
                "they are; check the position")), alert=True)
            return
        szd, mark = self._meta()[coin]
        self._divergence(t, mark)
        if self._close_asked(t, plan) and self._close(t, orders, net, plan, szd, mark):
            return
        if net is UNDETERMINED:
            episode = sum(1 for l in self.ex.journal.read() if l.get("event") == "undetermined"
                          and not l.get("resolved") and l.get("coin") == coin)
            self._say(f"{ident}:uncertain:{episode}", tn.alert(number, coin, (
                f"an order outcome is not confirmed by {_where()} — nothing new on this "
                "contract until it is")), alert=True)
            return self._uncertain(t, orders, plan, szd, mark)
        prepared = t["prop"].get("tif") == "Gtc"
        if entry["filled"] <= _EPS:
            if prepared:
                #: A CHANGE ASKED ON THE PAGE (§0decies): before the ends, which then read the plan it gave
                if self._order_modify(t, orders, entry, plan, szd, mark):
                    plan = self._plan_of(t["prop"])
                if t.pop("modify_filled", False):
                    return                                  # filled meanwhile: protected next cycle, then ended
                self._resting_ends(t, entry, plan)
            return self._without_fill(t, entry, plan)
        entry_fill = self._entry(t, entry, plan)
        if abs(net) > _EPS:
            #: THE GESTURES ASKED ON THE PAGE (swing trader experience mandate, lot 4), checked again before anything
            self._moves(t, plan, net, mark)
            level = self._level(t, plan)
            short = tn.is_short(plan)
            protected = self._protect(t, net, level, szd, mark, short=short)
            #: A POSITION REOPENED AFTER THE FLAT READING (framing 61 §5.1, S3): the remainder filled after the exit —
            #: protected above, then exited again, the remainder cancelled
            if any(l["event"] == "flat" for l in t["log"]):
                return self._exit_again(t, orders)
            #: THE REMAINDER'S END COMES AFTER THE STOP FOR WHAT FILLED (review, 2026-10-20): cancelling a partly
            #: filled parent takes its child with it — whatever the protection's outcome, the end is not held back
            if prepared:
                #: A CHANGE ASKED AFTER A FILL (§0decies, M4): refused, its reason said — nothing sent
                self._order_modify(t, orders, entry, plan, szd, mark)
                self._resting_ends(t, entry, plan)
            if protected and self._margin_holds(t, level, short):
                self._target_sale(t, orders, entry["filled"], plan, szd)
            return
        self._exit(t, orders, plan)

    def _uncertain(self, t, orders, plan, szd, mark) -> None:
        """AN UNCERTAIN ORDER OUTCOME IS NOT AN UNREADABLE POSITION (framing 61 §5.1, S1): the journal cannot say the
        position, the exchange can. Read FRESH, it keeps a reduce-only stop sized to that reading — reduce-only can
        neither open nor enlarge — and the remainder's cancel goes again, once a minute at most: a cancel opens nothing.
        Nothing that opens is sent. Unreadable: nothing automatic, the alert said and an explicit intervention."""
        try:
            reading = self.ex.reading()
            held = next((row["net"] for row in reading["positions"] if row["coin"] == t["coin"]), 0.0)
        except ExecutionRefusal as exc:
            log.error("trade %s: an outcome uncertain and the position unreadable: %s", t["ident"], exc)
            return
        short = tn.is_short(plan)
        #: A POSITION READ ON THE OTHER SIDE IS NOT THIS TRADE'S: no stop guessed for it, the alert stands
        if abs(held) > _EPS and (held < 0) == short:
            read = self._stops_read(t)
            if read is not None:                            # our stops unread: none placed blind
                self._protect(t, held, self._level(t, plan), szd, mark, short=short, read=read)
        #: THE REMAINDER'S CANCEL ALREADY SENT GOES AGAIN, AFTER THE STOP FOR WHAT FILLED — never a new decision taken
        #: on an uncertainty
        sent = {l.get("cloid") for l in self._lines() if l["event"] == "cancel"}
        for c in self._remainder(orders):
            if c in sent:
                self._cancel(c)

    def _stops_read(self, t) -> "dict | None":
        """OUR STOPS AS THE EXCHANGE HOLDS THEM, READ FRESH (framing 61 §5.1, S1; Codex review of a104a422): under an
        uncertain outcome the coverage is judged on `frontendOpenOrders`, never on the journal in doubt. A row is ours
        by its `cloid` when the row carries one (the SDK does not document it: never assumed), or by an oid our
        journal holds; its size and trigger are the ones read — an absent field stays None, never guessed. Unread, or
        a row unreadable: None, and no stop is placed on it.

        `doubt`: our stops not closed whose resting form the reading does not establish — sent without an answer and
        not identified, or identified without a trigger read. While one SENT IN THIS UNCERTAIN EPISODE stays so, no
        stop is placed again: one placement at most per episode. The limit left: a stop never identified is never
        cancelled by us — the alert asks for a check on Hyperliquid."""
        coin, dex = t["coin"], mg.dex_of(t["coin"])
        try:
            rows = [r for r in self.tx._info({"type": "frontendOpenOrders", "user": self.account,
                                              **({"dex": dex} if dex else {})}) if r.get("coin") == coin]
            read = [{"oid": read_oid(r.get("oid")), "qty": _positive(r.get("sz")),
                     "cloid": r["cloid"].lower() if isinstance(r.get("cloid"), str) else None,
                     "trigger_px": _positive(r.get("triggerPx")) if r.get("isTrigger") is True else None}
                    for r in rows]
        except Exception as exc:                            # noqa: BLE001 — unread is never « none resting »
            log.error("trade %s: the stops resting are not read: %s", t["ident"], exc)
            return None
        if any(r["oid"] is None or r["qty"] is None for r in read):
            return None
        live, doubt = [], []
        for c, o in sorted(self.ex.orders().items()):
            if (c not in t["own"] or not is_a_stop(o) or o.get("intent") == "attached_stop" or o["closed"]
                    or o["phase"] == RECONCILED):
                continue
            row = next((r for r in read if r["cloid"] == c.lower() or r["oid"] in self._oids(o)), None)
            if row is not None:
                live.append(dict(o, qty=row["qty"], trigger_px=row["trigger_px"]))
            if (row["trigger_px"] is None) if row is not None else (o["undetermined"] or o["oid"] is None):
                doubt.append(c)
        #: THE UNCERTAIN EPISODE opens at the earliest doubt still open on the coin; a stop sent after it counts
        journal, opened, start = self.ex.journal.read(), {}, None
        for i, l in enumerate(journal):
            if l.get("event") in ("undetermined", "reconciled") and l.get("coin") == coin:
                key = l.get("cloid") or ""
                if l.get("event") == "undetermined" and not l.get("resolved"):
                    opened.setdefault(key, i)
                else:
                    opened.pop(key, None)
        if opened:
            start = min(opened.values())
        sent = {l["cloid"]: i for i, l in enumerate(journal) if l.get("event") == "target"}
        again = [c for c in doubt if start is not None and sent.get(c, -1) > start]
        return {"live": live, "doubt": doubt, "may_place": not again, "episode": start}

    def _divergence(self, t, mark) -> None:
        """An open trade whose Testnet price drifts more than 2 % from
        Mainnet's: one alert per episode, the levels unchanged. Testnet's own rule: on Mainnet, one price (M1)."""
        if _said() != "Testnet" or (t.get("ident") and self._manual(t["ident"])):
            return                                          # a manual trade's levels are Testnet's own
        main = self._mainnet_mid(t["coin"])
        if main is None or mark is None:
            return
        gap = abs(mark / main - 1)
        episodes = [l for l in t["log"] if l["event"] in ("diverged", "converged")]
        apart = bool(episodes) and episodes[-1]["event"] == "diverged"
        if gap > ALERT_DIVERGENCE and not apart:
            self._note("diverged", intention_id=t["ident"], gap=str(gap))
            n = sum(1 for l in episodes if l["event"] == "diverged") + 1
            self._say(f"{t['ident']}:diverged:{n}", tn.alert(t["number"], t["coin"], (
                f"Testnet price {mark} is {(gap * 100).quantize(D('0.1'))} % away from "
                f"Mainnet's {main}: the plan's levels stay, Testnet executes them on its "
                f"own prices")), alert=True)
        elif gap <= ALERT_DIVERGENCE and apart:
            self._note("converged", intention_id=t["ident"], gap=str(gap))

    def _without_fill(self, t, entry, plan) -> None:
        """No quantity filled: either Testnet said why (rejected, or nothing
        matched at the limit) and the trade ends, or its outcome is still to
        be read."""
        ident, number, coin = t["ident"], t["number"], t["coin"]
        if entry["closed"] == "rejected" or entry["phase"] == RECONCILED:
            why_line = next((l.get("why", "") for l in reversed(self.ex.journal.read())
                             if l.get("cloid") == entry["cloid"] and l.get("event") == "closed"),
                            "")
            #: A PREPARED ENTRY CANCELLED WITHOUT A FILL (M3, lot P4): its reason said on its one message
            cancelled = next((l["why"] for l in t["log"] if l["event"] == "entry_cancel"), None)
            if t["prop"].get("tif") == "Gtc":
                self._cycle(ident, number, coin, "not_filled", **({"cancel_why": cancelled} if cancelled else {}))
            elif not why_line or "match" in why_line.lower():
                self._cycle(ident, number, coin, "not_filled")
            else:
                self._cycle(ident, number, coin, "rejected", why=why_line)
            if not self._in_flight(t):
                self._note("closed", intention_id=ident, outcome="not filled")

    def _entry(self, t, entry, plan) -> "tuple | None":
        """`(avg, filled, at_ms)` once the entry's fills are read; said and
        recorded in the plan's fiche once."""
        if t["prop"].get("tif") == "Gtc":
            return self._entry_resting(t, entry, plan)
        known = [l for l in t["log"] if l["event"] == "entry"]
        if known:
            e = known[-1]
            return D(e["avg"]), D(e["filled"]), e["fill_ms"]
        fills = [f for f in self._fills() if f.get("oid") in self._oids(entry)]
        if not fills:
            return None
        size = sum(D(f["sz"]) for f in fills)
        avg = sum(D(f["px"]) * D(f["sz"]) for f in fills) / size
        at_ms = min(int(f["time"]) for f in fills)
        self._note("entry", intention_id=t["ident"], avg=str(avg), filled=str(size),
                   fill_ms=at_ms)
        t["log"].append({"event": "entry", "avg": str(avg), "filled": str(size),
                         "fill_ms": at_ms})
        self._cycle(t["ident"], t["number"], t["coin"], "filled", avg=avg, filled=size,
                    fill_ms=at_ms)
        self._once(f"{t['ident']}:declared", lambda: self._declare(t, plan, avg, size, at_ms))
        return avg, size, at_ms

    def _resting_ends(self, t, entry, plan) -> None:
        """A PREPARED ENTRY STILL RESTING IS CANCELLED WITH ITS REASON (Mainnet readiness plan, M3, lot P2): a Gtc order
        never expires at the exchange, so the trader ends it — its validity over, the GO closed, its version out of
        service, its configuration invalidated, or a Profile that no longer gives its sealed size (never resized). The
        reason is written once; the cancel is sent (once a minute at most) until the reconciliation reads the order
        terminal: what filled meanwhile stays a position, managed; nothing is ever re-sent."""
        if entry["closed"] is not None or entry["phase"] == RECONCILED or entry["oid"] is None:
            return
        #: A CANCEL DECIDED GOES ON TO THE TERMINAL STATE (review, 2026-10-20): its reason is never judged again — a
        #: reason gone (a Profile set back) never re-arms an order announced as cancelled
        if not any(l["event"] == "entry_cancel" for l in t["log"]):
            why = self._resting_end_reason(t, plan)
            if why is None:
                return
            t["log"].append(self._note("entry_cancel", intention_id=t["ident"], why=why))
        self._cancel(entry["cloid"])

    def _contract_end(self, prop, plan) -> "str | None":
        """THE TARGET OR THE STOP REACHED BEFORE THE FILL (Builder cadrage 42, § 2; R1, said in the sealed sheet): the
        order's own price — Testnet's mark, where it rests — at or beyond the Target, or at or beyond the stop, ends what
        is not filled; what filled keeps its stop and its Target. Unread: no end deduced."""
        try:
            mark = self._meta()[prop["coin"]][1]
        except Exception:                                   # noqa: BLE001 — unread is no reason to cancel
            return None
        if mark is None:
            return None
        mark, short = D(str(mark)), tn.is_short(plan)
        target, stop = D(str(plan["target"]["price"])), D(str(plan["initial_stop"]))
        if (mark <= target) if short else (mark >= target):
            return "the Target was reached before the fill"
        if (mark >= stop) if short else (mark <= stop):
            return "the stop was reached before the fill"
        return None

    def _resting_end_reason(self, t, plan) -> "str | None":
        from ..machine.l4.approved_order import millisecondes
        prop = t["prop"]
        if rt.is_recommendation(prop):
            why = recs.revoked(self.root, rt.rec_id_of(prop))
            if why:
                return why                              # Cancel: the order resting is cancelled, verified
        if plan.get("contract"):
            why = self._contract_end(prop, plan)
            if why:
                return why
        #: THE TARGET TOUCHED WHILE THE ENTRY STILL FILLS (framing 61 §5.5): the idea reached its goal, the rest goes
        if self._target_touched(t):
            return TARGET_TOUCHED
        #: NO DURATION FOR AN ORDER OF THE CONTRACT'S FORM (Builder cadrage 42, § 2): GTC, ended by its events alone —
        #: BUT ONE BORN FROM AN IDEA ENDS WITH IT (framing 61 §5.2): the idea's end its origin recorded, never moved
        idea_end = plan.get("idea_end_ms") if plan.get("contract") else None
        if idea_end is not None and self._now_ms() >= idea_end:
            return IDEA_ENDED
        end = None if plan.get("contract") else millisecondes(prop.get("not_after"))
        if prop.get("send_after") and not plan.get("contract"):
            #: C RESTS FOR ITS VERSION'S VALIDITY COUNTED FROM THE PLACING (M3), not from the wait's end
            try:
                rests = int(json.loads(recs.path_of(self.root, rt.rec_id_of(prop)).read_text())["order"]["rests_ms"])
                placed = next(int(l["at_ms"]) for l in self._lines() if l["event"] == "sent"
                              and l.get("intention_id") == prop["intention_id"])
                end = placed + rests
            except (OSError, ValueError, KeyError, StopIteration, TypeError):
                end = None                              # unread: the other ends still hold; never a guessed end
        if end is not None and self._now_ms() >= end:
            return "the order's validity ended"
        try:
            campaign.read_go(self.p["go"], account=self.account, now_s=self.clock())
        except ExecutionRefusal as exc:
            return f"{_pre()}orders are not authorized ({exc})"
        why = admissible(self.root, plan) or recs.setup_refusal(plan)
        if why:
            return why
        #: SEALED, OR AS LAST MODIFIED ON THE BOOK (§0decies): the limit and the size the exchange holds
        sealed = self._sealed(t)
        try:
            #: THE VOLATILITY FROZEN WITH THE ORDER (R6 §2.2; framing 61 §5.1, S5): « lue à la cotation et gelée avec
            #: elle » — the Daily candle changing at 00:00 UTC never cancels it
            from . import quotes
            sized = quotes.frozen(self._plan_of(prop, at_send=True), self._frozen_with(t))
            size, _why = tn.size_at(sized, sealed["limit_px"], self._meta()[prop["coin"]][0])
        except Exception:                                   # noqa: BLE001 — unread is no reason to cancel
            return None
        if size is None or D(str(size)) != D(str(sealed["quantity"])):
            return f"the profile no longer gives the sealed size {D(str(sealed['quantity'])).normalize():f}"
        return None

    def _frozen_with(self, t) -> "dict | None":
        """WHERE THE ORDER'S VOLATILITY IS FROZEN (R6 §2.2; framing 61 §5.1, S5): its last change on the book, sized
        when it was made (`entry_modified`), else the quote Confirm accepted; a line from before the rule carries none."""
        m = next((l for l in reversed(t["log"]) if l["event"] == "entry_modified"), None)
        if m is not None:
            return m
        from . import quotes
        return quotes.last(self.approval, t["ident"], quotes.CONFIRMED)

    @staticmethod
    def _oids(order) -> set:
        """Every exchange id an order had (a modify gives a new one under the same cloid)."""
        return set(order.get("oids") or ()) | ({order["oid"]} if order.get("oid") is not None else set())

    @staticmethod
    def _sealed(t) -> dict:
        """THE PROPOSAL AS THE BOOK HOLDS IT: its limit and its size, as last modified (§0decies) or as sealed."""
        m = next((l for l in reversed(t["log"]) if l["event"] == "entry_modified"), None)
        return t["prop"] if m is None else dict(t["prop"], limit_px=float(m["limit_px"]), quantity=float(m["quantity"]))

    def _order_modify(self, t, orders, entry, plan, szd, mark) -> bool:
        """AN ORDER ON THE BOOK MODIFIED (manual trade mandate §0decies, lot B2). The oldest request not answered,
        once: checked again — asked within two minutes, nothing filled (M4), not being cancelled, on the book, its side
        of the price, its size the Profile's at the new prices —, noted SENT before the call (never sent twice), then
        the limit and its attached stop modified together, each keeping its cloid. Accepted: the change is the trade's
        (`entry_modified`, and the record's `order_modified` every plan reader reads). Refused: its reason. No answer:
        read once reconciliation says which oid lives. True when the plan changed."""
        prop, ident = t["prop"], t["ident"]
        self._modify_settle(t)
        answered = {l.get("request_id") for l in t["log"]
                    if l["event"] in ("entry_modify_sent", "entry_modified", "entry_modify_refused")}
        asks = [r for r in self._position_requests() if r.get("event") == mv.ORDER_MODIFY
                and r.get("intention_id") == ident and r.get("request_id") not in answered]
        if not asks:
            return False
        r = asks[0]

        def refuse(why) -> bool:
            t["log"].append(self._note("entry_modify_refused", intention_id=ident, request_id=r["request_id"],
                                       why=why))
            return False
        if self._now_ms() - int(r.get("at_ms") or 0) > 120_000:
            return refuse("asked too long ago — nothing sent")
        if entry["filled"] > _EPS or any(f.get("oid") in self._oids(entry) for f in self._fills()):
            return refuse("filled first — nothing changed")
        if any(l["event"] == "entry_cancel" for l in t["log"]) or (
                rt.is_recommendation(prop) and recs.revoked(self.root, rt.rec_id_of(prop))):
            return refuse("the order is being cancelled")
        if entry["oid"] is None or entry["closed"] or entry.get("modifying") is not None:
            return refuse("the order is not on the book")
        sealed, short = self._sealed(t), tn.is_short(plan)
        limit = D(str(r.get("limit_px") or sealed["limit_px"]))
        stop = D(str(r.get("stop") or plan["initial_stop"]))
        target = D(str(r.get("target") or plan["target"]["price"]))
        side = -1 if short else 1
        if side * (limit - D(str(mark))) >= 0:
            return refuse("the entry is through the price")
        if side * (stop - limit) >= 0 or side * (target - limit) <= 0:
            return refuse("the stop and the Target must be either side of the entry")
        try:
            sized = dict(self._plan_of(prop, at_send=True), initial_stop=str(stop))
            size, why = tn.size_at(sized, float(limit), szd)
        except Exception as exc:                            # noqa: BLE001 — nothing sent on an unread size
            return refuse(f"the size is not read ({type(exc).__name__})")
        if size is None:
            return refuse(why or "no size at these prices")
        if D(str(size)) != D(str(r.get("quantity"))):
            return refuse(f"the size changed: {D(str(size)).normalize():f} — confirm again")
        #: A CHANGE IS SIZED NOW, ITS VOLATILITY FROZEN WITH IT (R6 §2.2; framing 61 §5.1, S5): kept with the change,
        #: the one every later check of the order resting reads (`_frozen_with`)
        vol = {"vol_1d": sized.get("vol_1d")}
        if limit == D(str(sealed["limit_px"])) and stop == D(str(plan["initial_stop"])):
            #: THE TARGET ALONE IS NOT ON THE BOOK (Hyperliquid's own; consolidated review of lot B): nothing sent, the
            #: order keeps its place — the change the trade's
            t["log"].append(self._note("entry_modify_sent", intention_id=ident, request_id=r["request_id"],
                                       limit_px=str(limit), quantity=str(size), stop=str(stop), target=str(target),
                                       **vol))
            return self._modify_done(t, r["request_id"], limit, size, stop, target)
        #: A NEW SIZE WITHIN THE ESTIMATE'S TWO BOUNDS (Vincent, 2026-11-19, « ok go pour le refus »): the market's taker
        #: and its first margin tier (`margin.bounds_refusal`), read with the meta — else nothing sent
        why = mg.bounds_refusal(qty=size, limit=limit, stop=stop, bounds=self._bounds.get(prop["coin"]))
        if why:
            return refuse(why)
        #: THE ORDER'S LEVERAGE KEEPS THE LIQUIDATION BEYOND THE NEW STOP (consolidated review of lot B, BLOCKER: a stop
        #: under the liquidation closed the position at its fill) — the leverage set at the send, never changed here
        held = next((int(l["leverage"]) for l in reversed(t["log"]) if l["event"] == "margin" and l.get("leverage")),
                    None)
        allowed = mg.leverage(float(limit), stop, self._max_leverage.get(prop["coin"], 0), short=short)
        if held is None or allowed is None or held > allowed:
            return refuse(f"the stop is beyond the liquidation at the order's {held}× leverage — cancel the order "
                          "and place a new one")
        child = next((c for c, o in orders.items() if o.get("intent") == "attached_stop" and o["oid"] is not None
                      and not o["closed"] and o["phase"] != RECONCILED), None)
        trigger = tn.stop_price(stop, szd, short=short)
        changes = [{"cloid": prop["cloid"], "qty": float(size), "limit_px": float(limit), "ref": r["request_id"]}]
        if child is not None:
            changes.append({"cloid": child, "qty": float(size), "limit_px": trigger, "trigger_px": trigger,
                            "ref": r["request_id"]})
        before = self._oids(entry)
        old = {"limit": D(str(sealed["limit_px"])), "qty": D(str(sealed["quantity"])),
               "trigger": tn.stop_price(D(str(plan["initial_stop"])), szd, short=short)}
        t["log"].append(self._note("entry_modify_sent", intention_id=ident, request_id=r["request_id"],
                                   limit_px=str(limit), quantity=str(size), stop=str(stop), target=str(target), **vol))
        try:
            out = self.ex.modify_orders(changes)
        except ExecutionRefusal as exc:
            if getattr(exc, "outcome", None) == UNKNOWN:
                return False                                # read once reconciled (`_modify_settle`)
            return refuse(str(exc))
        return self._modify_outcome(t, r, child, before, [o["outcome"] == ACCEPTED for o in out],
                                    out[0].get("why") or (out[1].get("why") if len(out) > 1 else None),
                                    limit, size, stop, target, old=old)

    def _modify_outcome(self, t, r, child, before, accepted, why, limit, size, stop, target, *, old) -> bool:
        """THE TWO LEGS' OUTCOMES, NEVER APART (GPT review of 65889511): both accepted and nothing filled — done; both
        refused — nothing changed, said; ONE accepted — it goes back to its old price and size, the order as it was
        (« not updated »), and if going back is refused too, the order is ended whole, alerted: never an entry without
        its attached stop, never a stop at another price or size than its limit. A PART FILLED DURING THE CHANGE: the
        change abandoned, the remainder ended, what filled kept and protected — no forced reduce; and in the
        established order (review 2026-10-20): the stop for what filled first, the remainder's end after it, since
        cancelling a partly filled parent takes its attached stop with it."""
        ident, prop = t["ident"], t["prop"]

        def refuse(text) -> bool:
            t["log"].append(self._note("entry_modify_refused", intention_id=ident, request_id=r["request_id"],
                                       why=text))
            return False

        def end(why, *, now) -> None:
            #: THE RESTING ORDER'S OWN END (`_resting_ends`): its cancel sent again until the exchange reads it
            #: terminal — never said cancelled on an answer that proves nothing
            if not any(l["event"] == "entry_cancel" for l in t["log"]):
                t["log"].append(self._note("entry_cancel", intention_id=ident, why=why))
            if now:
                self._cancel(prop["cloid"])
                if child is not None:
                    self._cancel(child)
        parent_ok = accepted[0]
        child_ok = accepted[1] if child is not None and len(accepted) > 1 else parent_ok
        restored = True
        which = "stop" if parent_ok else "limit"
        if parent_ok != child_ok:
            #: ONE LEG ONLY: back to what it was — before anything else, so that the stop matches its limit
            leg = (prop["cloid"], {"limit_px": float(old["limit"])}) if parent_ok else \
                (child, {"limit_px": old["trigger"], "trigger_px": old["trigger"]})
            try:
                back = self.ex.modify_orders([{"cloid": leg[0], "qty": float(old["qty"]), **leg[1],
                                               "ref": f"{r['request_id']}:back"}])
                restored = back[0]["outcome"] == ACCEPTED
            except ExecutionRefusal:
                restored = False
        oids = before | self._oids(self.ex.orders().get(prop["cloid"]) or {})
        if (parent_ok or child_ok) and any(f.get("oid") in oids for f in self._fills()):
            #: THE POSITION BRANCH, NEXT CYCLE: its stop for what filled, then this end (`_resting_ends`)
            end("a part filled during the change — the change is abandoned, the rest cancelled", now=False)
            t["modify_filled"] = True
            self._say(f"{ident}:modify-fill:{r['request_id']}", tn.alert(t["number"], prop["coin"], (
                "a part filled while the order was changed — the change is abandoned, the rest cancelled; what "
                "filled is kept and protected")), alert=True)
            return refuse("a part filled during the change — the change is abandoned, the rest cancelled")
        if parent_ok and child_ok:
            return self._modify_done(t, r["request_id"], limit, size, stop, target)
        if not parent_ok and not child_ok:
            return refuse(f"refused by {_where()}: {why or 'no reason given'}")
        if restored:
            return refuse(f"the {which} was refused by {_where()} ({why or 'no reason given'}) — the order is back as "
                          "it was")
        end(f"the {which} could not follow the change and the order could not go back", now=True)
        self._say(f"{ident}:modify-apart:{r['request_id']}", tn.alert(t["number"], prop["coin"], (
            f"the {which} could not follow the change and the order could not go back — the order is cancelled "
            "whole; place it again")), alert=True)
        return refuse(f"the {which} could not follow and the order could not go back — the order is cancelled; "
                      "place it again")

    def _modify_done(self, t, request_id, limit, size, stop, target) -> bool:
        prop = t["prop"]
        #: THE VOLATILITY THE CHANGE WAS SIZED WITH (framing 61 §5.1, S5), from its sent line; none before the rule
        sent = next((l for l in reversed(t["log"]) if l["event"] == "entry_modify_sent"
                     and l.get("request_id") == request_id), {})
        t["log"].append(self._note("entry_modified", intention_id=t["ident"], request_id=request_id,
                                   limit_px=str(limit), quantity=str(size), stop=str(stop), target=str(target),
                                   **({"vol_1d": sent["vol_1d"]} if "vol_1d" in sent else {})))
        if rt.is_recommendation(prop):
            recs.note(self.root, rt.rec_id_of(prop), {"kind": recs.ORDER_MODIFIED, "price": str(limit),
                                                      "stop": str(stop), "target": str(target),
                                                      "at_ms": self._now_ms()})
        return True

    def _modify_settle(self, t) -> None:
        """A CHANGE SENT WITHOUT AN ANSWER, READ ONCE RECONCILED: the executor's « modified » after the « modify » of
        THIS request (its ref), for the limit and its stop — made whole as an answered one (`_modify_outcome`); still
        pending, nothing."""
        done = {l.get("request_id") for l in t["log"] if l["event"] in ("entry_modified", "entry_modify_refused")}
        pending = [l for l in t["log"] if l["event"] == "entry_modify_sent" and l["request_id"] not in done]
        if not pending:
            return
        s_ = pending[-1]
        lines = self.ex.journal.read()
        asked = [(i, l["cloid"]) for i, l in enumerate(lines)
                 if l.get("event") == "modify" and l.get("ref") == s_["request_id"]]
        if not asked:
            #: NOTED SENT, NEVER JOURNALED (a stop between the two): the executor journals BEFORE the call — nothing
            #: left. Never sent again; said, a terminal answer
            t["log"].append(self._note("entry_modify_refused", intention_id=t["ident"], request_id=s_["request_id"],
                                       why="not sent — the trader stopped before sending it; change it again"))
            return
        outcome = {}
        for i, cloid in asked:
            got = next((l for l in lines[i + 1:] if l.get("event") == "modified" and l.get("cloid") == cloid), None)
            if got is None:
                return
            outcome[cloid] = got.get("outcome") == "accepted"
        parent = t["prop"]["cloid"]
        child = next((c for _i, c in asked if c != parent), None)
        before = {int(l["oid"]) for l in lines if l.get("cloid") == parent and l.get("event") in ("ack", "modified")
                  and l.get("oid") is not None} - {int(l["oid"]) for l in lines if l.get("event") == "modified"
                                                    and l.get("cloid") == parent and l.get("outcome") == "accepted"}
        plan, sealed = self._plan_of(t["prop"]), self._sealed(t)
        old = {"limit": D(str(sealed["limit_px"])), "qty": D(str(sealed["quantity"])),
               "trigger": tn.stop_price(D(str(plan["initial_stop"])), self._meta()[t["coin"]][0],
                                        short=tn.is_short(plan))}
        self._modify_outcome(t, s_, child, before,
                             [outcome.get(parent, False)] + ([outcome[child]] if child else []), "not applied",
                             D(s_["limit_px"]), D(s_["quantity"]), D(s_["stop"]), D(s_["target"]), old=old)

    def _entry_resting(self, t, entry, plan) -> "tuple | None":
        """A PREPARED ENTRY'S SUCCESSIVE FILLS (Mainnet readiness plan, M3, lot P2, D1): its fills are read again at each
        cycle and each growth is noted and said; THE END OF THE ENTRY — the order read terminal at the exchange (filled
        complete, cancelled, expired) — is written once, and only then is the entry declared: R and the initial risk
        frozen on the final average and quantity, never on the first fill."""
        fills = [f for f in self._fills() if f.get("oid") in self._oids(entry)]
        if not fills:
            return None
        size = sum(D(f["sz"]) for f in fills)
        avg = sum(D(f["px"]) * D(f["sz"]) for f in fills) / size
        at_ms = min(int(f["time"]) for f in fills)
        known = [l for l in t["log"] if l["event"] == "entry"]
        if not known or D(known[-1]["filled"]) != size:
            self._note("entry", intention_id=t["ident"], avg=str(avg), filled=str(size), fill_ms=at_ms)
            t["log"].append({"event": "entry", "avg": str(avg), "filled": str(size), "fill_ms": at_ms})
            #: EACH GROWTH SAID ON THE ONE MESSAGE (M3, lot P4): « Partly filled » until the whole size
            stage = "filled" if not known else f"filled:{len(known) + 1}"
            self._cycle(t["ident"], t["number"], t["coin"], stage, avg=avg, filled=size, fill_ms=at_ms)
        ended = entry["phase"] == RECONCILED or entry["closed"] is not None
        if ended and not any(l["event"] == "entry_end" for l in t["log"]):
            t["log"].append(self._note("entry_end", intention_id=t["ident"], avg=str(avg), filled=str(size),
                                       fill_ms=at_ms))
        if ended:
            self._once(f"{t['ident']}:declared", lambda: self._declare(t, plan, avg, size, at_ms))
        return avg, size, at_ms

    def _level(self, t, plan) -> D:
        #: A STOP MOVED ON THE PAGE, either way (swing trader experience mandate, lot 4): the last one set
        moved = [D(l["level"]) for l in t["log"] if l["event"] == "level" and l.get("set")]
        if moved:
            return moved[-1]
        levels = [D(l["level"]) for l in t["log"] if l["event"] == "level"]
        #: a SHORT's stop only ever comes DOWN
        return (min if tn.is_short(plan) else max)([D(plan["initial_stop"]), *levels])

    def _stops(self, t) -> list:
        """The trade's live stops, with their trigger price."""
        journal = self.ex.journal.read()
        trig = {l["cloid"]: l.get("trigger_px") for l in journal if l.get("event") == "stop"}
        #: THE STOP ATTACHED TO A PREPARED ENTRY IS NOT THE TRADER'S PROTECTION (Mainnet readiness plan, M3; review
        #: 2026-10-20): listed from the placing, it protects nothing before the parent's complete fill — and after it,
        #: that protection is still to prove (V8 – V9): a provisional exclusion, the trader's own stop protects
        return [dict(o, trigger_px=trig.get(c)) for c, o in self.ex.orders().items()
                if c in t["own"] and is_a_stop(o) and not o["closed"] and o.get("intent") != "attached_stop"
                and not o["undetermined"] and o["phase"] != RECONCILED]

    def _protect(self, t, net, level, szd, mark, *, short: bool = False, read=None) -> bool:
        """A stop sized to the position at the level, resting on Testnet. A
        stop that no longer fits (size changed, level raised) is REPLACED:
        the new one placed and accepted first, then the old one cancelled."""
        ident, number, coin = t["ident"], t["number"], t["coin"]
        want = tn.stop_price(level, szd, short=short)
        #: UNDER AN UNCERTAIN OUTCOME (framing 61 §5.1, S1), our stops as the fresh reading holds them
        live = self._stops(t) if read is None else read["live"]
        #: a stop fits when it protects at least as well: a long's not lower, a short's not higher — and, once a stop was
        #: moved on the page, only one AT the level asked: lowered as raised, the new placed and accepted first
        moved = any(l["event"] == "level" and l.get("set") for l in t["log"])
        fits = [o for o in live if abs(o["qty"] - abs(net)) <= _EPS and o["trigger_px"] is not None
                and ((abs(D(str(o["trigger_px"])) - D(str(want))) <= D("1e-12")) if moved else
                     (o["trigger_px"] <= want if short else o["trigger_px"] >= want))]
        if fits:
            for o in live:
                if o["cloid"] != fits[0]["cloid"]:
                    self._cancel(o["cloid"])
            self._drop_attached(t)
            return True
        #: A STOP OF OURS IN DOUBT, NOT ESTABLISHED BY THE READING (S1): the alert asks for a check; one placement at
        #: most per uncertain episode — never one more stop each cycle
        if read is not None and read["doubt"]:
            self._say(f"{ident}:protection_uncertain:{read['episode']}", tn.alert(number, coin, (
                "position protection uncertain — check the stops on Hyperliquid")), alert=True)
            if not read["may_place"]:
                return False
        k = 1 + sum(1 for l in self.ex.journal.read() if l.get("event") == "target"
                    and l.get("intent") == "protect" and l["cloid"] in t["own"])
        try:
            #: UNDER AN UNCERTAIN OUTCOME (S1), the stop sized by the exchange's fresh reading, never by the book
            res = self.ex.protect(coin=coin, boundary=number * PER_TRADE + k, trigger_px=want,
                                  **({"fresh": True} if read is not None else {}))
        except ExecutionRefusal as exc:
            res = {"outcome": "refused", "why": str(exc)}
        if res["outcome"] == "accepted":
            #: A STOP MOVED ON THE PAGE EDITS THE TRADE'S ONE MESSAGE (lot 4): a numbered stage of its own
            moves = sum(1 for l in t["log"] if l["event"] == "level" and l.get("set"))
            self._cycle(ident, number, coin, f"protected:{moves}" if moves else "protected", stop=want)
            for o in live:
                self._cancel(o["cloid"])
            self._drop_attached(t)
            return True
        #: THREE STATES, FULLY, PARTLY, NOT COVERED (framing 61 §5.1, S4): a live stop for less than the position held
        #: is no protection — said « partly protected », retried every cycle, never answered protected
        covered = sum(o["qty"] for o in live)
        if live and covered >= abs(net) - _EPS:
            self._say(f"{ident}:replace_failed", tn.alert(number, coin, (
                f"the stop could not be replaced at {want} ({res.get('why') or res['outcome']}); "
                f"the previous stop stays")), alert=True)
            return True
        if live:
            self._say(f"{ident}:partly:{tn.qty_text(covered)}:{tn.qty_text(abs(net))}", tn.alert(number, coin, (
                f"position partly protected — {tn.qty_text(covered)} of {tn.qty_text(abs(net))}: the stop at "
                f"{want} was not accepted ({res.get('why') or res['outcome']}); retrying")), alert=True)
        else:
            self._say(f"{ident}:unprotected", tn.alert(number, coin, (
                f"position NOT protected — the stop at {want} was not accepted "
                f"({res.get('why') or res['outcome']}); retrying")), alert=True)
        #: AFTER THE FLAT READING, ONE BUDGET (Codex adversarial review of S3): what the remainder reopened is closed by
        #: `_exit_again`, bounded — never also here, every cycle
        reopened = any(l["event"] == "flat" for l in t["log"])
        if not reopened and mark is not None and (mark >= level if short else mark <= level):
            #: THE STOP IS THE EXIT: crossed before a protection held for the whole position (S4), the
            #: position is closed reduce-only, sized by a fresh reading.
            try:
                self.ex.close_position(coin=coin, boundary=self._close_boundary(t))
                self._note("close", intention_id=ident, why="stop crossed before protection")
            except ExecutionRefusal as exc:
                log.error("close of %s refused: %s", ident, exc)
        return False

    def _drop_attached(self, t) -> None:
        """ONE STOP PER POSITION (Vincent's BTC #323, 2026-11-03: two stops of the whole position at one price): once the
        entry has ended and the trader's own stop rests, the stop attached to the entry is cancelled — beside a stop
        moved down on the page, the attached one, higher, would close the position first. Called only once the
        trader's stop is placed and accepted, or found fitting: the position is never left without a stop."""
        #: A STOP MOVED ON THE PAGE WHILE THE LIMIT STILL FILLS (manual trade mandate §0octies): the attached stop, at
        #: the former price, would wake at the entry's complete fill beside the moved one — cancelled as soon as the
        #: trader's own stop at the new price is accepted; until the entry ends it protects nothing (`_stops`), and
        #: each new fill is covered by the trader's own stop, resized on the position
        moved = any(l["event"] == "level" and l.get("set") for l in t["log"])
        if not moved and not any(l["event"] == "entry_end" for l in t["log"]):
            return
        for c, o in self.ex.orders().items():
            if (c in t["own"] and o.get("intent") == "attached_stop" and not o["closed"]
                    and o["phase"] != RECONCILED and o["oid"] is not None):
                self._cancel(c)

    @staticmethod
    def _remainder(orders) -> list:
        """THE ENTRY'S REMAINDER STILL ALIVE (Mainnet readiness plan, M3, lot P2): the opening order not reconciled,
        not closed, known to the exchange by its oid. An Ioc entry is reconciled at once: the immediate path has none."""
        return [c for c, o in orders.items() if o.get("intent") == "open" and o["closed"] is None
                and o["phase"] != RECONCILED and not o.get("neutralised") and o["oid"] is not None]

    def _cancel_remainder(self, orders) -> None:
        """AT ANY EXIT — the stop, Close, Reduce, a rule — the remainder is cancelled in the same cycle; the exit never
        waits for the cancel's answer, which proves nothing (`_cancel`): a remainder would fill after the exit."""
        for c in self._remainder(orders):
            self._cancel(c)

    def _cancel(self, cloid) -> None:
        """A cancellation is sent once a minute at most per order: its answer
        proves nothing, the reconciliation reads what became of the order."""
        sent = [l["at_ms"] for l in self._lines() if l["event"] == "cancel"
                and l.get("cloid") == cloid]
        if sent and self._now_ms() - max(sent) < 60_000:
            return
        self._note("cancel", cloid=cloid)
        try:
            self.ex.cancel_order(cloid)
        except ExecutionRefusal as exc:
            log.error("cancel of %s: %s", cloid, exc)

    def _once(self, key: str, record) -> None:
        """A write to the plan's fiche, done once per key, even across a
        restart: noted before it is done."""
        if any(l["event"] == "recorded" and l.get("key") == key for l in self._lines()):
            return
        self._note("recorded", key=key)
        record()

    def _target_sale(self, t, orders, filled, plan, szd) -> None:
        ident, number, coin = t["ident"], t["number"], t["coin"]
        if any(l["event"] == "target_sale_skipped" for l in t["log"]):
            return
        sales = [o for o in orders.values() if o.get("kind") == "take_profit"]
        if sales:
            touched = self._target_touched(t)
            if t["prop"].get("tif") == "Gtc":
                self._target_grow(t, sales, filled, plan, szd, touched=touched)
            return self._target_again(t, sales, plan, szd, touched=touched)
        share, why = tn.target_share(D(str(filled)), plan, szd)
        if share is None:
            self._note("target_sale_skipped", intention_id=ident, why=why)
            self._say(f"{ident}:target_sale", tn.target_sale_skipped(number, coin, why_text=why))
            return
        price = tn.target_price(self._target_plan(t, plan), szd)
        try:
            res = self.ex.take_profit(coin=coin, boundary=number * PER_TRADE + TARGET_K,
                                      qty=float(share), limit_px=price)
        except ExecutionRefusal as exc:
            res = {"outcome": "refused", "why": str(exc)}
        if res["outcome"] == "accepted":
            #: B'S TARGET IS ITS PRICE FROM THE FILL (M3): said as it rests, not the plan's at its cap
            self._cycle(ident, number, coin, "target_sale", target_qty=share, target_px=price,
                        **({"target": price} if t["prop"].get("send_after") else {}))
            return
        self._note("target_sale_skipped", intention_id=ident, why=res.get("why") or "")
        self._say(f"{ident}:target_sale", tn.alert(number, coin, (
            f"the planned sale at the Target {price} was NOT placed "
            f"({res.get('why') or res['outcome']}); the stop still covers the whole "
            f"position")), alert=True)

    def _target_touched(self, t) -> bool:
        """THE TARGET TOUCHED WHILE THE ENTRY STILL FILLS (framing 61 §5.5): a sale of the trade executed, even in part,
        before its prepared entry ended — written once, so a restart reads it: the remainder is then cancelled and the
        Target covers the whole remaining position at the same price. A sale executed after the entry ended is not."""
        if any(l["event"] == "target_touched" for l in t["log"]):
            return True
        if t["prop"].get("tif") != "Gtc":
            return False
        own = {c: o for c, o in self.ex.orders().items() if c in t["own"]}
        sold = set().union(*(self._oids(o) for o in own.values() if o.get("kind") == "take_profit" and o["filled"] > _EPS))
        if not sold:
            return False
        #: BY THE EXCHANGE'S CHRONOLOGY (Codex, 2026-11-14), not by the order the trader reads them: the sale and the
        #: entry's last fills may both come between two passes — a sale executed at or before the entry's last fill
        #: was executed while the entry still filled. AN ENTRY ENDED BY A CANCEL ends when its end is seen (`entry_end`'s
        #: instant: the cautious side — a sale placed again at the same Target is reduce-only, it opens nothing)
        end = next((l for l in t["log"] if l["event"] == "entry_end"), None)
        if end is not None:
            fills, entry = self._fills(), own[t["prop"]["cloid"]]
            first_sale = min((int(f["time"]) for f in fills if f.get("oid") in sold), default=None)
            whole = D(str(entry["filled"])) >= D(str(self._sealed(t)["quantity"])) - D(str(_EPS))
            ended_ms = max((int(f["time"]) for f in fills if f.get("oid") in self._oids(entry)),
                           default=-1) if whole else int(end["at_ms"])
            if first_sale is None or first_sale > ended_ms:
                return False
        t["log"].append(self._note("target_touched", intention_id=t["ident"]))
        return True

    def _target_grow(self, t, sales, filled, plan, szd, *, touched=False) -> None:
        """THE TARGET FOLLOWS A PREPARED ENTRY'S GROWTH (Mainnet readiness plan, M3, lot P2): when the quantity filled
        calls for a larger sale than the one resting, the one resting is cancelled and `_target_again` places the new
        one for the quantity held once none is read resting — never two Targets, as a Move Target; a growth is said
        on the trade's message, never as an alert. A sale executed, even in part, is never replaced — unless it executed
        while the entry still filled (`touched`, framing 61 §5.5): ONE sale then covers the whole position held."""
        live = [o for o in sales if not o["closed"] and o["phase"] != RECONCILED and o["oid"] is not None]
        if touched and live:
            held = self.ex.exposure().get(t["coin"], 0.0)
            if held is UNDETERMINED or (len(live) == 1 and D(str(live[0]["qty"])) - D(str(live[0]["filled"]))
                                        >= D(str(abs(held))) - D(str(_EPS))):
                return
            want = D(str(abs(held)))
        else:
            if not live or any(o["filled"] > _EPS for o in sales):
                return
            want, _why = tn.target_share(D(str(filled)), self._target_plan(t, plan), szd)
            if want is None or D(str(want)) <= max(D(str(o["qty"])) for o in live):
                return
        t["log"].append(self._note("target_grow", intention_id=t["ident"], qty=str(want)))
        for o in live:
            self._cancel(o["cloid"])

    def _target_again(self, t, sales, plan, szd, *, touched=False) -> None:
        """THE TARGET RECONCILED WITH HYPERLIQUID (swing trader experience mandate, lot 1a): placed again when no sale of
        the trade rests there — READ in `frontendOpenOrders` before anything is placed, never the journal's belief —,
        the position still open there, and no sale of the trade has executed, even in part — unless it executed while
        the entry still filled (`touched`, framing 61 §5.5); at most one, said by an alert. A read that fails places
        nothing: the stop protects meanwhile."""
        ident, number, coin = t["ident"], t["number"], t["coin"]
        if any(o["filled"] > _EPS for o in sales) and not touched:
            return                                          # executed: never placed again
        if any(o["oid"] is None and not o["closed"] for o in sales):
            return                                          # one not answered yet
        dex = mg.dex_of(coin)
        try:
            resting = [o for o in self.tx._info({"type": "frontendOpenOrders", "user": self.account,
                                                 **({"dex": dex} if dex else {})})
                       if o.get("coin") == coin and o.get("reduceOnly") and not o.get("isTrigger")]
            held = sum((abs(D(str(p["position"]["szi"]))) for p in
                        self.tx._info(mg.state_query(self.account, coin))["assetPositions"]
                        if p["position"]["coin"] == coin), D(0))
        except Exception as exc:                            # noqa: BLE001
            log.warning("target sale of %s not read: %s", ident, exc)
            return
        if resting or held <= 0:
            return
        #: NEVER ABOVE THE POSITION THE EXECUTOR KNOWS (Vincent's BTC #323, 2026-11-03): a fill landing between its
        #: journal and this read asked a Target the executor refused — an alert, the part filled without a Target until
        #: the order filled completely. The part it knows first; the next cycle's growth places the rest
        known = self.ex.exposure().get(coin, 0.0)
        if known is UNDETERMINED:
            return
        held = min(held, D(str(abs(known))))
        if held <= 0:
            return
        share, _why = tn.target_share(held, self._target_plan(t, plan), szd)
        if share is None:
            if touched:                                     # framing 61 §5.5, its written limit
                self._say(f"{ident}:target_minimum", tn.alert(number, coin, (
                    "Target not placed: under Hyperliquid's minimum · the stop stays")), alert=True)
            return
        price, k = tn.target_price(self._target_plan(t, plan), szd), len(sales)
        try:
            res = self.ex.take_profit(coin=coin, boundary=number * PER_TRADE + TARGET_K + k,
                                      qty=float(share), limit_px=price)
        except ExecutionRefusal as exc:
            res = {"outcome": "refused", "why": str(exc)}
        if res["outcome"] == "accepted":
            #: A SALE CANCELLED BY A GESTURE (Move Target, Reduce) IS PLACED AGAIN AS ASKED: no alert; one gone otherwise
            asked = sum(1 for l in t["log"] if l["event"] in ("target_level", "reduce_sent", "target_grow"))
            again = sum(1 for l in t["log"] if l["event"] == "target_sale_again")
            t["log"].append(self._note("target_sale_again", intention_id=ident, qty=str(share), px=str(price)))
            if again < asked:                               # a gesture's: the trade's one message edited
                self._cycle(ident, number, coin, f"target_sale:{again + 1}", target_qty=share, target_px=price,
                            target=price)
            if again >= asked:
                self._say(f"{ident}:target_again:{k}", tn.alert(number, coin, (
                    f"Target sale not resting · placed again for {tn.qty_text(share)} at {price}")), alert=True)
            return
        self._say(f"{ident}:target_again_failed:{k}", tn.alert(number, coin, (
            f"Target sale not resting · NOT placed again ({res.get('why') or res['outcome']}); the stop still "
            f"covers the whole position")), alert=True)

    def _funding(self, fills) -> "list | None":
        """Hyperliquid's `userFunding` rows from the trade's first fill on, page by page (500 at most each); any
        failed read: None — the net is then unknown, never the gross."""
        if not fills:
            return []
        start, rows = min(int(f["time"]) for f in fills), []
        try:
            while True:
                got = self.tx._info({"type": "userFunding", "user": self.account, "startTime": start})
                rows += got
                if len(got) < 500:
                    return rows
                start = max(int(x["time"]) for x in got) + 1
        except Exception as exc:                            # noqa: BLE001
            log.warning("funding not read: %s", exc)
            return None

    def _in_flight(self, t) -> bool:
        return any(o["closed"] is None and o["phase"] != RECONCILED
                   for c, o in self.ex.orders().items() if c in t["own"])

    def _exit_again(self, t, orders) -> None:
        """THE EXIT, AGAIN, OF WHAT THE REMAINDER REOPENED (framing 61 §5.1, S3): the remainder cancelled, the position
        closed reduce-only, sized by a fresh reading — one close in flight at most; its stop protects meanwhile."""
        self._cancel_remainder(orders)
        if any(o.get("intent") == "close" and o["closed"] is None and o["phase"] != RECONCILED
               for c, o in self.ex.orders().items() if c in t["own"]):
            return
        #: BOUNDED, AS EVERY CLOSE (S7): at most `MAX_CLOSE_ATTEMPTS` closes that LEFT — a thin market must never get
        #: one every cycle forever —, then said once; the stop keeps protecting what is left
        refused = {l.get("boundary") for l in t["log"] if l["event"] == "close_refused"}
        sent = [l for l in t["log"] if l["event"] == "close" and l.get("why") == REOPENED
                and l.get("boundary") not in refused]
        if len(sent) >= MAX_CLOSE_ATTEMPTS:
            net = self.ex.exposure().get(t["coin"], 0.0)
            left = "?" if net is UNDETERMINED else tn.qty_text(D(str(abs(net))))
            self._say(f"{t['ident']}:reopened_stalled", tn.alert(t["number"], t["coin"], (
                f"the position reopened after the exit is not closed after {MAX_CLOSE_ATTEMPTS} attempts — "
                f"{left} still held, under its stop; close it")), alert=True)
            return
        boundary = self._close_boundary(t)
        t["log"].append(self._note("close", intention_id=t["ident"], why=REOPENED, boundary=boundary))
        try:
            self.ex.close_position(coin=t["coin"], boundary=boundary)
        except ExecutionRefusal as exc:
            log.error("close of %s refused: %s", t["ident"], exc)
            if exc.outcome is None:                         # ours, before anything left: not an attempt
                t["log"].append(self._note("close_refused", intention_id=t["ident"], boundary=boundary,
                                           why=str(exc)[:200]))

    def _exit(self, t, orders, plan) -> None:
        """The position is flat on Testnet: cancel what is left, and once
        every order is confirmed, say the result from the fills — once. WHAT IS LEFT INCLUDES THE ENTRY'S REMAINDER
        (Mainnet readiness plan, M3, lot P2): an entry that rests outlives the position it opened, and would re-open
        one nobody protects; an Ioc entry is already reconciled here, so the immediate path sends nothing more."""
        #: ONE END CONDITION, THE STOP CANCELLED LAST (framing 61 §5.1, S3): the flat reading noted once — a position
        #: the remainder reopens after it is protected and exited again (`_manage_one`) —, the remainder cancelled
        #: first; the reduce-only orders only once the entry reads terminal, its fills reconciled with the flat reading
        if not any(l["event"] == "flat" for l in t["log"]):
            #: the orders that ENDED the trade, as the flat reading finds them filled — never a clock compared
            t["log"].append(self._note("flat", intention_id=t["ident"],
                                       ended_by=sorted(c for c, o in orders.items() if o["filled"] > _EPS)))
        self._cancel_remainder(orders)
        if any(o.get("intent") == "open" and o["closed"] is None and o["phase"] != RECONCILED
               for o in orders.values()):
            return                                          # the remainder alive: the stops stay
        for c, o in orders.items():
            if o["closed"] is None and o["phase"] != RECONCILED and o.get("reduce_only") \
                    and not o.get("neutralised") and o["oid"] is not None:
                self._cancel(c)
        if self._in_flight(t):
            return
        oids = {o["oid"] for o in orders.values() if o["oid"] is not None}
        fills = [f for f in self._fills() if f.get("oid") in oids]
        short = tn.is_short(plan)
        #: THE NET, AFTER THE FUNDING REALLY PAID (Vincent, 2026-10-14, « ok sur tout »): unread, unknown
        res = tn.net_result(fills, self._funding(fills), coin=t["coin"], stop=plan["initial_stop"], short=short)
        #: THE EXIT'S REASON IS THE ONE THAT ENDED THE TRADE (Codex adversarial review of S3): only the orders filled by
        #: the flat reading say it — a close pressed, a stop executing, on what the remainder reopened after it never do;
        #: their fills still count in the result
        flat = next((l for l in t["log"] if l["event"] == "flat"), None)
        if flat is not None and flat.get("ended_by") is not None:
            ro = {c: o for c, o in orders.items() if c in set(flat["ended_by"])}
        else:
            ro = orders
        yours = {l["cloid"] for l in t["log"] if l["event"] == "close_sent"}
        #: A CLOSE BY THE RULE AFTER THE FILL IS SAID BY ITS RULE (lot 6b), never « closed by you »
        ruled = {l["cloid"]: l["rule"] for l in t["log"] if l["event"] == "close_sent" and l.get("rule")}
        by_rule = [ruled[c] for c, o in ro.items() if c in ruled and o["filled"]]
        by_you = [o for c, o in ro.items() if c in yours and c not in ruled and o["filled"]]
        #: A CLOSE FOR ITS MARGIN IS SAID SO (review of #894: it read « stop crossed before protection »)
        margin_bounds = {int(l["boundary"]) for l in t["log"] if l["event"] == "close"
                         and str(l.get("why", "")).startswith("margin: ") and l.get("boundary") is not None}
        for_margin = [o for c, o in ro.items() if o.get("intent") == "close" and o["filled"] and c not in yours
                      and o.get("boundary") is not None and int(o["boundary"]) in margin_bounds]
        again = {int(l["boundary"]) for l in t["log"] if l["event"] == "close" and l.get("why") == REOPENED}
        closers = [o for c, o in ro.items() if o.get("intent") == "close" and o["filled"]
                   and c not in yours and o not in for_margin
                   and (o.get("boundary") is None or int(o["boundary"]) not in again)]
        stops = [o for o in ro.values() if is_a_stop(o) and o["filled"]]
        #: THE TARGET SALE IS THE EXIT (Vincent, 2026-10-07: « tout vendre à la Target »)
        sold_at_target = [o for o in ro.values() if o.get("kind") == "take_profit" and o["filled"]]
        margin_why = next((str(l.get("why", "")) for l in reversed(t["log"]) if l["event"] == "close"
                           and str(l.get("why", "")).startswith("margin: ")), "")
        reason = ("closed by you" if by_you else by_rule[-1] if by_rule else
                  ("cross margin" if "cross margin" in margin_why else "liquidation too close") if for_margin else
                  "stop crossed before protection" if closers else
                  "target" if sold_at_target and not stops else
                  "trailing stop" if (self._level(t, plan) < D(plan["initial_stop"]) if short
                                      else self._level(t, plan) > D(plan["initial_stop"])) and stops
                  else "stop")
        if not self._cycle_said(t["ident"], t["number"], t["coin"], "closed", reason=reason,
                                **{k: res.get(k) for k in ("pnl_usd", "r", "fees_usd", "bought", "sold",
                                                           "avg_entry", "avg_exit", "net_usd", "r_net",
                                                           "funding_usd")}):
            self._say(f"{t['ident']}:exit", tn.exited(t["number"], t["coin"], reason=reason,
                                                      res=res, page=tn.page_of(t["prop"])))
        #: THE TARGET SALE IS PART OF THE EXIT (a third was declared apart until 2026-10-07)
        declared = any(l["event"] == "recorded" and l.get("key") == f"{t['ident']}:target_sale"
                       for l in self._lines())
        exit_fills = [f for f in fills if f["side"] == ("B" if short else "A")
                      and not (declared and f.get("oid") in {o["oid"] for o in orders.values()
                                                             if o.get("kind") == "take_profit"})]
        if exit_fills:
            size = sum(D(f["sz"]) for f in exit_fills)
            avg = sum(D(f["px"]) * D(f["sz"]) for f in exit_fills) / size
            at = max(int(f["time"]) for f in exit_fills)
            self._once(f"{t['ident']}:exit_sale", lambda: self._declare_sale(t, avg, size, at))
        self._note("closed", intention_id=t["ident"], outcome=reason,
                   pnl_usd=str(res["pnl_usd"]), r=None if res["r"] is None else str(res["r"]),
                   **{k: None if res[k] is None else str(res[k]) for k in ("funding_usd", "net_usd", "r_net")})
        self._closing.pop(t["ident"], None)

    # -- close position, asked on the web ------------------------------------------------

    def _requests(self) -> list:
        got = registry.read(self.approval / CLOSES)
        if got["verdict"] == registry.ABSENT:
            return []
        if got["verdict"] != registry.INTACT:
            log.error("close requests %s: %s", got["verdict"], got.get("why"))
            return []
        return [l for l in got["lines"] if l.get("event") == "close_requested"]

    def _position_requests(self) -> list:
        """The gestures asked on the page (`moves.REQUESTS`); unreadable: none, said in the log."""
        got = registry.read(self.approval / mv.REQUESTS)
        if got["verdict"] == registry.ABSENT:
            return []
        if got["verdict"] != registry.INTACT:
            log.error("position requests %s: %s", got["verdict"], got.get("why"))
            return []
        return list(got["lines"])

    def _moves(self, t, plan, net, mark) -> None:
        """MOVE STOP, each request noted once (swing trader experience mandate §1, lot 4): checked again here — its side
        of the price now, the loss from the entry within the risk per trade — then set as the trade's level (the stop
        is replaced by `_protect`: the new placed and accepted first), or refused with its reason. The R stays on the
        initial stop."""
        seen = {l.get("request_id") for l in t["log"] if l["event"] in (
            "level", "stop_move_refused", "target_level", "target_move_refused", "reduce_sent", "reduce_refused")}
        entry = next((D(l["avg"]) for l in reversed(t["log"]) if l["event"] == "entry"), None)
        for r in self._position_requests():
            if r.get("intention_id") != t["ident"] or r.get("request_id") in seen:
                continue
            if r.get("event") == mv.TARGET_MOVE:
                self._target_move(t, plan, r, mark)
                continue
            if r.get("event") == mv.REDUCE:
                self._reduce(t, plan, r)
                continue
            if r.get("event") != mv.STOP_MOVE:
                continue
            new = D(str(r["stop"]))
            budget = self._risk_used(t, plan)
            why = None if entry is not None else "the entry is not read yet"
            why = why or (None if budget is not None else "the risk per trade the order used is not read")
            #: A PART FILLED (M3, lot P4): the rest may still fill at the moved stop — bounded on the whole sealed
            #: quantity at the worst of the average and the limit, never on what is held alone
            qty, at = abs(net), entry
            if t["prop"].get("tif") == "Gtc" and entry is not None \
                    and not any(l["event"] == "entry_end" for l in t["log"]):
                limit = D(str(t["prop"]["limit_px"]))
                qty, at = D(str(t["prop"]["quantity"])), (min if tn.is_short(plan) else max)(entry, limit)
            why = why or mv.stop_refusal(short=tn.is_short(plan), qty=qty, entry=at, new=new, mark=mark,
                                         max_loss=budget)
            if why:
                t["log"].append(self._note("stop_move_refused", intention_id=t["ident"], request_id=r["request_id"],
                                           why=why))
                continue
            t["log"].append(self._note("level", intention_id=t["ident"], level=str(new), set=True,
                                       request_id=r["request_id"]))

    def _sales_resting(self, t) -> list:
        """The trade's sales at the Target the journal holds live — to cancel before a new one is placed."""
        return [c for c, o in self.ex.orders().items() if c in t["own"] and o.get("kind") == "take_profit"
                and not o["closed"] and o["phase"] != RECONCILED]

    def _target_move(self, t, plan, r, mark) -> None:
        """MOVE TARGET (lot 4, D2): checked again — on its side of the price now —, then the trade's Target: the sale
        resting is cancelled, and the new one placed only once none is read resting on Hyperliquid (`_target_again`):
        never two Targets; the stop protects meanwhile."""
        why = mv.target_refusal(short=tn.is_short(plan), new=r["target"], mark=mark)
        if why:
            t["log"].append(self._note("target_move_refused", intention_id=t["ident"], request_id=r["request_id"],
                                       why=why))
            return
        t["log"].append(self._note("target_level", intention_id=t["ident"], target=str(r["target"]),
                                   request_id=r["request_id"]))
        for c in self._sales_resting(t):
            self._cancel(c)

    def _reduce(self, t, plan, r) -> None:
        """REDUCE BY QUARTERS (lot 4, D2): a reduce-only sale of the part asked, sized on a fresh reading; then the stop
        is resized by `_protect` (the new first) and the Target sale placed again for the rest once the former is
        read gone (`_target_again`)."""
        if str(r.get("fraction")) not in mv.FRACTIONS:
            t["log"].append(self._note("reduce_refused", intention_id=t["ident"], request_id=r["request_id"],
                                       why="a reduce is by quarters"))
            return
        self._cancel_remainder({c: o for c, o in self.ex.orders().items() if c in t["own"]})
        used = [int(l["boundary"]) for l in t["log"] if l["event"] == "reduce_sent"]
        boundary = t["number"] * PER_TRADE + REDUCE_K + len(used) + 1
        t["log"].append(self._note("reduce_sent", intention_id=t["ident"], request_id=r["request_id"],
                                   boundary=boundary, fraction=str(r["fraction"])))
        try:
            self.ex.reduce_position(coin=t["coin"], boundary=boundary, fraction=r["fraction"],
                                    sz_decimals=self._meta()[t["coin"]][0])
        except ExecutionRefusal as exc:
            log.error("reduce of %s refused: %s", t["ident"], exc)
            return
        for c in self._sales_resting(t):
            self._cancel(c)

    def _target_plan(self, t, plan) -> dict:
        """The plan with the Target moved on the page, if it was (lot 4). B'S TARGET IS ITS R MULTIPLE FROM THE FILL
        (Mainnet readiness plan, M3): sealed as a rule (« 2 R »), its price is read on the entry's average, never on
        the cap its authorisation was confirmed at."""
        moved = [l for l in t["log"] if l["event"] == "target_level"]
        if moved:
            return dict(plan, target=dict(plan.get("target") or {}, price=moved[-1]["target"]))
        target, entry = plan.get("target") or {}, next((l for l in reversed(t["log"]) if l["event"] == "entry"), None)
        r = re.fullmatch(r"(\d+(?:\.\d+)?) R", str(target.get("kind", "")))
        if t["prop"].get("send_after") and t["prop"].get("tif") == "Ioc" and r and entry is not None:
            avg, stop = D(entry["avg"]), D(plan["initial_stop"])
            price = avg + D(r.group(1)) * (avg - stop) if not tn.is_short(plan) else avg - D(r.group(1)) * (stop - avg)
            return dict(plan, target=dict(target, price=str(price)))
        return plan

    def _risk_used(self, t, plan) -> "D | None":
        """THE RISK PER TRADE THE ORDER USED (swing trader experience mandate §1): its confirmed quote's budget, else the
        plan's; None when neither is read — never a guess."""
        from . import quotes
        q = quotes.last(self.approval, t["ident"], quotes.CONFIRMED) or {}
        got = q.get("risk_budget_usd") or (plan.get("risk_budget") or {}).get("usd")
        return None if got is None else D(str(got))

    def _close_asked_now(self) -> bool:
        """A request written since the last look: the trade is managed at once."""
        try:
            size = (self.approval / CLOSES).stat().st_size
        except OSError:
            return False
        new, self._closes_seen = size != self._closes_seen, size
        return new

    def _close_asked(self, t, plan=None) -> bool:
        """Each request for this trade noted once, before anything is sent for
        it; True once a close was asked — on the web, or by the RULE AFTER THE
        FILL the approved proposal says (lot 6b): its request is the trader's
        own, noted once with its rule, and closes by the same path."""
        known = {l.get("request_id") for l in t["log"] if l["event"] == "close_requested"}
        why = self._rule_due(t, plan)
        if why and f"{t['ident']}:{why}" not in known:
            t["log"].append(self._note("close_requested", intention_id=t["ident"],
                                       request_id=f"{t['ident']}:{why}", rule=why))
            known.add(f"{t['ident']}:{why}")
            #: THE THESIS INVALID, SAID — after the close is asked, never before: the close never depends on it
            if why == "thesis exit":
                self._thesis_said(t, plan)
        for r in self._requests():
            if r.get("intention_id") == t["ident"] and r.get("request_id") not in known:
                line = self._note("close_requested", intention_id=t["ident"],
                                  request_id=r["request_id"])
                t["log"].append(line)
                known.add(r["request_id"])
        return bool(known)

    def _thesis_said(self, t, plan) -> None:
        """« THESIS INVALID » (swing trader experience mandate §2, lot 5): the engine's event said by the trader's alert
        channel — the close of its unit, its value, the level, its hour — once, as the close is ASKED: « closing », never
        « closed » (independent review, 2026-10-18) — the trade's message says Closed once the position reads flat, the
        alert « not complete » when it does not; a send that fails is retried by `_say`, the close goes on without it."""
        from openinterests.research.paper.model import local_time
        rule = plan.get("exit_rule") or {}
        mine = [e for e in plan.get("exit_events") or () if e.get("intention_id") in (None, t["ident"])]
        if not mine:
            return
        e = max(mine, key=lambda x: int(x["close_ms"]))
        word = "<" if rule.get("side") == "below" else ">"
        unit = {"4h": "4H", "1h": "1H"}.get(e.get("timeframe"), e.get("timeframe") or "")
        self._say(f"{t['ident']}:thesis_invalid", tn.alert(t["number"], t["coin"], (
            f"Thesis invalid · {unit} close {e['close']} {word} {rule.get('name', 'the level')} {e['level']} · "
            f"{local_time(int(e['close_ms']) // 1000)} · closing the position")), alert=True)

    def _rule_due(self, t, plan) -> "str | None":
        """THE RULE AFTER THE FILL (swing product mandate, lot 6b): « time exit » or
        « thesis exit » when the rule the recommendation carries asks to close now —
        never for a hold, a plan without a rule, or a rule its sealed proposal does not
        say (a trade approved before it); never before the entry's fill is read."""
        entry = next((l for l in reversed(t["log"]) if l["event"] == "entry"), None)
        if not plan or entry is None or not plan.get("exit_rule"):
            return None
        return xr.due(plan["exit_rule"], proposal_text=t["prop"].get("expected_return"),
                      fill_ms=int(entry["fill_ms"]), now_ms=self._now_ms(),
                      events=plan.get("exit_events") or (), intention=t["ident"])

    def _rule_stalled(self, t, rule, left) -> str:
        """A RULE'S CLOSE NOT COMPLETE, SAID AS IT IS (lot 6b, revision 3, Vincent 2026-10-14): the quantity still
        open, its stop as Testnet holds it now — price and quantity covered, or none — and a human check. Its
        request is the trader's own, noted once: after its attempts nothing more is sent, so nothing promises a
        retry."""
        coin = t["coin"]
        #: THE STOP AS TESTNET HOLDS IT NOW — read, never the journal's belief; unread: said so
        try:
            resting = [o for o in self.tx._info({"type": "frontendOpenOrders", "user": self.account})
                       if o.get("coin") == coin and o.get("reduceOnly") and o.get("isTrigger")]
        except Exception:                                   # noqa: BLE001
            resting = None
        if resting is None:
            stop = "stop not read"
        elif resting:
            o = max(resting, key=lambda x: D(str(x["sz"])))
            covered = D(str(o["sz"]))
            stop = (f"stop {tn.qty_text(D(str(o['triggerPx'])))} resting for {tn.qty_text(covered)}"
                    + (" ✓" if covered >= left else " only"))
        else:
            stop = "NO stop resting"
        return f"{rule} not complete · {tn.qty_text(left)} {coin} still open · {stop} · check it yourself"

    def _close_boundary(self, t) -> int:
        """A close's own boundary in the trade's range, never one used before."""
        base = t["number"] * PER_TRADE + CLOSE_K
        used = [int(l["boundary"]) - base for l in self.ex.journal.read()
                if l.get("event") == "target" and l.get("intent") == "close"
                and int(l.get("boundary", -1)) // PER_TRADE == t["number"]]
        used += [int(l["boundary"]) - base for l in t["log"] if l["event"] == "close_sent"]
        #: EVERY ATTEMPT RECORDED KEEPS ITS OWN BOUNDARY (Codex adversarial review of S3, second pass): a close refused
        #: before sending was handed out again, and the send under it was excused from the budget with the refusal
        used += [int(l["boundary"]) - base for l in t["log"] if l["event"] == "close" and l.get("boundary") is not None
                 and int(l["boundary"]) // PER_TRADE == t["number"]]
        return base + 1 + max([0, *used])

    @staticmethod
    def _close_tries(t) -> int:
        """The closes that LEFT since the last request: those refused by us before sending are not counted (S7)."""
        refused = {l.get("boundary") for l in t["log"] if l["event"] == "close_refused"}
        lines = [l for l in t["log"] if l["event"] in ("close_requested", "close_sent")]
        last = max(i for i, l in enumerate(lines) if l["event"] == "close_requested")
        return sum(1 for l in lines[last + 1:] if l["event"] == "close_sent" and l.get("boundary") not in refused)

    def _close(self, t, orders, net, plan, szd, mark) -> bool:
        """One step of the close asked: True when this cycle's management is
        done; False when the position reads flat (the exit follows, as for
        any other) or when the outcome is unknown (its alert follows)."""
        ident, number, coin = t["ident"], t["number"], t["coin"]
        if net is not UNDETERMINED and abs(net) <= _EPS:
            return False
        if net is not UNDETERMINED:
            #: THE REST STAYS PROTECTED: the stop is resized to what is left — judged on the trade's side, as the
            #: main path does (2026-10-14: a Short's remainder was rounded, compared and checked as a Long's)
            self._protect(t, net, self._level(t, plan), szd, mark, short=tn.is_short(plan))
        self._cancel_remainder(orders)
        tries = self._close_tries(t)
        in_flight = any(o.get("intent") == "close" and o["closed"] is None
                        and o["phase"] != RECONCILED for o in orders.values())
        if not in_flight and tries < MAX_CLOSE_ATTEMPTS:
            boundary = self._close_boundary(t)
            rule = [l.get("rule") for l in t["log"] if l["event"] == "close_requested"][-1]
            line = self._note("close_sent", intention_id=ident, boundary=boundary,
                              cloid=client_id(self.ex.candidate, coin, boundary, "close"),
                              **({"rule": rule} if rule else {}))
            t["log"].append(line)
            try:
                self.ex.close_position(coin=coin, boundary=boundary)
            except ExecutionRefusal as exc:
                log.error("close of %s: %s", ident, exc)
                #: A CLOSE REFUSED BEFORE ANYTHING LEFT IS NOT AN ATTEMPT (framing 61 §5.1, S7; as the margin close,
                #: review of #894): no exchange outcome means ours — an exchange's answer, even unknown, counts
                if exc.outcome is None:
                    t["log"].append(self._note("close_refused", intention_id=ident, boundary=boundary,
                                               why=str(exc)[:200]))
            tries = self._close_tries(t)
        now = self.ex.exposure().get(coin, 0.0)
        last = [l for l in t["log"] if l["event"] == "close_requested"][-1]
        #: WHAT THE PAGE SAYS OF IT (swing trader experience mandate, lot 1b): the rule closing it, if one does — its
        #: Close button then gone —, and the stop kept on the rest as a PRICE
        self._closing[ident] = {"request_id": last["request_id"], **({"rule": last["rule"]} if last.get("rule") else {}),
                                "stop": str(tn.stop_price(self._level(t, plan), szd, short=tn.is_short(plan)))}
        if now is UNDETERMINED or net is UNDETERMINED:
            self._closing[ident].update(state="unknown")
            return False
        #: A SHORT HELD IS NEGATIVE (framing 61 §5.1, S6): flat is judged in absolute value, never « now <= 0 »
        if abs(now) <= _EPS:
            self._closing[ident].update(state="closing")
            return True
        mine = {l["cloid"] for l in t["log"] if l["event"] == "close_sent"}
        sold = any(o["filled"] > _EPS for c, o in self.ex.orders().items() if c in mine)
        left = tn.qty_text(D(str(abs(now))))
        if tries >= MAX_CLOSE_ATTEMPTS and not any(
                o.get("intent") == "close" and o["closed"] is None and o["phase"] != RECONCILED
                for c, o in self.ex.orders().items() if c in mine):
            self._closing[ident].update(state="stalled", left=left)
            asked = sum(1 for l in t["log"] if l["event"] == "close_requested")
            rule = [l.get("rule") for l in t["log"] if l["event"] == "close_requested"][-1]
            self._say(f"{ident}:close_stalled:{asked}", tn.alert(number, coin, (
                self._rule_stalled(t, rule, D(str(abs(now))))) if rule else (
                f"the close is not complete after {MAX_CLOSE_ATTEMPTS} attempts — {left} still "
                f"held, under its stop; press Close position again")), alert=True)
        else:
            self._closing[ident].update(state="partly" if sold else "closing", left=left)
        return True

    # -- the plan's fiche: the execution and its sales, as Testnet filled them -------------

    def _declare(self, t, plan, avg, size, at_ms) -> None:
        from openinterests.specialists import momentum_admin as admin
        stop = D(plan["initial_stop"])
        risk = (abs(avg - stop) * size).quantize(D("0.01"))
        if rt.is_recommendation(t["prop"]):
            #: A RECOMMENDATION'S FILL, appended to its events — its record is never rewritten here
            recs.note(self.root, t["plan_id"], {"kind": "filled", "intention_id": t["ident"], "at_ms": at_ms,
                                                "entry_price": str(avg.quantize(D("0.00000001")).normalize()),
                                                "size": tn.qty_text(size), "risk_taken_usd": str(risk),
                                                "venue": tn.venue()})
            return
        #: AT CONFIRM, NO CROSSING OF THE ENTRY LEVEL IS REQUIRED (Vincent,
        #: 2026-10-02), and the approval exists by construction: neither is
        #: off-plan for an order this trader sent.
        off = [w for w in admin.off_plan(plan, avg, at_ms)
               if w not in (rec.OFF_PLAN[3], rec.OFF_PLAN[4])]
        values = {"at_ms": at_ms, "entry_price": str(avg.quantize(D("0.00000001")).normalize()),
                  "size": tn.qty_text(size), "venue": tn.venue(), "off_plan": off,
                  "risk_taken_usd": str(risk),
                  #: A SHARE OF THE ALLOCATED CAPITAL the order was sized on (Vincent, 2026-10-13); an order sent
                  #: before the profile carried none: its own reference capital, as it was sized then
                  "risk_taken_pct": str((risk / self._allocated_of(t["ident"], plan) * 100)
                                        .quantize(D("0.01")))}
        try:
            admin.declare(self.store, t["plan_id"], values, now_ms=self._now_ms())
        except Exception as exc:                            # noqa: BLE001
            log.error("declaration of %s not recorded: %s", t["plan_id"], exc)

    def _allocated_of(self, ident, plan) -> D:
        sent = next((l for l in reversed(self._lines()) if l["event"] == "sent" and l.get("intention_id") == ident),
                    None)
        return D(str((sent or {}).get("allocated_usd") or plan["reference_capital_usd"]))

    def _declare_sale(self, t, avg, size, at_ms) -> None:
        from openinterests.specialists import momentum_admin as admin
        if rt.is_recommendation(t["prop"]):
            recs.note(self.root, t["plan_id"], {"kind": "exit", "intention_id": t["ident"], "at_ms": at_ms,
                                                "price": str(avg.quantize(D("0.00000001")).normalize()),
                                                "size": tn.qty_text(size)})
            return
        try:
            fiche = self.store.load(t["plan_id"])
            size = min(size, admin.held(fiche))
            if size > 0:
                admin.declare_sale(self.store, t["plan_id"], {
                    "at_ms": at_ms, "price": str(avg.quantize(D("0.00000001")).normalize()),
                    "size": tn.qty_text(size)}, now_ms=self._now_ms())
        except Exception as exc:                            # noqa: BLE001
            log.error("sale of %s not recorded: %s", t["plan_id"], exc)

    # -- the state others read -------------------------------------------------------------

    def _write_state(self) -> None:
        busy = {}
        for t in self._trades():
            #: THE RULE NAMED (Vincent, 2026-10-14): the page's status and Telegram's « Not executable now » read it
            busy[t["coin"]] = f"{tn.ONE_PER_MARKET} · #{t['number']} open on {t['coin']}"
        try:
            for coin, net in self.ex.exposure().items():
                if net is UNDETERMINED:
                    busy[coin] = f"an order outcome on {coin} is not confirmed yet"
        except ExecutionRefusal:
            pass
        state = {"at_ms": self._now_ms(), "open": self.opened, "why": self.why_closed,
                 "account": self.account, "busy": busy, "closing": self._closing}
        tmp = self.p["state"].with_name(STATE + ".tmp")
        tmp.write_text(json.dumps(state, sort_keys=True) + "\n")
        os.replace(tmp, self.p["state"])

    def close(self) -> None:
        self.log.close()


#: A MANUAL TRADE CANCELLED, or gone: the one reason its order is not sent, not confirmed, or cancelled while resting
MANUAL_CANCELLED = "this manual trade was cancelled"


def admissible(root, plan: dict) -> "str | None":
    """WHY NO ORDER FOR THIS PLAN, OR NONE — ONE RULE, TWO BRANCHES (manual trade process mandate §1.1), read at the
    three points: the send, the approval service before Confirm, and the end of a limit resting. A recommendation: its
    version in service (`activations.not_in_service`, unchanged, the same words). A manual trade: while its record
    exists and is not revoked — no entry in the activation register, no version."""
    if plan.get("origin") == recs.MANUAL:
        rid = str(plan.get("plan_id") or "")
        try:
            m = json.loads((recs.manual_dir(root) / f"{rid}.json").read_text())
        except (OSError, ValueError):
            m = None                                    # gone, or unread: never admissible
        ours = isinstance(m, dict) and m.get("origin") == recs.MANUAL and m.get("id") == rid
        return None if ours and not recs.revoked(root, rid) else MANUAL_CANCELLED
    return activations.not_in_service(root, strategy_of(plan))


def strategy_of(plan: dict) -> dict:
    """The strategy and the version a plan was made by: a recommendation's record names them; a Momentum plan's
    fiche was made by Momentum's own engine, which ran the strategies' version `record.IN_SERVICE_VERSION` (its
    `version` field is the plan's rules format, not a strategy version). Neither: nothing — and no order."""
    if "strategy" in plan:
        return plan["strategy"]
    if plan.get("specialist") == rec.SPECIALIST:
        return {"id": rec.SPECIALIST, "version": rec.IN_SERVICE_VERSION}
    return None


def plan_of(root, store, prop, now_ms: int, *, at_send: bool = False) -> dict:
    """The plan the circuit reads — the trader at the send, the approval service when it quotes (shown =
    sent, 2026-10-12): a Momentum plan's fiche, or a recommendation's plan view built from its record and
    events. AT THE SEND, a recommendation's base is RE-READ AND DATED (mandate §3.3), and the order's risk
    is READ FROM THE PROFILE (Vincent, 2026-10-12): none set, no figures and no order."""
    plan = _plan_of(root, store, prop, now_ms, at_send=at_send)
    if not at_send:
        return plan
    from . import profile
    plan = profile.attach(root, plan)
    if plan.get("risk_unset"):
        raise BaseUnread(plan["risk_unset"])
    return plan


def _plan_of(root, store, prop, now_ms: int, *, at_send: bool) -> dict:
    if not rt.is_recommendation(prop):
        return store.load(l4.plan_id_of(prop))
    rid = rt.rec_id_of(prop)
    r = json.loads(recs.path_of(root, rid).read_text())    # a wait (M3) is read where it is kept
    if r.get("schema") != recs.SCHEMA:
        raise ValueError(f"{rid} is not a recommendation record")
    events = recs.events_of(root, rid)
    if not prop.get("tif"):
        #: AN ORDER AT ONCE IS MARKET (Builder cadrage 42, § 5: « Approve Market » on its card): a limit chosen on the
        #: page and not proposed never sets its plan
        events = [e for e in events if e.get("kind") != recs.ENTRY_CHOICE]
    plan = recs.as_plan(r, now_ms, events, attempt=prop["intention_id"])
    if at_send:
        #: THE PROFILE'S ALLOCATED CAPITAL, the one capital (Vincent, 2026-10-19; Mainnet readiness plan, M1b)
        from . import profile
        cap = profile.allocated(root)
        if not cap:
            #: A MANUAL TRADE IS SIZED WITHOUT ONE (R6 §2.2, Vincent 2026-11-10): no value cap, no base read
            if plan.get("origin") == profile.MANUAL:
                return plan
            raise BaseUnread(profile.NOT_ALLOCATED)
        #: DATED, or no order (review before the Testnet GO, 2026-10-10): a figure Vincent sets, not a market
        #: reading — no age limit is set (his decision to make); undated, or dated after now, is refused
        set_ms = _iso_ms(cap.get("set_at"))
        if set_ms is None:
            raise BaseUnread("the allocated capital is undated")
        if set_ms > now_ms:
            raise BaseUnread("the allocated capital is dated in the future")
        plan["reference_capital_usd"] = cap["amount"]
        plan["base_read"] = {"amount": cap["amount"], "set_at": cap["set_at"], "read_ms": now_ms}
    return plan


def _positive(value) -> "float | None":
    """A size or a price as Hyperliquid writes it (a decimal string), finite and positive — anything else None."""
    if isinstance(value, bool) or not isinstance(value, (str, int, float)):
        return None
    try:
        number = D(str(value))
    except ArithmeticError:
        return None
    return float(number) if number.is_finite() and number > 0 else None


def _iso_ms(text) -> "int | None":
    from datetime import datetime
    try:
        return int(datetime.fromisoformat(str(text).replace("Z", "+00:00")).timestamp() * 1000)
    except (TypeError, ValueError):
        return None


class BaseUnread(Exception):
    """A recommendation's size base cannot be read at the send: no order."""


def _is_order(proposee) -> bool:
    """A Testnet order of the common circuit: a Momentum plan's, or a recommendation's."""
    from . import network
    return tn.is_testnet(proposee) or (rt.is_recommendation(proposee) and proposee.get("network") == network.current())


def journal_for(root) -> Journal:
    return Journal(paths(root)["journal"])
