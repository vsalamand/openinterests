"""DÉROULER ET RENDRE COMPTE — `docs/tranches/2026-09-17-rendre-compte-d-un-run.md`.

Des runs entiers, du désarmement au rapport publié, sur la doublure à
carnet et comptes ; un verdict par scène.
"""
from __future__ import annotations

import json

import pytest

from openinterests.research.machine.execution import (
    ExecutionRefusal, Journal, TransportUnavailable)
from openinterests.research.machine.l4 import canary_account as A
from openinterests.research.machine.l4 import canary_entry as E
from openinterests.research.machine.l4 import canary_run as RUN
from tests.test_l4_canary_exit import Comptes
from tests.test_l4_canary_fins import Approbateur, _plan
from tests.test_l4_canary_run import COMPTE, LU, OPERATEUR, REFUS, qualifie  # noqa: F401
from tests.test_l4_canary_fins import Horloge
from openinterests.research.machine.l4 import canary_plan as CP
from openinterests.research.machine.wiring import _SignedTransport


def _prepare(tmp_path, carnet, *, go=None):
    plan = _plan()
    chemin = tmp_path / "GO.json"
    document = {"run": "r1", "plan_sha256": CP.empreinte(plan),
                "modules_sha256": CP.modules_digest(), "deposit_amount": 21,
                "not_before": LU, "not_after": "2026-09-17T12:00:00Z"}
    document.update(go or {})
    chemin.write_text(json.dumps(document))
    horloge = Horloge()
    run = RUN.CanaryRun(
        plan=plan, go_path=chemin, repertoire=tmp_path / "run",
        transport=_SignedTransport("testnet", account_address=COMPTE,
                                   signer=carnet, http=carnet),
        withdrawal=lambda: REFUS, now=horloge)
    run.preparer()
    OPERATEUR.unblock(journal_path=run.journal_path,
                      candidate="canary-r1", run="r1", why="GO")
    return run, horloge


def _derouler(tmp_path, carnet, decisions, **kw):
    run, horloge = _prepare(tmp_path, carnet, **kw)
    rapport = A.derouler(run, annoncer=Approbateur(run, horloge, decisions),
                         pause=horloge.attendre, ecart_s=5)
    publie = json.loads((run.repertoire / A.RAPPORT).read_text())
    assert publie == rapport
    return rapport, run


def _classes(rapport):
    return {c: k["classe"] for c, k in rapport["criteres"].items()}


def test_an_approved_round_trip_passes(tmp_path, qualifie):
    carnet = Comptes()
    rapport, run = _derouler(tmp_path, carnet, ["approuvée"])
    assert rapport["verdict"] == "PASS", rapport["constats"]
    assert set(_classes(rapport).values()) == {"établi"}
    assert rapport["intentions"] == {"proposees": 1, "decidees": 1,
                                     "consommees": 1,
                                     "non_envoyees_prouvees": 0,
                                     "rejetees": 0}
    assert rapport["metrique_6"]["premier_fill"] is not None
    couts = rapport["metrique_7"]
    assert couts["capital_depose"] == 21 and couts["couts_transfert"] is None
    assert couts["pnl_net"] == pytest.approx(-couts["frais"])
    assert couts["perte_max"] == pytest.approx(couts["frais"])
    assert carnet.position == 0 and carnet.resting == {}
    assert run.safety.armed() is True
    #: LE VERROU DE L'ÉCRIVAIN EST RENDU : un second run pourrait écrire.
    E.EcrivainCanary(run).close()


