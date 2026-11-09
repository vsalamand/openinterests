"""CÂBLER L'ORDRE APPROUVÉ — `docs/history/tranches/2026-09-17-cabler-l-ordre-approuve.md`.
Tout est réel sauf le signataire, doublure stricte."""
from __future__ import annotations

import ast
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest

from openinterests.research.machine import execution
from openinterests.research.machine.execution import (
    ExecutionRefusal, TransportUnavailable, client_id)
from openinterests.research.machine.hl_transport import KEY_ENV
from openinterests.research.machine.l4 import approved_order as AO
from openinterests.research.machine.l4 import lifecycle as LC
from openinterests.research.machine.l4 import registry as R
from openinterests.research.machine.wiring import _SignedTransport
from tests.l4_signer_double import (COMPTE, RESEAU, StrictSigner, rejete,
                                    transport)
from tests.test_l4_consumable import (ID, NA, QUAND, _decider,
                                      _ecrire_intentions, _fiche)
from tests.test_l4_consumption import _journal_l1
from tests.test_wiring_frontier import sdk_types  # noqa: F401 - fixture

DOUBLE = Path(__file__).resolve().parent / "l4_signer_double.py"
STRATEGIE, COIN, FRONTIERE = "canary-run-1", "BTC", 42
CLOID = client_id(STRATEGIE, COIN, FRONTIERE, "open")
PRIX, QUANTITE = 2010.0, 0.0005
APRES = "2026-09-16T00:00:00Z"
NA_MS = int(datetime(2026, 9, 15, 23, 59, 59,
                     tzinfo=timezone.utc).timestamp()) * 1000
#: THE SIGNED REQUEST'S EXPIRY: the short window from the runner's instant, never the fiche's end (review 2026-11-01).
SIGNE_MS = AO.millisecondes(QUAND) + AO.SIGNED_REQUEST_WINDOW_MS

NUL = (QUAND, "illisible pour un ordre")
OUVERTURE = {"cloid": CLOID, "coin": COIN, "side": 1, "qty": QUANTITE,
             "reduce_only": False}

pytestmark = pytest.mark.usefixtures("sdk_types")


def _chemins(tmp_path):
    racine = tmp_path / "registres"
    return (racine / "intentions.jsonl", racine / "decisions.jsonl",
            racine / "execution.jsonl")


def _fiche_ordre(**change) -> dict:
    valeurs = dict(network=RESEAU, account=COMPTE, coin=COIN, side="buy",
                   quantity=QUANTITE, limit_px=PRIX, cloid=CLOID,
                   order_type="limit IOC")
    valeurs.update(change)
    return _fiche(**valeurs)


def _accord(tmp_path, *, strategie=STRATEGIE, decider=True, publier=True,
            evenement="approuvée", l1=(), **change):
    ci, cd, cj = _chemins(tmp_path)
    _ecrire_intentions(ci, {"event": "proposée", **_fiche_ordre(**change),
                            "strategy_id": strategie, "nonce": "n-1"})
    if decider:
        _decider(cd, publier=publier, event=evenement, **(
            {"not_after": change["not_after"]} if "not_after" in change
            else {}))
    _journal_l1(cj, *l1)


def _runner(tmp_path, signataire=None, *, now=lambda: QUAND, transport_=None):
    ci, cd, cj = _chemins(tmp_path)
    return AO.ApprovedOrderRunner(
        ci, decisions_path=cd, journal_path=cj, now=now,
        transport=transport_ or transport(signataire or StrictSigner()))


def _lignes(chemin, evenement=None) -> list:
    return [l for l in R.read(chemin)["lines"]
            if evenement is None or l.get("event") == evenement]


def _l1(tmp_path) -> list:
    return execution.Journal(_chemins(tmp_path)[2]).read()


def _envoyer(tmp_path, signataire, *, within=None, **kw):
    runner = _runner(tmp_path, signataire, **kw)
    try:
        return runner.envoyer(ID, boundary=FRONTIERE, within=within)
    finally:
        runner.close()


@pytest.mark.parametrize("sens,achat,cote", [("buy", True, 1),
                                              ("sell", False, -1)])
