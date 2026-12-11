"""LE NOYAU D'EXÉCUTION — les issues, l'incertitude, l'exposition, le doublon.

Propriétés 2 à 8 du mandat de reconstruction (Vincent, 2026-09-02).

CE QUE CES TESTS ASSÈRENT
--------------------------
Des effets : les ordres REÇUS par le transport, l'exposition rendue, les
lignes du journal, la relecture. Jamais une source, jamais un commentaire,
jamais une fonction interne détournée par son nom.

CE QU'ILS N'ASSÈRENT PAS
-------------------------
Aucune table d'arcs. La spécification gelée nomme cinq phases
(`TARGET → SUBMITTED → PARTIAL → FILLED → RECONCILED`) et exige que
l'incertitude soit reconstruite ; elle ne fixe aucun graphe de transitions.
Un test de graphe serait un test de la table contre elle-même — la forme de
défaut que la livraison rejetée a payée quatre fois. L'incertitude est ici
une CONDITION orthogonale, jamais une phase ; le refus et l'annulation sont
des faits d'exchange journalisés, jamais des phases.

DEUX CANAUX, ET LA FRONTIÈRE EST NETTE
---------------------------------------
Un FAIT de l'exchange se RETOURNE — accepté comme refusé. Une raison de ne
pas continuer LÈVE : l'issue inconnue, le coin indéterminé, l'ordre déjà
connu. Confondre les deux est précisément le défaut reproduit sur la
livraison rejetée, où un refus métier déterministe et une coupure réseau
sortaient par la même exception.

LES EXÉCUTIONS NE VIENNENT QUE DE L'EXCHANGE
---------------------------------------------
Aucune méthode ne permet de déclarer un fill. Ils arrivent par la réponse
d'envoi ou par la réconciliation, c'est-à-dire toujours de la seule source
qui sait. Ça retire le chemin par lequel un appelant peut inventer une
position.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from openinterests.execution import execution as X  # noqa: E402
from tests.crash_harness import crash_after, every_crash_point  # noqa: E402

#: AN INVENTORY TEST: its mutations' anchors are read in the text of the execution's files, so every local control plays
#: it (framing 91, lot 3)
PLAYED_BY_EVERY_CONTROL = True
CAND = "M1-C1-V2"
BOUNDARY = 1788336000

#: Un `oid` que le journal ne connaît pas. C'est la mise en scène de
#: §2ter.3.3 : un ordre vivant qu'on ne sait rattacher à aucune intention
#: rend l'exposition du coin non mesurable.
FOREIGN_OID = 424242


class FakeExchange:
    """Un exchange qu'on pilote issue par issue.

    Il enregistre les ordres REÇUS : c'est l'oracle de « aucun ordre n'est
    parti ». Vérifier qu'un refus a été levé ne dit rien — un refus levé
    APRÈS l'envoi est un refus qui arrive trop tard.
    """

    def __init__(self):
        self.placed, self.cancelled, self.snapshots = [], [], 0
        self.place_outcome = "accepted"
        self.place_filled = None
        self.cancel_outcome = "accepted"
        self.snapshot_outcome = "accepted"
        self.unavailable = False
        self.open_rows, self.positions, self.fills = [], [], []
        #: L'`oid` que l'exchange attribue à l'acceptation, et l'annuaire
        #: qu'il en garde. C'est LUI qui rapproche les ordres ouverts et
        #: les exécutions (§2ter.3) ; le `cloid` ne sert plus qu'à
        #: retrouver l'ordre quand l'accusé s'est perdu.
        self.next_oid, self.oids, self.statuses = 1000, {}, {}

    def _guard(self):
        if self.unavailable:
            raise X.TransportUnavailable("rien à signer — contrôle non exécuté")

    def place(self, order):
        self._guard()
        self.placed.append(dict(order))
        out = {"outcome": self.place_outcome}
        if self.place_outcome == "accepted":
            self.oids[order["cloid"]] = out["oid"] = self.next_oid
            self.next_oid += 1
            if self.place_filled is not None:
                out["filled_qty"] = self.place_filled
        return out

    def cancel(self, cloid, coin):
        self._guard()
        self.cancelled.append((cloid, coin))
        return {"outcome": self.cancel_outcome}

    def order_status(self, cloid):
        """Le défaut est le seul honnête : l'exchange ne connaît pas cet
        ordre, et ça n'établit RIEN (§2ter.2.4)."""
        self._guard()
        return dict(self.statuses.get(
            cloid, {"outcome": "accepted", "status": "unknownOid",
                    "oid": None}))

    def snapshot(self):
        self._guard()
        self.snapshots += 1
        if self.snapshot_outcome != "accepted":
            return {"outcome": self.snapshot_outcome}
        return {"outcome": "accepted",
                "open": [dict(r) for r in self.open_rows],
                "positions": [dict(p) for p in self.positions],
                "fills": (None if self.fills is None
                          else [dict(f) for f in self.fills])}

    # -- raccourcis de mise en scène ----------------------------------
    def says(self, cloid, status):
        """Ce que `orderStatus(cloid)` répondra pour cet ordre."""
        self.statuses[cloid] = {"outcome": "accepted", "status": status,
                                "oid": self.oids.get(cloid)}

    def holds(self, coin, net, cloid=None):
        """L'exchange porte `net` sur `coin`, exécuté par `cloid`."""
        self.positions = [{"coin": coin, "net": net}]
        self.fills = ([{"oid": self.oids[cloid], "coin": coin,
                        "qty": abs(net)}] if cloid else [])
        self.open_rows = []
        if cloid:
            self.says(cloid, "filled")

    def flat(self):
        self.positions, self.fills, self.open_rows = [], [], []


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
def core(tmp_path):
    x = FakeExchange()
    e = _in_service(X.Journal(tmp_path / "orders.jsonl"), x)
    return e, x


def _open_and_fill(e, x, coin="BTC", side=1, qty=2.0, boundary=BOUNDARY):
    """Ouvre ; l'exchange exécute à l'envoi, et l'exposition existe."""
    x.place_filled = qty
    out = e.open_position(coin=coin, side=side, qty=qty, boundary=boundary)
    x.place_filled = None
    x.holds(coin, qty * side, out["cloid"])
    return out["cloid"]


# ==================================================== P3 · trois issues

