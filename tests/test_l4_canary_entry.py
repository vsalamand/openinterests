"""PROPOSER ET PROTÉGER L'ENTRÉE — `docs/tranches/2026-09-17-proposer-et-proteger-l-entree.md`.

Le run est ouvert par les vrais verbes de la livraison précédente, sur la
doublure d'exchange à carnet ; la décision est écrite par le vrai publieur,
comme le ferait le récepteur.
"""
from __future__ import annotations

import json

import pytest

from openinterests.research.machine import prelive
from openinterests.research.machine.execution import ExecutionRefusal, Journal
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
    """La doublure, plus ce que le canary lit : `accountValue`, `px` des
    fills par `oid`, et l'expiration du signataire."""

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
        rendu = super().__call__(body)
        if body.get("type") == "clearinghouseState" and isinstance(rendu, dict):
            rendu = {**rendu, "marginSummary": {"accountValue": "21.0"}}
        return rendu

    def order(self, coin, buys, qty, px, kind, cloid=None, reduce_only=False):
        if "trigger" in (kind or {}) and self.stop_rejete:
            self.stop_rejete -= 1
            self.orders.append({"coin": coin, "kind": kind, "cloid": cloid})
            return {"status": "ok", "response": {"type": "order", "data": {
                "statuses": [{"error": "Invalid trigger price."}]}}}
        return super().order(coin, buys, qty, px, kind, cloid=cloid,
                             reduce_only=reduce_only)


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


def _entrer(run, horloge, decisions, **kw):
    ecrivain = E.EcrivainCanary(run)
    approbateur = Approbateur(run, horloge, decisions)
    try:
        return E.entrer(run, ecrivain, annoncer=approbateur,
                        pause=horloge.attendre, **kw), approbateur
    finally:
        ecrivain.close()
        run.fermer()


def _acceptation(run):
    return [l["event"] for l in R.read(run.repertoire / RUN.ACCEPTATION)["lines"]]


def _intentions(run):
    return [(l["event"], l["intention_id"]) for l in
            R.read(run.repertoire / RUN.INTENTIONS)["lines"]]


# --- le chemin nominal

def test_an_approved_fiche_is_sent_then_protected(tmp_path, qualifie):
    carnet = Carnet()
    run, horloge = _ouvert(tmp_path, carnet)
    rendu, _ = _entrer(run, horloge, ["approuvée"])
    assert rendu == {"entree": True, "protege": True, "stop": 1960.0,
                     "prix_execute": 2000.0}
    ouverture, stop = carnet.orders
    assert (ouverture["px"], ouverture["qty"], ouverture["kind"]) == (
        2010.0, 0.005, {"limit": {"tif": "Ioc"}})
    assert stop["kind"]["trigger"]["triggerPx"] == 1960.0
    assert stop["reduce_only"] is True and stop["qty"] == 0.005
    assert carnet.expires_after is None
    assert [l["event"] for l in Journal(run.journal_path).read()][2:] == [
        "target", "ack", "fill", "target", "ack", "stop"]
    assert _acceptation(run)[-3:] == ["proposition", "issue", "stop"]
    assert _intentions(run) == [("proposée", "canary-r1-1"),
                                ("consommée", "canary-r1-1"),
                                ("issue", "canary-r1-1")]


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


# --- l'attente, les refus et les expirations

def test_a_refused_fiche_leads_to_a_new_proposal(tmp_path, qualifie):
    carnet = Carnet()
    run, horloge = _ouvert(tmp_path, carnet)
    rendu, approbateur = _entrer(run, horloge, ["refusée", "approuvée"])
    assert rendu["protege"] is True
    assert approbateur.vues == ["canary-r1-1", "canary-r1-2"]
    assert ("invalidée", "canary-r1-1") in _intentions(run)
    assert "sans_accord" in _acceptation(run)
    assert len(carnet.orders) == 2


def _lignes(run, evenement):
    return [l for l in R.read(run.repertoire / RUN.ACCEPTATION)["lines"]
            if l["event"] == evenement]


def _notes(run, evenement):
    return [l["raison"] for l in _lignes(run, evenement)]


def test_silence_expires_each_fiche_and_nothing_is_sent(tmp_path, qualifie):
    carnet = Carnet()
    run, horloge = _ouvert(tmp_path, carnet)
    rendu, approbateur = _entrer(run, horloge, [])
    assert rendu == {"entree": False, "raison": "aucune ouverture exécutée"}
    assert len(approbateur.vues) == 3 and carnet.orders == []
    assert [e for e, _ in _intentions(run)].count("expirée") == 3
    assert _notes(run, "entree_arretee") == ["aucune ouverture exécutée"]
    assert horloge.t - DEBUT > 3 * 600


def test_an_unmatched_ioc_allows_a_second_opening(tmp_path, qualifie):
    premier = E.client_id("canary-r1", "ETH", 1, "open")
    carnet = Carnet(unmatched=(premier,))
    run, horloge = _ouvert(tmp_path, carnet)
    rendu, _ = _entrer(run, horloge, ["approuvée", "approuvée"])
    assert rendu["protege"] is True
    assert [o["cloid"] for o in carnet.orders][:2] == [
        premier, E.client_id("canary-r1", "ETH", 2, "open")]


