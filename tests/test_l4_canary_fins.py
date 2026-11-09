"""LES FINS DE L'ENTRÉE ET LEUR JOURNAL — `docs/history/tranches/2026-09-17-proposer-l-entree-et-obtenir-l-accord.md`.

Le run est ouvert par les vrais verbes de la livraison précédente, sur la
doublure d'exchange ; la décision est écrite par le vrai publieur, comme le
ferait le récepteur. Chaque scène d'une fin observe ENSEMBLE le résultat
rendu (ou l'exception propagée) et la ligne durable relue ; aucune scène
n'envoie quoi que ce soit, et chacune le vérifie.
"""
from __future__ import annotations

import json

import pytest

from openinterests.research.machine.execution import ExecutionRefusal
from openinterests.research.machine.l4 import canary_entry as E
from openinterests.research.machine.l4 import canary_plan as CP
from openinterests.research.machine.l4 import canary_run as RUN
from openinterests.research.machine.l4 import registry as R
from openinterests.research.machine.l4.publication import Publisher
from openinterests.research.machine.wiring import _SignedTransport
from tests.exchange_double import ExchangeDouble
from tests.l4_verrou import construction_bornee
from tests.test_l4_canary_run import COMPTE, LU, OPERATEUR, REFUS, qualifie  # noqa: F401

DEBUT = 1789639200.0 + 60                      # 2026-09-17T10:01:00Z


def _plan(approver="policy:" + "a" * 64):
    return CP.construire(
        run="r1", network="testnet", account=COMPTE, instrument="ETH",
        sz_decimals=4,
        mark={"value": 2000.0, "read_at": LU, "source": "metaAndAssetCtxs"},
        taker_fee={"value": 0.00045, "read_at": LU, "source": "barème"},
        approver=approver)


def _au_taux(pct):
    plan = _plan()
    return {**plan, "stop": {**plan["stop"], "pct": pct}}


class Carnet(ExchangeDouble):
    """La doublure, plus l'`accountValue` que l'ouverture du run lit."""

    def __call__(self, body):
        rendu = super().__call__(body)
        if body.get("type") == "clearinghouseState" and isinstance(rendu, dict):
            rendu = {**rendu, "marginSummary": {"accountValue": "21.0"}}
        return rendu


class Horloge:
    def __init__(self):
        self.t = DEBUT

    def __call__(self):
        return self.t

    def attendre(self, secondes):
        self.t += secondes


def _plan(approver="policy:" + "a" * 64):
    return CP.construire(
        run="r1", network="testnet", account=COMPTE, instrument="ETH",
        sz_decimals=4,
        mark={"value": 2000.0, "read_at": LU, "source": "metaAndAssetCtxs"},
        taker_fee={"value": 0.00045, "read_at": LU, "source": "barème"},
        approver=approver)


def _au_taux(pct):
    plan = _plan()
    return {**plan, "stop": {**plan["stop"], "pct": pct}}


def _ouvert(tmp_path, carnet, *, plan=None):
    plan = plan or _plan()
    go = tmp_path / "GO.json"
    go.write_text(json.dumps({
        "run": "r1", "plan_sha256": CP.empreinte(plan),
        "modules_sha256": CP.modules_digest(), "deposit_amount": 21,
        "not_before": LU, "not_after": "2026-09-17T12:00:00Z"}))
    horloge = Horloge()
    transport = _SignedTransport("testnet", account_address=COMPTE,
                                 signer=carnet, http=carnet)
    run = RUN.CanaryRun(plan=plan, go_path=go, repertoire=tmp_path / "run",
                        transport=transport, withdrawal=lambda: REFUS,
                        now=horloge)
    run.preparer()
    OPERATEUR.unblock(journal_path=run.journal_path,
                      candidate=plan["strategy_id"], run="r1", why="GO")
    assert run.ouvrir() == {"ouvert": True}
    return run, horloge