def test_the_approved_order_is_exactly_the_fiche(tmp_path, sens, achat, cote):
    _accord(tmp_path, side=sens)
    signataire = StrictSigner()
    issue = _envoyer(tmp_path, signataire)
    assert signataire.appels == [{
        "verbe": "order", "coin": COIN, "achat": achat, "sz": QUANTITE,
        "px": PRIX, "type": {"limit": {"tif": "Ioc"}}, "r": False,
        "c": CLOID, "expires_after": SIGNE_MS}]
    assert signataire.expires_after is None
    assert issue["nature"] == "exchange" and issue["issue"] == "ack"
    ci = _chemins(tmp_path)[0]
    assert [l["event"] for l in _lignes(ci)] == [
        "proposée", "consommée", "issue"]
    cibles = [l for l in _l1(tmp_path) if l.get("event") == "target"]
    assert [(c["cloid"], c["side"], c["qty"], c["candidate"])
            for c in cibles] == [(CLOID, cote, QUANTITE, STRATEGIE)]
    assert _l1(tmp_path)[issue["ligne_l1"] - 1]["event"] == "ack"
    assert LC.fin_locale(R.read(ci), ID)["fin"] == LC.TERMINEE


@pytest.mark.parametrize("altere", [
    {"qty": QUANTITE * 2}, {"side": -1}, {"coin": "ETH"},
    {"cloid": "0x" + "d" * 32}, {"limit_px": 1.0}, {"kind": "market"},
])
def test_the_port_refuses_any_other_opening(altere):
    signataire = StrictSigner()
    port = AO.ApprovedOrderPort(transport(signataire), _fiche_ordre())
    with pytest.raises(ExecutionRefusal, match="hors de l'accord"):
        port.place({**OUVERTURE, **altere})
    assert signataire.appels == []


def test_the_port_signs_one_opening_at_most():
    signataire = StrictSigner()
    port = AO.ApprovedOrderPort(transport(signataire), _fiche_ordre())
    assert port.place(dict(OUVERTURE))["outcome"] == "accepted"
    with pytest.raises(ExecutionRefusal, match="déjà émis"):
        port.place(dict(OUVERTURE))
    assert len(signataire.appels) == 1


@pytest.mark.parametrize("signataire,attendu", [
    (StrictSigner(reponse=rejete()), "rejected"),
    (StrictSigner(leve=RuntimeError("coupure")), "unknown"),
    (StrictSigner(reponse={"status": "err"}), "unknown"),
])
def test_the_expiry_is_reset_on_every_answer(signataire, attendu):
    port = AO.ApprovedOrderPort(transport(signataire), _fiche_ordre())
    assert port.place(dict(OUVERTURE))["outcome"] == attendu
    assert [a["expires_after"] for a in signataire.appels] == [NA_MS]
    assert signataire.expires_after is None


def test_exits_stops_and_cancels_never_carry_an_expiry():
    signataire = StrictSigner()
    port = AO.ApprovedOrderPort(transport(signataire), _fiche_ordre())
    sortie = {"cloid": "0x" + "e" * 32, "coin": COIN, "side": -1,
              "qty": QUANTITE, "reduce_only": True}
    stop = {**sortie, "cloid": "0x" + "f" * 32, "kind": "stop",
            "trigger_px": 1900.0}
    for geste in (lambda: port.place(dict(sortie)),
                  lambda: port.place(dict(stop)),
                  lambda: port.cancel(CLOID, COIN)):
        signataire.set_expires_after(NA_MS)
        geste()
    assert [(a["verbe"], a["expires_after"]) for a in signataire.appels] \
        == [("order", None), ("order", None), ("cancel", None)]
    assert all(a["r"] for a in signataire.appels[:2])


def test_the_expiry_is_the_fiche_instant_in_milliseconds():
    assert AO.millisecondes(NA) == NA_MS
    assert {AO.millisecondes(x) for x in (
        "2026-09-15T23:59:59", "2026-9-15T23:59:59Z", None, 5)} == {None}


@pytest.mark.parametrize("accord,maintenant,motif", [
    ({"decider": False}, QUAND, "registre des décisions absent"),
    ({"evenement": "refusée"}, QUAND, "un refus n'autorise rien"),
    ({"publier": False}, QUAND, "aucune publication"),
    ({}, APRES, "hors de sa fenêtre"),
    ({"strategie": "autre"}, QUAND, "ne redonnent pas le cloid"),
    ({"network": "mainnet"}, QUAND, "lié à mainnet"),
    ({"account": "0x" + "ab" * 20}, QUAND, "transport sur"),
    ({"side": "long"}, *NUL),
    ({"quantity": -1}, *NUL),
    ({"limit_px": float("inf")}, *NUL),
    ({"limit_px": 0}, *NUL),
    ({"limit_px": "2010"}, *NUL),
    ({"limit_px": True}, *NUL),
    ({"not_after": "2026-09-15T23:59:59.000Z"}, *NUL),
])
def test_an_unusable_agreement_changes_nothing(tmp_path, accord, maintenant,
                                               motif):
    _accord(tmp_path, **accord)
    lire = lambda: [c.read_bytes() for c in _chemins(tmp_path) if c.exists()]
    avant, signataire = lire(), StrictSigner()
    with pytest.raises(ExecutionRefusal, match=motif):
        _envoyer(tmp_path, signataire, now=lambda: maintenant)
    assert lire() == avant
    assert signataire.appels == []