def test_two_consumed_openings_end_the_entry(tmp_path, qualifie):
    carnet = Carnet(unmatched=(E.client_id("canary-r1", "ETH", 1, "open"),
                               E.client_id("canary-r1", "ETH", 2, "open")))
    run, horloge = _ouvert(tmp_path, carnet)
    rendu, approbateur = _entrer(run, horloge, ["approuvée"] * 3)
    assert rendu == {"entree": False, "raison": "aucune ouverture exécutée"}
    assert len(approbateur.vues) == 2 and len(carnet.orders) == 2


def test_an_undetermined_issue_never_allows_a_second_opening(
        tmp_path, qualifie):
    carnet = Carnet()
    carnet.order = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("coupure"))
    run, horloge = _ouvert(tmp_path, carnet)
    rendu, approbateur = _entrer(run, horloge, ["approuvée"] * 3)
    assert rendu["entree"] is False and "undetermined" in rendu["raison"]
    assert _notes(run, "entree_arretee") == [rendu["raison"]]
    assert approbateur.vues == ["canary-r1-1"]


def test_a_clock_that_does_not_move_ends_the_wait(tmp_path, qualifie):
    carnet = Carnet()
    run, horloge = _ouvert(tmp_path, carnet)
    ecrivain = E.EcrivainCanary(run)
    try:
        rendu = E.entrer(run, ecrivain, pause=lambda _s: None)
    finally:
        ecrivain.close()
        run.fermer()
    assert rendu == {"entree": False, "raison": "attente au-delà de 12 "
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
    rendu, approbateur = _entrer(run, horloge, ["approuvée"])
    raison = "aucune marque lisible — metaAndAssetCtxs : RuntimeError: coupure"
    assert rendu == {"entree": False, "raison": raison}
    assert approbateur.vues == []
    assert _notes(run, "entree_arretee") == [raison]


def test_a_human_approver_needs_an_announcement(tmp_path, qualifie):
    carnet = Carnet()
    run, _ = _ouvert(tmp_path, carnet, plan=_plan("telegram:12345"))
    ecrivain = E.EcrivainCanary(run)
    try:
        with pytest.raises(ExecutionRefusal, match="sans annonce"):
            E.entrer(run, ecrivain, pause=lambda _s: None)
    finally:
        ecrivain.close()
        run.fermer()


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


# --- la protection

def test_a_rejected_stop_is_placed_again_once(tmp_path, qualifie):
    carnet = Carnet(stop_rejete=1)
    run, horloge = _ouvert(tmp_path, carnet)
    rendu, _ = _entrer(run, horloge, ["approuvée"])
    assert rendu["protege"] is True
    assert [l["essai"] for l in R.read(run.repertoire / RUN.ACCEPTATION)[
        "lines"] if l["event"] == "stop"] == [1, 2]


def test_a_stop_rejected_twice_stops_the_entry(tmp_path, qualifie):
    carnet = Carnet(stop_rejete=2)
    run, horloge = _ouvert(tmp_path, carnet)
    rendu, _ = _entrer(run, horloge, ["approuvée"])
    raison = "protection non établie : stop rejeté deux fois (F5)"
    assert rendu == {"entree": True, "protege": False, "raison": raison}
    assert _notes(run, "entree_arretee") == [raison]


def test_an_unreadable_executed_price_leaves_the_position_unprotected(
        tmp_path, qualifie):
    carnet = Carnet(fills_illisibles=2)
    run, horloge = _ouvert(tmp_path, carnet)
    rendu, _ = _entrer(run, horloge, ["approuvée"])
    assert rendu["entree"] is True and rendu["protege"] is False
    assert len(carnet.orders) == 1
    cause = "aucun fill exploitable pour l'oid 101"
    assert [(l["essai"], l["cause"]) for l in _lignes(
        run, "prix_execute_illisible")] == [(1, cause), (2, cause)]
    assert _notes(run, "entree_arretee") == ["protection non établie : " + cause]


def test_an_executed_price_read_once_unreadable_is_read_again(
        tmp_path, qualifie):
    carnet = Carnet(fills_illisibles=1)
    run, horloge = _ouvert(tmp_path, carnet)
    rendu, _ = _entrer(run, horloge, ["approuvée"])
    assert rendu["protege"] is True and rendu["prix_execute"] == 2000.0
    rate, = _lignes(run, "prix_execute_illisible")
    assert rate["essai"] == 1 and _lignes(run, "stop")[0]["t"] > rate["t"]
    assert _notes(run, "entree_arretee") == []


@pytest.mark.parametrize("fills,attendu", [
    ([{"oid": 7, "px": "100", "sz": "1"}, {"oid": 7, "px": "110", "sz": "3"}],
     107.5),
    ([{"oid": 8, "px": "100", "sz": "1"}], None),
    ([{"oid": 7, "px": "100", "sz": "0"}], None),
    ([{"oid": 7, "px": "x", "sz": "1"}], None),
    ("illisible", None),
])
def test_the_executed_price_is_the_weighted_mean_of_this_oid(fills, attendu):
    """Une absence porte toujours sa cause : une panne n'est pas un vide."""
    class T:
        account_address = COMPTE

        def _info(self, body):
            assert body == {"type": "userFills", "user": COMPTE}
            return fills
    prix, cause = E.prix_execute(T(), 7)
    assert prix == attendu and bool(cause) is (attendu is None)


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