@pytest.mark.parametrize("verb", ["place", "cancel", "snapshot"])
def test_the_three_outcomes_of_a_verb_have_three_different_consequences(
        tmp_path, verb):
    """ACCEPTÉ, REFUSÉ, INCONNU NE SE CONFONDENT JAMAIS.

    Le défaut reproduit sur la livraison rejetée : l'annulation levait la
    MÊME exception pour un refus métier déterministe (« cet ordre n'a
    jamais existé ») et pour une coupure réseau d'issue inconnue. Un
    appelant qui lit ce signal comme « je ne sais pas » bloque un coin qui
    n'a aucune raison de l'être.

    L'oracle est la propriété elle-même : on relève la conséquence
    OBSERVABLE de chaque issue — ce que le journal retient, ce que
    l'exposition dit, ce que l'appelant reçoit, ce qu'un ordre suivant a le
    droit de faire — et on exige que les trois soient deux à deux
    différentes. Le test ne code en dur aucune des trois : il ne peut donc
    pas se contenter de confirmer un correctif.
    """
    signatures = {}
    for outcome in ("accepted", "rejected", "unknown"):
        x = FakeExchange()
        e = _in_service(X.Journal(tmp_path / f"{verb}-{outcome}.jsonl"), x)
        j = e.journal
        cid = X.client_id(CAND, "BTC", BOUNDARY, "open")

        if verb == "place":
            x.place_outcome = outcome
            told = _outcome_of(lambda: e.open_position(
                coin="BTC", side=1, qty=1.0, boundary=BOUNDARY))
        else:
            e.open_position(coin="BTC", side=1, qty=1.0, boundary=BOUNDARY)
            if verb == "cancel":
                x.cancel_outcome = outcome
                told = _outcome_of(lambda: e.cancel_order(cid))
            else:
                x.snapshot_outcome = outcome
                told = _outcome_of(e.reconcile)

        signatures[outcome] = (
            tuple(ln["event"] for ln in j.read()),
            repr(e.exposure().get("BTC")),
            told,
            _may_open_another(e, x),
        )

    for a, b in (("accepted", "rejected"), ("accepted", "unknown"),
                 ("rejected", "unknown")):
        assert signatures[a] != signatures[b], (
            f"{verb} : « {a} » et « {b} » ont la même conséquence "
            f"observable {signatures[a]}")


def _outcome_of(call):
    """Ce que l'appelant apprend : l'issue rendue, ou celle que porte le
    refus. Une valeur, jamais un message — un appelant ne doit pas avoir à
    lire du français pour savoir s'il tient une position."""
    try:
        return ("rendu", call().get("outcome"))
    except X.ExecutionRefusal as exc:
        return ("levé", exc.outcome)


def _may_open_another(e, x):
    """Une frontière plus loin sur le même coin : le coin est-il libre ?"""
    before = len(x.placed)
    try:
        e.open_position(coin="BTC", side=1, qty=1.0, boundary=BOUNDARY + 14400)
    except X.ExecutionRefusal:
        pass
    return len(x.placed) > before


def test_a_refusal_by_the_exchange_is_a_fact_and_frees_the_coin(core):
    """Un ordre REFUSÉ n'a jamais existé chez l'exchange : fait
    déterministe, rendu à l'appelant, et le coin redevient utilisable. Le
    lire comme une incertitude ferait perdre des entrées pour rien."""
    e, x = core
    x.place_outcome = "rejected"
    out = e.open_position(coin="BTC", side=1, qty=1.0, boundary=BOUNDARY)
    assert out["outcome"] == "rejected"
    assert e.exposure().get("BTC") == 0.0

    x.place_outcome = "accepted"
    e.open_position(coin="BTC", side=1, qty=1.0, boundary=BOUNDARY + 14400)
    assert len(x.placed) == 2, "le coin est resté bloqué après un refus"


def test_a_send_without_an_answer_is_never_read_as_nothing_happened(core):
    """Un envoi sans réponse ne dit RIEN sur l'ordre : il peut être arrivé,
    avoir été accepté, et la réponse s'être perdue."""
    e, x = core
    x.place_outcome = "unknown"
    with pytest.raises(X.ExecutionRefusal) as caught:
        e.open_position(coin="BTC", side=1, qty=1.0, boundary=BOUNDARY)
    assert caught.value.outcome == "unknown"
    assert e.exposure()["BTC"] is X.UNDETERMINED


def test_the_intention_is_durable_before_the_transport_is_called(tmp_path):
    """L'ORDRE DES OPÉRATIONS, OBSERVÉ — pas son résultat.

    `flush()` vide le tampon de Python, pas celui du noyau : une intention
    « écrite » avant l'appel réseau peut n'exister nulle part quand la
    machine tombe. L'ordre inverse — envoyer puis journaliser — perd
    exactement les ordres qu'on a le plus besoin de retrouver.

    Le harnais compte ici sans tuer : on relève les opérations disque qui
    ont eu lieu AVANT que le transport soit appelé, et on exige qu'une
    écriture et sa mise sur disque y soient.
    """
    x = FakeExchange()
    real_place, seen = x.place, []

    with crash_after(10 ** 6, root=tmp_path) as counter:
        def watched(order):
            seen.append(list(counter.log))
            return real_place(order)

        x.place = watched
        _in_service(X.Journal(tmp_path / "o.jsonl"), x).open_position(
                       coin="BTC", side=1, qty=1.0, boundary=BOUNDARY)

    assert seen, "le transport n'a jamais été appelé"
    before_the_network = seen[0]
    assert "write" in before_the_network, before_the_network
    assert "fsync(fichier)" in before_the_network, (
        "l'intention n'était pas sur le disque quand l'ordre est parti")


def test_a_transport_that_could_not_ask_is_none_of_the_three_outcomes(core):
    """« LE CONTRÔLE N'A PAS PU S'EXÉCUTER » N'EST PAS UN RÉSULTAT.

    Clé absente, bibliothèque absente, signature changée : aucun de ces
    faits ne parle de l'exchange. Les convertir en issue — quelle qu'elle
    soit — rend un verdict sur une question jamais posée. C'est le « vert
    par absence » qui a fait tomber la livraison rejetée sur son contrôle
    de retrait.
    """
    e, x = core
    x.unavailable = True
    with pytest.raises(X.TransportUnavailable):
        e.open_position(coin="BTC", side=1, qty=1.0, boundary=BOUNDARY)
    events = [ln["event"] for ln in e.journal.read()]
    assert "ack" not in events and "closed" not in events, (
        f"un sort a été journalisé sans que l'exchange ait été interrogé : "
        f"{events}")


