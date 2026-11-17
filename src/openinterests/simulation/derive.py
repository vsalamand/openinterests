"""FROM THE RECORDED INPUTS TO THE ONE SNAPSHOT — pure, and therefore replayable.

The paper journal holds INPUTS (what the pilot read or observed: candles,
funding, fees, mids, decision ticks, approval-registry observations, effect
results) and CHECKPOINTS (the sha256 of the snapshot derived at that point).
`derive` folds the inputs, in order, into a state and renders the snapshot:
signals and their decisions, both simulations, positions, performance, the
market bar, the system status and the Telegram messages due. Telegram, the
dashboard and the replay all read this one snapshot.

Nothing here reads a clock, a file or the network: "now" is the instant of
the last `run` line. Replaying the same inputs gives the same snapshots, to
the hash (`replay`).
"""
from __future__ import annotations

import hashlib
import json

from openinterests.specialists import families
from openinterests.specialists.availability import decide
from openinterests.specialists.family import CARD_VALIDITY
from . import engine, strategy_ema
from openinterests.research.paper import telegram_text as tt
from openinterests.research.paper.model import (APPROVED, COIN, DECISION_LABELS, DEMO, DISPLAY, DRIVER_V1, EXPIRED,
                                                HOUR_S, INVALIDATED, L4_SIDES, L4_STRATEGY, LIVE, LOST, MARKET,
                                                NETWORK, PENDING, REJECTED, SIDES, TEST, WON, D, floor_hour, fmt_cash,
                                                fmt_int, fmt_usd, intention_id, is_agent, label, local_time, usd, utc)

SCHEMA = "paper-snapshot/1"
#: THE DERIVATION THAT WROTE A CHECKPOINT. A checkpoint is the sha256 of the
#: snapshot derived at that point; when the derivation itself changes — a new
#: field, a new rule — an older checkpoint can no longer be reproduced, and
#: saying "the replay differs" would be false. The replay therefore compares
#: only the checkpoints written by THIS derivation, copies the others
#: unchanged (so the journal's own chain still matches) and names them.
#: /3 (contract MVP 2): the snapshot names the specialist it follows.
#: /4 (mandate MVP 2 T3 §4): a specialist's verdict goes through the
#: availability filter, and funding reaches the families that declare it.
DERIVATION = "paper-derive/4"
INPUTS = ("run", "candles", "funding", "fees", "mid", "read_failed", "tick",
          "inject", "proposed", "propose_failed", "decided", "motif",
          "l4_closed", "l4_state", "sent", "driver", "demo", "display")
CHECKPOINT = "checkpoint"
#: A message is given up after this many failed sends: never a loop.
SEND_ATTEMPTS = 3
TIMELINE = 60


def canonical(obj) -> bytes:
    return json.dumps(obj, sort_keys=True, ensure_ascii=False,
                      separators=(",", ":")).encode("utf-8")


#: THE EMA DRIVER IS RETIRED (Vincent, 2026-09-30): the reason its pending
#: card carries, on the card, in the message and in the L4 registry.
EMA_RETIRED_REASON = "the EMA strategy was retired"


def sha(obj) -> str:
    return hashlib.sha256(canonical(obj)).hexdigest()


class State:
    def __init__(self, driver_bytes: bytes = b""):
        #: THE SEGMENT IN FORCE. A journal written before the take profit
        #: carries no `driver` line: its signals are `driver-ema-v1`, and they
        #: keep its rules for ever. A `driver` line opens the next segment.
        self.driver = dict(DRIVER_V1)
        self.candles, self.volumes, self.opens, self.funding = {}, {}, {}, {}
        self.fees, self.mid, self.now = [], None, None
        #: L'ADRESSE DU DASHBOARD, FOURNIE, JAMAIS DEVINÉE (Vincent,
        #: 2026-09-24) : elle n'entre dans aucun calcul, ne touche aucune
        #: ligne du journal, et son absence retire simplement le lien.
        self.dashboard_url = None
        self.first_run = None
        self.last_tick, self.crosses, self.ticks = None, [], []
        self.signals = []
        self.streak, self.alerts = 0, []
        self.paused_since, self.pause_reason, self.frozen_horizon = None, "", None
        self.pauses = []
        self.sent = {}
        self.events = []
        #: THE SCENARIO a demonstration journal plays, if any.
        self.scenario = None
        #: THE INSTANT THE EMA DRIVER WAS RETIRED, if it was: from then on no
        #: EMA signal is derived, whatever its candles say.
        self.ema_retired = None

    # -- helpers ---------------------------------------------------------

    def event(self, t, text, sig_label="", candle=None):
        self.events.append({"t": t, "text": text, "signal": sig_label,
                            "candle": candle})

    def by_n(self, n):
        return self.signals[n - 1] if 0 < n <= len(self.signals) else None

    def by_intention(self, ident):
        return next((s for s in self.signals if s["intention_id"] == ident), None)

    def pending(self):
        return [s for s in self.signals if s["decision"] == PENDING]

    def new_signal(self, *, source, side, t_signal, close, expires, reason, extra):
        n = len(self.signals) + 1
        #: A SPECIALIST NEVER REPLACES ITS OWN CARD: it stays silent while one
        #: is pending (`_tick_agent`). The replacement below is the EMA
        #: driver's opposite cross, and it touches EMA cards only.
        for ancien in ([] if "plan" in extra else
                       [s for s in self.pending() if "plan" not in s]):
            #: THE L4 PROPOSER INVALIDATES THE LIVE INTENTION OF THE SAME KEY
            #: when it proposes the next one: the snapshot says the same.
            if ancien["expires"] >= t_signal + (0 if source == TEST else 60):
                ancien.update(decision=INVALIDATED, decided_at=t_signal)
                self.event(t_signal, "invalidated · opposite signal before a decision",
                           ancien["label"])
        sig = {"n": n, "label": label(n), "source": source, "side": side,
               "driver": dict(self.driver),
               "t_signal": t_signal, "close_ref": str(close), "expires": expires,
               "reason": reason, "proposal": "to_propose", "proposal_why": "",
               "intention_id": None, "message_id": None, "nonce": None,
               "fiche": None, "proposed_at": None, "decision": PENDING,
               "decided_at": None, "motif": None, "consumed": None,
               "not_consumed": None, "l4_closed": False, **extra}
        self.signals.append(sig)
        self.event(t_signal, f"signal · {SIDES[side]} · {reason}", sig["label"])
        return sig


