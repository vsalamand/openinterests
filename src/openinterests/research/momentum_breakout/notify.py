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
   taken 60 seconds after its entry is never sent (`not_sent`). The scan's
   short announcement goes once, before its first card. A proposal already
   in the registry for a plan (an interrupted run) is adopted, never sent
   twice.
2. DECIDE. `approuvée` / `refusée` in `decisions.jsonl` become the plan's
   decision; an approved intention is closed like the pilot's (consumed,
   then `non_envoyée`: no order transport exists); a proposal past its
   deadline without a decision expires, and its card says so.
3. NOTIFY A TAKEN TRADE. For a plan whose execution was declared, +2R and
   the outcome are sent once each; a trailing raise sends nothing; a plan
   not taken sends nothing.

The registry lock is shared with the pilot: when it is held, this run
writes nothing and the next run retries — nothing is lost.
"""
from __future__ import annotations

import json
import logging
import os
import time
from pathlib import Path

from ..machine.execution import ExecutionRefusal
from ..machine.l4 import registry
from ..machine.l4.consumable import juger
from ..machine.l4.consumption import Consumer
from ..machine.l4.emission import Emetteur
from ..machine.l4.expiry import Expirer
from ..machine.l4.lifecycle import VIVANTE, fin_locale
from ..machine.l4.local_issue import IssueWriter
from ..machine.l4.proposal import Proposer, _nonce
from ..machine.l4.recording import HaltingWriter
from ..paper.model import parse_utc, signal_number, utc
from . import intention as l4
from . import record as rec
from . import telegram as tg

log = logging.getLogger(__name__)

INTENTIONS, DECISIONS = "intentions.jsonl", "decisions.jsonl"
EXECUTION = "execution-paper.jsonl"
STATE = "notify-state.json"
NO_ORDER = "paper — a Momentum Breakout plan, no order transport exists"
PICKUP_MS = 60_000
PROPOSEE, APPROUVEE, REFUSEE = "proposée", "approuvée", "refusée"
TRADE = "taken trade:"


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


def _event(kind: str, at_ms: int, detail: str) -> dict:
    return {"kind": kind, "at": rec.iso(at_ms), "detail": detail}


class Notifier:
    def __init__(self, *, root, approval_dir, transport, jeton, chat,
                 clock=time.time, dashboard_url=None):
        self.store = rec.Store(root)
        self.root = Path(root)
        self.approval = Path(approval_dir)
        self.transport, self.jeton, self.chat = transport, jeton, chat
        self.clock, self.url = clock, dashboard_url
        self._writer = None
        self.sent = []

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

    # -- the notifier's memory: which scans were announced ----------------------------

    def _state(self) -> dict:
        path = self.root / STATE
        return json.loads(path.read_text()) if path.exists() else {"announced": []}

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
            self._decide(out)
        except Busy as exc:
            out["busy"] = str(exc)
        finally:
            if self._writer is not None:
                self._writer.close()
                self._writer = None
        self._notify(out)
        return out

    # 1 · propose ---------------------------------------------------------------------

    def _ours(self, intentions) -> list:
        return [l for l in intentions["lines"] if l.get("event") == PROPOSEE
                and l.get("strategy_id") == tg.STRATEGY_ID]

    def _propose(self, out) -> None:
        fiches = self.store.all()
        pending = sorted((f for f in fiches if f["status"] == "active"
                          and f["decision"]["choice"] == "pending" and f["approval"] is None),
                         key=lambda f: (f["scan_at"], f["rank"]))
        if not pending:
            return
        ours = self._ours(self._read(INTENTIONS))
        by_plan = {l4.plan_id_of(l): l for l in ours}
        numbers = [f["approval"]["number"] for f in fiches if f["approval"]] \
            + [signal_number(l["intention_id"]) or 0 for l in ours]
        to_send = []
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
                to_send.append(f)
            elif self.now_ms - rec.ms(f["entry"]["at"]) > PICKUP_MS:
                self._not_sent(f, "not sent: the reference follow did not take it", out)
        if not to_send:
            return
        ecrivain = self.writer()                 # Busy here: nothing is sent this run
        state = self._state()
        for scan_id in sorted({f["scan_id"] for f in to_send}):
            if scan_id in state["announced"]:
                continue
            text = tg.announcement(self._scan(scan_id),
                                   [f for f in to_send if f["scan_id"] == scan_id])
            #: NOTED BEFORE IT IS SENT: a crash between loses one announcement
            #: rather than sending it twice.
            state["announced"] = (state["announced"] + [scan_id])[-200:]
            self._save_state(state)
            if text:
                self._send(text)
        n = max(numbers, default=0)
        emetteur = Emetteur(self.transport, ecrivain, jeton=self.jeton, chat=self.chat)
        for f in to_send:
            n += 1
            try:
                proposee = emetteur.proposer(l4.fiche_for(f, n, self.now_s), boundary=n,
                                             strategy_id=tg.STRATEGY_ID)
            except Exception as exc:                        # noqa: BLE001
                #: THE EMITTER VOIDED ANY MESSAGE IT SENT: the plan stays pending
                #: and the next run tries again; the others are not held back.
                log.error("proposal of %s failed: %s", f["plan_id"], exc)
                out.setdefault("errors", []).append((f["plan_id"], str(exc)[:200]))
                continue
            self.sent.append(f"card #{n}")
            self._note_sent(f, proposee)
            out["proposed"].append(f["plan_id"])

    def _scan(self, scan_id: str) -> dict:
        path = self.root / "scans" / f"scan-{scan_id}.json"
        return json.loads(path.read_text()) if path.exists() else {"label": scan_id}

    def _note_sent(self, f, line, *, adopted=False) -> None:
        approval = {"number": signal_number(line["intention_id"]),
                    "intention_id": line["intention_id"],
                    "sent_at": rec.iso(parse_utc(line["not_before"]) * 1000),
                    "not_after": rec.iso(parse_utc(line["not_after"]) * 1000),
                    "message_id": line["message_id"]}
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
        text = tg.expired_view(tg.view_from_fiche(f), f["approval"]["number"],
                               at_ts=self.now_s)
        try:
            self.transport.edit_message_text(self.jeton, self.chat,
                                             f["approval"]["message_id"], text, html=True)
            self.transport.edit_message_reply_markup(
                self.jeton, self.chat, f["approval"]["message_id"],
                reply_markup={"inline_keyboard": []})
        except Exception as exc:                            # noqa: BLE001
            log.error("expired card %s not edited: %s", f["plan_id"], exc)

    def _close(self, out, decisions) -> None:
        """Close each live intention as the pilot does: consumed when approved
        (no order exists), expired once past its deadline otherwise."""
        intentions = self._read(INTENTIONS)
        for f in self.store.all():
            if not f["approval"]:
                continue
            ident = f["approval"]["intention_id"]
            if fin_locale(intentions, ident)["fin"] != VIVANTE:
                continue
            choice = f["decision"]["choice"]
            if choice == "approved" and juger(intentions, decisions, ident,
                                              utc(self.now_s))["consommable"]:
                w = self.writer()
                w.consume(ident)
                w.constater_non_envoi(ident, NO_ORDER)
                out["closed"].append((ident, "consumed"))
            elif self.now_ms > rec.ms(f["approval"]["not_after"]):
                self.writer().expire_fenetre(ident, utc(self.now_s))
                out["closed"].append((ident, "expired"))

    # 3 · a taken trade ----------------------------------------------------------------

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
                                 page=f"fiche-{fiche['plan_id']}.html"))
                #: NOTED BEFORE IT IS SENT: a crash loses one message rather
                #: than sending it twice.
                try:
                    self._send(text)
                except Exception as exc:                    # noqa: BLE001
                    log.error("%s of %s not sent: %s", e["kind"], f["plan_id"], exc)
                out["notified"].append((f["plan_id"], e["kind"]))
                done.add(key)