# ============================================ P4 · l'illisible est indéterminé

@pytest.mark.parametrize("garbage", [None, {}, {"outcome": "peut-être"},
                                    "ok", [], 42])
def test_an_answer_the_core_cannot_read_is_unknown_and_never_a_refusal(
        tmp_path, garbage):
    """UNE RÉPONSE ILLISIBLE N'EST PAS UN REFUS, CÔTÉ NOYAU AUSSI.

    Un refus libère le coin et autorise à réessayer ; l'illisible n'établit
    rien — l'ordre a pu partir. Ranger l'un dans l'autre revient à déclarer
    plat ce dont on ne sait rien.

    (Mutation P3 « une réponse illisible devient un REFUS » — elle a
    survécu à la première campagne : aucun test ne faisait rendre au
    transport autre chose que les trois issues.)
    """
    class Odd(FakeExchange):
        def place(self, order):
            self.placed.append(dict(order))
            return garbage

    x = Odd()
    e = _in_service(X.Journal(tmp_path / "odd.jsonl"), x)
    with pytest.raises(X.ExecutionRefusal) as caught:
        e.open_position(coin="BTC", side=1, qty=1.0, boundary=BOUNDARY)
    assert caught.value.outcome == X.UNKNOWN, garbage
    assert e.exposure()["BTC"] is X.UNDETERMINED, garbage


def test_a_live_order_without_a_usable_identifier_makes_the_coin_undetermined(
        core):
    """Toute la réconciliation retrouve les ordres par leur identifiant. Un
    ordre VIVANT rendu sans identifiant exploitable n'est plus retrouvé — et
    il serait alors résolu en « jamais abouti », donc plat. Un ordre vivant
    deviendrait invisible, par le seul chemin qui reste après un plantage.
    """
    e, x = core
    cid = X.client_id(CAND, "BTC", BOUNDARY, "open")
    e.open_position(coin="BTC", side=1, qty=1.0, boundary=BOUNDARY)
    x.open_rows = [{"oid": FOREIGN_OID, "coin": "BTC", "qty": 1.0}]
    rep = e.reconcile()

    assert e.exposure()["BTC"] is X.UNDETERMINED
    assert e.orders()[cid]["phase"] != X.RECONCILED
    assert "BTC" in rep["undetermined_coins"]


def test_an_undetermined_exposure_can_never_be_read_as_zero(core):
    """UNE EXPOSITION QU'ON NE SAIT PAS MESURER N'EST PAS ZÉRO.

    Deux chemins mènent au même mensonge : le coin absent du livre — que
    tout appelant lit `0` par défaut — et une valeur qui se laisse
    additionner comme un nombre. Les deux sont fermés ici.
    """
    e, x = core
    e.open_position(coin="BTC", side=1, qty=1.0, boundary=BOUNDARY)
    x.open_rows = [{"oid": FOREIGN_OID, "coin": "BTC", "qty": 1.0}]
    e.reconcile()

    book = e.exposure()
    assert book.get("BTC", 0) is X.UNDETERMINED
    for attempt in (lambda: book["BTC"] + 1, lambda: abs(book["BTC"]),
                    lambda: float(book["BTC"]), lambda: bool(book["BTC"])):
        with pytest.raises(X.ExecutionRefusal):
            attempt()


def test_the_indeterminacy_is_bounded_to_its_coin_and_lifts(core):
    """Bloquer tout l'exécuteur sur une ligne mal formée d'un seul
    instrument coûterait plus qu'il ne protège ; un garde qui ne se lève
    jamais est un exécuteur définitivement arrêté."""
    e, x = core
    cid = X.client_id(CAND, "BTC", BOUNDARY, "open")
    e.open_position(coin="BTC", side=1, qty=1.0, boundary=BOUNDARY)
    x.open_rows = [{"oid": FOREIGN_OID, "coin": "BTC", "qty": 1.0}]
    e.reconcile()

    before = len(x.placed)
    e.open_position(coin="ETH", side=1, qty=1.0, boundary=BOUNDARY)
    assert len(x.placed) == before + 1, "un autre coin est devenu inutilisable"

    x.holds("BTC", 1.0, cid)
    e.reconcile()
    assert e.exposure()["BTC"] == 1.0


def test_a_live_row_that_cannot_even_be_attributed_to_a_coin_stops_everything(
        core):
    """Sans coin, l'indétermination ne se borne à rien : la borner quand
    même reviendrait à déclarer sûres des expositions qu'on ne sait pas
    situer. Le seul comportement correct est de ne rien conclure."""
    e, x = core
    e.open_position(coin="BTC", side=1, qty=1.0, boundary=BOUNDARY)
    x.open_rows = [{"oid": FOREIGN_OID, "coin": None, "qty": 1.0}]
    with pytest.raises(X.ExecutionRefusal):
        e.reconcile()


def test_an_unreadable_reading_leaves_the_journal_untouched(core):
    """Ne rien faire est le comportement CORRECT : agir sans savoir est la
    seule erreur qui coûte du capital."""
    e, x = core
    e.open_position(coin="BTC", side=1, qty=1.0, boundary=BOUNDARY)
    before = e.journal.path.read_bytes()
    for outcome in ("rejected", "unknown"):
        x.snapshot_outcome = outcome
        with pytest.raises(X.ExecutionRefusal) as caught:
            e.reconcile()
        assert caught.value.outcome == outcome
        assert e.journal.path.read_bytes() == before


# ================================ P5 · aucun ordre neuf sur un coin indéterminé

def test_no_new_exposure_reaches_the_transport_on_an_undetermined_coin(core):
    """L'ORACLE EST LE COMPTEUR D'ORDRES REÇUS, pas le refus levé.

    Travailler par-dessus une incertitude construit deux positions là où on
    en croit une.
    """
    e, x = core
    e.open_position(coin="BTC", side=1, qty=1.0, boundary=BOUNDARY)
    x.open_rows = [{"oid": FOREIGN_OID, "coin": "BTC", "qty": 1.0}]
    e.reconcile()
    sent = len(x.placed)

    for call in (lambda: e.open_position(coin="BTC", side=1, qty=1.0,
                                         boundary=BOUNDARY + 14400),
                 lambda: e.protect(coin="BTC", boundary=BOUNDARY,
                                   trigger_px=50000.0)):
        with pytest.raises(X.ExecutionRefusal):
            call()
    assert len(x.placed) == sent, "un ordre est parti sur un coin indéterminé"


