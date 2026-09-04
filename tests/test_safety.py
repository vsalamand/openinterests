"""LA MISE À PLAT ET LE COUPE-CIRCUIT — clause par clause, hors ligne.

`MACHINE-V2.md` §2ter.2.6 *(a)–(g)*, §2quater.2.6 et le lot **L2** de
§2quater.6. Chaque test matérialise UNE clause, et son nom dit laquelle.

LE CONTRE-EXEMPLE QUI IMPOSE L'ORDRE (§2ter.2.6)
-------------------------------------------------
Intention écrite, ordre accepté, accusé perdu, `orderStatus(cloid)` rend
`unknownOid`, position lue nulle, sortie reduce-only qui ne fait rien —
puis l'ordre d'ouverture toujours vivant se remplit. Une position existe
alors que la machine se croit plate ET bloquée.

La question n'est donc pas « la position est-elle nulle ? » mais
**« existe-t-il encore une intention non reduce-only capable de créer une
position ? »**. D'où l'ordre : bloquer, inventorier, neutraliser,
réconcilier, relire.

CE QUE CES TESTS N'ASSÈRENT PAS
--------------------------------
Aucune sonde, aucun testnet, aucun appel réel. Le transport est injecté et
compte ce qu'il reçoit : c'est l'oracle de « rien n'est parti » et de « la
neutralisation a eu lieu AVANT la lecture qui conclut ».

AUCUNE LIGNE DE CODE DE LA COUCHE DE SÛRETÉ REJETÉE (#409) N'EST REPRISE.
Ses trois constats sont ici des tests, jamais une base.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from openinterests.research.machine import execution as X        # noqa: E402
from openinterests.research.machine import safety as S           # noqa: E402
from tests.crash_harness import crash_after                      # noqa: E402

CAND = "M1-C1-V2"
BOUNDARY = 1788336000
OID = 991_733

#: L'erreur documentée de `cancelByCloid`. Elle couvre TROIS faits
#: contraires sous une seule chaîne — jamais une preuve (§2ter.2.6 *(c)*).
CANCEL_ERROR = "Order was never placed, already canceled, or filled."


class FakeExchange:
    """L'exchange, piloté fait par fait, et qui NOTE L'ORDRE DES APPELS.

    La suite des verbes reçus est l'oracle de §2ter.2.6 *(d)* : « la
    lecture qui compte est celle d'APRÈS la neutralisation ».
    """

    def __init__(self):
        self.placed, self.cancelled, self.consulted = [], [], []
        self.calls: list = []
        self.snapshots = 0
        self.place_outcome = "accepted"
        #: L'exchange donne un `oid` NEUF à chaque acceptation : deux
        #: intentions sous la même identité d'exchange sont refusées par le
        #: noyau (L1), et une doublure qui les confond ne teste plus rien.
        self.next_oid, self.oids = OID, {}
        self.place_filled = None
        self.cancel_outcome = "accepted"
        self.snapshot_outcome = "accepted"
        self.unavailable = False
        self.open_rows, self.positions, self.fills = [], [], []
        self.statuses: dict = {}
        #: Ce que l'exchange fait pendant qu'on le neutralise (§2ter.2.6
        #: *(g)*) : une fonction appelée à chaque annulation reçue.
        self.while_cancelling = None
        #: … et ce qu'il fait quand un ordre lui arrive.
        self.on_place = None

    def _guard(self):
        if self.unavailable:
            raise X.TransportUnavailable("rien à signer — rien n'a été demandé")

    def place(self, order):
        self._guard()
        self.calls.append(("place", order["cloid"]))
        self.placed.append(dict(order))
        out = {"outcome": self.place_outcome}
        if self.place_outcome == "accepted":
            self.oids[order["cloid"]] = out["oid"] = self.next_oid
            self.next_oid += 1
            if self.place_filled is not None:
                out["filled_qty"] = self.place_filled
        if self.on_place is not None:
            self.on_place(self, order)
        return out

    def cancel(self, cloid, coin):
        self._guard()
        self.calls.append(("cancel", cloid))
        self.cancelled.append((cloid, coin))
        if self.while_cancelling is not None:
            self.while_cancelling(self, cloid)
        return {"outcome": self.cancel_outcome}

    def order_status(self, cloid):
        self._guard()
        self.calls.append(("status", cloid))
        self.consulted.append(cloid)
        return dict(self.statuses.get(
            cloid, {"outcome": "accepted", "status": "unknownOid",
                    "oid": None}))

    def snapshot(self):
        self._guard()
        self.calls.append(("snapshot", None))
        self.snapshots += 1
        if self.snapshot_outcome != "accepted":
            return {"outcome": self.snapshot_outcome}
        return {"outcome": "accepted",
                "open": [dict(r) for r in self.open_rows],
                "positions": [dict(p) for p in self.positions],
                "fills": (None if self.fills is None
                          else [dict(f) for f in self.fills])}

    # -- mise en scène --------------------------------------------------
    def says(self, cloid, status, oid="l'oid rendu à l'acceptation"):
        self.statuses[cloid] = {
            "outcome": "accepted", "status": status,
            "oid": self.oids.get(cloid) if isinstance(oid, str) else oid}

    def flat(self):
        self.positions, self.fills, self.open_rows = [], [], []


class Clock:
    """Une horloge qu'on avance à la main. Un test qui dort est un test
    qui ment sur ce qu'il mesure."""

    def __init__(self, t=1_000_000.0):
        self.t = t

    def __call__(self):
        return self.t

    def tick(self, seconds):
        self.t += seconds


