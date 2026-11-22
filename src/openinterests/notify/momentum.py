"""THE NOTIFIER — Momentum Breakout Swing's plans in the existing Telegram
approval flow (mandate §7, §11; step 4). One run, every minute.

It is to Momentum Breakout what the pilot is to a specialist: the ONE
writer of its proposals in `intentions.jsonl` (under its own key,
`paper:momentum-breakout-swing`), never of `decisions.jsonl`, which stays
the approval service's. The buttons, the 60-second confirmation and the
decision records are the production ones; the service renders these cards
through `machine/l4/rendering.py`, which dispatches to `telegram.py`.

ONE RUN, IN ORDER
-----------------
1. PROPOSE. An active plan still pending and never sent is proposed only
   once the reference follow has actually taken it (`record.followed`):
   no plan is diffused before its follow works. A plan the follow has not
   taken 60 seconds after its entry is never sent (`not_sent`). A scan
   with plans sends ONE list — the plans one can act on, each with the same
   comparable indicators and no score — once none of its plans still waits
   for the follow; a scan without a plan sends nothing, its candidates stay
   on the Screener. Its plans are
   proposed ON that list, whose buttons open each card on demand (the
   approval service sends it, `machine/l4/cards.py`). No card is pushed.
   A proposal already in the registry for a plan (an interrupted run) is
   adopted, never sent twice.
2. DECIDE. `approuvée` / `refusée` in `decisions.jsonl` become the plan's
   decision; an approved intention is closed like the pilot's (consumed,
   then `non_envoyée`: no order transport exists); a proposal past its
   deadline without a decision expires, and its card, if opened, says so.
   Each recent list is then edited to say its plans' states, with a button
   only for a plan still to decide.
2b. DECIDE AGAIN (Vincent, 2026-10-05, frozen UX D4a). A plan rejected, or
   approved but never executed (nothing filled), still valid, whose page
   asked it (`again-requests.jsonl`, one press), is proposed anew under a
   NEW number on the same list, its decision pending again: a decision is
   never rewritten, an identifier never reused. A run cut after the
   proposal adopts it, never proposes twice.
2c. TRADE AGAIN (Vincent, 2026-10-05, frozen UX D4b): a trade closed by hand
   (« closed by you ») while its plan is still valid moves to the plan's
   history (`trades`), its execution starts anew, and the plan is proposed
   under a NEW number on the same list — one trade at most per market, as
   many as the plan's validity allows. A stop, a trailing stop or the Target
   ends the plan: nothing is proposed. A run cut after the proposal adopts it.
3. NOTIFY A TAKEN TRADE. For a plan whose execution was declared, +2R and
   the outcome are sent once each; a trailing raise sends nothing; a plan
   not taken sends nothing.

The registry lock is shared with the pilot: when it is held, this run
writes nothing and the next run retries — nothing is lost.
"""
from __future__ import annotations

import hashlib
import json
import logging
import os
import time
from pathlib import Path

from openinterests.execution.execution import ExecutionRefusal
from openinterests.execution.l4 import registry
from openinterests.execution.l4.cards import CARTES, cartes_ouvertes
from openinterests.execution.l4.consumable import juger
from openinterests.execution.l4.consumption import Consumer
from openinterests.execution.l4.expiry import Expirer
from openinterests.execution.l4.lifecycle import VIVANTE, fin_locale
from openinterests.execution.l4.local_issue import IssueWriter
from openinterests.execution.l4.proposal import Proposer, _nonce
from openinterests.execution.l4.recording import HaltingWriter
from openinterests.simulation.model import parse_utc, signal_number, utc
from openinterests.ideas import facts as why
from openinterests.execution import plan_intention as l4
from openinterests.orders import record as rec
from openinterests.notify import momentum_texts as tg
from openinterests.execution import testnet as tn
from openinterests.execution import trader

log = logging.getLogger(__name__)

INTENTIONS, DECISIONS = "intentions.jsonl", "decisions.jsonl"
EXECUTION = "execution-paper.jsonl"
STATE = "notify-state.json"
NO_ORDER = "paper — a Momentum Breakout plan, no order transport exists"
PICKUP_MS = 60_000
#: A SCAN WITH CANDIDATES IS LISTED within two hours of its decision: never a
#: scan older than that, so a deployment sends nothing about the past.
LIST_WINDOW_MS = 2 * 3600 * 1000
#: A list is kept up to date while one of its plans can still be decided.
KEEP_LIST_MS = 3 * 24 * 3600 * 1000
PROPOSEE, APPROUVEE, REFUSEE = "proposée", "approuvée", "refusée"
TRADE = "taken trade:"
#: THE WEB'S REQUESTS TO PROPOSE A PLAN AGAIN, written by the approval service
#: beside its decisions — which their readers ignore — and read here.
AGAIN = "again-requests.jsonl"
#: A TRADE CLOSED BY HAND waits this long for the reference follow to write its
#: exit before it moves to the plan's history; after it, it moves as it stands.
ARCHIVE_WAIT_MS = 10 * 60_000


class Busy(Exception):
    """The registry's writer lock is held by another writer (the pilot)."""