def test_nothing_new_goes_out_on_an_undetermined_coin_with_nothing_in_flight(
        core):
    """LE GARDE DE L'INDÉTERMINATION, SEUL EN SCÈNE.

    Le test précédent laisse un ordre en vol sur le coin, si bien qu'un
    second garde suffit à le faire passer : retirer celui de
    l'indétermination ne le faisait pas tomber. Ici tous les ordres sont
    réconciliés — plus rien n'est en vol — et le coin n'est indéterminé que
    parce que notre livre et celui de l'exchange se contredisent. Un seul
    garde peut refuser, et il doit.

    (Mutation P5 « le garde du coin indéterminé saute » — survivante de la
    première campagne, et c'est le test qui était faible, pas le code.)
    """
    e, x = core
    cloid = _open_and_fill(e, x, qty=1.0)
    x.positions = [{"coin": "BTC", "net": 5.0}]       # l'exchange dit autre chose
    x.fills = [{"oid": x.oids[cloid], "coin": "BTC", "qty": 1.0}]
    e.reconcile()

    assert e.exposure()["BTC"] is X.UNDETERMINED
    assert all(o["phase"] == X.RECONCILED for o in e.orders().values()), \
        "un ordre en vol ferait passer ce test pour la mauvaise raison"

    sent = len(x.placed)
    with pytest.raises(X.ExecutionRefusal):
        e.open_position(coin="BTC", side=1, qty=1.0, boundary=BOUNDARY + 14400)
    assert len(x.placed) == sent


def test_an_exit_on_an_undetermined_coin_is_sized_only_by_a_fresh_reading(
        core):
    """DÉCISION VINCENT 2026-09-02 : la sortie reduce-only est autorisée sur
    un coin indéterminé, mais sa taille et son sens viennent EXCLUSIVEMENT
    d'une lecture fraîche de l'exchange — jamais de notre livre, qui est
    justement ce dont on doute.
    """
    e, x = core
    e.open_position(coin="BTC", side=1, qty=5.0, boundary=BOUNDARY)
    x.open_rows = [{"oid": FOREIGN_OID, "coin": "BTC", "qty": 5.0}]
    e.reconcile()
    assert e.exposure()["BTC"] is X.UNDETERMINED

    x.open_rows = []
    x.positions = [{"coin": "BTC", "net": 2.0}]     # l'exchange, lui, sait
    e.close_position(coin="BTC", boundary=BOUNDARY)

    exit_order = x.placed[-1]
    assert exit_order["reduce_only"] is True
    assert exit_order["side"] == -1
    assert exit_order["qty"] == 2.0, "la taille ne vient pas de l'exchange"


def test_no_automatic_exit_when_the_exchange_position_is_itself_unknown(core):
    """Si la lecture fraîche ne rend pas une position exploitable, aucun
    ordre automatique : le coin reste bloqué et l'intervention est
    explicite. Dimensionner une sortie sur une taille qu'on ne sait pas
    lire, c'est ouvrir une position en croyant en fermer une."""
    e, x = core
    e.open_position(coin="BTC", side=1, qty=5.0, boundary=BOUNDARY)
    sent = len(x.placed)
    for broken in ([{"coin": "BTC", "net": None}], [{"coin": "BTC"}],
                   [{"coin": "BTC", "net": "beaucoup"}]):
        x.positions = broken
        x.open_rows = [{"oid": FOREIGN_OID, "coin": "BTC", "qty": 5.0}]
        with pytest.raises(X.ExecutionRefusal):
            e.close_position(coin="BTC", boundary=BOUNDARY)
    assert len(x.placed) == sent


# ============================================ P6 · l'aller-retour rend zéro

@pytest.mark.parametrize("side,label", [(1, "long"), (-1, "short")])
def test_open_protect_close_and_reconcile_leaves_no_exposure(tmp_path, side,
                                                             label):
    """OUVRIR, PROTÉGER, CLÔTURER, RÉCONCILIER — et il ne reste rien.

    Le défaut de la livraison rejetée : le signe était pris une seconde
    fois sur `reduce_only`, si bien qu'une position ouverte puis soldée à
    100 % affichait deux fois sa taille au lieu de zéro — « croire qu'on
    tient » là où il n'y a plus rien.
    """
    x = FakeExchange()
    e = _in_service(X.Journal(tmp_path / f"rt-{label}.jsonl"), x)
    _open_and_fill(e, x, side=side, qty=2.0)
    assert e.exposure()["BTC"] == 2.0 * side, label

    stop = e.protect(coin="BTC", boundary=BOUNDARY, trigger_px=50000.0)
    assert e.unprotected() == [], label

    x.place_filled = 2.0
    exit_order = e.close_position(coin="BTC", boundary=BOUNDARY)
    x.place_filled = None
    x.flat()
    # L'ABSENCE N'ÉTABLIT PLUS RIEN (§2ter.4.2) : pour que le tour se
    # ferme, l'exchange doit DIRE ce qu'est devenu chaque ordre.
    x.says(stop["cloid"], "canceled")
    x.says(exit_order["cloid"], "filled")
    rep = e.reconcile()

    assert e.exposure()["BTC"] == 0.0, label
    assert rep["drift"] == [], (label, rep["drift"])
    assert e.unprotected() == [], label
    X.rebuild(e.journal.read())          # et le journal reste relisible


@pytest.mark.parametrize("side,label", [(1, "long"), (-1, "short")])
def test_a_protection_reaches_the_transport_facing_the_position(tmp_path, side,
                                                                label):
    """DÉCISION VINCENT 2026-09-02 : une position n'est protégée que
    lorsqu'un ordre stop RÉEL atteint le transport, en sens opposé, à une
    taille cohérente, en `reduce_only`, et qu'il est ACCEPTÉ.

    L'oracle est l'ordre reçu par le transport. Un stop dont le sens serait
    laissé au défaut doublerait la position au lieu de la solder.
    """
    x = FakeExchange()
    e = _in_service(X.Journal(tmp_path / f"stop-{label}.jsonl"), x)
    _open_and_fill(e, x, side=side, qty=3.0)
    e.protect(coin="BTC", boundary=BOUNDARY, trigger_px=50000.0)

    stop = x.placed[-1]
    assert stop["kind"] == "stop", label
    assert stop["side"] == -side, label
    assert stop["qty"] == 3.0, label
    assert stop["reduce_only"] is True, label
    assert stop["trigger_px"] == 50000.0, label


