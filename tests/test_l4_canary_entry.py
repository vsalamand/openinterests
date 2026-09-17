"""PROPOSER L'ENTRÉE ET OBTENIR SON ACCORD — `docs/tranches/2026-09-17-proposer-et-proteger-l-entree.md`.

Le run est ouvert par les vrais verbes de la livraison précédente, sur la
doublure d'exchange ; la décision est écrite par le vrai publieur, comme le
ferait le récepteur. Aucune scène n'envoie quoi que ce soit : chacune le
vérifie sur la doublure.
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


def _acceptation(run):
    return [l["event"] for l in R.read(run.repertoire / RUN.ACCEPTATION)["lines"]]


def _intentions(run):
    return [(l["event"], l["intention_id"]) for l in
            R.read(run.repertoire / RUN.INTENTIONS)["lines"]]


def _lignes(run, evenement):
    return [l for l in R.read(run.repertoire / RUN.ACCEPTATION)["lines"]
            if l["event"] == evenement]


def _notes(run, evenement):
    return [l["raison"] for l in _lignes(run, evenement)]


# --- le chemin nominal : un accord, aucun envoi

def test_an_approved_fiche_gives_an_accord_and_sends_nothing(
        tmp_path, qualifie):
    carnet = Carnet()
    run, horloge = _ouvert(tmp_path, carnet)
    rendu, approbateur = _proposer(run, horloge, ["approuvée"])
    assert (rendu["accord"], rendu["sequence"]) == (True, 1)
    assert rendu["fiche"]["intention_id"] == "canary-r1-1"
    assert rendu["fiche"]["limit_px"] == 2010.0
    assert approbateur.vues == ["canary-r1-1"]
    assert carnet.orders == [] and carnet.cancels == []
    assert _intentions(run) == [("proposée", "canary-r1-1")]
    assert _acceptation(run)[-2:] == ["proposition", "accord"]
    assert _notes(run, "entree_arretee") == []


def test_the_fiche_is_the_plan_and_a_dated_mark():
    fiche = E.fiche_du_canary(_plan(), {"mark_px": 2000.0, "sz_decimals": 4,
                                        "funding": "0.0000125"},
                              sequence=2, instant=DEBUT)
    assert (fiche["intention_id"], fiche["limit_px"], fiche["quantity"]) == (
        "canary-r1-2", 2010.0, 0.005)
    assert (fiche["not_before"], fiche["not_after"]) == (
        "2026-09-17T10:01:00Z", "2026-09-17T10:11:00Z")
    assert fiche["cloid"] == E.client_id("canary-r1", "ETH", 2, "open")
    assert fiche["funded_capital"] == 21 and fiche["side"] == "buy"
    assert fiche["funding"].startswith("0.0000125 par heure")
    frais = 2 * 0.00045 * 0.005 * 2010.0
    assert fiche["fees"].startswith(f"{frais} (2 × taker 0.00045, lu le {LU}")
    assert fiche["risk_to_stop"].startswith(
        f"{(2010.0 - 1969.8) * 0.005 + frais} (estimation")
    assert fiche["stop_rule"] == "0.02 du prix exécuté, position relue"
    assert fiche["hash"] == E.sealed({**fiche, "hash": ""})["hash"]


def test_a_mark_without_representable_price_gives_no_fiche():
    with pytest.raises(ExecutionRefusal, match="aucun prix représentable"):
        E.fiche_du_canary(_plan(), {"mark_px": 0.0, "sz_decimals": 4},
                          sequence=1, instant=DEBUT)


def _au_taux(pct):
    plan = _plan()
    return {**plan, "stop": {**plan["stop"], "pct": pct}}


@pytest.mark.parametrize("pct", ["0.02", "0.05"])
def test_the_fiche_announces_the_plan_rate(pct):
    """Une seule source : changer le taux du plan change la règle ET le
    risque annoncés — la protection le soumettra par la même lecture."""
    fiche = E.fiche_du_canary(_au_taux(pct), {"mark_px": 2000.0,
                                              "sz_decimals": 4},
                              sequence=1, instant=DEBUT)
    assert fiche["stop_rule"] == f"{pct} du prix exécuté, position relue"
    assert E.taux_stop(_au_taux(pct)) == E.Decimal(pct)
    stop = E.representable_price(2010.0, side="sell", sz_decimals=4,
                                 ecart=E.Decimal(pct))
    assert stop == {"0.02": 1969.8, "0.05": 1909.5}[pct]
    assert fiche["risk_to_stop"].startswith(
        f"{(2010.0 - stop) * 0.005 + 2 * 0.00045 * 0.005 * 2010.0} (")


@pytest.mark.parametrize("pct", ["x", None, "0", "1", "NaN", "-0.02"])
def test_an_unusable_stop_rate_is_refused(pct):
    with pytest.raises(ExecutionRefusal, match="taux de stop"):
        E.taux_stop(_au_taux(pct))


# --- la frontière : toute sortie levée est notée, puis propagée

def _levee_notee(run, horloge, attendu, *, type_=ExecutionRefusal,
                 decisions=("approuvée",)):
    with pytest.raises(type_, match=attendu):
        _proposer(run, horloge, list(decisions))
    arrets = _notes(run, "entree_arretee")
    assert len(arrets) == 1
    assert arrets[0].startswith(f"{type_.__name__} levée — ")
    assert attendu in arrets[0]


def test_an_unrepresentable_price_is_noted_before_it_propagates(
        tmp_path, qualifie):
    carnet = Carnet()
    run, horloge = _ouvert(tmp_path, carnet)
    lecture = carnet.__call__

    def marque_infime(body):
        if body.get("type") == "metaAndAssetCtxs":
            return [{"universe": [{"name": "ETH", "szDecimals": 4}]},
                    [{"markPx": "0.000000001"}]]
        return lecture(body)

    run._transport._http = marque_infime
    _levee_notee(run, horloge, "aucun prix représentable")
    assert carnet.orders == [] and _intentions(run) == []


def test_a_human_approver_needs_an_announcement(tmp_path, qualifie):
    run, horloge = _ouvert(tmp_path, Carnet(), plan=_plan("telegram:12345"))
    ecrivain = E.EcrivainCanary(run)
    try:
        with pytest.raises(ExecutionRefusal, match="sans annonce"):
            E.proposer(run, ecrivain, pause=lambda _s: None)
    finally:
        ecrivain.close()
        run.fermer()
    assert _notes(run, "entree_arretee") == [
        "ExecutionRefusal levée — approbateur humain sans annonce : personne "
        "ne verrait la fiche"]
    assert _intentions(run) == []


def test_an_unusable_plan_rate_is_noted_before_it_propagates(
        tmp_path, qualifie):
    run, horloge = _ouvert(tmp_path, Carnet(), plan=_au_taux("x"))
    _levee_notee(run, horloge, "taux de stop illisible")


def test_a_refusal_of_the_writer_is_noted(tmp_path, qualifie):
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
    assert _notes(run, "entree_arretee") == [
        "ExecutionRefusal levée — registre brisé"]


def test_a_failing_announcement_is_noted_with_its_type(tmp_path, qualifie):
    run, horloge = _ouvert(tmp_path, Carnet())
    ecrivain = E.EcrivainCanary(run)

    def injoignable(_proposee):
        raise ConnectionError("annonce injoignable")

    try:
        with pytest.raises(ConnectionError):
            E.proposer(run, ecrivain, annoncer=injoignable,
                       pause=horloge.attendre)
    finally:
        ecrivain.close()
        run.fermer()
    assert _notes(run, "entree_arretee") == [
        "ConnectionError levée — annonce injoignable"]


# --- l'attente, les refus et les expirations

def test_a_refused_fiche_leads_to_a_new_proposal(tmp_path, qualifie):
    carnet = Carnet()
    run, horloge = _ouvert(tmp_path, carnet)
    rendu, approbateur = _proposer(run, horloge, ["refusée", "approuvée"])
    assert (rendu["accord"], rendu["sequence"]) == (True, 2)
    assert approbateur.vues == ["canary-r1-1", "canary-r1-2"]
    assert ("invalidée", "canary-r1-1") in _intentions(run)
    assert [l["intention_id"] for l in _lignes(run, "sans_accord")] == [
        "canary-r1-1"]
    assert carnet.orders == []


def test_silence_expires_each_fiche_without_accord(tmp_path, qualifie):
    carnet = Carnet()
    run, horloge = _ouvert(tmp_path, carnet)
    rendu, approbateur = _proposer(run, horloge, [])
    assert rendu == {"accord": False,
                     "raison": "aucun accord sur les fiches proposées"}
    assert len(approbateur.vues) == 3 and carnet.orders == []
    assert [e for e, _ in _intentions(run)].count("expirée") == 3
    assert horloge.t - DEBUT > 3 * 600
    assert _notes(run, "entree_arretee") == [rendu["raison"]]


def test_the_proposals_start_where_asked(tmp_path, qualifie):
    run, horloge = _ouvert(tmp_path, Carnet())
    rendu, approbateur = _proposer(run, horloge, ["approuvée"], debut=3)
    assert (rendu["accord"], rendu["sequence"]) == (True, 3)
    assert approbateur.vues == ["canary-r1-3"]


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
    assert rendu == {"accord": False, "raison": "attente au-delà de 12 "
                     "cadences sans décision ni expiration"}
    assert carnet.orders == []
    assert _notes(run, "entree_arretee") == [rendu["raison"]]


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
    raison = "aucune marque lisible — metaAndAssetCtxs : RuntimeError: coupure"
    assert rendu == {"accord": False, "raison": raison}
    assert approbateur.vues == []
    assert _notes(run, "entree_arretee") == [raison]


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


@pytest.mark.parametrize("reponse,attendu", [
    ([{"universe": [{"name": "ETH", "szDecimals": 4}]},
      [{"markPx": "2000.0", "funding": "0.00001"}]],
     {"mark_px": 2000.0, "sz_decimals": 4, "funding": "0.00001"}),
    ([{"universe": [{"name": "BTC", "szDecimals": 5}]},
      [{"markPx": "117000.0"}]], None),
    ("illisible", None),
])
def test_the_mark_is_read_for_this_coin_only(reponse, attendu):
    class T:
        def _info(self, body):
            assert body == {"type": "metaAndAssetCtxs"}
            return reponse
    lu, cause = E.lire_marque(T(), "ETH")
    assert lu == attendu and bool(cause) is (attendu is None)