class Approbateur:
    """Le récepteur, simulé : il décide chaque fiche selon une liste."""

    def __init__(self, run, horloge, decisions):
        self.run, self.horloge, self.decisions = run, horloge, list(decisions)
        self.vues = []

    def __call__(self, proposee):
        self.vues.append(proposee["intention_id"])
        geste = self.decisions.pop(0) if self.decisions else None
        if geste is None:
            return
        publieur = Publisher(self.run.repertoire / RUN.DECISIONS,
                             now=lambda: E._utc(self.horloge()))
        try:
            ligne = publieur.decide({
                "event": geste, "intention_id": proposee["intention_id"],
                "nonce": proposee["nonce"],
                "not_before": proposee["not_before"],
                "not_after": proposee["not_after"]})
            publieur.publish({"intention_id": proposee["intention_id"],
                              "sha": ligne["sha"]})
        finally:
            publieur.close()


def _proposer(run, horloge, decisions, **kw):
    ecrivain = E.EcrivainCanary(run)
    approbateur = Approbateur(run, horloge, decisions)
    try:
        return E.proposer(run, ecrivain, annoncer=approbateur,
                          pause=horloge.attendre, **kw), approbateur
    finally:
        ecrivain.close()
        run.fermer()


def _lignes(run, evenement):
    return [l for l in R.read(run.repertoire / RUN.ACCEPTATION)["lines"]
            if l["event"] == evenement]


def _intentions(run):
    return [(l["event"], l["intention_id"]) for l in
            R.read(run.repertoire / RUN.INTENTIONS)["lines"]]


def _memes_causes(run, evenement, rendu):
    """La ligne durable et le résultat portent LA MÊME cause, pas deux
    textes voisins."""
    ligne = _lignes(run, evenement)[-1]
    assert (ligne["fin"], ligne["cause"]) == (rendu["fin"], rendu["cause"])
    return ligne


# --- la table des fins, ligne par ligne

def test_an_approved_fiche_gives_an_accord_and_sends_nothing(
        tmp_path, qualifie):
    carnet = Carnet()
    run, horloge = _ouvert(tmp_path, carnet)
    rendu, approbateur = _proposer(run, horloge, ["approuvée"])
    assert (rendu["accord"], rendu["fin"], rendu["sequence"]) == (
        True, "accord", 1)
    assert rendu["fiche"]["intention_id"] == "canary-r1-1"
    assert rendu["fiche"]["limit_px"] == 2010.0
    assert approbateur.vues == ["canary-r1-1"]
    assert carnet.orders == [] and carnet.cancels == []
    assert _intentions(run) == [("proposée", "canary-r1-1")]
    assert rendu["cause"] == "accord consommable à 2026-09-17T10:01:00Z"
    assert _memes_causes(run, "fin_de_fiche", rendu)["intention_id"] == (
        "canary-r1-1")
    assert _lignes(run, "fin_de_proposition") == []


def test_a_refused_fiche_leads_to_a_new_proposal(tmp_path, qualifie):
    carnet = Carnet()
    run, horloge = _ouvert(tmp_path, carnet)
    rendu, approbateur = _proposer(run, horloge, ["refusée", "approuvée"])
    assert (rendu["accord"], rendu["sequence"]) == (True, 2)
    assert approbateur.vues == ["canary-r1-1", "canary-r1-2"]
    assert ("invalidée", "canary-r1-1") in _intentions(run)
    refus = _lignes(run, "fin_de_fiche")[0]
    assert (refus["fin"], refus["intention_id"]) == ("refus", "canary-r1-1")
    assert "refusée" in refus["cause"]
    assert carnet.orders == []


def test_silence_expires_each_fiche_with_its_own_cause(tmp_path, qualifie):
    """LA CAUSE DE L'EXPIRATION EST CELLE DE LA FENÊTRE, pas le verdict du
    dernier tour de scrutation — c'est le défaut qui a fait reconcevoir."""
    carnet = Carnet()
    run, horloge = _ouvert(tmp_path, carnet)
    rendu, approbateur = _proposer(run, horloge, [])
    assert rendu["accord"] is False and rendu["fin"] == "budget"
    assert rendu["cause"] == "3 fiches proposées, aucun accord"
    assert len(approbateur.vues) == 3 and carnet.orders == []
    assert [e for e, _ in _intentions(run)].count("expirée") == 3
    fins = _lignes(run, "fin_de_fiche")
    assert [l["fin"] for l in fins] == ["expiration"] * 3
    for ligne in fins:
        assert ligne["cause"].startswith("fenêtre close à 2026-09-17T10:")
        assert "not_after " in ligne["cause"]
    assert _memes_causes(run, "fin_de_proposition", rendu)