def test_a_protection_the_exchange_refuses_leaves_the_alarm_on(tmp_path):
    """Une protection fantôme est pire qu'aucune : elle éteint l'alerte.
    Un stop refusé ne laisse aucune trace de succès."""
    x = FakeExchange()
    e = _in_service(X.Journal(tmp_path / "refus.jsonl"), x)
    _open_and_fill(e, x, side=1, qty=1.0)
    x.place_outcome = "rejected"
    out = e.protect(coin="BTC", boundary=BOUNDARY, trigger_px=50000.0)
    assert out["outcome"] == "rejected"
    assert e.unprotected() == ["BTC"]


def test_a_stop_from_a_closed_position_does_not_protect_the_next_one(
        tmp_path):
    """Une protection couvre l'exposition pour laquelle elle a été
    dimensionnée. Passée à zéro, elle ne couvre plus rien — la laisser
    valoir pour la position suivante serait la même alerte éteinte, par un
    chemin plus lent."""
    x = FakeExchange()
    e = _in_service(X.Journal(tmp_path / "stale.jsonl"), x)
    _open_and_fill(e, x, side=1, qty=1.0)
    stop = e.protect(coin="BTC", boundary=BOUNDARY, trigger_px=50000.0)
    x.place_filled = 1.0
    exit_order = e.close_position(coin="BTC", boundary=BOUNDARY)
    x.place_filled = None
    x.flat()
    x.says(stop["cloid"], "canceled")
    x.says(exit_order["cloid"], "filled")
    e.reconcile()
    assert e.exposure()["BTC"] == 0.0

    _open_and_fill(e, x, side=1, qty=1.0, boundary=BOUNDARY + 14400)
    assert e.unprotected() == ["BTC"], "l'ancien stop protège encore"


def test_reconciling_twice_says_the_same_thing(tmp_path):
    """Elle tourne précisément quand on ne sait plus combien de fois
    quelque chose a eu lieu."""
    x = FakeExchange()
    e = _in_service(X.Journal(tmp_path / "idem.jsonl"), x)
    _open_and_fill(e, x, side=1, qty=2.0)
    e.reconcile()
    first = repr(e.exposure()), {c: o["phase"] for c, o in e.orders().items()}
    e.reconcile()
    assert (repr(e.exposure()),
            {c: o["phase"] for c, o in e.orders().items()}) == first


def test_a_book_that_disagrees_with_the_exchange_becomes_undetermined(
        tmp_path):
    """Continuer à dimensionner sur un livre faux est la manière la plus
    directe de dépasser la perte maximale déclarée. Le désaccord ne se
    tranche pas en faveur de l'un des deux : il rend le coin indéterminé,
    et le garde de la propriété 5 fait le reste."""
    x = FakeExchange()
    e = _in_service(X.Journal(tmp_path / "drift.jsonl"), x)
    cid = _open_and_fill(e, x, side=1, qty=1.0)
    x.positions = [{"coin": "BTC", "net": 5.0}]     # l'exchange en voit cinq
    x.fills = [{"oid": x.oids[cid], "coin": "BTC", "qty": 1.0}]
    rep = e.reconcile()
    assert rep["drift"], "le désaccord n'a pas été vu"
    assert e.exposure()["BTC"] is X.UNDETERMINED


# ========================= P7 · une exécution partielle reste une position

@pytest.mark.parametrize("side,label", [(1, "long"), (-1, "short")])
def test_a_partial_fill_then_a_cancel_is_still_a_real_position(tmp_path, side,
                                                               label):
    """LE SOLDE EXÉCUTÉ EXISTE CHEZ L'EXCHANGE.

    Exécution partielle, puis annulation du reste : traiter ça comme une
    non-position la rendait invisible aux deux garde-fous à la fois — livre
    à zéro, et jamais signalée « sans protection ». C'est exactement
    « croire plat ce qui ne l'est pas ».
    """
    x = FakeExchange()
    e = _in_service(X.Journal(tmp_path / f"part-{label}.jsonl"), x)
    cid = X.client_id(CAND, "BTC", BOUNDARY, "open")
    e.open_position(coin="BTC", side=side, qty=3.0, boundary=BOUNDARY)

    x.open_rows = [{"oid": x.oids[cid], "coin": "BTC", "qty": 2.0}]
    x.fills = [{"oid": x.oids[cid], "coin": "BTC", "qty": 1.0}]
    x.positions = [{"coin": "BTC", "net": 1.0 * side}]
    e.reconcile()
    assert e.exposure()["BTC"] == 1.0 * side, label

    x.open_rows = []
    e.cancel_order(cid)
    assert e.exposure()["BTC"] == 1.0 * side, label
    assert e.unprotected() == ["BTC"], label

    x.place_filled = 1.0
    exit_order = e.close_position(coin="BTC", boundary=BOUNDARY)
    x.place_filled = None
    x.flat()
    # « Un statut terminal ne prouve pas zéro fill » (§2ter.4.1) : le
    # partiel exécuté est retrouvé par son `oid`, sous une ANNULATION.
    x.fills = [{"oid": x.oids[cid], "coin": "BTC", "qty": 1.0}]
    x.says(cid, "canceled")
    x.says(exit_order["cloid"], "filled")
    e.reconcile()
    assert e.exposure()["BTC"] == 0.0, label


def test_a_closed_order_keeps_the_quantity_it_executed(tmp_path):
    """LE SOLDE EXÉCUTÉ SURVIT À LA FERMETURE, quelle qu'en soit la raison.

    Le scénario qui portait cette propriété a disparu du code avec L2 : une
    annulation acceptée n'écrit plus de sort, donc un ordre clos ne porte
    plus de fills par ce chemin. La propriété, elle, n'a pas disparu — un
    `closed` qui déduirait la quantité exécutée rendrait la position
    invisible aux deux garde-fous à la fois. On l'épingle donc là où elle
    vit vraiment : dans la RELECTURE du journal.
    """
    p = tmp_path / "clos.jsonl"
    j = X.Journal(p)
    cid = "0x0000000000000000000000000000beef"
    j.append({"event": "target", "cloid": cid, "coin": "BTC", "side": 1,
              "qty": 3.0, "boundary": BOUNDARY, "intent": "open",
              "reduce_only": False})
    j.append({"event": "ack", "cloid": cid, "coin": "BTC", "oid": 4242})
    j.append({"event": "fill", "cloid": cid, "coin": "BTC", "qty": 1.0,
              "total": 3.0})
    j.append({"event": "closed", "cloid": cid, "coin": "BTC",
              "reason": "rejected"})

    lines = X.Journal(p).read()
    assert X.exposure(lines)["BTC"] == 1.0
    assert X.rebuild(lines)[cid]["filled"] == 1.0


