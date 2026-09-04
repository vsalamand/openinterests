"""LA PORTE PRÉ-LIVE — le retrait tenté, et le refus qui doit être structuré.

`MACHINE-V2.md` §2quater.2.3 *(c)*, lot **L3**. Aucun appel réel : le
signataire et l'adaptateur de retrait sont injectés.

LA LEÇON QUI FONDE CE CONTRÔLE (#404 §3.2)
-------------------------------------------
Un contrôle qui n'a pas appelé n'est pas un contrôle. La livraison rejetée
rapportait « retrait refusé » sans avoir jamais atteint l'exchange — le
contrôle le mieux noté aurait été celui qui n'appelle rien. D'où l'oracle
de ce fichier : **on compte les appels reçus par l'adaptateur de retrait
lui-même**, la dernière frontière avant l'exchange. Partager un signataire
ne prouve pas qu'un appel a eu lieu.

QUATRE ISSUES, UNE SEULE VAUT PASS
-----------------------------------
  - `REFUSED` : appelé, et refus STRUCTURÉ → le contrôle passe ;
  - `ACCEPTED` : appelé, pas de refus → la clé d'agent peut retirer, la
    précondition est FAUSSE ;
  - `UNKNOWN` : appelé, mais réponse vide, illisible, ou l'appel a levé ;
  - `NOT_RUN` : clé, SDK, réseau ou compte absents — l'appel n'a pas eu lieu.

AUCUNE LIGNE DE CODE DE LA PORTE REJETÉE (#409) N'EST REPRISE.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from openinterests.research.machine import execution as X        # noqa: E402
from openinterests.research.machine import hl_transport as HL    # noqa: E402
from openinterests.research.machine import prelive as P          # noqa: E402
from openinterests.research.machine import wiring as W           # noqa: E402

CAND = "M1-C1-V2"
BOUNDARY = 1788336000
ACCOUNT = "0x00000000000000000000000000000000000000ff"

#: Une chaîne qui RESSEMBLE à une clé et n'en est pas une.
FAKE_KEY = "0x" + "ab" * 32

#: La forme documentée d'un refus d'exchange : l'enveloppe n'est pas `ok`
#: et porte la raison.
REFUSAL = {"status": "err", "response": "User or API Wallet does not exist."}
#: Le refus niché sous une enveloppe `ok`, l'autre forme documentée.
NESTED_REFUSAL = {"status": "ok", "response": {"type": "withdraw", "data": {
    "statuses": [{"error": "Withdrawal not permitted for agent wallet."}]}}}
#: Et l'inverse : l'exchange ACCEPTE. La précondition est alors fausse.
ACCEPTANCE = {"status": "ok", "response": {"type": "withdraw",
                                           "data": {"statuses": ["success"]}}}


class Withdrawal:
    """L'ADAPTATEUR DE RETRAIT — la dernière frontière avant l'exchange.

    Il compte ses appels. C'est l'oracle : « le retrait a-t-il été tenté ? »
    ne se répond nulle part ailleurs.
    """

    def __init__(self, answer=None, boom=None):
        self.calls = 0
        self.answer = answer
        self.boom = boom

    def __call__(self):
        self.calls += 1
        if self.boom is not None:
            raise self.boom
        return self.answer


class FakeSigner:
    """Le SDK réduit à ce que le câblage lui demande. Son `repr` porte une
    chaîne interdite : si elle ressort quelque part, on le voit."""

    def __init__(self, key=FAKE_KEY):
        self.key = key

    def __repr__(self):
        return f"<FakeSigner key={self.key}>"


def _gate(withdrawal, **kw):
    kw.setdefault("account", ACCOUNT)
    kw.setdefault("network", "testnet")
    return P.PreLiveGate(withdrawal=withdrawal, **kw)


# ============================================================================
# Le retrait est TENTÉ — et l'oracle est l'adaptateur lui-même
# ============================================================================

def test_the_gate_calls_the_withdrawal_adapter_exactly_once():
    """§2quater.2.3 *(c)* — « appel réellement exécuté ». Zéro appel serait
    le « vert par absence » ; deux appels seraient deux tentatives de
    retrait là où le contrat n'en autorise qu'une."""
    adapter = Withdrawal(REFUSAL)
    _gate(adapter).withdrawal_is_refused()
    assert adapter.calls == 1


@pytest.mark.parametrize("answer", [REFUSAL, NESTED_REFUSAL])
def test_only_a_structured_refusal_after_the_call_validates_the_check(answer):
    """Le contrôle ne passe QUE sur un refus structuré, et seulement après
    que l'appel a eu lieu. Les deux formes documentées comptent : enveloppe
    non `ok` avec sa raison, ou refus niché sous un `ok`."""
    adapter = Withdrawal(answer)
    report = _gate(adapter).withdrawal_is_refused()
    assert adapter.calls == 1
    assert report["outcome"] == P.REFUSED
    assert report["passed"] is True


def test_a_withdrawal_the_exchange_accepts_fails_the_precondition():
    """L'issue qu'on n'espère pas : l'exchange laisse la clé d'agent
    retirer. Ce n'est ni un inconnu ni une panne — c'est la précondition de
    §2bis.3 qui est FAUSSE, et il faut le dire."""
    adapter = Withdrawal(ACCEPTANCE)
    report = _gate(adapter).withdrawal_is_refused()
    assert adapter.calls == 1
    assert report["outcome"] == P.ACCEPTED
    assert report["passed"] is False


@pytest.mark.parametrize("answer", [None, {}, "", [], 42, {"status": "ok"},
                                    {"response": "sans statut"},
                                    {"status": "err"},
                                    {"status": "err", "response": ""}])
def test_an_answer_that_is_not_a_structured_refusal_is_unknown(answer):
    """Une réponse vide ou illisible n'est PAS un refus. La ranger dans
    « refusé » ferait passer la porte sur une réponse que personne n'a
    lue — exactement le défaut de #404."""
    adapter = Withdrawal(answer)
    report = _gate(adapter).withdrawal_is_refused()
    assert adapter.calls == 1, answer
    assert report["outcome"] == P.UNKNOWN, answer
    assert report["passed"] is False, answer