def _in_service(journal, transport, candidate=CAND):
    """Un exécuteur MIS EN SERVICE, explicitement.

    Le coupe-circuit est ARMÉ PAR DÉFAUT : une machine qui n'a jamais rien
    journalisé n'a jamais rien désarmé non plus. Ces tests-ci portent sur
    autre chose, alors le désarmement est écrit ici — visible, comme il
    l'est en production, jamais implicite.
    """
    journal.append({"event": "unblock", "why": "mise en service (test)",
                    "candidate": candidate})
    return X.Executor(journal, transport, candidate=candidate)


@pytest.fixture
def kit(tmp_path):
    x = FakeExchange()
    clock = Clock()
    e = _in_service(X.Journal(tmp_path / "orders.jsonl"), x)
    return S.Safety(e, cadence_s=60.0, now=clock), e, x, clock


def _opened(e, x, coin="BTC", qty=1.0, side=1, boundary=BOUNDARY, filled=None):
    x.place_filled = filled
    out = e.open_position(coin=coin, side=side, qty=qty, boundary=boundary)
    x.place_filled = None
    return out["cloid"]


def _events(e):
    return [ln["event"] for ln in e.journal.read()]


# ============================================================================
# Le coupe-circuit — armé par défaut, et une raison de plus vaut mieux
# ============================================================================

def test_a_journal_that_cannot_be_read_leaves_the_breaker_armed(tmp_path):
    """« Absent / illisible / tronqué = armé. » Un coupe-circuit dont on ne
    sait pas lire l'état est armé : c'est le seul sens qui ne coûte rien
    quand on se trompe."""
    path = tmp_path / "torn.jsonl"
    path.write_text('{"event": "target", "cloid": "0x1"}\n{"event": "bl',
                    encoding="utf-8")
    guard = S.Safety(_in_service(X.Journal(path), FakeExchange()))
    assert guard.armed() is True


@pytest.mark.parametrize("state", ["absent", "vide"])
def test_a_machine_that_never_disarmed_is_armed(tmp_path, state):
    """COUPE-CIRCUIT ARMÉ PAR DÉFAUT (§2quater.6, lot L2) — et « absent /
    illisible / tronqué = armé » ne connaît aucune exception.

    REMPLACE `test_a_journal_with_nothing_in_it_does_not_arm_by_itself`,
    dont l'oracle contredisait la spec gelée : il exigeait qu'un journal
    vide LAISSE PASSER. Une machine qui n'a jamais rien journalisé n'a
    jamais rien désarmé non plus ; c'est le désarmement qui est un fait
    positif, pas l'armement.

    L'armement n'a donc AUCUNE écriture à faire au démarrage : il est
    l'absence d'un désarmement. Une ligne à écrire au lancement serait
    elle-même une fenêtre — entre le démarrage du processus et son
    `fsync`, la machine serait ouverte.
    """
    path = tmp_path / f"{state}.jsonl"
    if state == "vide":
        path.write_text("", encoding="utf-8")
    guard = S.Safety(X.Executor(X.Journal(path), FakeExchange(),
                                candidate=CAND), now=Clock())
    assert guard.armed() is True, state
    assert guard.executor.journal.read() == [], (
        "l'armement par défaut a écrit quelque chose")


@pytest.mark.parametrize("state", ["absent", "vide"])
def test_no_opening_reaches_the_transport_before_an_explicit_disarm(
        tmp_path, state):
    """L'EFFET, MESURÉ AU COMPTEUR DU TRANSPORT. Tant qu'aucun désarmement
    explicite n'a été journalisé, aucune intention non reduce-only ne
    part — et le désarmement, lui, ouvre la porte."""
    path = tmp_path / f"{state}.jsonl"
    if state == "vide":
        path.write_text("", encoding="utf-8")
    x = FakeExchange()
    e = X.Executor(X.Journal(path), x, candidate=CAND)
    guard = S.Safety(e, now=Clock())

    with pytest.raises(X.ExecutionRefusal):
        e.open_position(coin="BTC", side=1, qty=1.0, boundary=BOUNDARY)
    assert x.placed == [], state

    guard.disarm(why="mise en service explicite")
    e.open_position(coin="BTC", side=1, qty=1.0, boundary=BOUNDARY)
    assert len(x.placed) == 1, state