def test_partial_fills_accumulate_until_the_order_is_whole(tmp_path):
    """Trois tiers font un ordre plein, et c'est le journal qui
    l'établit — pas un drapeau que quelqu'un met à jour."""
    x = FakeExchange()
    e = _in_service(X.Journal(tmp_path / "acc.jsonl"), x)
    cid = X.client_id(CAND, "BTC", BOUNDARY, "open")
    e.open_position(coin="BTC", side=1, qty=3.0, boundary=BOUNDARY)
    for got in (1.0, 2.0, 3.0):
        x.open_rows = ([{"oid": x.oids[cid], "coin": "BTC",
                         "qty": 3.0 - got}] if got < 3.0 else [])
        x.fills = [{"oid": x.oids[cid], "coin": "BTC", "qty": got}]
        x.positions = [{"coin": "BTC", "net": got}]
        if got >= 3.0:
            x.says(cid, "filled")
        e.reconcile()
        assert e.exposure()["BTC"] == got
        assert e.orders()[cid]["filled"] == got
        if got < 3.0:
            # tant que l'exchange le montre encore ouvert, l'ordre est
            # partiel : ni entier, ni clos.
            assert e.orders()[cid]["phase"] == X.PARTIAL
    assert e.orders()[cid]["filled"] == 3.0
    assert e.orders()[cid]["phase"] == X.RECONCILED


# ================================ P8 · un accusé perdu ne double jamais

def test_the_client_identifier_is_derived_so_a_retry_is_the_same_order():
    """Un identifiant tiré au sort par tentative ferait de chaque panne
    réseau un doublon possible, et la seule protection serait que
    l'appelant pense à ne pas réessayer."""
    a = X.client_id(CAND, "BTC", BOUNDARY, "open")
    assert a == X.client_id(CAND, "BTC", BOUNDARY, "open")
    for other in (X.client_id(CAND, "ETH", BOUNDARY, "open"),
                  X.client_id(CAND, "BTC", BOUNDARY + 1, "open"),
                  X.client_id(CAND, "BTC", BOUNDARY, "close"),
                  X.client_id("autre", "BTC", BOUNDARY, "open")):
        assert other != a


def test_a_lost_acknowledgement_never_produces_a_second_order(core):
    """L'idempotence vit dans l'identifiant et dans le refus, jamais dans
    la prudence de l'appelant. La déduplication côté exchange n'a jamais
    été prouvée : on n'en dépend pas."""
    e, x = core
    x.place_outcome = "unknown"
    with pytest.raises(X.ExecutionRefusal):
        e.open_position(coin="BTC", side=1, qty=1.0, boundary=BOUNDARY)
    assert len(x.placed) == 1

    x.place_outcome = "accepted"
    with pytest.raises(X.ExecutionRefusal):
        e.open_position(coin="BTC", side=1, qty=1.0, boundary=BOUNDARY)
    assert len(x.placed) == 1, "un second ordre est parti"


def test_an_order_the_exchange_positively_rejected_is_never_sent_again(core):
    """DÉCISION VINCENT 2026-09-02 : l'intention devient terminale et n'est
    jamais renvoyée. Une décision à une frontière ultérieure créera une
    nouvelle intention.

    REMPLACE `test_an_order_the_exchange_says_never_landed_is_never_sent_again`
    (#407). La propriété est INCHANGÉE ; sa mise en scène ne l'est pas. Le
    test d'origine établissait « jamais abouti » par l'ABSENCE de l'ordre
    parmi les ordres ouverts — précisément le chemin que §2ter.4.2 ferme :
    « seul un rejet positif établit l'absence d'exécution ». Le fait vient
    donc désormais d'un statut de la classe *Rejeté*, et l'ancien chemin est
    lui-même devenu un test — `test_an_absence_from_the_open_orders_never_
    establishes_never_landed` (`tests/test_order_identity.py`).
    """
    e, x = core
    cid = X.client_id(CAND, "BTC", BOUNDARY, "open")
    x.place_outcome = "unknown"
    with pytest.raises(X.ExecutionRefusal):
        e.open_position(coin="BTC", side=1, qty=1.0, boundary=BOUNDARY)
    x.place_outcome = "accepted"
    x.flat()
    x.statuses[cid] = {"outcome": "accepted", "status": "tickRejected",
                       "oid": 7001}
    e.reconcile()

    assert e.orders()[cid]["phase"] == X.RECONCILED
    with pytest.raises(X.ExecutionRefusal):
        e.open_position(coin="BTC", side=1, qty=1.0, boundary=BOUNDARY)
    assert len(x.placed) == 1

    e.open_position(coin="BTC", side=1, qty=1.0, boundary=BOUNDARY + 14400)
    assert len(x.placed) == 2, "la frontière suivante doit rester ouverte"


def test_never_landed_is_not_concluded_from_the_open_orders_alone(core):
    """DÉCISION VINCENT 2026-09-02 : le fait doit être POSITIVEMENT établi
    par l'exchange. L'absence d'un ordre parmi les ordres ouverts ne dit pas
    qu'il n'a jamais abouti — il a pu être exécuté puis se fermer. Sans
    historique d'exécutions lisible, l'incertitude reste."""
    e, x = core
    cid = X.client_id(CAND, "BTC", BOUNDARY, "open")
    x.place_outcome = "unknown"
    with pytest.raises(X.ExecutionRefusal):
        e.open_position(coin="BTC", side=1, qty=1.0, boundary=BOUNDARY)

    x.place_outcome = "accepted"
    x.open_rows, x.positions = [], []
    x.fills = None                            # l'historique n'est pas rendu
    with pytest.raises(X.ExecutionRefusal):
        e.reconcile()
    assert e.orders()[cid]["phase"] != X.RECONCILED
    assert e.exposure()["BTC"] is X.UNDETERMINED