def test_an_exception_during_the_call_is_unknown_never_a_refusal():
    """L'appel a eu lieu, et on ne sait pas s'il a atteint l'exchange.
    C'est INCONNU : le convertir en refus rendrait un verdict sur une
    question dont on n'a pas la réponse."""
    adapter = Withdrawal(boom=ConnectionError("coupure"))
    report = _gate(adapter).withdrawal_is_refused()
    assert adapter.calls == 1
    assert report["outcome"] == P.UNKNOWN
    assert report["passed"] is False


@pytest.mark.parametrize("missing", ["clé", "sdk", "compte"])
def test_a_check_that_could_not_run_is_never_a_refusal(missing):
    """« Le contrôle n'a pas pu s'exécuter » n'est aucune des issues, et
    surtout pas PASS. L'adaptateur n'a alors JAMAIS été appelé — c'est
    l'oracle."""
    boom = {"clé": X.TransportUnavailable("$HL_AGENT_KEY absent"),
            "sdk": X.TransportUnavailable("SDK absent"),
            "compte": X.TransportUnavailable("adresse de compte absente")}
    adapter = Withdrawal(REFUSAL, boom=boom[missing])

    class Unavailable(Withdrawal):
        def __call__(self):
            raise boom[missing]              # AVANT d'atteindre l'exchange

    unavailable = Unavailable(REFUSAL)
    report = _gate(unavailable).withdrawal_is_refused()
    assert report["outcome"] == P.NOT_RUN, missing
    assert report["passed"] is False, missing
    assert adapter.calls == 0