def test_a_clock_that_does_not_move_ends_the_wait(tmp_path, qualifie):
    carnet = Carnet()
    run, horloge = _ouvert(tmp_path, carnet)
    ecrivain = E.EcrivainCanary(run)
    try:
        rendu = E.proposer(run, ecrivain, annoncer=lambda p: None,
                           pause=lambda _s: None)
    finally:
        ecrivain.close()
        run.fermer()
    assert rendu["accord"] is False and rendu["fin"] == "attente"
    assert rendu["cause"] == ("attente au-delà de 12 cadences sans décision "
                             "ni expiration")
    assert carnet.orders == []
    assert _memes_causes(run, "fin_de_proposition", rendu)
    assert _lignes(run, "fin_de_fiche") == []


def test_the_proposal_budget_ends_the_series(tmp_path, qualifie):
    run, horloge = _ouvert(tmp_path, Carnet())
    rendu, approbateur = _proposer(run, horloge, ["refusée"] * 3)
    assert (rendu["accord"], rendu["fin"]) == (False, "budget")
    assert rendu["cause"] == "3 fiches proposées, aucun accord"
    assert len(approbateur.vues) == 3
    assert [l["fin"] for l in _lignes(run, "fin_de_fiche")] == ["refus"] * 3
    assert _memes_causes(run, "fin_de_proposition", rendu)


def test_without_a_readable_mark_nothing_is_proposed(tmp_path, qualifie):
    carnet = Carnet()
    run, horloge = _ouvert(tmp_path, carnet)
    lecture = carnet.__call__

    def sans_marque(body):
        if body.get("type") == "metaAndAssetCtxs":
            raise RuntimeError("coupure")
        return lecture(body)

    run._transport._http = sans_marque
    rendu, approbateur = _proposer(run, horloge, ["approuvée"])
    assert (rendu["accord"], rendu["fin"]) == (False, "marque")
    assert rendu["cause"] == "metaAndAssetCtxs : RuntimeError: coupure"
    assert approbateur.vues == [] and _intentions(run) == []
    assert _memes_causes(run, "fin_de_proposition", rendu)


def test_a_malformed_mark_response_is_a_named_cause(tmp_path, qualifie):
    """Une structure inattendue est une cause, jamais une exception brute."""
    carnet = Carnet()
    run, horloge = _ouvert(tmp_path, carnet)
    lecture = carnet.__call__

    def mal_formee(body):
        if body.get("type") == "metaAndAssetCtxs":
            return [{"universe": [{"name": "ETH", "szDecimals": 4}]}, []]
        return lecture(body)

    run._transport._http = mal_formee
    rendu, _ = _proposer(run, horloge, ["approuvée"])
    assert (rendu["accord"], rendu["fin"]) == (False, "marque")
    assert rendu["cause"] == "aucune marque lisible pour ETH"
    assert _memes_causes(run, "fin_de_proposition", rendu)


def test_an_unrepresentable_price_gives_a_named_cause(tmp_path, qualifie):
    carnet = Carnet()
    run, horloge = _ouvert(tmp_path, carnet)
    lecture = carnet.__call__

    def marque_infime(body):
        if body.get("type") == "metaAndAssetCtxs":
            return [{"universe": [{"name": "ETH", "szDecimals": 4}]},
                    [{"markPx": "0.000000001"}]]
        return lecture(body)

    run._transport._http = marque_infime
    rendu, _ = _proposer(run, horloge, ["approuvée"])
    assert (rendu["accord"], rendu["fin"]) == (False, "fiche")
    assert rendu["cause"].endswith("aucun prix représentable")
    assert carnet.orders == [] and _intentions(run) == []
    assert _memes_causes(run, "fin_de_proposition", rendu)