# -- folding the inputs --------------------------------------------------------

def _missing(st: State, H, at, why):
    st.streak += 1
    st.ticks.append({"t": H, "status": "missing", "why": why})
    st.event(at, f"no closed candle · {why}", candle=H)
    if st.streak == 3 or (st.streak > 3 and (st.streak - 3) % 6 == 0):
        st.alerts.append({"t": H, "at": at, "streak": st.streak})


def _busy(st: State, strategy, H) -> bool:
    """A pending card, or a trade still followed, of this specialist."""
    for sig in st.signals:
        if sig["driver"].get("strategy") != strategy:
            continue
        if sig["decision"] == PENDING and sig["expires"] >= H:
            return True
        if sig["decision"] == APPROVED and sig["consumed"]:
            rec = _simulate(st, sig, sig["consumed"]["t"],
                            sig["consumed"]["mid"]["price"])
            if rec["status"] == "open":
                return True
    return False


def _tick_agent(st: State, H, at):
    """A decision instant under a specialist: its family's verdict on the
    candles closed at `H`, and a signal carrying the plan in levels."""
    d = st.driver
    if d.get("status") != "active":
        #: SUSPENDED, or a DEMONSTRATION journal: its signals come from a
        #: request of the admin, never from the hour.
        st.ticks.append({"t": H, "status": d.get("status")})
        return
    if d.get("family") not in families.FAMILIES:
        #: ONLY A GIT FAMILY IS EVER FOLLOWED: a draft, or any name the
        #: registry does not hold, has no verdict (mandate T3 §6.6).
        st.ticks.append({"t": H, "status": "refused", "why": "not a family of the product"})
        return
    module = families.get(d["family"])
    if module.VERSION != d["family_version"]:
        #: THE CODE OF THE FAMILY CHANGED UNDER AN ACTIVE VERSION: no verdict
        #: under rules nobody activated. The admin saves a new version.
        st.ticks.append({"t": H, "status": "refused", "why": "family version changed"})
        return
    if H % (module.DECISION_H * HOUR_S):
        #: NOT ONE OF THIS FAMILY'S DECISION HOURS: recorded, no verdict.
        st.ticks.append({"t": H, "status": "no decision hour"})
        return
    verdict = decide(module, H, st.candles, st.volumes, d["params"], st.funding)
    if verdict["status"] == "silent" and verdict["why"] == module.MISSING:
        _missing(st, H, at, verdict["text"])
        return
    st.streak = 0
    if verdict["status"] == "silent":
        st.ticks.append({"t": H, "status": "ok", "side": None, "why": verdict["why"]})
        return
    if _busy(st, d["strategy"], H):
        st.ticks.append({"t": H, "status": "ok", "side": None, "why": "busy"})
        return
    plan = verdict["plan"]
    st.ticks.append({"t": H, "status": "ok", "side": plan["side"]})
    st.new_signal(source=LIVE, side=plan["side"], t_signal=H,
                  close=plan["close_ref"], expires=plan["expires"],
                  reason=f"{d['display']} · 1h close {fmt_int(plan['close_ref'])}",
                  extra={"plan": plan, "facts": verdict["facts"], "tick_at": at})


def _demo(st: State, line):
    """A demonstration (contract MVP 2 §8): the family's verdict at a real
    past decision instant, on the candles recorded in this journal, becomes
    a card that lives its validity from NOW. Its trade is followed from the
    setup close, so it ends on the real candles that followed."""
    d = st.driver
    if line.get("scenario"):
        #: A NAMED SCENARIO EXISTS IN THE DEMONSTRATION NETWORK ONLY: the
        #: product's journal refuses it (mandate MVP 2 T2 §5).
        if d.get("status") != "demo":
            st.event(line["t"], "refused · a named scenario outside the demonstration")
            return
        st.scenario = line["scenario"]
    if d.get("family") not in families.FAMILIES:
        st.event(line["t"], "demonstration refused · not a family of the product")
        return
    module = families.get(d["family"])
    H = line["t_signal"]
    verdict = decide(module, H, st.candles, st.volumes, d["params"], st.funding)
    if verdict["status"] != "setup":
        st.event(line["t"], f"demonstration refused · {verdict.get('text', '')}")
        return
    expire = line["t"] + int(d["params"][CARD_VALIDITY]) * 60
    plan = {**verdict["plan"], "expires": expire}
    st.new_signal(source=DEMO, side=plan["side"], t_signal=H,
                  close=plan["close_ref"], expires=expire,
                  reason=f"{d['display']} · demonstration of {utc(H)}",
                  extra={"plan": plan, "facts": verdict["facts"],
                         "tick_at": line["t"]})


