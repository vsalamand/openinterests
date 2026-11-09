"""ENVOYER L'ENTRÉE APPROUVÉE ET LA PROTÉGER — `docs/history/tranches/2026-09-17-envoyer-l-entree-approuvee-et-la-proteger.md`.

Les ordres partent à la doublure d'exchange, et chaque scène les relit :
prix, taille, type, réduction. Comme pour les fins déjà livrées, une fin
est observée ENSEMBLE dans le résultat rendu et dans la ligne durable.
"""
from __future__ import annotations

import pytest

from openinterests.research.machine.execution import ExecutionRefusal, Journal
from openinterests.research.machine.l4 import canary_entry as E
from openinterests.research.machine.l4 import canary_run as RUN
from openinterests.research.machine.l4 import registry as R
from tests.l4_verrou import construction_bornee
from tests.test_l4_canary_fins import (COMPTE, DEBUT, Approbateur, Carnet,  # noqa: F401
                                       Horloge, _intentions, _lignes,
                                       _memes_causes, _ouvert, _plan, qualifie)


class Carnet0(Carnet):
    """La doublure des fins, plus ce que l'envoi et le stop exigent :
    l'expiration du signataire, un stop rejeté sur demande, des fills
    illisibles sur demande."""

    def __init__(self, *, stop_rejete=0, fills_illisibles=0, **kw):
        super().__init__(**kw)
        self.expires_after, self.stop_rejete = None, stop_rejete
        self._fills_illisibles = fills_illisibles

    def set_expires_after(self, valeur):
        self.expires_after = valeur

    def __call__(self, body):
        if body.get("type") == "userFills" and self._fills_illisibles:
            self._fills_illisibles -= 1
            return [{"oid": "?"}]
        return super().__call__(body)

    def order(self, coin, buys, qty, px, kind, cloid=None, reduce_only=False):
        if "trigger" in (kind or {}) and self.stop_rejete:
            self.stop_rejete -= 1
            self.orders.append({"coin": coin, "kind": kind, "cloid": cloid})
            return {"status": "ok", "response": {"type": "order", "data": {
                "statuses": [{"error": "Invalid trigger price."}]}}}
        return super().order(coin, buys, qty, px, kind, cloid=cloid,
                             reduce_only=reduce_only)


def _entrer(run, horloge, decisions, **kw):
    ecrivain = E.EcrivainCanary(run)
    approbateur = Approbateur(run, horloge, decisions)
    try:
        return E.entrer(run, ecrivain, annoncer=approbateur,
                        pause=horloge.attendre, **kw), approbateur
    finally:
        ecrivain.close()
        run.fermer()


# --- l'ouverture envoyée, puis protégée

def test_an_approved_fiche_is_sent_then_protected(tmp_path, qualifie):
    carnet = Carnet0()
    run, horloge = _ouvert(tmp_path, carnet)
    rendu, _ = _entrer(run, horloge, ["approuvée"])
    assert (rendu["entree"], rendu["protege"], rendu["fin"]) == (
        True, True, "protégée")
    assert (rendu["stop"], rendu["prix_execute"]) == (1960.0, 2000.0)
    assert rendu["cause"] == "stop accepté à 1960.0 sur le prix exécuté 2000.0"
    ouverture, stop = carnet.orders
    assert (ouverture["px"], ouverture["qty"], ouverture["kind"]) == (
        2010.0, 0.005, {"limit": {"tif": "Ioc"}})
    assert stop["kind"]["trigger"]["triggerPx"] == 1960.0
    assert stop["reduce_only"] is True and stop["qty"] == 0.005
    assert carnet.expires_after is None
    assert [l["event"] for l in Journal(run.journal_path).read()][2:] == [
        "target", "ack", "fill", "target", "ack", "stop"]
    assert _intentions(run) == [("proposée", "canary-r1-1"),
                                ("consommée", "canary-r1-1"),
                                ("issue", "canary-r1-1")]
    accord, envoi, protegee = _lignes(run, "fin_de_fiche")
    assert (accord["fin"], envoi["fin"], protegee["fin"]) == (
        "accord", "envoi", "protégée")
    assert envoi["cause"].startswith("issue ack (nature ")
    assert _memes_causes(run, "fin_de_fiche", rendu)


@pytest.mark.parametrize("pct,stop", [("0.02", 1960.0), ("0.05", 1900.0)])
def test_the_submitted_stop_follows_the_plan_rate(tmp_path, qualifie, pct,
                                                  stop):
    """Une seule source : le stop RÉELLEMENT soumis suit `stop.pct`."""
    plan = _plan()
    carnet = Carnet0()
    run, horloge = _ouvert(tmp_path, carnet,
                           plan={**plan, "stop": {**plan["stop"],
                                                  "pct": pct}})
    rendu, _ = _entrer(run, horloge, ["approuvée"])
    assert rendu["stop"] == stop
    assert carnet.orders[1]["kind"]["trigger"]["triggerPx"] == stop