def test_every_refusal_ends_not_opened(tmp_path, qualifie):
    carnet = Comptes()
    rapport, _ = _derouler(tmp_path, carnet, ["refusée"] * 3)
    assert rapport["verdict"] == "NON OUVERT", rapport["constats"]
    classes = _classes(rapport)
    assert classes["C4"] == "non établi" and classes["C10"] == "établi"
    #: C12 EST REQUIS SANS EXÉCUTION : zéro ordre le SATISFAIT, et sa
    #: preuve le dit en clair — sans quoi NON OUVERT n'existerait pas.
    assert classes["C12"] == "établi"
    assert rapport["criteres"]["C12"]["preuve"] == (
        "0 ordres journalisés, aucun hors plan, 0 ouvertures sur 2")
    assert rapport["metrique_6"]["premier_fill"] is None
    assert rapport["intentions"]["proposees"] == 3 and carnet.orders == []
    assert rapport["intentions"]["decidees"] == 3


def test_two_unmatched_openings_end_not_opened(tmp_path, qualifie):
    carnet = Comptes(unmatched=(E.client_id("canary-r1", "ETH", 1, "open"),
                                E.client_id("canary-r1", "ETH", 2, "open")))
    rapport, _ = _derouler(tmp_path, carnet, ["approuvée"] * 2)
    assert rapport["verdict"] == "NON OUVERT", rapport["constats"]
    assert _classes(rapport)["C4"] == "établi"
    assert rapport["criteres"]["C5"]["exerce"] is False
    assert rapport["intentions"]["rejetees"] == 2


def test_a_gate_that_is_not_green_is_not_finished(tmp_path):
    """La politique gelée est vide : aucun ordre, et le rapport le dit."""
    carnet = Comptes()
    rapport, _ = _derouler(tmp_path, carnet, ["approuvée"])
    assert rapport["verdict"] == "NON TERMINÉ"
    assert _classes(rapport)["C1"] == "non établi"
    assert carnet.orders == []
    assert _classes(rapport)["C9"] == "établi"


def test_an_unprotected_entry_fails_and_is_flattened(tmp_path, qualifie):
    carnet = Comptes(stop_rejete=2)
    rapport, _ = _derouler(tmp_path, carnet, ["approuvée"])
    assert rapport["verdict"] == "FAIL"
    assert _classes(rapport)["C6"] == "contredit"
    assert carnet.position == 0
    assert rapport["criteres"]["C6"]["preuve"] == (
        "protection non établie : ['stop rejeté deux fois à 1960.0 (F5)']")
    assert rapport["criteres"]["C7"]["preuve"] == (
        "sortie non établie : aucune sortie tentée")


def test_an_unexpected_deposit_fails_before_any_order(tmp_path, qualifie):
    carnet = Comptes(derive=0.5)
    rapport, _ = _derouler(tmp_path, carnet, ["approuvée"])
    assert rapport["verdict"] == "FAIL"
    assert _classes(rapport)["C3"] == "contredit"
    assert _classes(rapport)["C10"] == "établi" and carnet.orders == []


def test_an_undetermined_opening_is_not_finished(tmp_path, qualifie):
    carnet = Comptes()
    carnet.order = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("coupure"))
    rapport, _ = _derouler(tmp_path, carnet, ["approuvée"])
    assert rapport["verdict"] == "NON TERMINÉ"
    assert _classes(rapport)["C9"] == "inconnu"
    assert rapport["criteres"]["C9"]["preuve"] == (
        "exécution indéterminée : [{'issue': 'undetermined', 'oid': None, "
        "'fills': 0}]")


def test_a_writer_that_cannot_be_built_is_still_flattened_and_reported(
        tmp_path, qualifie, monkeypatch):
    """La CONSTRUCTION de l'écrivain lève : le run publie quand même."""
    carnet = Comptes()
    monkeypatch.setattr(A, "EcrivainCanary", lambda *a, **k: (
        _ for _ in ()).throw(ExecutionRefusal("verrou pris")))
    rapport, run = _derouler(tmp_path, carnet, ["approuvée"])
    assert rapport["verdict"] == "NON TERMINÉ"
    assert rapport["criteres"]["C9"]["preuve"] == (
        "entrée interrompue : ExecutionRefusal: verrou pris")
    assert [l["cause"] for l in A._notes(run, "incident_du_deroule")] == [
        "ExecutionRefusal: verrou pris"]
    assert run.safety.armed() is True and carnet.orders == []
    assert _classes(rapport)["C8"] == "établi"