@pytest.mark.parametrize("pct,cause", [
    ("x", "taux de stop illisible — "),
    (None, "taux de stop illisible — "),
    ("0", "taux de stop 0 hors de ]0, 1["),
    ("1", "taux de stop 1 hors de ]0, 1["),
    ("NaN", "taux de stop NaN hors de ]0, 1["),
    ("-0.02", "taux de stop -0.02 hors de ]0, 1["),
])
def test_an_unusable_stop_rate_is_a_named_cause(tmp_path, qualifie, pct, cause):
    taux, rendue = E.taux_stop(_au_taux(pct))
    assert taux is None and rendue.startswith(cause)
    run, horloge = _ouvert(tmp_path, Carnet(), plan=_au_taux(pct))
    rendu, _ = _proposer(run, horloge, ["approuvée"])
    assert (rendu["accord"], rendu["fin"]) == (False, "fiche")
    assert rendu["cause"] == rendue
    assert _memes_causes(run, "fin_de_proposition", rendu)


def test_an_impossible_announcement_is_a_named_cause(tmp_path, qualifie):
    carnet = Carnet()
    run, horloge = _ouvert(tmp_path, carnet)
    ecrivain = E.EcrivainCanary(run)

    def injoignable(_proposee):
        raise ConnectionError("annonce injoignable")

    try:
        rendu = E.proposer(run, ecrivain, annoncer=injoignable,
                           pause=horloge.attendre)
    finally:
        ecrivain.close()
        run.fermer()
    assert (rendu["accord"], rendu["fin"]) == (False, "annonce")
    assert rendu["cause"] == ("annonce impossible — ConnectionError: annonce "
                              "injoignable")
    assert _memes_causes(run, "fin_de_proposition", rendu)["intention_id"] == (
        "canary-r1-1")
    assert carnet.orders == []


def test_a_human_approver_needs_an_announcement(tmp_path, qualifie):
    run, horloge = _ouvert(tmp_path, Carnet(), plan=_plan("telegram:12345"))
    ecrivain = E.EcrivainCanary(run)
    try:
        rendu = E.proposer(run, ecrivain, pause=lambda _s: None)
    finally:
        ecrivain.close()
        run.fermer()
    assert (rendu["accord"], rendu["fin"]) == (False, "garde")
    assert rendu["cause"] == ("approbateur humain sans annonce : personne ne "
                              "verrait la fiche")
    assert _intentions(run) == []
    assert _memes_causes(run, "fin_de_proposition", rendu)


def test_an_unforeseen_error_is_named_and_propagated(tmp_path, qualifie):
    """Le dernier filet : ce qu'aucune transition n'a nommé est noté avec
    son type, puis propagé INCHANGÉ."""
    run, horloge = _ouvert(tmp_path, Carnet())
    ecrivain = E.EcrivainCanary(run)
    ecrivain.propose = lambda *a, **k: (_ for _ in ()).throw(
        ExecutionRefusal("registre brisé"))
    try:
        with pytest.raises(ExecutionRefusal, match="registre brisé"):
            E.proposer(run, ecrivain, annoncer=lambda p: None,
                       pause=horloge.attendre)
    finally:
        ecrivain.close()
        run.fermer()
    ligne = _lignes(run, "fin_de_proposition")[-1]
    assert (ligne["fin"], ligne["cause"], ligne["accord"]) == (
        "imprévue", "ExecutionRefusal: registre brisé", False)


def test_the_proposals_start_where_asked(tmp_path, qualifie):
    run, horloge = _ouvert(tmp_path, Carnet())
    rendu, approbateur = _proposer(run, horloge, ["approuvée"], debut=3)
    assert (rendu["accord"], rendu["sequence"]) == (True, 3)
    assert approbateur.vues == ["canary-r1-3"]


def test_the_budget_counts_the_fiches_of_this_series(tmp_path, qualifie):
    """Reprise au rang 2 : le budget compte SES fiches, pas celles du plan."""
    run, horloge = _ouvert(tmp_path, Carnet())
    rendu, approbateur = _proposer(run, horloge, ["refusée"] * 2, debut=2)
    assert (rendu["accord"], rendu["fin"]) == (False, "budget")
    assert rendu["cause"] == "2 fiches proposées, aucun accord"
    assert approbateur.vues == ["canary-r1-2", "canary-r1-3"]
    assert _memes_causes(run, "fin_de_proposition", rendu)


