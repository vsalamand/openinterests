"""LES CONSTATS LUS DANS LE JOURNAL D'EXÉCUTION — `docs/history/tranches/2026-09-18-lire-les-constats-du-journal.md`.

Des lecteurs purs : un journal écrit à la main, et ce qu'il établit ou
contredit. Aucune scène n'ouvre de run, n'envoie d'ordre, ne publie ni ne
ferme quoi que ce soit.
"""
from __future__ import annotations

import json

import pytest

from openinterests.research.machine.execution import Journal
from openinterests.research.machine.l4 import canary_account as A
from openinterests.research.machine.l4 import canary_plan as CP
from openinterests.research.machine.l4 import canary_run as RUN
from openinterests.research.machine.l4 import registry as R
from openinterests.research.machine.wiring import _SignedTransport
from tests.test_l4_canary_exit import Comptes
from tests.test_l4_canary_fins import Horloge, _plan
from tests.test_l4_canary_run import COMPTE, LU, OPERATEUR, REFUS, qualifie  # noqa: F401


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


# --- les issues consommées et le décompte des intentions

def _registres(run, intentions=(), decisions=()):
    """Deux registres écrits à la main, par le vrai écrivain."""
    for chemin, lignes in ((RUN.INTENTIONS, intentions),
                           (RUN.DECISIONS, decisions)):
        ecrivain = R.Writer(run.repertoire / chemin)
        try:
            for ligne in lignes:
                ecrivain.append(ligne)
        finally:
            ecrivain.close()
    return run


COMPTES = {"fills": [{"oid": 5, "sz": 0.005}, {"oid": 5, "sz": 0.002},
                     {"oid": 9, "sz": 1.0}]}


def test_each_consumed_intention_keeps_its_own_issue_and_fills(tmp_path):
    """L'issue est CELLE de son intention, et les fills ceux de SON oid."""
    run = _registres(_journal(tmp_path, CIBLE, ACK, FIN), intentions=[
        {"event": "consommée", "intention_id": "canary-r1-1", "cloid": "0xa"},
        {"event": "issue", "intention_id": "canary-r1-1", "issue": "ack"},
        {"event": "consommée", "intention_id": "canary-r1-2", "cloid": "0xb"},
        {"event": "issue", "intention_id": "canary-r1-2",
         "issue": "closed rejected"}])
    assert A._issues(run, COMPTES) == [
        {"issue": "ack", "oid": 5, "fills": 0.007},
        {"issue": "closed rejected", "oid": None, "fills": 0}]


def test_unreadable_fills_are_unknown_not_zero(tmp_path):
    """`fills` absents : inconnu, JAMAIS zéro — zéro voudrait dire « aucune
    exécution », ce que personne n'a lu."""
    run = _registres(_journal(tmp_path, CIBLE, ACK, FIN), intentions=[
        {"event": "consommée", "intention_id": "canary-r1-1", "cloid": "0xa"},
        {"event": "issue", "intention_id": "canary-r1-1", "issue": "ack"}])
    assert A._issues(run, {"fills": None}) == [
        {"issue": "ack", "oid": 5, "fills": None}]


def test_the_intentions_are_counted_by_kind(tmp_path):
    run = _registres(_journal(tmp_path, FIN), intentions=[
        {"event": "proposée", "intention_id": "canary-r1-1"},
        {"event": "proposée", "intention_id": "canary-r1-2"},
        {"event": "consommée", "intention_id": "canary-r1-1", "cloid": "0xa"},
        {"event": "issue", "intention_id": "canary-r1-1",
         "issue": "closed rejected"},
        {"event": "issue", "intention_id": "canary-r1-2",
         "issue": "non_envoyée"}], decisions=[
        {"event": "approuvée", "intention_id": "canary-r1-1"},
        {"event": "refusée", "intention_id": "canary-r1-2"},
        {"event": "publiée", "intention_id": "canary-r1-1"}])
    assert A._compter(run) == {"proposees": 2, "decidees": 2, "consommees": 1,
                               "non_envoyees_prouvees": 1, "rejetees": 1}