def test_a_wrong_boundary_or_intention_changes_nothing(tmp_path):
    _accord(tmp_path)
    runner = _runner(tmp_path)
    try:
        for ident, frontiere, motif in (
                (ID, FRONTIERE + 1, "ne redonnent pas"),
                (ID, True, "ne redonnent pas"),
                ("canary-2", FRONTIERE, "jamais proposée")):
            with pytest.raises(ExecutionRefusal, match=motif):
                runner.envoyer(ident, boundary=frontiere)
    finally:
        runner.close()
    assert _lignes(_chemins(tmp_path)[0], "consommée") == []


def test_no_signer_refuses_before_consuming(tmp_path, monkeypatch):
    monkeypatch.delenv(KEY_ENV, raising=False)
    _accord(tmp_path)
    sans = _SignedTransport(RESEAU, account_address=COMPTE)
    with pytest.raises(TransportUnavailable):
        _envoyer(tmp_path, None, transport_=sans)
    assert _lignes(_chemins(tmp_path)[0], "consommée") == []


def test_a_window_closed_at_the_last_check_is_proven_not_sent(tmp_path):
    _accord(tmp_path)
    instants = iter((QUAND, QUAND, APRES))
    signataire = StrictSigner()
    issue = _envoyer(tmp_path, signataire, now=lambda: next(instants))
    assert (issue["nature"], issue["issue"], issue["raison"]) == (
        "locale", "non_envoyée", "fenêtre close")
    assert signataire.appels == []
    assert not any(l.get("event") == "target" for l in _l1(tmp_path))


def test_an_executor_refusal_before_target_is_proven_not_sent(tmp_path):
    _accord(tmp_path, l1=({"event": "block", "why": "test"},))
    signataire = StrictSigner()
    issue = _envoyer(tmp_path, signataire)
    assert (issue["nature"], issue["issue"]) == ("locale", "non_envoyée")
    assert "coupe-circuit" in issue["raison"]
    assert signataire.appels == []


@pytest.mark.parametrize("signataire,attendu", [
    (StrictSigner(reponse=rejete()), "closed rejected"),
    (StrictSigner(leve=RuntimeError("coupure")), "undetermined"),
])
def test_a_port_refusal_or_failure_is_recopied_from_l1(tmp_path, signataire,
                                                       attendu):
    _accord(tmp_path)
    issue = _envoyer(tmp_path, signataire)
    assert (issue["nature"], issue["issue"]) == ("exchange", attendu)
    ligne = _l1(tmp_path)[issue["ligne_l1"] - 1]
    assert ligne["cloid"] == CLOID
    assert ligne["event"] == attendu.split(" ")[0]
    assert len(signataire.appels) == 1 and signataire.expires_after is None


def test_an_agreement_never_prepares_a_second_order(tmp_path):
    _accord(tmp_path)
    signataire = StrictSigner()
    runner = _runner(tmp_path, signataire)
    try:
        runner.envoyer(ID, boundary=FRONTIERE)
        with pytest.raises(ExecutionRefusal, match="déjà terminale"):
            runner.envoyer(ID, boundary=FRONTIERE)
    finally:
        runner.close()
    second = StrictSigner()
    with pytest.raises(ExecutionRefusal, match="déjà terminale"):
        _envoyer(tmp_path, second)
    assert len(signataire.appels) == 1 and second.appels == []


class _SignataireQuiDisparait:
    def __init__(self, reel):
        self._reel, self._appels, self.network = reel, 0, reel.network
        self.account_address = reel.account_address

    def _signing(self):
        self._appels += 1
        if self._appels > 1:
            raise TransportUnavailable("clé retirée")
        return self._reel._signing()


