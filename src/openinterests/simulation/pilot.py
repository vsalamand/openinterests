"""THE PAPER PILOT — one run a minute: observe, record, derive, act, render.

Each run, under the paper journal's exclusive lock (a second pilot does not
start):

1. OBSERVE the approval registries (read only): a rejection, an approval to
   consume, a rejection reason. Consuming an approval reads the mid and the
   fee rate, RECORDS them, then writes `consommée` and the local issue
   `non_envoyée` in `intentions.jsonl` — there is no order to send.
2. At a decision instant (a full hour + 60 s), READ the public market data
   and RECORD it, then record the decision tick.
3. DERIVE the snapshot from the recorded inputs alone (`derive.py`) and
   record its hash.
4. ACT on the snapshot: propose new signals through the L4 emitter (send
   without keyboard, record, arm), expire in L4 what the snapshot says is
   over, send the Telegram messages due — and RECORD every result.
5. RENDER the snapshot for the dashboard.

WHAT IT NEVER DOES
------------------
It never writes `decisions.jsonl` (the approval service is its single
writer) nor `motifs.jsonl`; it imports no order transport, no wiring and no
SDK; it holds no key. Its state is rebuilt from the journals at every run.
"""
from __future__ import annotations

import json
import logging
import os
import time
from pathlib import Path

from openinterests.research.machine.l4 import registry
from openinterests.research.machine.l4.consumable import juger
from openinterests.research.machine.l4.consumption import Consumer
from openinterests.research.machine.l4.emission import Emetteur
from openinterests.research.machine.l4.expiry import Expirer
from openinterests.research.machine.l4.intention import sealed
from openinterests.research.machine.l4.lifecycle import VIVANTE, fin_locale
from openinterests.research.machine.l4.lifecycle import INVALIDEE
from openinterests.research.machine.l4.local_issue import IssueWriter
from openinterests.research.machine.l4.motif import MOTIFS
from openinterests.research.machine.l4.proposal import Proposer, _nonce
from openinterests.research.machine.l4.recording import HaltingWriter
from openinterests.specialists import families, preview, scenario, store
from openinterests.simulation import derive as dv
from openinterests.market.hl_info import Unavailable
from openinterests.research.paper.model import (APPROVED, EXPIRED, HOUR_S, INVALIDATED, L4_STRATEGY, PENDING, REJECTED,
                                                agent_identity, driver, driver_path, floor_hour, is_agent, utc)

JOURNAL = "paper.jsonl"
EXECUTION = "execution-paper.jsonl"
SNAPSHOT = "snapshot.json"
INTENTIONS, DECISIONS = "intentions.jsonl", "decisions.jsonl"
#: THE DEMONSTRATION (contract MVP 2 §8) lives in its own journal, under
#: `<paper dir>/demo`; the admin tool drops ONE request there.
DEMO_DIR, DEMO_REQUEST = "demo", "request.json"
#: Candles read for a demonstration: the census window and its day before.
DEMO_LOOKBACK_H = preview.CENSUS_H + 48
NO_ORDER = "paper — simulated fill, no order transport exists"
#: How far back funding is fetched when none is recorded yet.
FUNDING_BACKFILL_H = 72

log = logging.getLogger("openinterests.paper")


class PilotRefusal(Exception):
    """A request the pilot refuses before recording anything."""


class EcrivainPapier(Consumer, Proposer, Expirer):
    """The ONE writer of `intentions.jsonl` for a pilot run: propose, expire,
    consume, write the local issue — one instance, one lock, like the canary's.
    """

    constater_non_envoi = IssueWriter.constater_non_envoi

    def __init__(self, intentions_path, *, decisions_path, execution_path, now,
                 strategy_id=L4_STRATEGY):
        HaltingWriter.__init__(self, intentions_path)
        self._strategy_id, self._nonces = strategy_id, _nonce
        self._decisions = decisions_path
        self._journal = Path(execution_path)
        self._now = now

    def invalider(self, intention_id: str, raison: str) -> dict:
        """Close a live intention whose strategy was retired: after this
        line, no press can approve it and no restart re-arms its card."""
        self._refuse_si_brise()
        self._vivante(intention_id)
        return self._ecrire({"event": INVALIDEE, "intention_id": intention_id,
                             "raison": raison})