def test_the_run_has_a_single_intentions_writer(tmp_path, qualifie):
    """Bornée : sous un verrou qui attendrait, la scène échoue sans bloquer."""
    run, _ = _ouvert(tmp_path, Carnet0())
    ecrivain = E.EcrivainCanary(run)
    try:
        refus = construction_bornee(lambda: E.EcrivainCanary(run),
                                    ecrivain.close)
        assert isinstance(refus, ExecutionRefusal), refus
        assert "seconde instance" in str(refus)
    finally:
        ecrivain.close()
        run.fermer()


# --- les budgets d'ouverture et les issues

def test_an_unmatched_ioc_allows_a_second_opening(tmp_path, qualifie):
    premier = E.client_id("canary-r1", "ETH", 1, "open")
    carnet = Carnet0(unmatched=(premier,))
    run, horloge = _ouvert(tmp_path, carnet)
    rendu, _ = _entrer(run, horloge, ["approuvée", "approuvée"])
    assert rendu["protege"] is True
    assert [o["cloid"] for o in carnet.orders][:2] == [
        premier, E.client_id("canary-r1", "ETH", 2, "open")]
    assert [l["fin"] for l in _lignes(run, "fin_de_fiche")] == [
        "accord", "envoi", "accord", "envoi", "protégée"]


def test_two_consumed_openings_end_the_entry(tmp_path, qualifie):
    carnet = Carnet0(unmatched=(E.client_id("canary-r1", "ETH", 1, "open"),
                                E.client_id("canary-r1", "ETH", 2, "open")))
    run, horloge = _ouvert(tmp_path, carnet)
    rendu, approbateur = _entrer(run, horloge, ["approuvée"] * 3)
    assert (rendu["entree"], rendu["fin"]) == (False, "ouvertures")
    assert rendu["cause"] == "2 ouvertures consommées, aucune exécutée"
    assert len(approbateur.vues) == 2 and len(carnet.orders) == 2
    assert _memes_causes(run, "fin_de_proposition", rendu)


def test_an_undetermined_issue_never_allows_a_second_opening(
        tmp_path, qualifie):
    carnet = Carnet0()
    carnet.order = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("coupure"))
    run, horloge = _ouvert(tmp_path, carnet)
    rendu, approbateur = _entrer(run, horloge, ["approuvée"] * 3)
    assert (rendu["entree"], rendu["fin"]) == (False, "envoi")
    assert rendu["cause"] == ("issue undetermined — jamais de seconde "
                              "ouverture après un inconnu")
    assert approbateur.vues == ["canary-r1-1"]
    assert _memes_causes(run, "fin_de_proposition", rendu)


def test_a_fiche_without_accord_never_reaches_the_exchange(tmp_path,
                                                           qualifie):
    carnet = Carnet0()
    run, horloge = _ouvert(tmp_path, carnet)
    rendu, _ = _entrer(run, horloge, ["refusée"] * 3)
    assert (rendu["entree"], rendu["fin"]) == (False, "budget")
    assert carnet.orders == []


# --- la protection

def test_a_rejected_stop_is_placed_again_once(tmp_path, qualifie):
    carnet = Carnet0(stop_rejete=1)
    run, horloge = _ouvert(tmp_path, carnet)
    rendu, _ = _entrer(run, horloge, ["approuvée"])
    assert rendu["protege"] is True
    assert [l["essai"] for l in _lignes(run, "stop")] == [1, 2]


def test_a_stop_rejected_twice_ends_the_entry_unprotected(tmp_path, qualifie):
    carnet = Carnet0(stop_rejete=2)
    run, horloge = _ouvert(tmp_path, carnet)
    rendu, _ = _entrer(run, horloge, ["approuvée"])
    assert (rendu["entree"], rendu["protege"], rendu["fin"]) == (
        True, False, "protection")
    assert rendu["cause"] == "stop rejeté deux fois à 1960.0 (F5)"
    assert _memes_causes(run, "fin_de_proposition", rendu)


def test_an_unreadable_executed_price_leaves_the_position_unprotected(
        tmp_path, qualifie):
    carnet = Carnet0(fills_illisibles=2)
    run, horloge = _ouvert(tmp_path, carnet)
    rendu, _ = _entrer(run, horloge, ["approuvée"])
    assert (rendu["entree"], rendu["protege"], rendu["fin"]) == (
        True, False, "protection")
    cause = "aucun fill exploitable pour l'oid 101"
    assert rendu["cause"] == cause
    assert [(l["essai"], l["cause"]) for l in _lignes(
        run, "prix_execute_illisible")] == [(1, cause), (2, cause)]
    assert len(carnet.orders) == 1
    assert _memes_causes(run, "fin_de_proposition", rendu)


def test_an_executed_price_read_once_unreadable_is_read_again(
        tmp_path, qualifie):
    carnet = Carnet0(fills_illisibles=1)
    run, horloge = _ouvert(tmp_path, carnet)
    rendu, _ = _entrer(run, horloge, ["approuvée"])
    assert rendu["protege"] is True and rendu["prix_execute"] == 2000.0
    rate, = _lignes(run, "prix_execute_illisible")
    assert rate["essai"] == 1 and _lignes(run, "stop")[0]["t"] > rate["t"]