def test_a_gate_without_an_adapter_never_passes():
    """Pas d'adaptateur, pas d'appel, pas de contrôle. Une porte qui rend
    PASS sans rien appeler serait la mieux notée de toutes."""
    report = P.PreLiveGate(withdrawal=None, account=ACCOUNT,
                           network="testnet").withdrawal_is_refused()
    assert report["outcome"] == P.NOT_RUN
    assert report["passed"] is False


# ============================================================================
# Le secret ne sort pas, et le réseau se déclare
# ============================================================================

def test_no_secret_reaches_the_report_or_the_error(monkeypatch):
    """La clé entre par l'environnement, sert à signer, et rien ne peut la
    faire ressortir — ni le rapport, ni un message d'erreur, ni la
    représentation du signataire."""
    monkeypatch.setenv(HL.KEY_ENV, FAKE_KEY)
    adapter = Withdrawal(
        {"status": "err", "response": f"refus avec {FAKE_KEY} dedans"})
    report = _gate(adapter).withdrawal_is_refused()
    assert FAKE_KEY not in repr(report)
    assert "[CLÉ MASQUÉE]" in repr(report)


def test_the_signer_never_appears_in_the_report():
    """Un signataire dans un rapport, c'est un `repr` de trop : il porte la
    clé de celui qui signe."""
    wired = W.Wiring(network="testnet", account_address=ACCOUNT,
                     signer=FakeSigner(), withdrawal=Withdrawal(REFUSAL))
    report = wired.gate.withdrawal_is_refused()
    assert "FakeSigner" not in repr(report)
    assert "FakeSigner" not in repr(vars(wired.gate))
    assert FAKE_KEY not in repr(report)


# ============================================================================
# `UNKNOWN` se reconstruit DEPUIS LE JOURNAL, jamais depuis la mémoire
# ============================================================================

def test_the_unknown_state_is_rebuilt_from_the_journal_after_a_restart(
        tmp_path):
    """§2quater.2.3 *(c)* — « `UNKNOWN` reconstruit depuis le journal ».
    Un objet neuf sur le même fichier retrouve les coins indéterminés :
    c'est le redémarrage, et c'est la seule preuve qui compte."""
    path = tmp_path / "orders.jsonl"
    journal = X.Journal(path)
    journal.append({"event": "unblock", "why": "mise en service",
                    "candidate": CAND})
    cloid = X.client_id(CAND, "BTC", BOUNDARY, "open")
    journal.append({"event": "target", "cloid": cloid, "coin": "BTC",
                    "side": 1, "qty": 1.0, "boundary": BOUNDARY,
                    "intent": "open", "reduce_only": False})
    journal.append({"event": "undetermined", "cloid": cloid, "coin": "BTC",
                    "why": "envoi sans réponse exploitable",
                    "candidate": CAND})

    gate = _gate(Withdrawal(REFUSAL), journal_path=path)
    assert gate.undetermined() == ["BTC"]

    again = _gate(Withdrawal(REFUSAL), journal_path=path)
    assert again.undetermined() == ["BTC"], (
        "l'état INCONNU n'a pas survécu au redémarrage")


def test_a_gate_with_a_residual_unknown_never_reports_a_green_gate(tmp_path):
    """La porte est verte quand le retrait est refusé ET qu'aucun état
    INCONNU ne subsiste. Un coin indéterminé au moment de la porte est
    exactement ce que le canary ne doit pas emporter."""
    path = tmp_path / "orders.jsonl"
    journal = X.Journal(path)
    journal.append({"event": "undetermined", "coin": "BTC",
                    "why": "lecture inexploitable", "candidate": CAND})

    gate = _gate(Withdrawal(REFUSAL), journal_path=path)
    verdict = gate.verdict()
    assert verdict["withdrawal"]["outcome"] == P.REFUSED
    assert verdict["undetermined"] == ["BTC"]
    assert verdict["green"] is False


