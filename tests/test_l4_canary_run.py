"""PRÉPARER ET OUVRIR UN RUN — `docs/history/tranches/2026-09-17-preparer-et-ouvrir-un-run.md`.

Vrai journal, vrai registre d'acceptation, vraie porte de retrait, vrai
transport signé avec une lecture `http` déclarée ; le désarmement est
écrit par la VRAIE commande opérateur, chargée par son chemin.
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

from openinterests.research.machine import prelive
from openinterests.research.machine.execution import ExecutionRefusal, Journal
from openinterests.research.machine.l4 import canary_plan as CP
from openinterests.research.machine.l4 import canary_run as RUN
from openinterests.research.machine.l4 import registry as R
from openinterests.research.machine.wiring import _SignedTransport

_spec = importlib.util.spec_from_file_location(
    "probe_unblock_canary",
    Path(__file__).resolve().parents[1] / "scripts/machine/probe_unblock.py")
OPERATEUR = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(OPERATEUR)

COMPTE = "0x" + "c2" * 20
LU = "2026-09-17T10:00:00Z"
PENDANT = 1789639200.0 + 60
REFUS = {"status": "err", "response": "Agent wallet cannot withdraw."}


def _plan():
    lecture = {"value": 117000.0, "read_at": LU, "source": "metaAndAssetCtxs"}
    return CP.construire(
        run="r1", network="testnet", account=COMPTE, instrument="BTC",
        sz_decimals=5, mark=lecture,
        taker_fee={"value": 0.00045, "read_at": LU, "source": "barème"},
        approver="policy:" + "a" * 64)


class _Compte:
    """La lecture `clearinghouseState`, déclarée ; tout autre corps lève."""

    def __init__(self, valeur="25.0"):
        self.valeur, self.corps = valeur, []

    def __call__(self, corps):
        self.corps.append(corps)
        if corps != {"type": "clearinghouseState", "user": COMPTE}:
            raise AssertionError(f"lecture non déclarée : {corps!r}")
        if isinstance(self.valeur, Exception):
            raise self.valeur
        return {"assetPositions": [], "withdrawable": "25.0",
                "marginSummary": {"accountValue": self.valeur}}


def _run(tmp_path, *, valeur="25.0", retrait=None, go=None, plan=None):
    plan = plan or _plan()
    chemin_go = tmp_path / "GO.json"
    document = {"run": "r1", "plan_sha256": CP.empreinte(plan),
                "modules_sha256": CP.modules_digest(), "deposit_amount": 25,
                "not_before": LU, "not_after": "2026-09-17T11:00:00Z"}
    document.update(go or {})
    chemin_go.write_text(json.dumps(document), encoding="utf-8")
    compte = _Compte(valeur)
    appels = []

    def retirer():
        appels.append(True)
        if isinstance(retrait, Exception):
            raise retrait
        return REFUS if retrait is None else retrait

    transport = _SignedTransport("testnet", account_address=COMPTE,
                                 signer=object(), http=compte)
    run = RUN.CanaryRun(plan=plan, go_path=chemin_go,
                        repertoire=tmp_path / "run", transport=transport,
                        withdrawal=retirer, now=lambda: PENDANT)
    return run, appels


def _desarmer(le_run, **change):
    champs = dict(journal_path=le_run.journal_path,
                  candidate=le_run.plan["strategy_id"], run=le_run.plan["run"],
                  why="GO de Vincent")
    champs.update(change)
    OPERATEUR.unblock(**champs)


@pytest.fixture
def qualifie(monkeypatch):
    """La politique gelée est vide : le refus qualifié se pose ici."""
    monkeypatch.setattr(prelive, "qualify",
                        lambda status, reason, policy, code=None:
                        prelive.REFUSED_PERMISSION
                        if reason == REFUS["response"] else prelive.TO_QUALIFY)


def _acceptation(run):
    return [l["event"] for l in R.read(run.repertoire / RUN.ACCEPTATION)["lines"]]


def _evenements(run):
    return [l["event"] for l in Journal(run.journal_path).read()]


# --- préparer

def test_preparing_arms_first_and_publishes_the_plan(tmp_path):
    run, _ = _run(tmp_path)
    a_desarmer = run.preparer()
    run.fermer()
    assert a_desarmer == {"candidate": "canary-r1", "run": "r1"}
    assert _evenements(run) == ["block"]
    plan = R.read(run.repertoire / RUN.ACCEPTATION)["lines"][0]
    assert plan["event"] == "plan" and plan["plan"] == run.plan
    assert plan["plan_sha256"] == CP.empreinte(run.plan)
    with pytest.raises(ExecutionRefusal, match="un journal par run"):
        run.preparer()


def test_a_run_directory_inside_git_is_refused():
    ici = Path(__file__).resolve().parent / "run-canary"
    with pytest.raises(ExecutionRefusal, match="arbre git"):
        RUN.CanaryRun(plan=_plan(), go_path="GO.json", repertoire=ici,
                      transport=None, withdrawal=None)


# --- ouvrir

def test_a_disarmed_run_with_its_four_proofs_opens(tmp_path, qualifie):
    run, appels = _run(tmp_path)
    run.preparer()
    _desarmer(run)
    try:
        assert run.ouvrir() == {"ouvert": True}
    finally:
        run.fermer()
    assert appels == [True]
    assert {c: k["classe"] for c, k in run.constats.items()} == {
        "C1": "établi", "C2": "établi", "C3": "établi"}
    assert _acceptation(run) == ["plan", "go", "porte", "depot",
                                 "declaration"]
    declaration = R.read(run.repertoire / RUN.ACCEPTATION)["lines"][-1]
    assert declaration["b_canary"] == 25 and declaration["mark"]["read_at"] == LU
    assert _evenements(run) == ["block", "unblock"]


@pytest.mark.parametrize("desarmement,motif", [
    (None, "aucun désarmement"),
    ({"candidate": "canary-r2"}, "aucun désarmement"),
    ({"run": "r2"}, "aucun désarmement"),
])
def test_without_the_operator_disarm_nothing_opens(tmp_path, qualifie,
                                                    desarmement, motif):
    run, appels = _run(tmp_path)
    run.preparer()
    if desarmement is not None:
        _desarmer(run, **desarmement)
    with pytest.raises(ExecutionRefusal, match=motif):
        run.ouvrir()
    run.fermer()
    assert appels == [] and run.constats == {}


def test_an_unprepared_run_does_not_open(tmp_path):
    run, _ = _run(tmp_path)
    Journal(run.journal_path).append({"event": "unblock",
                                      "candidate": "canary-r1", "run": "r1"})
    with pytest.raises(ExecutionRefusal, match="n'a pas été préparé"):
        run.ouvrir()


def test_a_divergent_go_rearms_and_refuses(tmp_path, qualifie):
    run, appels = _run(tmp_path, go={"plan_sha256": "0" * 64})
    run.preparer()
    _desarmer(run)
    with pytest.raises(ExecutionRefusal, match="empreinte du GO"):
        run.ouvrir()
    run.fermer()
    assert appels == [] and _evenements(run)[-1] == "block"
    assert _acceptation(run) == ["plan", "go_refuse"]


@pytest.mark.parametrize("retrait,classe", [
    ({"status": "err", "response": "Insufficient balance."}, "non établi"),
    ({"status": "ok", "response": {"type": "default"}}, "contredit"),
    ({"status": "weird"}, "inconnu"),
    (RuntimeError("coupure"), "inconnu"),
])
def test_a_gate_that_is_not_a_qualified_refusal_stops_before_any_order(
        tmp_path, qualifie, retrait, classe):
    run, appels = _run(tmp_path, retrait=retrait)
    run.preparer()
    _desarmer(run)
    try:
        issue = run.ouvrir()
    finally:
        run.fermer()
    assert (issue["ouvert"], issue["critere"], issue["classe"]) == (
        False, "C1", classe)
    assert run.constats["C1"]["classe"] == classe and "C3" not in run.constats
    assert _evenements(run)[-1] == "block"
    assert _acceptation(run) == ["plan", "go", "porte", "arret"]


def test_the_empty_frozen_policy_never_opens_a_run(tmp_path):
    """Sans refus qualifié, la porte n'est pas verte : aucun ordre."""
    run, _ = _run(tmp_path)
    run.preparer()
    _desarmer(run)
    issue = run.ouvrir()
    run.fermer()
    assert (issue["critere"], issue["classe"]) == ("C1", "non établi")