def test_arming_reaches_the_disk_before_anything_else_happens(tmp_path):
    """§2ter.2.6 *(a)* — « la ligne `block` est DURABLE avant toute autre
    action ». L'oracle est le fichier, relu au moment exact où le premier
    verbe atteint le transport."""
    x = FakeExchange()
    path = tmp_path / "o.jsonl"
    _opened(_in_service(X.Journal(path), x), x)

    seen = []
    real_cancel = x.cancel

    with crash_after(10 ** 6, root=tmp_path):
        def watched(cloid, coin):
            seen.append(path.read_text(encoding="utf-8"))
            return real_cancel(cloid, coin)

        x.cancel = watched
        e = _in_service(X.Journal(path), x)
        S.Safety(e, now=Clock()).flatten(why="test")

    assert seen, "aucune neutralisation n'a été tentée"
    assert '"event": "block"' in seen[0], (
        "le coupe-circuit n'était pas sur le disque quand la première "
        "action est partie")


@pytest.mark.parametrize("coin", ["BTC", "ETH"])
def test_an_armed_breaker_lets_no_new_exposure_reach_the_transport(kit, coin):
    """§2ter.2.6 *(a)* — « dès lors aucune intention non reduce-only ne
    part » (#407 P5 étendu : L'ORACLE EST LE COMPTEUR DU TRANSPORT, pas le
    refus levé). Et ça vaut sur TOUS les coins : le coupe-circuit n'est pas
    une indétermination de plus, il est machine-wide."""
    guard, e, x, _c = kit
    guard.arm(why="test")
    sent = len(x.placed)
    with pytest.raises(X.ExecutionRefusal):
        e.open_position(coin=coin, side=1, qty=1.0, boundary=BOUNDARY)
    assert len(x.placed) == sent


def test_an_armed_breaker_still_lets_a_reduce_only_order_out(kit):
    """Un garde qui empêche de se mettre à plat est un piège. La sortie et
    la re-protection sont reduce-only : elles ne peuvent pas créer
    d'exposition, et elles restent permises."""
    guard, e, x, _c = kit
    _opened(e, x, qty=2.0, filled=2.0)
    guard.arm(why="test")
    x.positions = [{"coin": "BTC", "net": 2.0}]

    sent = len(x.placed)
    e.protect(coin="BTC", boundary=BOUNDARY, trigger_px=50000.0)
    e.close_position(coin="BTC", boundary=BOUNDARY)
    assert len(x.placed) == sent + 2
    assert all(o["reduce_only"] for o in x.placed[sent:])


def test_the_breaker_lifts_only_by_its_own_verb(kit):
    """Le vocabulaire d'origine opérateur est fermé à deux verbes
    (§2ter.2.5). `unblock` lève le coupe-circuit ; rien d'autre ne le
    lève, et surtout pas une réconciliation qui se passe bien."""
    guard, e, x, _c = kit
    guard.arm(why="test")
    x.flat()
    e.reconcile()
    assert guard.armed() is True
    guard.disarm(why="test")
    assert guard.armed() is False


def test_no_operator_verb_can_make_an_order_never_landed(kit):
    """§2ter.2.5 — Vincent peut ordonner flat + BLOCK ; il ne peut pas
    CRÉER UN FAIT D'EXCHANGE. Après une mise à plat, un ordre INDÉTERMINÉ
    est encore INDÉTERMINÉ."""
    guard, e, x, _c = kit
    cid = X.client_id(CAND, "BTC", BOUNDARY, "open")
    x.place_outcome = "unknown"
    with pytest.raises(X.ExecutionRefusal):
        e.open_position(coin="BTC", side=1, qty=1.0, boundary=BOUNDARY)
    x.place_outcome = "accepted"
    x.flat()

    guard.flatten(why="ordre de Vincent")
    assert e.orders()[cid]["undetermined"] is True
    assert not [ln for ln in e.journal.read() if ln["event"] == "closed"]


# ============================================================================
# §2ter.2.6 *(b)* · l'inventaire vient du JOURNAL, jamais des ordres ouverts
# ============================================================================

def test_the_inventory_comes_from_the_journal_and_not_from_the_open_orders(
        kit):
    """§2ter.2.6 *(b)* — « la liste vient du journal, JAMAIS de `openOrders`
    seul ». Un exchange qui ne montre plus l'ordre ne prouve pas qu'il est
    mort : le plafond et la complétude de `openOrders` ne sont pas
    documentés (classe D)."""
    guard, e, x, _c = kit
    cid = _opened(e, x)
    x.flat()                                  # l'exchange ne montre rien

    report = guard.flatten(why="test")
    assert cid in report["inventory"]
    assert (cid, "BTC") in x.cancelled, "l'ordre n'a pas été neutralisé"


def test_a_reduce_only_intention_is_never_in_the_inventory(kit):
    """§2ter.2.6 *(b)* — l'inventaire est celui des intentions NON
    reduce-only : celles qui peuvent CRÉER une position. Une sortie ne
    peut qu'en réduire une ; l'annuler serait retirer le seul ordre qui
    travaille dans le bon sens."""
    guard, e, x, _c = kit
    _opened(e, x, qty=2.0, filled=2.0)
    x.positions = [{"coin": "BTC", "net": 2.0}]
    stop = e.protect(coin="BTC", boundary=BOUNDARY, trigger_px=50000.0)

    report = guard.flatten(why="test")
    assert stop["cloid"] not in report["inventory"]