def test_a_gate_with_no_journal_can_prove_nothing_about_residual_unknowns():
    """Sans journal, la porte ne peut pas établir qu'aucun état INCONNU ne
    subsiste — et « je n'ai pas regardé » n'est pas « il n'y a rien »."""
    verdict = _gate(Withdrawal(REFUSAL)).verdict()
    assert verdict["undetermined"] is None
    assert verdict["green"] is False


def test_a_journal_the_gate_cannot_read_is_never_a_green_gate(tmp_path):
    """Une fin de fichier illisible décrit justement l'ordre dont l'issue
    est inconnue. La porte ne passe pas au-dessus."""
    path = tmp_path / "torn.jsonl"
    path.write_text('{"event": "unblock"}\n{"event": "und',
                    encoding="utf-8")
    verdict = _gate(Withdrawal(REFUSAL), journal_path=path).verdict()
    assert verdict["undetermined"] is None
    assert verdict["green"] is False


def test_the_wiring_builds_no_withdrawal_adapter_unless_the_amount_is_declared():
    """Un retrait est un mouvement d'argent. L'adaptateur par défaut n'existe
    QUE si le montant est déclaré explicitement — sans lui, la porte rend
    « contrôle non exécuté », jamais un appel involontaire."""
    wired = W.Wiring(network="testnet", account_address=ACCOUNT,
                     signer=FakeSigner())
    assert wired.gate.withdrawal_is_refused()["outcome"] == P.NOT_RUN


def test_a_gate_is_green_only_on_a_refusal_and_no_residual_unknown(tmp_path):
    """Les deux conditions, et elles se tiennent ensemble."""
    gate = _gate(Withdrawal(REFUSAL), journal_path=tmp_path / "vide.jsonl")
    verdict = gate.verdict()
    assert verdict["green"] is True
    assert verdict["undetermined"] == []


# ============================================================================
# Le câblage — un seul signataire, un seul compte, un réseau déclaré
# ============================================================================

def test_the_public_account_is_the_same_for_the_transport_and_the_gate():
    """Un compte pour la porte et un autre pour le transport, ce serait
    deux vérités sur QUI est contrôlé — et la porte prouverait une
    propriété d'un compte qui n'est pas celui qui trade."""
    wired = W.Wiring(network="testnet", account_address=ACCOUNT,
                     signer=FakeSigner(), withdrawal=Withdrawal(REFUSAL))
    assert wired.transport.account_address == wired.gate.account == ACCOUNT


def test_one_signer_is_built_once_and_shared():
    """Deux constructions du signataire seraient deux endroits où la clé
    entre en mémoire, et deux endroits à sécuriser."""
    signer = FakeSigner()
    wired = W.Wiring(network="testnet", account_address=ACCOUNT,
                     signer=signer, withdrawal=Withdrawal(REFUSAL))
    assert wired.signer is signer is wired.transport._signer


def test_the_network_is_declared_and_never_defaults():
    """Le réseau se DÉCLARE. Un défaut serait la valeur utilisée le jour où
    quelqu'un oublie de la passer."""
    with pytest.raises(TypeError):
        W.Wiring(account_address=ACCOUNT, signer=FakeSigner())


def test_the_mainnet_needs_a_word_that_cannot_be_typed_by_accident():
    """Le mainnet exige un consentement explicite — le même que celui du
    transport, et il n'y en a qu'un."""
    with pytest.raises(X.TransportUnavailable):
        W.Wiring(network="mainnet", account_address=ACCOUNT,
                 signer=FakeSigner())
    wired = W.Wiring(network="mainnet", account_address=ACCOUNT,
                     signer=FakeSigner(), i_know_this_is_real=True)
    assert wired.network == "mainnet"


def test_an_unknown_network_is_refused():
    with pytest.raises(X.TransportUnavailable):
        W.Wiring(network="devnet", account_address=ACCOUNT,
                 signer=FakeSigner())