class Ecrivain(Consumer, Proposer, Expirer):
    """The ONE writer of this run's lines in `intentions.jsonl`: propose,
    expire, consume, write the local issue — one instance, one lock, like
    the pilot's `EcrivainPapier`."""

    constater_non_envoi = IssueWriter.constater_non_envoi

    def __init__(self, intentions_path, *, decisions_path, execution_path, now):
        HaltingWriter.__init__(self, intentions_path)
        self._strategy_id, self._nonces = tg.STRATEGY_ID, _nonce
        self._decisions = decisions_path
        self._journal = Path(execution_path)
        self._now = now


def _no_order(fiche: dict) -> "str | None":
    """Why no order can be sent through this proposal, or None (a Testnet
    order)."""
    return None if tn.is_testnet({**fiche, "strategy_id": tg.STRATEGY_ID}) \
        else tg.no_order_reason(fiche)


def again_refusal(f: dict, *, decided, trades, now_ms: int) -> "str | None":
    """Why the plan cannot be proposed again now, or None (D4a). `decided` is
    the decision on its current intention (`approuvée`, `refusée` or None);
    `trades` the Testnet trader's log. An approval is decided again only once
    its intention is dead — never sent, or nothing filled."""
    if not f.get("entry_window") or not f.get("approval"):
        return "it was never proposed as an order"
    if f["execution"]["state"] == "declared":
        return "a trade was taken on it"
    if f["status"] != "active":
        return "the plan has ended"
    w = f["entry_window"]
    if w["state"] in tg.CLOSED_WHY:
        return f"the plan is closed — {tg.CLOSED_WHY[w['state']]}"
    if now_ms >= rec.ms(f["signal_expires_at"]):
        return "the plan expired"
    if decided == REFUSEE:
        return None
    if decided != APPROUVEE:
        return "it is still to decide"
    ident = f["approval"]["intention_id"]
    mine = [l for l in trades if l.get("intention_id") == ident]
    if any(l["event"] == "entry" for l in mine):
        return "a trade was taken on it"
    if any(l["event"] == "no_trade" or (l["event"] == "closed" and l.get("outcome") == "not filled")
           for l in mine):
        return None
    return "its approval is still being carried out"


def _sha(value) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def _entry_closed(f: dict) -> bool:
    """Rules v3: the plan closed for good (invalidated, Target reached once,
    or expired before entry)."""
    w = f.get("entry_window")
    return w is not None and w["state"] in tg.CLOSED_WHY


def _event(kind: str, at_ms: int, detail: str) -> dict:
    return {"kind": kind, "at": rec.iso(at_ms), "detail": detail}