def test_an_entry_that_raises_is_still_flattened_and_reported(
        tmp_path, qualifie, monkeypatch):
    carnet = Comptes()
    monkeypatch.setattr(A, "entrer", lambda *a, **k: (_ for _ in ()).throw(
        ExecutionRefusal("panne imprévue")))
    rapport, run = _derouler(tmp_path, carnet, ["approuvée"])
    assert rapport["verdict"] == "NON TERMINÉ"
    assert rapport["criteres"]["C9"] == {
        **rapport["criteres"]["C9"], "classe": "inconnu",
        "preuve": "entrée interrompue : ExecutionRefusal: panne imprévue"}
    assert run.safety.armed() is True and carnet.orders == []
    assert [l["cause"] for l in A._notes(run, "incident_du_deroule")] == [
        "ExecutionRefusal: panne imprévue"]


def test_a_refused_exit_is_not_established(tmp_path, qualifie):
    carnet = Comptes()

    class Refus(Approbateur):
        def __call__(self, proposee):
            super().__call__(proposee)
            carnet.sortie_rejetee = True

    run, horloge = _prepare(tmp_path, carnet)
    rapport = A.derouler(run, annoncer=Refus(run, horloge, ["approuvée"]),
                         pause=horloge.attendre, ecart_s=5)
    classes = _classes(rapport)
    assert (classes["C6"], classes["C7"], classes["C8"]) == (
        "établi", "non établi", "inconnu")
    assert rapport["verdict"] == "NON TERMINÉ"
    assert rapport["criteres"]["C7"]["preuve"] == (
        "sortie non établie : rejected")
    assert "stops gardés : position ouverte" in rapport["criteres"]["C8"][
        "preuve"]


def test_an_exit_cut_off_keeps_its_reason(tmp_path, qualifie):
    carnet = Comptes()

    class Coupure(Approbateur):
        def __call__(self, proposee):
            super().__call__(proposee)
            run.safety.executor.close_position = lambda **k: (
                _ for _ in ()).throw(TransportUnavailable("coupure"))

    run, horloge = _prepare(tmp_path, carnet)
    rapport = A.derouler(run, annoncer=Coupure(run, horloge, ["approuvée"]),
                         pause=horloge.attendre, ecart_s=5)
    assert rapport["criteres"]["C7"]["preuve"] == (
        "sortie non établie : refused — coupure")


def test_an_unexplained_account_gap_fails(tmp_path, qualifie):
    carnet = Comptes()

    class Derive(Approbateur):
        def __call__(self, proposee):
            super().__call__(proposee)
            carnet.derive = -0.5

    run, horloge = _prepare(tmp_path, carnet)
    rapport = A.derouler(run, annoncer=Derive(run, horloge, ["approuvée"]),
                         pause=horloge.attendre, ecart_s=5)
    assert _classes(rapport)["C10"] == "contredit"
    assert rapport["verdict"] == "FAIL"


def test_a_follow_up_run_reports_no_new_deposit(tmp_path, qualifie):
    carnet = Comptes()
    rapport, _ = _derouler(tmp_path, carnet, ["approuvée"],
                           go={"deposit_amount": 0, "previous_run": "r0",
                               "expected_balance": 21.0})
    assert rapport["verdict"] == "PASS"
    assert rapport["metrique_7"]["capital_depose"] == 0


def test_each_consumed_intention_keeps_its_own_issue(tmp_path, qualifie):
    carnet = Comptes(unmatched=(E.client_id("canary-r1", "ETH", 1, "open"),))
    rapport, run = _derouler(tmp_path, carnet, ["approuvée"] * 2)
    issues = A._issues(run, {"fills": [{"oid": o, "sz": 0.005}
                                       for o in carnet.resting] or
                             [{"oid": f["oid"], "sz": float(f["sz"])}
                              for f in carnet.fills]})
    assert [i["issue"] for i in issues] == ["closed rejected", "ack"]
    assert issues[0]["oid"] is None and issues[1]["fills"] == 0.005
    illisibles = A._issues(run, {"fills": None})
    assert [i["fills"] for i in illisibles] == [None, None]