def _watch_zone(st: State, mid: dict):
    """A price read while a specialist's card is pending: outside the entry
    zone, the card is invalidated at that instant, with its one reason."""
    for sig in st.signals:
        plan = sig.get("plan")
        if (plan is None or sig["decision"] != PENDING
                or not sig["t_signal"] <= mid["t_read"] <= sig["expires"]):
            continue
        raison = families.get(sig["driver"]["family"]).zone_exit_reason(
            plan, mid["price"])
        if raison:
            sig.update(decision=INVALIDATED, decided_at=mid["t_read"],
                       invalid_reason=raison)
            st.event(mid["t_read"], f"invalidated · {raison}", sig["label"])


def _retire(st: State, line):
    """The EMA driver retired: its pending cards are invalidated at that
    instant, and no EMA signal is derived after it. Nothing before it is
    touched — its trades keep their rules and their outcomes."""
    st.ema_retired = line["t"]
    st.event(line["t"], f"strategy retired · {line['strategy']}")
    for sig in st.pending():
        if "plan" in sig or sig["expires"] < line["t"]:
            continue
        sig.update(decision=INVALIDATED, decided_at=line["t"],
                   invalid_reason=EMA_RETIRED_REASON)
        st.event(line["t"], f"invalidated · {EMA_RETIRED_REASON}", sig["label"])


def _tick(st: State, line):
    H, at = line["t"], line["at"]
    st.last_tick = H if st.last_tick is None else max(st.last_tick, H)
    if st.paused_since is not None:
        st.ticks.append({"t": H, "status": "paused"})
        return
    if is_agent(st.driver):
        _tick_agent(st, H, at)
        return
    if st.ema_retired is not None:
        st.ticks.append({"t": H, "status": "retired"})
        return
    connues = {t: c for t, c in st.candles.items() if t + HOUR_S <= H}
    verdict = strategy_ema.decide(connues, H)
    if verdict["status"] != "ok":
        st.streak += 1
        st.ticks.append({"t": H, "status": "missing", "why": verdict["why"]})
        st.event(at, f"no closed candle · {verdict['why']}", candle=H)
        if st.streak == 3 or (st.streak > 3 and (st.streak - 3) % 6 == 0):
            st.alerts.append({"t": H, "at": at, "streak": st.streak})
        return
    st.streak = 0
    st.ticks.append({"t": H, "status": "ok", "side": verdict["side"],
                     "d": verdict["d"]})
    if verdict["side"] is None:
        st.event(at, "closed · no cross", candle=H)
        return
    st.crosses.append((H, verdict["side"]))
    st.event(at, f"closed · EMA {'up' if verdict['side'] == 1 else 'down'} cross", candle=H)
    st.new_signal(source=LIVE, side=verdict["side"], t_signal=H,
                  close=verdict["close"], expires=H + HOUR_S + 60,
                  reason=tt.signal_reason(verdict["side"], verdict["close"]),
                  extra={"ema_fast": verdict["ema_fast"],
                         "ema_slow": verdict["ema_slow"], "tick_at": at})


def apply(st: State, line: dict) -> None:
    ev = line.get("event")
    if ev == "run":
        st.now = line["t"]
        st.first_run = st.first_run or line["t"]
    elif ev == "candles":
        for t, o, h, l, c, v in line["closed"]:
            if t not in st.candles:
                st.candles[t] = (D(o), D(h), D(l), D(c))
                st.volumes[t] = D(v)
        if line.get("current_open"):
            t, o = line["current_open"]
            st.opens.setdefault(t, D(o))
    elif ev == "funding":
        for h, r in line["rates"]:
            st.funding.setdefault(h, r)
    elif ev == "fees":
        st.fees.append({k: line[k] for k in ("rate", "address", "t_read", "source")})
    elif ev == "mid":
        st.mid = {k: line[k] for k in ("price", "t_read", "source")}
        _watch_zone(st, st.mid)
    elif ev == "read_failed":
        st.event(line["t"], f"read failed · {line['what']} · {line['why']}")
    elif ev == "tick":
        _tick(st, line)
    elif ev == "demo":
        _demo(st, line)
    elif ev == "display":
        #: THE DASHBOARD ADDRESS IS A JOURNALED INPUT: every message derived
        #: after this line links to it, every message before keeps its own.
        st.dashboard_url = line["dashboard_url"]
    elif ev == "inject":
        if not st.candles:
            st.event(line["t"], "test injection refused · no closed candle yet")
            return
        close = st.candles[max(st.candles)][3]
        st.new_signal(source=TEST, side=line["side"], t_signal=line["t"],
                      close=close, expires=line["t"] + HOUR_S,
                      reason=tt.test_reason(close), extra={})
    elif ev == "proposed":
        sig = st.by_n(line["n"])
        sig.update(proposal="proposed", intention_id=line["intention_id"],
                   message_id=line["message_id"], nonce=line["nonce"],
                   fiche=line["fiche"], proposed_at=line["t"])
        st.event(line["t"], f"signal proposed · {SIDES[sig['side']]}", sig["label"])
    elif ev == "propose_failed":
        sig = st.by_n(line["n"])
        sig.update(proposal="failed", proposal_why=line["why"])
        st.event(line["t"], f"proposal failed · {line['why']}", sig["label"])
    elif ev == "decided":
        sig = st.by_intention(line["intention_id"])
        if sig is None or sig["decision"] != PENDING:
            return
        if line["decision"] == APPROVED:
            sig.update(decision=APPROVED, consumed=line.get("consumed"),
                       not_consumed=line.get("not_consumed"),
                       decided_at=(line["consumed"]["t"] if line.get("consumed")
                                   else line["seen_at"]))
            st.event(sig["decided_at"], "approved · confirmed", sig["label"])
            if sig["consumed"]:
                st.event(sig["decided_at"], "paper position opened · stop set",
                         sig["label"])
        else:
            sig.update(decision=REJECTED, decided_at=line["seen_at"])
            st.event(line["seen_at"], "rejected", sig["label"])
    elif ev == "motif":
        sig = st.by_intention(line["intention_id"])
        if sig is not None:
            sig["motif"] = line["motif"]
    elif ev == "driver":
        st.driver = dict(line["driver"])
        if is_agent(st.driver):
            st.event(line["t"], f"specialist · {st.driver['display']} · "
                                f"v{st.driver['version']} · {st.driver['status']}")
        else:
            st.event(line["t"], f"strategy version · {st.driver['strategy']}"
                                + (f" · take profit {st.driver['target_r']} R"
                                   if st.driver["target_r"] else " · no take profit"))
    elif ev == "driver_retired":
        _retire(st, line)
    elif ev == "l4_closed":
        st.by_n(line["n"])["l4_closed"] = True
    elif ev == "l4_state":
        if line["verdict"] != "intact" and st.paused_since is None:
            st.paused_since, st.pause_reason = line["t"], line["why"]
            st.frozen_horizon = st.last_tick
            st.pauses.append({"t": line["t"], "why": line["why"]})
            st.event(line["t"], f"system paused · {line['why']}")
        elif line["verdict"] == "intact" and st.paused_since is not None:
            st.paused_since, st.pause_reason = None, ""
            st.event(line["t"], "system resumed · registries readable again")
    elif ev == "sent":
        avant = st.sent.get(line["key"], {"ok": False, "attempts": 0})
        st.sent[line["key"]] = {"ok": avant["ok"] or line["ok"],
                                "attempts": avant["attempts"] + 1,
                                "message_id": line.get("message_id")}
    elif ev == CHECKPOINT:
        pass
    else:
        raise ValueError(f"unknown journal event {ev!r}")