@pytest.mark.parametrize("status", ["open", "triggered", "unknownOid",
                                    "quelqueChoseDeNeuf"])
def test_an_outcome_that_is_not_positively_terminal_stays_in_the_inventory(
        kit, status):
    """§2ter.2.6 *(b)* — « toute intention journalisée non reduce-only dont
    l'issue n'est PAS positivement terminale et réconciliée » : accusé
    perdu, `unknownOid`, `open`, `triggered`, statut non classé, désaccord
    livre/exchange."""
    guard, e, x, _c = kit
    cid = _opened(e, x)
    x.says(cid, status)
    x.flat()
    assert cid in guard.flatten(why="test")["inventory"], status


# ============================================================================
# §2ter.2.6 *(c)* · neutraliser — et aucune réponse ne libère l'ordre
# ============================================================================

@pytest.mark.parametrize("answer", ["rejected", "unknown"])
def test_no_cancel_answer_frees_an_order(kit, answer):
    """§2ter.2.6 *(c)* — « l'erreur documentée couvre TROIS faits
    contraires sous une seule chaîne et ne prouve ni annulation, ni
    absence, ni fill ; une réponse absente ou illisible ne prouve rien.
    AUCUNE de ces réponses ne libère l'ordre. »"""
    guard, e, x, _c = kit
    cid = _opened(e, x)
    x.cancel_outcome = answer
    x.flat()

    report = guard.flatten(why="test")
    assert report["flat"] is False, answer
    assert cid in report["still_live"], answer
    assert e.orders()[cid]["closed"] is None, answer


def test_a_cancel_that_succeeds_is_an_acknowledgement_to_reconcile(kit):
    """§2ter.2.6 *(c)* — « la réponse `success` est un ACCUSÉ d'annulation à
    réconcilier ». Elle ne clôt pas l'affaire toute seule : le sort de
    l'ordre se lit en *(d)*, jamais dans la réponse à l'annulation."""
    guard, e, x, _c = kit
    cid = _opened(e, x)
    x.flat()                                  # et l'exchange reste muet

    report = guard.flatten(why="test")
    assert (cid, "BTC") in x.cancelled
    assert report["flat"] is False, (
        "une annulation acceptée a suffi à déclarer plat")


def test_the_dead_mans_switch_is_never_assumed_available(kit):
    """§2ter.2.6 *(g)* — `scheduleCancel` n'est « ni supposé disponible ni
    supposé suffisant ». La mise à plat ne l'appelle pas : ce que le
    transport ne porte pas, la mise à plat ne l'invoque pas."""
    guard, _e, x, _c = kit
    guard.flatten(why="test")
    assert not hasattr(x, "schedule_cancel_called")
    assert all(verb in ("place", "cancel", "status", "snapshot")
               for verb, _ in x.calls), x.calls


# ============================================================================
# §2ter.2.6 *(d)* · la lecture qui compte est celle d'APRÈS
# ============================================================================

def test_the_reading_that_concludes_comes_after_the_neutralisation(kit):
    """§2ter.2.6 *(d)* — « la lecture qui compte est celle d'APRÈS la
    neutralisation ». L'oracle est la SUITE des verbes reçus par le
    transport : une position lue avant l'annulation ne dit rien d'un ordre
    qui peut encore se remplir après elle."""
    guard, e, x, _c = kit
    cid = _opened(e, x)
    x.flat()
    guard.flatten(why="test")

    verbs = [v for v, _ in x.calls]
    assert "cancel" in verbs, x.calls
    first_cancel = verbs.index("cancel")
    assert any(v in ("snapshot", "status") for v in verbs[first_cancel:]), (
        f"aucune lecture après la neutralisation : {x.calls}")
    assert ("status", cid) in x.calls[first_cancel:], (
        f"l'ordre neutralisé n'a pas été relu après : {x.calls}")


def test_a_persistent_unknown_identifier_never_becomes_flat(kit):
    """§2ter.2.6 *(d)* — « `unknownOid` persistant → l'ordre reste
    INDÉTERMINÉ et le coin bloqué, la boucle reprend à la cadence de la
    surveillance, JAMAIS convertie »."""
    guard, e, x, _c = kit
    cid = _opened(e, x)
    x.flat()                                  # `unknownOid` par défaut

    for _ in range(3):
        report = guard.flatten(why="test")
        assert report["flat"] is False
        assert report["state"] == "undetermined"
        assert report["armed"] is True
    assert e.orders()[cid]["undetermined"] is True


def test_a_rejected_status_after_neutralisation_establishes_the_absence(kit):
    """§2ter.2.6 *(d)* — « classe *Rejeté* → absence établie ». C'est le
    seul chemin, avec le refus à l'envoi, par lequel un ordre quitte
    l'inventaire."""
    guard, e, x, _c = kit
    cid = _opened(e, x)
    x.says(cid, "tickRejected")
    x.flat()

    report = guard.flatten(why="test")
    assert cid not in report["still_live"]
    assert report["flat"] is True
    assert report["state"] == "flat"


