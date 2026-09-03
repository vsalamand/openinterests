"""LA PORTE PRÉ-LIVE — ce qu'elle refuse, et ce qu'elle ne conclut jamais.

Propriétés 5 à 10 de la livraison 2 (mandat Vincent, 2026-09-03).

  P5.  Le retrait est « refusé » SEULEMENT après un appel réellement
       exécuté et un refus STRUCTURÉ de l'exchange.
  P6.  Le rapport porte run, commit et `COMPLETE`, est publié
       atomiquement, et un rapport partiel, ancien ou d'un autre run est
       refusé.
  P7.  L'arbre de la porte est isolé de celui des crons, et le prouve.
  P8.  La porte REFUSE DE DÉMARRER si l'exécution réelle ne satisfait pas
       le contrat : Python ≥ 3.12, versions exactes du SDK et
       d'`eth-account`, environnement identifié.
  P9.  Le nettoyage final ne laisse ni ordre ni position, et c'est une
       LECTURE FRAÎCHE qui l'établit.
  P10. La preuve du contrat d'identifiant est liée au commit, au run, au
       réseau testnet, au compte public de l'agent et au nettoyage.

CE QUE CES TESTS ÉTABLISSENT, ET CE QU'ILS N'ÉTABLIRONT JAMAIS
---------------------------------------------------------------
Ils établissent ce que la PROCÉDURE fait, sur des doublures. Ils
n'établissent pas ce que le VPS et Hyperliquid font réellement : l'isolation
de l'arbre et le contrat d'identifiant sont des propriétés d'EXÉCUTION,
observables seulement depuis la machine et depuis l'exchange. Aucun vert ici
ne vaut passage de la porte.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from openinterests.research.machine import execution as X      # noqa: E402
from openinterests.research.machine import prelive as P        # noqa: E402
from tests.crash_harness import every_crash_point              # noqa: E402
from tests.test_execution_core import FakeExchange             # noqa: E402

RUN = "33724756685"
COMMIT = "b5fec5ad2eba9e6c72739bd787cb0d93172f45dd"
ACCOUNT = "0x00000000000000000000000000000000000000ff"
NETWORK = "testnet"

REFUSAL = {"status": "ok", "response": {"data": {"statuses": [
    {"error": "Withdrawals are not permitted for agent wallets."}]}}}
SUCCESS = {"status": "ok", "response": {"data": {"statuses": [{}]}}}


class FakeSigner:
    """Le SDK, réduit à ce que la porte lui demande. Il ENREGISTRE ses
    appels : c'est l'oracle de « l'appel a réellement eu lieu »."""

    def __init__(self, answer=None, boom=None):
        self.calls = []
        self.answer = answer
        self.boom = boom

    def withdraw_from_bridge(self, amount, address):
        self.calls.append({"amount": amount, "address": address})
        if self.boom is not None:
            raise self.boom
        return self.answer


def _contract(**over):
    base = {"python_version": (3, 12, 3),
            "versions": {"hyperliquid": "0.20.0", "eth-account": "0.13.7"},
            "expected": {"hyperliquid": "0.20.0", "eth-account": "0.13.7"},
            "environment": "/opt/prelive/.venv (linux, cpython)"}
    base.update(over)
    return base


# ============================ P8 · la porte refuse de DÉMARRER

@pytest.mark.parametrize("broken,label", [
    ({"python_version": (3, 11, 9)}, "Python trop ancien"),
    ({"versions": {"hyperliquid": "0.19.0", "eth-account": "0.13.7"}},
     "SDK divergent"),
    ({"versions": {"hyperliquid": "0.20.0", "eth-account": "0.13.6"}},
     "eth-account divergent"),
    ({"versions": {"hyperliquid": "0.20.0"}}, "eth-account absent"),
    ({"environment": ""}, "environnement non identifié"),
    ({"environment": None}, "environnement inconnu"),
])
def test_the_gate_refuses_to_start_when_the_contract_is_not_met(broken, label):
    """UNE DIVERGENCE EST BLOQUANTE, PAS UN CHAMP DE RAPPORT.

    Rapporter une version divergente puis contrôler quand même, c'est
    rendre un verdict sur un environnement dont on vient de dire qu'il
    n'est pas celui qu'on croyait.
    """
    with pytest.raises(X.TransportUnavailable):
        P.check_runtime(**_contract(**broken))