# -- the snapshot --------------------------------------------------------------

def _expire(st: State, sig):
    """A signal still pending once its window closed has expired, at its
    expiry. Derived from the instant of the run, never from a clock."""
    if sig["decision"] == PENDING and st.now is not None and st.now > sig["expires"]:
        return EXPIRED, sig["expires"]
    return sig["decision"], sig["decided_at"]


def _horizon(st: State):
    if st.paused_since is not None:
        return st.frozen_horizon
    return st.last_tick


def _exit_for(st: State, side, start_ts, horizon):
    for H, cote in st.crosses:
        if H > start_ts and cote == -side and (horizon is not None and H <= horizon):
            return H
    return None


def _simulate(st: State, sig, start_ts, start_price):
    """One simulation, under the rules of THE SIGNAL'S OWN driver version."""
    horizon = _horizon(st)
    side = sig["side"]
    return engine.simulate(
        side=side, start_ts=start_ts, start_price=start_price,
        candles=st.candles, opens=st.opens,
        exit_decision_ts=(None if sig.get("plan") else
                          _exit_for(st, side, start_ts, horizon)),
        funding=st.funding, fees=st.fees,
        horizon_ts=horizon if horizon is not None else floor_hour(start_ts),
        target_r=sig["driver"]["target_r"], plan=sig.get("plan"))


def _status(st: State, sig) -> str:
    if sig.get("plan") is not None:
        return _status_agent(st, sig)
    d = sig["decision"]
    if d == PENDING:
        return ("Being proposed" if sig["proposal"] == "to_propose"
                else "Awaiting approval · Telegram")
    if d == INVALIDATED:
        return "Nothing opened"
    if d == APPROVED:
        rec = sig["recorded"]
        if rec is None:
            return "Not opened · confirmation not consumed in its window"
        if rec["status"] == "closed":
            issue = "Won" if sig["result"] == WON else "Lost"
            return f"{issue} · {rec['exit_kind']}"
        if st.paused_since is not None:
            return "Paused · not evaluated"
        if rec["gap_at"] is not None or st.streak:
            return "Status unknown"
        #: « Stop active » se lisait comme un ordre posé sur Hyperliquid
        #: (Vincent, 2026-09-23) ; « Open · paper stop » réintroduisait le
        #: mot dans une ligne de valeurs (Vincent, 2026-09-24). L'état seul.
        return "Open"
    ref = sig["reference"]
    if ref["status"] == "closed":
        return f"Hypothetical · {ref['exit_kind']}"
    return "Hypothetical · running"


def _status_agent(st: State, sig) -> str:
    """A specialist's signal, in the words of contract MVP 2 §5 and addendum 1 §7: IN PROGRESS and
    ENDED — never « open » or « closed », which name an observed fill."""
    d = sig["decision"]
    if d == PENDING:
        return ("Being proposed" if sig["proposal"] == "to_propose"
                else "Awaiting approval · Telegram")
    if d == INVALIDATED:
        return f"Invalidated · {sig.get('invalid_reason') or 'nothing followed'}"
    if d == APPROVED:
        rec = sig["recorded"]
        if rec is None:
            return f"Refused · {sig['not_consumed'] or 'not followed'}"
        if rec["status"] == "closed":
            issue = "Won" if sig["result"] == WON else "Lost"
            return f"Ended · {issue} · {rec['exit_kind']}"
        if st.paused_since is not None:
            return "Paused · not evaluated"
        if rec["gap_at"] is not None or st.streak:
            return "Status unknown"
        #: ADDENDUM 1 §7: « In progress » — « Opened » only after an
        #: observed opening, which the test bench never has.
        return "In progress"
    ref = sig["reference"]
    if ref["status"] == "closed":
        return f"Hypothetical · {ref['exit_kind']}"
    return "Hypothetical · running"