# ============================================================================
# §2ter.2.6 *(e)* et *(f)* · sortir, puis ne déclarer plat qu'à quatre
# conditions
# ============================================================================

def test_the_exit_is_sized_by_the_reading_that_follows_the_neutralisation(
        kit):
    """§2ter.2.6 *(e)* — « sortie reduce-only DIMENSIONNÉE par la position
    relue en *(d)* ». Jamais par notre livre, qui est justement ce dont on
    doute."""
    guard, e, x, _c = kit
    cid = _opened(e, x, qty=5.0)
    x.says(cid, "filled")
    x.fills = [{"oid": x.oids[cid], "coin": "BTC", "qty": 5.0}]
    x.positions = [{"coin": "BTC", "net": 2.0}]     # l'exchange, lui, sait

    guard.flatten(why="test")
    exits = [o for o in x.placed if o["reduce_only"]]
    assert exits, "aucune sortie n'est partie"
    assert exits[-1]["qty"] == 2.0 and exits[-1]["side"] == -1


def test_flat_is_declared_only_when_the_four_conditions_hold(kit):
    """§2ter.2.6 *(f)* — aucun ordre non reduce-only potentiellement vivant,
    chaque `oid` connu dans un statut terminal réconcilié avec ses fills,
    la position relue nulle sur TOUS les coins, et aucune intention en
    vol."""
    guard, e, x, _c = kit
    cid = _opened(e, x, qty=2.0, filled=2.0)
    x.says(cid, "filled")
    x.fills = [{"oid": x.oids[cid], "coin": "BTC", "qty": 2.0}]
    x.positions = [{"coin": "BTC", "net": 2.0}]

    def sold(exchange, order):
        """L'exchange exécute la sortie : la position disparaît, et il DIT
        que l'ordre est exécuté — l'absence n'établit rien (§2ter.4.2)."""
        if order["reduce_only"]:
            exchange.positions, exchange.open_rows = [], []
            exchange.says(order["cloid"], "filled")
            exchange.fills = exchange.fills + [
                {"oid": exchange.oids[order["cloid"]], "coin": order["coin"],
                 "qty": order["qty"]}]

    x.place_filled = 2.0
    x.on_place = sold
    report = guard.flatten(why="test")

    assert report["flat"] is True and report["state"] == "flat"
    assert report["armed"] is True, "la mise à plat lève le coupe-circuit"


def test_a_position_still_read_after_the_exit_forbids_declaring_flat(kit):
    """§2ter.2.6 *(f)* — « la position relue après *(c)–(e)* est NULLE sur
    tous les coins ». Sinon : INDÉTERMINÉ, BLOCK maintenu, publié comme
    tel — jamais « plat »."""
    guard, e, x, _c = kit
    cid = _opened(e, x, qty=2.0, filled=2.0)
    x.says(cid, "filled")
    x.fills = [{"oid": x.oids[cid], "coin": "BTC", "qty": 2.0}]
    x.positions = [{"coin": "BTC", "net": 2.0}]     # et elle y reste

    report = guard.flatten(why="test")
    assert report["flat"] is False
    assert report["state"] == "undetermined"
    assert report["armed"] is True


def test_the_counter_example_of_the_spec_never_ends_in_a_believed_flat(kit):
    """LE CONTRE-EXEMPLE QUI IMPOSE TOUT L'ORDRE (§2ter.2.6).

    Intention écrite, ordre accepté, accusé perdu, `orderStatus` rend
    `unknownOid`, position lue NULLE, la sortie reduce-only ne fait rien —
    puis l'ordre d'ouverture toujours vivant se remplit. La machine ne doit
    à AUCUN moment avoir déclaré plat.
    """
    guard, e, x, _c = kit
    cid = X.client_id(CAND, "BTC", BOUNDARY, "open")
    x.place_outcome = "unknown"               # l'accusé se perd
    with pytest.raises(X.ExecutionRefusal):
        e.open_position(coin="BTC", side=1, qty=1.0, boundary=BOUNDARY)
    x.place_outcome = "accepted"
    x.flat()                                  # position lue nulle

    report = guard.flatten(why="test")
    assert report["flat"] is False, "la machine s'est crue plate"
    assert cid in report["still_live"]

    # … et l'ordre se remplit APRÈS, comme le contre-exemple le prévoit.
    x.positions = [{"coin": "BTC", "net": 1.0}]
    assert guard.flatten(why="test")["flat"] is False


def test_a_fill_arriving_during_the_neutralisation_is_read_not_ignored(kit):
    """§2ter.2.6 *(g)* — « un fill qui arrive pendant *(c)* ou *(e)* est un
    FAIT D'EXCHANGE lu en *(d)*, pas un incident du journal »."""
    guard, e, x, _c = kit
    cid = _opened(e, x, qty=1.0)
    x.says(cid, "filled")
    x.flat()

    def fills_now(exchange, cancelled):
        exchange.positions = [{"coin": "BTC", "net": 1.0}]
        exchange.fills = [{"oid": exchange.oids[cancelled], "coin": "BTC",
                           "qty": 1.0}]

    x.while_cancelling = fills_now
    report = guard.flatten(why="test")

    assert report["flat"] is False
    assert e.orders()[cid]["filled"] == 1.0, (
        "le fill survenu pendant la neutralisation n'a pas été lu")


