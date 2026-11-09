"""DÉROULER UN RUN SOUS GARDE — `docs/history/tranches/2026-09-18-derouler-un-run-sous-garde.md`.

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
from openinterests.research.machine.l4 import registry as R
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
        "entrée : ExecutionRefusal: verrou pris")
    assert [(l["etape"], l["cause"]) for l in
            A._notes(run, "incident_du_deroule")] == [
        ("entrée", "entrée : ExecutionRefusal: verrou pris")]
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
        "preuve": "entrée : ExecutionRefusal: panne imprévue"}
    assert run.safety.armed() is True and carnet.orders == []
    assert [(l["etape"], l["cause"]) for l in
            A._notes(run, "incident_du_deroule")] == [
        ("entrée", "entrée : ExecutionRefusal: panne imprévue")]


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


# --- la séquence terminale : chaque étape est une transition gardée

def _qui_leve(nom):
    def lever(*a, **k):
        raise RuntimeError(f"panne de {nom}")
    return lever


def _ferme(run):
    """Le run est fermé : le verrou du journal d'acceptation est rendu."""
    ecrivain = R.Writer(run.repertoire / RUN.ACCEPTATION)
    ecrivain.close()
    return True


@pytest.mark.parametrize("etape,critere,verdict", [
    ("sortir", "C7", "NON TERMINÉ"),
    ("mettre_a_plat", "C8", "NON TERMINÉ"),
    ("deux_lectures", "C9", "NON TERMINÉ"),
    ("comptabilite", "C10", "NON TERMINÉ"),
])
def test_a_failing_terminal_step_still_publishes_a_degraded_report(
        tmp_path, qualifie, monkeypatch, etape, critere, verdict):
    """Une étape terminale qui lève ne fait pas disparaître le rapport :
    son constat devient inconnu AVEC sa cause, et le run se ferme."""
    carnet = Comptes()
    monkeypatch.setattr(A, etape, _qui_leve(etape))
    rapport, run = _derouler(tmp_path, carnet, ["approuvée"])
    assert rapport["verdict"] == verdict
    assert _classes(rapport)[critere] == "inconnu"
    assert rapport["criteres"][critere]["preuve"].endswith(
        f"RuntimeError: panne de {etape}")
    incidents = [(l["etape"], l["cause"]) for l in
                 A._notes(run, "incident_du_deroule")]
    assert [e for e, _ in incidents] == [etape]
    assert _ferme(run)


def test_the_first_cause_is_never_overwritten_by_a_later_failure(
        tmp_path, qualifie, monkeypatch):
    """Deux pannes : chaque constat garde LA cause de son étape, et la
    première n'est pas écrasée par la suivante."""
    carnet = Comptes()
    monkeypatch.setattr(A, "mettre_a_plat", _qui_leve("mettre_a_plat"))
    monkeypatch.setattr(A, "comptabilite", _qui_leve("comptabilite"))
    rapport, run = _derouler(tmp_path, carnet, ["approuvée"])
    assert rapport["verdict"] == "NON TERMINÉ"
    assert rapport["criteres"]["C8"]["preuve"].endswith(
        "RuntimeError: panne de mettre_a_plat")
    assert rapport["criteres"]["C10"]["preuve"].endswith(
        "RuntimeError: panne de comptabilite")
    assert [l["etape"] for l in A._notes(run, "incident_du_deroule")] == [
        "mettre_a_plat", "comptabilite"]
    assert _ferme(run)


def test_the_first_cause_holds_when_two_steps_target_the_same_criterion(
        tmp_path, qualifie, monkeypatch):
    """L'entrée et les lectures finales visent toutes deux C9 : C9 porte
    la cause de l'ENTRÉE, et le journal les deux incidents dans l'ordre."""
    carnet = Comptes()
    monkeypatch.setattr(A, "entrer", _qui_leve("entrée"))
    monkeypatch.setattr(A, "deux_lectures", _qui_leve("deux_lectures"))
    rapport, run = _derouler(tmp_path, carnet, ["approuvée"])
    assert rapport["verdict"] == "NON TERMINÉ"
    assert rapport["criteres"]["C9"]["preuve"] == (
        "entrée : RuntimeError: panne de entrée")
    assert [(l["etape"], l["cause"]) for l in
            A._notes(run, "incident_du_deroule")] == [
        ("entrée", "entrée : RuntimeError: panne de entrée"),
        ("deux_lectures",
         "deux_lectures : RuntimeError: panne de deux_lectures")]
    assert run.safety.armed() is True and carnet.orders == []
    assert _ferme(run)


def test_an_unreadable_reference_balance_is_named_by_the_accounts(
        tmp_path, qualifie):
    """La référence des comptes est une lecture TOTALE, hors garde : elle
    ne lève pas, elle rend `None`, et ce sont les comptes qui nomment
    l'absence sur C10 — aucun incident du déroulé n'est noté."""
    carnet = Comptes(illisible=("clearinghouseState",))
    rapport, run = _derouler(tmp_path, carnet, ["approuvée"])
    assert _classes(rapport)["C10"] == "inconnu"
    assert ("solde de référence illisible : None"
            in rapport["criteres"]["C10"]["preuve"])
    assert A._notes(run, "incident_du_deroule") == []
    assert carnet.orders == []
    assert _ferme(run)


def test_a_transport_failure_at_opening_still_publishes(tmp_path, qualifie,
                                                        monkeypatch):
    """Une PANNE à l'ouverture est un incident, pas une fin muette : le
    rapport est publié, C1 inconnu avec sa cause, et le run est fermé.
    Un GO REFUSÉ, lui, ne publie rien — c'est la scène voisine."""
    carnet = Comptes()
    run, horloge = _prepare(tmp_path, carnet)
    monkeypatch.setattr(RUN.CanaryRun, "ouvrir", _qui_leve("ouvrir"))
    rapport = A.derouler(run, annoncer=Approbateur(run, horloge,
                                                   ["approuvée"]),
                         pause=horloge.attendre, ecart_s=5)
    assert rapport["verdict"] == "NON TERMINÉ"
    assert rapport["criteres"]["C1"] == {
        **rapport["criteres"]["C1"], "classe": "inconnu",
        "preuve": "ouvrir : RuntimeError: panne de ouvrir"}
    assert [(l["etape"], l["cause"]) for l in
            A._notes(run, "incident_du_deroule")] == [
        ("ouvrir", "ouvrir : RuntimeError: panne de ouvrir")]
    assert carnet.orders == [] and _ferme(run)
    assert json.loads((run.repertoire / A.RAPPORT).read_text()) == rapport


def test_the_run_is_closed_even_when_the_report_itself_raises(
        tmp_path, qualifie, monkeypatch):
    """Le rapport ne peut pas être publié : l'incident est noté, le run
    est fermé, et l'exception remonte inchangée."""
    carnet = Comptes()
    run, horloge = _prepare(tmp_path, carnet)
    monkeypatch.setattr(A, "rendre_compte", _qui_leve("rendre_compte"))
    with pytest.raises(RuntimeError, match="panne de rendre_compte"):
        A.derouler(run, annoncer=Approbateur(run, horloge, ["approuvée"]),
                   pause=horloge.attendre, ecart_s=5)
    assert [l["etape"] for l in A._notes(run, "incident_du_deroule")] == [
        "rendre_compte"]
    assert _ferme(run)
    assert not (run.repertoire / A.RAPPORT).exists()
