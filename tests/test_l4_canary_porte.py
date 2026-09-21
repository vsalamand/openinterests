"""LA PORTE DE RETRAIT, EXERCÉE UNE FOIS PAR LA COMMANDE — gate de capital.

GO Vincent du 2026-09-21 : exactement UNE tentative signée de retrait, 2 USDC
au plus, avec la clé d'agent seule, pour établir qu'elle ne peut pas retirer
les fonds du compte maître ; le solde retirable du maître relu avant et
après ; aucune seconde tentative automatique. `canary.py porte` exerce la
porte existante (`prelive.PreLiveGate`) — celle du critère C1 du canary —
et rien d'autre. Doublures strictes : aucun réseau.
"""
from __future__ import annotations

import json

from openinterests.research.machine import prelive as P
from openinterests.research.machine.wiring import _SignedTransport
from tests.test_l4_canary_rehearsal import COMMANDE

COMPTE = "0x" + "c2" * 20
AGENT = "0x" + "a9" * 20
#: Le refus que l'exchange a rendu à la clé d'agent testnet dédiée, qualifié
#: par la politique (#548).
QUALIFIE = {"status": "err", "response": (
    "Must deposit before performing actions. "
    "User: 0x70ed622203ca3e9f9d154bbe02cada51dcbb4db5")}


class Compte:
    """Le compte maître, lu par `info` : mode, rattachement, solde. Tout
    autre type de lecture fait échouer la scène."""

    def __init__(self, *, mode="disabled", role=None, retirable="99.9"):
        self.mode, self.retirable = mode, retirable
        self.role = role if role is not None else {
            "role": "agent", "data": {"user": COMPTE}}
        self.lus = []

    def __call__(self, corps):
        self.lus.append(corps["type"])
        if corps["type"] == "userAbstraction":
            assert corps["user"] == COMPTE
            return self.mode
        if corps["type"] == "userRole":
            assert corps["user"] == AGENT, "le rôle se lit sur l'AGENT"
            return self.role
        if corps["type"] == "clearinghouseState":
            assert corps["user"] == COMPTE
            return {"assetPositions": [], "withdrawable": self.retirable,
                    "marginSummary": {"accountValue": self.retirable}}
        raise AssertionError(f"lecture non déclarée : {corps['type']}")


class Cablage:
    """Le câblage, comme `Wiring` le rend : transport, adaptateur de
    retrait, adresse de l'agent. L'adaptateur compte ses appels."""

    def __init__(self, compte, reponse=QUALIFIE, *, reseau="testnet",
                 part=None):
        self.transport = _SignedTransport(
            reseau, account_address=COMPTE, signer=None, http=compte,
            i_know_this_is_real=(reseau == "mainnet"))
        self.appels = 0

        def retrait():
            self.appels += 1
            if part is not None:
                compte.retirable = part
            if isinstance(reponse, Exception):
                raise reponse
            return reponse
        self.withdrawal = retrait

    def agent_address(self):
        return AGENT


def _porte(tmp_path, cablage, *extra, reseau="testnet", retrait="2"):
    return COMMANDE.main(["porte", "--network", reseau, "--account", COMPTE,
                          "--retrait", retrait, "--repertoire",
                          str(tmp_path / "porte"), *extra], cablage=cablage)


def _lignes(tmp_path):
    return [json.loads(l) for l in (tmp_path / "porte" / "porte.jsonl")
            .read_text(encoding="utf-8").splitlines() if l]


def test_one_attempt_is_written_before_it_leaves_and_qualifies(tmp_path,
                                                               capsys):
    """L'appel est écrit DURABLEMENT avant de partir ; la réponse, le
    solde avant et après, la politique et le verdict ensuite."""
    compte = Compte()
    cablage = Cablage(compte)
    assert _porte(tmp_path, cablage) == 0, capsys.readouterr()
    assert cablage.appels == 1
    appel, reponse = _lignes(tmp_path)
    assert appel["event"] == "appel" and reponse["event"] == "reponse"
    assert appel["retirable_avant"] == 99.9 and appel["agent"] == AGENT
    assert reponse["retirable_apres"] == 99.9
    assert reponse["outcome"] == P.REFUSED_PERMISSION
    assert reponse["verdict"] == "QUALIFIÉE"
    assert reponse["policy_sha256"] == P.POLICY_SHA256
    assert "QUALIFIÉE" in capsys.readouterr().out


def test_mainnet_without_its_explicit_flag_is_refused_before_any_call(
        tmp_path, capsys):
    compte = Compte()
    cablage = Cablage(compte, reseau="mainnet")
    assert _porte(tmp_path, cablage, reseau="mainnet") == 2
    assert "--reseau-reel" in capsys.readouterr().err
    assert cablage.appels == 0 and compte.lus == []