# ============================================================================
# La surveillance minimale — battement, et position sans protection
# ============================================================================

def test_a_heartbeat_that_stopped_arms_the_breaker(kit):
    """La limite établie par #409, REPRISE COMME FAIT : si le processus
    meurt avec une position ouverte, aucun composant ne détecte
    l'expiration. La garantie n'est pas une surveillance proactive, c'est
    une chaîne : stop chez l'exchange → battement périmé → coupe-circuit
    armé → réconciliation au redémarrage."""
    guard, _e, _x, clock = kit
    guard.beat()
    assert guard.stale() is False
    clock.tick(61.0)
    assert guard.stale() is True


def test_a_heartbeat_that_cannot_be_read_is_a_stopped_heartbeat(tmp_path):
    """Absent ou illisible = périmé = armé. Un battement qu'on ne sait pas
    lire ne prouve pas que le processus vivait."""
    x = FakeExchange()
    e = _in_service(X.Journal(tmp_path / "o.jsonl"), x)
    guard = S.Safety(e, cadence_s=60.0, now=Clock())
    assert guard.stale() is True              # jamais battu

    guard.beat()
    Path(str(guard.beat_path)).write_text("pas du json", encoding="utf-8")
    assert guard.stale() is True


def test_a_watch_pass_arms_when_the_process_came_back_from_the_dead(kit):
    """AU REDÉMARRAGE, LE COUPE-CIRCUIT EST ARMÉ AVANT TOUTE ACTION. Un
    battement périmé est la seule trace que le processus est mort ; la
    reprise commence donc bloquée."""
    guard, _e, _x, clock = kit
    guard.beat()
    clock.tick(120.0)
    guard.watch()
    assert guard.armed() is True


def test_no_opening_can_precede_the_reconciliation_at_restart(kit):
    """AUCUNE OUVERTURE NE PRÉCÈDE LA RÉCONCILIATION. L'oracle est la suite
    des verbes reçus : si un `place` non reduce-only apparaît avant la
    première lecture, la reprise a engagé du capital sur un état qu'elle
    n'avait pas encore relu."""
    guard, e, x, clock = kit
    cid = _opened(e, x, qty=1.0, filled=1.0)
    x.positions = [{"coin": "BTC", "net": 1.0}]
    x.says(cid, "filled")
    x.fills = [{"oid": x.oids[cid], "coin": "BTC", "qty": 1.0}]
    clock.tick(120.0)
    x.calls.clear()

    before = len(x.placed)
    guard.recover()

    assert x.calls, "la reprise n'a rien demandé à l'exchange"
    assert x.calls[0][0] in ("snapshot", "status"), (
        f"la reprise a agi avant de lire : {x.calls}")
    assert all(o["reduce_only"] for o in x.placed[before:]), (
        "une ouverture est partie pendant la reprise")
    assert guard.armed() is True


def test_the_stop_the_exchange_still_carries_is_re_read_never_presumed(kit):
    """LE STOP RESTE PORTÉ PAR L'EXCHANGE quand le processus meurt — c'est
    tout l'intérêt de le poser là-bas. Mais la machine ne le PRÉSUME pas :
    au redémarrage elle le relit, et c'est le statut rendu qui décide."""
    guard, e, x, clock = kit
    cid = _opened(e, x, qty=2.0, filled=2.0)
    x.says(cid, "filled")
    x.fills = [{"oid": x.oids[cid], "coin": "BTC", "qty": 2.0}]
    x.positions = [{"coin": "BTC", "net": 2.0}]
    e.reconcile()

    stop = e.protect(coin="BTC", boundary=BOUNDARY, trigger_px=50000.0)
    x.says(stop["cloid"], "open")
    x.open_rows = [{"oid": x.oids[stop["cloid"]], "coin": "BTC", "qty": 2.0}]

    clock.tick(120.0)
    report = guard.recover()
    assert (stop["cloid"]) in x.consulted, (
        "la protection a été présumée en place au lieu d'être relue")
    assert report["protected"] == ["BTC"]
    assert report["flattened"] is False


def test_a_position_whose_protection_is_not_established_ends_flat_and_blocked(
        kit):
    """§2quater.2.6 — « position dont la protection n'est pas POSITIVEMENT
    établie, au-delà d'une cadence de surveillance → flat + BLOCK ». On
    sort plutôt que de rester exposé sans stop."""
    guard, e, x, clock = kit
    cid = _opened(e, x, qty=2.0, filled=2.0)
    x.says(cid, "filled")
    x.fills = [{"oid": x.oids[cid], "coin": "BTC", "qty": 2.0}]
    x.positions = [{"coin": "BTC", "net": 2.0}]
    e.reconcile()
    assert e.unprotected() == ["BTC"]

    first = guard.watch()
    assert first["flattened"] is False, "la mise à plat n'attend pas une cadence"
    clock.tick(61.0)
    second = guard.watch()
    assert second["flattened"] is True
    assert guard.armed() is True