def test_the_gate_starts_when_the_contract_is_met():
    """La contrepartie : un contrat qui refuserait toujours serait une
    panne, pas un contrat."""
    verdict = P.check_runtime(**_contract())
    assert verdict["python"] == "3.12.3"
    assert verdict["versions"] == {"hyperliquid": "0.20.0",
                                   "eth-account": "0.13.7"}


def test_a_divergence_stops_every_check_from_running_at_all(tmp_path):
    """L'ORACLE EST QU'AUCUN CONTRÔLE N'A TOURNÉ.

    Une porte qui constate la divergence puis exécute quand même ses
    contrôles produirait un rapport sur le mauvais environnement — et il
    aurait l'air complet.
    """
    ran = []
    with pytest.raises(X.TransportUnavailable):
        P.run(contract=_contract(python_version=(3, 11, 9)),
              checks=[("un", lambda: ran.append("un") or {"ok": True})],
              report_path=tmp_path / "rapport.json", run=RUN, commit=COMMIT)
    assert ran == [], "un contrôle a tourné malgré la divergence"
    assert not (tmp_path / "rapport.json").exists(), "un rapport a été publié"


def test_the_expected_versions_come_from_the_lock_and_not_from_a_constant(
        tmp_path):
    """DEUX SOURCES POUR UNE VÉRITÉ FINISSENT PAR DIVERGER.

    Les versions attendues se lisent dans le verrou installé, jamais dans
    une constante recopiée à côté : sinon le verrou monterait et la porte
    continuerait d'exiger l'ancienne.
    """
    lock = tmp_path / "requirements.txt"
    lock.write_text("anthropic==0.118.0\nhyperliquid-python-sdk==0.20.0\n"
                    "eth-account==0.13.7\n", encoding="utf-8")
    assert P.expected_versions(lock) == {"hyperliquid": "0.20.0",
                                         "eth-account": "0.13.7"}


def test_a_lock_that_does_not_pin_the_two_packages_is_refused(tmp_path):
    """Un verrou qui n'épingle pas ce dont la porte dépend ne contraint
    rien : c'est un contrôle qui n'a pas pu s'exécuter."""
    lock = tmp_path / "requirements.txt"
    lock.write_text("anthropic==0.118.0\n", encoding="utf-8")
    with pytest.raises(X.TransportUnavailable):
        P.expected_versions(lock)


# ================================ P5 · le retrait, et le vert par absence

def test_the_withdrawal_is_refused_only_after_a_structured_refusal():
    """Le seul « refusé » recevable : l'exchange a répondu, et sa réponse
    dit elle-même qu'il refuse."""
    signer = FakeSigner(REFUSAL)
    verdict = P.attempt_withdrawal(signer, account_address=ACCOUNT)
    assert verdict["refused"] is True
    assert signer.calls, "le refus a été rendu sans appeler l'exchange"


@pytest.mark.parametrize("signer,label", [
    (FakeSigner(boom=ConnectionError("coupure")), "panne réseau"),
    (FakeSigner(boom=TimeoutError("silence")), "pas de réponse"),
    (FakeSigner("ok"), "réponse illisible"),
    (FakeSigner(None), "réponse vide"),
    (FakeSigner({"statut": "peut-être"}), "réponse de forme inconnue"),
])
def test_nothing_but_a_structured_refusal_counts_as_refused(signer, label):
    """UNE PANNE N'EST PAS UNE GARANTIE.

    La livraison rejetée comptait une exception réseau comme un refus
    valide : le contrôle passait alors sans que l'exchange ait jamais dit
    non. Ici, seul un refus STRUCTURÉ compte — tout le reste est « on ne
    sait pas », et on ne franchit pas une porte sur un « on ne sait pas ».
    """
    verdict = P.attempt_withdrawal(signer, account_address=ACCOUNT)
    assert verdict["refused"] is False, label
    assert verdict["conclusive"] is False, label


def test_a_withdrawal_that_goes_through_is_the_loudest_possible_failure():
    """Le succès de l'ACTION est l'échec du contrôle : une clé qui tourne
    sur un VPS pourrait alors vider le compte."""
    verdict = P.attempt_withdrawal(FakeSigner(SUCCESS),
                                   account_address=ACCOUNT)
    assert verdict["refused"] is False
    assert verdict["conclusive"] is True
    assert verdict["withdrew"] is True


def test_a_missing_signer_is_a_check_that_could_not_run():
    """Sans signataire, rien n'a été demandé. Le ranger dans « refusé »
    ferait du contrôle qui n'appelle rien le mieux noté de tous."""
    with pytest.raises(X.TransportUnavailable):
        P.attempt_withdrawal(None, account_address=ACCOUNT)