class Pilot:
    def __init__(self, *, paper_dir, approval_dir, market, transport, jeton,
                 chat, address, clock=time.time, render=None,
                 dashboard_url=None, agents_dir=None, demo=False,
                 retire_ema=False):
        self.paper_dir = Path(paper_dir)
        self.approval_dir = Path(approval_dir)
        self._market, self._transport = market, transport
        self._jeton, self._chat, self._address = jeton, chat, address
        self._clock, self._render = clock, render
        self._driver = driver_path().read_bytes()
        #: L'ADRESSE DU DASHBOARD, POUR LE LIEN DES MESSAGES : fournie par la
        #: configuration, absente = pas de lien. Elle n'entre dans aucun
        #: calcul et ne touche aucune ligne du journal.
        self._dashboard_url = dashboard_url
        #: THE AGENT STORE (contract MVP 2 §6). Absent, or before any
        #: activation, the pilot follows the EMA driver exactly as before;
        #: once a specialist has been activated, it follows that one only.
        self._agents_dir = agents_dir
        #: A DEMONSTRATION PILOT (contract MVP 2 §8): its own journal, the
        #: `demo` network and key, signals from the admin's request only,
        #: never from the hour, and a trade followed from its setup close.
        self._demo = demo
        #: THE EMA DRIVER IS RETIRED (Vincent, 2026-09-30): the pilot keeps
        #: rendering the dashboard every minute, and proposes no EMA card.
        self._retire_ema = retire_ema

    # -- the journal ---------------------------------------------------------

    def _etat_neuf(self, lignes=()):
        """The state the journal is folded into: the dashboard address comes
        from the journal itself, exactly as the replay reads it."""
        st = dv.State(self._driver)
        st.dashboard_url = dv.initial_url(lignes)
        return st

    def _open(self):
        self.paper_dir.mkdir(parents=True, exist_ok=True)
        self._writer = registry.Writer(self.paper_dir / JOURNAL)
        #: THE JOURNAL FOLDED AS IT IS READ, NONE OF ITS LINES KEPT (2026-11-17: 160,000 lines held parsed were
        #: 135 MiB of this run's 200 MB ceiling, through the whole render). The address the fold starts from is
        #: none: `apply` never reads it, and after the fold it is the last `display` line's, or none without one —
        #: what `initial_url` of the lines gave (only the replay, whose checkpoints come before, needs that one).
        self._state = self._etat_neuf()
        etat = registry.fold(self.paper_dir / JOURNAL, lambda ligne: dv.apply(self._state, ligne))
        if etat["verdict"] not in (registry.INTACT, registry.ABSENT):
            self._writer.close()
            raise PilotRefusal(f"paper journal {etat['verdict']}: {etat['why']}")
        self._ran = False
        #: THE EXECUTION JOURNAL OF PAPER IS EMPTY AND STAYS EMPTY: it anchors
        #: the L4 consumption and proves, by the four conditions, that no
        #: order was sent.
        execution = self.paper_dir / EXECUTION
        if not execution.exists():
            execution.touch(mode=0o600)

    def _record(self, body: dict) -> None:
        self._mark_run()
        ligne = self._writer.append(body)
        dv.apply(self._state, ligne)

    def _mark_run(self) -> None:
        """Write the instant of this run — the journal's ONLY clock.

        `derive` moves `now` on a `run` line and on nothing else, and a run
        with nothing to say writes no line at all. That is what makes the
        replay exact; it also means the journal's clock stands still between
        two events.
        """
        if not self._ran:
            self._ran = True
            self._record({"event": "run", "t": self._now})

    def _checkpoint(self) -> dict:
        snap = dv.snapshot(self._state)
        self._record({"event": dv.CHECKPOINT, "derivation": dv.DERIVATION,
                      "snapshot_sha": dv.sha(snap), "signals": len(snap["signals"])})
        return snap

    # -- the run -----------------------------------------------------------------

    def run(self, *, inject_side=None) -> dict:
        self._now = int(self._clock())
        self._open()
        ecrivain = None
        try:
            self._display()
            if self._demo:
                self._demo_request()
            else:
                self._segment()
                self._retire()
            ecrivain = self._observe()
            #: A SCENARIO'S CHRONOLOGY IS ITS OWN: the demonstration pilot
            #: reads no market while it plays one (mandate MVP 2 T2 §5).
            if not (self._demo and self._state.scenario):
                self._tick()
            if not self._demo:
                self._watch()
            self._observe_expiries()
            if inject_side is not None:
                self._inject(inject_side)
            snap = self._checkpoint() if self._ran else dv.snapshot(self._state)
            if self._transport is not None:
                self._ran_effects = 0
                if self._state.paused_since is None:
                    ecrivain = self._act(snap, ecrivain)
                else:
                    #: PAUSED: no proposal, no expiry, no event message —
                    #: only the loud alert that says so.
                    self._send(snap, only="paused:")
                if self._ran_effects:
                    snap = self._checkpoint()
            if self._render is not None:
                self._render(snap, self.paper_dir)
            self._write_snapshot(snap)
            return snap
        finally:
            if ecrivain is not None:
                ecrivain.close()
            self._writer.close()

    def _write_snapshot(self, snap):
        cible = self.paper_dir / "site" / SNAPSHOT
        cible.parent.mkdir(parents=True, exist_ok=True)
        tmp = cible.with_suffix(".tmp")
        tmp.write_text(json.dumps(snap, sort_keys=True, ensure_ascii=False))
        os.replace(tmp, cible)

    def _ecrivain(self, ecrivain):
        if ecrivain is not None:
            return ecrivain
        return EcrivainPapier(self.approval_dir / INTENTIONS,
                              decisions_path=self.approval_dir / DECISIONS,
                              execution_path=self.paper_dir / EXECUTION,
                              now=lambda: utc(self._now),
                              strategy_id=self._state.driver.get("l4", L4_STRATEGY))

    def _followed(self) -> dict:
        """The identity the journal must run under: the specialist the store
        names (active or suspended), else the EMA driver."""
        suivi = (store.followed(self._agents_dir)
                 if self._agents_dir is not None else None)
        return driver() if suivi is None else agent_identity(suivi)

    def _segment(self):
        """Open a new journal SEGMENT when the active driver is not the one
        the journal was running under. The trades of the previous version
        keep their rules; nothing of theirs is rewritten or recomputed."""
        actif = self._followed()
        if self._state.driver != actif:
            self._record({"event": "driver", "driver": actif, "t": self._now})
            log.info("driver segment: %s (%s)", actif["strategy"],
                     actif["model_version"][:10])

    def _ema_retired(self) -> bool:
        return (self._state.ema_retired is not None
                and not is_agent(self._state.driver))

    def _retire(self):
        """Write the retirement once, while the journal runs under the EMA
        driver; its pending card is invalidated by the same line."""
        if (self._retire_ema and self._state.ema_retired is None
                and not is_agent(self._state.driver)):
            self._record({"event": "driver_retired",
                          "strategy": self._state.driver["strategy"],
                          "t": self._now})
            log.info("driver retired: %s", self._state.driver["strategy"])

    # -- 1 · observe the approval registries -------------------------------------

    def _observe(self):
        lus = {nom: registry.read(self.approval_dir / nom)
               for nom in (INTENTIONS, DECISIONS, MOTIFS)}
        mauvais = [f"{nom} {e['verdict']}" for nom, e in lus.items()
                   if e["verdict"] not in (registry.INTACT, registry.ABSENT)]
        en_pause = self._state.paused_since is not None
        if mauvais and not en_pause:
            self._record({"event": "l4_state", "verdict": "indéterminé",
                          "why": "journal inconsistent (" + ", ".join(mauvais) + ")",
                          "t": self._now})
        elif not mauvais and en_pause:
            self._record({"event": "l4_state", "verdict": "intact", "why": "",
                          "t": self._now})
        if mauvais:
            return None
        ecrivain = None
        decisions = lus[DECISIONS]["lines"]
        for sig in list(self._state.signals):
            if sig["proposal"] != "proposed" or sig["decision"] != PENDING:
                continue
            ident = sig["intention_id"]
            lignes = [l for l in decisions if l.get("intention_id") == ident]
            if any(l.get("event") == "refusée" for l in lignes):
                self._record({"event": "decided", "intention_id": ident,
                              "decision": REJECTED, "seen_at": self._now})
            elif any(l.get("event") == "approuvée" for l in lignes):
                ecrivain = self._consume(sig, lus, ecrivain)
        for ligne in lus[MOTIFS]["lines"]:
            sig = self._state.by_intention(ligne.get("intention_id"))
            if sig is not None and sig["motif"] is None:
                self._record({"event": "motif", "intention_id": sig["intention_id"],
                              "motif": ligne.get("motif"), "seen_at": self._now})
        return ecrivain

    def _display(self) -> None:
        """Journal the configured dashboard address when it is not the one in
        force: a replay then rebuilds every message with its own address."""
        if self._state.dashboard_url != self._dashboard_url:
            self._record({"event": "display", "dashboard_url": self._dashboard_url,
                          "t": self._now})

    def _demo_request(self) -> None:
        """Turn the admin's request into a segment, the candles it needs and
        ONE `demo` line; the request file is removed once recorded."""
        chemin = self.paper_dir / DEMO_REQUEST
        if not chemin.exists():
            return
        demande = json.loads(chemin.read_text())
        suivi = store.followed_version(self._agents_dir, demande["agent_id"],
                                       demande["version"], status="demo")
        identite = {**agent_identity(suivi), "l4": f"demo:{suivi['strategy']}"}
        if self._state.driver != identite:
            self._record({"event": "driver", "driver": identite, "t": self._now})
        if demande.get("scenario"):
            self._demo_scenario(demande["scenario"], suivi)
            chemin.unlink()
            return
        try:
            lu = self._market.candles(self._now, DEMO_LOOKBACK_H)
        except Unavailable as exc:
            self._record({"event": "read_failed", "what": "candles",
                          "why": str(exc), "t": self._now})
            return
        nouvelles = [b for b in lu["closed"] if b[0] not in self._state.candles]
        self._record({"event": "candles", "closed": nouvelles,
                      "current_open": lu["current_open"], "t_read": lu["t_read"],
                      "source": lu["source"]})
        self._read_fees()
        instant = demande.get("t_signal")
        if instant is None:
            trouve = preview.census(families.get(suivi["family"]), *preview.from_market(lu),
                                    suivi["params"], self._now)["latest_setup"]
            instant = trouve["t"] if trouve else None
        if instant is not None:
            self._record({"event": "demo", "t_signal": int(instant), "t": self._now})
        else:
            self._record({"event": "read_failed", "what": "demo",
                          "why": "no setup in the candles served", "t": self._now})
        chemin.unlink()

    def _demo_scenario(self, nom, suivi) -> None:
        """A FIXED NAMED SCENARIO at the chosen version: its data only, the
        version's parameters for the plan; refused with its reason, never
        replaced by other parameters (mandate MVP 2 T2, Result 3)."""
        try:
            scen = scenario.load(nom, network="demo")
            scenario.play(families.get(suivi["family"]), suivi["params"], scen)
        except scenario.ScenarioRefused as exc:
            self._record({"event": "read_failed", "what": "demo", "why": str(exc),
                          "t": self._now})
            return
        for ligne in scenario.inputs(scen, self._now):
            self._record(ligne)
        self._record({"event": "demo", "t_signal": scen["signal_ts"], "t": self._now,
                      "scenario": nom})

    def _refuse(self, ident, raison):
        """A specialist's approval that is not followed: one terminal line,
        with its one short reason (contract MVP 2 §3). Never a wait."""
        self._record({"event": "decided", "intention_id": ident,
                      "decision": APPROVED, "seen_at": self._now,
                      "consumed": None, "not_consumed": raison})

    def _consume(self, sig, lus, ecrivain):
        ident = sig["intention_id"]
        plan = sig.get("plan")
        verdict = juger(lus[INTENTIONS], lus[DECISIONS], ident, utc(self._now))
        if not verdict["consommable"]:
            if self._now > sig["expires"] or "hors de sa fenêtre" in verdict["raison"]:
                self._refuse(ident, "expired" if plan else verdict["raison"])
            return ecrivain
        try:
            #: A DEMONSTRATION'S PRICE IS ITS SETUP CLOSE: its market is the past.
            mid = ({"price": sig["close_ref"], "t_read": self._now,
                    "source": "demonstration · setup close"} if self._demo
                   else self._market.mid())
        except Unavailable as exc:
            if plan is not None:
                self._refuse(ident, "no fresh price")
                return ecrivain
            #: NO MID, NO ENTRY: the approval is consumed at the next run,
            #: while its window is open — never at an invented price.
            self._record({"event": "read_failed", "what": "mid", "why": str(exc),
                          "t": self._now})
            return ecrivain
        if plan is not None:
            #: THE SECOND PRESS IS RE-CHECKED ON A FRESH PRICE: outside the
            #: entry zone, the plan proposed is no longer valid.
            raison = families.get(sig["driver"]["family"]).zone_exit_reason(
                plan, mid["price"])
            if raison:
                self._refuse(ident, raison)
                return ecrivain
        #: A DEMONSTRATION NEVER READS TODAY'S FEES: its trade is priced with
        #: the rates recorded for its own days.
        if not self._demo:
            self._read_fees()
        #: THE JOURNAL FIRST: once the mid is recorded, the trade exists; the
        #: L4 consumption that follows only closes the intention.
        self._record({"event": "decided", "intention_id": ident,
                      "decision": APPROVED, "seen_at": self._now,
                      "consumed": {"t": self._now, "mid": mid},
                      "not_consumed": None})
        ecrivain = self._ecrivain(ecrivain)
        try:
            ecrivain.consume(ident)
            ecrivain.constater_non_envoi(ident, NO_ORDER)
        except Exception as exc:                            # noqa: BLE001
            #: THE TRADE IS RECORDED; the L4 closing is completed by the
            #: next run (`_close_in_l4`), never by a second recording.
            log.error("L4 consumption of %s interrupted: %s", ident, exc)
        return ecrivain

    def _read_fees(self):
        try:
            self._record({"event": "fees", **self._market.fees(self._address)})
        except Unavailable as exc:
            self._record({"event": "read_failed", "what": "fees", "why": str(exc),
                          "t": self._now})

    # -- 2 · the decision tick --------------------------------------------------

    def _tick(self):
        H = floor_hour(self._now)
        if self._now < H + 60 or (self._state.last_tick is not None
                                  and self._state.last_tick >= H):
            return
        if self._ema_retired():
            #: NOTHING TO DECIDE: no market read, the hour is recorded retired.
            self._record({"event": "tick", "t": H, "at": self._now})
            return
        try:
            lu = self._market.candles(self._now)
            nouvelles = [b for b in lu["closed"] if b[0] not in self._state.candles]
            self._record({"event": "candles", "closed": nouvelles,
                          "current_open": lu["current_open"],
                          "t_read": lu["t_read"], "source": lu["source"]})
        except Unavailable as exc:
            self._record({"event": "read_failed", "what": "candles",
                          "why": str(exc), "t": self._now})
        connu = max(self._state.funding) if self._state.funding else None
        depuis = connu + 1 if connu else self._now - FUNDING_BACKFILL_H * HOUR_S
        try:
            lu = self._market.funding(depuis)
            nouvelles = [r for r in lu["rates"] if r[0] not in self._state.funding]
            self._record({"event": "funding", "rates": nouvelles,
                          "t_read": lu["t_read"], "source": lu["source"]})
        except Unavailable as exc:
            self._record({"event": "read_failed", "what": "funding",
                          "why": str(exc), "t": self._now})
        self._read_fees()
        try:
            self._record({"event": "mid", **self._market.mid()})
        except Unavailable as exc:
            self._record({"event": "read_failed", "what": "mid", "why": str(exc),
                          "t": self._now})
        self._record({"event": "tick", "t": H, "at": self._now})

    def _observe_expiries(self) -> None:
        """AN EXPIRY IS OBSERVED, NOT AWAITED (Vincent, 2026-09-23).

        A pending card whose window has closed IS something happening, so
        the run writes its instant and the expiry is derived at once.
        Without this, the journal's clock only moved on the next hourly
        tick: the card kept its buttons for up to an hour, and a press
        answered « Intention expired. » on a screen that still asked for an
        approval. Nothing is invented — the line written is the instant of
        this run, and the replay derives the same expiry from it.
        """
        if any(s["decision"] == PENDING and s["proposal"] == "proposed"
               and self._now > s["expires"] for s in self._state.signals):
            self._mark_run()

    def _watch(self) -> None:
        """While a specialist's card is pending, read the price every run:
        leaving the entry zone invalidates the card at that instant."""
        if any(s.get("plan") and s["decision"] == PENDING
               and s["t_signal"] <= self._now <= s["expires"]
               for s in self._state.signals):
            try:
                self._record({"event": "mid", **self._market.mid()})
            except Unavailable as exc:
                self._record({"event": "read_failed", "what": "mid",
                              "why": str(exc), "t": self._now})

    # -- test injection ------------------------------------------------------------

    def _inject(self, side):
        if side not in (1, -1):
            raise PilotRefusal(f"side {side!r} is neither long nor short")
        if self._state.paused_since is not None:
            raise PilotRefusal("system paused — nothing is injected")
        if self._ema_retired():
            raise PilotRefusal("the EMA strategy is retired — nothing is injected")
        snap = dv.snapshot(self._state)
        if any(s["decision"] == PENDING for s in snap["signals"]):
            raise PilotRefusal("a signal is already awaiting a decision")
        #: SEVERAL TEST POSITIONS MAY BE OPEN AT ONCE (Vincent, 2026-09-23):
        #: « one open test position per driver version » was a constraint of
        #: the pilot, not a product limit — and it blocked a validation
        #: session for as long as the market kept a test trade open. What
        #: replaces it is visibility: the card states the open exposure and
        #: the total risk at stop before the decision, and the dashboard
        #: states it too. Nothing here touches the cumulation rules of real
        #: orders, which live in the execution layer and are untouched.
        if not self._state.candles:
            raise PilotRefusal("no closed candle recorded yet")
        self._record({"event": "inject", "side": side, "t": self._now})

    # -- 4 · act on the snapshot ----------------------------------------------------

    def _effect(self, body):
        self._record(body)
        self._ran_effects += 1

    def _act(self, snap, ecrivain):
        """Propose what is to propose, close in L4, send the messages."""
        for sig in snap["signals"]:
            if sig["proposal"] != "to_propose" or sig["decision"] != PENDING:
                continue
            if self._now >= sig["expires"]:
                self._effect({"event": "propose_failed", "n": sig["n"],
                              "why": "window closed before the proposal", "t": self._now})
                continue
            try:
                ecrivain = self._ecrivain(ecrivain)
                frais = self._state.fees[-1] if self._state.fees else None
                fiche = sealed(dv.fiche_of(sig, now_ts=self._now, fees=frais,
                                           open_positions=_ouvertes(snap)))
                proposee = Emetteur(self._transport, ecrivain, jeton=self._jeton,
                                    chat=self._chat).proposer(
                    fiche, boundary=sig["n"],
                    strategy_id=sig["driver"].get("l4", L4_STRATEGY))
                self._effect({"event": "proposed", "n": sig["n"],
                              "intention_id": proposee["intention_id"],
                              "message_id": proposee["message_id"],
                              "nonce": proposee["nonce"], "fiche": fiche,
                              "t": self._now})
            except Exception as exc:                        # noqa: BLE001
                log.error("proposal of %s failed: %s", sig["label"], exc)
                self._effect({"event": "propose_failed", "n": sig["n"],
                              "why": f"{type(exc).__name__}: {exc}"[:300],
                              "t": self._now})
        ecrivain = self._close_in_l4(dv.snapshot(self._state), ecrivain)
        self._send(dv.snapshot(self._state))
        #: UNE SECONDE PASSE, BORNÉE : un message peut ne devenir dû qu'une
        #: fois le précédent parti — l'écran d'approbation ne s'efface que
        #: lorsque « OPEN » est arrivé. Sans elle, le fil garderait l'écran
        #: une minute de plus, jusqu'au passage suivant.
        self._send(dv.snapshot(self._state))
        return ecrivain

    def _close_in_l4(self, snap, ecrivain):
        """Bring every decided or expired paper intention to its L4 end.

        Consumed approvals already carry `consommée` and their issue; an
        interrupted consumption is completed while its window is open.
        Everything else still live in L4 is expired once its window has
        closed — an expiry is observed, never created early.
        """
        for sig in snap["signals"]:
            consomme = sig["decision"] == APPROVED and bool(sig["consumed"])
            fini = sig["decision"] in (EXPIRED, INVALIDATED, REJECTED) or (
                sig["decision"] == APPROVED and not sig["consumed"])
            if sig["proposal"] != "proposed" or sig["l4_closed"] or not (fini or consomme):
                continue
            ident = sig["intention_id"]
            intentions = registry.read(self.approval_dir / INTENTIONS)
            if fin_locale(intentions, ident)["fin"] == VIVANTE:
                if consomme and juger(intentions, registry.read(
                        self.approval_dir / DECISIONS), ident,
                        utc(self._now))["consommable"]:
                    ecrivain = self._ecrivain(ecrivain)
                    ecrivain.consume(ident)
                    ecrivain.constater_non_envoi(ident, NO_ORDER)
                elif sig.get("invalid_reason") == dv.EMA_RETIRED_REASON:
                    ecrivain = self._ecrivain(ecrivain)
                    ecrivain.invalider(ident, dv.EMA_RETIRED_REASON)
                elif self._now > sig["expires"]:
                    ecrivain = self._ecrivain(ecrivain)
                    ecrivain.expire_fenetre(ident, utc(self._now))
                else:
                    continue
            self._effect({"event": "l4_closed", "n": sig["n"], "t": self._now})
        return ecrivain

    def _send(self, snap, only=""):
        for m in snap["messages"]:
            if m["done"] or not m["key"].startswith(only):
                continue
            try:
                if m["kind"] == "delete":
                    self._transport.delete_message(self._jeton, self._chat,
                                                   m["edit_of"])
                    rendu = {"message_id": m["edit_of"]}
                elif m["kind"] == "edit":
                    self._transport.edit_message_text(self._jeton, self._chat,
                                                      m["edit_of"], m["text"],
                                                      html=True)
                    self._transport.edit_message_reply_markup(
                        self._jeton, self._chat, m["edit_of"], reply_markup=None)
                    rendu = {"message_id": m["edit_of"]}
                else:
                    #: TOUT MESSAGE PAPER PORTE LE BALISAGE DU PRODUIT :
                    #: son rendu échappe chaque valeur interpolée.
                    rendu = self._transport.send_message(
                        self._jeton, self._chat, m["text"],
                        reply_markup=m["keyboard"], silent=m["silent"],
                        html=True)
                self._effect({"event": "sent", "key": m["key"], "ok": True,
                              "message_id": rendu.get("message_id"), "t": self._now})
            except Exception as exc:                        # noqa: BLE001
                log.warning("message %s not sent: %s", m["key"], exc)
                self._effect({"event": "sent", "key": m["key"], "ok": False,
                              "why": f"{type(exc).__name__}"[:120], "t": self._now})


def _ouvertes(snap) -> list:
    """The paper positions open at this moment — the exposure a new card
    must state before a decision is taken (Vincent, 2026-09-23)."""
    return [{"label": s["label"], "side": s["side"],
             "risk": s["recorded"]["stop_loss_gross"]}
            for s in snap["signals"]
            if s["recorded"] and s["recorded"]["status"] == "open"]


def refuse_keys(environ) -> None:
    """No key reaches the pilot: a variable that names one stops it."""
    suspects = sorted(nom for nom in environ
                      if any(motif in nom.upper() for motif in
                             ("PRIVATE", "SECRET", "_KEY", "MNEMONIC", "SEED")))
    if suspects:
        raise PilotRefusal(f"environment carries {suspects} — the paper pilot "
                           f"never runs next to a key")