@pytest.mark.parametrize("fills,attendu,cause", [
    ([{"oid": 7, "px": "100", "sz": "1"}, {"oid": 7, "px": "110", "sz": "3"}],
     107.5, ""),
    ([{"oid": 8, "px": "100", "sz": "1"}], None,
     "aucun fill exploitable pour l'oid 7"),
    ([{"oid": 7, "px": "100", "sz": "0"}], None,
     "aucun fill exploitable pour l'oid 7"),
    ([{"oid": 7, "px": "x", "sz": "1"}], None,
     "userFills : ValueError: could not convert string to float: 'x'"),
    ("illisible", None,
     "userFills : AttributeError: 'str' object has no attribute 'get'"),
])
def test_the_executed_price_is_the_weighted_mean_of_this_oid(fills, attendu,
                                                             cause):
    """TOTAL comme les autres lecteurs : chaque absence porte SA cause, et
    une panne de lecture n'est pas « aucun fill »."""
    class T:
        account_address = COMPTE

        def _info(self, body):
            assert body == {"type": "userFills", "user": COMPTE}
            return fills
    assert E.prix_execute(T(), 7) == (attendu, cause)


def test_without_an_acknowledged_oid_no_price_is_attributed(tmp_path,
                                                            qualifie):
    """Un `oid` absent ne doit JAMAIS retenir les fills sans cette clé :
    le stop se poserait sur un prix étranger à cet ordre."""
    class T:
        account_address = COMPTE

        def _info(self, body):
            return [{"px": "1234.0", "sz": "1"}]
    assert E.prix_execute(T(), None) == (
        None, "aucun oid accusé : aucun fill ne peut lui être attribué")

    carnet = Carnet0()
    run, horloge = _ouvert(tmp_path, carnet)
    monkeypatch = pytest.MonkeyPatch()
    monkeypatch.setattr(E, "_oid_accuse", lambda *a, **k: None)
    try:
        rendu, _ = _entrer(run, horloge, ["approuvée"])
    finally:
        monkeypatch.undo()
    assert (rendu["entree"], rendu["protege"], rendu["fin"]) == (
        True, False, "protection")
    assert rendu["cause"] == ("aucun oid accusé : aucun fill ne peut lui "
                              "être attribué")
    assert len(carnet.orders) == 1
    assert _memes_causes(run, "fin_de_proposition", rendu)


def test_an_unrepresentable_stop_is_never_submitted(tmp_path, qualifie,
                                                    monkeypatch):
    """Un prix exécuté dont le stop n'est pas représentable — ici un fill
    lu à zéro — ne donne aucun ordre de protection, et la fin le dit."""
    carnet = Carnet0()
    run, horloge = _ouvert(tmp_path, carnet)
    monkeypatch.setattr(E, "prix_execute", lambda *a, **k: (0.0, ""))
    rendu, _ = _entrer(run, horloge, ["approuvée"])
    assert (rendu["entree"], rendu["protege"], rendu["fin"]) == (
        True, False, "protection")
    assert rendu["cause"] == "prix exécuté 0.0 : aucun stop représentable"
    assert len(carnet.orders) == 1
    assert _memes_causes(run, "fin_de_proposition", rendu)


def test_the_acknowledged_oid_is_the_one_of_this_cloid(tmp_path):
    journal = tmp_path / "journal.jsonl"
    for cloid, oid in (("0xa", 1), ("0xb", 2)):
        Journal(journal).append({"event": "target", "cloid": cloid,
                                 "coin": "ETH", "side": 1, "qty": 1.0,
                                 "boundary": 1, "intent": "open",
                                 "reduce_only": False, "candidate": "c"})
        Journal(journal).append({"event": "ack", "cloid": cloid, "coin": "ETH",
                                 "oid": oid, "candidate": "c"})
    assert E._oid_accuse(journal, "0xb") == 2
    assert E._oid_accuse(journal, "0xc") is None


def test_an_unforeseen_error_of_the_send_is_named_and_propagated(
        tmp_path, qualifie):
    run, horloge = _ouvert(tmp_path, Carnet0())
    ecrivain = E.EcrivainCanary(run)
    ecrivain.envoyer = lambda *a, **k: (_ for _ in ()).throw(
        ExecutionRefusal("registre brisé"))
    try:
        with pytest.raises(ExecutionRefusal, match="registre brisé"):
            E.entrer(run, ecrivain, annoncer=Approbateur(run, horloge,
                                                         ["approuvée"]),
                     pause=horloge.attendre)
    finally:
        ecrivain.close()
        run.fermer()
    ligne = _lignes(run, "fin_de_proposition")[-1]
    assert (ligne["fin"], ligne["cause"]) == (
        "imprévue", "ExecutionRefusal: registre brisé")