def test_a_target_without_answer_stays_in_flight_then_resumes(tmp_path):
    _accord(tmp_path)
    runner = _runner(tmp_path, transport_=_SignataireQuiDisparait(
        transport(StrictSigner())))
    try:
        with pytest.raises(TransportUnavailable):
            runner.envoyer(ID, boundary=FRONTIERE)
        assert runner.reprendre(ID) is None
        ci = _chemins(tmp_path)[0]
        assert LC.fin_locale(R.read(ci), ID)["fin"] == LC.EN_VOL
        journal = execution.Journal(_chemins(tmp_path)[2])
        journal.append({"event": "closed", "cloid": CLOID, "coin": COIN,
                        "reason": "canceled", "candidate": STRATEGIE})
        assert runner.reprendre(ID) is None
        for ligne in ({"event": "ack", "oid": 9},
                      {"event": "undetermined", "why": "réconciliation"}):
            journal.append({**ligne, "cloid": CLOID, "coin": COIN,
                            "candidate": STRATEGIE})
        issue = runner.reprendre(ID)
    finally:
        runner.close()
    assert (issue["nature"], issue["issue"]) == ("exchange", "undetermined")
    assert LC.fin_locale(R.read(ci), ID)["fin"] == LC.TERMINEE


def test_a_resumed_consumption_without_target_is_not_sent(tmp_path):
    _accord(tmp_path)
    signataire = StrictSigner()
    runner = _runner(tmp_path, signataire)
    try:
        runner.consume(ID)
        issue = runner.reprendre(ID)
        with pytest.raises(ExecutionRefusal, match="seule une intention en vol"):
            runner.reprendre(ID)
    finally:
        runner.close()
    assert (issue["issue"], issue["raison"]) == ("non_envoyée",
                                                 "reprise après arrêt")
    assert signataire.appels == []


@pytest.mark.parametrize("par_envoi", [True, False])
def test_an_unreadable_journal_is_undetermined(tmp_path, par_envoi):
    _accord(tmp_path)
    cj, instants = _chemins(tmp_path)[2], iter((QUAND, QUAND))

    def dechirer():
        with cj.open("a", encoding="utf-8") as flux:
            flux.write('{"event": "tar')
        return QUAND

    signataire = StrictSigner()
    runner = _runner(tmp_path, signataire,
                     now=lambda: next(instants, 0) or dechirer())
    try:
        if par_envoi:
            issue = runner.envoyer(ID, boundary=FRONTIERE)
        else:
            runner.consume(ID)
            dechirer()
            issue = runner.reprendre(ID)
    finally:
        runner.close()
    assert (issue["nature"], issue["issue"], issue["condition"]) == (
        "locale", "indéterminée", "journal_lisible")
    assert signataire.appels == []


def test_a_failed_issue_write_breaks_the_runner(tmp_path):
    _accord(tmp_path)
    signataire = StrictSigner()
    runner = _runner(tmp_path, signataire)
    ecrire = runner._writer.append

    def append(ligne):
        if ligne.get("event") == "issue":
            raise OSError("disque plein")
        return ecrire(ligne)

    runner._writer.append = append
    with pytest.raises(OSError):
        runner.envoyer(ID, boundary=FRONTIERE)
    assert "issue" in runner.broken
    with pytest.raises(ExecutionRefusal, match="brisé"):
        runner.reprendre(ID)
    # Processus mort, verrou rendu : l'instance neuve ne renvoie rien.
    runner._writer.close()
    neuf = _runner(tmp_path, StrictSigner())
    try:
        with pytest.raises(ExecutionRefusal, match="déjà terminale"):
            neuf.envoyer(ID, boundary=FRONTIERE)
        second = neuf.reprendre(ID)
    finally:
        neuf.close()
    assert (second["nature"], second["issue"]) == ("exchange", "ack")
    assert len(signataire.appels) == 1


def test_a_return_without_readable_issue_fails(tmp_path, monkeypatch):
    _accord(tmp_path)
    monkeypatch.setattr(AO, "issue_d_echange", lambda *_a: (None, None))
    runner = _runner(tmp_path)
    try:
        with pytest.raises(ExecutionRefusal, match="target sans issue"):
            runner.envoyer(ID, boundary=FRONTIERE)
    finally:
        runner.close()
    assert LC.fin_locale(R.read(_chemins(tmp_path)[0]), ID)["fin"] == LC.EN_VOL