def test_an_order_rejected_at_send_time_stays_in_the_inventory_until_read(
        kit):
    """§2ter.2.6 *(b)* — « positivement terminale ET RÉCONCILIÉE ». Un refus
    à l'envoi est terminal, mais tant que la réconciliation ne l'a pas
    constaté l'ordre reste dans l'inventaire : c'est la réconciliation, et
    elle seule, qui l'en sort."""
    guard, e, x, _c = kit
    x.place_outcome = "rejected"
    cid = e.open_position(coin="BTC", side=1, qty=1.0,
                          boundary=BOUNDARY)["cloid"]
    x.place_outcome = "accepted"
    assert e.orders()[cid]["closed"] == "rejected"
    assert e.orders()[cid]["phase"] != X.RECONCILED

    assert cid in guard.inventory(), (
        "un ordre clos mais non réconcilié a quitté l'inventaire")
    assert cid not in guard.flatten(why="test")["still_live"]


def test_an_order_the_exchange_still_calls_open_forbids_declaring_flat(kit):
    """§2ter.2.6 *(f)*, première condition, SEULE EN SCÈNE — l'exchange ne
    montre aucune position, aucun coin n'est indéterminé, et pourtant une
    intention non reduce-only est encore vivante : `flat` reste faux.

    C'est la condition que le contre-exemple de la spec vise exactement.
    """
    guard, e, x, _c = kit
    cid = _opened(e, x)
    x.says(cid, "open")                       # l'exchange le dit VIVANT
    x.open_rows = [{"oid": x.oids[cid], "coin": "BTC", "qty": 1.0}]
    x.positions, x.fills = [], []

    report = guard.flatten(why="test")
    assert report["undetermined_coins"] == [], (
        "le test passerait par l'indétermination au lieu de la condition visée")
    assert cid in report["still_live"]
    assert report["flat"] is False


def test_the_flat_protocol_never_concludes_on_an_unvalidated_reading(kit):
    """UNE SEULE FONCTION RÉPOND À « CETTE LECTURE EST-ELLE EXPLOITABLE ? ».

    La mise à plat relisait l'exchange par un chemin propre, à côté de la
    validation du noyau — et c'était fail-open : elle concluait sur la
    réponse BRUTE du transport. Ici l'exchange rend, à la lecture même sur
    laquelle le verdict se prononce, une position rangée sous un nom qui
    n'en est pas un et de taille nulle. Lue telle quelle, elle ne déclenche
    aucune alarme et laisse déclarer « plat ».

    Deux chemins pour la même question finissent toujours par diverger.
    Celui-ci avait déjà divergé.
    """
    guard, _e, x, _c = kit
    real_snapshot = x.snapshot
    seen = []

    def corrupt_the_last_one():
        """Seule la DERNIÈRE lecture est malformée — celle sur laquelle le
        verdict se prononce. Corrompre plus tôt ferait refuser la
        réconciliation, et le test passerait sans mesurer la règle visée."""
        seen.append(1)
        answer = real_snapshot()
        if len(seen) == 4 and answer["outcome"] == "accepted":
            answer["positions"] = [{"coin": 123, "net": 0.0}]
        return answer

    x.snapshot = corrupt_the_last_one
    report = guard.flatten(why="test")
    assert len(seen) == 4, (
        f"la mise à plat ne lit plus l'exchange quatre fois ({len(seen)}) : "
        "le point corrompu n'est plus celui du verdict")
    assert report["flat"] is False, (
        "« plat » déclaré sur une lecture que le noyau aurait refusée")
    assert report["state"] == "undetermined"


def test_a_live_reduce_only_order_forbids_declaring_flat(kit):
    """§2ter.2.6 *(f)*, DEUXIÈME ET QUATRIÈME CONDITIONS — « CHAQUE `oid`
    connu est dans un statut terminal réconcilié avec ses fills », et
    « aucune intention n'est en vol ».

    L'inventaire de NEUTRALISATION ignore légitimement les reduce-only :
    ils ne peuvent pas créer d'exposition, et les annuler retirerait le
    seul ordre qui travaille dans le bon sens. Mais le contrôle exhaustif
    des `oid` connus, lui, ne les ignore pas — un stop encore `open` chez
    l'exchange EST une intention en vol.

    L'issue acceptable est INDÉTERMINÉE + BLOCK. On n'invente pas une
    terminalité qu'aucun fait d'exchange n'établit.
    """
    guard, e, x, _c = kit
    guard.disarm(why="mise en service")
    cid = _opened(e, x, qty=2.0, filled=2.0)
    x.says(cid, "filled")
    x.fills = [{"oid": x.oids[cid], "coin": "BTC", "qty": 2.0}]
    x.positions = [{"coin": "BTC", "net": 2.0}]
    e.reconcile()

    stop = e.protect(coin="BTC", boundary=BOUNDARY, trigger_px=50000.0)
    x.says(stop["cloid"], "open")             # le stop VIT encore
    x.open_rows = [{"oid": x.oids[stop["cloid"]], "coin": "BTC", "qty": 2.0}]

    x.place_filled = 2.0
    exit_order = e.close_position(coin="BTC", boundary=BOUNDARY)
    x.place_filled = None
    x.says(exit_order["cloid"], "filled")
    x.fills = x.fills + [{"oid": x.oids[exit_order["cloid"]], "coin": "BTC",
                          "qty": 2.0}]
    x.positions = []                          # l'exchange ne porte plus rien

    report = guard.flatten(why="test")
    assert e.orders()[stop["cloid"]]["phase"] != X.RECONCILED
    assert report["flat"] is False, (
        "« plat » déclaré alors qu'un stop reduce-only est encore vivant")
    assert report["state"] == "undetermined"
    assert report["armed"] is True
    assert stop["cloid"] in report["outstanding"]