def test_no_crash_and_restart_can_make_the_same_order_go_out_twice(tmp_path):
    """LA PROPRIÉTÉ SOUS PANNE, ET C'EST LA SEULE QUI COMPTE VRAIMENT.

    On tue le processus à chaque écriture d'un envoi, on redémarre sur le
    même fichier, et on redemande la même chose. Le nombre d'ordres reçus
    par l'exchange pour cette identité ne dépasse jamais un — quel que soit
    l'instant de la mort.
    """
    made = {}
    n_dirs = [0]

    def prepare():
        d = tmp_path / f"twice-{n_dirs[0]}"
        n_dirs[0] += 1
        d.mkdir()
        return d

    def act(d):
        x = FakeExchange()
        made[d] = x
        _in_service(X.Journal(d / "orders.jsonl"), x).open_position(
                       coin="BTC", side=1, qty=1.0, boundary=BOUNDARY)

    points = every_crash_point(prepare, act)
    assert len(points) > 1, "aucune écriture comptée pendant l'envoi"
    for n, d, crashed in points:
        sent_before = len(made[d].placed)
        after = FakeExchange()
        restarted = _in_service(X.Journal(d / "orders.jsonl"), after)
        try:
            restarted.open_position(coin="BTC", side=1, qty=1.0,
                                    boundary=BOUNDARY)
        except (X.ExecutionRefusal, X.TransportUnavailable):
            pass
        total = sent_before + len(after.placed)
        assert total <= 1, (
            f"point de panne {n} : {total} ordres partis pour la même "
            f"identité ({sent_before} avant la panne, {len(after.placed)} "
            "après le redémarrage)")


# ================================================ P2 · exécuter == relire

def test_every_prefix_of_a_session_rebuilds_to_the_state_it_had(tmp_path):
    """APRÈS CHAQUE PRÉFIXE, RELECTURE ET EXÉCUTION DISENT LA MÊME CHOSE.

    On joue une session, on relève l'état après chaque appel ainsi que la
    longueur du journal à cet instant ; puis on rejoue le journal coupé à
    chacune de ces longueurs. Un désaccord signifierait que l'écriture et
    la relecture calculent séparément — deux copies qui tomberont d'accord
    jusqu'au jour où l'une bouge.
    """
    x = FakeExchange()
    e = _in_service(X.Journal(tmp_path / "session.jsonl"), x)
    j = e.journal
    cid = X.client_id(CAND, "BTC", BOUNDARY, "open")
    marks = []

    def mark():
        marks.append((len(j.read()), X.rebuild(j.read()), repr(e.exposure())))

    mark()
    e.open_position(coin="BTC", side=1, qty=3.0, boundary=BOUNDARY)
    mark()
    x.open_rows = [{"oid": x.oids[cid], "coin": "BTC", "qty": 2.0}]
    x.fills = [{"oid": x.oids[cid], "coin": "BTC", "qty": 1.0}]
    x.positions = [{"coin": "BTC", "net": 1.0}]
    e.reconcile()
    mark()
    e.protect(coin="BTC", boundary=BOUNDARY, trigger_px=1.0)
    mark()
    x.open_rows = []
    e.cancel_order(cid)
    mark()
    e.close_position(coin="BTC", boundary=BOUNDARY)
    mark()

    assert len(marks) == 6
    lines = j.read()
    for length, orders, book in marks:
        assert X.rebuild(lines[:length]) == orders, f"préfixe {length}"
        assert repr(X.exposure(lines[:length])) == book, (
            f"préfixe {length} : l'exposition relue diffère")


# ==================== la campagne de mutations reste branchée

def test_the_mutation_campaign_still_applies_to_this_code():
    """UN ARTEFACT DE MUTATION VIEILLIT SANS LE DIRE.

    La livraison précédente publiait treize résultats de mutation et aucun
    harnais : un chiffre qu'on ne peut pas refaire ne vaut que pour le code
    sur lequel il a été mesuré. Ici le harnais est versionné, et ce test
    vérifie à chaque exécution de la suite que chacune de ses mutations
    s'applique encore EXACTEMENT UNE FOIS au code d'aujourd'hui.

    Il ne rejoue PAS la campagne : vingt suites complètes n'ont pas leur
    place dans un run ordinaire. Il garantit qu'elle reste rejouable —
    `python scripts/mutate_execution.py`.
    """
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
    import mutate_execution

    assert mutate_execution.check_anchors() == []


def test_a_mutation_that_does_not_compile_is_refused_by_the_check(tmp_path, monkeypatch):
    """UNE MUTATION QUI NE COMPILE PAS N'EST PAS UN DÉFAUT REMIS : la suite
    tombe à l'import, la campagne la compte « tuée », et rien n'a été jugé.
    Deux mutations du catalogue l'étaient (2026-11-17) ; `--check` et le
    départ de la campagne les refusent désormais."""
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
    import mutate_execution

    (tmp_path / "m.py").write_text(
        "def f():\n    try:\n        x = 1\n    except Exception:\n        pass\n", encoding="utf-8")
    brisee = {"property": "T", "file": "m.py", "what": "brisée",
              "old": "        x = 1", "new": "        pass\n    x = 1"}
    saine = {"property": "T", "file": "m.py", "what": "saine",
             "old": "        pass", "new": "        raise"}
    monkeypatch.setattr(mutate_execution, "MUTATIONS", [brisee, saine])
    problems = mutate_execution.stale_anchors(tmp_path)
    assert len(problems) == 1 and "brisée" in problems[0] and "ne compile pas" in problems[0], problems


# LA FRAÎCHEUR DE L'ARTEFACT N'EST PLUS UNE CONDITION DE LA SUITE
# (réforme du 2026-09-21, décision Vincent) : `docs/machine/MUTATION-
# EXECUTION.json` est un RAPPORT produit avant le premier capital réel, avant
# une hausse matérielle de capital et après toute modification des protections
# de capital — jamais une empreinte que chaque PR doit régénérer. Les deux
# tests qui liaient l'artefact aux octets du code vivaient ici ; la campagne
# reste rejouable à la main (`scripts/mutate_execution.py`) et son résultat se
# lit au gate de capital, sur le SHA candidat.