def test_a_divergent_go_publishes_nothing(tmp_path, qualifie):
    carnet = Comptes()
    run, horloge = _prepare(tmp_path, carnet, go={"plan_sha256": "0" * 64})
    with pytest.raises(ExecutionRefusal, match="empreinte du GO"):
        A.derouler(run, pause=horloge.attendre)
    assert not (run.repertoire / A.RAPPORT).exists()
    assert carnet.orders == []


# --- les constats du journal

def _journal(tmp_path, *lignes):
    run, _ = _prepare(tmp_path, Comptes())
    for ligne in lignes:
        Journal(run.journal_path).append(ligne)
    run.fermer()
    return run


CIBLE = {"event": "target", "cloid": "0xa", "coin": "ETH", "side": 1,
         "qty": 0.005, "boundary": 1, "intent": "open", "reduce_only": False,
         "candidate": "canary-r1"}
ACK = {"event": "ack", "cloid": "0xa", "coin": "ETH", "oid": 5,
       "candidate": "canary-r1"}
FIN = {"event": "block", "why": "fin"}


def test_a_well_formed_journal_establishes_c4_c5_c11_c12(tmp_path):
    faits = A.constats_du_journal(_journal(tmp_path, CIBLE, ACK, FIN))
    assert {c: f["classe"] for c, f in faits.items()} == {
        "C4": "établi", "C5": "établi", "C11": "établi", "C12": "établi"}


def test_an_empty_journal_leaves_c4_c5_not_exercised(tmp_path):
    faits = A.constats_du_journal(_journal(tmp_path, FIN))
    assert (faits["C4"]["exerce"], faits["C5"]["exerce"]) == (False, False)


@pytest.mark.parametrize("lignes,critere", [
    ((ACK, CIBLE, FIN), "C4"),
    ((CIBLE, ACK), "C11"),
    ((CIBLE, ACK, {"event": "unblock", "run": "r1"}, FIN), "C11"),
    (({**CIBLE, "coin": "BTC"}, FIN), "C12"),
    (({**CIBLE, "qty": 0.006}, FIN), "C12"),
    (({**CIBLE, "cloid": "0x1"}, {**CIBLE, "cloid": "0x2"},
      {**CIBLE, "cloid": "0x3"}, FIN), "C12"),
])
def test_a_malformed_journal_is_a_contradiction(tmp_path, lignes, critere):
    faits = A.constats_du_journal(_journal(tmp_path, *lignes))
    assert faits[critere]["classe"] == "contredit"


def test_the_operator_disarm_must_name_this_run(tmp_path):
    run, _ = _prepare(tmp_path, Comptes())
    lignes = Journal(run.journal_path).read()
    run.journal_path.write_text("")
    for ligne in lignes:
        Journal(run.journal_path).append(
            {k: v for k, v in ligne.items() if k not in ("t", "seq")}
            | ({"run": "r0"} if ligne["event"] == "unblock" else {}))
    Journal(run.journal_path).append(FIN)
    run.fermer()
    assert A.constats_du_journal(run)["C11"]["classe"] == "contredit"


def test_a_journal_that_does_not_start_armed_is_a_contradiction(tmp_path):
    run, _ = _prepare(tmp_path, Comptes())
    run.fermer()
    run.journal_path.write_text("")
    Journal(run.journal_path).append({"event": "unblock", "run": "r1",
                                      "candidate": "canary-r1"})
    Journal(run.journal_path).append(FIN)
    assert A.constats_du_journal(run)["C11"]["classe"] == "contredit"