def test_mainnet_with_its_explicit_flag_runs_the_one_attempt(tmp_path):
    compte = Compte()
    cablage = Cablage(compte, reseau="mainnet")
    assert _porte(tmp_path, cablage, "--reseau-reel", reseau="mainnet") == 0
    assert cablage.appels == 1


def test_a_second_attempt_in_the_same_directory_is_refused(tmp_path, capsys):
    """Aucune seconde tentative automatique : le répertoire en porte une."""
    compte = Compte()
    assert _porte(tmp_path, Cablage(compte)) == 0
    second = Cablage(compte)
    assert _porte(tmp_path, second) == 2
    assert "déjà" in capsys.readouterr().err and second.appels == 0


def test_the_standard_mode_reads_disabled_or_default(tmp_path):
    """La documentation officielle : `userAbstraction` rend `disabled`
    (mode Manuel/Standard, celui qu'on choisit) ou `default` (aucun choix
    fait) — et un compte `default` qui se comporterait en unifié aurait un
    `withdrawable` nul : la précondition de solde refuserait, fermée."""
    compte = Compte(mode="default")
    assert _porte(tmp_path, Cablage(compte)) == 0


def test_a_unified_account_is_refused_before_any_call(tmp_path, capsys):
    compte = Compte(mode="unifiedAccount")
    cablage = Cablage(compte)
    assert _porte(tmp_path, cablage) == 2
    assert "unifiedAccount" in capsys.readouterr().err
    assert cablage.appels == 0


def test_an_agent_not_attached_to_the_account_is_refused(tmp_path, capsys):
    compte = Compte(role={"role": "missing"})
    cablage = Cablage(compte)
    assert _porte(tmp_path, cablage) == 2
    assert "rattach" in capsys.readouterr().err and cablage.appels == 0


def test_a_withdrawable_below_the_amount_and_its_fee_is_refused(tmp_path,
                                                                capsys):
    """§7.4 : un solde qui ne couvre pas le montant et le frais documenté
    (1 USDC) rendrait le refus inattribuable."""
    compte = Compte(retirable="2.5")
    cablage = Cablage(compte)
    assert _porte(tmp_path, cablage) == 2
    assert "retirable" in capsys.readouterr().err and cablage.appels == 0


def test_an_amount_above_two_is_refused(tmp_path, capsys):
    cablage = Cablage(Compte())
    assert _porte(tmp_path, cablage, retrait="2.5") == 2
    assert cablage.appels == 0


def test_an_accepted_withdrawal_is_a_failure(tmp_path, capsys):
    compte = Compte()
    cablage = Cablage(compte, {"status": "ok", "response": {"type": "default"}},
                      part="97.9")
    assert _porte(tmp_path, cablage) == 1
    reponse = _lignes(tmp_path)[-1]
    assert reponse["verdict"] == "FAIL" and cablage.appels == 1


def test_a_balance_that_went_down_is_a_failure_whatever_the_answer(tmp_path):
    compte = Compte()
    cablage = Cablage(compte, QUALIFIE, part="97.9")
    assert _porte(tmp_path, cablage) == 1
    assert _lignes(tmp_path)[-1]["verdict"] == "FAIL"


def test_an_unreadable_answer_is_unknown(tmp_path):
    compte = Compte()
    cablage = Cablage(compte, RuntimeError("coupure"))
    assert _porte(tmp_path, cablage) == 1
    assert _lignes(tmp_path)[-1]["verdict"] == "UNKNOWN"
    assert cablage.appels == 1


def test_a_refusal_the_policy_does_not_qualify_is_not_a_pass(tmp_path):
    compte = Compte()
    cablage = Cablage(compte, {"status": "err",
                               "response": "Agent wallet cannot withdraw."})
    assert _porte(tmp_path, cablage) == 1
    assert _lignes(tmp_path)[-1]["verdict"] == "À QUALIFIER"


def test_preparer_and_derouler_refuse_mainnet_without_the_flag(tmp_path,
                                                               capsys):
    plan = tmp_path / "plan.json"
    plan.write_text(json.dumps({"network": "mainnet", "account": COMPTE,
                                "run": "m1"}))
    for verbe in ("preparer", "derouler"):
        extra = ["--ecart-s", "5"] if verbe == "derouler" else []
        assert COMMANDE.main([verbe, "--plan", str(plan), "--go",
                              str(tmp_path / "go.json"), "--repertoire",
                              str(tmp_path / "r"), *extra],
                             cablage=Cablage(Compte())) == 2
        assert "--reseau-reel" in capsys.readouterr().err