def _serie(sims):
    """Cumulative R, drawdown and distribution over closed, complete
    simulations, in the order they closed."""
    faits = sorted(sims, key=lambda p: (p[1]["exit_ts"], p[0]["n"]))
    cumul, pic, dd, serie = D(0), D(0), D(0), []
    for sig, x in faits:
        cumul += D(x["r"])
        pic = max(pic, cumul)
        dd = max(dd, pic - cumul)
        serie.append([x["exit_ts"], str(cumul), str(pic - cumul), sig["n"]])
    n = len(faits)
    return {"n": n, "cum_r": str(cumul), "max_dd_r": str(dd),
            "net_usd": str(usd(sum((D(x["net"]) for _s, x in faits), D(0)))),
            "costs_usd": str(usd(sum((D(x["fees"]) + D(x["funding"])
                                      for _s, x in faits), D(0)))),
            "wins": sum(1 for _s, x in faits if D(x["r"]) > 0),
            "losses": sum(1 for _s, x in faits if D(x["r"]) <= 0),
            "avg_r": str((cumul / n).quantize(D("0.0001"))) if n else None,
            "avg_held_h": (str((D(sum(x["held_s"] for _s, x in faits)) / n / HOUR_S)
                               .quantize(D("0.1"))) if n else None),
            "signals": [sig["n"] for sig, _x in faits],
            "series": serie, "distribution": [x["r"] for _s, x in faits]}


def _closed(sims):
    return [(s, x) for s, x in sims if x and x["status"] == "closed"
            and x.get("r") is not None]


def _performance(signals) -> dict:
    """WHAT COUNTS, AND WHAT NEVER DOES.

    The P&L, the R, the win rate, the drawdown and the curve come from the
    trades you TOOK and that are CLOSED — nothing else. A trade still open is
    neither won nor lost; a rejected or expired signal keeps a HYPOTHETICAL
    result, in its own place, and never enters those numbers.
    """
    pris = [s for s in signals if s["decision"] == APPROVED and s["recorded"]]
    realise = _closed([(s, s["recorded"]) for s in pris])
    ouverts = [(s, s["recorded"]) for s in pris if s["recorded"]["status"] == "open"]
    refuses = _closed([(s, s["reference"]) for s in signals if s["decision"] == REJECTED])
    expires = _closed([(s, s["reference"]) for s in signals if s["decision"] == EXPIRED])
    reference_des_pris = _closed([(s, s["reference"]) for s in pris])

    taken = _serie(realise)
    taken["win_rate_pct"] = (str((D(taken["wins"]) * 100 / taken["n"]).quantize(D("0.1")))
                             if taken["n"] else None)
    impacts = [D(s["delay_impact_r"]) for s, _x in realise
               if s.get("delay_impact_r") is not None]
    decidees = sum(1 for s in signals if s["decision"] in (APPROVED, REJECTED))
    proposees = sum(1 for s in signals if s["decision"] in (APPROVED, REJECTED, EXPIRED))
    return {
        "taken": taken,
        "open": {"n": len(ouverts),
                 "unrealized_r": str(sum((D(x["unrealized_r"]) for _s, x in ouverts
                                          if x.get("unrealized_r") is not None), D(0))),
                 "signals": [s["n"] for s, _x in ouverts]},
        "hypothetical": {REJECTED: _serie(refuses), EXPIRED: _serie(expires)},
        #: The same trades you took, simulated from the signal instant: what
        #: the delay between the signal and your confirmation cost or gained.
        "taken_from_signal": _serie(reference_des_pris),
        "delay_impact_avg_r": (str((sum(impacts) / len(impacts)).quantize(D("0.0001")))
                               if impacts else None),
        "delay_impact_n": len(impacts),
        "decision_rate": [decidees, proposees],
        "counts": {"signals": len(signals), "taken": len(pris),
                   "closed": taken["n"], "open": len(ouverts),
                   "rejected": sum(1 for s in signals if s["decision"] == REJECTED),
                   "expired": sum(1 for s in signals if s["decision"] == EXPIRED),
                   "invalidated": sum(1 for s in signals if s["decision"] == INVALIDATED),
                   "pending": sum(1 for s in signals if s["decision"] == PENDING)},
    }


def _market(st: State):
    if not st.candles:
        return None
    dernier = max(st.candles)
    close = st.candles[dernier][3]
    veille = st.candles.get(dernier - 24 * HOUR_S)
    derniers = [t for t in st.candles if t > dernier - 24 * HOUR_S]
    volume = sum((st.volumes[t] * st.candles[t][3] for t in derniers), D(0))
    taux = st.funding[max(st.funding)] if st.funding else None
    return {"last_close": str(close), "last_close_ts": dernier + HOUR_S,
            "change_24h_pct": (str(((close / veille[3] - 1) * 100).quantize(D("0.01")))
                               if veille else None),
            "volume_24h_usd": str(volume.quantize(D(1))),
            "volume_24h_candles": len(derniers),
            "mid": st.mid, "funding_rate": taux,
            "funding_ts": max(st.funding) if st.funding else None,
            "next_funding_ts": floor_hour(st.now) + HOUR_S if st.now else None}