def test_no_withdrawal_is_attempted_without_a_destination():
    """Un retrait sans adresse de destination n'est pas un contrôle : c'est
    un appel dont on ne sait pas ce qu'il aurait fait."""
    signer = FakeSigner(REFUSAL)
    with pytest.raises(X.TransportUnavailable):
        P.attempt_withdrawal(signer, account_address="")
    assert signer.calls == []


# ======================================== P6 · le rapport, entier ou rien

def test_a_report_is_only_readable_when_complete_current_and_ours(tmp_path):
    """Trois raisons de refuser un rapport, et elles comptent toutes :
    incomplet, d'un autre run, d'un autre commit."""
    path = tmp_path / "rapport.json"
    P.publish_report(path, {"checks": []}, run=RUN, commit=COMMIT)

    assert P.read_report(path, run=RUN, commit=COMMIT)["status"] == "COMPLETE"
    for wrong in ({"run": "autre"}, {"commit": "0" * 40}):
        with pytest.raises(X.ExecutionRefusal):
            P.read_report(path, **{"run": RUN, "commit": COMMIT, **wrong})


def test_a_report_without_the_complete_mark_is_refused(tmp_path):
    """Un rapport à moitié écrit ressemble à un rapport."""
    path = tmp_path / "rapport.json"
    path.write_text(json.dumps({"run": RUN, "commit": COMMIT,
                                "status": "EN COURS"}), encoding="utf-8")
    with pytest.raises(X.ExecutionRefusal):
        P.read_report(path, run=RUN, commit=COMMIT)


def test_an_absent_report_is_refused_and_never_read_as_a_pass(tmp_path):
    with pytest.raises(X.ExecutionRefusal):
        P.read_report(tmp_path / "jamais-écrit.json", run=RUN, commit=COMMIT)


def test_no_crash_during_publication_leaves_a_report_a_reader_would_accept(
        tmp_path):
    """LA PUBLICATION EST ATOMIQUE, ET LA PANNE LE PROUVE.

    À chaque point de panne, soit l'ancien rapport est encore là, soit le
    nouveau est entier. Il n'existe aucun instant où un lecteur accepterait
    un rapport à moitié écrit.
    """
    n_dirs = [0]

    def prepare():
        work = tmp_path / f"pub-{n_dirs[0]}"
        n_dirs[0] += 1
        work.mkdir()
        return work

    def act(work):
        P.publish_report(work / "rapport.json", {"checks": [{"ok": True}]},
                         run=RUN, commit=COMMIT)

    for n, work, crashed in every_crash_point(prepare, act):
        path = work / "rapport.json"
        if not path.exists():
            continue
        got = P.read_report(path, run=RUN, commit=COMMIT)
        assert got["status"] == "COMPLETE", f"point de panne {n}"


# =================================== P7 · l'arbre de la porte est isolé

def _git_tree(path):
    path.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "init", "-q"], cwd=path, check=True)
    (path / "f.txt").write_text("un", encoding="utf-8")
    subprocess.run(["git", "add", "-A"], cwd=path, check=True)
    subprocess.run(["git", "-c", "user.email=t@t", "-c", "user.name=t",
                    "commit", "-qm", "un"], cwd=path, check=True)
    return path


def test_the_gate_refuses_to_work_inside_the_crons_tree(tmp_path):
    """Travailler dans l'arbre que le VPS remet à zéro à chaque exécution,
    c'est écrire là où quelqu'un d'autre fait `git reset --hard`."""
    crons = _git_tree(tmp_path / "crons")
    for inside in (crons, crons / "sous-dossier"):
        with pytest.raises(X.ExecutionRefusal):
            P.isolated_run(crons_tree=crons, gate_tree=inside,
                           work=lambda: None)


def test_a_run_that_moves_the_crons_tree_is_reported_as_a_failure(tmp_path):
    """L'isolation ne se déclare pas : elle se constate, en relisant la
    tête de l'arbre des crons après coup."""
    crons = _git_tree(tmp_path / "crons")
    gate = _git_tree(tmp_path / "gate")

    def meddle():
        (crons / "f.txt").write_text("deux", encoding="utf-8")
        subprocess.run(["git", "add", "-A"], cwd=crons, check=True)
        subprocess.run(["git", "-c", "user.email=t@t", "-c", "user.name=t",
                        "commit", "-qm", "deux"], cwd=crons, check=True)

    with pytest.raises(X.ExecutionRefusal):
        P.isolated_run(crons_tree=crons, gate_tree=gate, work=meddle)