class Notifier:
    def __init__(self, *, root, approval_dir, transport, jeton, chat,
                 clock=time.time, dashboard_url=None, testnet_info=None):
        self.store = rec.Store(root)
        self.root = Path(root)
        self.approval = Path(approval_dir)
        self.transport, self.jeton, self.chat = transport, jeton, chat
        self.clock, self.url = clock, dashboard_url
        self._writer = None
        self.sent = []
        #: HYPERLIQUID TESTNET'S PUBLIC INFO (no key): a contract's size step,
        #: for a Testnet order fiche (Vincent, 2026-10-02).
        self._testnet_info = testnet_info

    # -- the shared registry --------------------------------------------------------

    def _read(self, name: str) -> dict:
        etat = registry.read(self.approval / name)
        if etat["verdict"] == registry.ABSENT:
            return {"verdict": registry.INTACT, "lines": (), "why": ""}
        if etat["verdict"] != registry.INTACT:
            raise ExecutionRefusal(f"{name} {etat['verdict']}: {etat['why']}")
        return etat

    def writer(self) -> Ecrivain:
        if self._writer is None:
            journal = self.root / EXECUTION
            journal.parent.mkdir(parents=True, exist_ok=True)
            journal.touch(exist_ok=True)
            try:
                self._writer = Ecrivain(self.approval / INTENTIONS,
                                        decisions_path=self.approval / DECISIONS,
                                        execution_path=journal,
                                        now=lambda: utc(self.now_s))
            except ExecutionRefusal as exc:
                raise Busy(str(exc)) from None
        return self._writer

    # -- the notifier's memory: each scan's list, and what it shows -------------------

    def _state(self) -> dict:
        path = self.root / STATE
        return json.loads(path.read_text()) if path.exists() else {"lists": {}}

    def _save_state(self, state: dict) -> None:
        path = self.root / STATE
        tmp = path.with_name(STATE + ".tmp")
        tmp.write_text(json.dumps(state) + "\n")
        os.replace(tmp, path)

    def _send(self, text: str) -> dict:
        rendu = self.transport.send_message(self.jeton, self.chat, text, html=True)
        self.sent.append(text)
        return rendu

    def _update(self, plan_id: str, change) -> dict:
        return self.store.update(plan_id, change)

    # -- one run ------------------------------------------------------------------------

    def run(self) -> dict:
        self.now_s = int(self.clock())
        self.now_ms = self.now_s * 1000
        out = {"proposed": [], "not_sent": [], "decided": [], "closed": [],
               "notified": [], "busy": None}
        try:
            self._propose(out)
            self._upgrade(out)
            self._again(out)
            self._reenter(out)
            self._decide(out)
        except Busy as exc:
            out["busy"] = str(exc)
        finally:
            if self._writer is not None:
                self._writer.close()
                self._writer = None
        self._refresh_lists()
        self._closed_entries(out)
        self._notify(out)
        self._positions(out)
        return out

    # 1 · propose: one list per scan, the cards opened from it -------------------------

    def _ours(self, intentions) -> list:
        return [l for l in intentions["lines"] if l.get("event") == PROPOSEE
                and l.get("strategy_id") == tg.STRATEGY_ID]

    def _propose(self, out) -> None:
        fiches = self.store.all()
        state = self._state()
        lists = state.setdefault("lists", {})
        pending = sorted((f for f in fiches if f["status"] == "active"
                          and f["decision"]["choice"] == "pending" and f["approval"] is None),
                         key=lambda f: (f["scan_at"], f["rank"]))
        ours = self._ours(self._read(INTENTIONS)) if pending else []
        by_plan = {l4.plan_id_of(l): l for l in ours}
        #: ONE NUMBER SOURCE for every proposal, every strategy's (execution mandate, review 2026-10-10)
        numbers = [f["approval"]["number"] for f in fiches if f["approval"]] + [self._next_number() - 1]
        ready, waiting = {}, set()
        for f in pending:
            line = by_plan.get(f["plan_id"])
            if line is not None:
                #: AN INTERRUPTED RUN proposed it but did not note it: the
                #: registry's line is the proposal; nothing is sent again.
                self._note_sent(f, line, adopted=True)
                continue
            if self.now_ms >= rec.ms(f["signal_expires_at"]):
                self._not_sent(f, "not sent: the signal expired first", out)
            elif rec.followed(f):
                ready.setdefault(f["scan_id"], []).append(f)
            elif self.now_ms - rec.ms(f["entry"]["at"]) > PICKUP_MS:
                self._not_sent(f, "not sent: the reference follow did not take it", out)
            else:
                waiting.add(f["scan_id"])
        #: ONLY PLANS ONE CAN ACT ON reach Telegram (Vincent, 2026-09-30): a
        #: scan without a plan sends nothing; the Screener keeps its candidates.
        for scan_id in sorted(set(ready) - waiting):
            scan = self._scan(scan_id)
            if scan is None:
                continue                          # the record is not written yet
            plans = ready.get(scan_id, [])
            if plans:
                ecrivain = self.writer()          # Busy here: nothing is sent this run
            n = max(numbers, default=0)
            planned = {}
            for f in plans:
                n += 1
                planned[f["plan_id"]] = n
            numbers.append(n)
            #: EACH FICHE IS BUILT BEFORE THE LIST: the list says, as the cards,
            #: whether an order can be sent through them.
            built = {f["plan_id"]: self._fiche(f, planned[f["plan_id"]], out) for f in plans}
            kinds = {pid: _no_order(fi) for pid, fi in built.items()}
            if scan_id not in lists:
                text = tg.scan_list(scan, self._rows(scan, planned=planned, kinds=kinds),
                                    url=self.url)
                #: NOTED AS SOON AS IT IS SENT: its plans are proposed on it, and
                #: an interrupted run proposes the rest on the same list.
                rendu = self.transport.send_message(self.jeton, self.chat, text, html=True)
                self.sent.append(text)
                lists[scan_id] = {"message_id": rendu["message_id"], "text": _sha(text),
                                  "keys": _sha(None), "at": self.now_ms}
                self._save_state(state)
            for f in plans:
                try:
                    line = ecrivain.propose(built[f["plan_id"]],
                                            boundary=planned[f["plan_id"]],
                                            message_id=lists[scan_id]["message_id"])
                except Exception as exc:                    # noqa: BLE001
                    #: THE PLAN STAYS PENDING: the next run proposes it on the
                    #: same list; the others are not held back.
                    log.error("proposal of %s failed: %s", f["plan_id"], exc)
                    out.setdefault("errors", []).append((f["plan_id"], str(exc)[:200]))
                    continue
                self._note_sent(f, line)
                out["proposed"].append(f["plan_id"])

    def _next_number(self) -> int:
        """The next proposal number: one above every proposal of the registry, whatever its strategy —
        a recommendation's card and a Momentum plan's never share a number."""
        lines = self._read(INTENTIONS)["lines"]
        return max([signal_number(l.get("intention_id", "")) or 0 for l in lines if l.get("event") == PROPOSEE]
                   + [x["approval"]["number"] for x in self.store.all() if x["approval"]], default=0) + 1

    def _fiche(self, f, number: int, out) -> dict:
        """THE FICHE PROPOSED: a Testnet order while the Testnet trader runs
        with its campaign open and the contract is listed there (Vincent,
        2026-10-02); otherwise a recommendation — no order, and the paper
        fiche says why, for its card."""
        def paper(why_not):
            if f.get("entry_window") is not None:
                out.setdefault("paper_only", []).append((f["plan_id"], why_not))
                return l4.fiche_for(f, number, self.now_s, page_url=self._page_url(f, number),
                                    no_order=why_not)
            return l4.fiche_for(f, number, self.now_s, page_url=self._page_url(f, number))
        if f.get("entry_window") is None:
            return paper(None)
        state = trader.read_state(self.root, self.now_ms)
        if not state:
            return paper("Testnet orders are off")
        #: A LASTING REASON BEFORE A PASSING ONE (CRV, 2026-10-05): a contract absent
        #: from Testnet stays a recommendation whatever the campaign does.
        try:
            sizes = self._testnet_sizes()
        except Exception:                                   # noqa: BLE001
            sizes = None
        if sizes is not None and f["instrument"] not in sizes:
            return paper(f"{f['instrument']} is not listed on Testnet")
        if not state.get("open"):
            return paper("Testnet orders are not authorized")
        if sizes is None:
            return paper("Testnet could not be read")
        szd = sizes[f["instrument"]]
        from openinterests.account import profile
        #: THE ORDER'S RISK, READ FROM THE PROFILE (Vincent, 2026-10-12): none set, a recommendation saying why
        fiche, why_not = tn.fiche_for(profile.attach(self.root, f), number, self.now_s, account=state["account"],
                                      sz_decimals=szd, page_url=self._page_url(f, number))
        return fiche if fiche is not None else paper(why_not)

    def _testnet_sizes(self) -> dict:
        if self._testnet_info is None:
            from openinterests.execution.l4.service import testnet_reader
            self._testnet_info = testnet_reader()
        meta = self._testnet_info({"type": "meta"})
        return {a["name"]: int(a["szDecimals"]) for a in meta["universe"]}

    def _recent_scans(self) -> list:
        folder = self.root / "scans"
        found = []
        for path in sorted(folder.glob("scan-*.json")) if folder.exists() else ():
            scan = json.loads(path.read_text())
            if self.now_ms - int(scan.get("decision_ms", 0)) <= LIST_WINDOW_MS:
                found.append(scan)
        return found

    def _scan(self, scan_id: str) -> "dict | None":
        path = self.root / "scans" / f"scan-{scan_id}.json"
        return json.loads(path.read_text()) if path.exists() else None

    def _page_url(self, f, number=None) -> "str | None":
        """The page of the trade this card proposes — its address from the plan to
        decide to the trade closed (`ui.trade_href`, 2026-10-06)."""
        from openinterests.app import ui
        if not self.url:
            return None
        href = ui.trade_href(f["instrument"], number) if number else ui.page_href(f)
        return f"{str(self.url).rstrip('/')}{href}" if href else None

    def _rows(self, scan: dict, *, planned=None, nonces=None, kinds=None) -> list:
        """The list's rows in the scan's order: each candidate, and for a
        plan proposed its number, state and comparable indicators; `kinds`:
        per plan, why no order can be sent through it (None: one can)."""
        planned, nonces, kinds = planned or {}, nonces or {}, kinds or {}
        fiches = {f["instrument"]: f for f in self.store.all() if f["scan_id"] == scan["scan_id"]}
        withheld = scan.get("withheld") or {}
        rows = []
        for c in scan["candidates"]:
            f = fiches.get(c["coin"])
            row = {"coin": c["coin"], "number": None, "state": None, "reason": None,
                   "nonce": None, "expires_ms": None, "metrics": None,
                   "no_order": kinds.get(f["plan_id"]) if f is not None else None}
            if f is not None and (f["approval"] or f["plan_id"] in planned):
                choice = f["decision"]["choice"]
                state = "to decide" if choice == "pending" else choice
                if state == "to decide" and _entry_closed(f):
                    state = "entry closed"
                row.update(number=(f["approval"] or {}).get("number") or planned[f["plan_id"]],
                           state=state,
                           expires_ms=rec.ms(f["signal_expires_at"]),
                           nonce=nonces.get(f["plan_id"]), metrics=why.deltas(c, f))
            elif f is not None:
                sent = [e["detail"] for e in f["events"] if e["kind"] == "not_sent"]
                row["reason"] = sent[-1] if sent else "plan not proposed yet"
            else:
                row["reason"] = withheld.get(c["coin"]) or (
                    "ranked beyond the plan limit in force until 8 Oct" if c.get("state") == "candidate" else "no plan")
            rows.append(row)
        return rows

    def _refresh_lists(self) -> None:
        """Each recent list says the state of its plans, and keeps a button
        only for a plan still to decide. Edited only when it changed."""
        state = self._state()
        lists = state.get("lists", {})
        if not lists:
            return
        intentions = self._read(INTENTIONS)
        nonces = {l4.plan_id_of(l): l["nonce"] for l in self._ours(intentions)}
        kinds = {l4.plan_id_of(l): _no_order(l) for l in self._ours(intentions)}
        changed = False
        for scan_id, shown in lists.items():
            if self.now_ms - shown["at"] > KEEP_LIST_MS:
                continue
            scan = self._scan(scan_id)
            if scan is None:
                continue
            rows = self._rows(scan, nonces=nonces, kinds=kinds)
            if any(r["state"] == "to decide" and r["nonce"] is None for r in rows):
                continue                          # a proposal is being written
            text = tg.scan_list(scan, rows, url=self.url)
            keyboard = tg.list_keyboard(rows)
            if _sha(text) == shown["text"] and _sha(keyboard) == shown["keys"]:
                continue
            try:
                if _sha(text) != shown["text"]:
                    #: EDITING THE TEXT DROPS THE BUTTONS in Telegram: they
                    #: are always set again right after.
                    self.transport.edit_message_text(self.jeton, self.chat,
                                                     shown["message_id"], text, html=True)
                    shown["text"], shown["keys"] = _sha(text), None
                    changed = True
                if _sha(keyboard) != shown["keys"]:
                    self.transport.edit_message_reply_markup(
                        self.jeton, self.chat, shown["message_id"],
                        reply_markup=keyboard or {"inline_keyboard": []})
                    shown["keys"] = _sha(keyboard)
                    changed = True
            except Exception as exc:                        # noqa: BLE001
                log.error("list %s not updated: %s", scan_id, exc)
        if changed:
            self._save_state(state)

    #: WHY A RECOMMENDATION WAS ONLY THAT, while it lasted: once Testnet orders are
    #: possible again, the plan is proposed anew as a Testnet order.
    TRANSIENT = ("Testnet orders are off", "Testnet orders are not authorized",
                 "Testnet could not be read")

    def _upgrade(self, out) -> None:
        """A RECOMMENDATION BECOMES AN ORDER AGAIN (Vincent, 2026-10-04: BRENTOIL
        was proposed while the campaign was closed, and its card stayed without
        a button once it reopened). A plan still to decide, proposed as a
        recommendation for a passing reason, is proposed anew as a Testnet
        order — a new number on the same list, whose button now opens it; its
        former card says so. The former proposal sends nothing (no order goes
        through a recommendation) and is expired at its own deadline."""
        #: NO FORMER PLAN IS PROPOSED AGAIN (execution mandate, decision 1; Vincent's STOP of 2026-10-11): Momentum
        #: recommends through the common path; a structure still valid is re-issued as a recommendation
        return

        from openinterests.execution.l4 import registry as reg
        from openinterests.execution.l4.cards import CARTES, cartes_ouvertes
        fiches = [f for f in self.store.all() if f["status"] == "active" and f.get("entry_window")
                  and f["decision"]["choice"] == "pending" and f["approval"]]
        if not fiches:
            return
        intentions = self._read(INTENTIONS)
        ours = {l["intention_id"]: l for l in self._ours(intentions)}
        for f in fiches:
            old = ours.get(f["approval"]["intention_id"])
            if old is None or _no_order(old) not in self.TRANSIENT:
                continue
            if fin_locale(intentions, old["intention_id"])["fin"] != VIVANTE:
                continue
            if self.now_ms >= rec.ms(f["signal_expires_at"]):
                continue
            number = max([signal_number(i) or 0 for i in ours]
                         + [x["approval"]["number"] for x in self.store.all() if x["approval"]],
                         default=0) + 1
            fiche = self._fiche(f, number, out)
            if _no_order(fiche) is not None:
                continue
            line = self.writer().propose(fiche, boundary=number,
                                         message_id=f["approval"]["message_id"])
            ours[line["intention_id"]] = line
            state = self._state()
            state.setdefault("superseded", {})[old["intention_id"]] = old["not_after"]
            self._save_state(state)
            self._note_sent(f, line)
            card = cartes_ouvertes(reg.read(self.approval / CARTES)).get(old["intention_id"])
            if card is not None:
                text = tg.replaced_view(f, f["approval"]["number"], number)
                try:
                    self.transport.edit_message_text(self.jeton, self.chat, card, text, html=True)
                    self.transport.edit_message_reply_markup(self.jeton, self.chat, card,
                                                             reply_markup=None)
                except Exception as exc:                    # noqa: BLE001
                    log.error("replaced card %s not edited: %s", f["plan_id"], exc)
            out.setdefault("upgraded", []).append((f["plan_id"], f["approval"]["number"], number))

    def _again(self, out) -> None:
        """Each request to propose a plan again, handled once (module doc, 2b)."""
        #: NO FORMER PLAN IS PROPOSED AGAIN (execution mandate, decision 1; Vincent's STOP of 2026-10-11): Momentum
        #: recommends through the common path; a structure still valid is re-issued as a recommendation
        return

        got = registry.read(self.approval / AGAIN)
        if got["verdict"] != registry.INTACT:
            if got["verdict"] != registry.ABSENT:
                log.error("again requests %s: %s", got["verdict"], got.get("why"))
            return
        state = self._state()
        done = state.setdefault("again", {})
        #: A RECOMMENDATION'S REQUEST is the recommendations' proposer's (`recommendations_telegram`)
        todo = [r for r in got["lines"] if r.get("event") == "again_requested"
                and r.get("request_id") not in done
                and not str(r.get("intention_id", "")).startswith("paper-rec-")]
        if not todo:
            return
        intentions, decisions = self._read(INTENTIONS), self._read(DECISIONS)
        trades = registry.read(trader.paths(self.root)["trades"]).get("lines") or ()
        verdicts = {l["intention_id"]: l["event"] for l in decisions["lines"]
                    if l.get("event") in (APPROUVEE, REFUSEE)}
        ours = self._ours(intentions)

        def finish(r, outcome):
            done[r["request_id"]] = outcome
            self._save_state(state)
        for r in todo:
            try:
                f = self.store.load(r["plan_id"])
            except (OSError, ValueError, KeyError):
                finish(r, "unknown plan")
                continue
            old = r["intention_id"]
            if not f["approval"] or f["approval"]["intention_id"] != old:
                finish(r, "already proposed again")
                continue
            later = [l for l in ours if l4.plan_id_of(l) == f["plan_id"]
                     and (signal_number(l["intention_id"]) or 0) > (signal_number(old) or 0)]
            if later:
                #: A RUN CUT AFTER THE PROPOSAL: adopted, never proposed twice.
                self._again_sent(f, later[-1], adopted=True)
                finish(r, f"#{signal_number(later[-1]['intention_id'])}")
                continue
            why_not = again_refusal(f, decided=verdicts.get(old), trades=trades,
                                    now_ms=self.now_ms)
            number = self._next_number()
            fiche = None if why_not else self._fiche(f, number, out)
            if fiche is not None and _no_order(fiche) is not None:
                why_not = _no_order(fiche)
            if why_not:
                finish(r, f"not proposed again: {why_not}")
                continue
            line = self.writer().propose(fiche, boundary=number,
                                         message_id=f["approval"]["message_id"])
            ours.append(line)
            former = next((l for l in ours if l["intention_id"] == old), None)
            if former is not None and fin_locale(intentions, old)["fin"] == VIVANTE:
                #: THE FORMER INTENTION sends nothing more; it expires at its deadline.
                state.setdefault("superseded", {})[old] = former["not_after"]
                self._save_state(state)
            self._again_sent(f, line)
            finish(r, f"#{number}")
            out.setdefault("again", []).append((f["plan_id"], f["approval"]["number"], number))

    def _again_sent(self, f, line, *, adopted=False) -> None:
        """The plan's new proposal, and its decision pending again — one write."""
        approval = self._approval(line)
        detail = (f"proposed again as card #{approval['number']} in Telegram, after "
                  f"#{f['approval']['number']}" + (", adopted after an interrupted run"
                                                   if adopted else ""))

        def change(x):
            x["approval"] = approval
            x["decision"] = dict(x["decision"], choice="pending", at=None)
            x["events"].append(_event("sent", self.now_ms, detail))
            return x
        self._update(f["plan_id"], change)

    def _reenter(self, out) -> None:
        """Each plan whose trade was closed by hand, still valid: proposed anew
        (module doc, 2c)."""
        #: NO FORMER PLAN IS PROPOSED AGAIN (execution mandate, decision 1; Vincent's STOP of 2026-10-11): Momentum
        #: recommends through the common path; a structure still valid is re-issued as a recommendation
        return

        fiches = [f for f in self.store.all() if f["status"] == "active" and f.get("entry_window")
                  and f["approval"] and f["execution"]["state"] == "declared"]
        if not fiches:
            return
        log_ = registry.read(trader.paths(self.root)["trades"])
        if log_["verdict"] != registry.INTACT:
            return
        closed = {l["intention_id"]: l for l in log_["lines"] if l.get("event") == "closed"}
        ours = None
        for f in fiches:
            end = closed.get(f["approval"]["intention_id"])
            if end is None or end.get("outcome") != "closed by you":
                continue
            if f["entry_window"]["state"] in tg.CLOSED_WHY \
                    or self.now_ms >= rec.ms(f["signal_expires_at"]):
                continue
            res = f.get("trade_result")
            if res is not None and res["exit"] is None \
                    and self.now_ms - end["at_ms"] < ARCHIVE_WAIT_MS:
                continue                          # the follow writes its exit first
            if ours is None:
                ours = self._ours(self._read(INTENTIONS))
            old = f["approval"]["intention_id"]
            later = [l for l in ours if l4.plan_id_of(l) == f["plan_id"]
                     and (signal_number(l["intention_id"]) or 0) > (signal_number(old) or 0)]
            if later:
                #: A RUN CUT AFTER THE PROPOSAL: adopted, never proposed twice.
                self._reentered(f, later[-1], closed_ms=end["at_ms"], adopted=True)
                continue
            number = self._next_number()
            fiche = self._fiche(f, number, out)
            if _no_order(fiche) is not None:
                continue                          # no order possible now: a later run
            line = self.writer().propose(fiche, boundary=number,
                                         message_id=f["approval"]["message_id"])
            ours.append(line)
            self._reentered(f, line, closed_ms=end["at_ms"])
            out.setdefault("reentered", []).append((f["plan_id"], f["approval"]["number"], number))

    def _reentered(self, f, line, *, closed_ms: int, adopted=False) -> None:
        """In one write: the closed trade to the plan's history, its execution
        anew, the new proposal, the decision pending."""
        approval = self._approval(line)
        detail = (f"proposed anew as card #{approval['number']} in Telegram, after trade "
                  f"#{f['approval']['number']} closed by you"
                  + (", adopted after an interrupted run" if adopted else ""))

        def change(x):
            if x["approval"]["intention_id"] == approval["intention_id"]:
                return x                          # already written
            past = {"number": x["approval"]["number"], "intention_id": x["approval"]["intention_id"],
                    "execution": x["execution"], "trade_result": x.get("trade_result"),
                    "closed_at": rec.iso(closed_ms)}
            x["trades"] = list(x.get("trades") or []) + [past]
            x["execution"] = dict(x["execution"], state="not entered", declared=None, sales=[],
                                  risk_taken_usd=None, risk_taken_pct=None)
            x["trade_result"] = None
            if x.get("running"):
                x["running"] = dict(x["running"], trade=None)
            x["approval"] = approval
            x["decision"] = dict(x["decision"], choice="pending", at=None)
            x["events"].append(_event("sent", self.now_ms, detail))
            return x
        self._update(f["plan_id"], change)

    @staticmethod
    def _approval(line) -> dict:
        return {"number": signal_number(line["intention_id"]),
                "intention_id": line["intention_id"],
                "sent_at": rec.iso(parse_utc(line["not_before"]) * 1000),
                "not_after": rec.iso(parse_utc(line["not_after"]) * 1000),
                "message_id": line["message_id"]}

    def _note_sent(self, f, line, *, adopted=False) -> None:
        approval = self._approval(line)
        detail = (f"card #{approval['number']} in Telegram"
                  + (", adopted after an interrupted run" if adopted else ""))

        def change(x):
            x["approval"] = approval
            x["events"].append(_event("sent", self.now_ms, detail))
            return x
        self._update(f["plan_id"], change)

    def _not_sent(self, f, why: str, out) -> None:
        def change(x):
            x["decision"] = dict(x["decision"], choice="expired", at=rec.iso(self.now_ms))
            x["events"].append(_event("not_sent", self.now_ms, why))
            return x
        self._update(f["plan_id"], change)
        out["not_sent"].append(f["plan_id"])

    # 2 · decide -----------------------------------------------------------------------

    def _decide(self, out) -> None:
        fiches = [f for f in self.store.all() if f["approval"]]
        if not fiches:
            return
        decisions = self._read(DECISIONS)
        verdicts = {l["intention_id"]: l["event"] for l in decisions["lines"]
                    if l.get("event") in (APPROUVEE, REFUSEE)}
        for f in fiches:
            ident = f["approval"]["intention_id"]
            if f["decision"]["choice"] != "pending":
                continue
            event = verdicts.get(ident)
            if event is not None:
                choice = "approved" if event == APPROUVEE else "rejected"
                self._decided(f, choice, f"{choice} in Telegram")
                out["decided"].append((f["plan_id"], choice))
            elif self.now_ms > rec.ms(f["approval"]["not_after"]):
                self._decided(f, "expired", "not approved before the signal expired")
                out["decided"].append((f["plan_id"], "expired"))
                self._edit_expired(f)
        self._close(out, decisions)

    def _decided(self, f, choice: str, detail: str) -> None:
        def change(x):
            x["decision"] = dict(x["decision"], choice=choice, at=rec.iso(self.now_ms))
            x["events"].append(_event("decision", self.now_ms, detail))
            return x
        self._update(f["plan_id"], change)

    def _edit_expired(self, f) -> None:
        """The card opened from the list, if any, says it expired; the list
        itself is updated by `_refresh_lists`."""
        card = cartes_ouvertes(registry.read(self.approval / CARTES)).get(
            f["approval"]["intention_id"])
        if card is None:
            return
        text = tg.expired_view(tg.view_from_fiche(f), f["approval"]["number"],
                               at_ts=self.now_s)
        try:
            self.transport.edit_message_text(self.jeton, self.chat, card, text, html=True)
            self.transport.edit_message_reply_markup(
                self.jeton, self.chat, card, reply_markup={"inline_keyboard": []})
        except Exception as exc:                            # noqa: BLE001
            log.error("expired card %s not edited: %s", f["plan_id"], exc)

    def _closed_entries(self, out) -> None:
        """Rules v3: a card opened on a plan whose immediate entry closed at
        the pivot says so, without its buttons — once. The approval service
        already refuses Approve there; this keeps the card honest."""
        state = self._state()
        done = set(state.get("closed_cards", []))
        cards = None
        for f in self.store.all():
            if not f["approval"] or f["plan_id"] in done or not _entry_closed(f) \
                    or f["decision"]["choice"] != "pending":
                continue
            if cards is None:
                cards = cartes_ouvertes(registry.read(self.approval / CARTES))
            card = cards.get(f["approval"]["intention_id"])
            if card is None:
                continue
            state["closed_cards"] = (state.get("closed_cards", []) + [f["plan_id"]])[-200:]
            self._save_state(state)
            try:
                self.transport.edit_message_text(
                    self.jeton, self.chat, card,
                    tg.closed_view(f, f["approval"]["number"]), html=True)
                self.transport.edit_message_reply_markup(
                    self.jeton, self.chat, card, reply_markup={"inline_keyboard": []})
            except Exception as exc:                        # noqa: BLE001
                log.error("closed card %s not edited: %s", f["plan_id"], exc)
            out.setdefault("closed_entries", []).append(f["plan_id"])

    def _close(self, out, decisions) -> None:
        """Close each live intention as the pilot does: consumed when approved
        (no order exists), expired once past its deadline otherwise — a
        recommendation proposed anew as an order included (`_upgrade`)."""
        intentions = self._read(INTENTIONS)
        state = self._state()
        for ident, not_after in sorted(state.get("superseded", {}).items()):
            if fin_locale(intentions, ident)["fin"] != VIVANTE:
                state["superseded"].pop(ident)
            elif self.now_s > parse_utc(not_after):
                self.writer().expire_fenetre(ident, utc(self.now_s))
                state["superseded"].pop(ident)
                out["closed"].append((ident, "expired"))
        self._save_state(state)
        for f in self.store.all():
            if not f["approval"]:
                continue
            ident = f["approval"]["intention_id"]
            fin = fin_locale(intentions, ident)
            if fin["fin"] != VIVANTE:
                continue
            choice = f["decision"]["choice"]
            #: A TESTNET ORDER IS THE TRADER'S TO CONSUME AND SEND: never closed
            #: here as a paper approval; only its deadline expires it.
            testnet_order = tn.is_testnet(fin.get("proposition"))
            if choice == "approved" and not testnet_order and juger(
                    intentions, decisions, ident, utc(self.now_s))["consommable"]:
                w = self.writer()
                w.consume(ident)
                w.constater_non_envoi(ident, NO_ORDER)
                out["closed"].append((ident, "consumed"))
            elif self.now_ms > rec.ms(f["approval"]["not_after"]):
                self.writer().expire_fenetre(ident, utc(self.now_s))
                out["closed"].append((ident, "expired"))

    # 3 · a taken trade: its card becomes the position, then +2R and the end ------

    def _positions(self, out) -> None:
        """Once an execution is declared, the plan's card says so and links
        its position in the Journal — once. An approval alone is no position."""
        state = self._state()
        done = set(state.get("positions", []))
        cards = None
        for f in self.store.all():
            if f["execution"]["state"] != "declared" or not f["approval"] \
                    or f["plan_id"] in done:
                continue
            #: ONE TELEGRAM OBJECT PER TRADE (Vincent, 2026-10-06): a trade the Testnet
            #: trader executes has its own message, edited from the order to the exit and
            #: linking its page; its card stays the decision it recorded.
            if f["execution"]["declared"].get("venue") == tn.venue():
                continue
            if cards is None:
                cards = cartes_ouvertes(registry.read(self.approval / CARTES))
            card = cards.get(f["approval"]["intention_id"])
            if card is None:
                continue
            #: « VIEW POSITION » OPENS THE TRADE ITSELF (2026-10-06: it opened the
            #: plan's reference follow, another object).
            journal = self._page_url(f)
            #: NOTED BEFORE IT IS EDITED: a crash loses one edit, never repeats it.
            state["positions"] = (state.get("positions", []) + [f["plan_id"]])[-200:]
            self._save_state(state)
            try:
                self.transport.edit_message_text(
                    self.jeton, self.chat, card,
                    tg.position_view(f, f["approval"]["number"], journal_url=journal), html=True)
                self.transport.edit_message_reply_markup(
                    self.jeton, self.chat, card, reply_markup={"inline_keyboard": []})
            except Exception as exc:                        # noqa: BLE001
                log.error("position card %s not edited: %s", f["plan_id"], exc)
            out.setdefault("positions", []).append(f["plan_id"])


    def _notify(self, out) -> None:
        for f in self.store.all():
            if f["execution"]["state"] != "declared" or not f["approval"]:
                continue
            #: A TESTNET TRADE GETS NO TRADE MESSAGE: +2R and its end would be read
            #: on Mainnet prices, not on the trade (Vincent, 2026-09-30).
            if not rec.measured(f):
                continue
            done = {e["detail"] for e in f["events"] if e["kind"] == "notified"}
            for e in list(f["events"]):
                if e["kind"] not in ("plus_2r", "outcome") \
                        or not e["detail"].startswith(TRADE):
                    continue
                key = f"{e['kind']} {e['at']}"
                if key in done:
                    continue
                if e["kind"] == "outcome" and not (f["trade_result"] or {}).get("exit"):
                    continue
                fiche = self._update(f["plan_id"], lambda x, k=key: (
                    x["events"].append(_event("notified", self.now_ms, k)) or x))
                n = fiche["approval"]["number"]
                text = (tg.plus_2r(fiche, n) if e["kind"] == "plus_2r" else
                        tg.ended(fiche, n, url=self.url,
                                 page=self._page_url(fiche).split("/", 3)[-1]
                                 if self.url else None))
                #: NOTED BEFORE IT IS SENT: a crash loses one message rather
                #: than sending it twice.
                try:
                    self._send(text)
                except Exception as exc:                    # noqa: BLE001
                    log.error("%s of %s not sent: %s", e["kind"], f["plan_id"], exc)
                out["notified"].append((f["plan_id"], e["kind"]))
                done.add(key)