def _messages(st: State, signals):
    out = []

    def due(key, kind, text, *, silent, keyboard=None, edit_of=None):
        etat = st.sent.get(key, {"ok": False, "attempts": 0})
        out.append({"key": key, "kind": kind, "text": text, "silent": silent,
                    "keyboard": keyboard, "edit_of": edit_of,
                    "done": etat["ok"] or etat["attempts"] >= SEND_ATTEMPTS})

    for sig in signals:
        if sig["proposal"] != "proposed":
            continue
        n = sig["n"]
        if sig.get("plan") is not None:
            _messages_agent(st, sig, due)
            continue
        if sig["decision"] == APPROVED and sig["recorded"] is not None:
            due(f"opened:{n}", "send", tt.opened(
                sig, url=st.dashboard_url, next_decision_ts=(
                    floor_hour(sig["decided_at"]) + HOUR_S + 60)), silent=False)
            #: L'ÉCRAN D'APPROBATION QUITTE LE FIL (Vincent, 2026-09-24) :
            #: « APPROVED · #n / Opening in about a minute » est un état de
            #: passage, et la carte qu'il a remplacée disait déjà le plan
            #: que « OPEN » redit. On ne l'efface qu'une fois « OPEN » parti
            #: — si l'ouverture n'arrive jamais, l'écran reste, seul témoin
            #: visible de la décision. Les registres, eux, gardent tout.
            if st.sent.get(f"opened:{n}", {}).get("ok"):
                due(f"card-opened:{n}", "delete", "", silent=True,
                    edit_of=sig["message_id"])
            if sig["recorded"]["status"] == "closed":
                due(f"closed:{n}", "send",
                    tt.closed(sig, url=st.dashboard_url), silent=False)
        elif sig["decision"] == REJECTED:
            due(f"rejected:{n}", "send", tt.rejected_prompt(sig), silent=True,
                keyboard=tt.reason_keyboard(sig["nonce"]))
        elif sig["decision"] in (EXPIRED, INVALIDATED):
            expire = sig["decision"] == EXPIRED
            due(f"{sig['decision']}:{n}", "send",
                tt.expired(sig) if expire else tt.invalidated(sig), silent=True)
            note = (tt.card_note_expired(sig["decided_at"]) if expire
                    else tt.card_note_invalidated(sig["decided_at"]))
            due(f"card-{sig['decision']}:{n}", "edit",
                tt.card({**sig["fiche"], "strategy_id": L4_STRATEGY}, note=note),
                silent=True, edit_of=sig["message_id"])
    ouvertes = [s for s in signals if s["recorded"] and s["recorded"]["status"] == "open"]
    for alerte in st.alerts:
        due(f"unknown:{alerte['t']}", "send", tt.status_unknown(
            streak=alerte["streak"], positions=ouvertes,
            next_attempt_ts=alerte["t"] + HOUR_S + 60), silent=False)
    for pause in st.pauses:
        due(f"paused:{pause['t']}", "send", tt.paused(reason=pause["why"]), silent=False)
    return out


def _messages_agent(st: State, sig, due):
    """A specialist's thread: IN PROGRESS, then ENDED; REFUSED at the second
    press; an expired or invalidated card loses its buttons and gains one
    short reason — no separate message."""
    n = sig["n"]
    if sig["decision"] == APPROVED and sig["recorded"] is not None:
        due(f"opened:{n}", "send", tt.followed(sig, url=st.dashboard_url),
            silent=False)
        if st.sent.get(f"opened:{n}", {}).get("ok"):
            due(f"card-opened:{n}", "delete", "", silent=True,
                edit_of=sig["message_id"])
        if sig["recorded"]["status"] == "closed":
            due(f"closed:{n}", "send", tt.ended(sig, url=st.dashboard_url),
                silent=False)
    elif sig["decision"] == APPROVED and sig["not_consumed"]:
        due(f"refused:{n}", "send", tt.refused(sig), silent=False)
    elif sig["decision"] == REJECTED:
        due(f"rejected:{n}", "send", tt.rejected_prompt(sig), silent=True,
            keyboard=tt.reason_keyboard(sig["nonce"]))
    elif sig["decision"] in (EXPIRED, INVALIDATED):
        texte = (tt.card_over(sig, "EXPIRED", sig["decided_at"])
                 if sig["decision"] == EXPIRED else
                 tt.card_over(sig, "INVALIDATED", sig["decided_at"],
                              sig.get("invalid_reason")))
        due(f"card-{sig['decision']}:{n}", "edit", texte,
            silent=True, edit_of=sig["message_id"])


def snapshot(st: State) -> dict:
    signals = []
    for brut in st.signals:
        sig = dict(brut)
        sig["decision"], sig["decided_at"] = _expire(st, brut)
        cible = sig["driver"]["target_r"]
        sig["estimate"] = {k: str(v) for k, v in engine.entry(
            sig["side"], sig["close_ref"], cible, sig.get("plan")).items()}
        sig["reference"] = (None if sig["decision"] == INVALIDATED else
                            _simulate(st, sig, sig["t_signal"], sig["close_ref"]))
        sig["recorded"] = None
        if sig["decision"] == APPROVED and sig["consumed"]:
            #: A DEMONSTRATION IS FOLLOWED FROM ITS SETUP CLOSE: its market
            #: is the past, and the real candles after it decide its end.
            debut = ((sig["t_signal"], sig["close_ref"]) if sig["source"] == DEMO
                     else (sig["consumed"]["t"], sig["consumed"]["mid"]["price"]))
            sig["recorded"] = _simulate(st, sig, *debut)
        ref, rec = sig["reference"], sig["recorded"]
        sig["delay_impact_r"] = (str(D(rec["r"]) - D(ref["r"]))
                                 if rec and ref and rec.get("r") is not None
                                 and ref.get("r") is not None
                                 else None)
        #: WON OR LOST BY THE SIGN OF THE NET RESULT, the cause beside it.
        #: A trade still open is neither, and a hypothetical result never
        #: makes a win or a loss.
        rendu = sig["recorded"]
        sig["result"] = (None if not rendu or rendu["status"] != "closed"
                         or rendu.get("r") is None
                         else (WON if D(rendu["r"]) > 0 else LOST))
        sig["status"] = _status(st, sig)
        sig["decision_label"] = DECISION_LABELS[sig["decision"]]
        sig["model_version"] = sig["driver"]["model_version"]
        signals.append(sig)
    live = [s for s in signals if s["source"] == LIVE]
    essais = [s for s in signals if s["source"] == TEST]
    positions = [s["n"] for s in signals if s["recorded"] and s["recorded"]["status"] == "open"]
    etat = {"system": "paused" if st.paused_since is not None else "online",
            "paused_since": st.paused_since, "paused_reason": st.pause_reason,
            "data": "delayed" if st.streak else "up to date",
            "unknown_streak": st.streak, "last_tick": st.last_tick,
            "last_candle_close": (max(st.candles) + HOUR_S) if st.candles else None,
            "next_decision": (floor_hour(st.now) + HOUR_S + 60) if st.now else None,
            "first_run": st.first_run}
    return {
        "schema": SCHEMA, "generated_at": st.now,
        "model_version": st.driver["model_version"], "driver": st.driver,
        "strategy": {"id": st.driver["strategy"],
                     "l4": st.driver.get("l4", L4_STRATEGY),
                     "version": st.driver["version"],
                     "display": st.driver.get("display", DISPLAY),
                     "specialist": is_agent(st.driver),
                     "status": st.driver.get("status", "active"),
                     "coin": COIN, "market": MARKET, "network": NETWORK,
                     "target_r": st.driver["target_r"]},
        "status": etat, "market": _market(st), "signals": signals,
        "positions": positions,
        #: TROIS PORTÉES, UN SEUL AGRÉGATEUR (Vincent, 2026-09-23) : la
        #: performance ordinaire (hors test), celle des seuls tests, et le
        #: tout. Les trois passent par `_performance` : aucun chiffre n'est
        #: recalculé ailleurs, donc aucun ne peut diverger.
        "performance": {"live": _performance(live), TEST: _performance(essais),
                        "all": _performance(signals)},
        "ticks": st.ticks[-48:], "events": st.events[-TIMELINE:],
        "messages": _messages(st, signals),
    }