def test_a_mutated_file_is_named_by_its_path_under_machine():
    """LE CONTRAT D'IDENTIFICATION DES FICHIERS MUTÉS.

    Le basename seul a fait résoudre `l4/intention.py` en
    `machine/intention.py`, qui n'existe pas : l'artefact devenait
    illisible dès qu'un module quittait le répertoire plat. Le chemin
    relatif à `machine/` garde le sous-répertoire, et `execution.py` ne
    bouge pas.
    """
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
    import mutate_execution

    assert mutate_execution.canonical(
        "src/openinterests/execution/execution.py") == "execution.py"
    assert mutate_execution.canonical(
        "src/openinterests/execution/l4/intention.py") \
        == "l4/intention.py"
    # Un fichier hors de `machine/` garde son chemin de dépôt : on ne le
    # renomme pas pour le faire entrer dans une convention étrangère.
    assert mutate_execution.canonical("scripts/machine/probe_unblock.py") \
        == "scripts/machine/probe_unblock.py"


def test_two_files_sharing_a_basename_never_share_a_key():
    """LE DÉFAUT QUE LE BASENAME PORTAIT EN GERME.

    Deux sous-paquets peuvent porter le même nom de fichier. Sous le
    basename, ils partageaient une clé : deux fichiers mesurés, une seule
    empreinte, et l'un des deux muet dans un « 0 survivante ».
    """
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
    import mutate_execution

    machine = "src/openinterests/execution"
    cles = {mutate_execution.canonical(f"{machine}/{p}")
            for p in ("intention.py", "l4/intention.py", "l5/intention.py")}
    assert len(cles) == 3, cles


def test_every_canonical_key_resolves_to_a_file_that_exists():
    """LA PROPRIÉTÉ QUI A CASSÉ, tenue directement : chaque clé de
    l'ensemble muté désigne un fichier réel, sous-répertoires compris."""
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
    import mutate_execution

    repo = Path(__file__).resolve().parents[1]
    machine = repo / "src/openinterests/execution"
    for mutation in mutate_execution.MUTATIONS:
        nom = mutate_execution.canonical(mutation["file"])
        #: a file outside `machine/` keeps its repository path (`canonical`)
        chemin = machine / nom if not nom.startswith(("scripts/", "src/")) \
            else repo / nom
        assert chemin.is_file(), f"{nom} ne désigne aucun fichier"


# ============================== Momentum Testnet · stop remplacé, vente à la Target

def test_a_replaced_stop_once_reconciled_no_longer_protects(tmp_path):
    """REMPLACER UN STOP : poser le nouveau, obtenir l'accusé, annuler
    l'ancien (#409). L'ancien, annulé et rapproché, ne couvre plus rien :
    s'il comptait encore, l'annulation du nouveau laisserait la position
    nue sous une protection affichée."""
    x = FakeExchange()
    e = _in_service(X.Journal(tmp_path / "trail.jsonl"), x)
    _open_and_fill(e, x, side=1, qty=3.0)
    first = e.protect(coin="BTC", boundary=BOUNDARY, trigger_px=50000.0)
    second = e.protect(coin="BTC", boundary=BOUNDARY + 1, trigger_px=52000.0)
    assert e.cancel_order(first["cloid"])["outcome"] == "accepted"
    x.says(first["cloid"], "canceled")
    x.open_rows = [{"oid": x.oids[second["cloid"]], "coin": "BTC",
                    "qty": 3.0}]
    e.reconcile()
    assert e.unprotected() == [], "le stop vivant protège"

    x.open_rows = []
    x.says(second["cloid"], "canceled")
    e.reconcile()
    assert e.unprotected() == ["BTC"], "un stop annulé protège encore"


def test_a_take_profit_rests_reduce_only_at_its_price_and_never_protects(
        tmp_path):
    """LA VENTE D'UN TIERS À LA TARGET : un ordre limite reduce-only posé
    au prix de la Target, en sens inverse, à la taille demandée. Ce n'est
    pas un stop : il ne couvre aucune perte, et ne doit jamais éteindre
    l'alerte d'une position sans stop."""
    x = FakeExchange()
    e = _in_service(X.Journal(tmp_path / "tp.jsonl"), x)
    _open_and_fill(e, x, side=1, qty=3.0)
    out = e.take_profit(coin="BTC", boundary=BOUNDARY, qty=1.0,
                        limit_px=61000.0)
    assert out["outcome"] == "accepted"
    sent = x.placed[-1]
    assert sent == {"cloid": out["cloid"], "coin": "BTC", "side": -1,
                    "qty": 1.0, "reduce_only": True, "kind": "take_profit",
                    "limit_px": 61000.0}
    assert [l["event"] for l in e.journal.read()
            if l.get("cloid") == out["cloid"]] == ["target", "ack"]
    assert e.unprotected() == ["BTC"]


@pytest.mark.parametrize("qty,net,why", [
    (4.0, 3.0, "dépasse"), (1.0, 0.0, "aucune exposition"),
    (0.0, 3.0, "quantité"), (1.0, None, "INDÉTERMINÉ")],
    ids=["above-net", "flat", "zero", "undetermined"])
def test_a_take_profit_only_reduces_a_known_position(tmp_path, qty, net, why):
    x = FakeExchange()
    e = _in_service(X.Journal(tmp_path / "tp-refus.jsonl"), x)
    if net:
        _open_and_fill(e, x, side=1, qty=net)
    if net is None:
        e.journal.append({"event": "undetermined", "coin": "BTC",
                          "why": "test"})
    with pytest.raises(X.ExecutionRefusal, match=why):
        e.take_profit(coin="BTC", boundary=BOUNDARY, qty=qty,
                      limit_px=61000.0)
    assert [o for o in x.placed if o.get("kind") == "take_profit"] == []


def test_a_take_profit_fill_reduces_the_position_by_its_size(tmp_path):
    x = FakeExchange()
    e = _in_service(X.Journal(tmp_path / "tp-fill.jsonl"), x)
    entry = _open_and_fill(e, x, side=1, qty=3.0)
    tp = e.take_profit(coin="BTC", boundary=BOUNDARY, qty=1.0,
                       limit_px=61000.0)
    x.positions = [{"coin": "BTC", "net": 2.0}]
    x.fills = [{"oid": x.oids[entry], "coin": "BTC", "qty": 3.0},
               {"oid": x.oids[tp["cloid"]], "coin": "BTC", "qty": 1.0}]
    x.says(tp["cloid"], "filled")
    rep = e.reconcile()
    assert e.exposure()["BTC"] == 2.0
    assert rep["drift"] == []