@pytest.mark.parametrize("valeur,classe", [
    ("25.02", "contredit"), ("24.98", "contredit"), (None, "inconnu"),
    ("vingt", "inconnu"), ("-1", "inconnu"), ("nan", "inconnu"),
    (25.0, "inconnu"),
    (RuntimeError("coupure"), "inconnu"),
])
def test_a_deposit_that_is_not_the_expected_balance_stops(
        tmp_path, qualifie, valeur, classe):
    run, _ = _run(tmp_path, valeur=valeur)
    run.preparer()
    _desarmer(run)
    try:
        issue = run.ouvrir()
    finally:
        run.fermer()
    assert (issue["critere"], issue["classe"]) == ("C3", classe)
    assert run.constats["C1"]["classe"] == "établi"
    assert _evenements(run)[-1] == "block"


@pytest.mark.parametrize("valeur", ["25.01", "24.99", "25"])
def test_a_rounding_cent_is_an_explained_gap(tmp_path, qualifie, valeur):
    run, _ = _run(tmp_path, valeur=valeur)
    run.preparer()
    _desarmer(run)
    try:
        assert run.ouvrir() == {"ouvert": True}
    finally:
        run.fermer()


def test_a_follow_up_run_compares_to_its_declared_balance(tmp_path, qualifie):
    run, _ = _run(tmp_path, valeur="24.87",
                  go={"deposit_amount": 0, "previous_run": "r0",
                      "expected_balance": 24.87})
    run.preparer()
    _desarmer(run)
    try:
        assert run.ouvrir() == {"ouvert": True}
    finally:
        run.fermer()