def test_two_real_runners_prepare_one_order(tmp_path):
    _accord(tmp_path)
    ci, cd, cj = _chemins(tmp_path)
    appels, signal = tmp_path / "appels.jsonl", tmp_path / "partez"
    args = [sys.executable, str(DOUBLE), str(ci), str(cd), str(cj), ID,
            str(FRONTIERE), QUAND, str(appels), str(signal)]
    lances = [subprocess.Popen(args, stderr=subprocess.PIPE, text=True)
              for _ in range(2)]
    signal.touch()
    codes = sorted(p.wait(timeout=60) for p in lances)
    assert codes[0] == 0 and codes[1] in (3, 5), codes
    envoyes = [json.loads(l) for l in appels.read_text().splitlines()]
    assert [(a["c"], a["px"], a["expires_after"]) for a in envoyes] == [
        (CLOID, PRIX, SIGNE_MS)]
    assert len(_lignes(ci, "consommée")) == 1


def test_no_thread_or_event_loop_in_the_l4_layer():
    """Contrôle d'architecture (§2quater.6), pas une preuve d'effet."""
    fichiers = sorted(Path(AO.__file__).resolve().parent.glob("*.py"))
    assert Path(AO.__file__).resolve() in fichiers
    interdits = [
        (f.name, nom) for f in fichiers
        for n in ast.walk(ast.parse(f.read_text(encoding="utf-8")))
        for nom in ([a.name for a in n.names] if isinstance(n, ast.Import)
                    else [n.module or ""] if isinstance(n, ast.ImportFrom)
                    else [])
        if nom.split(".")[0] in ("threading", "asyncio", "concurrent")]
    assert interdits == []


def test_readings_are_the_frozen_transport_ones():
    lues = []
    port = AO.ApprovedOrderPort(_SignedTransport(
        RESEAU, account_address=COMPTE, signer=StrictSigner(),
        http=lambda corps: lues.append(corps["type"]) or {"error": "non"}),
        _fiche_ordre())
    port.order_status(CLOID)
    assert port.snapshot()["outcome"] == "rejected"
    assert lues == ["orderStatus", "openOrders", "clearinghouseState",
                    "userFills"]



# -- an order within the fiche's caps (Momentum Breakout, Vincent 2026-10-04) --------------

@pytest.mark.parametrize("sens,achat,cote,prix", [("buy", True, 1, PRIX * 0.99),
                                                   ("sell", False, -1, PRIX * 1.01)])
def test_an_order_within_the_caps_is_sent_at_its_own_size_and_limit(tmp_path, sens, achat,
                                                                    cote, prix):
    """The size rule: the trader sends the order at the ask read when it
    leaves, sized there — within the price and the quantity the fiche seals."""
    _accord(tmp_path, side=sens)
    signataire = StrictSigner()
    issue = _envoyer(tmp_path, signataire, within={"qty": QUANTITE / 2, "limit_px": prix})
    [appel] = signataire.appels
    assert (appel["sz"], appel["px"], appel["achat"]) == (QUANTITE / 2, prix, achat)
    assert issue["nature"] == "exchange" and issue["issue"] == "ack"
    cibles = [l for l in _l1(tmp_path) if l.get("event") == "target"]
    assert [(c["side"], c["qty"]) for c in cibles] == [(cote, QUANTITE / 2)]


@pytest.mark.parametrize("sens,within,raison", [
    ("buy", {"qty": QUANTITE * 1.5, "limit_px": PRIX}, "plafond"),
    ("buy", {"qty": QUANTITE, "limit_px": PRIX * 1.01}, "limite"),
    ("sell", {"qty": QUANTITE, "limit_px": PRIX * 0.99}, "limite"),
    ("buy", {"qty": 0, "limit_px": PRIX}, "illisible"),
    ("buy", {"qty": QUANTITE, "limit_px": float("nan")}, "illisible"),
    ("buy", {"qty": QUANTITE, "limit_px": True}, "illisible"),
], ids=["qty-over", "buy-above", "sell-below", "qty-zero", "px-nan", "px-bool"])
def test_an_order_beyond_a_cap_is_refused_before_any_write(tmp_path, sens, within, raison):
    _accord(tmp_path, side=sens)
    signataire = StrictSigner()
    with pytest.raises(ExecutionRefusal, match=raison):
        _envoyer(tmp_path, signataire, within=within)
    assert signataire.appels == []
    assert [l["event"] for l in _lignes(_chemins(tmp_path)[0])] == ["proposée"]
    assert not [l for l in _l1(tmp_path) if l.get("event") == "target"]