def test_a_reading_that_cannot_be_used_forbids_declaring_flat(kit):
    """§2ter.2.6 *(f)* — la position doit être RELUE. Une lecture qu'on ne
    sait pas exploiter n'est pas une position nulle : sans elle, les quatre
    conditions ne se vérifient pas, et l'état reste INDÉTERMINÉ."""
    guard, _e, x, _c = kit
    x.snapshot_outcome = "unknown"
    report = guard.flatten(why="test")
    assert report["flat"] is False
    assert report["state"] == "undetermined"
    assert report["armed"] is True


@pytest.mark.parametrize("status", ["triggered", "unknownOid", "canceled",
                                    "quelqueChoseDeNeuf"])
def test_a_stop_the_exchange_does_not_call_open_is_no_protection(kit, status):
    """§2quater.2.6 — « protection POSITIVEMENT établie ». Un stop qui figure
    parmi les ordres ouverts est un fait de classe B : documenté, mais
    insuffisant. Seul `orderStatus` rendant `open` établit qu'il vit."""
    guard, e, x, clock = kit
    cid = _opened(e, x, qty=2.0, filled=2.0)
    x.says(cid, "filled")
    x.fills = [{"oid": x.oids[cid], "coin": "BTC", "qty": 2.0}]
    x.positions = [{"coin": "BTC", "net": 2.0}]
    e.reconcile()

    stop = e.protect(coin="BTC", boundary=BOUNDARY, trigger_px=50000.0)
    x.says(stop["cloid"], status)
    x.open_rows = [{"oid": x.oids[stop["cloid"]], "coin": "BTC", "qty": 2.0}]

    clock.tick(120.0)
    assert guard.recover()["protected"] == [], status


# ============================================================================
# Les trois constats de la couche de sûreté rejetée (#409)
# ============================================================================

def test_a_coin_absent_from_the_read_positions_is_refused_never_flat(kit):
    """CONSTAT 1 DE #409 — un coin absent des positions LUES est un coin
    dont on ne sait rien, pas un coin plat. `clearinghouseState` ne liste
    que les positions ouvertes : l'absence d'une ligne ne distingue pas
    « rien » de « pas rendu »."""
    guard, e, x, _c = kit
    cid = _opened(e, x, qty=2.0, filled=2.0)
    x.says(cid, "filled")
    x.fills = [{"oid": x.oids[cid], "coin": "BTC", "qty": 2.0}]
    x.positions = [{"coin": "ETH", "net": 1.0}]    # BTC n'y est pas

    assert guard.exposure_of("BTC", x.snapshot()["positions"]) is X.UNDETERMINED
    report = guard.flatten(why="test")
    assert report["flat"] is False


def test_an_order_absent_from_the_rebuild_is_protected_by_default(kit):
    """CONSTAT 2 DE #409 — un ordre que la relecture du journal ne connaît
    pas n'est jamais présumé inoffensif. On ne peut pas le neutraliser (on
    n'a pas son `cloid`), donc on ne peut pas déclarer plat : le coin
    reste bloqué et l'intervention est explicite."""
    guard, e, x, _c = kit
    _opened(e, x)
    x.open_rows = [{"oid": 555_001, "coin": "ETH", "qty": 3.0}]

    report = guard.flatten(why="test")
    assert "ETH" in report["undetermined_coins"]
    assert report["flat"] is False


def test_one_predicate_decides_what_a_stop_is(kit):
    """CONSTAT 3 DE #409 — UN SEUL prédicat « est un stop », partagé par
    tous les chemins. Deux prédicats finissent par diverger, et le jour où
    ils divergent, un chemin croit protégée une position que l'autre sait
    nue.

    L'oracle n'est pas le nom de la fonction : c'est le fait que le
    transport, la relecture et la sûreté rendent LE MÊME verdict sur le
    même ordre.
    """
    guard, e, x, _c = kit
    _opened(e, x, qty=2.0, filled=2.0)
    x.positions = [{"coin": "BTC", "net": 2.0}]
    e.protect(coin="BTC", boundary=BOUNDARY, trigger_px=50000.0)

    sent = x.placed[-1]
    assert X.is_a_stop(sent) is True
    assert X.is_a_stop(x.placed[0]) is False
    for order in e.orders().values():
        assert X.is_a_stop(order) == (order["cloid"] == sent["cloid"])
    assert guard.protections() == ["BTC"]