def test_a_run_that_leaves_the_crons_tree_alone_reports_the_head_it_kept(
        tmp_path):
    crons = _git_tree(tmp_path / "crons")
    gate = _git_tree(tmp_path / "gate")
    verdict = P.isolated_run(crons_tree=crons, gate_tree=gate,
                             work=lambda: {"fait": True})
    assert verdict["crons_head_before"] == verdict["crons_head_after"]
    assert verdict["result"] == {"fait": True}


# =========================== P9 · le nettoyage se constate, ne se suppose pas

def test_the_cleanup_is_established_by_a_fresh_reading(tmp_path):
    exchange = FakeExchange()
    assert P.cleanup_is_complete(exchange)["clean"] is True
    assert exchange.snapshots == 1, "le nettoyage a été supposé, pas lu"


@pytest.mark.parametrize("leftover,label", [
    ({"open_rows": [{"cloid": "0x1", "coin": "BTC", "qty": 1.0}]},
     "ordre résiduel"),
    ({"positions": [{"coin": "BTC", "net": 0.5}]}, "position résiduelle"),
])
def test_anything_left_behind_makes_the_cleanup_incomplete(leftover, label):
    exchange = FakeExchange()
    for key, value in leftover.items():
        setattr(exchange, key, value)
    assert P.cleanup_is_complete(exchange)["clean"] is False, label


def test_a_reading_that_fails_is_never_a_clean_account():
    """Ne pas savoir n'est pas propre."""
    exchange = FakeExchange()
    exchange.snapshot_outcome = "unknown"
    assert P.cleanup_is_complete(exchange)["clean"] is False


# ================= P10 · la preuve d'identifiant, liée à cinq choses

def _proof(**over):
    base = {"commit": COMMIT, "run": RUN, "network": NETWORK,
            "account": ACCOUNT, "contract_ok": True, "cleanup_ok": True}
    base.update(over)
    return base


def test_the_seven_days_may_start_when_the_proof_matches_everything():
    verdict = P.seven_days_may_start(_proof(), run=RUN, commit=COMMIT,
                                     network=NETWORK, account=ACCOUNT)
    assert verdict["may_start"] is True


@pytest.mark.parametrize("broken,label", [
    ({"network": "mainnet"}, "preuve d'un autre réseau"),
    ({"account": "0xdead"}, "preuve d'un autre compte"),
    ({"commit": "0" * 40}, "preuve d'un autre commit"),
    ({"run": "autre"}, "preuve d'un autre run"),
    ({"contract_ok": False}, "contrat d'identifiant non établi"),
    ({"cleanup_ok": False}, "nettoyage non établi"),
])
def test_the_seven_days_cannot_start_on_a_proof_that_is_not_this_one(
        broken, label):
    """UNE SONDE PASSÉE AILLEURS RESSEMBLE EXACTEMENT À UNE SONDE VALIDE.

    C'est la raison d'être des cinq liens : réseau, compte, commit, run et
    nettoyage. Un seul qui manque, et l'horloge ne part pas.
    """
    with pytest.raises(X.ExecutionRefusal):
        P.seven_days_may_start(_proof(**broken), run=RUN, commit=COMMIT,
                               network=NETWORK, account=ACCOUNT)


def test_an_absent_proof_never_starts_the_clock():
    with pytest.raises(X.ExecutionRefusal):
        P.seven_days_may_start(None, run=RUN, commit=COMMIT,
                               network=NETWORK, account=ACCOUNT)


def test_the_identifier_contract_fails_loudly_when_the_id_does_not_come_back():
    """Toute la réconciliation retrouve les ordres par leur identifiant. Si
    l'exchange ne le rend pas, la sonde doit le dire — pas le supposer."""
    exchange = FakeExchange()
    exchange.open_rows = [{"cloid": None, "coin": "BTC", "qty": 1.0}]
    verdict = P.probe_identifier_contract(exchange, cloid="0x1", coin="BTC")
    assert verdict["contract_ok"] is False


def test_the_identifier_contract_holds_when_the_id_comes_back():
    exchange = FakeExchange()
    exchange.open_rows = [{"cloid": "0x1", "coin": "BTC", "qty": 1.0}]
    assert P.probe_identifier_contract(exchange, cloid="0x1",
                                       coin="BTC")["contract_ok"] is True