def test_the_run_has_a_single_intentions_writer(tmp_path, qualifie):
    """Bornée : sous un verrou qui attendrait, la scène échoue sans bloquer."""
    run, _ = _ouvert(tmp_path, Carnet())
    ecrivain = E.EcrivainCanary(run)
    try:
        refus = construction_bornee(lambda: E.EcrivainCanary(run),
                                    ecrivain.close)
        assert isinstance(refus, ExecutionRefusal), refus
        assert "seconde instance" in str(refus)
    finally:
        ecrivain.close()
        run.fermer()


# --- l'émetteur Telegram, construit sur l'écrivain du run

def test_a_telegram_emitter_proposes_on_the_runs_writer_in_the_safe_order(
        tmp_path, qualifie):
    """L'émetteur envoie SANS clavier, écrit `proposée` avec le `message_id`
    rendu, puis arme — sur l'écrivain du run, sans second verrou. La
    proposition est alors celle que le récepteur saura reconnaître
    (condition *(iv)*), et l'attente se termine sur la fenêtre, comme pour
    toute fiche non décidée."""
    from openinterests.research.machine.l4.emission import Emetteur
    from tests.l4_telegram_double import TelegramDouble
    carnet = Carnet()
    run, horloge = _ouvert(tmp_path, Carnet(), plan=_plan("telegram:12345"))
    double = TelegramDouble(jeton="j", chat=7)
    ecrivain = E.EcrivainCanary(run)
    try:
        emetteur = Emetteur(double, ecrivain, jeton="j", chat=7)
        rendu = E.proposer(run, ecrivain, emetteur=emetteur,
                           pause=horloge.attendre)
    finally:
        ecrivain.close()
        run.fermer()
    #: Chaque fiche du budget est proposée, montrée, puis expire sans
    #: décision : la fin est le budget épuisé, et aucun ordre n'existe.
    assert (rendu["accord"], rendu["fin"]) == (False, "budget")
    proposees = [l for l in R.read(run.repertoire / RUN.INTENTIONS)["lines"]
                 if l["event"] == "proposée"]
    assert len(proposees) == run.plan["proposals_max"]
    for proposee, notee in zip(proposees, _lignes(run, "proposition")):
        assert proposee["message_id"] in double.envoyes
        assert "Review order" in str(
            double.envoyes[proposee["message_id"]]["reply_markup"])
        assert notee["message_id"] == proposee["message_id"]
    assert double.appels[:2] == ["send_message", "edit_message_reply_markup"]
    assert carnet.orders == []


def test_an_emitter_that_cannot_send_is_a_named_end_not_an_incident(
        tmp_path, qualifie):
    from openinterests.research.machine.l4.emission import Emetteur
    from tests.l4_telegram_double import TelegramDouble
    run, horloge = _ouvert(tmp_path, Carnet(), plan=_plan("telegram:12345"))
    double = TelegramDouble(jeton="j", chat=7,
                            pannes={"send_message": "service down"})
    ecrivain = E.EcrivainCanary(run)
    try:
        rendu = E.proposer(run, ecrivain,
                           emetteur=Emetteur(double, ecrivain, jeton="j", chat=7),
                           pause=horloge.attendre)
    finally:
        ecrivain.close()
        run.fermer()
    assert (rendu["accord"], rendu["fin"]) == (False, "annonce")
    assert rendu["cause"].startswith("émission impossible — PanneTelegram")
    assert _intentions(run) == []
    assert _memes_causes(run, "fin_de_proposition", rendu)


def test_an_announcement_and_an_emitter_together_are_refused(tmp_path, qualifie):
    run, horloge = _ouvert(tmp_path, Carnet(), plan=_plan("telegram:12345"))
    ecrivain = E.EcrivainCanary(run)
    try:
        rendu = E.proposer(run, ecrivain, annoncer=lambda _p: None,
                           emetteur=object(), pause=horloge.attendre)
    finally:
        ecrivain.close()
        run.fermer()
    assert (rendu["accord"], rendu["fin"]) == (False, "garde")
    assert _intentions(run) == []