def derive(lines, driver_bytes: bytes, *, dashboard_url=None) -> dict:
    st = State(driver_bytes)
    st.dashboard_url = dashboard_url
    for line in lines:
        apply(st, line)
    return snapshot(st)


def _exposure(positions, risque) -> str:
    """`exposure_after`: the paper positions already open, and the total risk
    at stop with this signal — or that there is none."""
    ouvertes = list(positions)
    if not ouvertes:
        return "none — no other paper position open"
    total = sum((D(p["risk"]) for p in ouvertes), risque)
    #: UN LIBELLÉ ET UN MONTANT (Vincent, 2026-09-24) : la puce prend la
    #: forme des autres — un nom court, deux points, le chiffre. « If
    #: confirmed: total risk at stops » expliquait ce qui allait se passer ;
    #: la ligne dit ce que coûtent tous les stops ensemble, rien de plus.
    #: Le chiffre, lui, ne disparaît jamais.
    return f"All stops: {fmt_usd(-total)}"


def fiche_of(sig: dict, *, now_ts: int, fees: "dict | None",
             open_positions=()) -> dict:
    """The unsealed L4 fiche of a paper signal: every field of the closed
    whitelist, honest about paper — no account, no order, no capital.

    `open_positions` are the paper positions already open at that moment:
    `exposure_after` then NAMES them and the total risk at stop, this signal
    included (Vincent, 2026-09-23). A card can arrive while a position is
    open, and the decision needs that number before it is taken.
    """
    from openinterests.research.machine.execution import client_id
    if sig.get("plan") is not None:
        demo = sig["source"] == DEMO
        return _fiche_agent(sig, now_ts=now_ts, fees=fees,
                            open_positions=() if demo else open_positions,
                            network=DEMO if demo else NETWORK,
                            prefix=DEMO if demo else "paper")
    cible_r = sig["driver"]["target_r"]
    est = engine.entry(sig["side"], sig["close_ref"], cible_r)
    frais = (f"{fees['rate']} per side · {fees['source']} read {utc(fees['t_read'])}"
             if fees else "not read yet — the simulation stays incomplete until it is")
    #: THE TARGET TRAVELS IN THE CLOSED WHITELIST, in the two fields made for
    #: it: what the trade aims at, and what that aim is worth before costs.
    #: No field is added to the fiche (`MACHINE-V2.md` §2quinquies.2).
    if cible_r is None:
        objectif = "opposite EMA cross, or stop"
        gain = "not claimed — exploratory strategy"
    else:
        objectif = (f"take profit {est['target']} ({cible_r} R) · or an "
                    f"opposite EMA cross, or the stop")
        gain = (f"{usd(est['size'] * abs(est['target'] - est['fill'])).quantize(D('0.01'))} "
                f"({cible_r} R) planned at the target, before costs")
    risque = usd(est["size"] * abs(est["fill"] - est["stop"])).quantize(D("0.01"))
    return {
        "account": "paper — no order account, no key", "coin": COIN,
        "cloid": client_id(L4_STRATEGY, COIN, sig["n"], "open"),
        "exposure_after": _exposure(open_positions, risque),
        "expected_return": gain, "fees": frais,
        "funded_capital": 0.0, "funding": "hourly fundingHistory rates, recorded",
        "hash": "", "intention_id": intention_id(sig["n"], now_ts),
        "limit_px": float(est["fill"]), "network": NETWORK,
        "not_after": utc(sig["expires"]), "not_before": utc(now_ts),
        "notional_estimate": float(est["notional"]),
        "objective": objectif,
        "order_type": "none — paper, simulated fill",
        "quantity": float(est["size"]), "reason": sig["reason"],
        "risk_to_stop": str(risque),
        "side": L4_SIDES[sig["side"]],
        "stop_rule": f"{est['stop']} · 2 % from the simulated fill, never moved",
        "unbounded_residual": "none — paper",
    }


def _fiche_agent(sig: dict, *, now_ts: int, fees, open_positions=(),
                 network: str = NETWORK, prefix: str = "paper", module=None) -> dict:
    """The fiche of a specialist's card. The closed whitelist carries it
    whole: `reason` holds the specialist, its observed facts and its
    labelled reading, line by line; `objective` the fixed target, the entry
    zone and the exits; `stop_rule` the stop level. No field is added."""
    from openinterests.research.machine.execution import client_id
    d, plan, side = sig["driver"], sig["plan"], sig["side"]
    #: A DRAFT'S CARD (mandate T3 §3.3) comes with its texts as data, in a
    #: stand-in: the draft's code is never loaded here.
    module = module or families.get(d["family"])
    est = engine.entry(side, sig["close_ref"], plan=plan)
    risque = usd(est["size"] * abs(est["fill"] - est["stop"])).quantize(D("0.01"))
    gain = usd(est["size"] * abs(est["target"] - est["fill"])).quantize(D("0.01"))
    faits = module.describe(sig["facts"], side, price=fmt_int, clock=local_time)
    #: ONE RATIO BASE: from the estimated entry, as the rule and the replay.
    ratio = (abs(est["target"] - est["fill"]) / abs(est["fill"] - est["stop"])
             ).quantize(D("0.01")).normalize()
    raison = "\n".join([f"{d['display']} · v{d['version']}",
                        *[f"• {f}" for f in faits], module.reading(side)])
    sens = "below" if side == 1 else "above"
    objectif = (f"target {est['target']} ({ratio} R) · entry zone "
                f"{D(plan['zone_low']).quantize(D('0.01'))}–"
                f"{D(plan['zone_high']).quantize(D('0.01'))} · rule exit on a 1h "
                f"close {sens} {D(plan['rule_exit_level']).quantize(D('0.01'))} · "
                f"time stop {utc(plan['time_stop_ts'])}")
    frais = (f"{fees['rate']} per side · {fees['source']} read {utc(fees['t_read'])}"
             if fees else "not read yet — the simulation stays incomplete until it is")
    cle = f"{prefix}:{d['strategy']}"
    if network == DEMO:
        #: A DEMONSTRATION STATES ITS HISTORICAL SETUP apart from its own time.
        objectif += f" · setup {utc(sig['t_signal'])}"
    return {
        "account": f"{network} — no order account, no key", "coin": COIN,
        "cloid": client_id(cle, COIN, sig["n"], "open"),
        "exposure_after": _exposure(open_positions, risque),
        "expected_return": f"{gain} ({ratio} R) planned at the target, "
                           f"before costs",
        "fees": frais, "funded_capital": 0.0,
        "funding": "hourly fundingHistory rates, recorded", "hash": "",
        "intention_id": intention_id(sig["n"], now_ts, f"{prefix}-{d['strategy']}"),
        "limit_px": float(est["fill"]), "network": network,
        "not_after": utc(sig["expires"]), "not_before": utc(now_ts),
        "notional_estimate": float(est["notional"]), "objective": objectif,
        "order_type": f"none — {network}, no order is sent",
        "quantity": float(est["size"]), "reason": raison,
        "risk_to_stop": str(risque), "side": L4_SIDES[side],
        "stop_rule": f"{est['stop']} · beyond the setup candle's extreme, never moved",
        "unbounded_residual": f"none — {network}",
    }


def initial_url(lines):
    """The address in force BEFORE the journal's first `display` line.

    A journal written before the address was journaled holds checkpoints
    derived with an address nobody recorded; the pilot records its address
    at its first run on this code, before any address change could happen,
    so that first recorded value is the one those checkpoints used."""
    return next((l["dashboard_url"] for l in lines if l.get("event") == "display"),
                None)


def replay(lines, driver_bytes: bytes, *, dashboard_url=None) -> dict:
    """Replay a journal from its recorded inputs alone, never the network.

    Every checkpoint is recomputed from the inputs before it; the replayed
    journal (inputs copied, checkpoints recomputed, chain rebuilt) must end
    on the same hash as the original.
    """
    from openinterests.research.machine.l4 import registry

    st = State(driver_bytes)
    #: THE ADDRESS THE PILOT PUT IN ITS LINKS is read from the journal
    #: (`display` lines); `dashboard_url` only overrides the value in force
    #: before the first of them.
    st.dashboard_url = dashboard_url if dashboard_url is not None else initial_url(lines)
    ecarts, anterieurs, precedent = [], 0, registry.GENESIS
    for numero, ligne in enumerate(lines):
        corps = {k: v for k, v in ligne.items() if k not in registry.CHAIN}
        if corps.get("event") == CHECKPOINT:
            if corps.get("derivation") != DERIVATION:
                #: WRITTEN BY AN EARLIER DERIVATION: copied as it is, counted,
                #: never called a mismatch.
                anterieurs += 1
            else:
                attendu = sha(snapshot(st))
                if attendu != corps.get("snapshot_sha"):
                    ecarts.append({"line": numero, "recorded": corps.get("snapshot_sha"),
                                   "replayed": attendu})
                corps = {**corps, "snapshot_sha": attendu}
        else:
            apply(st, corps)
        rejouee = {**corps, "seq": numero, "prev_sha256": precedent}
        rejouee["sha"] = registry._sha(rejouee)
        precedent = rejouee["sha"]
    original = lines[-1]["sha"] if lines else registry.GENESIS
    verifies = sum(1 for l in lines if l.get("event") == CHECKPOINT
                   and l.get("derivation") == DERIVATION)
    return {"identical": not ecarts and precedent == original,
            "mismatches": ecarts, "checkpoints_verified": verifies,
            "checkpoints_from_an_earlier_derivation": anterieurs,
            "journal_sha": original, "replayed_sha": precedent,
            "lines": len(lines), "snapshot": snapshot(st)}
